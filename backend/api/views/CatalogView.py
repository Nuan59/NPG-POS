"""
✅ แคตตาล็อกหน้าร้าน
GET  /public/catalog/          สาธารณะ (ไม่ต้องล็อกอิน) รุ่นมือ 1 ที่มีในสต็อก + สี + รูป + ราคาขาย
GET  /catalog/admin/           adm: รุ่นทั้งหมด + สีไหนยังไม่มีรูป
POST /catalog/images/          adm: { brand, model, color ('' = รูปกลางของรุ่น), image_url, source_url? } image_url ว่าง = ลบ
"""
import re

from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from api import activity, catalog


def _is_adm(user):
    return str(getattr(user, "role", "") or "").lower() == "adm"


def _can_catalog(user):
    """✅ ใส่รูปรถ / รายละเอียดรุ่น: adm หรือพนักงานที่มีสิทธิ์ สินค้า (เจ้าของร้านให้พนักงานใส่รูปเอง)
    ตั้งค่าเว็บร้าน (LINE โปรโมชั่น เรื่องร้าน) ยังเป็นของ adm คนเดียว"""
    if _is_adm(user):
        return True
    from api.middleware.MenuPermissionMiddleware import has_menu
    return str(getattr(user, "role", "") or "").lower() == "emp" and has_menu(getattr(user, "permissions", None), "inventory")


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def public_catalog(request):
    models = catalog.build()  # เฉพาะรุ่นที่พนักงานลงแล้ว (ไม่เติมรูปเองแล้ว - พนักงานลงเอง)
    brands = []
    for m in models:
        if m["brand"] not in brands:
            brands.append(m["brand"])
    resp = Response({"shop": catalog.SHOP, "brands": brands, "models": models,
                     "site": site.get_settings(), "categories": site.CATEGORIES})
    resp["Cache-Control"] = "public, max-age=60"
    return resp


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def catalog_admin(request):
    if not _can_catalog(request.user):
        return Response({"error": "ต้องมีสิทธิ์ สินค้า (ให้ adm เปิดสิทธิ์ที่หน้าพนักงาน)"}, status=403)
    allm = catalog.build(include_missing=True, listed_only=False)
    listed = [m for m in allm if m.get("listed")]
    # ✅ โน้ต: รุ่นที่มีในสต็อกแต่ยังไม่ได้ลงเว็บ (ยังไม่ขึ้นเว็บ)
    unlisted = [{"brand": m["brand"], "name": m["name"], "codes": m["codes"], "count": m["count"],
                 "colors": [c["name"] for c in m["colors"]]} for m in allm if not m.get("listed")]
    return Response({"models": listed, "unlisted": unlisted})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def catalog_reset(request):
    """✅ adm เท่านั้น: ล้างแคตตาล็อกทั้งหมด {confirm: "ล้างทั้งหมด"}"""
    if not _is_adm(request.user):
        return Response({"error": "เฉพาะ adm"}, status=403)
    if (request.data or {}).get("confirm") != "ล้างทั้งหมด":
        return Response({"error": "กรุณายืนยัน"}, status=400)
    n = catalog.reset_all()
    activity.note(request, f"ล้างแคตตาล็อกทั้งหมด: รุ่นที่ลง {n['models']} · รูป {n['images']} · รายละเอียดรุ่น {n['infos']} → 0")
    return Response({"ok": True, "deleted": n})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def catalog_set_image(request):
    if not _can_catalog(request.user):
        return Response({"error": "ต้องมีสิทธิ์ สินค้า (ให้ adm เปิดสิทธิ์ที่หน้าพนักงาน)"}, status=403)
    d = request.data
    brand, model = str(d.get("brand") or "").strip(), str(d.get("model") or "").strip()
    color = str(d.get("color") or "").strip()
    url = str(d.get("image_url") or "").strip()
    if not brand or not model:
        return Response({"error": "กรุณาระบุยี่ห้อและรุ่น"}, status=400)
    if url and not (url.startswith("https://") or re.fullmatch(r"/public/media/\d+/", url)):
        return Response({"error": "ลิงก์รูปต้องขึ้นต้นด้วย https://"}, status=400)
    catalog.set_image(brand, model, color, url, d.get("source_url") or "", request.user.username)
    what = f"{brand} {model}" + (f" สี{color}" if color else " (รูปกลาง)")
    activity.note(request, ("ตั้งรูปแคตตาล็อก " if url else "ลบรูปแคตตาล็อก ") + what)
    return Response({"ok": True})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def catalog_brand_fetch(request):
    """
    adm: { brand, model, colors: [สีในสต็อก] } → หารูปจากเว็บแบรนด์ แล้วตั้งให้เลย
    (รูปกลาง = รูปแรกของรุ่น, สีที่จับคู่ได้ = รูปสีนั้น) สีที่ตั้งเองไว้แล้วไม่ทับ
    """
    if not _can_catalog(request.user):
        return Response({"error": "ต้องมีสิทธิ์ สินค้า (ให้ adm เปิดสิทธิ์ที่หน้าพนักงาน)"}, status=403)
    from api import brand_images
    d = request.data
    brand, model = str(d.get("brand") or "").strip(), str(d.get("model") or "").strip()
    colors = [str(c).strip() for c in (d.get("colors") or []) if str(c).strip()]
    if not brand or not model:
        return Response({"error": "กรุณาระบุยี่ห้อและรุ่น"}, status=400)
    r = brand_images.lookup(brand, model, colors)
    if not r.get("found"):
        return Response({"ok": False, "message": r.get("message", "ไม่เจอรูป")})
    have = {(k[2]): v for k, v in catalog.images().items() if k[0] == catalog.key(brand) and k[1] == catalog.key(model)}
    user, page, done = request.user.username, r["page_url"], []
    if not have.get(""):
        catalog.set_image(brand, model, "", r["image"], page, user)
        done.append("รูปกลาง")
    for sc, web in r["matches"].items():
        if not have.get(catalog.key(sc)):
            catalog.set_image(brand, model, sc, web["image"], page, user)
            done.append(f"สี{sc} ← {web['name']}")
    if done:
        activity.note(request, f"ดึงรูปแคตตาล็อกจากเว็บแบรนด์ {brand} {model}: " + ", ".join(done))
    miss = [c for c in colors if c not in r["matches"]]
    return Response({"ok": True, "page_url": page, "done": done, "unmatched": miss,
                     "web_colors": [{"name": c["name"], "image": c["image"]} for c in r["colors"]]})


