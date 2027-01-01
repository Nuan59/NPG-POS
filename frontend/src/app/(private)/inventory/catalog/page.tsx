"use client";
// ✅ ตั้งค่าแคตตาล็อกหน้าร้าน: คัดลอกลิงก์ให้ลูกค้า + ใส่รูปแต่ละรุ่น/สี (adm)
import { useCallback, useEffect, useState } from "react";
import { useSession } from "next-auth/react";
import { toast } from "sonner";
import { Copy, ExternalLink, ImageOff, Check, Loader2, Download, Search } from "lucide-react";
import { Button } from "@/components/ui/button";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type Color = { name: string; swatch: string[]; image: string; own_image: string; count: number; price: number | null };
type Model = { key: string; brand: string; name: string; codes: string[]; count: number; base_image: string; missing: number; colors: Color[] };

const swatchBg = (s: string[]) => (s.length > 1 ? `linear-gradient(135deg, ${s[0]} 50%, ${s[1]} 50%)` : s[0]);

function ImageRow({ label, swatch, value, fallback, onSave }: {
	label: string; swatch?: string[]; value: string; fallback?: string; onSave: (url: string) => Promise<void>;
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
					<img src={shown} alt="" referrerPolicy="no-referrer" className={`h-full w-full object-contain ${!url ? "opacity-40" : ""}`} />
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
					<Button size="sm" disabled={busy || url === value} onClick={async () => { setBusy(true); await onSave(url.trim()); setBusy(false); }}>
						{busy ? <Loader2 className="animate-spin" size={14} /> : <Check size={14} />} บันทึก
					</Button>
				</div>
			</div>
		</div>
	);
}

export default function CatalogSettingsPage() {
	const { data: session } = useSession();
	const token = (session as any)?.user?.accessToken as string | undefined;
	const isAdm = (session as any)?.user?.role === "adm";
	const [models, setModels] = useState<Model[] | null>(null);
	const [link, setLink] = useState("");

	useEffect(() => setLink(`${window.location.origin}/catalog`), []);

	const load = useCallback(async () => {
		if (!token || !isAdm) return;
		const r = await fetch(`${API}/catalog/admin/`, { headers: { Authorization: `Bearer ${token}` } });
		const d = await r.json().catch(() => null);
		setModels(Array.isArray(d?.models) ? d.models : []);
	}, [token, isAdm]);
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

	return (
		<div className="h-full overflow-y-auto">
			<div className="mx-auto max-w-5xl space-y-6 p-4 sm:p-6">
				<div className="rounded-2xl bg-gradient-to-r from-orange-500 to-orange-600 p-6 text-white shadow-xl">
					<h1 className="text-3xl font-black">แคตตาล็อกหน้าร้าน</h1>
					<p className="mt-1 opacity-90">ลิงก์ให้ลูกค้าดูรถใหม่ที่มีในร้าน ข้อมูลรุ่น สี และราคาขาย ดึงจากสต็อกให้เอง</p>
					<div className="mt-4 flex flex-wrap items-center gap-2">
						<code className="rounded-lg bg-white/15 px-3 py-2 text-sm">{link}</code>
						<Button className="bg-white font-bold text-orange-600 hover:bg-gray-100" onClick={() => { navigator.clipboard?.writeText(link); toast.success("คัดลอกลิงก์แล้ว"); }}>
							<Copy className="mr-1" size={16} /> คัดลอกลิงก์
						</Button>
						<Button asChild variant="outline" className="border-white/30 bg-white/20 font-bold text-white hover:bg-white/30">
							<a href="/catalog" target="_blank" rel="noreferrer"><ExternalLink className="mr-1" size={16} /> เปิดดู</a>
						</Button>
					</div>
				</div>

				{!isAdm ? (
					<p className="rounded-xl bg-white p-6 text-slate-600">ใส่รูปรถในแคตตาล็อกได้เฉพาะ adm</p>
				) : models === null ? (
					<div className="grid place-items-center p-10 text-slate-400"><Loader2 className="animate-spin" /></div>
				) : models.length === 0 ? (
					<p className="rounded-xl bg-white p-6 text-slate-600">ยังไม่มีรถใหม่ในสต็อก</p>
				) : (
					<>
						<p className="text-sm text-slate-600">
							รูปแต่ละสี ถ้ายังไม่ใส่ จะใช้ <b>รูปกลางของรุ่น</b> แทน {missing > 0 && <span className="font-semibold text-red-600">· ยังขาดรูป {missing} สี</span>}
						</p>
						{models.map((m) => (
							<div key={m.key} className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
								<div className="flex flex-wrap items-baseline gap-2">
									<span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] font-bold text-white">{m.brand}</span>
									<h2 className="text-lg font-bold text-slate-900">{m.name}</h2>
									<span className="text-xs text-slate-500">{m.codes.join(" · ")} · มีในสต็อก {m.count} คัน</span>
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
									<ImageRow label="รูปกลางของรุ่น" value={m.base_image} onSave={save(m, "")} />
									{m.colors.map((c) => (
										<ImageRow key={c.name} label={`สี${c.name} (${c.count} คัน)`} swatch={c.swatch} value={c.own_image} fallback={m.base_image} onSave={save(m, c.name)} />
									))}
								</div>
							</div>
						))}
					</>
				)}
			</div>
		</div>
	);
}
