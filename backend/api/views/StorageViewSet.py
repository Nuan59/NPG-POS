from rest_framework import viewsets
from api.serializers import StorageSerializer
from api.models import Storage, Bike, StorageTransfer
from django.shortcuts import get_object_or_404
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from api import activity
from api.activity_mixin import ActivityDetailMixin


class StorageViewSet(ActivityDetailMixin, viewsets.ModelViewSet):
    """Listing all registered Storages"""
    queryset = Storage.objects.all().order_by('storage_name')
    serializer_class = StorageSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None  # ✅ ปิด pagination
    activity_labels = {'storage_name': 'ชื่อคลัง'}

    def activity_title(self, d):
        return f"คลัง {d.get('storage_name') or '-'}"

    def destroy(self, request, *args, **kwargs):
        storageBikes = Bike.objects.filter(storage_place=self.get_object())

        if len(storageBikes) > 0:
            return Response({'success': False, 'message': 'Transfer products out of this storage before deleting it!'}, status=400)
        else:
            storageDelete = self.get_object()
            activity.note(request, f"คลัง {storageDelete.storage_name}")
            storageDelete.delete()
            return Response({'success': True, 'message': 'storage deleted successfully'})

    @action(methods=['POST'], detail=False)
    def transfer(self, request):
        """Transfer bikes between storages"""

        destinationId = request.data.get('destination')
        originId = request.data.get('origin')
        bikes = request.data.get('bikes')
        if not destinationId or not originId or not isinstance(bikes, list) or not bikes:
            return Response({'message': 'กรุณาเลือกคลังต้นทาง คลังปลายทาง และรถที่จะย้าย'}, status=400)
        try:
            destinationId, originId = int(destinationId), int(originId)
        except (TypeError, ValueError):
            return Response({'message': 'คลังไม่ถูกต้อง'}, status=400)

        destinationStorage = get_object_or_404(Storage, pk=destinationId)
        originStorage = get_object_or_404(Storage, pk=originId)

        transferInstance = StorageTransfer.objects.create(
            origin=originStorage,
            destination=destinationStorage
        )

        errors = []

        for bikeId in bikes:
            try:
                bike = Bike.objects.get(pk=bikeId)
                bike.storage_place = destinationStorage
                bike.save()
                transferInstance.bikes.add(bike)
            except Bike.DoesNotExist:
                errors.append(bikeId)

        transferInstance.save()

        return Response({'message': 'Products transferred successfully', 'errors': errors, 'data':transferInstance.id})