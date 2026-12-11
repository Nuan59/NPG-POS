from decimal import Decimal, InvalidOperation
from datetime import date, datetime
from zoneinfo import ZoneInfo
import traceback

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ParseError
from django.db import transaction
from django.db.models import Sum, F, Max
from django.utils import timezone

from api.models.Cashflow import CashflowEntry, CashflowDayMeta
from api import activity


def _net_expr():
    # ✅ cash_in (เปิดบิล) บวกเข้ายอดคงเหลือเหมือน income แต่แยกคอลัมน์เพื่อไม่ให้ปนกับรายได้จริง
    return F("income") - F("sent") - F("expense") - F("change") - F("deposit_return") + F("cash_in")


# ================== รายรับอัตโนมัติ ==================
# ✅ รับเงินจากลูกค้า (จบรายการขาย / งานบริการ / ค่างวด NPG / ค่าธรรมเนียม NPG) → ลง "รายรับ" ให้เอง
#    เงินสด → ส่วนเงินสด (เงินในลิ้นชัก) / เงินโอน → ส่วนโอน / แบ่งจ่าย → แยกสองส่วน / เช็ค → ไม่ลง
#    1 รายการต้นทาง = แถวละ 1 ต่อส่วน (ชี้กลับด้วย auto_source + auto_source_id) แก้/ลบตามต้นทางได้

def split_payment(total, payment_type, cash_amount=None):
    """แยกยอดเป็น (เงินสด, เงินโอน) ตามรูปแบบการชำระ"""
    total = Decimal(str(total or 0))
    if total <= 0:
        return Decimal("0"), Decimal("0")
    if payment_type == "เงินโอน":
        return Decimal("0"), total
    if payment_type in ("เงินสด", "แบ่งจ่าย"):
        # ระบุยอดเงินสดไว้ (แบ่งจ่าย / adm แก้ยอดเงินสดในระบบส่งเงิน) → ที่เหลือคือโอน
        # ไม่ระบุ → เงินสดทั้งหมด (เหมือน _cash_part ในระบบส่งเงินทุกกรณี - ยอดค้างส่งกับรายรับเงินสดเท่ากันเสมอ
        # เช่น ปิดบัญชี NPG แบบแบ่งจ่ายที่ไม่มีช่องกรอกเงินสด → adm แก้ยอดเงินสดได้ในหน้าส่งเงิน แล้วรายรับแก้ตาม)
        if cash_amount is None:
            return total, Decimal("0")
        cash = min(Decimal(str(cash_amount)), total)
        return cash, total - cash
    return Decimal("0"), Decimal("0")  # เช็ค / สินเชื่อ / ไม่ระบุ - ไม่ใช่เงินเข้าวันนี้


def sync_auto_income(source, source_id, cash, transfer, description=None, created_by="", entry_date=None,
                     only_if_exists=False):
    """
    สร้าง / แก้ยอด / ลบ แถวรายรับอัตโนมัติของรายการต้นทาง
    - มีแถวเดิม → แก้ยอด + คำอธิบาย (คงวันที่เดิม) / ยอด 0 → ลบแถว
    - ไม่มี → สร้างใหม่ (วันที่ entry_date หรือวันนี้ตามเวลาไทย)
    - description=None → คงคำอธิบายเดิม / only_if_exists=True → แก้เฉพาะรายการที่เคยลงอัตโนมัติไว้แล้ว
      (ใช้ตอน adm แก้ยอดเงินสดย้อนหลัง - รายการเก่าก่อนมีระบบนี้จะไม่ถูกเพิ่มแถวใหม่)
    ห่อ savepoint + try ไว้ - ถ้ามีปัญหา (เช่น ยังไม่ได้เพิ่มคอลัมน์) ไม่ให้การขาย/รับเงินพัง
    """
    try:
        with transaction.atomic():
            existing = CashflowEntry.objects.filter(auto_source=source, auto_source_id=source_id)
            if only_if_exists and not existing.exists():
                return
            if description is None:
                description = (existing.values_list("description", flat=True).first() or "รับเงิน")
            for section, amount in (("cash", cash), ("transfer", transfer)):
                amount = Decimal(str(amount or 0))
                entry = CashflowEntry.objects.filter(
                    auto_source=source, auto_source_id=source_id, section=section
                ).first()
                if amount <= 0:
                    if entry:
                        entry.delete()
                    continue
                if entry:
                    entry.income = amount
                    entry.description = description[:255]
                    entry.save(update_fields=["income", "description"])
                    continue
                d = entry_date or timezone.localtime(timezone.now(), ZoneInfo("Asia/Bangkok")).date()
                next_seq = (CashflowEntry.objects.filter(date=d, section=section).aggregate(m=Max("seq"))["m"] or -1) + 1
                CashflowEntry.objects.create(
                    date=d, section=section, seq=next_seq, description=description[:255],
                    income=amount, created_by=created_by or "",
                    auto_source=source, auto_source_id=source_id,
                )
    except Exception:
        traceback.print_exc()


