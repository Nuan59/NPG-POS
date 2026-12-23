"use client";
// ✅ แจ้งเตือน adm / ผู้ตรวจสอบ ทันทีเมื่อพนักงานกด "ส่งเงิน" (หน้าต่างเดียว ไม่มีแท็บ)
// เช็คใบส่งเงินที่รอรับทุก 15 วินาที (+ ตอนกลับมาที่หน้าเว็บ) → มีใบใหม่ที่ยังไม่เคยเห็น = เด้งหน้าต่างนี้
// กด รับเงิน ได้เลยในหน้าต่าง / ยอดไม่ตรง → ไปหน้า งานของฉัน / ภายหลัง = ปิดไว้ (ใบยังรอรับอยู่)
import { useCallback, useEffect, useRef, useState } from "react";
import { useSession } from "next-auth/react";
import Link from "next/link";
import { toast } from "sonner";
import { Banknote, Check, ChevronDown, Clock, Loader2, X } from "lucide-react";
import { Dialog, DialogContent, DialogTitle, DialogDescription } from "@/components/ui/dialog";

interface Item {
  source: string;
  source_id: number;
  amount: number;
  description: string;
}
interface Handover {
  id: number;
  created_by_name: string;
  created_by_username: string;
  send_to?: string;      // ✅ พนักงานเลือกส่งให้ adm คนไหน
  send_to_name?: string;
  total: number;
  note: string;
  status: string;
  created_at: string;
  items: Item[];
}

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const SEEN_KEY = "cashHandoverAlertSeen";
const POLL_MS = 15000;
const baht = (n: number) => Number(n || 0).toLocaleString("th-TH", { maximumFractionDigits: 2 });
const ago = (iso: string) => {
  const m = Math.max(Math.round((Date.now() - new Date(iso).getTime()) / 60000), 0);
  if (m < 1) return "เมื่อสักครู่";
  if (m < 60) return `${m} นาทีที่แล้ว`;
  const h = Math.floor(m / 60);
  return h < 24 ? `${h} ชม.ที่แล้ว` : new Date(iso).toLocaleDateString("th-TH", { day: "numeric", month: "short" });
};

const readSeen = (): number[] => {
  try {
    return JSON.parse(localStorage.getItem(SEEN_KEY) || "[]");
  } catch {
    return [];
  }
};
const writeSeen = (ids: number[]) => {
  try {
    localStorage.setItem(SEEN_KEY, JSON.stringify(ids.slice(-200)));
  } catch {
    /* โหมดส่วนตัว - ไม่เป็นไร */
  }
};

