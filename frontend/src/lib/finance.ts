"use client";
// ✅ รายชื่อไฟแนนซ์กลาง - มาจากเมนู ใบเสร็จ → ไฟแนนซ์ (ตาราง finance_company)
// ใช้ตอนขาย (OrderCard) / แก้ไขการขาย → adm เพิ่มไฟแนนซ์ใหม่ที่เดียว แล้วเลือกได้ทุกที่
// NPG = ผ่อนกับร้านเอง ไม่อยู่ในตาราง แต่ยังเลือกได้เหมือนเดิม (ใส่ไว้ลำดับที่ 3 ตามรายการเดิม)
import { useEffect, useState } from "react";
import { getSession } from "next-auth/react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

/** ใช้ตอนโหลดจาก backend ไม่ได้ */
export const FALLBACK_FINANCE_NAMES = ["Cathay", "ทรัพย์สยาม", "Summit", "S Leasing", "CIMB", "World Lease", "เงินติดล้อ"];

export interface IFinanceCompany {
  id: number;
  name: string;
  legal_name: string;
  tax_id: string;
  branch: string;
  address: string;
  phone: string;
  is_active: boolean;
  sort_order: number;
  order_count: number;
  tax_ready: boolean;
}

export { isFinanceMethod } from "./financeMethod";
import { isFinanceMethod } from "./financeMethod";

const withNpg = (names: string[]) => {
  const list = names.filter((n) => n !== "NPG");
  list.splice(Math.min(2, list.length), 0, "NPG");
  return list;
};

let cache: { at: number; names: string[] } | null = null;

/** ชื่อไฟแนนซ์ที่เปิดใช้ (รวม NPG) - extra = ค่าที่รายการเดิมใช้อยู่ ให้ยังโชว์ได้แม้ถูกปิดใช้งานไปแล้ว */
export const useFinanceNames = (extra?: string | null) => {
  const [names, setNames] = useState<string[]>(cache?.names ?? withNpg(FALLBACK_FINANCE_NAMES));

  useEffect(() => {
    if (cache && Date.now() - cache.at < 60_000) return;
    let alive = true;
    (async () => {
      try {
        const s = await getSession();
        const token = (s as any)?.user?.accessToken;
        const r = await fetch(`${API}/finance-companies/?active=1`, {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
        });
        if (!r.ok) return;
        const data = (await r.json()) as IFinanceCompany[];
        if (!Array.isArray(data) || !data.length) return;
        const list = withNpg(data.map((c) => c.name));
        cache = { at: Date.now(), names: list };
        if (alive) setNames(list);
      } catch {
        /* ใช้รายชื่อสำรอง */
      }
    })();
    return () => {
      alive = false;
    };
  }, []);

  const e = String(extra || "").trim();
  return e && isFinanceMethod(e) && e !== "ไฟแนนซ์" && !names.includes(e) ? [...names, e] : names;
};

export const clearFinanceCache = () => {
  cache = null;
};
