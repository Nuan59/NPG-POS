"""แท็บ อื่นๆ: ลูกค้าขาจรไม่ต้องเลือกลูกค้า/รถ + ส่วนลดงานบริการ (ยอดสุทธิ = รวม - ส่วนลด)"""
from decimal import Decimal

from api.models.Cashflow import CashflowEntry
from api.models.ServiceRecord import ServiceRecord

from .helpers import BaseTestCase, client_for, make_customer, make_user


class ServiceWalkInTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.c = client_for(make_user("staff", "emp"))

    def post(self, **kw):
        body = {"transaction_type": "อื่นๆ", "transaction_type_detail": "ขายหมวกกันน็อค", "payment_type": "เงินสด",
                "items": [{"description": "หมวกกันน็อค", "amount": 900}, {"description": "ถุงมือ", "amount": 100}]}
        body.update(kw)
        return self.c.post("/service/", body, format="json")

    def test_other_without_customer_or_bike(self):
        r = self.post()
        self.assertEqual(r.status_code, 201, r.content)
        rec = ServiceRecord.objects.get(pk=r.data["data"])
        self.assertIsNone(rec.customer)
        self.assertIsNone(rec.bike)
        self.assertEqual(rec.total, 1000)
        income = CashflowEntry.objects.get(auto_source="service", auto_source_id=rec.id)
        self.assertIn("ลูกค้าหน้าร้าน", income.description)

    def test_other_with_customer_no_bike(self):
        r = self.post(customer=make_customer().id)
        self.assertEqual(r.status_code, 201, r.content)

    def test_discount_makes_net_total(self):
        r = self.post(discount=150)
        self.assertEqual(r.status_code, 201, r.content)
        rec = ServiceRecord.objects.get(pk=r.data["data"])
        self.assertEqual(rec.total, 850)
        self.assertEqual(rec.items[-1], {"description": "ส่วนลด", "amount": -150.0, "discount": True})
        income = CashflowEntry.objects.get(auto_source="service", auto_source_id=rec.id)
        self.assertEqual(income.income, Decimal("850.00"))

    def test_discount_validation(self):
        for bad in (1000, 5000, -5, "abc"):
            r = self.post(discount=bad)
            self.assertEqual(r.status_code, 400, (bad, r.content))
        self.assertEqual(ServiceRecord.objects.count(), 0)

    def test_split_payment_uses_net_total(self):
        r = self.post(discount=200, payment_type="แบ่งจ่าย", transfer_bank="กสิกร", cash_amount=900)
        self.assertEqual(r.status_code, 400)  # เงินสด 900 ≥ ยอดสุทธิ 800
        r = self.post(discount=200, payment_type="แบ่งจ่าย", transfer_bank="กสิกร", cash_amount=500)
        self.assertEqual(r.status_code, 201, r.content)

    def test_repair_still_requires_customer(self):
        r = self.post(transaction_type="ซ่อม")
        self.assertEqual(r.status_code, 400)
