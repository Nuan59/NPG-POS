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
        self.assertEqual((m["name"], m["price_from"], m["price_to"]), ("PCX160", 89000.0, 91000.0))
        self.assertEqual([c["name"] for c in m["colors"]], ["แดง-ดำ", "ขาว"])
        self.assertEqual(m["colors"][0]["swatch"], ["#c8102e", "#141414"])
        text = str(r.data)
        for secret in ("C1", "ABC", "70000", "count"):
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
