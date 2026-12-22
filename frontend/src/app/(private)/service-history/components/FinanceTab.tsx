"use client";
// ✅ แท็บ "ไฟแนนซ์" - รายชื่อบริษัทไฟแนนซ์ที่เลือกได้ตอนขาย + ข้อมูลออกใบกำกับภาษีในนามไฟแนนซ์
// adm เพิ่ม/แก้/ปิดใช้งานได้ / ผู้ตรวจสอบดูอย่างเดียว / ชื่อที่มีการขายแล้วเปลี่ยนไม่ได้ (แก้ชื่อเต็มแทน)
import { useCallback, useEffect, useState } from "react";
import { useSession } from "next-auth/react";
import { toast } from "sonner";
import { CheckCircle2, AlertTriangle, Loader2, Pencil, Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { clearFinanceCache, IFinanceCompany } from "@/lib/finance";
import { API } from "./taxShared";

const emptyForm = () => ({ name: "", legal_name: "", tax_id: "", branch: "", address: "", phone: "", is_active: true });
type Form = ReturnType<typeof emptyForm>;

export default function FinanceTab() {
  const { data: session } = useSession();
  const token = (session as any)?.user?.accessToken as string | undefined;
  const canEdit = ["adm", "admin", "administrator"].includes(String((session as any)?.user?.role ?? "").toLowerCase());

  const [rows, setRows] = useState<IFinanceCompany[]>([]);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState<IFinanceCompany | null>(null);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState<Form>(emptyForm());
  const [busy, setBusy] = useState(false);

  const call = useCallback(
    async (path: string, init?: RequestInit) => {
      const res = await fetch(`${API}${path}`, { ...init, headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" } });
      if (res.status === 204) return null;
      const d = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(d.error || `เกิดข้อผิดพลาด (${res.status})`);
      return d;
    },
    [token]
  );

  const load = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    try {
      setRows((await call("/finance-companies/")) || []);
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setLoading(false);
    }
  }, [call, token]);

  useEffect(() => {
    load();
  }, [load]);

  const openNew = () => {
    setEditing(null);
    setForm(emptyForm());
    setOpen(true);
  };
  const openEdit = (r: IFinanceCompany) => {
    setEditing(r);
    setForm({ name: r.name, legal_name: r.legal_name, tax_id: r.tax_id, branch: r.branch, address: r.address, phone: r.phone, is_active: r.is_active });
    setOpen(true);
  };

  const taxDigits = form.tax_id.replace(/\D/g, "");
  const taxBad = !!taxDigits && taxDigits.length !== 13;
  const nameLocked = !!editing && editing.order_count > 0;

  const save = async () => {
    if (busy) return;
    setBusy(true);
    try {
      const body = { ...form, tax_id: taxDigits };
      if (editing) await call(`/finance-companies/${editing.id}/`, { method: "PATCH", body: JSON.stringify(body) });
      else await call("/finance-companies/", { method: "POST", body: JSON.stringify(body) });
      toast.success(editing ? "บันทึกแล้ว" : `เพิ่ม ${form.name} แล้ว`);
      clearFinanceCache();
      setOpen(false);
      load();
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    if (!editing || busy) return;
    if (!confirm(`ลบไฟแนนซ์ ${editing.name}?`)) return;
    setBusy(true);
    try {
      await call(`/finance-companies/${editing.id}/`, { method: "DELETE" });
      toast.success("ลบแล้ว");
      clearFinanceCache();
      setOpen(false);
      load();
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setBusy(false);
    }
  };

  const set = (k: keyof Form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setForm((f) => ({ ...f, [k]: e.target.value }));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-slate-500">
          รายชื่อนี้คือตัวเลือก <b>ไฟแนนซ์</b> ตอนขาย · กรอกเลขผู้เสียภาษีและที่อยู่ไว้ ใบกำกับภาษีของงานขายไฟแนนซ์จะออกในนามไฟแนนซ์ให้เอง
        </p>
        {canEdit && (
          <Button onClick={openNew} className="bg-[#F26B1D] hover:bg-[#d95a12]">
            <Plus className="h-4 w-4 mr-1" /> เพิ่มไฟแนนซ์
          </Button>
        )}
      </div>

      {loading ? (
        <div className="flex justify-center py-10"><Loader2 className="h-6 w-6 animate-spin text-slate-400" /></div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {rows.map((r) => (
            <div key={r.id} className={`rounded-xl border bg-white p-4 space-y-1 ${r.is_active ? "" : "opacity-60"}`}>
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="font-semibold text-base break-words">{r.name}</p>
                  <p className="text-sm text-slate-600 break-words">{r.legal_name || "ยังไม่ได้กรอกชื่อเต็ม"}</p>
                </div>
                {canEdit && (
                  <Button size="sm" variant="outline" onClick={() => openEdit(r)}>
                    <Pencil className="h-4 w-4 mr-1" /> แก้ไข
                  </Button>
                )}
              </div>
              <p className="text-xs text-slate-500">
                เลขผู้เสียภาษี {r.tax_id || "-"}{r.branch ? ` · ${r.branch}` : ""} · ขายแล้ว {r.order_count} คัน
              </p>
              <div className="flex flex-wrap gap-1 pt-1">
                {r.tax_ready ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-green-100 px-2 py-0.5 text-xs text-green-800">
                    <CheckCircle2 className="h-3 w-3" /> พร้อมออกใบกำกับภาษี
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-xs text-amber-800">
                    <AlertTriangle className="h-3 w-3" /> ยังไม่มีเลขผู้เสียภาษี/ที่อยู่
                  </span>
                )}
                {!r.is_active && <span className="rounded-full bg-slate-200 px-2 py-0.5 text-xs text-slate-700">ปิดใช้งาน (ไม่โชว์ตอนขาย)</span>}
              </div>
            </div>
          ))}
          <div className="rounded-xl border border-dashed bg-slate-50 p-4 text-sm text-slate-500">
            <b>NPG</b> (ผ่อนกับร้าน) เลือกได้ตอนขายเสมอ ไม่อยู่ในรายการนี้ · ใบกำกับภาษีออกในนามลูกค้า
          </div>
        </div>
      )}

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>{editing ? `แก้ไขไฟแนนซ์ ${editing.name}` : "เพิ่มไฟแนนซ์"}</DialogTitle>
            <DialogDescription>ชื่อเต็ม เลขผู้เสียภาษี สาขา และที่อยู่ ใช้ออกใบกำกับภาษีในนามไฟแนนซ์</DialogDescription>
          </DialogHeader>
          <div className="space-y-3">
            <div className="space-y-1">
              <Label>ชื่อที่เลือกตอนขาย *</Label>
              <Input value={form.name} onChange={set("name")} disabled={nameLocked} placeholder="เช่น Cathay" />
              {nameLocked && <p className="text-xs text-slate-500">มีการขายใช้ชื่อนี้แล้ว เปลี่ยนไม่ได้ (แก้ชื่อเต็มด้านล่างได้)</p>}
            </div>
            <div className="space-y-1">
              <Label>ชื่อเต็มตามทะเบียน (ขึ้นในใบกำกับภาษี)</Label>
              <Input value={form.legal_name} onChange={set("legal_name")} placeholder="เช่น บริษัท ... จำกัด (มหาชน)" />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="space-y-1">
                <Label>เลขผู้เสียภาษี (13 หลัก)</Label>
                <Input inputMode="numeric" value={form.tax_id} onChange={set("tax_id")} />
                {taxBad && <p className="text-xs text-red-600">ต้องมี 13 หลัก (ตอนนี้ {taxDigits.length})</p>}
              </div>
              <div className="space-y-1">
                <Label>สาขา</Label>
                <Input value={form.branch} onChange={set("branch")} placeholder="เช่น สำนักงานใหญ่" />
              </div>
            </div>
            <div className="space-y-1">
              <Label>ที่อยู่</Label>
              <Textarea rows={3} value={form.address} onChange={set("address")} />
            </div>
            <div className="space-y-1">
              <Label>เบอร์โทร</Label>
              <Input value={form.phone} onChange={set("phone")} />
            </div>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" className="h-4 w-4" checked={form.is_active} onChange={(e) => setForm((f) => ({ ...f, is_active: e.target.checked }))} />
              เปิดใช้งาน (ให้เลือกได้ตอนขาย)
            </label>
          </div>
          <DialogFooter className="gap-2 sm:justify-between">
            {editing && editing.order_count === 0 ? (
              <Button variant="outline" className="text-red-600" onClick={remove} disabled={busy}>
                <Trash2 className="h-4 w-4 mr-1" /> ลบ
              </Button>
            ) : <span />}
            <Button onClick={save} disabled={busy || !form.name.trim() || taxBad} className="bg-[#F26B1D] hover:bg-[#d95a12]">
              {busy && <Loader2 className="h-4 w-4 mr-1 animate-spin" />} บันทึก
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
