# งานที่เหลือให้แก้ต่อ: NPG-POS (จากรอบทดสอบ 2026-12-01)

> โน้ตนี้สำหรับส่งต่อให้ Claude ที่เชื่อม repo `Nuan59/NPG-POS` อ่านแล้วแก้ต่อได้ทันที
> **อ่าน `CLAUDE.md` ก่อนเริ่ม** (ถ้าแก้สิ่งที่ผู้ใช้เห็น ต้องอัปเดตคู่มือ `manualContent.ts` ใน commit เดียวกัน)

## กติกา

- ทำงานบน branch `claude/affectionate-euler-wytnvj` (หรือแตก branch ใหม่จากตัวนี้)
- **ห้าม merge / ห้าม deploy / ห้าม push ขึ้น main**
- ก่อน commit ต้องรัน `bash scripts/check_all.sh` ให้ขึ้น "✔ ผ่านทั้งหมด"
  - backend ต้องใช้ Python 3.10–3.12 (Pillow 10.2 ติดตั้งบน 3.13 ไม่ได้)
  - `backend/requirements.txt` เป็นไฟล์ UTF-16 ถ้า pip อ่านไม่ได้ให้แปลงก่อน: `iconv -f utf-16 -t utf-8`
  - ถ้าเครื่องไม่มี `pg_config` ให้ข้ามบรรทัด `psycopg2==` (ใช้ `psycopg2-binary` แทนได้)
- ทุกข้อที่แก้ให้เพิ่ม test ใน `backend/api/tests/` ด้วย

## สิ่งที่แก้ไปแล้ว (ไม่ต้องทำซ้ำ)

แก้ไปแล้วใน commit `699e7e9` และ `bdc3608`:

- สิทธิ์จัดการพนักงาน: `UsersViewset.py`
- กันการ DELETE ของพนักงานที่ปิดเมนู: `MenuPermissionMiddleware.py`
- กันเปิดหน้าเมนูที่ปิดสิทธิ์ผ่าน URL: `PermissionGuard.tsx`
- JSON body ต้องเป็น object: `api/parsers.py`
- error 500 ใน cashflow / storage transfer / order update
- ผู้ตรวจสอบโดน 403 ทุกหน้า
- dialog เลือกอะไหล่คลิกไม่ติดที่หน้าหลัก
- รายงานการเงินจำกัดให้ adm / ผู้ตรวจสอบ
- ซ่อนกำไร NPG จากพนักงาน
- เลขตัวถังหายในใบโอนย้ายและหน้าทะเบียน

test ที่เกี่ยวข้อง: `test_routes_smoke.py` (`RouteSmokeExtraTests`), `test_permissions.py`

---

## ✅ สถานะ (2026-12-01): แก้ครบทั้ง 6 ข้อแล้ว

| ข้อ | สถานะ | test |
|---|---|---|
| 1. PATCH ใบขายล้างฟิลด์ | ✅ อัปเดตเฉพาะ key ที่ส่งมา | `test_order_update.py` |
| 2. สิทธิ์เมนู POST/PUT/PATCH | ✅ เจ้าของตกลง - `WRITE_PERMISSION` + ข้อยกเว้นข้ามเมนู (ซ่อมลงทะเบียนรถลูกค้า / ขายแก้ราคารถ) + ซ่อนแท็บขายในตะกร้า | `test_menu_write_permission.py` |
| 3. NPG วันครบกำหนด | ✅ เจ้าของเลือก "วันครบกำหนด = ยังไม่เกิน" ใช้เวลาไทยทั้งระบบ (`api/thaitime.py`) + ป้าย ครบกำหนดวันนี้ | `test_npg_due.py` |
| 4. ผู้ออกใบเสร็จค่าธรรมเนียม | ✅ แปลง username → ชื่อจริงตอนแสดง (ไม่แตะข้อมูลเดิม) | `test_receipts.py` |
| 5. TypeScript | ✅ 72 → 0 error, `tsc --noEmit` อยู่ใน check_all.sh + CI, ปิด `ignoreBuildErrors` | CI |
| 6. requirements.txt | ✅ UTF-8 แล้ว | CI |

หมายเหตุ: helper `make_user(role="emp")` ใน test ตอนนี้เปิดทุกเมนูเป็นค่าเริ่มต้น - test พนักงานที่ปิดเมนูให้ส่ง `permissions={}`

## งานที่ต้องแก้ (เรียงตามความสำคัญ) - รายละเอียดเดิม

