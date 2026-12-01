"""แก้ใบขาย (PATCH) ส่งมาบางช่อง → ช่องอื่นต้องไม่ถูกล้าง (เดิม notes/ประเภทการซื้อ/ส่วนลด/ดาวน์/ค่าใช้จ่าย หาย)"""
from api.models import AdditionalFee, Order

from .helpers import BaseTestCase, client_for, make_order, make_user


class OrderPartialUpdateTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.admin = make_user("boss", "adm")
        self.order = make_order(notes="เดิม", payment_method="Cathay", discount=500, down_payment=10000,
                                registration_expiry_date="2027-01-01")
        fee = AdditionalFee.objects.create(description="ค่าจดทะเบียน", amount=1500)
        self.order.additional_fees.add(fee)

    def patch(self, body):
        return client_for(self.admin).patch(f"/order/{self.order.id}/", body, format="json")

    def test_patch_notes_only_keeps_everything_else(self):
        r = self.patch({"notes": "แก้หมายเหตุ"})
        self.assertEqual(r.status_code, 200, r.content)
        o = Order.objects.get(pk=self.order.id)
        self.assertEqual(o.notes, "แก้หมายเหตุ")
        self.assertEqual((o.payment_method, float(o.discount), float(o.down_payment)), ("Cathay", 500, 10000))
        self.assertEqual(str(o.registration_expiry_date), "2027-01-01")
        self.assertEqual([f.description for f in o.additional_fees.all()], ["ค่าจดทะเบียน"])
        self.assertEqual(float(o.total), 1500 + 10000 - 500)

    def test_empty_patch_changes_nothing(self):
        self.assertEqual(self.patch({}).status_code, 200)
        o = Order.objects.get(pk=self.order.id)
        self.assertEqual((o.notes, o.payment_method, o.additional_fees.count()), ("เดิม", "Cathay", 1))

    def test_full_form_still_replaces(self):
        r = self.patch({"notes": "", "paymentMethod": "เงินสด", "discount": 0, "downPayment": 0,
                        "additionalFees": [{"description": "พรบ", "amount": 700}], "registration_expiry_date": None})
        self.assertEqual(r.status_code, 200, r.content)
        o = Order.objects.get(pk=self.order.id)
        self.assertEqual((o.payment_method, [f.description for f in o.additional_fees.all()]), ("เงินสด", ["พรบ"]))
        self.assertIsNone(o.registration_expiry_date)
        self.assertEqual(float(o.total), 700)

    def test_bad_values_400(self):
        self.assertEqual(self.patch({"discount": "abc"}).status_code, 400)
        self.assertEqual(self.patch({"additionalFees": "oops"}).status_code, 400)
        self.assertEqual(Order.objects.get(pk=self.order.id).additional_fees.count(), 1)
