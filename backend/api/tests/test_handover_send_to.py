"""ส่งเงิน: พนักงานเลือกว่าส่งให้ adm คนไหน / adm คนอื่นรับแทนได้ / ขึ้นว่าใครรับทุกที่"""
from datetime import timedelta

from django.utils import timezone

from api.models.CashHandover import CashHandover, CashHandoverConfig
from api.models.Cashflow import CashflowEntry

from .helpers import BaseTestCase, client_for, make_npg_account, make_user


class SendToTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        CashHandoverConfig.objects.create(start_at=timezone.now() - timedelta(days=1))
        self.staff = make_user("staff", "emp", name="น้องเอ")
        self.boss = make_user("boss", "adm", name="เจ้าของ")
        self.wife = make_user("wife", "adm", name="เจ้าของร่วม")
        acc = make_npg_account(installment_amount=3000)
        p = client_for(self.staff).post(f"/npg/accounts/{acc.id}/record_payment/",
                                        {"amount_paid": 3000, "payment_method": "เงินสด", "late_fee": 0}, format="json")
        self.item = {"source": "npg_payment", "source_id": p.data["payment_id"]}

    def send(self, **extra):
        return client_for(self.staff).post("/cash-handover/send-now/", {"items": [self.item], **extra}, format="json")

    def test_receivers_lists_adm_only(self):
        r = client_for(self.staff).get("/cash-handover/receivers/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual({x["username"] for x in r.data}, {"boss", "wife"})

    def test_must_pick_when_many_adm(self):
        r = self.send()
        self.assertEqual(r.status_code, 400)
        self.assertIn("ส่งเงินให้ใคร", r.data["error"])
        self.assertEqual(self.send(send_to="staff").status_code, 400)  # ไม่ใช่ adm
        self.assertEqual(CashHandover.objects.count(), 0)

    def test_submit_also_needs_pick(self):
        c = client_for(self.staff)
        self.assertEqual(c.post("/cash-handover/submit/", {"items": [self.item]}, format="json").status_code, 400)
        r = c.post("/cash-handover/submit/", {"items": [self.item], "send_to": "wife"}, format="json")
        self.assertEqual((r.status_code, r.data["send_to_name"]), (201, "เจ้าของร่วม"))

    def test_chosen_adm_receives(self):
        h = self.send(send_to="wife").data
        self.assertEqual((h["send_to"], h["send_to_name"]), ("wife", "เจ้าของร่วม"))
        self.assertEqual(client_for(self.wife).get("/cash-handover/summary/").data["pending_to_me"], 1)
        self.assertEqual(client_for(self.boss).get("/cash-handover/summary/").data["pending_to_me"], 0)
        r = client_for(self.wife).post(f"/cash-handover/{h['id']}/receive/", {}, format="json")
        self.assertEqual(r.data["received_by"], "เจ้าของร่วม")
        row = CashflowEntry.objects.get(auto_source="handover")
        self.assertIn("น้องเอ → เจ้าของร่วม", row.description)  # ขึ้นว่าใครรับในรายรับ-รายจ่าย
        self.assertNotIn("รับแทน", row.description)

    def test_other_adm_can_receive_on_behalf(self):
        h = self.send(send_to="wife").data
        r = client_for(self.boss).post(f"/cash-handover/{h['id']}/receive/", {}, format="json")
        self.assertEqual((r.status_code, r.data["received_by"], r.data["send_to_name"]), (200, "เจ้าของ", "เจ้าของร่วม"))
        row = CashflowEntry.objects.get(auto_source="handover")
        self.assertIn("น้องเอ → เจ้าของ (รับแทน เจ้าของร่วม)", row.description)

    def test_mismatch_row_shows_receiver(self):
        h = self.send(send_to="boss").data
        client_for(self.boss).post(f"/cash-handover/{h['id']}/receive/", {"received_amount": 2500}, format="json")
        row = CashflowEntry.objects.get(pk=CashHandover.objects.get(pk=h["id"]).cashflow_entry_id)
        self.assertIn("น้องเอ → เจ้าของ", row.description)

    def test_single_adm_no_pick_needed(self):
        self.wife.delete()
        h = self.send().data
        self.assertEqual(h["send_to"], "boss")


class AdmSalesMustBeSentTests(BaseTestCase):
    """adm ขายเองก็ขึ้นค้างส่ง (นับตั้งแต่ ADM_UNSENT_FROM) / ส่งให้ใครก็ได้ / ส่งให้ตัวเอง = รับทันที"""

    def setUp(self):
        super().setUp()
        from datetime import timedelta
        from django.utils import timezone
        from api.models.CashHandover import CashHandoverConfig
        CashHandoverConfig.objects.create(start_at=timezone.now() - timedelta(days=400))
        self.jaiko = make_user("jaiko", "adm", name="Jaiko")
        self.nuan = make_user("nuan", "adm", name="Nuan")
        self.ko = make_user("ko", "mon", name="โก๊")

    def pay(self, user, amount=3000):
        acc = make_npg_account(installment_amount=amount)
        r = client_for(user).post(f"/npg/accounts/{acc.id}/record_payment/",
                                  {"amount_paid": amount, "payment_method": "เงินสด", "late_fee": 0}, format="json")
        return r.data["payment_id"]

    def test_adm_unsent_shows_for_owner_and_overview(self):
        self.pay(self.jaiko)
        own = client_for(self.jaiko).get("/cash-handover/unsent/").data
        self.assertEqual(len(own), 1)
        groups = client_for(self.nuan).get("/cash-handover/unsent/", {"all": 1}).data
        self.assertEqual([g["name"] for g in groups], ["Jaiko"])
        # ✅ adm อีกคนเห็นค้างส่งของ Jaiko ด้วย (ลิ้นชักเดียวกัน) พร้อมบอกว่าเป็นของใคร
        other = client_for(self.nuan).get("/cash-handover/unsent/").data
        self.assertEqual([(r["username"], r["owner_name"]) for r in other], [("jaiko", "Jaiko")])

    def test_old_adm_cash_not_pulled_in(self):
        from datetime import timedelta
        from api.models import NPGPayment
        from api.views.CashHandoverViewSet import ADM_UNSENT_FROM
        pid = self.pay(self.jaiko)
        NPGPayment.objects.filter(pk=pid).update(created_at=ADM_UNSENT_FROM - timedelta(days=1))
        self.assertEqual(client_for(self.jaiko).get("/cash-handover/unsent/").data, [])

    def send(self, user, pid, to):
        return client_for(user).post("/cash-handover/send-now/",
                                     {"items": [{"source": "npg_payment", "source_id": pid}], "send_to": to}, format="json")

    def test_adm_send_to_self_received_now(self):
        r = self.send(self.jaiko, self.pay(self.jaiko), "jaiko")
        self.assertEqual(r.status_code, 201, r.content)
        h = CashHandover.objects.get(pk=r.data["id"])
        self.assertEqual((h.status, h.received_by), ("received", "Jaiko"))
        self.assertEqual(client_for(self.jaiko).get("/cash-handover/unsent/").data, [])

    def test_adm_send_to_other_adm_or_auditor_waits(self):
        for to in ("nuan", "ko"):
            r = self.send(self.jaiko, self.pay(self.jaiko), to)
            self.assertEqual(r.status_code, 201, r.content)
            self.assertEqual(CashHandover.objects.get(pk=r.data["id"]).status, "pending")

    def test_other_adm_can_send_jaiko_sale_staff_cannot(self):
        pid = self.pay(self.jaiko)
        staff = make_user("emp1", "emp", name="เอ")
        self.assertEqual(client_for(staff).get("/cash-handover/unsent/").data, [])
        self.assertEqual(self.send(staff, pid, "nuan").status_code, 409)
        r = self.send(self.nuan, pid, "ko")
        self.assertEqual(r.status_code, 201, r.content)
        h = CashHandover.objects.get(pk=r.data["id"])
        self.assertEqual((h.created_by_username, h.send_to, h.status), ("nuan", "ko", "pending"))
        self.assertEqual(client_for(self.jaiko).get("/cash-handover/unsent/").data, [])
