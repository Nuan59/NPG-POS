"use client";
// ✅ เลือกว่าส่งเงินให้ใคร (adm / ผู้ตรวจสอบ) ใช้ทั้งหน้า รายรับ-รายจ่าย และหน้าส่งเงิน
// มีคนรับคนเดียว = เลือกให้เลย / หลายคน = ต้องกดเลือกก่อนถึงส่งได้
// เลือกตัวเอง (adm ขายเอง) = เงินอยู่กับตัวเองแล้ว ระบบรับให้ทันที
import { useEffect, useState } from "react";
import { useSession } from "next-auth/react";
import { UserCheck } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface Receiver {
  username: string;
  name: string;
  role?: string; // adm / mon (ผู้ตรวจสอบ)
}

export function useReceivers(token?: string, enabled = true) {
  const [list, setList] = useState<Receiver[] | null>(null);
  const [sendTo, setSendTo] = useState("");
  useEffect(() => {
    if (!enabled || !token || list !== null) return;
    fetch(`${API}/cash-handover/receivers/`, { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => r.json())
      .then((d) => {
        const l: Receiver[] = Array.isArray(d) ? d : [];
        setList(l);
        if (l.length === 1) setSendTo(l[0].username);
      })
      .catch(() => setList([]));
  }, [enabled, token, list]);
  // ยังไม่มี adm ในระบบ = ไม่บังคับเลือก (backend ก็ไม่บังคับ)
  const ready = list !== null && (list.length === 0 || !!sendTo);
  const name = list?.find((r) => r.username === sendTo)?.name || "";
  const { data: session } = useSession();
  const me = (session as any)?.user?.username as string | undefined;
  const toSelf = !!sendTo && sendTo === me;
  return { list, sendTo, setSendTo, ready, name, toSelf };
}

export default function SendToPicker({
  list, sendTo, setSendTo,
}: { list: Receiver[] | null; sendTo: string; setSendTo: (v: string) => void }) {
  const { data: session } = useSession();
  const me = (session as any)?.user?.username as string | undefined;
  if (list === null) return <p className="text-xs text-gray-400">กำลังโหลดรายชื่อผู้รับ...</p>;
  if (list.length === 0) return null;
  return (
    <div>
      <label className="text-xs font-medium text-gray-500 mb-1 flex items-center gap-1">
        <UserCheck size={14} /> ส่งเงินให้ใคร {list.length > 1 && <span className="text-red-500">*</span>}
      </label>
      <div className="flex flex-wrap gap-2">
        {list.map((r) => {
          const on = r.username === sendTo;
          return (
            <button
              key={r.username}
              type="button"
              onClick={() => setSendTo(r.username)}
              aria-pressed={on}
              className={`rounded-full border px-3.5 py-1.5 text-sm font-medium transition ${
                on ? "border-orange-500 bg-orange-500 text-white" : "border-gray-300 bg-white text-gray-700 hover:border-orange-300"
              }`}
            >
              {r.name}
              {r.username === me && <span className="ml-1 text-xs opacity-75">(ฉัน)</span>}
              {r.role === "mon" && <span className="ml-1 text-xs opacity-75">(ผู้ตรวจสอบ)</span>}
            </button>
          );
        })}
      </div>
      {list.length > 1 && !sendTo && <p className="mt-1 text-[11px] text-red-600">กดเลือกคนที่จะรับเงินก่อน</p>}
    </div>
  );
}
