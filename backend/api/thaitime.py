"""✅ วันที่ของร้าน = เวลาไทย (server ตั้งเป็น UTC → 00:00-07:00 ไทย "วันนี้" จะกลายเป็นเมื่อวาน)"""
from zoneinfo import ZoneInfo

from django.utils import timezone

BKK = ZoneInfo("Asia/Bangkok")


def today():
    return timezone.localtime(timezone.now(), BKK).date()
