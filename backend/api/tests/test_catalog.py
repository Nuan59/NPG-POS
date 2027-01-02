"""แคตตาล็อกหน้าร้าน"""
from rest_framework.test import APIClient

from api.models import Bike

from .helpers import BaseTestCase, client_for, make_customer, make_order, make_user


def bike(chassi, name="PCX160", color="แดง-ดำ", price=89000, **kw):
    return Bike.objects.create(model_name=name, model_code="WW160", chassi=chassi, color=color, brand="Honda",
                               category=kw.pop("category", "new"), sale_price=price, wholesale_price="ABC",
                               wholesale_price_net=70000, **kw)


def listing(brand="Honda", name="PCX160", colors=(), codes=()):
    from api import site
    site.save_listed_model(brand, name, list(colors), "t", codes=list(codes))


class CatalogTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.boss = make_user("boss", "adm")
        self.staff = make_user("s1", "emp")

    def test_public_groups_by_model_hides_private(self):
        bike("C1"); bike("C2", name=" pcx160 "); bike("C3", color="ขาว", price=91000)
        bike("C4", category="pre_owned"); bike("C5", sold=True)
        reserved = bike("C6", color="น้ำเงิน")
        order = make_order(customer=make_customer())
        order.sale_status = "pending"; order.save()
        order.bikes.add(reserved)
        listing()

        r = APIClient().get("/public/catalog/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data["models"]), 1)
        m = r.data["models"][0]
        self.assertEqual(m["name"], "PCX160")
        self.assertNotIn("price_from", m)
        self.assertNotIn("price", m["colors"][0])
        self.assertEqual([c["name"] for c in m["colors"]], ["แดง-ดำ", "ขาว"])
        self.assertEqual(m["colors"][0]["swatch"], ["#c8102e", "#141414"])
        text = str(r.data)
        for secret in ("C1", "ABC", "70000", "89000", "91000", "price", "count"):
            self.assertNotIn(secret, text)

    def test_admin_sets_images_and_sees_missing(self):
        bike("C1"); bike("C2", color="ขาว")
        listing()
        api = client_for(self.boss)
        self.assertEqual(api.get("/catalog/admin/").data["models"][0]["missing"], 2)
        self.assertEqual(api.post("/catalog/images/", {"brand": "Honda", "model": "PCX160", "color": "", "image_url": "http://x"}, format="json").status_code, 400)
        api.post("/catalog/images/", {"brand": "Honda", "model": "PCX160", "color": "", "image_url": "https://img/base.png"}, format="json")
        api.post("/catalog/images/", {"brand": "Honda", "model": "pcx160", "color": "ขาว", "image_url": "https://img/white.png"}, format="json")
        m = api.get("/catalog/admin/").data["models"][0]
        self.assertEqual({c["name"]: (c["image"], c["own_image"]) for c in m["colors"]},
                         {"แดง-ดำ": ("https://img/base.png", ""), "ขาว": ("https://img/white.png", "https://img/white.png")})
        pub = APIClient().get("/public/catalog/").data["models"][0]
        self.assertEqual(pub["image"], "https://img/base.png")

    def test_staff_with_inventory_permission_manages_images(self):
        # ✅ พนักงานที่มีสิทธิ์ สินค้า ใส่รูปได้ / ไม่มีสิทธิ์ = 403 / ตั้งค่าเว็บร้าน ยังเป็นของ adm
        ok = client_for(make_user("inv", "emp", permissions={"inventory": True}))
        self.assertEqual(ok.get("/catalog/admin/").status_code, 200)
        self.assertEqual(ok.post("/catalog/images/", {"brand": "Honda", "model": "X", "image_url": "https://a"}, format="json").status_code, 200)
        self.assertEqual(ok.post("/site/settings/", {"hours": "x"}, format="json").status_code, 403)
        self.assertEqual(ok.get("/site/settings/").status_code, 403)
        no = client_for(make_user("noinv", "emp", permissions={"sale": True}))
        self.assertEqual(no.get("/catalog/admin/").status_code, 403)
        self.assertEqual(no.post("/catalog/images/", {"brand": "Honda", "model": "X", "image_url": "https://a"}, format="json").status_code, 403)


YAMAHA_LIST = '<a href="/commuter/nmax-2025/overview"></a><a href="/commuter/nmax-2026/overview"></a><a href="/commuter/grand-filano-hybrid-special-edition-2026/overview"></a>'
IMG = "//storagetym.blob.core.windows.net/p/nmax-2026/lineup-360-{c}/{n}.png?v=1"
YAMAHA_NMAX = "".join(f'<img src="{IMG.format(c=c, n=n)}">' for c in ("vivid-black", "glossy-white", "super-red") for n in (0, 2, 4, 6))


class BrandFetchTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        from unittest import mock
        from api import brand_images
        brand_images._cache.clear()
        pages = {"https://www.yamaha-motor.co.th/commuter/model": YAMAHA_LIST, "https://www.yamaha-motor.co.th/bigbike/model": "",
                 "https://www.yamaha-motor.co.th/commuter/nmax-2026/overview": YAMAHA_NMAX}
        p = mock.patch.object(brand_images, "_get", side_effect=lambda u: pages[u])
        p.start(); self.addCleanup(p.stop)
        self.boss = make_user("boss", "adm")

    def test_yamaha_fills_base_and_matched_colours_without_overwriting(self):
        from api import catalog
        Bike.objects.create(model_name="NMAX", model_code="X", chassi="Y1", color="ดำ", brand="Yamaha", category="new", sale_price=84000)
        catalog.set_image("Yamaha", "NMAX", "ขาว", "https://mine/white.png", "", "boss")
        c = client_for(self.boss)
        r = c.post("/catalog/brand-fetch/", {"brand": "Yamaha", "model": "NMAX", "colors": ["ดำ", "ขาว", "ม่วง"]}, format="json")
        self.assertTrue(r.data["ok"], r.data)
        self.assertIn("nmax-2026", r.data["page_url"])
        self.assertEqual(r.data["unmatched"], ["ม่วง"])
        imgs = {k[2]: v["image_url"] for k, v in catalog.images().items()}
        self.assertTrue(imgs[""].startswith("https://storagetym") and imgs[""].endswith("/0.png?v=1"))
        self.assertIn("vivid-black/0.png", imgs["ดำ"])
        self.assertEqual(imgs["ขาว"], "https://mine/white.png")  # ตั้งเองไว้ ไม่ทับ

    def test_honda_explains_and_staff_forbidden(self):
        c = client_for(self.boss)
        r = c.post("/catalog/brand-fetch/", {"brand": "Honda", "model": "PCX160"}, format="json")
        self.assertFalse(r.data["ok"]); self.assertIn("ฮอนด้า", r.data["message"])
        r = client_for(make_user("s1", "emp", permissions={"sale": True})).post("/catalog/brand-fetch/", {"brand": "Yamaha", "model": "NMAX"}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_auto_fill_only_missing_yamaha(self):
        from api import catalog
        Bike.objects.create(model_name="NMAX", model_code="X", chassi="Y2", color="แดง", brand="Yamaha", category="new", sale_price=84000)
        Bike.objects.create(model_name="PCX160", model_code="X", chassi="H2", color="แดง", brand="Honda", category="new", sale_price=90000)
        catalog._auto_tried.clear()
        todo = catalog.pending_auto(catalog.build(listed_only=False))
        self.assertEqual(todo, [("Yamaha", "NMAX", ["แดง"])])
        self.assertEqual(catalog.pending_auto(catalog.build(listed_only=False)), [])  # ไม่ลองซ้ำใน 6 ชม.
        self.assertEqual(catalog.auto_fill_one(*todo[0]), ["", "แดง"])
        imgs = {k[2]: v for k, v in catalog.images().items()}
        self.assertIn("super-red/0.png", imgs["แดง"]["image_url"])


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


class SiteTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.boss = make_user("boss", "adm")

    def test_default_hours_when_empty(self):
        from api import site
        self.assertIn("อาทิตย์สุดท้ายของเดือน เปิดครึ่งวัน", site.get_settings()["hours"])
        site.save_settings({"hours": ""}, "boss")
        self.assertEqual(site.get_settings()["hours"], site.DEFAULT_HOURS)
        site.save_settings({"hours": "ทุกวัน 9:00-18:00"}, "boss")
        self.assertEqual(site.get_settings()["hours"], "ทุกวัน 9:00-18:00")

    def test_settings_saved_cleaned_and_public(self):
        c = client_for(self.boss)
        r = c.post("/site/settings/", {"hours": "ทุกวัน 8:00-17:30", "line_url": "javascript:alert(1)", "founded_year": "abcd",
                                       "facebook_url": "https://facebook.com/npg", "promos": [{"image": "https://x/p.jpg", "title": "ลดจัด"}, {"title": "ไม่มีรูป"}],
                                       "junk": "x"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        s = r.data["settings"]
        self.assertEqual((s["line_url"], s["founded_year"], len(s["promos"])), ("", "", 1))
        self.assertNotIn("junk", s)
        # แก้บางช่อง ช่องอื่นต้องอยู่เหมือนเดิม
        c.post("/site/settings/", {"line_id": "@npg"}, format="json")
        pub = APIClient().get("/public/catalog/").data["site"]
        self.assertEqual((pub["hours"], pub["line_id"], pub["facebook_url"]), ("ทุกวัน 8:00-17:30", "@npg", "https://facebook.com/npg"))

    def test_media_upload_sniffs_type_and_serves_public(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        c = client_for(self.boss)
        bad = c.post("/site/media/", {"file": SimpleUploadedFile("x.png", b"<svg onload=alert(1)>", content_type="image/png")})
        self.assertEqual(bad.status_code, 400)
        ok = c.post("/site/media/", {"file": SimpleUploadedFile("x.bin", PNG, content_type="text/html")})
        self.assertEqual(ok.status_code, 200, ok.data)
        r = APIClient().get(ok.data["url"])
        self.assertEqual((r.status_code, r["Content-Type"], r.content), (200, "image/png", PNG))
        self.assertEqual(APIClient().get("/public/media/999999/").status_code, 404)

    def test_model_info_on_public_and_staff_forbidden(self):
        Bike.objects.create(model_name="PCX160 ABS", model_code="X", chassi="P1", color="ขาว", brand="Honda", category="new")
        listing(name="PCX160 ABS")
        c = client_for(self.boss)
        c.post("/catalog/model-info/", {"brand": "Honda", "model": "pcx160  abs", "info": {"category": "scooter", "highlights": "- ABS\n\n- กุญแจรีโมต", "gallery": ["http://x", "https://y/1.jpg"]}}, format="json")
        m = APIClient().get("/public/catalog/").data["models"][0]
        self.assertEqual(m["slug"], "honda-pcx160-abs")
        self.assertEqual((m["info"]["category"], m["info"]["highlights"], m["info"]["gallery"]), ("scooter", "ABS\nกุญแจรีโมต", ["https://y/1.jpg"]))
        staff = client_for(make_user("s1", "emp", permissions={"sale": True}))
        for url in ("/site/settings/", "/catalog/model-info/", "/site/media/"):
            self.assertEqual(staff.post(url, {}, format="json").status_code, 403)
        # ✅ สเปก: เก็บเฉพาะช่องที่รู้จัก ตัดช่องว่าง/ยาวเกิน
        c.post("/catalog/model-info/", {"brand": "Honda", "model": "PCX160 ABS", "info": {"specs": {"engine_cc": " 157  ซีซี ", "gear": "", "hack": "x", "brake": "A" * 300}}}, format="json")
        r = APIClient().get("/public/catalog/").data
        self.assertEqual(r["models"][0]["info"]["specs"], {"engine_cc": "157 ซีซี", "brake": "A" * 120})
        self.assertIn(["engine_cc", "ขนาดเครื่องยนต์"], [list(x) for x in r["spec_fields"]])
        inv = client_for(make_user("s2", "emp", permissions={"inventory": True}))
        self.assertEqual(inv.post("/catalog/model-info/", {"brand": "Honda", "model": "PCX160 ABS", "info": {"tagline": "ทดสอบ"}}, format="json").status_code, 200)
        self.assertEqual(inv.post("/site/settings/", {}, format="json").status_code, 403)


class ListedModelTests(BaseTestCase):
    """✅ รุ่นสั่งจอง: พนักงานเพิ่มรุ่นที่ไม่มีในสต็อก → เว็บขึ้น สั่งจอง / มีในสต็อก = พร้อมส่ง"""
    def setUp(self):
        super().setUp()
        self.inv = client_for(make_user("inv", "emp", permissions={"inventory": True}))
        bike("L1", "PCX160", "แดง-ดำ")

    def _models(self):
        return {m["name"]: m for m in APIClient().get("/public/catalog/").data["models"]}

    def test_add_listed_model_shows_preorder(self):
        r = self.inv.post("/catalog/listed-model/", {"brand": "Honda", "model": "Scoopy", "colors": "ขาว, ดำ, ขาว"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["model"]["colors"], ["ขาว", "ดำ"])
        ms = self._models()
        self.assertNotIn("PCX160", ms)  # มีในสต็อกแต่ยังไม่ได้ลง = ไม่ขึ้นเว็บ
        self.assertFalse(ms["Scoopy"]["ready"])
        self.assertEqual([(c["name"], c["ready"]) for c in ms["Scoopy"]["colors"]], [("ขาว", False), ("ดำ", False)])
        self.assertNotIn("price", ms["Scoopy"]["colors"][0])
        self.assertEqual(list(ms), ["Scoopy"])
        listing()
        self.assertEqual(list(self._models()), ["PCX160", "Scoopy"])  # พร้อมส่งขึ้นก่อน
        self.assertTrue(self._models()["PCX160"]["ready"])

    def test_listed_color_on_stock_model_and_becomes_ready(self):
        self.inv.post("/catalog/listed-model/", {"brand": "Honda", "model": "pcx160", "colors": ["ขาว", "แดง-ดำ"]}, format="json")
        m = self._models()["pcx160"]
        self.assertEqual({c["name"]: c["ready"] for c in m["colors"]}, {"แดง-ดำ": True, "ขาว": False})
        self.assertTrue(m["ready"])
        bike("L2", "PCX160", "ขาว")
        self.assertTrue(all(c["ready"] for c in self._models()["pcx160"]["colors"]))

    def test_delete_and_validation(self):
        self.inv.post("/catalog/listed-model/", {"brand": "Yamaha", "model": "Fino", "colors": []}, format="json")
        self.assertEqual(self._models()["Fino"]["colors"][0]["name"], "ไม่ระบุสี")
        r = self.inv.post("/catalog/listed-model/", {"brand": "Yamaha", "model": "fino", "delete": True}, format="json")
        self.assertEqual(r.data["deleted"], 1)
        self.assertNotIn("Fino", self._models())
        self.assertEqual(self.inv.post("/catalog/listed-model/", {"brand": "", "model": "X"}, format="json").status_code, 400)
        self.assertEqual(self.inv.post("/catalog/listed-model/", {"brand": "Honda", "model": "X", "colors": 5}, format="json").status_code, 400)
        no = client_for(make_user("no", "emp", permissions={"sale": True}))
        self.assertEqual(no.post("/catalog/listed-model/", {"brand": "Honda", "model": "X"}, format="json").status_code, 403)
        adm = client_for(make_user("boss", "adm")).get("/catalog/admin/").data
        self.assertEqual(adm["models"], [])
        self.assertEqual(adm["unlisted"], [{"brand": "Honda", "name": "PCX160", "codes": ["WW160"], "count": 1, "colors": ["แดง-ดำ"]}])

    def test_match_stock_by_model_code_with_image(self):
        # ✅ พนักงานเพิ่มรุ่นเอง ชื่อต่างจากสต็อก แต่รหัสรุ่นตรง → รวมเป็นรุ่นเดียว พร้อมส่ง + ใช้ชื่อ/รูปที่เพิ่ม
        r = self.inv.post("/catalog/listed-model/", {"brand": "Honda", "model": "PCX 160 ABS", "codes": "ww160, x9", "colors": "น้ำเงิน", "image_url": "https://img/pcx.png"}, format="json")
        self.assertEqual(r.data["model"]["codes"], ["WW160", "X9"])
        ms = self._models()
        self.assertNotIn("PCX160", ms)
        m = ms["PCX 160 ABS"]
        self.assertTrue(m["ready"])
        self.assertEqual(m["image"], "https://img/pcx.png")
        self.assertEqual({c["name"]: c["ready"] for c in m["colors"]}, {"แดง-ดำ": True, "น้ำเงิน": False})
        self.assertEqual(m["codes"], ["WW160", "X9"])
        self.assertEqual(self.inv.post("/catalog/listed-model/", {"brand": "Honda", "model": "Y", "image_url": "http://x"}, format="json").status_code, 400)
        self.assertEqual(self.inv.post("/catalog/listed-model/", {"brand": "Honda", "model": "Y", "codes": 3}, format="json").status_code, 400)

    def test_clear_migration_only_touches_web_catalog(self):
        # ✅ migration ล้างแคตตาล็อกเว็บ: ลบเฉพาะรุ่น/รูป/รายละเอียดบนเว็บ สต็อกใน POS ไม่หาย
        import importlib
        from django.db import connection
        listing("Honda", "Scoopy", ["ขาว"])
        self.inv.post("/catalog/images/", {"brand": "Honda", "model": "Scoopy", "color": "", "image_url": "https://img/s.png"}, format="json")
        mig = importlib.import_module("api.migrations.0023_clear_web_catalog")
        from types import SimpleNamespace
        mig.clear(None, SimpleNamespace(connection=connection))
        self.assertEqual(self._models(), {})
        self.assertEqual(Bike.objects.count(), 1)
        self.assertEqual([u["name"] for u in client_for(make_user("boss", "adm")).get("/catalog/admin/").data["unlisted"]], ["PCX160"])
