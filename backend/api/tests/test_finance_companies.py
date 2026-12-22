"""ไฟแนนซ์: เติมรายชื่อเอง / เฉพาะ adm แก้ / ชื่อที่มีการขายเปลี่ยน-ลบไม่ได้ / ใบกำกับภาษีขายไฟแนนซ์ออกในนามไฟแนนซ์"""
from api import finance_companies as fc
from api.models import Bike

from .helpers import BaseTestCase, client_for, make_order, make_user


class FinanceCompanyTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.admin = make_user("boss", "adm")
        self.staff = make_user("staff", "emp")
        self.a = client_for(self.admin)
        self.s = client_for(self.staff)

    def names(self, client=None, **q):
        return [r["name"] for r in (client or self.s).get("/finance-companies/", q).data]

    def test_seeds_defaults_and_used_names_not_npg(self):
        make_order(payment_method="กรุงศรี ออโต้", finance_provider="กรุงศรี ออโต้")
        make_order(payment_method="NPG", finance_provider="NPG")
        names = self.names()
        self.assertEqual(names[:2], ["Cathay", "ทรัพย์สยาม"])
        self.assertIn("กรุงศรี ออโต้", names)
        self.assertNotIn("NPG", names)
        self.assertNotIn("เงินสด", names)
        self.assertEqual(len(names), len(set(names)))  # เรียกซ้ำไม่เพิ่มซ้ำ
        self.assertEqual(self.names(), names)

    def test_only_admin_edits(self):
        self.assertEqual(self.s.post("/finance-companies/", {"name": "ใหม่"}, format="json").status_code, 403)
        r = self.a.post("/finance-companies/", {"name": "ใหม่", "tax_id": "0-1055-12345-67-8"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.data["tax_id"], "0105512345678")
        self.assertEqual(self.a.post("/finance-companies/", {"name": "ใหม่"}, format="json").status_code, 400)
        self.assertEqual(self.a.post("/finance-companies/", {"name": "NPG"}, format="json").status_code, 400)
        self.assertEqual(self.a.patch(f"/finance-companies/{r.data['id']}/", {"tax_id": "123"}, format="json").status_code, 400)
        self.assertEqual(self.s.patch(f"/finance-companies/{r.data['id']}/", {"phone": "1"}, format="json").status_code, 403)

    def test_name_locked_once_used_and_hide_inactive(self):
        self.names()
        cathay = fc.find("Cathay")
        make_order(payment_method="Cathay", finance_provider="Cathay")
        url = f"/finance-companies/{cathay['id']}/"
        self.assertEqual(self.a.patch(url, {"name": "Cathay2"}, format="json").status_code, 400)
        self.assertEqual(self.a.delete(url).status_code, 400)
        r = self.a.patch(url, {"legal_name": "บริษัท คาเธย์ จำกัด", "is_active": False}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertNotIn("Cathay", self.names(active="1"))
        self.assertIn("Cathay", self.names())

    def test_delete_unused(self):
        r = self.a.post("/finance-companies/", {"name": "ลบได้"}, format="json")
        self.assertEqual(self.a.delete(f"/finance-companies/{r.data['id']}/").status_code, 204)
        self.assertNotIn("ลบได้", self.names())

    def _tax_defaults(self, **order_kw):
        order = make_order(sale_price=50000, **order_kw)
        order.bikes.add(Bike.objects.create(model_name="Wave", model_code="X", chassi=f"CH-{order_kw}", sold=True))
        return self.a.get("/tax-invoices/", {"order": order.id}).data["defaults"]

    def test_tax_invoice_prefills_finance(self):
        self.names()
        cathay = fc.find("Cathay")
        self.a.patch(f"/finance-companies/{cathay['id']}/", {
            "legal_name": "บริษัท คาเธย์ จำกัด", "tax_id": "0105512345678", "branch": "สำนักงานใหญ่",
            "address": "1 ถนนสีลม กรุงเทพ"}, format="json")
        d = self._tax_defaults(payment_method="Cathay", finance_provider="Cathay")
        self.assertEqual(d["buyer_name"], "บริษัท คาเธย์ จำกัด")
        self.assertEqual(d["buyer_tax_id"], "0105512345678")
        self.assertTrue(d["finance_company"]["tax_ready"])
        self.assertEqual(d["customer_buyer"]["buyer_name"], "ลูกค้าทดสอบ")

    def test_tax_invoice_npg_and_cash_use_customer(self):
        for kw in ({"payment_method": "NPG", "finance_provider": "NPG"}, {"payment_method": "เงินสด"}):
            d = self._tax_defaults(**kw)
            self.assertIsNone(d["finance_company"])
            self.assertEqual(d["buyer_name"], "ลูกค้าทดสอบ")
