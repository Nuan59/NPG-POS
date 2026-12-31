from rest_framework import generics, viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models.deletion import ProtectedError

from django.shortcuts import get_object_or_404

from api.serializers import UserSerializer
from api.models import User
from api import activity

ROLE_TH = {"adm": "ผู้จัดการ (adm)", "emp": "พนักงาน", "mon": "ผู้ตรวจสอบ"}

ADMIN_ROLES = ('adm', 'admin', 'administrator')


def _role(user):
    return str(getattr(user, 'role', '') or '').lower()


def _deny(message):
    return Response({'success': False, 'message': message, 'error': message}, status=status.HTTP_403_FORBIDDEN)


def _manage_error(request, target=None, new_role=None):
    """
    🔒 ใครแก้ข้อมูลพนักงานได้บ้าง (เดิมไม่เช็คเลย: พนักงานคนไหนก็ได้ยิง API ตรงๆ เพื่อ
    สร้างบัญชี adm / เปลี่ยนตัวเองเป็น adm / เปลี่ยนรหัสผ่าน adm / ลบ adm ได้)
    - adm: ได้ทุกอย่าง
    - พนักงานที่ได้สิทธิ์เมนู "พนักงาน": จัดการได้เฉพาะบัญชีพนักงาน (emp) คนอื่น
      และตั้ง role ได้แค่ emp (ยกระดับเป็น adm / ผู้ตรวจสอบ ไม่ได้, แก้สิทธิ์ตัวเองไม่ได้)
    - คนอื่นทั้งหมด: ไม่ได้
    คืนข้อความ error (None = ผ่าน)
    """
    me = request.user
    if _role(me) in ADMIN_ROLES:
        return None
    perms = getattr(me, 'permissions', None) or {}
    if _role(me) != 'emp' or perms.get('employees') is not True:
        return 'เฉพาะผู้ดูแลระบบ (adm) หรือพนักงานที่มีสิทธิ์เมนูพนักงาน'
    if new_role is not None and new_role != 'emp':
        return 'ตั้งตำแหน่งผู้ดูแลระบบ / ผู้ตรวจสอบ ได้เฉพาะ adm'
    if target is not None:
        if _role(target) != 'emp':
            return 'แก้ไขบัญชีผู้ดูแลระบบ / ผู้ตรวจสอบ ได้เฉพาะ adm'
        if target.pk == me.pk:
            return 'แก้ไขบัญชี/สิทธิ์ของตัวเองไม่ได้ ให้ adm เป็นผู้แก้'
    return None