### 1. PATCH ใบขายที่ส่งข้อมูลไม่ครบ จะล้างฟิลด์อื่นทิ้ง (ข้อมูลหาย)

- **ไฟล์:** `backend/api/views/OrderViewSet.py` → `def update(...)`
- **ปัญหา:** โค้ดใช้ `request.data.get('notes', '')`, `get('paymentMethod', '')`, `get('discount', 0)`, `get('downPayment', 0)` และ `for old_fee in additional_fees: delete()` แบบไม่มีเงื่อนไข
  - ส่ง `PATCH /order/<id>/ {}` → หมายเหตุ / ประเภทการซื้อ / ส่วนลด / เงินดาวน์ / ค่าใช้จ่ายเพิ่มเติม ถูกล้างหมด แล้วตอบ 200
- **วิธีแก้:** อัปเดตเฉพาะ key ที่ส่งมา (`if 'notes' in request.data:` ...) ส่วน `additionalFees` ลบ/สร้างใหม่เฉพาะเมื่อส่ง key นั้นมา
  - ตรวจ `frontend/src/app/(private)/sales/[sale_id]/edit/components/EditForm.tsx` ว่ายังส่งข้อมูลครบเหมือนเดิม
- **test:** PATCH `{"notes": "x"}` ต้องไม่ทำให้ `payment_method`, `discount` หรือ additional_fees เปลี่ยน

### 2. สิทธิ์เมนูฝั่ง backend สำหรับการเพิ่ม/แก้ (POST/PUT/PATCH) ⚠️ ต้องถามเจ้าของก่อน

- **สถานะตอนนี้:** backend กันแค่ DELETE (`MenuPermissionMiddleware.py`) ส่วนพนักงานที่ปิดเมนูยังยิง API เพิ่ม/แก้ได้ เช่น
  - POST `/customers/`
  - PATCH `/inventory/<id>/`
  - POST `/npg/accounts/<id>/record_payment/`
  - POST `/cashflow/save_day/`
- **ข้อควรระวัง:** หลาย flow เขียนข้อมูลข้ามเมนู
  - ตะกร้าขายสร้างลูกค้า / ตัดสต็อก / สร้างบัญชี NPG
  - งานซ่อมตัดสต็อกอะไหล่
  - รับค่างวดลงรายรับ-รายจ่ายอัตโนมัติ
- **ถ้าเจ้าของตกลงให้ทำ:** ขยาย `DELETE_PERMISSION` เป็นตาราง `(method, prefix) → key` พร้อม allowlist ของ endpoint ที่ flow อื่นเรียก
  - ไล่จาก `frontend/src/services/*.ts` และ `components/global/OrderCard/**`
  - ทดสอบ flow ขาย / ซ่อม / NPG ด้วยบัญชีที่เปิดแค่เมนูนั้นเมนูเดียว

### 3. NPG: วันครบกำหนด "วันนี้" ขึ้นว่า "เกินกำหนดชำระ / (เกินแล้ว)" (ต้องตรวจก่อน)

- **อาการที่เห็น:** บัญชีที่ `next_payment_date = วันนี้` หน้า `/npg/<id>` แสดง badge "เกินกำหนดชำระ" และ "วันครบกำหนด (เกินแล้ว)" ทั้งที่ยังไม่เกิน
- **ที่ต้องดู:**
  - `get_is_overdue` / `get_days_until_payment` ใน `backend/api/serializers/NPGSerializer.py`
  - เงื่อนไขแสดงผลใน `frontend/src/app/(private)/npg/[id]/components/NPGCustomerDetail.tsx` (น่าจะเป็น `<=` แทน `<`)
- ตัดสินกับเจ้าของว่า "วันครบกำหนด" นับเป็นเกินหรือไม่ แล้วให้ backend กับ frontend ใช้เกณฑ์เดียวกัน

### 4. ใบเสร็จค่าธรรมเนียม NPG แสดง "ผู้ออก" เป็น username

- **อาการ:** หน้า ใบเสร็จ (`/service-history`)
  - ใบ MF-xxxxx (ค่าธรรมเนียม NPG) แสดงผู้ออกเป็น `emp1`
  - ใบอื่นแสดงชื่อจริง เช่น `ทดสอบ emp1`
- **ที่ต้องดู:** จุดที่สร้าง receipt ของ fee ใน `backend/api/views/NPGViewSet.py` (`add_fee`) และ `backend/api/receipts.py`
  - ให้ใช้ `user.name or user.username` เหมือนชนิดอื่น
  - ถ้าจะแก้ข้อมูลเก่าใน production ต้องถามเจ้าของก่อน

