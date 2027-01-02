"use client";
// ✅ ตั้งค่าแคตตาล็อกหน้าร้าน: คัดลอกลิงก์ให้ลูกค้า + ใส่รูปแต่ละรุ่น/สี (adm + พนักงานที่มีสิทธิ์ สินค้า)
import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useEmployeePermissions } from "@/app/hooks/useEmployeePermissions";
import { mediaUrl, uploadSiteImage } from "@/lib/siteMedia";
import { useSession } from "next-auth/react";
import { toast } from "sonner";
import { Copy, ExternalLink, ImageOff, Check, Loader2, Download, Search, Upload, Settings2, ChevronDown, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { SPEC_FIELDS, SPEC_HINTS } from "@/app/catalog/ui";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type Color = { name: string; swatch: string[]; image: string; own_image: string; count: number; price: number | null; ready?: boolean };
type Info = { category: string; highlights: string; tagline: string; gallery: string[]; video_url: string; specs?: Record<string, string> };
type Model = { key: string; brand: string; name: string; codes: string[]; count: number; listed?: boolean; ready?: boolean; base_image: string; missing: number; colors: Color[]; slug: string; info: Info };
const CATS: [string, string][] = [["", "- ไม่ระบุ -"], ["scooter", "สกู๊ตเตอร์ / ออโตเมติก"], ["family", "รถครอบครัว"], ["sport", "สปอร์ต / บิ๊กไบค์"], ["other", "อื่นๆ"]];

/** ปุ่มอัปโหลดรูปจากเครื่อง (ย่อรูปให้เอง) */
function PickImage({ token, onUrl, label = "อัปโหลด" }: { token: string; onUrl: (url: string) => void; label?: string }) {
	const ref = useRef<HTMLInputElement>(null);
	const [busy, setBusy] = useState(false);
	return (
		<>
			<input ref={ref} type="file" accept="image/*" className="hidden" onChange={async (e) => {
				const f = e.target.files?.[0]; e.target.value = "";
				if (!f) return;
				setBusy(true);
				try { onUrl(await uploadSiteImage(f, token)); } catch (err: any) { toast.error(err?.message || "อัปโหลดไม่สำเร็จ"); }
				setBusy(false);
			}} />
			<Button type="button" size="sm" variant="outline" disabled={busy} onClick={() => ref.current?.click()}>
				{busy ? <Loader2 className="animate-spin" size={14} /> : <Upload size={14} />} {label}
			</Button>
		</>
	);
}

/** รายละเอียดรุ่นบนเว็บ: ประเภท คำโปรย จุดเด่น รูปเพิ่ม คลิป */
function InfoEditor({ m, token, onSaved }: { m: Model; token: string; onSaved: () => void }) {
	const [open, setOpen] = useState(false);
	const [info, setInfo] = useState<Info>(m.info);
	const [busy, setBusy] = useState(false);
	useEffect(() => setInfo(m.info), [m.info]);
	const dirty = JSON.stringify(info) !== JSON.stringify(m.info);
	const filled = !!(m.info.category || m.info.highlights || m.info.tagline || m.info.gallery.length || Object.keys(m.info.specs || {}).length);
	const specs = info.specs || {};
	const save = async () => {
		setBusy(true);
		const r = await fetch(`${API}/catalog/model-info/`, { method: "POST", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" }, body: JSON.stringify({ brand: m.brand, model: m.name, info }) });
		setBusy(false);
		if (!r.ok) { toast.error("บันทึกไม่สำเร็จ"); return; }
		toast.success("บันทึกรายละเอียดรุ่นแล้ว"); onSaved();
	};
	return (
		<div className="mt-3 rounded-xl bg-slate-50 ring-1 ring-slate-200">
			<button type="button" onClick={() => setOpen(!open)} className="flex w-full items-center gap-2 px-3 py-2.5 text-left text-sm font-semibold text-slate-700">
				<Settings2 size={15} /> รายละเอียดบนเว็บ
				{filled ? <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] text-emerald-700">ใส่แล้ว</span> : <span className="text-[11px] font-normal text-slate-400">ยังไม่ได้ใส่ (ไม่ใส่ก็ได้)</span>}
				<ChevronDown size={16} className={`ml-auto transition ${open ? "rotate-180" : ""}`} />
			</button>
			{open && (
				<div className="space-y-3 border-t border-slate-200 p-3">
					<div className="grid gap-3 sm:grid-cols-2">
						<label className="block text-sm"><span className="font-medium text-slate-700">ประเภทรถ</span>
							<select value={info.category} onChange={(e) => setInfo({ ...info, category: e.target.value })} className="mt-1 h-10 w-full rounded-md border border-slate-300 bg-white px-2">
								{CATS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
							</select>
						</label>
						<label className="block text-sm"><span className="font-medium text-slate-700">คำโปรยสั้นๆ</span>
							<input value={info.tagline} maxLength={120} onChange={(e) => setInfo({ ...info, tagline: e.target.value })} placeholder="เช่น ขี่ในเมืองคล่อง ประหยัดน้ำมัน" className="mt-1 h-10 w-full rounded-md border border-slate-300 bg-white px-2" />
						</label>
					</div>
					<label className="block text-sm"><span className="font-medium text-slate-700">จุดเด่น</span> <span className="text-xs text-slate-500">บรรทัดละข้อ สูงสุด 8 ข้อ</span>
						<textarea value={info.highlights} rows={4} onChange={(e) => setInfo({ ...info, highlights: e.target.value })} placeholder={"ระบบเบรก ABS\nกุญแจรีโมต\nช่องเก็บของใต้เบาะใหญ่"} className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2 py-1.5" />
					</label>
					<div className="text-sm">
						<span className="font-medium text-slate-700">สเปกรถ</span> <span className="text-xs text-slate-500">กรอกเฉพาะที่รู้ ช่องที่ว่างจะไม่ขึ้นบนเว็บ</span>
						<div className="mt-1 grid gap-2 sm:grid-cols-2">
							{SPEC_FIELDS.map(([k, l]) => (
								<label key={k} className="flex items-center gap-2">
									<span className="w-28 shrink-0 text-xs text-slate-600">{l}</span>
									<input value={specs[k] || ""} maxLength={120} placeholder={SPEC_HINTS[k]} onChange={(e) => setInfo({ ...info, specs: { ...specs, [k]: e.target.value } })}
										className="h-9 min-w-0 flex-1 rounded-md border border-slate-300 bg-white px-2" />
								</label>
							))}
						</div>
					</div>
					<div className="text-sm">
						<span className="font-medium text-slate-700">รูปเพิ่มเติม</span> <span className="text-xs text-slate-500">มุมอื่นๆ รายละเอียด (สูงสุด 8 รูป)</span>
						<div className="mt-1 flex flex-wrap items-center gap-2">
							{info.gallery.map((u, i) => (
								<span key={u + i} className="relative">
									{/* eslint-disable-next-line @next/next/no-img-element */}
									<img src={mediaUrl(u)} alt="" referrerPolicy="no-referrer" className="h-16 w-20 rounded-md border bg-white object-contain" />
									<button type="button" aria-label="ลบรูป" onClick={() => setInfo({ ...info, gallery: info.gallery.filter((_, j) => j !== i) })} className="absolute -right-1.5 -top-1.5 grid h-5 w-5 place-items-center rounded-full bg-red-600 text-xs text-white">×</button>
								</span>
							))}
							{info.gallery.length < 8 && <PickImage token={token} label="เพิ่มรูป" onUrl={(u) => setInfo((p) => ({ ...p, gallery: [...p.gallery, u].slice(0, 8) }))} />}
						</div>
					</div>
					<label className="block text-sm"><span className="font-medium text-slate-700">คลิป YouTube</span> <span className="text-xs text-slate-500">ไม่ใส่ก็ได้</span>
						<input value={info.video_url} onChange={(e) => setInfo({ ...info, video_url: e.target.value })} placeholder="https://www.youtube.com/watch?v=..." className="mt-1 h-10 w-full rounded-md border border-slate-300 bg-white px-2" />
					</label>
					<div className="flex items-center gap-2">
						<a href={`/catalog/m/${m.slug}`} target="_blank" rel="noreferrer" className="text-sm text-orange-600 underline">ดูหน้ารุ่นนี้บนเว็บ</a>
						<Button size="sm" className="ml-auto" disabled={!dirty || busy} onClick={save}>{busy ? <Loader2 className="animate-spin" size={14} /> : <Check size={14} />} บันทึกรายละเอียด</Button>
					</div>
				</div>
			)}
		</div>
	);
}

const swatchBg = (s: string[]) => (s.length > 1 ? `linear-gradient(135deg, ${s[0]} 50%, ${s[1]} 50%)` : s[0]);

function ImageRow({ label, swatch, value, fallback, onSave, token }: {
	label: string; swatch?: string[]; value: string; fallback?: string; onSave: (url: string) => Promise<void>; token: string;
}) {
	const [url, setUrl] = useState(value);
	const [busy, setBusy] = useState(false);
	useEffect(() => setUrl(value), [value]);
	const shown = url || fallback || "";
	return (
		<div className="flex items-center gap-3 py-2">
			<div className="h-14 w-20 shrink-0 overflow-hidden rounded-lg border bg-slate-50">
				{shown ? (
					// eslint-disable-next-line @next/next/no-img-element
					<img src={mediaUrl(shown)} alt="" referrerPolicy="no-referrer" className={`h-full w-full object-contain ${!url ? "opacity-40" : ""}`} />
				) : (
					<div className="grid h-full place-items-center text-slate-300"><ImageOff size={18} /></div>
				)}
			</div>
			<div className="min-w-0 flex-1">
				<div className="flex items-center gap-2 text-sm font-medium text-slate-800">
					{swatch && <span className="h-3.5 w-3.5 rounded-full ring-1 ring-black/15" style={{ background: swatchBg(swatch) }} />}
					{label}
					{!url && !fallback && <span className="rounded-full bg-red-50 px-2 py-0.5 text-[11px] text-red-600">ขาดรูป</span>}
					{!url && fallback && <span className="text-[11px] text-slate-400">ใช้รูปกลางของรุ่น</span>}
				</div>
				<div className="mt-1 flex gap-2">
					<input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="วางลิงก์รูป https://..."
						className="h-9 min-w-0 flex-1 rounded-md border border-slate-300 bg-white px-2 text-sm text-slate-800" />
					<PickImage token={token} onUrl={async (u) => { setUrl(u); setBusy(true); await onSave(u); setBusy(false); }} />
					<Button size="sm" disabled={busy || url === value} onClick={async () => { setBusy(true); await onSave(url.trim()); setBusy(false); }}>
						{busy ? <Loader2 className="animate-spin" size={14} /> : <Check size={14} />} บันทึก
					</Button>
				</div>
			</div>
		</div>
	);
}

const BRANDS = ["Honda", "Yamaha", "GPX", "RYUKA", "Lambretta", "Vespa"];

type Draft = { brand: string; name: string; codes: string; colors: string; image: string; lock?: boolean };
type Unlisted = { brand: string; name: string; codes: string[]; count: number; colors: string[] };
const EMPTY: Draft = { brand: "Honda", name: "", codes: "", colors: "", image: "" };

/** ✅ เพิ่มรุ่นเอง: ชื่อรุ่น รหัสรุ่น สี รูป → ถ้ารหัสรุ่นหรือชื่อรุ่นตรงกับรถในสต็อก เว็บขึ้น "พร้อมส่ง" ไม่ตรง = "สั่งจอง" */
function AddModel({ token, draft, onClose, onSaved }: { token: string; draft: Draft | null; onClose: () => void; onSaved: () => void }) {
	const [f, setF] = useState<Draft>(draft || EMPTY);
	const [busy, setBusy] = useState(false);
	useEffect(() => { setF(draft || EMPTY); }, [draft]);
	const set = (k: keyof Draft) => (e: { target: { value: string } }) => setF((x) => ({ ...x, [k]: e.target.value }));
	const submit = async () => {
		if (!f.name.trim()) { toast.error("กรุณาใส่ชื่อรุ่น"); return; }
		setBusy(true);
		try {
			const r = await fetch(`${API}/catalog/listed-model/`, {
				method: "POST", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
				body: JSON.stringify({ brand: f.brand, model: f.name.trim(), codes: f.codes, colors: f.colors, image_url: f.image || undefined }),
			});
			const d = await r.json().catch(() => null);
			if (!r.ok) { toast.error(d?.error || "บันทึกไม่สำเร็จ"); return; }
			toast.success(`บันทึก ${f.brand} ${d.model.name} บนเว็บแล้ว`);
			onSaved(); onClose();
		} finally { setBusy(false); }
	};
	return (
		<div className="space-y-3 rounded-2xl bg-orange-50 p-4 ring-1 ring-orange-200">
			<p className="font-bold text-orange-900">{draft?.lock ? `แก้รุ่น ${draft.name}` : "ลงรุ่นบนเว็บ"}</p>
			<p className="text-sm text-orange-900/80">ถ้า <b>รหัสรุ่น</b> หรือ <b>ชื่อรุ่น</b> ตรงกับรถในสต็อก เว็บขึ้น <b className="text-emerald-700">พร้อมส่ง</b> ถ้าไม่มีในสต็อก ขึ้น <b className="text-amber-700">สั่งจอง</b></p>
			<div className="grid gap-3 sm:grid-cols-[10rem_1fr_1fr]">
				<label className="text-sm font-semibold">ยี่ห้อ
					<select value={f.brand} onChange={set("brand")} disabled={!!draft?.lock} className="mt-1 h-10 w-full rounded-lg border bg-white px-2 font-normal">
						{BRANDS.map((b) => <option key={b}>{b}</option>)}
					</select>
				</label>
				<label className="text-sm font-semibold">ชื่อรุ่น (ที่จะขึ้นบนเว็บ)
					<input value={f.name} onChange={set("name")} disabled={!!draft?.lock} placeholder="เช่น PCX160, Scoopy" className="mt-1 h-10 w-full rounded-lg border bg-white px-3 font-normal" />
				</label>
				<label className="text-sm font-semibold">รหัสรุ่น (คั่นด้วย ,)
					<input value={f.codes} onChange={set("codes")} placeholder="เช่น WW160, AFP110" className="mt-1 h-10 w-full rounded-lg border bg-white px-3 font-normal uppercase" />
				</label>
			</div>
			<label className="block text-sm font-semibold">สี (คั่นด้วย ,)
				<input value={f.colors} onChange={set("colors")} placeholder="เช่น ขาว, ดำ, แดง" className="mt-1 h-10 w-full rounded-lg border bg-white px-3 font-normal" />
			</label>
			<div className="flex items-center gap-3">
				<div className="grid h-20 w-28 shrink-0 place-items-center overflow-hidden rounded-lg border bg-white">
					{/* eslint-disable-next-line @next/next/no-img-element */}
					{f.image ? <img src={mediaUrl(f.image)} alt="" className="h-full w-full object-contain" /> : <ImageOff className="text-slate-300" />}
				</div>
				<div className="space-y-1 text-sm">
					<p className="font-semibold">รูปรถ</p>
					<PickImage token={token} onUrl={(u) => setF((x) => ({ ...x, image: u }))} label="อัปโหลดรูป" />
				</div>
			</div>
			<div className="flex gap-2">
				<Button onClick={submit} disabled={busy} className="bg-orange-500 font-bold text-white hover:bg-orange-600">{busy && <Loader2 className="mr-1 animate-spin" size={14} />} บันทึกขึ้นเว็บ</Button>
				<Button variant="outline" onClick={onClose}>ยกเลิก</Button>
			</div>
		</div>
	);
}

export default function CatalogSettingsPage() {
	const { data: session } = useSession();
	const token = (session as any)?.user?.accessToken as string | undefined;
	const isAdm = (session as any)?.user?.role === "adm";
	// ✅ พนักงานที่มีสิทธิ์ สินค้า ใส่รูป/รายละเอียดรุ่นได้ (ตั้งค่าเว็บร้าน ยังเป็นของ adm)
	const { loaded: permsLoaded, canAccess } = useEmployeePermissions();
	const canEdit = isAdm || (permsLoaded && canAccess("inventory"));
	const [models, setModels] = useState<Model[] | null>(null);
	const [unlisted, setUnlisted] = useState<Unlisted[]>([]);
	const [link, setLink] = useState("");

	useEffect(() => setLink(`${window.location.origin}/catalog`), []);

	const load = useCallback(async () => {
		if (!token || !canEdit) return;
		const r = await fetch(`${API}/catalog/admin/`, { headers: { Authorization: `Bearer ${token}` } });
		const d = await r.json().catch(() => null);
		setModels(Array.isArray(d?.models) ? d.models : []);
		setUnlisted(Array.isArray(d?.unlisted) ? d.unlisted : []);
	}, [token, canEdit]);
	useEffect(() => { load(); }, [load]);

	const save = (m: Model, color: string) => async (url: string) => {
		const r = await fetch(`${API}/catalog/images/`, {
			method: "POST",
			headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
			body: JSON.stringify({ brand: m.brand, model: m.name, color, image_url: url }),
		});
		const d = await r.json().catch(() => null);
		if (!r.ok) { toast.error(d?.error || "บันทึกไม่สำเร็จ"); return; }
		toast.success(url ? "บันทึกรูปแล้ว" : "ลบรูปแล้ว");
		load();
	};

	const [fetching, setFetching] = useState("");
	const fetchBrand = async (m: Model) => {
		setFetching(m.key);
		try {
			const r = await fetch(`${API}/catalog/brand-fetch/`, {
				method: "POST",
				headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
				body: JSON.stringify({ brand: m.brand, model: m.name, colors: m.colors.map((c) => c.name) }),
			});
			const d = await r.json().catch(() => null);
			if (!r.ok) { toast.error(d?.error || "ดึงรูปไม่สำเร็จ"); return; }
			if (!d?.ok) { toast.error(d?.message || "ไม่เจอรูป", { duration: 8000 }); return; }
			const miss = (d.unmatched || []).length ? ` · สี${d.unmatched.join(", ")} ไม่เจอบนเว็บ ใส่เองได้` : "";
			toast.success(d.done?.length ? `ได้รูปแล้ว: ${d.done.join(", ")}${miss}` : `มีรูปครบอยู่แล้ว${miss}`, { duration: 8000 });
			load();
		} finally { setFetching(""); }
	};

	const missing = (models || []).reduce((n, m) => n + m.missing, 0);
	const [draft, setDraft] = useState<Draft | null | undefined>(undefined); // undefined = ปิดฟอร์ม
	const removeListed = async (m: Model) => {
		if (!confirm(`เอา ${m.brand} ${m.name} ที่เพิ่มเองออกจากเว็บ?${m.count ? " (รถที่มีในสต็อกยังขึ้นเว็บตามปกติ)" : ""}`)) return;
		const r = await fetch(`${API}/catalog/listed-model/`, {
			method: "POST", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
			body: JSON.stringify({ brand: m.brand, model: m.name, delete: true }),
		});
		if (!r.ok) { toast.error("ลบไม่สำเร็จ"); return; }
		toast.success("เอาออกจากเว็บแล้ว"); load();
	};

	return (
		<div id="cat-scroll" className="h-full overflow-y-auto">
			<div className="mx-auto max-w-5xl space-y-6 p-4 sm:p-6">
				<div className="rounded-2xl bg-gradient-to-r from-orange-500 to-orange-600 p-6 text-white shadow-xl">
					<h1 className="text-3xl font-black">แคตตาล็อกหน้าร้าน</h1>
					<p className="mt-1 opacity-90">ลิงก์ให้ลูกค้าดูรถใหม่ที่มีในร้าน รุ่นและสีดึงจากสต็อกให้เอง (เว็บไม่โชว์ราคา)</p>
					<div className="mt-4 flex flex-wrap items-center gap-2">
						<code className="rounded-lg bg-white/15 px-3 py-2 text-sm">{link}</code>
						<Button className="bg-white font-bold text-orange-600 hover:bg-gray-100" onClick={() => { navigator.clipboard?.writeText(link); toast.success("คัดลอกลิงก์แล้ว"); }}>
							<Copy className="mr-1" size={16} /> คัดลอกลิงก์
						</Button>
						<Button asChild variant="outline" className="border-white/30 bg-white/20 font-bold text-white hover:bg-white/30">
							<a href="/catalog" target="_blank" rel="noreferrer"><ExternalLink className="mr-1" size={16} /> เปิดดู</a>
						</Button>
						{isAdm && (
							<Button asChild variant="outline" className="border-white/30 bg-white/20 font-bold text-white hover:bg-white/30">
								<Link href="/inventory/website"><Settings2 className="mr-1" size={16} /> ตั้งค่าเว็บร้าน</Link>
							</Button>
						)}
					</div>
				</div>

				{!canEdit ? (
					<p className="rounded-xl bg-white p-6 text-slate-600">{permsLoaded ? "ต้องมีสิทธิ์ สินค้า ถึงจะใส่รูปรถได้ (ให้ adm เปิดสิทธิ์ที่หน้าพนักงาน)" : "กำลังโหลด..."}</p>
				) : models === null ? (
					<div className="grid place-items-center p-10 text-slate-400"><Loader2 className="animate-spin" /></div>
				) : (
					<>
						{draft === undefined ? (
							<button type="button" onClick={() => setDraft(null)} className="flex w-full items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-orange-300 bg-orange-50 p-4 font-bold text-orange-700 hover:bg-orange-100">
								<Plus size={18} /> เพิ่มรุ่น (ชื่อรุ่น รหัสรุ่น สี รูป)
							</button>
						) : (
							<AddModel token={token!} draft={draft} onClose={() => setDraft(undefined)} onSaved={load} />
						)}
						{/* ✅ โน้ต: มีในสต็อกแต่ยังไม่ได้ลงเว็บ */}
						{unlisted.length > 0 && (
							<div className="rounded-2xl bg-red-50 p-4 ring-1 ring-red-200">
								<p className="font-bold text-red-800">มีในสต็อก แต่ยังไม่ได้ลงเว็บ {unlisted.length} รุ่น</p>
								<p className="text-sm text-red-800/80">รุ่นพวกนี้ลูกค้ายังไม่เห็นบนเว็บ กด <b>ลงรุ่นนี้</b> แล้วใส่รูป</p>
								<ul className="mt-3 divide-y divide-red-100 rounded-xl bg-white">
									{unlisted.map((u) => (
										<li key={u.brand + u.name} className="flex flex-wrap items-center gap-2 px-3 py-2 text-sm">
											<span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] font-bold text-white">{u.brand}</span>
											<b>{u.name}</b>
											<span className="text-slate-500">{u.codes.join(", ")} · {u.colors.join(", ")} · {u.count} คัน</span>
											<Button size="sm" className="ml-auto bg-orange-500 text-white hover:bg-orange-600"
												onClick={() => { setDraft({ brand: u.brand, name: u.name, codes: u.codes.join(", "), colors: u.colors.join(", "), image: "" }); document.getElementById("cat-scroll")?.scrollTo({ top: 0, behavior: "smooth" }); }}>
												<Plus className="mr-1" size={14} /> ลงรุ่นนี้
											</Button>
										</li>
									))}
								</ul>
							</div>
						)}
						{models.length === 0 && <p className="rounded-xl bg-white p-6 text-slate-600">ยังไม่ได้ลงรุ่นไหนบนเว็บ เว็บร้านจะยังไม่มีรถให้ลูกค้าดู</p>}
						<p className="text-sm text-slate-600">
							รูปแต่ละสี ถ้ายังไม่ใส่ จะใช้ <b>รูปกลางของรุ่น</b> แทน {missing > 0 && <span className="font-semibold text-red-600">· ยังขาดรูป {missing} สี</span>}
						</p>
						{models.map((m) => (
							<div key={m.key} className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
								<div className="flex flex-wrap items-baseline gap-2">
									<span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] font-bold text-white">{m.brand}</span>
									<h2 className="text-lg font-bold text-slate-900">{m.name}</h2>
									{m.count > 0
										? <span className="text-xs text-slate-500">{m.codes.join(" · ")} · มีในสต็อก {m.count} คัน · <b className="text-emerald-700">พร้อมส่ง</b></span>
										: <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-800">สั่งจอง (ไม่มีในสต็อก)</span>}
									{m.listed && <>
										<button type="button" onClick={() => { setDraft({ brand: m.brand, name: m.name, codes: m.codes.join(", "), colors: m.colors.map((c) => c.name).join(", "), image: m.base_image || "", lock: true }); document.getElementById("cat-scroll")?.scrollTo({ top: 0, behavior: "smooth" }); }} className="text-xs text-slate-700 underline">แก้รุ่น</button>
										<button type="button" onClick={() => removeListed(m)} className="text-xs text-red-600 underline">เอาออกจากเว็บ</button>
									</>}
									{m.missing > 0 && <span className="rounded-full bg-red-50 px-2 py-0.5 text-xs text-red-600">ขาดรูป {m.missing} สี</span>}
									<Button asChild size="sm" variant="outline" className="ml-auto">
										<a href={`https://www.google.com/search?tbm=isch&q=${encodeURIComponent(`${m.brand} ${m.name} ${m.colors.map((c) => c.name).join(" ")}`)}`} target="_blank" rel="noreferrer">
											<Search className="mr-1" size={14} /> ค้นรูปใน Google
										</a>
									</Button>
									<Button size="sm" variant="outline" disabled={!!fetching} onClick={() => fetchBrand(m)}>
										{fetching === m.key ? <Loader2 className="mr-1 animate-spin" size={14} /> : <Download className="mr-1" size={14} />} ดึงรูปจากเว็บแบรนด์
									</Button>
								</div>
								<div className="mt-2 divide-y">
									<ImageRow token={token!} label="รูปกลางของรุ่น" value={m.base_image} onSave={save(m, "")} />
									{m.colors.map((c) => (
										<ImageRow token={token!} key={c.name} label={c.count ? `สี${c.name} (${c.count} คัน)` : `สี${c.name} (สั่งจอง)`} swatch={c.swatch} value={c.own_image} fallback={m.base_image} onSave={save(m, c.name)} />
									))}
								</div>
								<InfoEditor m={m} token={token!} onSaved={load} />
							</div>
						))}
					</>
				)}
						</div>
		</div>
	);
}
