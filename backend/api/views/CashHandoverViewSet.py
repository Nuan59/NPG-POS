# CashHandoverViewSet.py
# วางไฟล์นี้ใน: backend/api/views/CashHandoverViewSet.py
"""
ระบบส่งเงินสดให้ adm
- เงินสดทุกรายการ (ขาย / งานบริการ / ค่างวด NPG / ค่าธรรมเนียม NPG) ที่บันทึกหลังวันเริ่มใช้ระบบ
  จะขึ้นเป็น "ค้างส่ง" ของพนักงานที่บันทึกอัตโนมัติ (ดึงสดจากตารางต้นทาง ไม่แตะตารางเดิม)
- พนักงานเลือกรายการแล้วกดส่ง = ใบส่งเงิน 1 ใบ (สถานะ pending)
- adm กดรับเงิน → received / mismatch + ลง "ส่งเงิน" (หักออกจากเงินในลิ้นชัก) ในหน้า รายรับ-รายจ่าย ให้อัตโนมัติ

  GET    /cash-handover/unsent/            เงินสดค้างส่งของฉัน  (adm: ?all=1 = ของพนักงานทุกคน)
  GET    /cash-handover/                   ใบส่งเงิน (พนักงานเห็นของตัวเอง, adm เห็นทั้งหมด) ?status=pending
  POST   /cash-handover/submit/            { items: [{source, source_id}], note }
  POST   /cash-handover/send-now/          { items: [{source, source_id, amount?}], note? }
                                            ส่งเงินจากหน้า รายรับ-รายจ่าย → ใบ "รอ adm รับ" (ยังไม่หักลิ้นชัก)
                                            ✅ แก้ยอดที่จะส่งได้ (0 < amount <= ยอดเต็ม) ส่งไม่เต็ม ส่วนที่เหลืออยู่ในลิ้นชัก รายการนั้นจบ
  POST   /cash-handover/<id>/receive/      (adm เท่านั้น) { received_amount?, note? }
                                            🔒 นโยบายร้าน: ส่งเงินทุกครั้งต้องมีคนรับ = adm (ผู้ตรวจสอบ / พนักงาน รับไม่ได้)
                                            รับครบ → ลงแถว "ส่งเงิน" 1 แถวต่อ 1 รายการ (auto_source=handover) หักลิ้นชักวันที่รับ
                                            ยอดไม่ตรง → แถว "ส่งเงิน" แถวเดียวตามยอดที่รับจริง (status=mismatch)
  POST   /cash-handover/<id>/cancel/       (เจ้าของใบ / adm ขณะยัง pending) ยกเลิกใบ รายการกลับไปค้างส่ง
  GET    /cash-handover/summary/           ตัวเลขสำหรับ badge (adm: pending_to_me = ใบที่ส่งให้ตัวเอง)
  GET    /cash-handover/receivers/         adm ที่เลือกส่งให้ได้ (submit / send-now รับ send_to = username ของ adm
                                            มี adm คนเดียว = ไม่ต้องส่ง / adm คนอื่นรับแทนได้ ขึ้น "รับแทน")

  ✅ adm แก้ได้ทุกอย่าง
  POST   /cash-handover/receive-direct/       { username, items, received_amount?, note? }  รับเงินแทน (พนักงานยังไม่ได้กดส่ง)
  POST   /cash-handover/exclude/              { username, items, note }  ตัดรายการออก ไม่ต้องส่ง (status=excluded)
  POST   /cash-handover/<id>/restore/         คืนรายการที่ตัดออก → กลับไปค้างส่ง
  POST   /cash-handover/<id>/remove-item/     { source, source_id }      เอารายการออกจากใบที่รอรับ → กลับไปค้างส่ง
  POST   /cash-handover/<id>/edit-item/       { source, source_id, amount }  แก้ยอดรายการในใบที่รอรับ
  POST   /cash-handover/<id>/edit-received/   { received_amount, note? }  แก้ยอดที่รับแล้ว → แก้รายรับให้ตาม
  POST   /cash-handover/<id>/unreceive/       ยกเลิกการรับ → ใบกลับไปรอรับ + ลบรายรับที่ลงไว้ (แบบเก่า)
  POST   /cash-handover/<id>/cancel-send/     (adm) ยกเลิกการส่งในคลิกเดียว → ลบแถว "ส่งเงิน" (เงินกลับเข้าลิ้นชัก)
                                              + รายการทั้งหมดกลับไปเป็นค้างส่งของพนักงานคนนั้น
"""
import traceback
from decimal import Decimal, InvalidOperation
from datetime import datetime
from zoneinfo import ZoneInfo

from django.db import transaction, IntegrityError
from django.db.models import Max, Q
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from api.models import Order, User, NPGPayment, NPGAccount
from api.models.ServiceRecord import ServiceRecord
from api.models.CashHandover import CashHandover, CashHandoverItem, CashHandoverConfig
from api.models.Cashflow import CashflowEntry
from api.views.CashflowView import split_payment, sync_auto_income

try:
    from api.models.NPGPayment import NPGFee
except ImportError:  # ยังไม่ได้ deploy ระบบค่าธรรมเนียม NPG
    NPGFee = None

CASH = 'เงินสด'
SPLIT = 'แบ่งจ่าย'
CASH_TYPES = (CASH, SPLIT)


def _cash_part(full, cash_amount):
    """ยอดเงินสดของรายการ: ระบุยอดเงินสดไว้ (แบ่งจ่าย / adm แก้ย้อนหลัง) ใช้ยอดนั้น ไม่เกินยอดเต็ม, ไม่ระบุ = ยอดเต็ม"""
    if cash_amount is None:
        return full
    return min(Decimal(str(cash_amount)), full)


# ---------------------------------------------------------------- helpers

def _is_admin(request):
    return str(getattr(request.user, 'role', '') or '').lower() == 'adm'


def _is_reviewer(request):
    """adm หรือ ผู้ตรวจสอบ (mon) - เห็นภาพรวมทั้งหมด + กดรับเงิน / ยอดไม่ตรง ได้"""
    return str(getattr(request.user, 'role', '') or '').lower() in ('adm', 'mon')


def _display_name(user):
    return (getattr(user, 'name', None) or getattr(user, 'username', '') or '').strip()


def _start_at():
    cfg = CashHandoverConfig.objects.order_by('id').first()
    return cfg.start_at if cfg else timezone.now()


# วันที่เริ่มนับเงินสดของ adm เป็นค้างส่ง (เวลาไทย)
ADM_UNSENT_FROM = datetime(2026, 12, 31, 0, 0, tzinfo=ZoneInfo('Asia/Bangkok'))


def _admin_usernames():
    try:
        return set(User.objects.filter(role__iexact='adm').values_list('username', flat=True))
    except Exception:
        return set()


RECEIVER_ROLES = ('adm', 'mon')


def _can_receive(user):
    """รับเงินได้: adm + ผู้ตรวจสอบ (mon)"""
    return str(getattr(user, 'role', '') or '').lower() in RECEIVER_ROLES


def _receivers():
    """คนที่รับเงินได้ (adm + ผู้ตรวจสอบ เรียงตามชื่อ) → [{username, name, role}]"""
    out = []
    qs = User.objects.filter(Q(role__iexact='adm') | Q(role__iexact='mon'), is_active=True).order_by('name', 'username')
    for u in qs:
        out.append({'username': u.username, 'name': _display_name(u), 'role': str(u.role or '').lower()})
    return out


