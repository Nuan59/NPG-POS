// types/Order.ts

import { IAdditionalFee } from "./AdditionalFee";
import { IBike } from "./Bike";
import { ICustomer } from "./Customer";
import { OrderGift } from "./Gift";

export interface IOrder {
	transaction_type?: string; // ขาย / ซ่อม / ต่อภาษี+พรบ / อื่นๆ
  id?: number;
  sale_date?: string;
  seller?: number;
  // ✅ API ส่งเป็น "ชื่อลูกค้า" (OrderSerializer: customer = customer.name) - ตอนสร้างรายการส่งเป็น id
  customer?: string;
  customer_id?: number;
  customer_phone?: string;
  customer_address?: string;
  customer_district?: string;
  customer_subdistrict?: string;
  customer_province?: string;
  customer_postal_code?: string;
  salesperson?: string;
  bikes?: IBike[];
  
  // ข้อมูลการขาย
  total_price?: number;
  sale_price?: number;  // ราคาสินค้า (จาก "ขาย")
  deposit?: number;  // มัดจำ
  discount?: number;
  down_payment?: number;
  additional_fees?: IAdditionalFee[];
  
  // ข้อมูลไฟแนนซ์
  finance_amount?: number;  // ยอดจัด
  interest_rate?: number;  // ดอกเบี้ย (%)
  installment_count?: number;  // จำนวนงวด
  installment_amount?: number;  // ค่างวด
  finance_provider?: string;  // บริษัทไฟแนนซ์ (Cathay, ทรัพย์สยาม, NPG)
  npg_period?: string | null;  // ✅ รายเดือน/รายปี (เฉพาะบัญชี NPG)
  
  commission?: number;
  total?: number;
  payment_method?: string;
  payment_type?: string | null;   // รูปแบบการชำระ (เงินสด / เงินโอน / เช็ค / แบ่งจ่าย)
  transfer_bank?: string | null;
  check_number?: string | null;
  cash_amount?: number | string | null;
  // ฟิลด์เก่า/เผื่อ ที่ใบเสร็จรองรับ
  po_number?: string;
  order_id?: number;
  order_date?: string;
  logo_url?: string;
  bike?: IBike;
  images?: string[];
  notes?: string;
  registration_status?: string;
  has_checkout?: boolean;
  gifts?: OrderGift[];
  registration_expiry_date?: string | null;  // ✅ วันหมดอายุทะเบียน
  sale_status?: "pending" | "completed";  // ✅ pending = รอจบรายการ (ยังไม่ตัดขาย)
  checklist_missing?: number | null;  // ✅ เช็คลิสต์หลังขายยังขาดกี่ข้อ (null = ไม่มีเช็คลิสต์)
}