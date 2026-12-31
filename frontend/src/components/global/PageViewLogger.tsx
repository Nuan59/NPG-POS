"use client";

import { useEffect, useRef } from "react";
import { usePathname } from "next/navigation";
import { getSession } from "next-auth/react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

// ✅ ชื่อหน้าภาษาไทยในบันทึกการทำงาน (ตัวที่ยาวกว่าต้องอยู่ก่อน)
const TITLES: [string, string][] = [
  ["/employees/activity", "บันทึกการทำงาน"],
  ["/sales", "ขาย"], ["/customers", "ลูกค้า"], ["/inventory", "สินค้า"], ["/storage", "คลัง"],
  ["/gifts", "ของแถม"], ["/parts", "อะไหล่"], ["/registration", "ทะเบียน"], ["/service-history", "ใบเสร็จ & ประวัติรถ"],
  ["/installment", "คำนวณ"], ["/npg", "NPG"], ["/cashflow", "รายรับ-รายจ่าย"], ["/issues", "กระทู้"],
  ["/employees", "พนักงาน"], ["/reports", "รายงาน"], ["/tasks", "งานของฉัน"], ["/manual", "คู่มือ"],
  ["/dashboard", "หน้าหลัก"],
];

const titleFor = (path: string) => {
  const hit = TITLES.find(([p]) => path === p || path.startsWith(p + "/"));
  if (!hit) return "";
  const rest = path.slice(hit[0].length).replace(/^\//, "");
  if (!rest) return hit[1];
  const id = rest.match(/^(\d+)/)?.[1];
  const sub = rest.replace(/^\d+\/?/, "");
  const SUB: Record<string, string> = {
    edit: "แก้ไข", documents: "เอกสาร", receipt: "ใบเสร็จ", pdi: "ใบ PDI", "delivery-note": "ใบส่งมอบ",
    new: "เพิ่มใหม่", add: "เพิ่ม", import: "นำเข้า", transfer: "โอน", history: "ประวัติ",
    "tax-invoice": "ใบกำกับภาษี", "pdpa-consent": "ใบยินยอม PDPA", TempReceipt: "ใบเสร็จชั่วคราว", print: "พิมพ์",
    all: "ทั้งหมด", newcar: "รถใหม่", pre_owned: "มือสอง",
  };
  return [hit[1], id && `#${id}`, sub && (SUB[sub.split("/")[0]] ?? sub)].filter(Boolean).join(" ");
};

// ✅ ส่งเหตุการณ์ไปบันทึกการทำงาน (ส่งไม่สำเร็จก็ไม่กระทบการใช้งาน)
async function sendLog(body: Record<string, string>) {
  try {
    const session = await getSession();
    const token = (session as any)?.user?.accessToken;
    if (!token) return;
    await fetch(`${API}/activity-logs/view/`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify(body),
      keepalive: true,
    });
  } catch {
    /* ไม่กระทบการใช้งาน */
  }
}

let recent = { key: "", at: 0 };
function logDoc(kind: "print" | "download", file = "") {
  const path = window.location.pathname;
  const key = `${kind}|${path}|${file}`;
  if (recent.key === key && Date.now() - recent.at < 3000) return; // กดซ้ำรัวๆ นับครั้งเดียว
  recent = { key, at: Date.now() };
  sendLog({ kind, path: path + window.location.search, title: titleFor(path), file });
}

let patched = false;
/** ✅ จับการพิมพ์ / ดาวน์โหลดทุกหน้าในที่เดียว (ไม่ต้องไปแก้ปุ่มทีละหน้า) */
function watchDocuments() {
  if (patched || typeof window === "undefined") return;
  patched = true;
  // พิมพ์ (ปุ่มพิมพ์ในหน้า / Ctrl+P)
  window.addEventListener("beforeprint", () => logDoc("print"));
  // ดาวน์โหลด: ลิงก์ที่มี download (ปุ่มดาวน์โหลด PDF ทั้งหมด)
  document.addEventListener(
    "click",
    (e) => {
      const a = (e.target as HTMLElement | null)?.closest?.("a[download]") as HTMLAnchorElement | null;
      if (a) logDoc("download", a.getAttribute("download") || "");
    },
    true
  );
  // ดาวน์โหลดที่สร้างลิงก์ชั่วคราวแล้วกดเอง (Excel / CSV / PDF ช่วงวันที่) - ลิงก์ไม่ได้อยู่ในหน้า เลยไม่ผ่านตัวบน
  const orig = HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click = function (this: HTMLAnchorElement) {
    if (this.download && !document.contains(this)) logDoc("download", this.download);
    return orig.call(this);
  };
}

/**
 * ✅ บันทึกการเปิดหน้า (ใครเปิดดูหน้าไหน เมื่อไหร่) → หน้า พนักงาน → บันทึกการทำงาน
 * ส่งครั้งเดียวต่อการเปลี่ยนหน้า / หน้าเดิมซ้ำภายใน 1 นาทีไม่ส่ง / ส่งไม่สำเร็จก็ไม่กระทบการใช้งาน
 */
export default function PageViewLogger() {
  const pathname = usePathname() || "";
  const last = useRef<{ path: string; at: number }>({ path: "", at: 0 });

  useEffect(() => {
    watchDocuments();
  }, []);

  useEffect(() => {
    if (!pathname || pathname === "/login") return;
    if (last.current.path === pathname && Date.now() - last.current.at < 60_000) return;
    const t = setTimeout(async () => {
      // ✅ จดว่าส่งแล้ว "ตอนส่งจริง" เท่านั้น (ถ้าจดก่อน แล้ว effect ถูกยกเลิก/รันซ้ำ จะไม่ได้ส่งเลย)
      if (last.current.path === pathname && Date.now() - last.current.at < 60_000) return;
      last.current = { path: pathname, at: Date.now() };
      await sendLog({ path: pathname + window.location.search, title: titleFor(pathname) });
    }, 600);
    return () => clearTimeout(t);
  }, [pathname]);

  return null;
}