def _sent_row_max(e):
    try:
        from api.views.CashHandoverViewSet import sent_row_max
        return sent_row_max(e)
    except Exception:
        traceback.print_exc()
        return None


def _today_bkk():
    return timezone.localtime(timezone.now(), ZoneInfo("Asia/Bangkok")).date()


def remove_auto_income(source, source_id, created_by=""):
    """
    รายการต้นทางถูกลบ / ยกเลิก (ลบรายการขาย / งานบริการ / ค่างวด / ค่าธรรมเนียม)
    - แถวของ "วันนี้" → ลบทิ้งเลย
    - แถวของ "วันก่อน" → คงไว้ (ยอดของวันที่นับเงิน/เช็คไปแล้วไม่เปลี่ยน) แล้วลงแถว "ยกเลิก" ยอดติดลบวันนี้แทน
      (auto_source = void / แถวเดิมเปลี่ยนเป็น void_src ไม่ให้ถูกยกเลิกซ้ำ - ทั้งสองแถวแก้/ลบในหน้ารายรับ-รายจ่ายไม่ได้)
    """
    try:
        with transaction.atomic():
            today = _today_bkk()
            for e in list(CashflowEntry.objects.filter(auto_source=source, auto_source_id=source_id)):
                if e.date >= today:
                    e.delete()
                    continue
                desc = e.description or ""
                if desc.startswith("รับเงิน · "):
                    desc = desc[len("รับเงิน · "):]
                next_seq = (CashflowEntry.objects.filter(date=today, section=e.section).aggregate(m=Max("seq"))["m"] or -1) + 1
                CashflowEntry.objects.create(
                    date=today, section=e.section, seq=next_seq,
                    description=f"ยกเลิก · {desc} (รับเมื่อ {e.date:%d/%m/%Y})"[:255],
                    income=-e.income, created_by=created_by or "",
                    auto_source="void", auto_source_id=e.id,
                )
                e.auto_source = "void_src"
                e.save(update_fields=["auto_source"])
    except Exception:
        traceback.print_exc()


def handover_block(source, source_id):
    """
    ✅ รายการที่อยู่ในการส่งเงินแล้ว ห้ามลบ / แก้ยอด (ไม่งั้นรายรับเปลี่ยน แต่แถว "ส่งเงิน" ยังเท่าเดิม ลิ้นชักเพี้ยน)
    คืนข้อความ error / None ถ้าแก้ได้ (รายการที่ adm "ตัดออก ไม่ต้องส่ง" แก้ได้ เพราะไม่มีแถวส่งเงิน)
    """
    try:
        from api.models.CashHandover import CashHandoverItem
        if CashHandoverItem.objects.filter(source=source, source_id=source_id).exclude(
            handover__status="excluded"
        ).exists():
            return 'รายการนี้ส่งเงินไปแล้ว ให้ adm กด "ยกเลิกการส่ง" ก่อน แล้วค่อยแก้หรือลบ'
    except Exception:
        traceback.print_exc()
    return None


def _auto_locked(e):
    """แถวอัตโนมัติ (ไม่ใช่แถวส่งเงิน) ที่รายการต้นทางส่งเงินไปแล้ว → คืนข้อความเหตุผล / None = adm แก้ได้"""
    src = getattr(e, "auto_source", "") or ""
    if not src or src in ("handover", "void", "void_src") or not e.auto_source_id:
        return None
    return handover_block(src, e.auto_source_id)


