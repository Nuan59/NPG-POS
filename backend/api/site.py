"""
✅ เว็บร้าน - ข้อมูลที่ adm แก้เองได้จาก POS (ไม่ต้องแก้โค้ด)
- site_settings : ข้อมูลร้าน 1 ชุด (JSON) เช่น เวลาเปิดปิด LINE เฟซบุ๊ก เรื่องร้าน โปรโมชั่น รูปหน้าร้าน
- site_media    : รูปที่อัปโหลด เก็บในฐานข้อมูล (ดิสก์ของ Railway หายได้ตอน deploy) เปิดดูได้ที่ /public/media/<id>/
- catalog_model_info : รายละเอียดต่อรุ่น (ประเภท จุดเด่น รูปเพิ่ม)
- catalog_listed_models : รุ่นที่พนักงานเพิ่มเอง (ชื่อ รหัสรุ่น สี) ตรงกับสต็อก = พร้อมส่ง / ไม่ตรง = สั่งจอง
ตารางสร้างเอง (raw SQL) ไม่ผ่าน migration
"""
import json
import re
import threading

from django.db import connection

_ready = False
_lock = threading.Lock()

MAX_MEDIA_BYTES = 1_500_000          # รูปย่อจากเบราว์เซอร์แล้ว ปกติ ~200KB
MEDIA_TYPES = ("image/jpeg", "image/png", "image/webp")
CATEGORIES = [("scooter", "สกู๊ตเตอร์ / ออโตเมติก"), ("family", "รถครอบครัว"), ("sport", "สปอร์ต / บิ๊กไบค์"), ("other", "อื่นๆ")]

# ค่าเริ่มต้น (ยังไม่ได้ตั้ง) - ห้ามเดาข้อมูลร้านที่ไม่รู้ ปล่อยว่างไว้ หน้าเว็บจะซ่อนส่วนที่ว่าง
DEFAULT_HOURS = "จันทร์–เสาร์ 8:00–17:15\nอาทิตย์ 8:00–17:00\nอาทิตย์สุดท้ายของเดือน เปิดครึ่งวัน"