def _pick_receiver(raw):
    """
    adm ที่พนักงานเลือกส่งให้ → ((username, name), None) หรือ (None, Response error)
    มี adm คนเดียว = ไม่ต้องเลือก (ส่งให้คนนั้นเอง)
    """
    admins = _receivers()
    raw = (raw or '').strip() if isinstance(raw, str) else ''
    if not raw:
        if len(admins) == 1:
            return (admins[0]['username'], admins[0]['name']), None
        if not admins:
            return ('', ''), None  # ยังไม่มี adm ในระบบ - ไม่บังคับ
        return None, Response({'error': 'กรุณาเลือกว่าส่งเงินให้ใคร'}, status=status.HTTP_400_BAD_REQUEST)
    hit = next((a for a in admins if a['username'] == raw), None)
    if not hit:
        return None, Response({'error': 'ผู้รับต้องเป็น adm หรือผู้ตรวจสอบเท่านั้น'}, status=status.HTTP_400_BAD_REQUEST)
    return (hit['username'], hit['name']), None


def _who(h, receiver):
    """ข้อความ ใครส่ง → ใครรับ (ส่งให้คนหนึ่ง อีกคนรับแทน = "A → B (รับแทน C)")"""
    sender = h.created_by_name or h.created_by_username
    to = getattr(h, 'send_to_name', '') or ''
    if not receiver or receiver == sender:
        return sender
    if to and to != receiver:
        return f"{sender} → {receiver} (รับแทน {to})"
    return f"{sender} → {receiver}"


def _sent_keys():
    return set(CashHandoverItem.objects.values_list('source', 'source_id'))


def _collect_unsent(username=None):
    """
    เงินสดที่ยังไม่ได้ส่ง - username=None คือทุกคน (ยกเว้น adm เอง เพราะ adm ไม่ต้องส่งให้ตัวเอง)
    คืนค่าเป็น list ของ dict: source, source_id, amount, description, record_date, username
    """
    start = _start_at()
    sent = _sent_keys()
    rows = []

    def add(source, source_id, amount, description, record_date, user):
        if (source, source_id) in sent:
            return
        amount = Decimal(str(amount or 0))
        if amount <= 0:
            return
        rows.append({
            'source': source,
            'source_id': source_id,
            'amount': amount,
            'description': description,
            'record_date': record_date,
            'username': user or '',
        })

    # 1) ขาย
    qs = Order.objects.filter(
        transaction_type='ขาย', payment_type__in=CASH_TYPES, created_at__gte=start,
        # ✅ ขึ้นค้างส่งตั้งแต่ "ทำรายการ" (ลูกค้าจ่ายเงินแล้ว เงินอยู่ในลิ้นชัก) - ไม่ต้องรอจบรายการ
        #    (ยอดขายยังนับตอนจบรายการเหมือนเดิม / รายการรอจบที่ถูกลบ จะหายจากค้างส่งเอง)
    ).select_related('customer', 'seller').prefetch_related('bikes', 'additional_fees')
    if username:
        qs = qs.filter(seller__username=username)
    for o in qs:
        bike = o.bikes.first()
        desc = f"ขาย O-{o.id:08d} · {o.customer.name if o.customer else '-'}"
        if bike:
            desc += f" · {bike.model_name}"
        # ✅ เฉพาะเงินที่ต้องจ่ายในวันทำรายการ (หักส่วนผ่อนดาวน์ / มัดจำออกแล้ว)
        add('sale', o.id, _cash_part(_sale_due_today(o), o.cash_amount), desc, o.created_at, o.seller.username if o.seller else '')

    # 2) งานบริการ (ซ่อม / ต่อภาษี+พรบ / อื่นๆ)
    qs = ServiceRecord.objects.filter(payment_type__in=CASH_TYPES, created_at__gte=start).select_related('customer')
    if username:
        qs = qs.filter(created_by=username)
    for r in qs:
        label = r.transaction_type_detail if r.transaction_type == 'อื่นๆ' and r.transaction_type_detail else r.transaction_type
        desc = f"{label} S-{r.id:08d} · {r.customer.name if r.customer else '-'}"
        add('service', r.id, _cash_part(Decimal(str(r.total or 0)), r.cash_amount), desc, r.created_at, r.created_by)

    # 3) ค่างวด NPG (รวมค่าปรับที่เก็บพร้อมงวด)
    qs = NPGPayment.objects.filter(payment_method__in=CASH_TYPES, created_at__gte=start).select_related(
        'account__order__customer', 'created_by'
    )
    if username:
        qs = qs.filter(created_by__username=username)
    for p in qs:
        customer = p.account.order.customer.name if p.account and p.account.order and p.account.order.customer else '-'
        amount = _cash_part(Decimal(str(p.amount_paid or 0)) + Decimal(str(p.late_fee or 0)), p.cash_amount)
        desc = f"ค่างวด NPG #{p.account_id} งวดที่ {p.installment_number} · {customer}"
        if p.late_fee:
            desc += f" (รวมค่าปรับ {p.late_fee:,.0f})"
        add('npg_payment', p.id, amount, desc, p.created_at, p.created_by.username if p.created_by else '')

    # 4) ค่าธรรมเนียม NPG
    if NPGFee is not None:
        try:
            qs = NPGFee.objects.filter(payment_method__in=CASH_TYPES, created_at__gte=start).select_related('account__order__customer')
            if username:
                qs = qs.filter(created_by=username)
            for f in qs:
                customer = f.account.order.customer.name if f.account and f.account.order and f.account.order.customer else '-'
                # ✅ แบ่งจ่าย → ส่งเฉพาะส่วนเงินสด
                add('npg_fee', f.id, _cash_part(Decimal(str(f.amount or 0)), f.cash_amount),
                    f"ค่าธรรมเนียม NPG: {f.description} · {customer}", f.created_at, f.created_by)
        except Exception:
            pass  # ตาราง npg_fees ยังไม่ได้สร้าง

    # ✅ adm ขายเองก็ต้องส่ง (ให้ใครก็ได้ รวมถึงตัวเอง / ผู้ตรวจสอบ) - นับตั้งแต่ ADM_UNSENT_FROM
    #    ก่อนหน้านั้น adm ไม่ต้องส่ง (ระบบเดิม) → ไม่ดึงของเก่าขึ้นมาเป็นค้างส่ง
    admins = _admin_usernames()
    rows = [r for r in rows if r['username'] not in admins or (r['record_date'] and r['record_date'] >= ADM_UNSENT_FROM)]

    rows.sort(key=lambda r: r['record_date'] or timezone.now(), reverse=True)
    return rows


