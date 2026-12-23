"""
✅ บริษัทไฟแนนซ์ (เมนู ใบเสร็จ → ไฟแนนซ์)
GET    /finance-companies/            ทั้งหมด (?active=1 เฉพาะที่เปิดใช้ - ใช้ตอนขาย) + เติมรายชื่อจากการขายเดิมให้เอง
POST   /finance-companies/            (adm) เพิ่ม { name, legal_name?, tax_id?, branch?, address?, phone? }
PATCH  /finance-companies/<id>/       (adm) แก้ - เปลี่ยน "ชื่อ" ไม่ได้ถ้ามีการขายใช้ชื่อนี้แล้ว
DELETE /finance-companies/<id>/       (adm) ลบได้เฉพาะที่ยังไม่มีการขาย (มีแล้วให้ปิดใช้งานแทน)
"""
from rest_framework.decorators import api_view
from rest_framework.response import Response

from api import activity, finance_companies as fc


def _err(msg, code=400):
    return Response({"error": msg}, status=code)


def _clean(data, partial):
    out = {}
    if "name" in data or not partial:
        name = str(data.get("name") or "").strip()
        if not name:
            return None, "กรุณากรอกชื่อไฟแนนซ์"
        if not fc.is_finance_name(name):
            return None, f'ใช้ชื่อ "{name}" ไม่ได้'
        out["name"] = name[:50]
    for f, n in (("legal_name", 255), ("branch", 100), ("phone", 30), ("address", 500)):
        if f in data:
            out[f] = str(data.get(f) or "").strip()[:n]
    if "tax_id" in data:
        tax = "".join(ch for ch in str(data.get("tax_id") or "") if ch.isdigit())
        if tax and len(tax) != 13:
            return None, "เลขประจำตัวผู้เสียภาษีต้องมี 13 หลัก"
        out["tax_id"] = tax
    if "is_active" in data:
        out["is_active"] = data.get("is_active") not in (False, "false", "0", 0)
    if "sort_order" in data:
        try:
            out["sort_order"] = int(data.get("sort_order") or 0)
        except (TypeError, ValueError):
            return None, "ลำดับต้องเป็นตัวเลข"
    return out, None


@api_view(["GET", "POST"])
def finance_company_list(request):
    if request.method == "POST":
        if not activity.is_admin(request.user):
            return _err("เฉพาะ adm เพิ่มไฟแนนซ์ได้", 403)
        fields, msg = _clean(request.data, partial=False)
        if msg:
            return _err(msg)
        if any(r["name"] == fields["name"] for r in fc._fetch()):
            return _err(f'มีไฟแนนซ์ชื่อ "{fields["name"]}" อยู่แล้ว')
        row = fc.create(fields)
        activity.note(request, f"เพิ่มไฟแนนซ์ {row['name']}")
        return Response(row, status=201)

    fc.sync_from_orders()
    rows = fc._fetch("WHERE is_active = %s", [True]) if request.query_params.get("active") in ("1", "true") else fc._fetch()
    counts = fc.order_counts()
    for r in rows:
        r["order_count"] = counts.get(r["name"], 0)
    return Response(rows)


@api_view(["GET", "PATCH", "DELETE"])
def finance_company_detail(request, pk):
    row = fc.get(pk)
    if not row:
        return _err("ไม่พบไฟแนนซ์", 404)
    if request.method == "GET":
        return Response(row)
    if not activity.is_admin(request.user):
        return _err("เฉพาะ adm แก้ไขไฟแนนซ์ได้", 403)

    if request.method == "DELETE":
        if fc.order_count(row["name"]) > 0:
            return _err("ลบไม่ได้ เพราะมีการขายใช้ไฟแนนซ์นี้แล้ว ให้ปิดใช้งานแทน")
        if row["name"] in fc.DEFAULT_NAMES:
            # รายชื่อเริ่มต้นจะถูกเติมกลับเองตอนโหลด → ปิดใช้งานแทนการลบ
            row = fc.update(pk, {"is_active": False})
            activity.note(request, f"ปิดใช้งานไฟแนนซ์ {row['name']}")
            return Response(row)
        fc.delete(pk)
        activity.note(request, f"ลบไฟแนนซ์ {row['name']}")
        return Response(status=204)

    fields, msg = _clean(request.data, partial=True)
    if msg:
        return _err(msg)
    new_name = fields.get("name")
    if new_name and new_name != row["name"]:
        if fc.order_count(row["name"]) > 0:
            return _err('เปลี่ยนชื่อไม่ได้ เพราะมีการขายใช้ชื่อนี้แล้ว (แก้ "ชื่อเต็มตามทะเบียน" แทนได้)')
        if any(r["name"] == new_name for r in fc._fetch()):
            return _err(f'มีไฟแนนซ์ชื่อ "{new_name}" อยู่แล้ว')
    new = fc.update(pk, fields)
    changed = [k for k in fields if row.get(k) != new.get(k)]
    if changed:
        activity.note(request, f"แก้ไฟแนนซ์ {new['name']} ({', '.join(changed)})")
    return Response(new)
