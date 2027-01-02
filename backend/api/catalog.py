"""
✅ แคตตาล็อกหน้าร้าน (ลิงก์สาธารณะ /catalog - ลูกค้าเปิดดูได้ไม่ต้องล็อกอิน)
- รถมือ 1: ดึงจากสต็อกจริง (category = new, ยังไม่ขาย, ไม่ติดรายการรอจบ) รวมเป็น 1 การ์ดต่อรุ่น แยกสีตามสต็อก
- รูปแต่ละรุ่น/สี: เก็บเป็นลิงก์รูป (จากเว็บแบรนด์ หรือที่ adm ใส่เอง) ในตาราง catalog_image
  color_key = '' คือรูปกลางของรุ่น (ใช้ตอนสีนั้นยังไม่มีรูป)
- ไม่ส่งเลขตัวถัง / เลขเครื่อง / ราคาทุน ออกไปเด็ดขาด
ตารางสร้างเองตอนใช้ครั้งแรก (raw SQL ไม่ผ่าน migration)
"""
import re
import threading
import time

from django.db import connection

TABLE = "catalog_image"
_ready = False
_lock = threading.Lock()

SHOP = {
    "name": "นพดลมอเตอร์กรุ้ป",
    "legal_name": "ห้างหุ้นส่วนจำกัด นพดลมอเตอร์กรุ้ป",
    "address": "359/2 หมู่ 6 ตำบลร้องเข็ม อำเภอร้องกวาง จังหวัดแพร่ 54140",
    "phone": "099-376-8889",
}

# ✅ ชื่อสีภาษาไทย/อังกฤษ → สีที่ใช้วาดป้ายสี (รุ่นสองสี "แดง-ดำ" วาดครึ่งๆ)
SWATCH = [
    ("น้ำเงิน", "#1f3a93"), ("ฟ้า", "#4aa3df"), ("กรม", "#1b2a4a"), ("blue", "#1f3a93"),
    ("แดง", "#c8102e"), ("red", "#c8102e"), ("ดำ", "#141414"), ("black", "#141414"),
    ("ขาว", "#f4f4f2"), ("white", "#f4f4f2"), ("เทา", "#8a8f98"), ("gray", "#8a8f98"), ("grey", "#8a8f98"),
    ("เงิน", "#c3c7cc"), ("silver", "#c3c7cc"), ("บรอนซ์", "#8c7853"), ("ทอง", "#c9a227"), ("gold", "#c9a227"),
    ("เหลือง", "#f2c300"), ("yellow", "#f2c300"), ("เขียว", "#1e8a4c"), ("green", "#1e8a4c"),
    ("ส้ม", "#fd5202"), ("orange", "#fd5202"), ("ชมพู", "#e87aa4"), ("pink", "#e87aa4"),
    ("ม่วง", "#6b3fa0"), ("purple", "#6b3fa0"), ("น้ำตาล", "#6e4b2a"), ("brown", "#6e4b2a"),
    ("ครีม", "#efe3c8"), ("cream", "#efe3c8"), ("ด้าน", "#3a3d42"), ("matte", "#3a3d42"),
]


def key(text):
    """ชื่อรุ่น/สีที่พิมพ์ต่างกันนิดหน่อย (ตัวเล็กใหญ่ เว้นวรรค) ให้เป็นตัวเดียวกัน"""
    return re.sub(r"\s+", " ", str(text or "")).strip().lower()