def _dp_carried(o):
    """
    ยอดดาวน์ที่ยกไปผ่อน (ไม่ได้จ่ายวันทำรายการ)
    - จบรายการแล้ว: ดูจากบัญชีผ่อนดาวน์ (finance_amount)
    - ยังรอจบ (บัญชียังไม่ถูกสร้าง): ดูจากข้อมูลที่เก็บไว้ตอนทำรายการ - เงื่อนไขเดียวกับ _finalize_sale
      ทำให้ยอดรับวันนี้ตอนทำรายการ = ตอนจบรายการ เสมอ
    """
    dp_account = NPGAccount.objects.filter(order=o, account_type='down_payment').first()
    if dp_account:
        return Decimal(str(dp_account.finance_amount or 0))
    if getattr(o, 'sale_status', 'completed') != 'pending':
        return Decimal('0')
    extra = o.checkout_extra or {}
    if not extra.get('down_payment_installment') or (o.finance_provider or '') == 'NPG':
        return Decimal('0')
    try:
        balance = Decimal(str(extra.get('down_payment_remaining_balance') or 0))
        count = int(float(extra.get('down_payment_installment_count') or 0))
        per = Decimal(str(extra.get('down_payment_per_remaining_installment') or 0))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal('0')
    return balance if (count > 0 and balance > 0 and per > 0) else Decimal('0')


def _sale_due_today(o):
    """
    ยอดที่ลูกค้าต้องจ่าย "ในวันที่ทำรายการ" ของงานขาย (ไม่ใช้ Order.total ตรงๆ)
    - ไฟแนนซ์:  เงินดาวน์ที่จ่ายวันนี้ + ค่าใช้จ่ายเพิ่มเติม - มัดจำ   (= "ยอดชำระรวม" ตอนกดสั่งซื้อ)
                 เงินดาวน์ที่จ่ายวันนี้ = เงินดาวน์ทั้งหมด (down_payment)
                   - ถ้าเปิดผ่อนดาวน์: หักยอดที่ยกไปผ่อน (finance_amount ของบัญชี NPG ประเภท down_payment)
                     เหลือแค่ "งวดแรก (ชำระวันนี้)" - งวดถัดไปจะขึ้นค้างส่งตอนบันทึกรับค่างวดใน NPG
    - เงินสด:   ราคาสินค้า + ค่าใช้จ่ายเพิ่มเติม - มัดจำ - ส่วนลด
    มัดจำไม่นับ เพราะรับไปแล้วตั้งแต่วันวางมัดจำ
    """
    fees = sum(Decimal(str(f.amount or 0)) for f in o.additional_fees.all())
    deposit = Decimal(str(o.deposit or 0))
    # ✅ นับเป็นไฟแนนซ์ถ้ามียอดจัด / จำนวนงวด / เงินดาวน์ อย่างใดอย่างหนึ่ง
    # (บางออเดอร์ไม่ได้เก็บ finance_provider ไว้ เช่น เงินติดล้อ เลยเช็คจากตัวเลขแทน)
    is_finance = (
        Decimal(str(o.finance_amount or 0)) > 0
        or (o.installment_count or 0) > 0
        or Decimal(str(o.down_payment or 0)) > 0
    )

    if is_finance:
        due = Decimal(str(o.down_payment or 0)) + fees - deposit
        due -= _dp_carried(o)
    else:
        due = Decimal(str(o.sale_price or 0)) + fees - deposit - Decimal(str(o.discount or 0))

    return max(due, Decimal('0'))


def _send_pool(user):
    """
    รายการที่คนนี้กดส่งได้
    - adm: เงินสดค้างส่งของ adm ทุกคน (ลิ้นชักเดียวกัน - Nuan ส่งยอดที่ Jaiko ขายได้)
    - คนอื่น: เฉพาะของตัวเอง
    """
    if str(getattr(user, 'role', '') or '').lower() == 'adm':
        admins = _admin_usernames()
        rows = [r for r in _collect_unsent(None) if r['username'] in admins]
    else:
        rows = _collect_unsent(user.username)
    names = dict(User.objects.filter(username__in={r['username'] for r in rows}).values_list('username', 'name')) if rows else {}
    for r in rows:
        r['owner_name'] = names.get(r['username']) or r['username']
    return rows


def _row_json(r):
    return {
        'source': r['source'],
        'source_id': r['source_id'],
        'amount': float(r['amount']),
        'description': r['description'],
        'record_date': r['record_date'],
        'username': r['username'],
        'owner_name': r.get('owner_name') or r['username'],
    }


def _handover_json(h, per_item_ids=None):
    per_item = (h.id in per_item_ids) if per_item_ids is not None else (h.id in _per_item_ids([h]))
    return {
        'id': h.id,
        'per_item': per_item,  # ✅ ส่งแบบรายรายการ - แก้ยอด/ยกเลิกทีละรายการได้ในหน้า รายรับ-รายจ่าย
        'number': f"HO-{h.id:06d}",
        'created_by_username': h.created_by_username,
        'created_by_name': h.created_by_name or h.created_by_username,
        'total': float(h.total),
        'note': h.note,
        'status': h.status,
        'send_to': getattr(h, 'send_to', '') or '',
        'send_to_name': getattr(h, 'send_to_name', '') or '',
        'received_amount': float(h.received_amount) if h.received_amount is not None else None,
        'received_by': h.received_by,
        'received_at': h.received_at,
        'received_note': h.received_note,
        'created_at': h.created_at,
        'items': [
            {
                'source': i.source,
                'source_id': i.source_id,
                'amount': float(i.amount),
                'description': i.description,
                'record_date': i.record_date,
            }
            for i in h.items.all()
        ],
    }


def _forbidden():
    return Response({'error': 'เฉพาะ adm เท่านั้น'}, status=status.HTTP_403_FORBIDDEN)


def _parse_amount(raw, label='ยอดเงิน'):
    """คืน (Decimal, None) หรือ (None, Response error)"""
    try:
        value = Decimal(str(raw))
    except (InvalidOperation, TypeError, ValueError):
        return None, Response({'error': f'{label}ไม่ใช่ตัวเลข'}, status=status.HTTP_400_BAD_REQUEST)
    if value < 0:
        return None, Response({'error': f'{label}ต้องไม่ติดลบ'}, status=status.HTTP_400_BAD_REQUEST)
    return value, None


def _parse_keys(items):
    keys = []
    for it in items or []:
        try:
            k = (str(it.get('source')), int(it.get('source_id')))
        except (TypeError, ValueError, AttributeError):
            continue
        if k not in keys:
            keys.append(k)
    return keys


def _today_bkk():
    return timezone.localtime(timezone.now(), ZoneInfo('Asia/Bangkok')).date()


def _sync_cashflow(h, amount, receiver):
    """
    ✅ หน้า รายรับ-รายจ่าย (ส่วนเงินสด) = เงินในลิ้นชัก
    พนักงานส่งเงินให้ adm = เงินออกจากลิ้นชัก → ลงเป็น "ส่งเงิน" (หักออกจากยอดคงเหลือ) ตามยอดที่รับจริง
    - amount > 0: มีรายการเดิม → แก้ยอด (คงวันที่เดิม) / ไม่มี (หรือถูกลบไปแล้ว) → สร้างใหม่วันนี้
    - amount = 0 / None: ลบรายการเดิม
    """
    entry = CashflowEntry.objects.filter(pk=h.cashflow_entry_id).first() if h.cashflow_entry_id else None
    if not amount or amount <= 0:
        if entry:
            entry.delete()
        h.cashflow_entry_id = None
        return
    receiver = receiver or h.received_by
    # ✅ ไม่มีเลขใบแล้ว - บอกแค่ใครส่ง → ใครรับ กี่รายการ
    who = _who(h, receiver)
    desc = f"ส่งเงิน · {who} · {h.items.count()} รายการ"[:255]
    if entry:
        entry.income = 0
        entry.sent = amount
        entry.description = desc
        entry.save(update_fields=['income', 'sent', 'description'])
        return
    today = _today_bkk()
    next_seq = (CashflowEntry.objects.filter(date=today, section='cash').aggregate(m=Max('seq'))['m'] or -1) + 1
    entry = CashflowEntry.objects.create(
        date=today, section='cash', seq=next_seq, description=desc, sent=amount, created_by=receiver,
    )
    h.cashflow_entry_id = entry.id


