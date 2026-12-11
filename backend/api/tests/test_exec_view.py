"""ลิงก์ผู้บริหาร: adm สร้าง/เปลี่ยนลิงก์ได้คนเดียว / ลิงก์ถูก = ดูได้ไม่ต้องล็อกอิน / ลิงก์ผิด/เก่า = ไม่เห็นอะไร"""
from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APIClient

from api.models.CashHandover import CashHandoverConfig

from .helpers import BaseTestCase, client_for, make_npg_account, make_user


class ExecViewTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        CashHandoverConfig.objects.create(start_at=timezone.now() - timedelta(days=1))
        self.admin = make_user("boss", "adm", name="เจ้าของ")
        self.staff = make_user("staff", "emp", name="น้องเอ")
        self.mon = make_user("checker", "mon")

    def token(self):
        r = client_for(self.admin).get("/exec-link/")
        self.assertEqual(r.status_code, 200)
        return r.data["token"]

    def test_only_adm_gets_link(self):
        for u in (self.staff, self.mon):
            self.assertEqual(client_for(u).get("/exec-link/").status_code, 403)
            self.assertIn(client_for(u).post("/exec-link/reset/").status_code, (403,))
        self.assertEqual(APIClient().get("/exec-link/").status_code, 401)

    def test_link_is_stable_until_reset(self):
        t1 = self.token()
        self.assertEqual(self.token(), t1)
        r = client_for(self.admin).post("/exec-link/reset/")
        t2 = r.data["token"]
        self.assertNotEqual(t1, t2)
        anon = APIClient()
        self.assertEqual(anon.get(f"/exec-view/{t1}/").status_code, 404)  # ลิงก์เก่าใช้ไม่ได้
        self.assertEqual(anon.get(f"/exec-view/{t2}/").status_code, 200)

    def test_wrong_token_shows_nothing(self):
        self.token()
        r = APIClient().get("/exec-view/wrong/")
        self.assertEqual(r.status_code, 404)
        self.assertNotIn("sales", r.data)

    def test_summary_without_login_shows_money_and_handover(self):
        t = self.token()
        acc = make_npg_account(installment_amount=3000)
        p = client_for(self.staff).post(f"/npg/accounts/{acc.id}/record_payment/",
                                        {"amount_paid": 3000, "payment_method": "เงินสด", "late_fee": 0}, format="json")
        anon = APIClient()
        d = anon.get(f"/exec-view/{t}/").data
        self.assertEqual(d["unsent"]["total"], 3000)
        self.assertEqual(d["unsent"]["by_person"][0]["name"], "น้องเอ")
        self.assertEqual(d["cash"]["income"], 3000)

        h = client_for(self.staff).post("/cash-handover/send-now/",
                                        {"items": [{"source": "npg_payment", "source_id": p.data["payment_id"]}]},
                                        format="json").data
        d = anon.get(f"/exec-view/{t}/").data
        self.assertEqual(len(d["handovers_pending"]), 1)
        self.assertEqual(d["unsent"]["total"], 0)

        client_for(self.admin).post(f"/cash-handover/{h['id']}/receive/", {}, format="json")
        d = anon.get(f"/exec-view/{t}/").data
        row = d["handovers"][0]
        self.assertEqual((row["sender"], row["status"], row["received_amount"]), ("น้องเอ", "received", 3000))
        self.assertEqual(d["cash"]["sent"], 3000)
        self.assertEqual(d["handovers_pending"], [])

    def test_no_customer_private_fields(self):
        t = self.token()
        make_npg_account()
        body = str(APIClient().get(f"/exec-view/{t}/").data)
        for key in ("phone", "address", "id_card", "cost"):
            self.assertNotIn(key, body)

    def test_bad_date(self):
        t = self.token()
        self.assertEqual(APIClient().get(f"/exec-view/{t}/?date=xx").status_code, 400)
        self.assertEqual(APIClient().get(f"/exec-view/{t}/?date=2025-01-31").status_code, 200)
