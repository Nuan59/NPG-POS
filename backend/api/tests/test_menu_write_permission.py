"""
🔒 พนักงานที่ปิดเมนู → เพิ่ม/แก้ (POST/PUT/PATCH) ข้อมูลเมนูนั้นผ่าน API ไม่ได้
✅ แต่ flow ข้ามเมนูจากกล่องรายการสั่งซื้อยังทำงาน: งานซ่อมลงทะเบียนรถลูกค้า / ขายรถแก้ราคารถ / ขายรถสร้างใบขาย
"""
from api.models import Bike, Customer

from .helpers import BaseTestCase, client_for, make_customer, make_npg_account, make_order, make_user


def only(*keys):
    return {k: (k in keys) for k in ("sale", "customer", "inventory", "storage", "gifts", "parts", "npg",
                                      "cashflow", "registration", "board", "reports", "service_history")}


class MenuWritePermissionTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.customer = make_customer()
        self.bike = Bike.objects.create(model_name="Wave", model_code="W1", chassi="CH-W", sale_price=40000)
        self.acc = make_npg_account(installment_amount=3000)

    def test_locked_staff_cannot_add_or_edit(self):
        c = client_for(make_user("locked", "emp", permissions=only()))
        attempts = [
            ("post", "/customers/", {"name": "x"}),
            ("patch", f"/customers/{self.customer.id}/", {"name": "แก้ชื่อ"}),
            ("patch", f"/inventory/{self.bike.id}/", {"sale_price": 1}),
            ("post", f"/npg/accounts/{self.acc.id}/record_payment/", {"amount_paid": 3000, "payment_method": "เงินสด"}),
            ("post", "/cashflow/save_day/", {"date": "2026-12-01", "cashRows": [], "transferRows": []}),
            ("post", "/parts/", {"name": "ผ้าเบรก"}),
            ("post", "/order/", {"customer": self.customer.id}),
        ]
        for method, url, body in attempts:
            r = getattr(c, method)(url, body, format="json")
            self.assertEqual(r.status_code, 403, f"{method} {url} → {r.status_code}")
        self.assertEqual(Customer.objects.get(pk=self.customer.id).name, "ลูกค้าทดสอบ")
        self.assertEqual(float(Bike.objects.get(pk=self.bike.id).sale_price), 40000)

    def test_menu_owner_can_write(self):
        c = client_for(make_user("npgstaff", "emp", permissions=only("npg")))
        r = c.post(f"/npg/accounts/{self.acc.id}/record_payment/",
                   {"amount_paid": 3000, "payment_method": "เงินสด", "late_fee": 0}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(c.patch(f"/customers/{self.customer.id}/", {"name": "x"}, format="json").status_code, 403)

    def test_cross_menu_service_registers_customer_bike(self):
        """งานซ่อม (ไม่มีสิทธิ์สินค้า) ลงทะเบียนรถของลูกค้าได้ แต่เพิ่มรถเข้าสต็อกขายไม่ได้"""
        c = client_for(make_user("mech", "emp", permissions=only()))
        r = c.post("/inventory/", {"model_name": "Click", "model_code": "C1", "chassi": "CH-OWN", "category": "customer_owned",
                                   "brand": "Honda", "color": "แดง"}, format="json")
        self.assertNotEqual(r.status_code, 403, r.content)
        r = c.post("/inventory/", {"model_name": "Click", "model_code": "C1", "chassi": "CH-NEW", "category": "new"}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_cross_menu_sale_edits_bike_price(self):
        """ตะกร้าขาย (สิทธิ์ขาย ไม่มีสิทธิ์สินค้า) แก้ราคารถได้"""
        c = client_for(make_user("seller", "emp", permissions=only("sale")))
        r = c.patch(f"/inventory/{self.bike.id}/", {"sale_price": 39000}, format="json")
        self.assertNotEqual(r.status_code, 403, r.content)

    def test_not_listed_routes_unchanged(self):
        """งานซ่อม / ส่งเงิน / งาน ไม่ผูกเมนู - พนักงานที่ปิดทุกเมนูยังใช้ได้ (ไม่โดน 403 จากชั้นนี้)"""
        c = client_for(make_user("locked2", "emp", permissions=only()))
        r = c.post("/service/", {"transaction_type": "ซ่อม", "customer": self.customer.id, "payment_type": "เงินสด",
                                 "items": [{"description": "ค่าแรง", "amount": 100}]}, format="json")
        self.assertNotEqual(r.status_code, 403)
        self.assertNotEqual(c.post("/cash-handover/send-now/", {"items": []}, format="json").status_code, 403)

    def test_admin_unaffected(self):
        c = client_for(make_user("boss", "adm"))
        self.assertNotEqual(c.patch(f"/customers/{self.customer.id}/", {"name": "x"}, format="json").status_code, 403)
