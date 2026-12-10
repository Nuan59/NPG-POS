"""
ลบแถว "ส่งเงิน" ในหน้า รายรับ-รายจ่าย ต้องยกเลิกการส่งเงินด้วยเสมอ (เงินกลับลิ้นชัก + รายการกลับไปค้างส่ง)
ไม่ว่าแถวนั้นเกิดจาก: รับครบ (แถวรายรายการ) / รับยอดไม่ตรง (แถวเดียว) / ใบแบบเก่า
"""
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from api import thaitime
from api.models.CashHandover import CashHandover, CashHandoverConfig, CashHandoverItem
from api.models.Cashflow import CashflowEntry

from .helpers import BaseTestCase, client_for, make_npg_account, make_user


class DeleteSentRowCancelsHandoverTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        CashHandoverConfig.objects.create(start_at=timezone.now() - timedelta(days=1))
        self.staff = make_user("staff", "emp")
        self.admin = make_user("boss", "adm")
        self.s, self.a = client_for(self.staff), client_for(self.admin)
        self.pids = []
        for _ in range(2):
            acc = make_npg_account(installment_amount=1000)
            r = self.s.post(f"/npg/accounts/{acc.id}/record_payment/",
                            {"amount_paid": 1000, "payment_method": "เงินสด", "late_fee": 0}, format="json")
            self.pids.append(r.data["payment_id"])

    def send(self):
        items = [{"source": "npg_payment", "source_id": p} for p in self.pids]
        return self.s.post("/cash-handover/send-now/", {"items": items}, format="json").data

    def sent_rows(self):
        return list(CashflowEntry.objects.filter(section="cash", sent__gt=0))

    def delete_rows(self, rows):
        today = str(thaitime.today())
        keep = [{"id": e.id, "description": e.description, "sent": float(e.sent)} for e in CashflowEntry.objects.filter(
            date=today, section="cash").exclude(id__in=[r.id for r in rows])]
        r = self.a.post("/cashflow/save_day/", {"date": today, "cashRows": keep, "transferRows": [],
                                                "deletedCashIds": [r.id for r in rows]}, format="json")
        self.assertEqual(r.status_code, 200, r.content)

    def unsent_ids(self):
        return {r["source_id"] for r in self.s.get("/cash-handover/unsent/").data}

    def test_full_receive_delete_one_item_row(self):
        h = self.send()
        self.a.post(f"/cash-handover/{h['id']}/receive/", {}, format="json")
        rows = self.sent_rows()
        self.assertEqual(len(rows), 2)
        self.delete_rows(rows[:1])
        self.assertEqual(len(self.sent_rows()), 1)
        self.assertEqual(len(self.unsent_ids()), 1)  # รายการนั้นกลับไปค้างส่ง
        self.assertEqual(CashHandover.objects.get(pk=h["id"]).total, Decimal("1000"))

    def test_full_receive_delete_all_rows_removes_handover(self):
        h = self.send()
        self.a.post(f"/cash-handover/{h['id']}/receive/", {}, format="json")
        self.delete_rows(self.sent_rows())
        self.assertFalse(CashHandover.objects.filter(pk=h["id"]).exists())
        self.assertEqual(self.unsent_ids(), set(self.pids))

    def test_mismatch_single_row_delete_cancels_handover(self):
        """รับยอดไม่ตรง = แถวส่งเงินแถวเดียว (ไม่มี auto_source) - เดิมลบแล้วใบยังค้างเป็น 'รับแล้ว'"""
        h = self.send()
        self.a.post(f"/cash-handover/{h['id']}/receive/", {"received_amount": 1500}, format="json")
        rows = self.sent_rows()
        self.assertEqual(len(rows), 1)
        self.delete_rows(rows)
        self.assertFalse(CashHandover.objects.filter(pk=h["id"]).exists())
        self.assertFalse(CashHandoverItem.objects.exists())
        self.assertEqual(self.unsent_ids(), set(self.pids))
        self.assertEqual(self.sent_rows(), [])

    def test_staff_cannot_delete_sent_row(self):
        h = self.send()
        self.a.post(f"/cash-handover/{h['id']}/receive/", {}, format="json")
        rows = self.sent_rows()
        today = str(thaitime.today())
        self.s.post("/cashflow/save_day/", {"date": today, "cashRows": [], "transferRows": [],
                                            "deletedCashIds": [r.id for r in rows]}, format="json")
        self.assertEqual(len(self.sent_rows()), 2)

    def test_mismatch_row_edit_updates_handover(self):
        h = self.send()
        self.a.post(f"/cash-handover/{h['id']}/receive/", {"received_amount": 1500}, format="json")
        row = self.sent_rows()[0]
        today = str(thaitime.today())
        r = self.a.post("/cashflow/save_day/", {"date": today, "transferRows": [], "cashRows": [
            {"id": row.id, "description": row.description, "sent": 2000}]}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        hh = CashHandover.objects.get(pk=h["id"])
        self.assertEqual((hh.received_amount, hh.status), (Decimal("2000"), "received"))

    def test_staff_cannot_change_saved_row_via_api(self):
        today = str(thaitime.today())
        r = self.s.post("/cashflow/save_day/", {"date": today, "transferRows": [],
                                                "cashRows": [{"description": "ขายของ", "income": 100}]}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        e = CashflowEntry.objects.get(description="ขายของ")
        r = self.s.post("/cashflow/save_day/", {"date": today, "transferRows": [],
                                                "cashRows": [{"id": e.id, "description": "ขายของ", "income": 1}]}, format="json")
        self.assertEqual(r.status_code, 403)
        r = self.s.post("/cashflow/save_day/", {"date": today, "transferRows": [], "cashRows": [],
                                                "deletedCashIds": [e.id]}, format="json")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(CashflowEntry.objects.get(pk=e.id).income, Decimal("100"))
        # บันทึกซ้ำแบบเดิม (auto-save) ยังผ่าน
        r = self.s.post("/cashflow/save_day/", {"date": today, "transferRows": [],
                                                "cashRows": [{"id": e.id, "description": "ขายของ", "income": 100}]}, format="json")
        self.assertEqual(r.status_code, 200)
