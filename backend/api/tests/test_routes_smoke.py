"""
✅ เช็คทุก route ของ API อัตโนมัติ (เพิ่ม route ใหม่ = ถูกเช็คเองโดยไม่ต้องเขียน test เพิ่ม)
1) ไม่ล็อกอิน → ต้องถูกปฏิเสธ (401/403) ห้ามหลุดข้อมูล / ห้ามพัง
2) adm / พนักงาน / ผู้ตรวจสอบ เปิดดู (GET) → ห้ามพัง (5xx)
3) ส่งข้อมูลว่าง / ข้อมูลผิด (POST / PATCH) → ต้องตอบ error ปกติ ห้ามพัง (5xx)
ไม่แตะ /dev/... (เครื่องมือแก้ฐานข้อมูล) และ /admin/ ของ Django
"""
import re
from datetime import date

from django.urls import URLPattern, URLResolver, get_resolver

from api.models import Bike

from .helpers import BaseTestCase, client_for, make_customer, make_npg_account, make_order, make_user

# route ที่ตั้งใจให้เปิดได้โดยไม่ล็อกอิน
PUBLIC = {"", "login/", "auth/token/", "auth/token/refresh/", "public/catalog/"}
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


# ---------------------------------------------------------------- กรณีเพิ่มเติม (DELETE / PUT / ข้อมูลผิดแบบอื่น / สิทธิ์)

JUNK_VARIANTS = (
    {"amount": None, "date": None, "id": None, "items": None},
    {"amount": [], "date": [], "id": [], "items": [], "customer": [], "order": []},
    {"amount": {"x": 1}, "items": [{"id": "x", "qty": "abc", "price": "abc"}], "payments": "oops"},
    {"amount": "9" * 40, "price": "1e999", "qty": 10 ** 20, "id": 10 ** 20, "customer": 10 ** 20, "order": 10 ** 20},
    {"amount": -100, "date": "2024-13-45", "month": 13, "year": "abc", "page": "x"},
    {"name": "ก" * 5000, "note": "\x00", "status": "???", "payment_method": "???"},
    {"discount": "abc", "downPayment": "abc", "bikePrice": "abc", "additionalFees": [{"x": 1}], "sale_date": "abc"},
)
GET_JUNK_QUERY = "?date=abc&start=abc&end=abc&from=abc&to=abc&month=13&year=abc&page=x&page_size=-1&search=%00&id=x&status=???&limit=x&offset=x"