def _post_item_rows(h, receiver):
    """✅ แถว "ส่งเงิน" 1 แถวต่อ 1 รายการ (หักลิ้นชักวันนี้) - ลงตอน adm รับเงิน"""
    who = _who(h, receiver)
    today = _today_bkk()
    seq = (CashflowEntry.objects.filter(date=today, section='cash').aggregate(m=Max('seq'))['m'] or -1) + 1
    for item in h.items.order_by('id'):
        CashflowEntry.objects.create(
            date=today, section='cash', seq=seq,
            description=_item_row_desc(item, _item_full(item.source, item.source_id), who),
            sent=item.amount, created_by=who[:255],
            auto_source=ITEM_ROW, auto_source_id=item.id,
        )
        seq += 1


def _recalc_total(h):
    h.total = sum((i.amount for i in h.items.all()), Decimal('0'))


# ---------------------------------------------------------------- ส่งเงินรายรายการ

ITEM_ROW = 'handover'  # CashflowEntry.auto_source ของแถว "ส่งเงิน" รายรายการ (auto_source_id = CashHandoverItem.id)


def _item_full(source, source_id):
    """ยอดเงินสดเต็มของรายการต้นทาง (สูตรเดียวกับค้างส่ง) - ใช้เป็นเพดานตอนแก้ยอดส่ง / None ถ้าหาไม่เจอ"""
    try:
        if source == 'sale':
            o = Order.objects.filter(pk=source_id).first()
            return _cash_part(_sale_due_today(o), o.cash_amount) if o else None
        if source == 'service':
            r = ServiceRecord.objects.filter(pk=source_id).first()
            return _cash_part(Decimal(str(r.total or 0)), r.cash_amount) if r else None
        if source == 'npg_payment':
            p = NPGPayment.objects.filter(pk=source_id).first()
            return _cash_part(Decimal(str(p.amount_paid or 0)) + Decimal(str(p.late_fee or 0)), p.cash_amount) if p else None
        if source == 'npg_fee' and NPGFee is not None:
            f = NPGFee.objects.filter(pk=source_id).first()
            return _cash_part(Decimal(str(f.amount or 0)), f.cash_amount) if f else None
    except Exception:
        return None
    return None


def _baht(x):
    x = Decimal(str(x))
    return f"{x:,.0f}" if x == x.to_integral_value() else f"{x:,.2f}"


def _item_row_desc(item, full=None, who=None):
    """แถว "ส่งเงิน" รายรายการ - ท้ายแถวบอก ใครส่ง → ใครรับ (who=None = คงท้ายเดิมของแถว ตอนแก้ยอด)"""
    desc = f"ส่งเงิน · {item.description}"
    if full is not None and item.amount < full:
        desc += f" (ส่ง {_baht(item.amount)} จาก {_baht(full)})"
    if who:
        desc += f" · {who}"
    return desc[:255]


def _item_rows_qs(h):
    return CashflowEntry.objects.filter(auto_source=ITEM_ROW, auto_source_id__in=h.items.values_list('id', flat=True))


def _per_item_ids(handovers):
    """id ของใบที่ส่งแบบรายรายการ (มีแถวส่งเงินแยกต่อรายการ) - query ทีเดียวทั้งชุด"""
    item_to_h = {}
    for h in handovers:
        for i in h.items.all():
            item_to_h[i.id] = h.id
    if not item_to_h:
        return set()
    ids = CashflowEntry.objects.filter(auto_source=ITEM_ROW, auto_source_id__in=list(item_to_h)).values_list('auto_source_id', flat=True)
    return {item_to_h[i] for i in ids}


def _sync_handover_totals(h):
    """รวมยอดใบใหม่จากรายการ (ใบส่งรายรายการ: ยอดที่ส่ง = ยอดรวมของรายการเสมอ)"""
    _recalc_total(h)
    h.received_amount = h.total
    h.status = 'received'
    h.save(update_fields=['total', 'received_amount', 'status'])


def sent_row_max(entry):
    """เพดานยอดของแถวส่งเงินรายรายการ (ยอดเต็มของรายการต้นทาง) - ใช้แสดงในหน้าเว็บ"""
    item = CashHandoverItem.objects.filter(pk=entry.auto_source_id).first()
    if not item:
        return None
    full = _item_full(item.source, item.source_id)
    return full if full is not None else item.amount


def edit_sent_row(entry, new_amount):
    """
    (adm) แก้ยอดแถว "ส่งเงิน" รายรายการในหน้า รายรับ-รายจ่าย → ยอดรายการในประวัติการส่งแก้ตาม
    ยอดต้อง > 0 และไม่เกินยอดเต็มของรายการ (เกิน = ปัดลงเป็นยอดเต็ม / <= 0 = ไม่แก้)
    """
    try:
        amount = Decimal(str(new_amount or 0))
    except InvalidOperation:
        return
    if amount <= 0 or amount == entry.sent:
        return
    item = CashHandoverItem.objects.select_related('handover').filter(pk=entry.auto_source_id).first()
    if not item:
        return
    full = _item_full(item.source, item.source_id)
    if full is not None and amount > full:
        amount = full
    item.amount = amount
    item.save(update_fields=['amount'])
    entry.sent = amount
    entry.description = _item_row_desc(item, full, _who(item.handover, item.handover.received_by))
    entry.save(update_fields=['sent', 'description'])
    _sync_handover_totals(item.handover)


def cancel_sent_row(entry):
    """(adm) ลบแถว "ส่งเงิน" รายรายการ = ยกเลิกการส่งเฉพาะรายการนั้น → เงินกลับเข้าลิ้นชัก รายการกลับไปค้างส่ง"""
    item = CashHandoverItem.objects.select_related('handover').filter(pk=entry.auto_source_id).first()
    entry.delete()
    if not item:
        return
    h = item.handover
    item.delete()
    if not h.items.exists():
        h.delete()
    else:
        _sync_handover_totals(h)


def linked_handover(entry):
    """ใบส่งเงินที่ผูกกับแถว "ส่งเงิน" แถวเดียว (รับยอดไม่ตรง / ใบแบบเก่า: CashHandover.cashflow_entry_id)"""
    return CashHandover.objects.filter(cashflow_entry_id=entry.id).first() if entry and entry.id else None


def cancel_linked_row(entry):
    """
    ✅ (adm) ลบแถว "ส่งเงิน" แถวเดียวในหน้า รายรับ-รายจ่าย = ยกเลิกการส่งใบนั้นทั้งใบ
    เงินกลับเข้าลิ้นชัก + ทุกรายการในใบกลับไปค้างส่ง (เดิมลบแค่แถว ใบยังค้างเป็น 'รับแล้ว' → รายการหายจากค้างส่ง)
    คืน True ถ้าเป็นแถวของใบส่งเงิน
    """
    h = linked_handover(entry)
    if not h:
        return False
    with transaction.atomic():
        _item_rows_qs(h).delete()
        entry.delete()
        h.delete()
    return True