_AMOUNT_FIELDS = [("income", "รายรับ"), ("sent", "ส่งเงิน"), ("expense", "รายจ่าย"), ("change", "ทอนเงิน"),
                  ("deposit_return", "คืนมัดจำ"), ("cash_in", "เปิดบิล")]


def _row_text(e):
    """แถวรายรับ-รายจ่ายเป็นข้อความสั้นๆ สำหรับบันทึกการทำงาน เช่น "ค่าน้ำมัน รายจ่าย 300" """
    parts = []
    for f, label in _AMOUNT_FIELDS:
        try:
            v = Decimal(str(getattr(e, f, 0) or 0))
        except InvalidOperation:
            continue
        if v:
            parts.append(f"{label} {v:,.2f}".rstrip("0").rstrip("."))
    return f"{(e.description or '-')[:60]} {' '.join(parts) or '0'}"


def _section_opening(section: str, date_str: str) -> Decimal:
    """
    ยอดยกมาของ section (cash/transfer) ณ วันที่ date_str (ยอดก่อนเริ่มวันนั้น)
    - cash: สะสมต่อเนื่อง หา override ล่าสุดก่อนหน้าวันนี้ก่อน ถ้าไม่มีให้เริ่มจาก 0 ที่รายการแรกสุด
    - transfer: ✅ ไม่ยกยอดข้ามวัน เริ่มที่ 0 ทุกวัน (ใช้ override ของ "วันนั้นเอง" ถ้าเคยตั้งไว้)
    """
    if section == "transfer":
        meta = CashflowDayMeta.objects.filter(date=date_str).first()
        if meta and meta.transfer_opening_override is not None:
            return Decimal(meta.transfer_opening_override)
        return Decimal("0")

    override_field = "cash_opening_override" if section == "cash" else "transfer_opening_override"

    latest_override = (
        CashflowDayMeta.objects.filter(date__lt=date_str)
        .exclude(**{f"{override_field}__isnull": True})
        .order_by("-date")
        .first()
    )

    if latest_override:
        base = getattr(latest_override, override_field) or Decimal("0")
        start_date = latest_override.date
    else:
        base = Decimal("0")
        first_entry = CashflowEntry.objects.filter(section=section).order_by("date").first()
        if not first_entry:
            return base
        start_date = first_entry.date

    net_sum = (
        CashflowEntry.objects.filter(section=section, date__gte=start_date, date__lt=date_str)
        .aggregate(total=Sum(_net_expr()))
        .get("total")
    )
    return base + (net_sum or Decimal("0"))


def _calc_section(entries, opening: Decimal):
    running = opening
    rows = []
    totals = {
        "income": Decimal("0"), "sent": Decimal("0"), "expense": Decimal("0"),
        "change": Decimal("0"), "deposit_return": Decimal("0"), "cash_in": Decimal("0"),
    }
    for e in entries:
        running = running + e.income - e.sent - e.expense - e.change - e.deposit_return + e.cash_in
        totals["income"] += e.income
        totals["sent"] += e.sent
        totals["expense"] += e.expense
        totals["change"] += e.change
        totals["deposit_return"] += e.deposit_return
        totals["cash_in"] += e.cash_in
        rows.append({
            "id": e.id,
            "description": e.description,
            "income": e.income,
            "sent": e.sent,
            "expense": e.expense,
            "change": e.change,
            "depositReturn": e.deposit_return,
            "cashIn": e.cash_in,
            "createdBy": e.created_by,
            # ✅ รายรับที่ระบบลงให้เอง (ใช้ติดป้าย "อัตโนมัติ" ในหน้าเว็บ)
            "auto": bool(getattr(e, "auto_source", "")),
            # ✅ แถวอัตโนมัติที่ส่งเงินไปแล้ว - adm แก้ได้ แต่หน้าเว็บโชว์คำเตือน
            "autoLocked": _auto_locked(e),
            # ✅ แถว "ส่งเงิน" รายรายการ - adm แก้ยอด (ไม่เกิน maxAmount) / ลบ (ยกเลิกการส่งรายการนั้น) ได้
            "handover": getattr(e, "auto_source", "") == "handover",
            "maxAmount": _sent_row_max(e) if getattr(e, "auto_source", "") == "handover" else None,
            "balance": running,
        })
    return rows, totals, running


