"""
ลิงก์ผู้ตรวจสอบ - 1 บัญชีผู้ตรวจสอบ (mon) = 1 ลิงก์ เปิดบนมือถือไม่ต้องล็อกอิน ข้อมูลสดจาก POS

  GET  /exec-link/?user=<username>     (adm) ลิงก์ของผู้ตรวจสอบคนนั้น (ยังไม่มี = สร้างให้)
  POST /exec-link/reset/ {user}        (adm) เปลี่ยนลิงก์ใหม่ ลิงก์เดิมใช้ไม่ได้ทันที
  GET  /exec-view/<token>/?date=YYYY-MM-DD   (สาธารณะ - ต้องมี token ถูก) สรุปการเงินของวันนั้น
  POST /exec-view/<token>/receive/     กดรับเงิน (ในนามผู้ตรวจสอบเจ้าของลิงก์)
บัญชีถูกปิด / เปลี่ยนตำแหน่งจากผู้ตรวจสอบ = ลิงก์ใช้ไม่ได้ทันที

🔒 ดูได้ + รับเงินได้อย่างเดียว / ไม่มีต้นทุน กำไร / ไม่มีเบอร์โทร ที่อยู่ เลขบัตรลูกค้า
"""
import hmac
import secrets
from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.db import connection
from django.db.models import Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from api import activity, thaitime
from api.models import Order, User, NPGPayment, NPGAccount
from api.models.Cashflow import CashflowEntry
from api.models.CashHandover import CashHandover
from api.models.ExpenseRequest import ExpenseRequest
from api.models.ServiceRecord import ServiceRecord

try:
    from api.models.NPGPayment import NPGFee
except ImportError:
    NPGFee = None

BKK = ZoneInfo("Asia/Bangkok")


# ---------------------------------------------------------------- token (1 บัญชีผู้ตรวจสอบ = 1 ลิงก์)

