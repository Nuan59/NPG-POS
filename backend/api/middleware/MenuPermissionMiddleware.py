"""
🔒 พนักงาน (role = "emp") ที่ถูกปิดเมนูไว้ → ลบข้อมูลของเมนูนั้นผ่าน API ตรงๆ ไม่ได้

เดิมสิทธิ์เมนูถูกเช็คแค่ฝั่งหน้าเว็บ: พนักงานที่ปิดทุกเมนูยังยิง DELETE ไปลบ
ลูกค้า / รถในสต็อก / ใบขาย / บัญชี NPG ได้ ชั้นนี้กันเฉพาะ "การลบ" (ไม่ได้ใช้ข้ามหน้า)
ให้ตรงกับหน้าที่มีปุ่มลบจริง และใช้ค่าเริ่มต้นเดียวกับ withPermissionDefaults ฝั่งหน้าเว็บ
adm / ผู้ตรวจสอบ ไม่ถูกเช็คที่นี่ (ผู้ตรวจสอบถูกกันทั้งหมดใน ReadOnlyRoleMiddleware อยู่แล้ว)
"""
from django.http import JsonResponse

# prefix ของ API → key สิทธิ์ (ตรงกับ frontend/src/app/(private)/employees/components/permissions.ts)
DELETE_PERMISSION = [
    ("/customers/", "customer"),
    ("/inventory/", "inventory"),
    ("/order/", "sale"),
    ("/storage/", "storage"),
    ("/gifts/", "gifts"),
    ("/npg/", "npg"),
    ("/service/", "service_history"),
]

# ยังไม่เคยตั้งค่า → ใช้ค่าตามสิทธิ์อื่น (เหมือน FALLBACK ฝั่งหน้าเว็บ)
FALLBACK = {
    "service_history": lambda p: bool(p.get("sale") or p.get("npg") or p.get("reports")),
}


def has_menu(perms, key):
    v = (perms or {}).get(key)
    if isinstance(v, bool):
        return v
    fb = FALLBACK.get(key)
    return fb(perms or {}) if fb else False


class MenuPermissionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == "DELETE":
            key = next((k for prefix, k in DELETE_PERMISSION if request.path.startswith(prefix)), None)
            if key:
                user = self._user(request)
                if user is not None and str(getattr(user, "role", "") or "").lower() == "emp" \
                        and not has_menu(getattr(user, "permissions", None), key):
                    msg = "ไม่มีสิทธิ์ลบข้อมูลในเมนูนี้ (ให้ adm เปิดสิทธิ์ที่หน้าพนักงาน)"
                    return JsonResponse({"error": msg, "message": msg}, status=403)
        return self.get_response(request)

    @staticmethod
    def _user(request):
        if not request.META.get("HTTP_AUTHORIZATION"):
            return None
        try:
            from rest_framework_simplejwt.authentication import JWTAuthentication
            result = JWTAuthentication().authenticate(request)
        except Exception:
            return None
        return result[0] if result else None