def _build_day_payload(date_str: str) -> dict:
    cash_entries = CashflowEntry.objects.filter(date=date_str, section="cash").order_by("seq")
    transfer_entries = CashflowEntry.objects.filter(date=date_str, section="transfer").order_by("seq")

    cash_opening = _section_opening("cash", date_str)
    transfer_opening = _section_opening("transfer", date_str)

    cash_rows, cash_totals, cash_closing = _calc_section(cash_entries, cash_opening)
    transfer_rows, transfer_totals, transfer_closing = _calc_section(transfer_entries, transfer_opening)

    meta = CashflowDayMeta.objects.filter(date=date_str).first()

    return {
        "date": date_str,
        "cash": {
            "opening": cash_opening,
            "openingOverride": meta.cash_opening_override if meta else None,
            "rows": cash_rows, "totals": cash_totals, "closing": cash_closing,
        },
        "transfer": {
            "opening": transfer_opening,
            "openingOverride": meta.transfer_opening_override if meta else None,
            "rows": transfer_rows, "totals": transfer_totals, "closing": transfer_closing,
        },
        "checkerName": meta.checker_name if meta else "",
        "checkerDate": meta.checker_date if meta else None,
        # ✅ ประวัติการนับเงินสดปลายวัน (ถ้าเคยบันทึกไว้) - แค่บันทึกไว้ดู ไม่มีผลกับยอดคำนวณ
        "cashCount": {
            "countedAmount": meta.counted_cash_amount if meta else None,
            "countedBy": meta.counted_by if meta else "",
            "countedAt": meta.counted_at if meta else None,
            "systemAmount": cash_closing,
            "diff": (meta.counted_cash_amount - cash_closing) if (meta and meta.counted_cash_amount is not None) else None,
        },
    }