class UsersViewset(viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]
    
    def create(self, request):
        name = (request.data.get('name') or '').strip()
        username = (request.data.get('username') or '').strip()
        password = request.data.get('password') or ''
        role = request.data.get('role')
        if not name or not username or not password:
            return Response({'success': False, 'message': 'กรุณาใส่ชื่อ ชื่อผู้ใช้ และรหัสผ่าน'}, status=400)
        if role not in ('adm', 'emp', 'mon'):
            return Response({'success': False, 'message': 'ตำแหน่งไม่ถูกต้อง'}, status=400)
        err = _manage_error(request, new_role=role)
        if err:
            return _deny(err)
        # ✅ บันทึก permissions เฉพาะ role="emp" (adm เข้าได้ทุกหน้าอยู่แล้วไม่ต้องเก็บ)
        permissions = request.data.get('permissions') if role == 'emp' else None

        try:
            newUser = User.objects.create(
                name=name,
                username=username,
                role=role,
                permissions=permissions or {}
            )

            newUser.set_password(password)
            newUser.save()
            serializer = UserSerializer(newUser)
            activity.note(request, f"{name} ({username}) · {ROLE_TH.get(role, role)}")

            return Response({'success': True, 'new_user': serializer.data})
        except:
            return Response({'success': False, 'message': "username already exists"}, status=400)

    def update(self, request, **kwargs):
        name = (request.data.get('name') or '').strip()
        username = (request.data.get('username') or '').strip()
        password = request.data.get('password') or ''
        role = request.data.get('role')
        if not name or not username:
            return Response({'success': False, 'message': 'กรุณาใส่ชื่อ และชื่อผู้ใช้'}, status=400)
        if role not in ('adm', 'emp', 'mon'):
            return Response({'success': False, 'message': 'ตำแหน่งไม่ถูกต้อง'}, status=400)

        userToEdit = get_object_or_404(User, pk=kwargs['pk'])
        err = _manage_error(request, target=userToEdit, new_role=role)
        if err:
            return _deny(err)
        
        before = {'name': userToEdit.name, 'username': userToEdit.username, 'role': ROLE_TH.get(userToEdit.role, userToEdit.role),
                  'perms': ", ".join(sorted(k for k, v in (userToEdit.permissions or {}).items() if v))}
        userToEdit.name = name
        userToEdit.username = username
        userToEdit.role = role

        # ✅ บันทึก permissions ที่ส่งมาจริงๆ (จุดนี้เดิมไม่เคยแตะ permissions เลย
        # ทำให้ checkbox สิทธิ์ที่ตั้งไว้ไม่เคยถูกบันทึกลงฐานข้อมูลจริง)
        if 'permissions' in request.data:
            userToEdit.permissions = request.data.get('permissions') if role == 'emp' else {}

        if password != "":
            userToEdit.set_password(password)
        
        userToEdit.save()

        after = {'name': userToEdit.name, 'username': userToEdit.username, 'role': ROLE_TH.get(userToEdit.role, userToEdit.role),
                 'perms': ", ".join(sorted(k for k, v in (userToEdit.permissions or {}).items() if v))}
        activity.note(request, f"พนักงาน {before['name']}")
        activity.diff_note(request, before, after, {'name': 'ชื่อ', 'username': 'ชื่อผู้ใช้', 'role': 'ตำแหน่ง', 'perms': 'สิทธิ์'})
        if password != "":
            activity.note(request, "เปลี่ยนรหัสผ่าน")
        serializer = UserSerializer(userToEdit)

        return Response({'success': True, 'edit_user': serializer.data})

    def destroy(self, request, *args, **kwargs):
        """
        ลบพนักงาน

        ✅ Order.seller เป็น ForeignKey(on_delete=models.PROTECT) - ถ้าพนักงานคนนี้เคยเป็น
        seller ในออเดอร์ไหนก็ตาม Django จะไม่ยอมลบเด็ดขาด (ตั้งใจกันไว้แบบนี้ กันประวัติขาย
        กลายเป็น "ไม่รู้ใครขาย") เดิมโค้ดไม่ได้ดักจับ error นี้ไว้ ทำให้กลายเป็น 500 เฉยๆ
        ไม่บอกสาเหตุจริงให้ผู้ใช้เห็น ตอนนี้ดักจับแล้วส่ง error message ที่อ่านเข้าใจได้แทน
        """
        # 🔒 ลบพนักงาน = เฉพาะ adm (ตรงกับปุ่มลบในหน้าพนักงาน) และห้ามลบตัวเอง
        if _role(request.user) not in ADMIN_ROLES:
            return _deny('เฉพาะผู้จัดการเท่านั้นที่สามารถลบได้')
        if str(kwargs.get('pk')) == str(request.user.pk):
            return Response({'success': False, 'message': 'ไม่สามารถลบตัวเองได้'}, status=status.HTTP_400_BAD_REQUEST)
        target = User.objects.filter(pk=kwargs.get('pk')).first()
        if target:
            activity.note(request, f"{target.name} ({target.username})")
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {
                    'success': False,
                    'message': 'ลบพนักงานคนนี้ไม่ได้ เพราะมีประวัติการขายผูกอยู่ในระบบ '
                                'กรุณาใช้ "ปิดการใช้งาน" แทน เพื่อไม่ให้ login เข้าระบบได้อีก '
                                'โดยยังเก็บประวัติการขายเดิมไว้ครบ',
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=True, methods=['post'])
    def toggle_active(self, request, pk=None):
        """
        เปิด/ปิดการใช้งานพนักงาน (แทนการลบ) - ใช้ field is_active ที่มีอยู่แล้วใน AbstractUser
        ไม่ต้อง migrate เพิ่ม พนักงานที่ is_active=False จะ login ไม่ได้อีก (Django เช็คให้อัตโนมัติ
        ตอน authenticate()) แต่ประวัติการขายเดิม (Order.seller) ยังอยู่ครบ ไม่ถูกลบ

        POST /employees/{id}/toggle_active/
        """
        userToToggle = self.get_object()
        err = _manage_error(request, target=userToToggle)
        if err:
            return _deny(err)

        # กันปิดการใช้งานตัวเอง (จะ login เข้าระบบไม่ได้อีกทันที)
        if userToToggle.pk == request.user.pk:
            return Response(
                {'success': False, 'message': 'ไม่สามารถปิดการใช้งานบัญชีของตัวเองได้'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        userToToggle.is_active = not userToToggle.is_active
        userToToggle.save()

        serializer = UserSerializer(userToToggle)
        status_text = "เปิดใช้งาน" if userToToggle.is_active else "ปิดใช้งาน"
        activity.note(request, f"{status_text}บัญชี {userToToggle.name} ({userToToggle.username})")

        return Response({
            'success': True,
            'message': f'{status_text}พนักงาน {userToToggle.name} เรียบร้อยแล้ว',
            'user': serializer.data,
        })