def _ensure_table():
    with connection.cursor() as c:
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS exec_user_link (
                username VARCHAR(150) PRIMARY KEY,
                token VARCHAR(64) NOT NULL UNIQUE,
                created_at TIMESTAMP NULL,
                created_by VARCHAR(255) NOT NULL DEFAULT ''
            )
            """
        )


def _auditor(username):
    """บัญชีผู้ตรวจสอบที่ยังใช้งานอยู่ (ไม่ใช่ = None)"""
    u = User.objects.filter(username=username, is_active=True).first() if username else None
    return u if u and str(u.role or "").lower() == "mon" else None


def _get_link(username):
    _ensure_table()
    with connection.cursor() as c:
        c.execute("SELECT token, created_at, created_by FROM exec_user_link WHERE username = %s", [username])
        return c.fetchone()


def _set_link(username, by):
    _ensure_table()
    token = secrets.token_urlsafe(24)
    now = timezone.now()
    with connection.cursor() as c:
        c.execute("DELETE FROM exec_user_link WHERE username = %s", [username])
        c.execute("INSERT INTO exec_user_link (username, token, created_at, created_by) VALUES (%s, %s, %s, %s)",
                  [username, token, now, by])
    return token, now, by


def user_for_token(token):
    """token ในลิงก์ → บัญชีผู้ตรวจสอบเจ้าของลิงก์ (ลิงก์ผิด / ถูกเปลี่ยน / บัญชีถูกปิดหรือเปลี่ยนตำแหน่ง = None)"""
    if not token:
        return None
    _ensure_table()
    with connection.cursor() as c:
        c.execute("SELECT username, token FROM exec_user_link WHERE token = %s", [str(token)[:64]])
        row = c.fetchone()
    if not row or not hmac.compare_digest(str(row[1]), str(token)):
        return None
    return _auditor(row[0])


def _is_adm(request):
    return str(getattr(request.user, "role", "") or "").lower() == "adm"


def _link_json(username, row):
    token, created_at, created_by = row
    return {"username": username, "token": token, "created_at": created_at, "created_by": created_by}


def _pick_auditor(request, raw):
    if not _is_adm(request):
        return None, Response({"error": "เฉพาะ adm เท่านั้น"}, status=status.HTTP_403_FORBIDDEN)
    u = _auditor((raw or "").strip() if isinstance(raw, str) else "")
    if not u:
        return None, Response({"error": "ลิงก์มีได้เฉพาะบัญชีผู้ตรวจสอบที่ยังใช้งานอยู่"}, status=status.HTTP_400_BAD_REQUEST)
    return u, None


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def exec_link(request):
    """GET /exec-link/?user=<username ผู้ตรวจสอบ>  (adm) ลิงก์ของบัญชีนั้น (ยังไม่มี = สร้างให้)"""
    u, err = _pick_auditor(request, request.query_params.get("user"))
    if err:
        return err
    row = _get_link(u.username) or _set_link(u.username, request.user.username)
    return Response(_link_json(u.username, row))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def exec_link_reset(request):
    """POST /exec-link/reset/ {user}  (adm) เปลี่ยนลิงก์ใหม่ ลิงก์เดิมใช้ไม่ได้ทันที"""
    u, err = _pick_auditor(request, request.data.get("user"))
    if err:
        return err
    row = _set_link(u.username, request.user.username)
    activity.note(request, f"เปลี่ยนลิงก์ผู้ตรวจสอบของ {u.name or u.username} ใหม่ (ลิงก์เดิมใช้ไม่ได้แล้ว)")
    return Response(_link_json(u.username, row))


def _f(v):
    return float(v or 0)


def _names():
    out = {}
    for u in User.objects.all().only("username", "name"):
        out[u.username] = (getattr(u, "name", "") or u.username).strip()
    return out


def _local(dt):
    return timezone.localtime(dt, BKK) if dt else None


def _day_bounds(d):
    start = datetime.combine(d, time.min, tzinfo=BKK)
    return start, start + timedelta(days=1)


def _bank_of(source, source_id, cache):
    key = (source, source_id)
    if key in cache:
        return cache[key]
    bank = ""
    try:
        if source == "sale":
            bank = Order.objects.filter(pk=source_id).values_list("transfer_bank", flat=True).first() or ""
        elif source == "service":
            bank = ServiceRecord.objects.filter(pk=source_id).values_list("transfer_bank", flat=True).first() or ""
        elif source == "npg_payment":
            bank = NPGPayment.objects.filter(pk=source_id).values_list("transfer_bank", flat=True).first() or ""
        elif source == "npg_fee" and NPGFee is not None:
            bank = NPGFee.objects.filter(pk=source_id).values_list("transfer_bank", flat=True).first() or ""
    except Exception:
        bank = ""
    cache[key] = bank
    return bank


STATUS_LABEL = {"pending": "รอ adm รับ", "received": "รับแล้ว", "mismatch": "รับแล้ว (ยอดไม่ตรง)",
                "excluded": "ไม่ต้องส่ง", "cancelled": "ยกเลิก"}


def _handover_row(h, names):
    return {
        "id": h.id,
        "number": f"HO-{h.id:06d}",
        "sender": h.created_by_name or names.get(h.created_by_username, h.created_by_username),
        "send_to": getattr(h, "send_to_name", "") or "",
        "total": _f(h.total),
        "status": h.status,
        "status_label": STATUS_LABEL.get(h.status, h.status),
        "received_amount": _f(h.received_amount) if h.received_amount is not None else None,
        "received_by": names.get(h.received_by, h.received_by),
        "received_at": _local(h.received_at),
        "created_at": _local(h.created_at),
        "items": h.items.count(),
        "note": h.received_note or h.note or "",
    }


def build_summary(d):
    from api.views.CashflowView import _build_day_payload
    from api.views.CashHandoverViewSet import _collect_unsent

    names = _names()
    day_start, day_end = _day_bounds(d)

    # 1) ขายรถ
    orders = (Order.objects.filter(transaction_type="ขาย", sale_date=d)
              .select_related("customer", "seller").prefetch_related("bikes").order_by("created_at"))
    sale_rows, by_type = [], defaultdict(lambda: {"count": 0, "amount": 0.0})
    for o in orders:
        bike = o.bikes.first()
        method = o.payment_method or "-"
        if o.finance_provider and method != "เงินสด":
            method = f"{method} ({o.finance_provider})"
        price = _f(o.sale_price) or _f(o.total)
        by_type[o.payment_method or "-"]["count"] += 1
        by_type[o.payment_method or "-"]["amount"] += price
        sale_rows.append({
            "doc": f"PH-{o.id:08d}",
            "time": _local(o.created_at),
            "customer": o.customer.name if o.customer else "-",
            "model": f"{bike.brand or ''} {bike.model_name or ''}".strip() if bike else "-",
            "method": method,
            "pay_with": o.payment_type or "",
            "bank": o.transfer_bank or "",
            "price": price,
            "down_payment": _f(o.down_payment),
            "seller": (getattr(o.seller, "name", "") or o.seller.username) if o.seller else "-",
            "pending": getattr(o, "sale_status", "completed") == "pending",
        })
    month = Order.objects.filter(transaction_type="ขาย", sale_date__year=d.year, sale_date__month=d.month,
                                 sale_date__lte=d)

    # 2) งานบริการ
    services = ServiceRecord.objects.filter(created_at__gte=day_start, created_at__lt=day_end)
    svc_by_type = defaultdict(lambda: {"count": 0, "amount": 0.0})
    for s in services:
        svc_by_type[s.transaction_type or "-"]["count"] += 1
        svc_by_type[s.transaction_type or "-"]["amount"] += _f(s.total)

    # 3) รายรับ-รายจ่าย (เงินสดในลิ้นชัก + เงินโอน)
    day = _build_day_payload(d.isoformat())
    cash, transfer = day["cash"], day["transfer"]

    bank_cache, by_bank = {}, defaultdict(lambda: {"count": 0, "amount": 0.0})
    transfer_rows = []
    for e in CashflowEntry.objects.filter(date=d, section="transfer").order_by("seq"):
        if not e.income:
            continue
        src = getattr(e, "auto_source", "") or ""
        if src in ("void", "void_src"):
            bank = "ยกเลิก/ปรับยอด"
        else:
            bank = _bank_of(src, e.auto_source_id, bank_cache) if src else ""
            bank = bank or "ไม่ระบุธนาคาร"
        by_bank[bank]["count"] += 1
        by_bank[bank]["amount"] += _f(e.income)
        transfer_rows.append({"description": e.description, "amount": _f(e.income), "bank": bank,
                              "by": e.created_by})

    expenses = []
    for e in CashflowEntry.objects.filter(date=d).order_by("section", "seq"):
        if e.expense:
            expenses.append({"description": e.description, "amount": _f(e.expense), "by": e.created_by,
                             "section": "เงินสด" if e.section == "cash" else "เงินโอน"})

    # 4) ส่งเงิน - ใบที่ส่ง/รับในวันนั้น + ใบที่ยังรอ adm รับ (ทุกวัน)
    hs = (CashHandover.objects.filter(created_at__gte=day_start, created_at__lt=day_end)
          | CashHandover.objects.filter(received_at__gte=day_start, received_at__lt=day_end))
    handovers = [_handover_row(h, names) for h in hs.distinct().order_by("created_at")]
    pending = [_handover_row(h, names) for h in CashHandover.objects.filter(status="pending").order_by("created_at")]

    # 5) เงินสดค้างส่ง (ตอนนี้) แยกรายคน
    per = defaultdict(lambda: {"count": 0, "amount": Decimal("0"), "oldest": None})
    for r in _collect_unsent():
        p = per[r["username"]]
        p["count"] += 1
        p["amount"] += r["amount"]
        if r["record_date"] and (p["oldest"] is None or r["record_date"] < p["oldest"]):
            p["oldest"] = r["record_date"]
    unsent = sorted(
        [{"name": names.get(u, u or "-"), "count": v["count"], "amount": _f(v["amount"]), "oldest": _local(v["oldest"])}
         for u, v in per.items()],
        key=lambda x: -x["amount"],
    )

    # 6) คำขอเบิกที่รออนุมัติ
    reqs = ExpenseRequest.objects.filter(status="pending").order_by("created_at")
    requests_pending = [{"by": r.created_by_name or r.created_by_username, "description": r.description,
                         "amount": _f(r.amount), "created_at": _local(r.created_at)} for r in reqs]

    # 7) NPG
    pays = NPGPayment.objects.filter(payment_date=d)
    pay_agg = pays.aggregate(amount=Sum("amount_paid"), late=Sum("late_fee"))
    accounts = NPGAccount.objects.all()
    npg = {
        "payments_count": pays.count(),
        "payments_amount": _f(pay_agg["amount"]),
        "late_fee": _f(pay_agg["late"]),
        "active_accounts": accounts.filter(status__in=["active", "overdue"]).count(),
        "overdue_accounts": accounts.filter(status__in=["active", "overdue"],
                                            next_payment_date__lt=thaitime.today()).count(),
        "remaining": _f(accounts.filter(status__in=["active", "overdue"]).aggregate(t=Sum("remaining_balance"))["t"]),
    }
    if NPGFee is not None:
        try:
            npg["fees_amount"] = _f(NPGFee.objects.filter(fee_date=d).aggregate(t=Sum("amount"))["t"])
        except Exception:
            npg["fees_amount"] = 0.0

    ct, tt = cash["totals"], transfer["totals"]
    cc = day["cashCount"]
    return {
        "date": d.isoformat(),
        "today": thaitime.today().isoformat(),
        "generated_at": _local(timezone.now()),
        "sales": {
            "count": len(sale_rows),
            "amount": sum(r["price"] for r in sale_rows),
            "by_type": [{"type": k, **v} for k, v in by_type.items()],
            "rows": sale_rows,
            "month_count": month.count(),
            "month_amount": sum(_f(sp) or _f(t) for sp, t in month.values_list("sale_price", "total")),
        },
        "service": {
            "count": services.count(),
            "amount": sum(v["amount"] for v in svc_by_type.values()),
            "by_type": [{"type": k, **v} for k, v in svc_by_type.items()],
        },
        "cash": {
            "opening": _f(cash["opening"]), "income": _f(ct["income"]), "cash_in": _f(ct["cash_in"]),
            "sent": _f(ct["sent"]), "expense": _f(ct["expense"]), "change": _f(ct["change"]),
            "deposit_return": _f(ct["deposit_return"]), "closing": _f(cash["closing"]),
            "counted": _f(cc["countedAmount"]) if cc["countedAmount"] is not None else None,
            "counted_by": cc["countedBy"], "counted_at": cc["countedAt"],
            "diff": _f(cc["diff"]) if cc["diff"] is not None else None,
        },
        "transfer": {
            "income": _f(tt["income"]), "expense": _f(tt["expense"]), "sent": _f(tt["sent"]),
            "by_bank": sorted([{"bank": k, **v} for k, v in by_bank.items()], key=lambda x: -x["amount"]),
            "rows": transfer_rows,
        },
        "expenses": {"total": sum(x["amount"] for x in expenses), "rows": expenses},
        "handovers": handovers,
        "handovers_pending": pending,
        "unsent": {"total": sum(x["amount"] for x in unsent), "by_person": unsent},
        "expense_requests": {"count": len(requests_pending), "total": sum(x["amount"] for x in requests_pending),
                             "rows": requests_pending},
        "npg": npg,
    }


def _viewer_json(u):
    return {"username": u.username, "name": u.name or u.username}


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def exec_view(request, token):
    u = user_for_token(token)
    if not u:
        return Response({"error": "ลิงก์ไม่ถูกต้อง หรือถูกเปลี่ยนแล้ว"}, status=status.HTTP_404_NOT_FOUND)
    raw = request.query_params.get("date")
    d = thaitime.today()
    if raw:
        try:
            d = datetime.strptime(raw, "%Y-%m-%d").date()
        except ValueError:
            return Response({"error": "วันที่ไม่ถูกต้อง"}, status=status.HTTP_400_BAD_REQUEST)
    data = build_summary(d)
    data["viewer"] = _viewer_json(u)
    return Response(data)


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def exec_receive(request, token):
    """POST /exec-view/<token>/receive/ {id, received_amount?, note?}  ผู้ตรวจสอบกดรับเงินจากลิงก์ (ในนามบัญชีของลิงก์)"""
    from api.views.CashHandoverViewSet import receive_handover

    u = user_for_token(token)
    if not u:
        return Response({"error": "ลิงก์ไม่ถูกต้อง หรือถูกเปลี่ยนแล้ว"}, status=status.HTTP_404_NOT_FOUND)
    try:
        pk = int(request.data.get("id"))
    except (TypeError, ValueError):
        return Response({"error": "ไม่พบใบส่งเงิน"}, status=status.HTTP_400_BAD_REQUEST)
    raw = getattr(request, "_request", request)
    raw._activity_username = u.username  # บันทึกประวัติในชื่อผู้ตรวจสอบ (ลิงก์ไม่มีการล็อกอิน)
    h, err = receive_handover(pk, u, request.data.get("received_amount"), request.data.get("note"))
    if err:
        return err
    activity.note(request, f"{u.name or u.username} รับเงิน HO-{h.id:06d} ผ่านลิงก์ผู้ตรวจสอบ · "
                           f"ส่ง {float(h.total):,.2f} → รับ {float(h.received_amount):,.2f}")
    return Response({"ok": True, "id": h.id, "status": h.status})