class RouteSmokeExtraTests(RouteSmokeTests):
    """ใช้ setUp เดิม (adm / พนักงาน / ผู้ตรวจสอบ + ข้อมูลตั้งต้น)"""

    def test_route_count(self):  # ไม่ต้องรันซ้ำ
        pass

    test_anonymous_is_refused = test_get_every_route_every_role = test_bad_input_never_crashes = None

    def test_delete_every_route_never_crashes(self):
        bad = []
        for name, user in (("adm", self.admin), ("พนักงาน", self.staff)):
            c = client_for(user)
            for path in self.routes:
                if path in ("auth/logout/",):
                    continue
                try:
                    r = c.delete("/" + path)
                    if r.status_code >= 500:
                        bad.append(f"[{name}] DELETE /{path} → {r.status_code} {str(getattr(r, 'data', ''))[:150]}")
                except Exception as e:  # noqa: BLE001
                    bad.append(f"[{name}] DELETE /{path} → {type(e).__name__}: {e}"[:250])
        self._fail("DELETE", bad)

    def test_put_and_other_junk_never_crashes(self):
        bad = []
        c = client_for(self.admin)
        for path in self.routes:
            if path in ("auth/logout/",):
                continue
            for i, body in enumerate(JUNK_VARIANTS):
                for method in ("post", "patch", "put"):
                    try:
                        r = getattr(c, method)("/" + path, body, format="json")
                        if r.status_code >= 500:
                            bad.append(f"{method.upper()} /{path} junk#{i} → {r.status_code} {str(getattr(r, 'data', ''))[:150]}")
                    except Exception as e:  # noqa: BLE001
                        bad.append(f"{method.upper()} /{path} junk#{i} → {type(e).__name__}: {e}"[:250])
        self._fail("ข้อมูลผิดแบบอื่น", bad)

    def test_non_json_body_never_crashes(self):
        bad = []
        c = client_for(self.admin)
        for path in self.routes:
            if path in ("auth/logout/",):
                continue
            for body, ctype in (("{not json", "application/json"), ("a=1&b=2", "application/x-www-form-urlencoded"),
                                ("[1,2,3]", "application/json"), ('"text"', "application/json")):
                try:
                    r = c.generic("POST", "/" + path, body, content_type=ctype)
                    if r.status_code >= 500:
                        bad.append(f"POST /{path} body={body!r} → {r.status_code}")
                except Exception as e:  # noqa: BLE001
                    bad.append(f"POST /{path} body={body!r} → {type(e).__name__}: {e}"[:250])
        self._fail("body ไม่ใช่ JSON", bad)

    def test_get_junk_query_and_missing_ids(self):
        bad = []
        for name, user in (("adm", self.admin), ("พนักงาน", self.staff)):
            c = client_for(user)
            for path in self.routes:
                urls = ["/" + path + GET_JUNK_QUERY]
                if "/1/" in "/" + path:
                    urls.append("/" + path.replace("1/", "999999/", 1))
                for url in urls:
                    try:
                        r = c.get(url)
                        if r.status_code >= 500:
                            bad.append(f"[{name}] GET {url[:90]} → {r.status_code} {str(getattr(r, 'data', ''))[:150]}")
                    except Exception as e:  # noqa: BLE001
                        bad.append(f"[{name}] GET {url[:90]} → {type(e).__name__}: {e}"[:250])
        self._fail("query ผิด / id ไม่มีจริง", bad)

    def test_staff_junk_never_crashes(self):
        bad = []
        c = client_for(self.staff)
        for path in self.routes:
            if path in ("auth/logout/",):
                continue
            for method, body in (("post", {}), ("patch", JUNK_VARIANTS[0]), ("post", JUNK_VARIANTS[2])):
                try:
                    r = getattr(c, method)("/" + path, body, format="json")
                    if r.status_code >= 500:
                        bad.append(f"[พนักงาน] {method.upper()} /{path} → {r.status_code} {str(getattr(r, 'data', ''))[:150]}")
                except Exception as e:  # noqa: BLE001
                    bad.append(f"[พนักงาน] {method.upper()} /{path} → {type(e).__name__}: {e}"[:250])
        self._fail("พนักงานส่งข้อมูลผิด", bad)

    def test_monitor_cannot_write_anything(self):
        """ผู้ตรวจสอบ: ทุก POST/PUT/PATCH/DELETE ต้องโดน 403 (ยกเว้นปุ่มที่อนุญาต)"""
        from api.middleware.ReadOnlyRoleMiddleware import ALLOWED_WRITES
        bad = []
        c = client_for(self.mon)
        for path in self.routes:
            if any(p.match("/" + path) for p in ALLOWED_WRITES):
                continue
            for method in ("post", "put", "patch", "delete"):
                r = getattr(c, method)("/" + path, {}, format="json")
                if r.status_code != 403:
                    bad.append(f"[ผู้ตรวจสอบ] {method.upper()} /{path} → {r.status_code}")
        self._fail("ผู้ตรวจสอบเขียนได้", bad)

    def test_staff_with_menus_off(self):
        """พนักงานที่ปิดเมนูไว้ทั้งหมด: เปิดทุก route ห้ามพัง + ใบกำกับภาษี/ภาษีซื้อ/ยอดรวมของ adm ต้องไม่หลุด"""
        locked = make_user("locked", "emp")
        locked.permissions = {k: False for k in (
            "sale", "customer", "inventory", "storage", "gifts", "parts", "service_history", "registration",
            "calculator", "npg", "cashflow", "board", "employees", "reports", "tax_invoice", "input_tax")}
        locked.save()
        # ใบกำกับภาษีซื้อของ adm (พนักงานต้องไม่เห็น)
        r = client_for(self.admin).post("/input-tax-invoices/", {
            "invoice_date": str(date.today()), "invoice_no": "IN-1", "supplier_name": "ร้านอะไหล่",
            "supplier_tax_id": "0105555555555", "amount": "1070", "vat_amount": "70"}, format="json")
        self.assertLess(r.status_code, 300, getattr(r, "data", r))
        c = client_for(locked)
        bad = []
        for path in self.routes:
            r = c.get("/" + path)
            if r.status_code >= 500:
                bad.append(f"[ปิดเมนู] GET /{path} → {r.status_code}")
            if path == "input-tax-invoices/":
                if r.status_code < 300 and r.data.get("invoices"):
                    bad.append(f"[ปิดเมนู] GET /{path} เห็นใบกำกับภาษีซื้อของคนอื่น")
            elif path.startswith(("tax-invoices", "input-tax", "tax-summary")) and r.status_code < 300:
                bad.append(f"[ปิดเมนู] GET /{path} → {r.status_code} (ควรถูกปฏิเสธ)")
            for method in ("post", "patch", "delete"):
                r = getattr(c, method)("/" + path, {}, format="json")
                if r.status_code >= 500:
                    bad.append(f"[ปิดเมนู] {method.upper()} /{path} → {r.status_code}")
                if method == "delete" and r.status_code < 300 and not path.startswith(("tasks/", "announcements/")):
                    bad.append(f"[ปิดเมนู] DELETE /{path} → {r.status_code} (ลบได้ทั้งที่ปิดเมนู)")
                if path.startswith(("tax-invoices", "input-tax", "tax-summary")) and r.status_code < 300:
                    bad.append(f"[ปิดเมนู] {method.upper()} /{path} → {r.status_code} (ควรถูกปฏิเสธ)")
        self._fail("พนักงานปิดเมนู", bad)