DEFAULTS = {
    "tagline": "รถใหม่ป้ายแดง พร้อมออกจากร้าน",
    "intro": "ดูรุ่นและสีของรถที่มีอยู่ในร้านตอนนี้ อัปเดตตามสต็อกจริงทุกวัน ราคาและโปรโมชั่น โทรถามร้านได้เลย",
    "about": "",
    "founded_year": "",
    # เวลาเปิดร้านจริง (เจ้าของร้านแจ้ง 2 ม.ค. 70) - adm แก้ได้ที่ สินค้า → เว็บร้าน
    "hours": DEFAULT_HOURS,
    "line_url": "",
    "line_id": "",
    "facebook_url": "",
    "tiktok_url": "",
    "promos": [],        # [{image, title, text}]
    "gallery": [],       # [{image, caption}]
}
TEXT_LIMITS = {"tagline": 120, "intro": 400, "about": 3000, "founded_year": 4, "hours": 400,
               "line_url": 300, "line_id": 60, "facebook_url": 300, "tiktok_url": 300}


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
        blob = "BYTEA" if pg else "BLOB"
        with connection.cursor() as c:
            c.execute(f"""CREATE TABLE IF NOT EXISTS site_settings (
                id INTEGER PRIMARY KEY, data TEXT NOT NULL DEFAULT '{{}}',
                updated_by VARCHAR(150) NOT NULL DEFAULT '', updated_at {ts} NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
            c.execute(f"""CREATE TABLE IF NOT EXISTS site_media (
                id {pk}, mime VARCHAR(40) NOT NULL, data {blob} NOT NULL, size INTEGER NOT NULL DEFAULT 0,
                uploaded_by VARCHAR(150) NOT NULL DEFAULT '', created_at {ts} NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
            c.execute(f"""CREATE TABLE IF NOT EXISTS catalog_model_info (
                brand VARCHAR(40) NOT NULL, model_key VARCHAR(200) NOT NULL, data TEXT NOT NULL DEFAULT '{{}}',
                updated_by VARCHAR(150) NOT NULL DEFAULT '', updated_at {ts} NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (brand, model_key))""")
            c.execute(f"""CREATE TABLE IF NOT EXISTS catalog_listed_models (
                brand VARCHAR(40) NOT NULL, model_key VARCHAR(200) NOT NULL,
                brand_name VARCHAR(40) NOT NULL DEFAULT '', name VARCHAR(200) NOT NULL DEFAULT '', colors TEXT NOT NULL DEFAULT '[]',
                codes TEXT NOT NULL DEFAULT '[]',
                updated_by VARCHAR(150) NOT NULL DEFAULT '', updated_at {ts} NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (brand, model_key))""")
        _ready = True


# ---------- ข้อมูลร้าน ----------
def _clean_url(u):
    u = str(u or "").strip()
    return u if (u.startswith("https://") and " " not in u) or re.fullmatch(r"/public/media/\d+/", u) else ""


def _clean_items(items, fields, limit):
    out = []
    for it in (items if isinstance(items, list) else [])[:limit]:
        if not isinstance(it, dict):
            continue
        row = {"image": _clean_url(it.get("image"))}
        for f, n in fields.items():
            row[f] = str(it.get(f) or "").strip()[:n]
        if row["image"]:
            out.append(row)
    return out


def clean(data):
    """ข้อมูลจากหน้าตั้งค่า → เก็บเฉพาะช่องที่รู้จัก ตัดความยาว ลิงก์ต้องเป็น https"""
    d = data if isinstance(data, dict) else {}
    out = {}
    for k, n in TEXT_LIMITS.items():
        v = str(d.get(k) or "").strip()[:n]
        if k.endswith("_url"):
            v = _clean_url(v)
        if k == "founded_year" and not re.fullmatch(r"(19|20)\d\d", v):
            v = ""
        out[k] = v
    out["promos"] = _clean_items(d.get("promos"), {"title": 80, "text": 200}, 8)
    out["gallery"] = _clean_items(d.get("gallery"), {"caption": 80}, 24)
    return out


def get_settings():
    ensure_tables()
    with connection.cursor() as c:
        c.execute("SELECT data FROM site_settings WHERE id = 1")
        row = c.fetchone()
    saved = {}
    if row:
        try:
            saved = json.loads(row[0] or "{}")
        except ValueError:
            saved = {}
    merged = {**DEFAULTS, **{k: v for k, v in saved.items() if k in DEFAULTS}}
    # ✅ เคยบันทึกหน้าตั้งค่าตอนช่องเวลายังว่าง → ใช้เวลาเปิดร้านจริงแทน (หน้าเว็บไม่ขึ้นว่าง)
    if not merged.get("hours"):
        merged["hours"] = DEFAULT_HOURS
    return merged


def save_settings(data, user=""):
    ensure_tables()
    merged = clean({**get_settings(), **(data if isinstance(data, dict) else {})})
    with connection.cursor() as c:
        c.execute("DELETE FROM site_settings WHERE id = 1")
        c.execute("INSERT INTO site_settings (id, data, updated_by) VALUES (1, %s, %s)",
                  [json.dumps(merged, ensure_ascii=False), str(user or "")[:150]])
    return merged


# ---------- รูปที่อัปโหลด ----------
def sniff(data):
    """ดูชนิดไฟล์จากเนื้อไฟล์จริง (ไม่เชื่อนามสกุล/ที่เบราว์เซอร์บอก)"""
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return ""


def add_media(data, user=""):
    """→ (id, error)"""
    ensure_tables()
    if not data:
        return None, "ไม่มีไฟล์"
    if len(data) > MAX_MEDIA_BYTES:
        return None, "รูปใหญ่เกินไป (เกิน 1.5MB)"
    mime = sniff(data)
    if mime not in MEDIA_TYPES:
        return None, "รองรับเฉพาะรูป JPG, PNG, WebP"
    with connection.cursor() as c:
        if connection.vendor == "postgresql":
            c.execute("INSERT INTO site_media (mime, data, size, uploaded_by) VALUES (%s, %s, %s, %s) RETURNING id",
                      [mime, data, len(data), str(user or "")[:150]])
            return c.fetchone()[0], ""
        c.execute("INSERT INTO site_media (mime, data, size, uploaded_by) VALUES (%s, %s, %s, %s)",
                  [mime, data, len(data), str(user or "")[:150]])
        return c.lastrowid, ""


def get_media(media_id):
    ensure_tables()
    with connection.cursor() as c:
        c.execute("SELECT mime, data FROM site_media WHERE id = %s", [int(media_id)])
        row = c.fetchone()
    if not row:
        return None
    return row[0], bytes(row[1])


# ---------- รายละเอียดต่อรุ่น ----------
def _mk(brand, model):
    from api.catalog import key
    return key(brand)[:40], key(model)[:200]


# สเปกรุ่น: ช่องตายตัว (พนักงานกรอกเฉพาะที่รู้ ช่องว่าง = ไม่โชว์บนเว็บ)
SPEC_FIELDS = [
    ("engine_cc", "ขนาดเครื่องยนต์"), ("engine", "แบบเครื่องยนต์"), ("gear", "ระบบเกียร์"),
    ("brake", "ระบบเบรก"), ("front_tire", "ล้อ/ยางหน้า"), ("rear_tire", "ล้อ/ยางหลัง"),
    ("fuel", "น้ำมันที่ใช้"), ("tank", "ความจุถังน้ำมัน"), ("start", "ระบบสตาร์ท"),
    ("seat_height", "ความสูงเบาะ"), ("weight", "น้ำหนักรถ"), ("other", "อื่นๆ"),
]


def clean_specs(d):
    d = d if isinstance(d, dict) else {}
    out = {}
    for k, _ in SPEC_FIELDS:
        v = " ".join(str(d.get(k) or "").split())[:120]
        if v:
            out[k] = v
    return out


def clean_model_info(d):
    d = d if isinstance(d, dict) else {}
    cat = str(d.get("category") or "").strip()
    lines = [ln.strip(" -•\t")[:120] for ln in str(d.get("highlights") or "").splitlines()]
    return {
        "category": cat if cat in dict(CATEGORIES) else "",
        "highlights": "\n".join([ln for ln in lines if ln][:8]),
        "tagline": str(d.get("tagline") or "").strip()[:120],
        "gallery": [u for u in (_clean_url(x) for x in (d.get("gallery") or [])[:8]) if u],
        "video_url": _clean_url(d.get("video_url")),
        "specs": clean_specs(d.get("specs")),
    }


def model_infos():
    """{(brand_key, model_key): info}"""
    ensure_tables()
    with connection.cursor() as c:
        c.execute("SELECT brand, model_key, data FROM catalog_model_info")
        rows = c.fetchall()
    out = {}
    for b, m, data in rows:
        try:
            out[(b, m)] = clean_model_info(json.loads(data or "{}"))
        except ValueError:
            pass
    return out


def save_model_info(brand, model, data, user=""):
    ensure_tables()
    b, m = _mk(brand, model)
    info = clean_model_info(data)
    with connection.cursor() as c:
        c.execute("DELETE FROM catalog_model_info WHERE brand = %s AND model_key = %s", [b, m])
        c.execute("INSERT INTO catalog_model_info (brand, model_key, data, updated_by) VALUES (%s, %s, %s, %s)",
                  [b, m, json.dumps(info, ensure_ascii=False), str(user or "")[:150]])
    return info


def slug(brand, model):
    """ลิงก์หน้ารุ่น เช่น honda-pcx160-abs (ตัวเล็ก เว้นวรรค/ขีด → -)"""
    from api.catalog import key
    s = re.sub(r"[^0-9a-z\u0e00-\u0e7f]+", "-", f"{key(brand)} {key(model)}").strip("-")
    return s or "model"


# ---------- รุ่นสั่งจอง (ไม่มีในสต็อก พนักงานเพิ่มเอง) ----------
def clean_codes(codes):
    """รหัสรุ่น: 'WW160, AFS110' หรือรายการ → ['WW160', 'AFS110']"""
    return [c.upper() for c in clean_colors(codes)][:6]


def clean_colors(colors):
    if isinstance(colors, str):
        colors = re.split(r"[,\n]", colors)
    out = []
    for c in colors if isinstance(colors, list) else []:
        c = re.sub(r"\s+", " ", str(c or "")).strip()[:50]
        if c and c.lower() not in [x.lower() for x in out]:
            out.append(c)
    return out[:12]


def listed_models():
    """[{brand, name, codes, colors}] ตามลำดับที่เพิ่ม"""
    ensure_tables()
    with connection.cursor() as c:
        c.execute("SELECT brand_name, name, colors, codes FROM catalog_listed_models ORDER BY updated_at, model_key")
        rows = c.fetchall()
    out = []
    for b, n, cols, codes in rows:
        def js(v):
            try:
                return json.loads(v or "[]")
            except ValueError:
                return []
        out.append({"brand": b, "name": n, "colors": clean_colors(js(cols)), "codes": clean_codes(js(codes))})
    return out


def save_listed_model(brand, name, colors, user="", codes=None):
    ensure_tables()
    brand = re.sub(r"\s+", " ", str(brand or "")).strip()[:40]
    name = re.sub(r"\s+", " ", str(name or "")).strip()[:200]
    b, m = _mk(brand, name)
    cols, cds = clean_colors(colors), clean_codes(codes or [])
    with connection.cursor() as c:
        c.execute("DELETE FROM catalog_listed_models WHERE brand = %s AND model_key = %s", [b, m])
        c.execute("INSERT INTO catalog_listed_models (brand, model_key, brand_name, name, colors, codes, updated_by) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                  [b, m, brand, name, json.dumps(cols, ensure_ascii=False), json.dumps(cds), str(user or "")[:150]])
    return {"brand": brand, "name": name, "colors": cols, "codes": cds}


def delete_listed_model(brand, name):
    ensure_tables()
    b, m = _mk(brand, name)
    with connection.cursor() as c:
        c.execute("DELETE FROM catalog_listed_models WHERE brand = %s AND model_key = %s", [b, m])
        return c.rowcount