### 5. TypeScript: build ไม่ได้ตรวจ type จริง

- **ปัญหา:** `frontend/next.config.mjs` ตั้ง `typescript.ignoreBuildErrors: true` และ `eslint.ignoreDuringBuilds: true`
  - แต่ `scripts/check_all.sh` เขียนว่า "type ผิด = ไม่ผ่าน" ซึ่งไม่จริง
- `npx tsc --noEmit -p .` ใน `frontend/` เจอ error เดิม **75 จุด** ส่วนใหญ่เป็น interface ใน `src/types/*` ไม่ครบ เช่น
  - `IOrder` ขาด `payment_type`, `transfer_bank`, `check_number`, `po_number`
  - `Gift` ขาด `wholesale_price`
  - `IBike` ขาด `storage_place_name`
  - `reports/components/InventoryBrands.tsx` / `InventoryStorages.tsx` ใช้ `useState([])` → type เป็น `never`
- **ขั้นตอน:**
  1. เติม type ให้ครบ ระวังไฟล์ที่ใช้ field ผิดชื่อจริง เพราะ 2 จุดที่เป็น bug จริง (`chassis` → `chassi`) แก้ไปแล้ว
  2. เมื่อเหลือ 0 ให้เพิ่ม `npx tsc --noEmit` ใน `check_all.sh` และ `.github/workflows/ci.yml` แล้วค่อยปิด `ignoreBuildErrors`
  3. ถ้ายังทำไม่ครบ อย่างน้อยให้แก้ข้อความใน `check_all.sh` ไม่ให้อ้างว่าตรวจ type

### 6. (เล็ก) `backend/requirements.txt` เป็น UTF-16

- เครื่องมือบางตัวอ่านไม่ได้ ให้แปลงเป็น UTF-8 (เนื้อหาเดิม) แล้วยืนยันว่า CI ยังผ่าน

---

## หลัง merge / deploy (เจ้าของทำเอง)

1. รัน `python scripts/check_live.py https://<backend> --user <adm>`
2. ลองด้วยบัญชีพนักงานจริงที่ปิดบางเมนู ให้แน่ใจว่าหน้า / flow ที่ใช้ประจำยังทำงาน (มีการเปลี่ยนสิทธิ์หลายจุด)
3. production ใช้ Postgres แต่รอบนี้ทดสอบบน SQLite ให้ดูหน้า ใบเสร็จ / รายรับ-รายจ่าย / NPG ว่าไม่มี error 500

## วิธีทดสอบหน้าเว็บจริงแบบที่ใช้รอบนี้ (ถ้าต้องการทำซ้ำ)

**1. เตรียม backend ด้วย SQLite**

- สร้าง settings แยก: `from core.settings import *`
  - `DATABASES` = sqlite file
  - `MIGRATION_MODULES = {"api": None}`
  - `DEBUG=True`
  - `CORS_ALLOWED_ORIGINS=http://localhost:3000`
- รัน `manage.py migrate --run-syncdb`
- สร้างตารางที่เหลือแบบเดียวกับ `_create_missing_tables()` ใน `api/tests/helpers.py`
- ต้องสร้าง `CashHandoverConfig(start_at=ย้อนหลัง)` ไม่อย่างนั้นหน้า ส่งเงิน จะไม่มียอดค้างส่ง
- ระวัง `loaddata demo-data.json` จะทับ user pk=2

**2. เตรียม frontend**

- สร้าง `frontend/.env.local` ที่มี `NEXT_PUBLIC_API_URL`, `API_URL` (= http://localhost:8000), `NEXTAUTH_URL` และ `NEXTAUTH_SECRET`
- `npm run build && npm start`
- ข้อควรระวัง: `check_all.sh` จะ build ทับด้วย API URL ปลอม ต้อง build ใหม่ก่อนทดสอบต่อ

**3. Playwright**

- ล็อกอินผ่าน `#login-username` / `#login-password`
- ตะกร้าขายอยู่ใน `<aside>` ปุ่มบันทึกคือ **ทำรายการ** (ขาย) และ **บันทึกรายการ** (ซ่อม/อะไหล่)
- ใบเสร็จเป็น PDF ใน iframe ซึ่ง headless ไม่แสดงภาพ ให้ตรวจจาก console log `[PDF] ✅ สร้าง Blob สำเร็จ` แทน
