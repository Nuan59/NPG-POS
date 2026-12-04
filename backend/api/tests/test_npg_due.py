"""NPG วันครบกำหนด: วันนี้ = ยังไม่เกิน (ครบกำหนดวันนี้) / เมื่อวาน = เกิน - ใช้เวลาไทย backend กับหน้าเว็บเกณฑ์เดียวกัน"""
from datetime import datetime, timedelta, timezone as dt_tz
from unittest import mock

from api import thaitime
from api.models import NPGAccount

from .helpers import BaseTestCase, client_for, make_npg_account, make_user


class NPGDueDateTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.c = client_for(make_user("staff", "emp"))

    def acc(self, days_from_today):
        a = make_npg_account()
        NPGAccount.objects.filter(pk=a.pk).update(next_payment_date=thaitime.today() + timedelta(days=days_from_today),
                                                  status="active")
        return self.c.get(f"/npg/accounts/{a.pk}/").data

    def test_due_today_is_not_overdue(self):
        d = self.acc(0)
        self.assertFalse(d["is_overdue"])
        self.assertEqual(d["days_until_payment"], 0)
        self.assertEqual(d["estimated_late_fee"], 0)

    def test_yesterday_is_overdue(self):
        self.assertTrue(self.acc(-1)["is_overdue"])
        self.assertFalse(self.acc(1)["is_overdue"])

    def test_summary_counts_by_date(self):
        self.acc(0)
        self.acc(-2)
        self.assertEqual(self.c.get("/npg/accounts/summary/").data["overdue_accounts"], 1)

    def test_thai_date_before_7am(self):
        # 2026-12-01 23:30 UTC = 2026-12-02 06:30 เวลาไทย → วันนี้ของร้านคือ 2 ธ.ค.
        fake = datetime(2026, 12, 1, 23, 30, tzinfo=dt_tz.utc)
        with mock.patch("django.utils.timezone.now", return_value=fake):
            self.assertEqual(str(thaitime.today()), "2026-12-02")
