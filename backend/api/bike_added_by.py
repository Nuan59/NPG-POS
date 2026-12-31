"""
✅ ใครเพิ่มรถเข้าสต็อก (ขึ้น "เพิ่มโดย X · วันที่" เหมือน "ขายโดย")
- บันทึกตอนเพิ่มรถทีละคัน / นำเข้าจากไฟล์
- รถที่เพิ่มก่อนมีระบบนี้: ดึงชื่อจากบันทึกการทำงานเก่า (จับเลขตัวถังในข้อมูลที่ส่งมา) เท่าที่หาได้ ครั้งเดียวตอนสร้างตาราง
ตารางสร้างเองตอนใช้ครั้งแรก (raw SQL ไม่ผ่าน migration)
"""
import re
import threading
import traceback
from datetime import datetime
from zoneinfo import ZoneInfo

from django.db import connection

TABLE = "bike_added_by"
_ready = False
_lock = threading.Lock()


def _ts():
    return "TIMESTAMPTZ" if connection.vendor == "postgresql" else "TIMESTAMP"


def ensure_tables():
    global _ready
    if _ready:
        return
    with _lock:
        if _ready:
            return
        with connection.cursor() as c:
            c.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE} (
                    bike_id BIGINT PRIMARY KEY,
                    username VARCHAR(150) NOT NULL DEFAULT '',
                    name VARCHAR(255) NOT NULL DEFAULT '',
                    added_at {_ts()} NULL,
                    how VARCHAR(20) NOT NULL DEFAULT ''
                )
            """)
            c.execute(f"SELECT COUNT(*) FROM {TABLE}")
            empty = c.fetchone()[0] == 0
        _ready = True
        if empty:
            try:
                _backfill_from_log()
            except Exception:
                traceback.print_exc()  # หาย้อนหลังไม่ได้ก็ไม่เป็นไร


CHASSI_RE = re.compile(r'"chassis?"\s*:\s*"([^"]+)"')


def _backfill_from_log():
    from api import activity
    from api.models import Bike
    activity.ensure_table()
    with connection.cursor() as c:
        c.execute(
            f"""SELECT username, user_name, created_at, payload, action FROM {activity.TABLE}
                WHERE action IN ('เพิ่มรถเข้าสต็อก', 'นำเข้าสต็อกรถ') AND status < 300
                ORDER BY created_at ASC, id ASC"""
        )
        rows = c.fetchall()
    first = {}
    for username, name, at, payload, action in rows:
        for ch in CHASSI_RE.findall(payload or ""):
            first.setdefault(ch.strip(), (username, name, at, 'log'))
    if not first:
        return
    ids = dict(Bike.objects.filter(chassi__in=list(first)).values_list('chassi', 'id'))
    for ch, bid in ids.items():
        username, name, at, how = first[ch]
        if isinstance(at, str):
            try:
                at = datetime.fromisoformat(at).replace(tzinfo=ZoneInfo("UTC"))
            except ValueError:
                at = None
        _insert(bid, username, name, at, how)


def _insert(bike_id, username, name, at, how):
    with connection.cursor() as c:
        c.execute(f"DELETE FROM {TABLE} WHERE bike_id = %s", [bike_id])
        c.execute(
            f"INSERT INTO {TABLE} (bike_id, username, name, added_at, how) VALUES (%s, %s, %s, %s, %s)",
            [bike_id, (username or '')[:150], (name or username or '')[:255], at, how],
        )


def record(bike_id, user, how='manual'):
    """จดว่าใครเพิ่มรถคันนี้ - พังก็เงียบ ไม่ให้การเพิ่มรถพัง"""
    try:
        ensure_tables()
        from django.utils import timezone
        _insert(bike_id, getattr(user, 'username', ''), getattr(user, 'name', '') or getattr(user, 'username', ''),
                timezone.now(), how)
    except Exception:
        traceback.print_exc()


def get_map(bike_ids):
    """{bike_id: {"name", "username", "at"}}"""
    ids = [int(i) for i in bike_ids if i]
    if not ids:
        return {}
    try:
        ensure_tables()
        out = {}
        with connection.cursor() as c:
            for i in range(0, len(ids), 500):
                chunk = ids[i:i + 500]
                c.execute(
                    f"SELECT bike_id, username, name, added_at FROM {TABLE} WHERE bike_id IN ({','.join(['%s'] * len(chunk))})",
                    chunk,
                )
                for bid, username, name, at in c.fetchall():
                    if isinstance(at, str):
                        try:
                            at = datetime.fromisoformat(at).replace(tzinfo=ZoneInfo("UTC"))
                        except ValueError:
                            at = None
                    out[int(bid)] = {"name": name or username, "username": username,
                                     "at": at.isoformat() if at else None}
        return out
    except Exception:
        traceback.print_exc()
        return {}