def swatches(color):
    """'แดง-ดำ' → ['#c8102e', '#141414'] (ไม่รู้จัก → เทาอ่อน)"""
    parts = [p for p in re.split(r"[-/,+]| และ ", str(color or "")) if p.strip()] or [""]
    out = []
    for p in parts[:3]:
        low = p.lower()
        hit = next((hx for name, hx in SWATCH if name in low), None)
        out.append(hit or "#d8dde5")
    return out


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
                    brand VARCHAR(40) NOT NULL DEFAULT '',
                    model_key VARCHAR(200) NOT NULL,
                    color_key VARCHAR(100) NOT NULL DEFAULT '',
                    image_url VARCHAR(1000) NOT NULL DEFAULT '',
                    source_url VARCHAR(1000) NOT NULL DEFAULT '',
                    updated_by VARCHAR(150) NOT NULL DEFAULT '',
                    updated_at {ts} NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE (brand, model_key, color_key)
                )
            """)
        _ready = True


def images():
    """{(brand_key, model_key, color_key): {"image_url", "source_url"}}"""
    ensure_tables()
    with connection.cursor() as c:
        c.execute(f"SELECT brand, model_key, color_key, image_url, source_url FROM {TABLE}")
        return {(key(b), m, col): {"image_url": u, "source_url": s} for b, m, col, u, s in c.fetchall()}


def reset_all():
    """✅ ล้างแคตตาล็อกทั้งหมด (รูปรุ่น/สี รายละเอียดรุ่น รุ่นที่ลงไว้) ให้พนักงานลงใหม่ - ไม่แตะโปรโมชั่น/รูปหน้าร้าน/ไฟล์ที่อัปโหลด"""
    from api import site
    ensure_tables(); site.ensure_tables()
    n = {}
    with connection.cursor() as c:
        for name, t in (("images", TABLE), ("infos", "catalog_model_info"), ("models", "catalog_listed_models")):
            c.execute(f"SELECT COUNT(*) FROM {t}")
            n[name] = c.fetchone()[0]
            c.execute(f"DELETE FROM {t}")
    return n


def set_image(brand, model, color, image_url, source_url="", user=""):
    ensure_tables()
    b, m, col = str(brand or "").strip()[:40], key(model)[:200], key(color)[:100]
    with connection.cursor() as c:
        c.execute(f"DELETE FROM {TABLE} WHERE LOWER(brand) = %s AND model_key = %s AND color_key = %s", [key(b), m, col])
        if image_url:
            c.execute(
                f"INSERT INTO {TABLE} (brand, model_key, color_key, image_url, source_url, updated_by) VALUES (%s, %s, %s, %s, %s, %s)",
                [b, m, col, image_url[:1000], (source_url or "")[:1000], str(user or "")[:150]],
            )


def _stock_bikes():
    from api.models import Bike, Order
    reserved = Order.objects.filter(sale_status="pending").values_list("bikes__id", flat=True)
    return (
        Bike.objects.filter(category="new", sold=False)
        .exclude(id__in=[i for i in reserved if i])
        .values("id", "brand", "model_name", "model_code", "color", "sale_price")
    )


def build(include_missing=False, listed_only=True):
    """
    รุ่นที่มีในสต็อก → [{key, brand, name, codes, price_from, price_to, count, image, colors: [...]}]
    include_missing=True (หน้าตั้งค่าของ adm) → บอกว่าสีไหนยังไม่มีรูป
    listed_only=True → เฉพาะรุ่นที่พนักงานลงเอง (เจ้าของร้านสั่ง: เว็บโชว์เฉพาะที่ลงแล้ว รถในสต็อกที่ตรงรุ่น = พร้อมส่ง)
    """
    imgs = images()
    models = {}
    from api import site
    listed = site.listed_models()
    # ✅ รุ่นที่พนักงานเพิ่มเอง: รถในสต็อกที่ รหัสรุ่น หรือ ชื่อรุ่น ตรงกัน (ยี่ห้อเดียวกัน) → รวมเป็นรุ่นนั้น = พร้อมส่ง
    by_code, by_name = {}, {}
    for lm in listed:
        bk = key(lm["brand"] or "อื่นๆ")
        by_name[(bk, key(lm["name"]))] = lm
        for cd in lm["codes"]:
            by_code[(bk, key(cd))] = lm
    for b in _stock_bikes():
        name = re.sub(r"\s+", " ", (b["model_name"] or "").strip())
        if not name:
            continue
        brand = (b["brand"] or "").strip() or "อื่นๆ"
        hit = by_code.get((key(brand), key(b["model_code"] or ""))) or by_name.get((key(brand), key(name)))
        if hit:
            name = hit["name"]
        mk = (key(brand), key(name))
        m = models.setdefault(mk, {
            "key": f"{key(brand)}|{key(name)}", "brand": brand, "name": name, "codes": set(),
            "prices": [], "count": 0, "colors": {},
        })
        m["count"] += 1
        if b["model_code"]:
            m["codes"].add(str(b["model_code"]).strip())
        if b["sale_price"]:
            m["prices"].append(float(b["sale_price"]))
        color = re.sub(r"\s+", " ", (b["color"] or "").strip()) or "ไม่ระบุสี"
        ck = key(color)
        c = m["colors"].setdefault(ck, {"name": color, "count": 0, "prices": []})
        c["count"] += 1
        if b["sale_price"]:
            c["prices"].append(float(b["sale_price"]))

    # ✅ รุ่น/สีที่เพิ่มเองแต่ไม่มีในสต็อก → count 0 = "สั่งจอง"
    for lm in listed:
        name, brand = lm["name"], lm["brand"] or "อื่นๆ"
        if not name:
            continue
        mk = (key(brand), key(name))
        m = models.setdefault(mk, {
            "key": f"{key(brand)}|{key(name)}", "brand": brand, "name": name, "codes": set(),
            "prices": [], "count": 0, "colors": {}, "listed": True,
        })
        m["listed"] = True
        m["codes"].update(lm["codes"])
        for color in lm["colors"] or ([] if m["colors"] else ["ไม่ระบุสี"]):
            m["colors"].setdefault(key(color), {"name": color, "count": 0, "prices": []})

    out = []
    for (bk, nk), m in models.items():
        base = imgs.get((bk, nk, ""), {}).get("image_url", "")
        colors = []
        for ck, c in sorted(m["colors"].items(), key=lambda kv: -kv[1]["count"]):  # สีพร้อมส่งขึ้นก่อน
            own = imgs.get((bk, nk, ck), {}).get("image_url", "")
            row = {"name": c["name"], "swatch": swatches(c["name"]), "image": own or base,
                   "price": min(c["prices"]) if c["prices"] else None, "ready": c["count"] > 0}
            if include_missing:
                row["own_image"] = own
                row["count"] = c["count"]
            colors.append(row)
        row = {
            "key": m["key"], "brand": m["brand"], "name": m["name"], "codes": sorted(m["codes"]),
            "price_from": min(m["prices"]) if m["prices"] else None,
            "price_to": max(m["prices"]) if m["prices"] else None,
            "image": base or next((c["image"] for c in colors if c["image"]), ""),
            "colors": colors,
            "ready": m["count"] > 0,   # มีในสต็อก = พร้อมส่ง / ไม่มี = สั่งจอง
        }
        row["_listed"] = bool(m.get("listed"))
        if include_missing:
            row["count"] = m["count"]
            row["base_image"] = base
            row["missing"] = sum(1 for c in colors if not c["image"])
            row["listed"] = bool(m.get("listed"))
        out.append(row)
    if listed_only:
        out = [r for r in out if r["_listed"]]
    for r in out:
        r.pop("_listed", None)
    infos = site.model_infos()
    for r in out:
        r["slug"] = site.slug(r["brand"], r["name"])
        r["info"] = infos.get((key(r["brand"])[:40], key(r["name"])[:200]), site.clean_model_info({}))
    out.sort(key=lambda r: (key(r["brand"]) != "honda", key(r["brand"]), not r["ready"], r["price_from"] or 0, r["name"]))
    if not include_missing:
        # ✅ หน้าสาธารณะไม่โชว์ราคา (เจ้าของร้านสั่ง) - ตัดทิ้งตั้งแต่หลังบ้าน ไม่ส่งออกไปเลย
        for r in out:
            r.pop("price_from", None); r.pop("price_to", None)
            for c in r["colors"]:
                c.pop("price", None)
    return out


# ---------- เติมรูปเองจากเว็บแบรนด์ (ตอนมีคนเปิดแคตตาล็อก ทำเบื้องหลัง ไม่ให้หน้าช้า) ----------

_auto_tried = {}   # (brand_key, model_key) → เวลาที่ลองล่าสุด
_auto_lock = threading.Lock()
AUTO_RETRY = 6 * 3600
AUTO_BRANDS = ("yamaha",)


def auto_fill_one(brand, model, colors):
    """หารูปรุ่นนี้จากเว็บแบรนด์ ตั้งเฉพาะช่องที่ยังว่าง (ไม่ทับรูปที่ adm ใส่เอง) → รายการที่ตั้ง"""
    from api import brand_images
    r = brand_images.lookup(brand, model, colors)
    if not r.get("found"):
        return []
    have = {k[2] for k, v in images().items() if k[0] == key(brand) and k[1] == key(model) and v["image_url"]}
    done = []
    if "" not in have:
        set_image(brand, model, "", r["image"], r["page_url"], "auto")
        done.append("")
    for sc, web in r["matches"].items():
        if key(sc) not in have:
            set_image(brand, model, sc, web["image"], r["page_url"], "auto")
            done.append(sc)
    return done


def pending_auto(models):
    """รุ่นที่ยังขาดรูป + ยี่ห้อที่ดึงเองได้ + ไม่ได้ลองใน 6 ชม."""
    now, out = time.time(), []
    with _auto_lock:
        for m in models:
            if str(m["brand"]).lower() not in AUTO_BRANDS:
                continue
            if m.get("image") and all(c.get("image") and c["image"] != m["image"] for c in m["colors"]):
                continue
            k = (key(m["brand"]), key(m["name"]))
            if now - _auto_tried.get(k, 0) < AUTO_RETRY:
                continue
            _auto_tried[k] = now
            out.append((m["brand"], m["name"], [c["name"] for c in m["colors"]]))
    return out


def _run_auto(todo):
    from django.db import connection as conn
    try:
        for brand, model, colors in todo:
            try:
                auto_fill_one(brand, model, colors)
            except Exception:
                pass
    finally:
        conn.close()


def auto_fill_background(models):
    from django.conf import settings
    if not getattr(settings, "CATALOG_AUTO_FILL", True):
        return 0
    todo = pending_auto(models)
    if todo:
        threading.Thread(target=_run_auto, args=(todo,), daemon=True).start()
    return len(todo)
