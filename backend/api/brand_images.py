"""
✅ หารูปรถจากเว็บแบรนด์ (ใช้ในหน้า สินค้า → แคตตาล็อก ของ adm)
- Yamaha (yamaha-motor.co.th): หน้ารุ่นมีรูปหมุน 360° แยกทุกสี (lineup-360-<สี>/0..14.png)
  → ได้ทั้งรูปนิ่ง (เฟรม 0) และรูปหมุน ({index}) ให้แคตตาล็อกหมุนรถได้
- Honda (thaihonda.co.th): เว็บกันโปรแกรมดึงข้อมูล → ดึงเองไม่ได้ ให้ adm คัดลอกลิงก์รูปจากเว็บมาวาง
ดึงแล้วจำไว้ 6 ชั่วโมง (ไม่ยิงเว็บแบรนด์ทุกครั้ง) / เว็บเปลี่ยนหน้าตาแล้วหาไม่เจอ = ตอบว่าไม่เจอ ไม่พัง
"""
import re
import time
import urllib.request

YAMAHA = "https://www.yamaha-motor.co.th"
UA = "Mozilla/5.0 (compatible; NPG-POS catalog)"
_cache = {}
TTL = 6 * 3600

# คำสีภาษาไทย → คำภาษาอังกฤษที่เว็บแบรนด์ใช้ในชื่อสี
COLOR_WORDS = {
    "ขาว": ["white"], "ดำ": ["black", "obsidian"], "แดง": ["red"], "เทา": ["gray", "grey", "charcoal", "chacoal", "ash"],
    "เงิน": ["silver"], "น้ำเงิน": ["blue", "navy"], "ฟ้า": ["blue", "cyan", "sky", "aqua"], "กรม": ["navy"],
    "เขียว": ["green", "matcha", "olive", "mint"], "เหลือง": ["yellow"], "ส้ม": ["orange"], "ชมพู": ["pink"],
    "ม่วง": ["purple", "violet"], "น้ำตาล": ["brown", "mocha"], "ครีม": ["cream", "beige", "ivory"], "ทอง": ["gold"], "บรอนซ์": ["bronze"],
    "ด้าน": ["matte"], "เงา": ["glossy", "metallic"],
}


def _get(url):
    hit = _cache.get(url)
    if hit and time.time() - hit[0] < TTL:
        return hit[1]
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "th,en"})
    with urllib.request.urlopen(req, timeout=20) as r:
        html = r.read().decode("utf-8", "ignore")
    _cache[url] = (time.time(), html)
    return html


def compact(text):
    return re.sub(r"[^a-z0-9]", "", str(text or "").lower())


def yamaha_pages():
    """[(section, slug)] ของทุกรุ่นในเว็บ Yamaha"""
    out = []
    for section in ("commuter", "bigbike"):
        try:
            html = _get(f"{YAMAHA}/{section}/model")
        except Exception:
            continue
        for slug in re.findall(rf"/{section}/([a-z0-9-]+)/overview", html):
            if (section, slug) not in out:
                out.append((section, slug))
    return out


EXTRA = ("special", "edition", "outdoor", "fashion", "fila", "final", "connected")


def best_page(model_name, pages):
    """ชื่อรุ่นในสต็อก (เช่น "NMAX", "Grand Filano") → หน้ารุ่นที่ตรงที่สุด (ปีใหม่สุด ไม่ใช่รุ่นพิเศษ)"""
    want = compact(model_name)
    if not want:
        return None
    scored = []
    for section, slug in pages:
        c = compact(slug)
        core = compact(re.sub(r"(19|20)\d\d", "", slug))
        if want not in c:
            continue
        year = max([int(y) for y in re.findall(r"(?:19|20)\d\d", slug)] or [0])
        extra = sum(1 for w in EXTRA if w in slug and w not in model_name.lower())
        scored.append((extra, len(core) - len(want), -year, section, slug))
    if not scored:
        return None
    scored.sort()
    _, _, _, section, slug = scored[0]
    return section, slug


