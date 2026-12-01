"""
🔒 พนักงาน (role = "emp") ที่ถูกปิดเมนูไว้ → ลบ / เพิ่ม / แก้ ข้อมูลของเมนูนั้นผ่าน API ตรงๆ ไม่ได้
   (เพิ่ม/แก้ = POST / PUT / PATCH ดู WRITE_PERMISSION + ข้อยกเว้น flow ข้ามเมนูด้านล่าง)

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

# ✅ เพิ่ม / แก้ (POST / PUT / PATCH): prefix → สิทธิ์ที่ต้องมีอย่างน้อย 1 อย่าง
# ไม่อยู่ในตาราง = ไม่เช็คที่นี่ (เช่น /service/ ทุกคนทำงานซ่อมได้, /cash-handover/ /tasks/ /tax-invoices/
# /employees/ มีสิทธิ์ของตัวเองในหน้านั้นอยู่แล้ว)
WRITE_PERMISSION = [
    ("/customers/", ("customer",)),
    ("/inventory/", ("inventory",)),
    ("/order/", ("sale",)),
    ("/storage/", ("storage",)),
    ("/gifts/", ("gifts",)),
    ("/npg/", ("npg",)),
    ("/registration/", ("registration",)),
    ("/cashflow/", ("cashflow",)),
    ("/parts/", ("parts",)),
    ("/issues/", ("board",)),
    ("/issue-updates/", ("board",)),
]

# ยังไม่เคยตั้งค่า → ใช้ค่าตามสิทธิ์อื่น (เหมือน FALLBACK ฝั่งหน้าเว็บ withPermissionDefaults)
FALLBACK = {
    "service_history": lambda p: bool(p.get("sale") or p.get("npg") or p.get("reports")),
    "parts": lambda p: bool(p.get("sale")),
}


def _json_body(request):
    try:
        import json
        return json.loads(request.body or b"{}")
    except Exception:
        return {}


def cross_menu_allowed(request, perms):
    """
    ✅ flow ที่เขียนข้อมูลข้ามเมนู (จากกล่องรายการสั่งซื้อ) - ยอมให้ แม้ไม่มีสิทธิ์เมนูนั้น
    - งานซ่อม: ลงทะเบียนรถของลูกค้า (POST /inventory/ category=customer_owned) → ทุกคน
    - ขายรถ: แก้ราคารถในตะกร้า (PATCH /inventory/<id>/) → คนที่มีสิทธิ์ ขาย
    (ขายรถ → ตัดสต็อก / สร้างบัญชี NPG / ลงรายรับ ทำใน backend ของ /order/ เอง ไม่ต้องยกเว้น)
    """
    path, method = request.path, request.method
    if path.rstrip("/") == "/inventory" and method == "POST":
        body = _json_body(request)
        return isinstance(body, dict) and body.get("category") == "customer_owned"
    if path.startswith("/inventory/") and method in ("PATCH", "PUT") and path.rstrip("/") != "/inventory":
        return has_menu(perms, "sale")
    return False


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
        elif request.method in ("POST", "PUT", "PATCH"):
            keys = next((k for prefix, k in WRITE_PERMISSION if request.path.startswith(prefix)), None)
            if keys:
                user = self._user(request)
                if user is not None and str(getattr(user, "role", "") or "").lower() == "emp":
                    perms = getattr(user, "permissions", None)
                    if not any(has_menu(perms, k) for k in keys) and not cross_menu_allowed(request, perms):
                        msg = "ไม่มีสิทธิ์เพิ่ม/แก้ข้อมูลในเมนูนี้ (ให้ adm เปิดสิทธิ์ที่หน้าพนักงาน)"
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
