"use client";

import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { TransactionType } from "../types";
import ServiceItems, { ServiceItem } from "./ServiceItems";
import { StepLabel } from "../shared/PaymentSection";
import MoneyInput from "../shared/MoneyInput";

interface ServiceOrderFormProps {
  transactionType: TransactionType;
  items: ServiceItem[];
  setItems: (items: ServiceItem[]) => void;
  detail: string;
  setDetail: (value: string) => void;
  // ✅ เลขไมล์ - โชว์เฉพาะตอนมีรถผูกอยู่กับ order นี้
  showMileage?: boolean;
  mileage: string;
  setMileage: (value: string) => void;
  itemsStep?: number;
  discount: number;
  setDiscount: (v: number) => void;
}

/**
 * ฟอร์มสำหรับประเภท "ซ่อม" / "ต่อภาษี+พรบ" / "อื่นๆ"
 * ไม่มีไฟแนนซ์ - เพิ่มรายการย่อยได้หลายรายการ (คำอธิบาย + ราคา)
 */
const ServiceOrderForm = ({
  transactionType,
  items,
  setItems,
  detail,
  setDetail,
  showMileage = false,
  mileage,
  setMileage,
  itemsStep = 3,
  discount,
  setDiscount,
}: ServiceOrderFormProps) => {
  return (
    <>
      {/* ✅ เลขไมล์ - ใช้ทำประวัติการรับบริการของรถ + ช่วยสังเกตความผิดปกติ (กันทุจริต) */}
      {showMileage && (
        <div className="flex items-center gap-2 mt-2 text-sm text-slate-600">
          <span>เลขไมล์</span>
          <Input
            type="text"
            inputMode="numeric"
            value={mileage}
            onChange={(e) => setMileage(e.target.value.replace(/[^\d]/g, ""))}
            placeholder="เช่น 12500"
            className="w-32 h-9 text-right text-sm bg-white"
          />
          <span>กม.</span>
        </div>
      )}

      <StepLabel step={itemsStep} label={transactionType === "ขายอะไหล่" ? "อะไหล่ที่ขาย" : "รายการ"} />
      <ServiceItems items={items} setItems={setItems} />
      {/* ✅ ส่วนลด - ยอดสุทธิ = รวม - ส่วนลด (ใบเสร็จโชว์ให้) */}
      <div className="mt-2 flex items-center justify-between rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-sm">
        <span className="text-slate-600">ส่วนลด</span>
        <MoneyInput value={discount || 0} onChange={(n) => setDiscount(n)} className="w-32 h-8 text-right text-sm bg-white" ariaLabel="ส่วนลด" />
      </div>

      <StepLabel label="หมายเหตุ" />
      <Textarea
        value={detail}
        onChange={(e) => setDetail(e.target.value)}
        placeholder={`หมายเหตุ${transactionType}...`}
        className="text-sm bg-white rounded-xl"
      />
    </>
  );
};

export default ServiceOrderForm;