def edit_linked_row(entry, new_amount):
    """✅ (adm) แก้ยอดแถว "ส่งเงิน" แถวเดียว → ยอดที่รับของใบแก้ตาม (สถานะ รับแล้ว / ยอดไม่ตรง)"""
    h = linked_handover(entry)
    if not h:
        return False
    try:
        amount = Decimal(str(new_amount or 0))
    except InvalidOperation:
        return True
    if amount <= 0:
        return True
    h.received_amount = amount
    h.status = 'received' if amount == h.total else 'mismatch'
    h.save(update_fields=['received_amount', 'status'])
    entry.sent = amount
    entry.save(update_fields=['sent'])
    return True


def fit_handover_to_source(source, source_id):
    """
    ✅ (adm) แก้ยอดรายการต้นทางที่ส่งเงินไปแล้ว (เช่น เอาค่าปรับ NPG ที่ไม่ได้รับจริงออก)
    → ยอดที่ส่งของรายการนั้นลดลงตามยอดเต็มใหม่ (ถ้าเกิน) + แถว "ส่งเงิน" / ยอดรับของใบแก้ตามให้ลิ้นชักตรง
    """
    try:
        with transaction.atomic():
            item = CashHandoverItem.objects.select_related('handover').filter(source=source, source_id=source_id).first()
            if not item:
                return
            h = item.handover
            full = _item_full(source, source_id)
            if full is None or item.amount <= full:
                return
            row = CashflowEntry.objects.filter(auto_source=ITEM_ROW, auto_source_id=item.id).first()
            if row is not None:  # ส่งแบบรายรายการ
                if full <= 0:
                    cancel_sent_row(row)
                    return
                item.amount = full
                item.save(update_fields=['amount'])
                row.sent = full
                row.description = _item_row_desc(item, full, _who(h, h.received_by))
                row.save(update_fields=['sent', 'description'])
                _sync_handover_totals(h)
                return
            diff = item.amount - max(full, Decimal('0'))
            if full <= 0:
                item.delete()
            else:
                item.amount = full
                item.save(update_fields=['amount'])
            if not h.items.exists():
                _sync_cashflow(h, None, '')
                h.delete()
                return
            _recalc_total(h)
            if h.status in ('received', 'mismatch') and h.received_amount is not None:
                h.received_amount = max(h.received_amount - diff, Decimal('0'))
                _sync_cashflow(h, h.received_amount, '')
                h.status = 'received' if h.received_amount == h.total else 'mismatch'
            h.save()
    except Exception:
        traceback.print_exc()


SOURCE_MODEL = {'sale': Order, 'service': ServiceRecord, 'npg_payment': NPGPayment}


def _resync_income(source, obj):
    """✅ adm แก้ยอดเงินสดของรายการ → แยกรายรับเงินสด / โอน ที่ลงอัตโนมัติไว้ใหม่ให้ตรงกัน"""
    if source == 'sale':
        total, ptype = _sale_due_today(obj), obj.payment_type
    elif source == 'service':
        total, ptype = obj.total, obj.payment_type
    elif source == 'npg_payment':
        total, ptype = Decimal(str(obj.amount_paid or 0)) + Decimal(str(obj.late_fee or 0)), obj.payment_method
    else:
        return
    cash, transfer = split_payment(total, ptype, obj.cash_amount)
    sync_auto_income(source, obj.id, cash, transfer, only_if_exists=True)


# ---------------------------------------------------------------- viewset

def _mark_received(h, received, user, note=''):
    """
    ตั้งใบเป็นรับแล้ว (เรียกภายใน transaction) + หักลิ้นชัก ณ วันที่รับ
    - รับครบ → แถว "ส่งเงิน" รายรายการ (adm แก้ยอด / ลบทีละรายการได้ในหน้า รายรับ-รายจ่าย)
    - ยอดไม่ตรง → แถวเดียวตามยอดที่รับจริง
    """
    receiver = _display_name(user)
    h.cashflow_entry_id = None
    if received == h.total:
        _post_item_rows(h, receiver)
    else:
        _sync_cashflow(h, received, receiver)
    h.received_amount = received
    h.received_by = receiver
    h.received_at = timezone.now()
    h.received_note = (note or '').strip() if isinstance(note, str) else ''
    h.status = 'received' if received == h.total else 'mismatch'
    h.save()


def receive_if_self(h, user):
    """ส่งให้ตัวเอง (adm / ผู้ตรวจสอบ) = เงินอยู่กับตัวเองแล้ว → รับครบทันที ไม่ต้องกดรับซ้ำ"""
    if h.send_to and h.send_to == getattr(user, 'username', None) and _can_receive(user) and h.status == 'pending':
        _mark_received(h, h.total, user, '')


def receive_handover(pk, user, raw_amount=None, note=''):
    """กดรับเงิน (ใช้ทั้งใน POS และลิงก์ผู้ตรวจสอบ) → (ใบ, None) หรือ (None, Response error)"""
    if not _can_receive(user):
        return None, Response({'error': 'เฉพาะ adm หรือผู้ตรวจสอบเท่านั้นที่กดรับเงินได้'}, status=status.HTTP_403_FORBIDDEN)
    with transaction.atomic():
        h = CashHandover.objects.select_for_update().filter(pk=pk).first()
        if not h:
            return None, Response({'error': 'ไม่พบใบส่งเงิน'}, status=status.HTTP_404_NOT_FOUND)
        if h.status != 'pending':
            return None, Response({'error': 'ใบส่งเงินนี้รับไปแล้ว'}, status=status.HTTP_400_BAD_REQUEST)
        if raw_amount in (None, ''):
            received = h.total
        else:
            try:
                received = Decimal(str(raw_amount))
            except InvalidOperation:
                return None, Response({'error': 'ยอดที่รับไม่ใช่ตัวเลข'}, status=status.HTTP_400_BAD_REQUEST)
            if received < 0:
                return None, Response({'error': 'ยอดที่รับต้องไม่ติดลบ'}, status=status.HTTP_400_BAD_REQUEST)
        _mark_received(h, received, user, note)
    return CashHandover.objects.prefetch_related('items').get(pk=h.pk), None


class CashHandoverViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    def handle_exception(self, exc):
        # ✅ error ที่ไม่ใช่ของ DRF (เช่น ตารางยังไม่ได้สร้าง) ให้ส่งข้อความจริงกลับไป แทนหน้า 500 เปล่าๆ
        from rest_framework.exceptions import APIException
        if isinstance(exc, APIException):
            return super().handle_exception(exc)
        import traceback
        traceback.print_exc()
        msg = f"{type(exc).__name__}: {exc}"
        if 'cash_handover' in str(exc) and 'does not exist' in str(exc):
            msg = 'ยังไม่ได้สร้างตารางระบบส่งเงิน กรุณาเปิด /dev/create-cash-handover-tables/ ก่อน'
        return Response({'error': msg}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def list(self, request):
        qs = CashHandover.objects.prefetch_related('items').all()
        if not _is_reviewer(request):
            qs = qs.filter(created_by_username=request.user.username)
        st = request.query_params.get('status')
        if st:
            qs = qs.filter(status=st)
        else:
            qs = qs.exclude(status='excluded')  # รายการที่ adm ตัดออก ไม่ใช่ใบส่งเงินจริง
        limit = int(request.query_params.get('limit', 50))
        rows = list(qs[:limit])
        per_item = _per_item_ids(rows)
        return Response([_handover_json(h, per_item) for h in rows])

    @action(detail=False, methods=['get'])
    def unsent(self, request):
        if _is_reviewer(request) and request.query_params.get('all'):
            rows = _collect_unsent(None)
            names = dict(User.objects.values_list('username', 'name')) if rows else {}
            groups = {}
            for r in rows:
                g = groups.setdefault(r['username'], {
                    'username': r['username'],
                    'name': names.get(r['username']) or r['username'] or 'ไม่ระบุผู้บันทึก',
                    'count': 0, 'total': 0.0, 'items': [],
                })
                g['count'] += 1
                g['total'] += float(r['amount'])
                g['items'].append(_row_json(r))
            return Response(sorted(groups.values(), key=lambda g: -g['total']))

        rows = _send_pool(request.user)
        return Response([_row_json(r) for r in rows])

    @action(detail=False, methods=['post'], url_path='set-cash-amount')
    def set_cash_amount(self, request):
        """
        (adm) แก้ยอดเงินสดของรายการที่ยังไม่ได้ส่ง - ใช้กับรายการเก่าที่ลูกค้าแบ่งจ่ายเงินสด/โอน
        body: { source: sale|service|npg_payment, source_id, cash_amount }   cash_amount = null → กลับไปใช้ยอดเต็ม
        """
        if not _is_admin(request):
            return Response({'error': 'เฉพาะ adm เท่านั้น'}, status=status.HTTP_403_FORBIDDEN)

        source = request.data.get('source')
        model = {'sale': Order, 'service': ServiceRecord, 'npg_payment': NPGPayment}.get(source)
        if model is None:
            return Response({'error': 'แก้ยอดเงินสดได้เฉพาะ ขาย / งานบริการ / ค่างวด NPG'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            source_id = int(request.data.get('source_id'))
        except (TypeError, ValueError):
            return Response({'error': 'source_id ไม่ถูกต้อง'}, status=status.HTTP_400_BAD_REQUEST)

        if CashHandoverItem.objects.filter(source=source, source_id=source_id).exists():
            return Response({'error': 'รายการนี้ส่งเงินไปแล้ว แก้ยอดไม่ได้'}, status=status.HTTP_400_BAD_REQUEST)

        obj = model.objects.filter(pk=source_id).first()
        if not obj:
            return Response({'error': 'ไม่พบรายการ'}, status=status.HTTP_404_NOT_FOUND)

        raw = request.data.get('cash_amount')
        if raw in (None, ''):
            obj.cash_amount = None
        else:
            try:
                value = Decimal(str(raw))
            except InvalidOperation:
                return Response({'error': 'ยอดเงินสดไม่ใช่ตัวเลข'}, status=status.HTTP_400_BAD_REQUEST)
            if value < 0:
                return Response({'error': 'ยอดเงินสดต้องไม่ติดลบ'}, status=status.HTTP_400_BAD_REQUEST)
            obj.cash_amount = value
        obj.save(update_fields=['cash_amount'])
        _resync_income(source, obj)
        return Response({'message': 'แก้ยอดเงินสดแล้ว', 'cash_amount': float(obj.cash_amount) if obj.cash_amount is not None else None})

    @action(detail=False, methods=['get'])
    def summary(self, request):
        data = {'unsent_count': 0, 'unsent_total': 0.0, 'pending_to_receive': 0}
        if str(getattr(request.user, 'role', '') or '').lower() == 'adm':
            rows = _send_pool(request.user)
            data['unsent_count'] = len(rows)
            data['unsent_total'] = float(sum(r['amount'] for r in rows))
        if _is_reviewer(request):
            data['pending_to_receive'] = CashHandover.objects.filter(status='pending').count()
            # ✅ ใบที่พนักงานเลือกส่งให้ adm คนนี้
            data['pending_to_me'] = CashHandover.objects.filter(status='pending', send_to=request.user.username).count()
        else:
            rows = _send_pool(request.user)
            data['unsent_count'] = len(rows)
            data['unsent_total'] = float(sum(r['amount'] for r in rows))
        return Response(data)

    @action(detail=False, methods=['get'])
    def receivers(self, request):
        """GET /cash-handover/receivers/ - adm ที่เลือกส่งเงินให้ได้"""
        return Response(_receivers())

    @action(detail=False, methods=['post'])
    def submit(self, request):
        keys = set(_parse_keys(request.data.get('items') if isinstance(request.data.get('items'), list) else []))
        if not keys:
            return Response({'error': 'กรุณาเลือกรายการที่จะส่งอย่างน้อย 1 รายการ'}, status=status.HTTP_400_BAD_REQUEST)

        # ✅ ยอดเงินคำนวณจากรายการต้นทางจริงฝั่ง backend เสมอ และส่งได้เฉพาะรายการของตัวเองที่ยังไม่เคยส่ง
        mine = {(r['source'], r['source_id']): r for r in _send_pool(request.user)}
        chosen = [mine[k] for k in keys if k in mine]
        if len(chosen) != len(keys):
            return Response(
                {'error': 'บางรายการถูกส่งไปแล้ว หรือไม่ใช่รายการของคุณ กรุณารีเฟรชแล้วลองใหม่'},
                status=status.HTTP_409_CONFLICT,
            )

        to, err = _pick_receiver(request.data.get('send_to'))
        if err:
            return err
        try:
            with transaction.atomic():
                h = CashHandover.objects.create(
                    created_by_username=request.user.username,
                    created_by_name=_display_name(request.user),
                    total=sum(r['amount'] for r in chosen),
                    note=(request.data.get('note') or '').strip(),
                    send_to=to[0], send_to_name=to[1],
                )
                created = h
                CashHandoverItem.objects.bulk_create([
                    CashHandoverItem(
                        handover=h, source=r['source'], source_id=r['source_id'],
                        amount=r['amount'], description=r['description'][:500], record_date=r['record_date'],
                    )
                    for r in chosen
                ])
                receive_if_self(created, request.user)
        except IntegrityError:
            return Response({'error': 'มีรายการถูกส่งซ้ำ กรุณารีเฟรชแล้วลองใหม่'}, status=status.HTTP_409_CONFLICT)

        h = CashHandover.objects.prefetch_related('items').get(pk=h.pk)
        return Response(_handover_json(h), status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['post'], url_path='send-now')
    def send_now(self, request):
        """
        ✅ ส่งเงินจากหน้า รายรับ-รายจ่าย - พนักงานติ๊กรายการเงินสดค้างส่งของตัวเอง
        ยอดคำนวณจากรายการจริงฝั่ง backend (พิมพ์ยอดเองไม่ได้) → ลง "ส่งเงิน" หักลิ้นชักวันนี้ทันที
        เก็บประวัติไว้ในตาราง cash_handover (status=received) - ใครส่ง / รายการไหน / เมื่อไหร่
        """
        raw_items = request.data.get('items') or []
        keys = _parse_keys(raw_items)
        if not keys:
            return Response({'error': 'กรุณาเลือกรายการที่จะส่งอย่างน้อย 1 รายการ'}, status=status.HTTP_400_BAD_REQUEST)

        # ✅ ยอดที่จะส่งของแต่ละรายการ (ไม่ส่งมา = ยอดเต็ม)
        wanted = {}
        for it in raw_items:
            try:
                k = (str(it.get('source')), int(it.get('source_id')))
            except (TypeError, ValueError, AttributeError):
                continue
            if it.get('amount') not in (None, ''):
                wanted[k] = it.get('amount')

        mine = {(r['source'], r['source_id']): r for r in _send_pool(request.user)}
        chosen = []
        for k in keys:
            if k not in mine:
                return Response(
                    {'error': 'บางรายการถูกส่งไปแล้ว หรือไม่ใช่รายการของคุณ กรุณารีเฟรชแล้วลองใหม่'},
                    status=status.HTTP_409_CONFLICT,
                )
            r = dict(mine[k])
            r['full'] = r['amount']
            if k in wanted:
                amount, err = _parse_amount(wanted[k], 'ยอดที่จะส่ง')
                if err:
                    return err
                if amount <= 0 or amount > r['full']:
                    return Response(
                        {'error': f"{r['description']}: ยอดที่จะส่งต้องมากกว่า 0 และไม่เกิน {_baht(r['full'])}"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                r['amount'] = amount
            chosen.append(r)

        to, err = _pick_receiver(request.data.get('send_to'))
        if err:
            return err
        try:
            with transaction.atomic():
                # 🔒 ส่งแล้ว = ใบรอ adm รับ (ยังไม่หักลิ้นชัก) - adm กดรับแล้วถึงลงแถว "ส่งเงิน"
                h = self._create_handover(
                    request.user.username, chosen, (request.data.get('note') or '').strip(), status_value='pending',
                    send_to=to,
                )
                receive_if_self(h, request.user)
        except IntegrityError:
            return Response({'error': 'มีรายการถูกส่งซ้ำ กรุณารีเฟรชแล้วลองใหม่'}, status=status.HTTP_409_CONFLICT)

        h = CashHandover.objects.prefetch_related('items').get(pk=h.pk)
        return Response(_handover_json(h), status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def receive(self, request, pk=None):
        # 🔒 ส่งเงินทุกครั้งต้องมีคนรับเป็น adm หรือผู้ตรวจสอบ
        h, err = receive_handover(pk, request.user, request.data.get('received_amount'), request.data.get('note'))
        if err:
            return err
        return Response(_handover_json(h))

    def _mark_received(self, h, received, request):
        _mark_received(h, received, request.user, request.data.get('note'))

    # ------------------------------------------------ adm: รายการที่ยังไม่ได้ส่ง

    def _pick_unsent(self, request):
        """รายการค้างส่งของพนักงาน username ที่เลือกมา → (username, rows, None) หรือ (.., .., Response error)"""
        username = (request.data.get('username') or '').strip()
        keys = _parse_keys(request.data.get('items'))
        if not keys:
            return username, [], Response({'error': 'กรุณาเลือกรายการอย่างน้อย 1 รายการ'}, status=status.HTTP_400_BAD_REQUEST)
        pool = {(r['source'], r['source_id']): r for r in _collect_unsent(username or None)}
        rows = [pool[k] for k in keys if k in pool]
        if len(rows) != len(keys):
            return username, [], Response(
                {'error': 'บางรายการถูกส่ง/รับไปแล้ว กรุณารีเฟรชแล้วลองใหม่'}, status=status.HTTP_409_CONFLICT,
            )
        return username, rows, None

    def _create_handover(self, username, rows, note, status_value='pending', send_to=('', '')):
        name = User.objects.filter(username=username).values_list('name', flat=True).first() if username else ''
        h = CashHandover.objects.create(
            created_by_username=username,
            created_by_name=name or username,
            total=sum((r['amount'] for r in rows), Decimal('0')),
            note=note,
            status=status_value,
            send_to=send_to[0], send_to_name=send_to[1],
        )
        CashHandoverItem.objects.bulk_create([
            CashHandoverItem(
                handover=h, source=r['source'], source_id=r['source_id'],
                amount=r['amount'], description=r['description'][:500], record_date=r['record_date'],
            )
            for r in rows
        ])
        return h

    @action(detail=False, methods=['post'], url_path='receive-direct')
    def receive_direct(self, request):
        """(adm) รับเงินแทน - พนักงานยังไม่ได้กดส่ง ให้ adm รับเลย (สร้างใบให้ + รับ + ลงรายรับ)"""
        if not _is_admin(request):
            return _forbidden()
        username, rows, err = self._pick_unsent(request)
        if err:
            return err
        raw = request.data.get('received_amount')
        received = None
        if raw not in (None, ''):
            received, err = _parse_amount(raw, 'ยอดที่รับ')
            if err:
                return err
        try:
            with transaction.atomic():
                h = self._create_handover(username, rows, 'adm รับเงินแทน',
                                          send_to=(request.user.username, _display_name(request.user)))
                h = CashHandover.objects.select_for_update().get(pk=h.pk)
                self._mark_received(h, h.total if received is None else received, request)
        except IntegrityError:
            return Response({'error': 'มีรายการถูกส่งซ้ำ กรุณารีเฟรชแล้วลองใหม่'}, status=status.HTTP_409_CONFLICT)
        h = CashHandover.objects.prefetch_related('items').get(pk=h.pk)
        return Response(_handover_json(h), status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['post'])
    def exclude(self, request):
        """(adm) ตัดรายการออก - ไม่ใช่เงินสดจริง / ไม่ต้องส่ง (ไม่ลงรายรับ) คืนได้ภายหลังด้วย restore"""
        if not _is_admin(request):
            return _forbidden()
        username, rows, err = self._pick_unsent(request)
        if err:
            return err
        try:
            with transaction.atomic():
                h = self._create_handover(username, rows, '', status_value='excluded')
                h.received_by = _display_name(request.user)
                h.received_at = timezone.now()
                h.received_note = (request.data.get('note') or '').strip()
                h.save()
        except IntegrityError:
            return Response({'error': 'มีรายการถูกส่งไปแล้ว กรุณารีเฟรชแล้วลองใหม่'}, status=status.HTTP_409_CONFLICT)
        h = CashHandover.objects.prefetch_related('items').get(pk=h.pk)
        return Response(_handover_json(h), status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def restore(self, request, pk=None):
        """(adm) คืนรายการที่ตัดออก → กลับไปค้างส่ง"""
        if not _is_admin(request):
            return _forbidden()
        h = CashHandover.objects.filter(pk=pk, status='excluded').first()
        if not h:
            return Response({'error': 'ไม่พบรายการที่ตัดออก'}, status=status.HTTP_404_NOT_FOUND)
        h.delete()
        return Response({'message': 'คืนรายการแล้ว กลับไปค้างส่ง'})

    # ------------------------------------------------ adm: ใบที่รอรับ

    def _pending_item(self, request, pk):
        """(h, item, None) ของใบที่รอรับ หรือ (None, None, Response error) - ต้องเรียกใน transaction"""
        h = CashHandover.objects.select_for_update().filter(pk=pk).first()
        if not h:
            return None, None, Response({'error': 'ไม่พบใบส่งเงิน'}, status=status.HTTP_404_NOT_FOUND)
        if h.status != 'pending':
            return None, None, Response({'error': 'ใบนี้รับไปแล้ว กด "ยกเลิกการรับ" ก่อนถึงจะแก้รายการได้'}, status=status.HTTP_400_BAD_REQUEST)
        keys = _parse_keys([request.data])
        item = h.items.filter(source=keys[0][0], source_id=keys[0][1]).first() if keys else None
        if not item:
            return None, None, Response({'error': 'ไม่พบรายการในใบนี้'}, status=status.HTTP_404_NOT_FOUND)
        return h, item, None

    @action(detail=True, methods=['post'], url_path='remove-item')
    def remove_item(self, request, pk=None):
        """(adm) เอารายการออกจากใบที่รอรับ → รายการกลับไปค้างส่ง (ถ้าใบไม่เหลือรายการ ลบใบทิ้ง)"""
        if not _is_admin(request):
            return _forbidden()
        with transaction.atomic():
            h, item, err = self._pending_item(request, pk)
            if err:
                return err
            item.delete()
            if not h.items.exists():
                h.delete()
                return Response({'message': 'ใบไม่เหลือรายการ ยกเลิกใบให้แล้ว', 'deleted': True})
            _recalc_total(h)
            h.save(update_fields=['total'])
        h = CashHandover.objects.prefetch_related('items').get(pk=h.pk)
        return Response(_handover_json(h))

    @action(detail=True, methods=['post'], url_path='edit-item')
    def edit_item(self, request, pk=None):
        """(adm) แก้ยอดเงินสดของรายการในใบที่รอรับ (บันทึกยอดเงินสดที่รายการต้นทางด้วย ถ้ารองรับ)"""
        if not _is_admin(request):
            return _forbidden()
        amount, err = _parse_amount(request.data.get('amount'), 'ยอดเงินสด')
        if err:
            return err
        with transaction.atomic():
            h, item, err = self._pending_item(request, pk)
            if err:
                return err
            item.amount = amount
            item.save(update_fields=['amount'])
            model = SOURCE_MODEL.get(item.source)
            if model is not None:
                model.objects.filter(pk=item.source_id).update(cash_amount=amount)
                obj = model.objects.filter(pk=item.source_id).first()
                if obj:
                    _resync_income(item.source, obj)
            _recalc_total(h)
            h.save(update_fields=['total'])
        h = CashHandover.objects.prefetch_related('items').get(pk=h.pk)
        return Response(_handover_json(h))

    # ------------------------------------------------ adm: ใบที่รับแล้ว

    @action(detail=True, methods=['post'], url_path='edit-received')
    def edit_received(self, request, pk=None):
        """(adm) แก้ยอดที่รับแล้ว → รายรับในหน้า รายรับ-รายจ่าย แก้ตาม"""
        if not _is_admin(request):
            return _forbidden()
        received, err = _parse_amount(request.data.get('received_amount'), 'ยอดที่รับ')
        if err:
            return err
        with transaction.atomic():
            h = CashHandover.objects.select_for_update().filter(pk=pk).first()
            if not h:
                return Response({'error': 'ไม่พบใบส่งเงิน'}, status=status.HTTP_404_NOT_FOUND)
            if h.status not in ('received', 'mismatch'):
                return Response({'error': 'ใบนี้ยังไม่ได้รับเงิน'}, status=status.HTTP_400_BAD_REQUEST)
            if _item_rows_qs(h).exists():
                return Response({'error': 'ส่งแบบรายรายการ - แก้ยอดทีละรายการได้ที่แถว "ส่งเงิน" ในหน้า รายรับ-รายจ่าย'}, status=status.HTTP_400_BAD_REQUEST)
            _sync_cashflow(h, received, _display_name(request.user))
            h.received_amount = received
            if 'note' in request.data:
                h.received_note = (request.data.get('note') or '').strip()
            h.status = 'received' if received == h.total else 'mismatch'
            h.save()
        h = CashHandover.objects.prefetch_related('items').get(pk=h.pk)
        return Response(_handover_json(h))

    @action(detail=True, methods=['post'])
    def unreceive(self, request, pk=None):
        """(adm) ยกเลิกการรับ → ใบกลับไปรอรับ + ลบรายรับที่ลงไว้"""
        if not _is_admin(request):
            return _forbidden()
        with transaction.atomic():
            h = CashHandover.objects.select_for_update().filter(pk=pk).first()
            if not h:
                return Response({'error': 'ไม่พบใบส่งเงิน'}, status=status.HTTP_404_NOT_FOUND)
            if h.status not in ('received', 'mismatch'):
                return Response({'error': 'ใบนี้ยังไม่ได้รับเงิน'}, status=status.HTTP_400_BAD_REQUEST)
            _item_rows_qs(h).delete()  # ✅ แถว "ส่งเงิน" รายรายการ → เงินกลับเข้าลิ้นชัก ใบกลับไปรอ adm รับ
            _sync_cashflow(h, None, '')
            h.received_amount = None
            h.received_by = ''
            h.received_at = None
            h.received_note = ''
            h.status = 'pending'
            h.save()
        h = CashHandover.objects.prefetch_related('items').get(pk=h.pk)
        return Response(_handover_json(h))

    @action(detail=True, methods=['post'], url_path='cancel-send')
    def cancel_send(self, request, pk=None):
        """(adm) ยกเลิกการส่งที่หักลิ้นชักไปแล้ว - ลบแถว "ส่งเงิน" + ลบประวัติครั้งนั้น → รายการกลับไปค้างส่ง"""
        if not _is_admin(request):
            return _forbidden()
        with transaction.atomic():
            h = CashHandover.objects.select_for_update().filter(pk=pk).first()
            if not h:
                return Response({'error': 'ไม่พบรายการส่งเงิน'}, status=status.HTTP_404_NOT_FOUND)
            if h.status not in ('received', 'mismatch'):
                return Response({'error': 'รายการนี้ยังไม่ได้หักลิ้นชัก'}, status=status.HTTP_400_BAD_REQUEST)
            amount = h.received_amount or h.total
            _item_rows_qs(h).delete()    # ✅ แถว "ส่งเงิน" รายรายการ
            _sync_cashflow(h, None, '')  # ลบแถว "ส่งเงิน" (แบบรวมแถวเดียว ของเดิม) → เงินกลับเข้าลิ้นชัก
            h.delete()                   # รายการในครั้งนั้นถูกลบตาม → กลับไปเป็นค้างส่ง
        return Response({'message': 'ยกเลิกการส่งแล้ว', 'amount': float(amount)})

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        h = CashHandover.objects.filter(pk=pk).first()
        if not h:
            return Response({'error': 'ไม่พบใบส่งเงิน'}, status=status.HTTP_404_NOT_FOUND)
        if h.created_by_username != request.user.username and not _is_admin(request):
            return Response({'error': 'ยกเลิกได้เฉพาะใบส่งเงินของตัวเอง'}, status=status.HTTP_403_FORBIDDEN)
        if h.status != 'pending':
            return Response({'error': 'adm รับเงินแล้ว ยกเลิกไม่ได้'}, status=status.HTTP_400_BAD_REQUEST)
        h.delete()  # รายการในใบถูกลบตาม → กลับไปเป็นค้างส่ง
        return Response({'message': 'ยกเลิกใบส่งเงินแล้ว'})