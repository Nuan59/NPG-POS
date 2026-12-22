"""
✅ บริษัทไฟแนนซ์ (เมนู ใบเสร็จ → แท็บ ไฟแนนซ์)
- เป็นรายชื่อให้เลือกตอนขาย (เดิมเขียนตายตัวในโค้ด) - adm เพิ่ม/แก้/ปิดใช้งานได้เอง
- เก็บชื่อเต็มตามทะเบียน / เลขผู้เสียภาษี / สาขา / ที่อยู่ → ใบกำกับภาษีของงานขายไฟแนนซ์ออกในนามไฟแนนซ์ได้เลย
- name = ค่าที่บันทึกใน Order.payment_method / finance_provider (เช่น "Cathay") → เปลี่ยนไม่ได้หลังมีการขายแล้ว
- NPG = ผ่อนกับร้านเอง ไม่อยู่ในตารางนี้ (มีระบบแยก และใบกำกับภาษีออกในนามลูกค้าเหมือนเดิม)
ตารางสร้างเองตอนใช้ครั้งแรก (raw SQL ไม่ผ่าน migration)
"""
import threading

from django.db import IntegrityError, connection, transaction
from django.db.models import Q

TABLE = "finance_company"
# รายชื่อเดิมที่เคย hardcode ใน OrderCard (ไม่รวม NPG)
DEFAULT_NAMES = ["Cathay", "ทรัพย์สยาม", "Summit", "S Leasing", "CIMB", "World Lease", "เงินติดล้อ"]
# ค่าที่ไม่ใช่ชื่อบริษัทไฟแนนซ์
NOT_FINANCE = {"", "เงินสด", "ไฟแนนซ์", "NPG", "cash", "เงินโอน", "แบ่งจ่าย", "เช็ค", "ผ่อนชำระ", "โอน"}
COLS = ["id", "name", "legal_name", "tax_id", "branch", "address", "phone", "is_active", "sort_order"]

_ready = False
_lock = threading.Lock()


def ensure_tables():
    global _ready
    if _ready:
        return
    with _lock:
        if _ready:
            return
        pg = connection.vendor == "postgresql"
        pk = "BIGSERIAL PRIMARY KEY" if pg else "INTEGER PRIMARY KEY AUTOINCREMENT"
        ts = "TIMESTAMPTZ" if pg else "TIMESTAMP"
        with connection.cursor() as c:
            c.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE} (
                    id {pk},
                    name VARCHAR(50) NOT NULL UNIQUE,
                    legal_name VARCHAR(255) NOT NULL DEFAULT '',
                    tax_id VARCHAR(20) NOT NULL DEFAULT '',
                    branch VARCHAR(100) NOT NULL DEFAULT '',
                    address VARCHAR(500) NOT NULL DEFAULT '',
                    phone VARCHAR(30) NOT NULL DEFAULT '',
                    is_active BOOLEAN NOT NULL DEFAULT TRUE,
                    sort_order INTEGER NOT NULL DEFAULT 0,
                    created_at {ts} NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
        _ready = True


def is_finance_name(name):
    return (name or "").strip() not in NOT_FINANCE


def _row(c):
    d = dict(zip(COLS, c))
    d["is_active"] = bool(d["is_active"])
    d["tax_ready"] = bool(d["tax_id"] and d["address"])
    return d


def _fetch(where="", params=None):
    ensure_tables()
    with connection.cursor() as c:
        c.execute(f"SELECT {', '.join(COLS)} FROM {TABLE} {where} ORDER BY sort_order, name", params or [])
        return [_row(r) for r in c.fetchall()]


def get(pk):
    rows = _fetch("WHERE id = %s", [pk])
    return rows[0] if rows else None


def find(name):
    """ชื่อที่บันทึกในการขาย → ข้อมูลไฟแนนซ์ (ไม่พบ / NPG / เงินสด = None)"""
    name = (name or "").strip()
    if not is_finance_name(name):
        return None
    rows = _fetch("WHERE name = %s", [name])
    return rows[0] if rows else None


def order_counts():
    from api.models import Order
    counts = {}
    for fp, pm in Order.objects.values_list("finance_provider", "payment_method"):
        name = (fp or "").strip() or (pm or "").strip()
        if name:
            counts[name] = counts.get(name, 0) + 1
    return counts


def order_count(name):
    from api.models import Order
    return Order.objects.filter(Q(finance_provider=name) | Q(payment_method=name)).count()


def sync_from_orders():
    """เพิ่มรายชื่อเริ่มต้น + ชื่อไฟแนนซ์ที่เคยใช้ในการขายจริง ที่ยังไม่มีในตาราง"""
    from api.models import Order
    ensure_tables()
    used = set()
    for fp, pm in Order.objects.values_list("finance_provider", "payment_method").distinct():
        for v in (fp, pm):
            v = (v or "").strip()
            if is_finance_name(v):
                used.add(v)
    with connection.cursor() as c:
        c.execute(f"SELECT name FROM {TABLE}")
        have = {r[0] for r in c.fetchall()}
    wanted = list(DEFAULT_NAMES) + sorted(used - set(DEFAULT_NAMES))
    for i, name in enumerate(wanted):
        if name in have:
            continue
        try:
            with transaction.atomic(), connection.cursor() as c:
                c.execute(f"INSERT INTO {TABLE} (name, sort_order) VALUES (%s, %s)", [name[:50], i])
        except IntegrityError:
            pass


def create(fields):
    ensure_tables()
    if "sort_order" not in fields:
        with connection.cursor() as c:
            c.execute(f"SELECT COALESCE(MAX(sort_order), 0) FROM {TABLE}")
            fields["sort_order"] = int(c.fetchone()[0]) + 1
    keys = list(fields)
    with connection.cursor() as c:
        c.execute(f"INSERT INTO {TABLE} ({', '.join(keys)}) VALUES ({', '.join(['%s'] * len(keys))})",
                  [fields[k] for k in keys])
    return find(fields["name"])


def update(pk, fields):
    if fields:
        keys = list(fields)
        with connection.cursor() as c:
            c.execute(f"UPDATE {TABLE} SET {', '.join(f'{k} = %s' for k in keys)} WHERE id = %s",
                      [fields[k] for k in keys] + [pk])
    return get(pk)


def delete(pk):
    with connection.cursor() as c:
        c.execute(f"DELETE FROM {TABLE} WHERE id = %s", [pk])
