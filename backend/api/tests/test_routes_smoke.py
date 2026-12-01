"""
✅ เช็คทุก route ของ API อัตโนมัติ (เพิ่ม route ใหม่ = ถูกเช็คเองโดยไม่ต้องเขียน test เพิ่ม)
1) ไม่ล็อกอิน → ต้องถูกปฏิเสธ (401/403) ห้ามหลุดข้อมูล / ห้ามพัง
2) adm / พนักงาน / ผู้ตรวจสอบ เปิดดู (GET) → ห้ามพัง (5xx)
3) ส่งข้อมูลว่าง / ข้อมูลผิด (POST / PATCH) → ต้องตอบ error ปกติ ห้ามพัง (5xx)
ไม่แตะ /dev/... (เครื่องมือแก้ฐานข้อมูล) และ /admin/ ของ Django
"""
import re

from django.urls import URLPattern, URLResolver, get_resolver

from api.models import Bike

from .helpers import BaseTestCase, client_for, make_customer, make_npg_account, make_order, make_user

# route ที่ตั้งใจให้เปิดได้โดยไม่ล็อกอิน
PUBLIC = {"", "login/", "auth/token/", "auth/token/refresh/"}
SKIP_PREFIX = ("admin/", "dev/")


def all_routes():
    out = []

    def walk(patterns, prefix=""):
        for p in patterns:
            if isinstance(p, URLResolver):
                walk(p.url_patterns, prefix + str(p.pattern))
            elif isinstance(p, URLPattern):
                out.append(prefix + str(p.pattern))

    walk(get_resolver().url_patterns)
    paths = set()
    for raw in out:
        if "format" in raw:
            continue  # ตัวแปร .json/.api ของ DRF - ซ้ำกับตัวหลัก
        s = raw.lstrip("^").rstrip("$")
        s = re.sub(r"\(\?P<\w+>[^)]*\)", "1", s)  # (?P<pk>...) → 1
        s = re.sub(r"<(?:\w+:)?\w+>", "1", s)      # <int:pk> → 1
        if s.startswith(SKIP_PREFIX) or "(" in s or "*" in s:
            continue
        paths.add(s)
    return sorted(paths)


class RouteSmokeTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.admin = make_user("boss", "adm")
        self.staff = make_user("staff", "emp")
        self.staff.permissions = {k: True for k in (
            "sale", "customer", "inventory", "storage", "gifts", "parts", "service_history", "registration",
            "calculator", "npg", "cashflow", "board", "employees", "reports", "tax_invoice", "input_tax")}
        self.staff.save()
        self.mon = make_user("checker", "mon")
        # ข้อมูลตั้งต้น ให้ route แบบ /xxx/1/ เจอข้อมูลจริง (ไม่ใช่ 404 ทั้งหมด)
        customer = make_customer()
        order = make_order(customer=customer)
        order.bikes.add(Bike.objects.create(model_name="Wave", model_code="W1", chassi="CH-SMOKE", sold=True))
        make_npg_account()
        self.routes = all_routes()

    def _fail(self, label, bad):
        if bad:
            self.fail(f"{label}: {len(bad)} route พัง\n" + "\n".join(bad))

    def test_route_count(self):
        self.assertGreater(len(self.routes), 100)

    def test_anonymous_is_refused(self):
        from rest_framework.test import APIClient
        c, bad = APIClient(), []
        for path in self.routes:
            r = c.get("/" + path)
            if r.status_code >= 500:
                bad.append(f"GET /{path} → {r.status_code}")
            elif path not in PUBLIC and r.status_code < 300:
                bad.append(f"GET /{path} → {r.status_code} (เปิดได้โดยไม่ล็อกอิน!)")
        self._fail("ไม่ล็อกอิน", bad)

    def test_get_every_route_every_role(self):
        bad = []
        for name, user in (("adm", self.admin), ("พนักงาน", self.staff), ("ผู้ตรวจสอบ", self.mon)):
            c = client_for(user)
            for path in self.routes:
                try:
                    r = c.get("/" + path)
                    if r.status_code >= 500:
                        bad.append(f"[{name}] GET /{path} → {r.status_code} {str(getattr(r, 'data', ''))[:150]}")
                except Exception as e:  # noqa: BLE001
                    bad.append(f"[{name}] GET /{path} → {type(e).__name__}: {e}"[:250])
        self._fail("เปิดดู", bad)

    def test_bad_input_never_crashes(self):
        bad = []
        c = client_for(self.admin)
        junk = {"amount": "abc", "date": "not-a-date", "id": "x", "items": "oops", "qty": -1}
        for path in self.routes:
            if path in ("auth/logout/",):
                continue
            for method, body in (("post", {}), ("post", junk), ("patch", junk)):
                try:
                    r = getattr(c, method)("/" + path, body, format="json")
                    if r.status_code >= 500:
                        bad.append(f"{method.upper()} /{path} {body and 'ข้อมูลผิด' or 'ข้อมูลว่าง'} → {r.status_code} "
                                   f"{str(getattr(r, 'data', ''))[:150]}")
                except Exception as e:  # noqa: BLE001
                    bad.append(f"{method.upper()} /{path} → {type(e).__name__}: {e}"[:250])
        self._fail("ข้อมูลผิด", bad)
