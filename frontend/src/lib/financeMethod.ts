// ✅ ไม่มี "use client" - ใช้ได้ทั้งหน้า server และ client
// ค่า payment_method ที่ไม่ใช่การผ่อน/ไฟแนนซ์
const NOT_FINANCE = new Set(["", "เงินสด", "cash", "เงินโอน", "แบ่งจ่าย", "เช็ค", "โอน"]);

/**
 * ผ่อน/ไฟแนนซ์หรือไม่ - ดูจาก payment_method ที่บันทึกในรายการขาย (ขายไฟแนนซ์จะบันทึกเป็นชื่อไฟแนนซ์ เช่น "Cathay")
 * ทุกค่าที่ไม่ใช่เงินสด = ไฟแนนซ์ → ไฟแนนซ์ที่เพิ่มใหม่ถูกนับอัตโนมัติ ไม่ต้องแก้รายชื่อทีละไฟล์
 */
export const isFinanceMethod = (paymentMethod?: string | null): boolean =>
  !NOT_FINANCE.has(String(paymentMethod || "").trim());
