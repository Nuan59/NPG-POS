"""
✅ แคตตาล็อกหน้าร้าน
GET  /public/catalog/          สาธารณะ (ไม่ต้องล็อกอิน) รุ่นมือ 1 ที่มีในสต็อก + สี + รูป + ราคาขาย
GET  /catalog/admin/           adm: รุ่นทั้งหมด + สีไหนยังไม่มีรูป
POST /catalog/images/          adm: { brand, model, color ('' = รูปกลางของรุ่น), image_url, source_url? } image_url ว่าง = ลบ
"""
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from api import activity, catalog


def _is_adm(user):
    return str(getattr(user, "role", "") or "").lower() == "adm"


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def public_catalog(request):
    models = catalog.build()
    brands = []
    for m in models:
        if m["brand"] not in brands:
            brands.append(m["brand"])
    resp = Response({"shop": catalog.SHOP, "brands": brands, "models": models})
    resp["Cache-Control"] = "public, max-age=60"
    return resp


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def catalog_admin(request):
    if not _is_adm(request.user):
        return Response({"error": "เฉพาะ adm"}, status=403)
    return Response({"models": catalog.build(include_missing=True)})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def catalog_set_image(request):
    if not _is_adm(request.user):
        return Response({"error": "เฉพาะ adm"}, status=403)
    d = request.data
    brand, model = str(d.get("brand") or "").strip(), str(d.get("model") or "").strip()
    color = str(d.get("color") or "").strip()
    url = str(d.get("image_url") or "").strip()
    if not brand or not model:
        return Response({"error": "กรุณาระบุยี่ห้อและรุ่น"}, status=400)
    if url and not url.startswith("https://"):
        return Response({"error": "ลิงก์รูปต้องขึ้นต้นด้วย https://"}, status=400)
    catalog.set_image(brand, model, color, url, d.get("source_url") or "", request.user.username)
    what = f"{brand} {model}" + (f" สี{color}" if color else " (รูปกลาง)")
    activity.note(request, ("ตั้งรูปแคตตาล็อก " if url else "ลบรูปแคตตาล็อก ") + what)
    return Response({"ok": True})
