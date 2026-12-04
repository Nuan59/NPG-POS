from datetime import datetime

from rest_framework import generics
from rest_framework.exceptions import ValidationError
from api.serializers import StorageTransferSerializer
from api.models import StorageTransfer
from rest_framework.permissions import IsAuthenticated


class StorageTransferList(generics.ListAPIView):
    """Listings Storage transfer history"""
    serializer_class = StorageTransferSerializer
    http_method_names = ['get']
    permission_classes = [IsAuthenticated]


    def get_queryset(self):
        queryset = StorageTransfer.objects.all().order_by('-id')
        
        startDate = self.request.query_params.get('startDate')
        endDate = self.request.query_params.get('endDate')

        itemId = self.request.query_params.get('id')
        
        if startDate is not None and endDate is not None:
            try:
                startDate = datetime.strptime(startDate, "%Y-%m-%d").date()
                endDate = datetime.strptime(endDate, "%Y-%m-%d").date()
            except ValueError:
                raise ValidationError({"error": "วันที่ไม่ถูกต้อง (YYYY-MM-DD)"})  # เดิมพังเป็น 500
            queryset = queryset.filter(transfer_date__range=[startDate, endDate])

        if itemId is not None:
            if not str(itemId).isdigit():
                raise ValidationError({"error": "id ไม่ถูกต้อง"})  # เดิมพังเป็น 500
            queryset = queryset.filter(id=itemId)

        return queryset
    