export default function CashHandoverAlert() {
  const { data: session, status } = useSession();
  const token = (session as any)?.user?.accessToken as string | undefined;
  // ✅ คนรับเงินได้ = adm + ผู้ตรวจสอบ
  const isAdmin = ["adm", "mon"].includes(String((session as any)?.user?.role ?? "").toLowerCase());
  const me = String((session as any)?.user?.username ?? "");

  const [pending, setPending] = useState<Handover[]>([]);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState<number | null>(null);
  const [expanded, setExpanded] = useState<number | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  const check = useCallback(async () => {
    if (!token) return;
    try {
      const res = await fetch(`${API}/cash-handover/?status=pending&limit=30`, { headers: { Authorization: `Bearer ${token}` } });
      if (!res.ok) return;
      const list: Handover[] = await res.json();
      setPending(list);
      const seen = new Set(readSeen());
      if (list.some((h) => !seen.has(h.id))) setOpen(true); // มีใบใหม่ที่ยังไม่เคยเห็น
    } catch {
      /* เน็ตหลุด - รอรอบหน้า */
    }
  }, [token]);

  useEffect(() => {
    if (status !== "authenticated" || !isAdmin) return;
    check();
    timer.current = setInterval(check, POLL_MS);
    const onFocus = () => check();
    window.addEventListener("focus", onFocus);
    return () => {
      if (timer.current) clearInterval(timer.current);
      window.removeEventListener("focus", onFocus);
    };
  }, [status, isAdmin, check]);

  const markSeen = () => writeSeen(Array.from(new Set([...readSeen(), ...pending.map((h) => h.id)])));

  const close = () => {
    markSeen();
    setOpen(false);
  };

  const receive = async (h: Handover) => {
    if (busy) return;
    setBusy(h.id);
    try {
      const res = await fetch(`${API}/cash-handover/${h.id}/receive/`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
        body: "{}",
      });
      const d = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(d.error || "รับเงินไม่สำเร็จ");
      toast.success(`รับเงินจาก ${h.created_by_name} ${baht(h.total)} ฿ แล้ว · หักลิ้นชักให้เรียบร้อย`);
      const rest = pending.filter((x) => x.id !== h.id);
      setPending(rest);
      if (rest.length === 0) {
        markSeen();
        setOpen(false);
      }
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setBusy(null);
    }
  };

  if (!isAdmin || pending.length === 0) return null;
  const sum = pending.reduce((s, h) => s + Number(h.total || 0), 0);
  const seen = new Set(readSeen());

  return (
    <Dialog open={open} onOpenChange={(o) => (o ? setOpen(true) : close())}>
      <DialogContent className="max-w-md overflow-hidden p-0 gap-0 [&>button]:hidden">
        {/* หัว */}
        <div className="relative bg-gradient-to-br from-[#1e2432] to-[#2d3446] px-6 pb-6 pt-5 text-white">
          <button onClick={close} aria-label="ปิด" className="absolute right-3 top-3 rounded-full p-1.5 text-white/60 hover:bg-white/10 hover:text-white">
            <X size={18} />
          </button>
          <div className="flex items-center gap-3">
            <span className="relative flex h-12 w-12 items-center justify-center rounded-2xl bg-[#F26B1D] shadow-lg shadow-orange-900/30">
              <Banknote size={24} />
              <span className="absolute -right-1 -top-1 flex h-5 min-w-5 items-center justify-center rounded-full bg-white px-1 text-[11px] font-bold text-[#F26B1D]">
                {pending.length}
              </span>
            </span>
            <div>
              <DialogTitle className="text-lg font-bold text-white">มีคนส่งเงินมา</DialogTitle>
              <DialogDescription className="text-sm text-white/70">
                รอกดรับ · ลิ้นชักจะหักเมื่อกดรับ · ส่งให้คนอื่น กดรับแทนได้
              </DialogDescription>
            </div>
          </div>
          <p className="mt-4 text-xs text-white/60">รวมที่รอรับ</p>
          <p className="text-3xl font-extrabold tabular-nums tracking-tight">{baht(sum)} ฿</p>
        </div>

        {/* รายการส่งเงิน */}
        <div className="max-h-[50vh] divide-y overflow-y-auto bg-white">
          {pending.map((h) => (
            <div key={h.id} className="px-5 py-3.5">
              <div className="flex items-center gap-3">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-orange-50 text-sm font-bold text-[#F26B1D]">
                  {(h.created_by_name || "?").slice(0, 1)}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="flex items-center gap-1.5 text-sm font-semibold text-[#1e2432]">
                    <span className="truncate">{h.created_by_name}</span>
                    {!seen.has(h.id) && <span className="rounded-full bg-[#F26B1D] px-1.5 py-px text-[10px] font-bold text-white">ใหม่</span>}
                  </p>
                  {!!h.send_to_name && (
                    <p className={`text-xs font-medium ${h.send_to === me ? "text-[#F26B1D]" : "text-slate-500"}`}>
                      ส่งให้ {h.send_to === me ? "คุณ" : h.send_to_name}
                    </p>
                  )}
                  <button
                    type="button"
                    onClick={() => setExpanded(expanded === h.id ? null : h.id)}
                    className="flex items-center gap-1 text-xs text-slate-500 hover:text-slate-700"
                  >
                    <Clock size={11} /> {ago(h.created_at)} · {h.items.length} รายการ
                    <ChevronDown size={12} className={`transition-transform ${expanded === h.id ? "rotate-180" : ""}`} />
                  </button>
                </div>
                <div className="text-right">
                  <p className="text-base font-bold tabular-nums text-[#1e2432]">{baht(h.total)} ฿</p>
                </div>
              </div>

              {expanded === h.id && (
                <div className="mt-2 space-y-1 rounded-lg bg-slate-50 p-2.5 text-xs">
                  {h.items.map((i) => (
                    <div key={`${i.source}-${i.source_id}`} className="flex justify-between gap-3">
                      <span className="truncate text-slate-600">{i.description}</span>
                      <span className="shrink-0 tabular-nums">{baht(i.amount)}</span>
                    </div>
                  ))}
                  {h.note && <p className="pt-1 text-slate-500">หมายเหตุ: {h.note}</p>}
                </div>
              )}

              <div className="mt-2.5 flex gap-2">
                <button
                  onClick={() => receive(h)}
                  disabled={busy !== null}
                  className="flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-emerald-600 py-2 text-sm font-semibold text-white transition hover:bg-emerald-700 disabled:opacity-60"
                >
                  {busy === h.id ? <Loader2 size={16} className="animate-spin" /> : <Check size={16} strokeWidth={3} />}
                  {h.send_to && h.send_to !== me ? `รับแทน ${h.send_to_name}` : "ได้รับเงินแล้ว"}
                </button>
                <Link
                  href="/tasks"
                  onClick={close}
                  className="flex items-center justify-center rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50"
                >
                  ยอดไม่ตรง
                </Link>
              </div>
            </div>
          ))}
        </div>

        <div className="flex items-center justify-between border-t bg-slate-50 px-5 py-3">
          <Link href="/tasks" onClick={close} className="text-sm font-medium text-[#F26B1D] hover:underline">
            ดูทั้งหมดที่ งานของฉัน
          </Link>
          <button onClick={close} className="rounded-lg px-3 py-1.5 text-sm text-slate-500 hover:bg-slate-200/60">
            ไว้ทีหลัง
          </button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
