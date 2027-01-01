"""แคตตาล็อกหน้าร้าน"""
from rest_framework.test import APIClient

from api.models import Bike

from .helpers import BaseTestCase, client_for, make_customer, make_order, make_user


def bike(chassi, name="PCX160", color="แดง-ดำ", price=89000, **kw):
    return Bike.objects.create(model_name=name, model_code="WW160", chassi=chassi, color=color, brand="Honda",
                               category=kw.pop("category", "new"), sale_price=price, wholesale_price="ABC",
                               wholesale_price_net=70000, **kw)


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

    def test_only_adm_manages(self):
        self.assertEqual(client_for(self.staff).get("/catalog/admin/").status_code, 403)
        self.assertEqual(client_for(self.staff).post("/catalog/images/", {"brand": "Honda", "model": "X", "image_url": "https://a"}, format="json").status_code, 403)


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
        r = client_for(make_user("s1", "emp")).post("/catalog/brand-fetch/", {"brand": "Yamaha", "model": "NMAX"}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_auto_fill_only_missing_yamaha(self):
        from api import catalog
        Bike.objects.create(model_name="NMAX", model_code="X", chassi="Y2", color="แดง", brand="Yamaha", category="new", sale_price=84000)
        Bike.objects.create(model_name="PCX160", model_code="X", chassi="H2", color="แดง", brand="Honda", category="new", sale_price=90000)
        catalog._auto_tried.clear()
        todo = catalog.pending_auto(catalog.build())
        self.assertEqual(todo, [("Yamaha", "NMAX", ["แดง"])])
        self.assertEqual(catalog.pending_auto(catalog.build()), [])  # ไม่ลองซ้ำใน 6 ชม.
        self.assertEqual(catalog.auto_fill_one(*todo[0]), ["", "แดง"])
        imgs = {k[2]: v for k, v in catalog.images().items()}
        self.assertIn("super-red/0.png", imgs["แดง"]["image_url"])