# ---------- เว็บร้าน: ตั้งค่า / รูป / รายละเอียดรุ่น ----------
from django.http import HttpResponse, Http404  # noqa: E402

from api import site  # noqa: E402

SETTING_LABELS = {"tagline": "คำโปรย", "intro": "ข้อความหน้าแรก", "about": "เรื่องร้าน", "founded_year": "ปีที่เปิดร้าน",
                  "hours": "เวลาเปิดปิด", "line_url": "ลิงก์ LINE", "line_id": "LINE ID", "facebook_url": "เฟซบุ๊ก", "tiktok_url": "TikTok"}


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def site_settings(request):
    if not _is_adm(request.user):
        return Response({"error": "เฉพาะ adm"}, status=403)
    if request.method == "GET":
        return Response({"settings": site.get_settings(), "categories": site.CATEGORIES})
    if not isinstance(request.data, dict):
        return Response({"error": "ข้อมูลไม่ถูกต้อง"}, status=400)
    before = site.get_settings()
    after = site.save_settings(request.data, request.user.username)
    changed = [SETTING_LABELS[k] for k in SETTING_LABELS if before.get(k) != after.get(k)]
    if before["promos"] != after["promos"]:
        changed.append(f"โปรโมชั่น {len(before['promos'])} → {len(after['promos'])} รายการ")
    if before["gallery"] != after["gallery"]:
        changed.append(f"รูปร้าน {len(before['gallery'])} → {len(after['gallery'])} รูป")
    activity.note(request, "แก้ตั้งค่าเว็บร้าน: " + (", ".join(changed) or "ไม่มีอะไรเปลี่ยน"))
    return Response({"ok": True, "settings": after})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def site_media_upload(request):
    if not _can_catalog(request.user):
        return Response({"error": "ต้องมีสิทธิ์ สินค้า (ให้ adm เปิดสิทธิ์ที่หน้าพนักงาน)"}, status=403)
    f = request.FILES.get("file")
    data = f.read(site.MAX_MEDIA_BYTES + 1) if f else b""
    media_id, err = site.add_media(data, request.user.username)
    if err:
        return Response({"error": err}, status=400)
    return Response({"ok": True, "id": media_id, "url": f"/public/media/{media_id}/"})


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def public_media(request, media_id):
    got = site.get_media(media_id)
    if not got:
        raise Http404
    resp = HttpResponse(got[1], content_type=got[0])
    resp["Cache-Control"] = "public, max-age=31536000, immutable"  # รูปไม่เปลี่ยน (อัปใหม่ = id ใหม่)
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def catalog_model_info(request):
    if not _can_catalog(request.user):
        return Response({"error": "ต้องมีสิทธิ์ สินค้า (ให้ adm เปิดสิทธิ์ที่หน้าพนักงาน)"}, status=403)
    d = request.data if isinstance(request.data, dict) else {}
    brand, model = str(d.get("brand") or "").strip(), str(d.get("model") or "").strip()
    if not brand or not model:
        return Response({"error": "กรุณาระบุยี่ห้อและรุ่น"}, status=400)
    info = site.save_model_info(brand, model, d.get("info"), request.user.username)
    activity.note(request, f"แก้รายละเอียดรุ่นบนเว็บ {brand} {model}")
    return Response({"ok": True, "info": info})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def catalog_listed_model(request):
    """✅ เพิ่ม/แก้/ลบ รุ่นสั่งจอง (ไม่มีในสต็อก) {brand, model, colors: [..] หรือ "แดง, ดำ", delete?: true}"""
    if not _can_catalog(request.user):
        return Response({"error": "ต้องมีสิทธิ์ สินค้า (ให้ adm เปิดสิทธิ์ที่หน้าพนักงาน)"}, status=403)
    d = request.data if isinstance(request.data, dict) else {}
    brand, model = str(d.get("brand") or "").strip(), str(d.get("model") or "").strip()
    if not brand or not model:
        return Response({"error": "กรุณาระบุยี่ห้อและรุ่น"}, status=400)
    if len(brand) > 40 or len(model) > 200:
        return Response({"error": "ชื่อยี่ห้อหรือรุ่นยาวเกินไป"}, status=400)
    if d.get("delete"):
        n = site.delete_listed_model(brand, model)
        if n:
            activity.note(request, f"เอารุ่นที่เพิ่มเองออกจากเว็บ {brand} {model}")
        return Response({"ok": True, "deleted": n})
    colors, codes, image = d.get("colors"), d.get("codes"), d.get("image_url")
    if colors is not None and not isinstance(colors, (list, str)):
        return Response({"error": "สีต้องเป็นรายการ"}, status=400)
    if codes is not None and not isinstance(codes, (list, str)):
        return Response({"error": "รหัสรุ่นต้องเป็นรายการ"}, status=400)
    if image and not (isinstance(image, str) and (image.startswith("https://") or re.fullmatch(r"/public/media/\d+/", image))):
        return Response({"error": "ลิงก์รูปต้องขึ้นต้นด้วย https://"}, status=400)
    saved = site.save_listed_model(brand, model, colors or [], request.user.username, codes=codes or [])
    if image:
        catalog.set_image(saved["brand"], saved["name"], "", image, user=request.user.username)
    activity.note(request, f"เพิ่มรุ่นบนเว็บ {saved['brand']} {saved['name']} รหัส: {', '.join(saved['codes']) or '-'} สี: {', '.join(saved['colors']) or '-'}")
    return Response({"ok": True, "model": saved})