class CashflowViewSet(viewsets.ViewSet):
    """
    GET  /cashflow/day/?date=YYYY-MM-DD
    POST /cashflow/save_day/   body: { date, cashRows, transferRows, cashOpeningOverride, transferOpeningOverride, checkerName, checkerDate }
                                แต่ละแถวใน cashRows/transferRows รับ createdBy (ชื่อพนักงานที่บันทึก)
    GET  /cashflow/month/?month=YYYY-MM
    GET  /cashflow/today-summary/   สรุปยอดคงเหลือวันนี้แบบสั้น (ใช้กับการ์ดหน้า Dashboard หลัก)
    """

    @action(detail=False, methods=["get"], url_path="day")
    def day(self, request):
        date_str = request.query_params.get("date")
        if not date_str:
            return Response({"error": "ต้องระบุ date"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            datetime.strptime(str(date_str), "%Y-%m-%d")
        except ValueError:
            return Response({"error": "วันที่ไม่ถูกต้อง (YYYY-MM-DD)"}, status=status.HTTP_400_BAD_REQUEST)
        return Response(_build_day_payload(date_str))

    @action(detail=False, methods=["post"], url_path="record_count")
    def record_count(self, request):
        """
        บันทึกการนับเงินสดปลายวัน - แค่บันทึกไว้เป็นประวัติเฉยๆ ไม่มีผลกับยอดคำนวณในระบบเลย
        body: { date, countedAmount }
        """
        try:
            data = request.data
            date_str = data.get("date")
            if not date_str:
                return Response({"error": "ต้องระบุ date"}, status=status.HTTP_400_BAD_REQUEST)
            try:
                datetime.strptime(str(date_str), "%Y-%m-%d")
            except ValueError:
                return Response({"error": "วันที่ไม่ถูกต้อง (YYYY-MM-DD)"}, status=status.HTTP_400_BAD_REQUEST)
            for key in ("cashRows", "transferRows"):
                if data.get(key) is not None and not isinstance(data.get(key), list):
                    return Response({"error": f"{key} ต้องเป็นรายการ"}, status=status.HTTP_400_BAD_REQUEST)

            counted_amount_raw = data.get("countedAmount")
            if counted_amount_raw in ("", None):
                return Response({"error": "ต้องระบุยอดที่นับได้"}, status=status.HTTP_400_BAD_REQUEST)

            try:
                counted_amount = Decimal(str(counted_amount_raw))
            except InvalidOperation:
                return Response({"error": "ยอดที่นับได้ไม่ใช่ตัวเลขที่ถูกต้อง"}, status=status.HTTP_400_BAD_REQUEST)

            try:
                counted_by = getattr(request.user, "name", None) or getattr(request.user, "username", "") or ""
            except Exception:
                counted_by = ""

            from django.utils import timezone

            meta, _created = CashflowDayMeta.objects.get_or_create(date=date_str)
            meta.counted_cash_amount = counted_amount
            meta.counted_by = counted_by
            meta.counted_at = timezone.now()
            meta.save()

            return Response(_build_day_payload(date_str))
        except ParseError:
            raise  # body ไม่ใช่ JSON ที่ถูกต้อง → ให้ DRF ตอบ 400 (เดิมถูกจับเป็น 500)
        except Exception as e:
            traceback.print_exc()
            return Response({"error": f"{type(e).__name__}: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=["post"], url_path="save_day")
    def save_day(self, request):
        # ✅ ครอบทั้งฟังก์ชันด้วย try/except ชั่วคราว - production ปิด DEBUG ทำให้ error 500 จริง
        # ไม่โชว์รายละเอียดกลับมาที่ browser เลย (เห็นแค่หน้า HTML ทั่วไป) ครอบแบบนี้จะได้เห็น
        # ข้อความ error จริงใน response ตรงๆ ไม่ต้องไปงมใน Railway logs
        try:
            data = request.data
            date_str = data.get("date")
            if not date_str:
                return Response({"error": "ต้องระบุ date"}, status=status.HTTP_400_BAD_REQUEST)
            try:
                datetime.strptime(str(date_str), "%Y-%m-%d")
            except ValueError:
                return Response({"error": "วันที่ไม่ถูกต้อง (YYYY-MM-DD)"}, status=status.HTTP_400_BAD_REQUEST)
            for key in ("cashRows", "transferRows"):
                if data.get(key) is not None and not isinstance(data.get(key), list):
                    return Response({"error": f"{key} ต้องเป็นรายการ"}, status=status.HTTP_400_BAD_REQUEST)

            # ผู้ใช้ปัจจุบัน (เผื่อแถวไหนไม่ได้แนบ createdBy มาจาก frontend ให้ fallback มาใช้อันนี้)
            try:
                current_user_name = getattr(request.user, "name", None) or getattr(request.user, "username", "") or ""
            except Exception:
                current_user_name = ""
            is_admin = str(getattr(request.user, "role", "") or "").lower() in ("adm", "admin", "administrator")
            from api.views.CashHandoverViewSet import cancel_linked_row, cancel_sent_row, edit_linked_row, edit_sent_row, linked_handover

            # ✅ เดิมใช้วิธี "ลบทั้งวันแล้วสร้างใหม่ทั้งหมดจากสิ่งที่ browser ส่งมา" ซึ่งถ้ามีหลายคน
            # เปิดวันเดียวกันพร้อมกัน (auto-save คนละเครื่อง/แท็บ) ฝั่งที่บันทึกทีหลังจะลบรายการที่
            # อีกฝั่งเพิ่งเพิ่มไปทิ้งหมด เพราะไม่รู้ว่ามีรายการใหม่เกิดขึ้นระหว่างนั้น
            # เปลี่ยนเป็น: อัปเดตรายการที่มี id อยู่แล้ว / สร้างใหม่เฉพาะที่ไม่มี id / ลบเฉพาะ id ที่
            # frontend "สั่งลบจริง" (กดกากบาทลบแถว) เท่านั้น - รายการของฝั่งอื่นที่เรายังไม่รู้จักจะไม่ถูกแตะ
            section_label = {"cash": "เงินสด", "transfer": "โอน"}
            changes = []

            # 🔒 นโยบายร้าน: ส่งเงินทุกครั้งต้องมี adm รับ → พนักงานพิมพ์ / แก้ยอด "ส่งเงิน" เองไม่ได้
            #    (ส่งได้ทางเดียว: เลือกจากรายการค้างส่ง → ใบรอ adm รับ) เช็คก่อนบันทึกอะไรทั้งนั้น
            if not is_admin:
                # 🔒 พนักงานลบ / แก้ แถวที่บันทึกไปแล้วไม่ได้ (หน้าเว็บกันไว้ ชั้นนี้กันยิง API ตรง)
                if (data.get("deletedCashIds") or []) or (data.get("deletedTransferIds") or []):
                    return Response({"error": "ลบรายการที่บันทึกแล้วได้เฉพาะ adm"}, status=status.HTTP_403_FORBIDDEN)
                saved = {e.id: e for e in CashflowEntry.objects.filter(date=date_str)}
                num = lambda v: Decimal(str(v or 0))  # noqa: E731
                for row in (data.get("cashRows") or []) + (data.get("transferRows") or []):
                    e = saved.get(row.get("id")) if isinstance(row, dict) else None
                    if e is None:
                        continue
                    if ((row.get("description") or "") != (e.description or "")
                            or num(row.get("income")) != e.income or num(row.get("expense")) != e.expense
                            or num(row.get("change")) != e.change or num(row.get("depositReturn")) != e.deposit_return
                            or num(row.get("cashIn")) != e.cash_in):
                        if getattr(e, "auto_source", ""):
                            continue  # แถวอัตโนมัติ: หน้าที่เปิดค้างส่งยอดเก่ามา - ระบบไม่แตะอยู่แล้ว
                        return Response({"error": "แก้รายการที่บันทึกแล้วได้เฉพาะ adm"}, status=status.HTTP_403_FORBIDDEN)
                old_sent = dict(CashflowEntry.objects.filter(date=date_str).values_list("id", "sent"))
                for row in (data.get("cashRows") or []) + (data.get("transferRows") or []):
                    new_sent = Decimal(str(row.get("sent") or 0))
                    rid = row.get("id")
                    before = old_sent.get(rid, Decimal("0")) if rid else Decimal("0")
                    if new_sent != Decimal(str(before or 0)):
                        return Response(
                            {"error": "ส่งเงินต้องให้ adm รับ - กด + แล้วเลือก ส่งเงิน จากรายการค้างส่งเท่านั้น"},
                            status=status.HTTP_403_FORBIDDEN,
                        )

            def sync_section(rows_data, section, deleted_ids):
                sec = section_label.get(section, section)
                existing = {
                    e.id: e for e in CashflowEntry.objects.filter(date=date_str, section=section)
                }

                # ✅ แถวอัตโนมัติ (auto_source) แก้/ลบที่ต้นทางเท่านั้น - หน้าเว็บส่งมาก็ไม่แตะ
                #    (กันหน้าที่เปิดค้างไว้ส่งยอดเก่ามาเขียนทับ ตอนต้นทางเพิ่งแก้ยอด)
                #    ยกเว้นแถว "ส่งเงิน" รายรายการ: adm ลบ = ยกเลิกการส่งรายการนั้น (เงินกลับลิ้นชัก รายการกลับไปค้างส่ง)
                for i in (deleted_ids or []):
                    e = existing.get(i)
                    if e is not None and is_admin and getattr(e, "auto_source", "") == "handover":
                        changes.append(f"[{sec}] ลบ + ยกเลิกการส่งเงิน: {_row_text(e)}")
                        cancel_sent_row(e)
                        existing.pop(i, None)
                    elif e is not None and is_admin and linked_handover(e):
                        # ✅ แถวส่งเงินแถวเดียว (รับยอดไม่ตรง / แบบเก่า) → ยกเลิกทั้งใบ รายการกลับไปค้างส่ง
                        changes.append(f"[{sec}] ลบ + ยกเลิกการส่งเงินทั้งใบ: {_row_text(e)}")
                        cancel_linked_row(e)
                        existing.pop(i, None)
                # ✅ adm ลบแถวอัตโนมัติได้ - พนักงานทั่วไปยังลบไม่ได้
                ids_to_delete = [
                    i for i in (deleted_ids or []) if i in existing and (
                        not getattr(existing[i], "auto_source", "")
                        or (is_admin and getattr(existing[i], "auto_source", "") != "handover")
                    )
                ]
                if ids_to_delete:
                    for i in ids_to_delete:
                        changes.append(f"[{sec}] ลบ: {_row_text(existing[i])}"
                                       + (" (แถวอัตโนมัติ)" if getattr(existing[i], "auto_source", "") else ""))
                    CashflowEntry.objects.filter(id__in=ids_to_delete).delete()
                    for i in ids_to_delete:
                        existing.pop(i, None)

                next_seq = (max([e.seq for e in existing.values()], default=-1)) + 1

                for row in rows_data:
                    row_id = row.get("id")
                    fields = dict(
                        description=row.get("description", "") or "",
                        income=row.get("income") or 0, sent=row.get("sent") or 0,
                        expense=row.get("expense") or 0, change=row.get("change") or 0,
                        deposit_return=row.get("depositReturn") or 0,
                        cash_in=row.get("cashIn") or 0,
                        created_by=row.get("createdBy") or current_user_name,
                    )
                    if row_id and row_id in existing:
                        entry = existing[row_id]
                        if is_admin and linked_handover(entry):
                            # ✅ แถวส่งเงินแถวเดียว: adm แก้ยอด → ยอดที่รับของใบแก้ตาม (ชื่อ/ประเภทไม่แตะ)
                            if Decimal(str(row.get("sent") or 0)) != entry.sent:
                                old = _row_text(entry)
                                edit_linked_row(entry, row.get("sent"))
                                changes.append(f"[{sec}] แก้ยอดส่งเงิน: {old} → {_row_text(entry)}")
                            continue
                        if getattr(entry, "auto_source", "") == "handover":
                            # ✅ adm แก้ยอดแถวส่งเงินรายรายการ (ไม่เกินยอดเต็ม) - ชื่อ/ประเภทแก้ไม่ได้
                            if is_admin:
                                edit_sent_row(entry, row.get("sent"))
                            continue
                        if getattr(entry, "auto_source", ""):
                            # ✅ adm แก้แถวอัตโนมัติได้ - เฉพาะแถวที่ "แก้จริง" ในหน้านี้ (autoEdited)
                            #    แถวอื่นที่หน้าเว็บส่งมาด้วยไม่แตะ (กันหน้าที่เปิดค้างไว้เขียนทับยอดใหม่จากต้นทาง)
                            #    (รายการที่ส่งเงินไปแล้ว หน้าเว็บเตือน adm ให้เช็กแถว "ส่งเงิน" ด้วย)
                            if is_admin and row.get("autoEdited"):
                                old = _row_text(entry)
                                for k, v in fields.items():
                                    if k != "created_by":
                                        setattr(entry, k, v)
                                entry.save()
                                entry.refresh_from_db()
                                if _row_text(entry) != old:
                                    changes.append(f"[{sec}] แก้แถวอัตโนมัติ: {old} → {_row_text(entry)}")
                            continue
                        old = _row_text(entry)
                        for k, v in fields.items():
                            setattr(entry, k, v)
                        entry.save()
                        entry.refresh_from_db()
                        if _row_text(entry) != old:
                            changes.append(f"[{sec}] แก้: {old} → {_row_text(entry)}")
                    elif row_id:
                        continue  # แถวที่ถูกลบไปแล้ว (เช่น รายรับอัตโนมัติที่ต้นทางลบ) ไม่สร้างกลับมา
                    else:
                        new_entry = CashflowEntry.objects.create(date=date_str, section=section, seq=next_seq, **fields)
                        changes.append(f"[{sec}] เพิ่ม: {_row_text(new_entry)}")
                        next_seq += 1

            sync_section(data.get("cashRows", []) or [], "cash", data.get("deletedCashIds"))
            sync_section(data.get("transferRows", []) or [], "transfer", data.get("deletedTransferIds"))

            # ✅ บันทึกการทำงาน: วันที่ + แถวที่ เพิ่ม/แก้/ลบ จริงในรอบนี้ (auto-save ที่ไม่มีอะไรเปลี่ยน = ว่าง)
            if changes:
                activity.note(request, f"วันที่ {date_str}: " + " | ".join(changes))
            else:
                activity.skip(request)

            cash_override = data.get("cashOpeningOverride")
            transfer_override = data.get("transferOpeningOverride")

            meta, _created = CashflowDayMeta.objects.get_or_create(date=date_str)
            meta.cash_opening_override = cash_override if cash_override not in ("", None) else None
            meta.transfer_opening_override = transfer_override if transfer_override not in ("", None) else None
            meta.checker_name = data.get("checkerName", "") or ""
            meta.checker_date = data.get("checkerDate") or None
            meta.save()

            return Response(_build_day_payload(date_str))
        except ParseError:
            raise  # body ไม่ใช่ JSON ที่ถูกต้อง → ให้ DRF ตอบ 400 (เดิมถูกจับเป็น 500)
        except Exception as e:
            # ✅ พิมพ์ traceback เต็มลง Railway logs ด้วย (เผื่อจะดูย้อนหลังทีหลัง)
            traceback.print_exc()
            return Response(
                {
                    "error": f"{type(e).__name__}: {str(e)}",
                    "received_payload_keys": list(request.data.keys()) if hasattr(request.data, "keys") else None,
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=["get"], url_path="month")
    def month(self, request):
        yyyy_mm = request.query_params.get("month")
        if not yyyy_mm:
            return Response({"error": "ต้องระบุ month (YYYY-MM)"}, status=status.HTTP_400_BAD_REQUEST)

        entries = CashflowEntry.objects.filter(date__startswith=yyyy_mm)

        def sum_totals(qs):
            agg = qs.aggregate(
                income=Sum("income"), sent=Sum("sent"), expense=Sum("expense"),
                change=Sum("change"), deposit_return=Sum("deposit_return"), cash_in=Sum("cash_in"),
            )
            return {k: (v or Decimal("0")) for k, v in agg.items()}

        cash_totals = sum_totals(entries.filter(section="cash"))
        transfer_totals = sum_totals(entries.filter(section="transfer"))

        dates = sorted(set(entries.values_list("date", flat=True)))
        days = []
        for d in dates:
            d_str = d.isoformat()
            cash_opening = _section_opening("cash", d_str)
            transfer_opening = _section_opening("transfer", d_str)  # ✅ โอน = 0 ทุกวัน (ไม่ยกยอด)
            cash_net = CashflowEntry.objects.filter(date=d, section="cash").aggregate(t=Sum(_net_expr())).get("t") or Decimal("0")
            transfer_net = CashflowEntry.objects.filter(date=d, section="transfer").aggregate(t=Sum(_net_expr())).get("t") or Decimal("0")
            days.append({
                "date": d_str,
                "cashClosing": cash_opening + cash_net,
                "transferClosing": transfer_opening + transfer_net,
            })

        last_cash_closing = days[-1]["cashClosing"] if days else Decimal("0")
        # ✅ โอนไม่ยกยอดข้ามวัน → ยอดโอนของทั้งเดือน = ผลรวมยอดโอนแต่ละวัน
        last_transfer_closing = sum((d["transferClosing"] for d in days), Decimal("0"))

        return Response({
            "month": yyyy_mm,
            "cashTotals": cash_totals,
            "transferTotals": transfer_totals,
            "cashClosing": last_cash_closing,
            "transferClosing": last_transfer_closing,
            "days": days,
        })

    @action(detail=False, methods=["get"], url_path="today-summary")
    def today_summary(self, request):
        # ✅ ใช้วันที่ตามเวลาไทย (เซิร์ฟเวอร์เป็น UTC ช่วง 00:00-07:00 จะได้วันที่ของเมื่อวาน)
        date_str = timezone.localtime(timezone.now(), ZoneInfo("Asia/Bangkok")).date().isoformat()
        payload = _build_day_payload(date_str)
        return Response({
            "date": date_str,
            "cashClosing": payload["cash"]["closing"],
            "transferClosing": payload["transfer"]["closing"],
        })