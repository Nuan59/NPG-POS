"use client";

import { useEffect, useState } from "react";
import { Input } from "@/components/ui/input";

/** ตัดทุกอย่างที่ไม่ใช่ตัวเลข/จุด (เหลือจุดเดียว ทศนิยม 2 ตำแหน่ง) */
export const cleanMoney = (s: string): string => {
  const t = s.replace(/[^\d.]/g, "");
  const [int, ...rest] = t.split(".");
  const dec = rest.join("").slice(0, 2);
  return rest.length ? `${int}.${dec}` : int;
};

/** 89900 → "89,900" (ระหว่างพิมพ์ "1234." → "1,234.") */
export const formatMoney = (clean: string): string => {
  if (!clean) return "";
  const [int, dec] = clean.split(".");
  const i = (int || "0").replace(/^0+(?=\d)/, "").replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return dec !== undefined ? `${i}.${dec}` : i;
};

/**
 * ✅ ช่องกรอกเงิน: พิมพ์ "5,000" / "5000" / "฿5000" ได้หมด โชว์จุลภาคให้เอง
 * (เดิมพิมพ์จุลภาคแล้วค่ากลายเป็น NaN ยอดรวมพัง) เว้นว่าง = 0
 */
export default function MoneyInput({
  value,
  onChange,
  className = "w-36 h-9 text-right text-sm bg-white",
  placeholder = "0",
  ariaLabel,
}: {
  value: number | string;
  onChange: (v: number, text: string) => void;
  className?: string;
  placeholder?: string;
  ariaLabel?: string;
}) {
  const toText = (v: number | string) => {
    const c = cleanMoney(String(v ?? ""));
    return Number(c) ? formatMoney(c) : "";
  };
  const [text, setText] = useState(() => toText(value));
  // ค่าจากข้างนอกเปลี่ยน (เช่น ล้างออเดอร์ / เติมราคาตั้ง) → อัปเดตช่อง
  useEffect(() => {
    const n = Number(cleanMoney(String(value ?? ""))) || 0;
    if (n !== (Number(cleanMoney(text)) || 0)) setText(toText(value));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  return (
    <Input
      type="text"
      inputMode="decimal"
      value={text}
      aria-label={ariaLabel}
      onChange={(e) => {
        const c = cleanMoney(e.target.value);
        setText(formatMoney(c));
        onChange(Number(c) || 0, c);
      }}
      onFocus={(e) => e.currentTarget.select()}
      className={className}
      placeholder={placeholder}
    />
  );
}