def yamaha_colors(section, slug):
    """หน้ารุ่น → [{slug, name, image, spin}] ทีละสี (image = เฟรม 0, spin = แม่แบบ {index})"""
    html = _get(f"{YAMAHA}/{section}/{slug}/overview")
    found = {}
    for path, color, frame, query in re.findall(
        r"//(storagetym\.blob\.core\.windows\.net/[^\"' )]+?/(?:lineup-360-|line-up-360/|line-up/|lineup/)([a-z0-9-]+))/(\d+)\.png(\?[^\"' )]*)?", html
    ):
        c = found.setdefault(color, {"slug": color, "name": color.replace("-", " ").title(), "frames": {}})
        c["frames"][int(frame)] = f"https://{path}/{frame}.png{query or ''}"
        c["base"] = f"https://{path}"
    out = []
    for c in found.values():
        frames = c["frames"]
        first = frames.get(0) or frames[min(frames)]
        out.append({"slug": c["slug"], "name": c["name"], "image": first,
                    "spin": f"{c['base']}/{{index}}.png" if len(frames) >= 4 else ""})
    return out


def color_words(thai):
    """"น้ำเงิน-ดำ" → [["blue","navy"], ["black","obsidian"]] (คำยาวก่อน: น้ำเงิน ไม่ใช่ เงิน)"""
    low, groups = str(thai or "").lower(), []
    for th in sorted(COLOR_WORDS, key=len, reverse=True):
        if th in low:
            groups.append(COLOR_WORDS[th])
            low = low.replace(th, " ")
    groups += [[w] for w in re.findall(r"[a-z]{3,}", low)]
    return groups


def match_color(thai, colors, prefer=""):
    """สีในสต็อก (ภาษาไทย) → สีบนเว็บที่ตรงที่สุด (นับกลุ่มคำที่ตรง) ไม่ตรงเลย = None / prefer เช่น "abs" ใช้ตัดสินเสมอ"""
    groups = color_words(thai)
    best, score = None, 0
    for c in colors:
        s = sum(1 for g in groups if any(w in c["slug"] for w in g))
        if not s:
            continue
        s = s * 10 + (1 if prefer and prefer in c["slug"] else 0) - (1 if not prefer and "abs" in c["slug"] else 0)
        if s > score:
            best, score = c, s
    return best


def lookup(brand, model_name, stock_colors=()):
    """
    → {found, brand, page_url, image, colors: [...], matches: {สีในสต็อก: สีบนเว็บ}, message}
    """
    b = str(brand or "").strip().lower()
    if b == "honda":
        return {"found": False, "message": "เว็บฮอนด้า (thaihonda.co.th) กันโปรแกรมดึงข้อมูล ดึงเองไม่ได้ "
                                           "เปิดเว็บฮอนด้าในเครื่อง กดค้างที่รูปรถ → คัดลอกที่อยู่รูป แล้วมาวางในช่องรูป"}
    if b != "yamaha":
        return {"found": False, "message": f"ยังดึงรูปจากเว็บ {brand} ไม่ได้ วางลิงก์รูปเองได้เลย"}
    prefer = "abs" if re.search(r"\babs\b", str(model_name), re.I) else ""
    search = re.sub(r"\b(abs|std|cbs|smart key|keyless)\b", " ", str(model_name), flags=re.I).strip() or model_name
    try:
        page = best_page(search, yamaha_pages())
        if not page:
            return {"found": False, "message": f"ไม่เจอรุ่น {search} ในเว็บ Yamaha ลองแก้ชื่อรุ่นในสต็อกให้ตรงกับเว็บ หรือวางลิงก์รูปเอง"}
        colors = yamaha_colors(*page)
    except Exception:
        return {"found": False, "message": "เปิดเว็บ Yamaha ไม่ได้ตอนนี้ ลองใหม่อีกครั้ง"}
    if not colors:
        return {"found": False, "message": "หน้ารุ่นนี้ในเว็บ Yamaha ไม่มีรูปแยกสี วางลิงก์รูปเองได้เลย"}
    matches = {}
    for sc in stock_colors:
        m = match_color(sc, colors, prefer)
        if m:
            matches[sc] = m
    return {"found": True, "brand": "Yamaha", "page_url": f"{YAMAHA}/{page[0]}/{page[1]}/overview",
            "image": colors[0]["image"], "spin": colors[0]["spin"], "colors": colors, "matches": matches}
