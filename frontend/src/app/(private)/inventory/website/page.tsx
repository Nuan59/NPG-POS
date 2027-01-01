"use client";
// ✅ ตั้งค่าเว็บร้าน (adm): ข้อมูลร้าน เวลาเปิดปิด LINE/เฟซบุ๊ก เรื่องร้าน โปรโมชั่น รูปร้าน - แก้เองได้ ไม่ต้องแก้โค้ด
import { useEffect, useRef, useState } from "react";
import { useSession } from "next-auth/react";
import Link from "next/link";
import { toast } from "sonner";
import { ArrowDown, ArrowUp, ExternalLink, ImagePlus, Loader2, Save, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { mediaUrl, uploadSiteImage } from "@/lib/siteMedia";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type Promo = { image: string; title: string; text: string };
type Photo = { image: string; caption: string };
type Settings = {
	tagline: string; intro: string; about: string; founded_year: string; hours: string;
	line_url: string; line_id: string; facebook_url: string; tiktok_url: string;
	promos: Promo[]; gallery: Photo[];
};

const input = "h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-[15px] text-slate-800 focus:border-orange-400 focus:outline-none focus:ring-2 focus:ring-orange-200";
const area = "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-[15px] text-slate-800 focus:border-orange-400 focus:outline-none focus:ring-2 focus:ring-orange-200";

function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
	return (
		<label className="block">
			<span className="text-sm font-semibold text-slate-800">{label}</span>
			{hint && <span className="ml-2 text-xs text-slate-500">{hint}</span>}
			<div className="mt-1">{children}</div>
		</label>
	);
}

function Card({ title, desc, children }: { title: string; desc?: string; children: React.ReactNode }) {
	return (
		<section className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
			<h2 className="text-lg font-bold text-slate-900">{title}</h2>
			{desc && <p className="mt-0.5 text-sm text-slate-500">{desc}</p>}
			<div className="mt-4 space-y-4">{children}</div>
		</section>
	);
}

/** ปุ่มเลือกรูป → ย่อ → อัปโหลด */
function UploadButton({ token, onDone, label = "เพิ่มรูป", multiple = false }: { token: string; onDone: (urls: string[]) => void; label?: string; multiple?: boolean }) {
	const ref = useRef<HTMLInputElement>(null);
	const [busy, setBusy] = useState(false);
	return (
		<>
			<input ref={ref} type="file" accept="image/*" multiple={multiple} className="hidden" onChange={async (e) => {
				const files = Array.from(e.target.files || []);
				e.target.value = "";
				if (!files.length) return;
				setBusy(true);
				const urls: string[] = [];
				for (const f of files) {
					try { urls.push(await uploadSiteImage(f, token)); } catch (err: any) { toast.error(err?.message || "อัปโหลดไม่สำเร็จ"); }
				}
				setBusy(false);
				if (urls.length) onDone(urls);
			}} />
			<Button type="button" variant="outline" disabled={busy} onClick={() => ref.current?.click()}>
				{busy ? <Loader2 className="mr-1 animate-spin" size={16} /> : <ImagePlus className="mr-1" size={16} />} {busy ? "กำลังอัปโหลด..." : label}
			</Button>
		</>
	);
}

function move<T>(list: T[], i: number, d: number): T[] {
	const j = i + d;
	if (j < 0 || j >= list.length) return list;
	const out = [...list];
	[out[i], out[j]] = [out[j], out[i]];
	return out;
}

export default function WebsiteSettingsPage() {
	const { data: session } = useSession();
	const token = (session as any)?.user?.accessToken as string | undefined;
	const isAdm = (session as any)?.user?.role === "adm";
	const [s, setS] = useState<Settings | null>(null);
	const [saved, setSaved] = useState("");
	const [busy, setBusy] = useState(false);

	useEffect(() => {
		if (!token || !isAdm) return;
		fetch(`${API}/site/settings/`, { headers: { Authorization: `Bearer ${token}` } })
			.then((r) => r.json())
			.then((d) => { setS(d.settings); setSaved(JSON.stringify(d.settings)); })
			.catch(() => toast.error("โหลดข้อมูลไม่สำเร็จ"));
	}, [token, isAdm]);

	const dirty = !!s && JSON.stringify(s) !== saved;
	useEffect(() => {
		const warn = (e: BeforeUnloadEvent) => { if (dirty) e.preventDefault(); };
		window.addEventListener("beforeunload", warn);
		return () => window.removeEventListener("beforeunload", warn);
	}, [dirty]);

	const set = (k: keyof Settings) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setS((p) => (p ? { ...p, [k]: e.target.value } : p));

	const save = async () => {
		if (!s) return;
		for (const [k, v] of [["ลิงก์ LINE", s.line_url], ["เฟซบุ๊ก", s.facebook_url], ["TikTok", s.tiktok_url]] as const) {
			if (v && !v.startsWith("https://")) { toast.error(`${k} ต้องขึ้นต้นด้วย https://`); return; }
		}
		setBusy(true);
		try {
			const r = await fetch(`${API}/site/settings/`, { method: "POST", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" }, body: JSON.stringify(s) });
			const d = await r.json().catch(() => null);
			if (!r.ok) { toast.error(d?.error || "บันทึกไม่สำเร็จ"); return; }
			setS(d.settings); setSaved(JSON.stringify(d.settings));
			toast.success("บันทึกแล้ว เว็บจะอัปเดตภายใน 1 นาที");
		} finally { setBusy(false); }
	};

	if (!isAdm) return <div className="p-6"><p className="rounded-xl bg-white p-6 text-slate-600">ตั้งค่าเว็บร้านได้เฉพาะ adm</p></div>;
	if (!s || !token) return <div className="grid h-full place-items-center text-slate-400"><Loader2 className="animate-spin" /></div>;

	return (
		<div className="h-full overflow-y-auto">
			<div className="mx-auto max-w-4xl space-y-5 p-4 sm:p-6">
				<div className="rounded-2xl bg-gradient-to-r from-slate-800 to-slate-900 p-6 text-white shadow-xl">
					<h1 className="text-3xl font-black">ตั้งค่าเว็บร้าน</h1>
					<p className="mt-1 opacity-80">แก้ข้อความ รูป และช่องทางติดต่อบนเว็บร้านได้เอง ช่องไหนเว้นว่าง หน้าเว็บจะไม่โชว์ส่วนนั้น</p>
					<div className="mt-4 flex flex-wrap gap-2">
						<Button asChild className="bg-orange-500 font-bold text-white hover:bg-orange-600"><a href="/catalog" target="_blank" rel="noreferrer"><ExternalLink className="mr-1" size={16} /> เปิดดูเว็บ</a></Button>
						<Button asChild variant="outline" className="border-white/30 bg-white/10 text-white hover:bg-white/20"><Link href="/inventory/catalog">รูปรถและรายละเอียดรุ่น →</Link></Button>
					</div>
				</div>

				<Card title="หน้าแรก" desc="ข้อความใหญ่ที่ลูกค้าเห็นเป็นอย่างแรก">
					<Field label="คำโปรย" hint="ไม่เกิน 120 ตัวอักษร"><input className={input} value={s.tagline} onChange={set("tagline")} maxLength={120} /></Field>
					<Field label="ข้อความใต้คำโปรย"><textarea className={area} rows={2} value={s.intro} onChange={set("intro")} maxLength={400} /></Field>
				</Card>

				<Card title="ติดต่อร้าน" desc="ใส่ลิงก์เต็ม เช่น https://lin.ee/xxxx หรือ https://www.facebook.com/ชื่อเพจ">
					<div className="grid gap-4 sm:grid-cols-2">
						<Field label="ลิงก์ LINE"><input className={input} value={s.line_url} onChange={set("line_url")} placeholder="https://lin.ee/..." /></Field>
						<Field label="LINE ID" hint="เช่น @npgmotor"><input className={input} value={s.line_id} onChange={set("line_id")} maxLength={60} /></Field>
						<Field label="เพจเฟซบุ๊ก"><input className={input} value={s.facebook_url} onChange={set("facebook_url")} placeholder="https://www.facebook.com/..." /></Field>
						<Field label="TikTok"><input className={input} value={s.tiktok_url} onChange={set("tiktok_url")} placeholder="https://www.tiktok.com/@..." /></Field>
					</div>
					<Field label="เวลาเปิดปิด" hint="บรรทัดละวัน เช่น จันทร์-เสาร์ 08:00-17:30"><textarea className={area} rows={3} value={s.hours} onChange={set("hours")} maxLength={400} /></Field>
				</Card>

				<Card title="เกี่ยวกับร้าน">
					<Field label="ปีที่เปิดร้าน (ค.ศ.)" hint="เช่น 2005 - เว็บจะคำนวณว่าเปิดมากี่ปี">
						<input className={`${input} max-w-[10rem]`} inputMode="numeric" value={s.founded_year} onChange={set("founded_year")} maxLength={4} />
					</Field>
					<Field label="เรื่องของร้าน" hint="เล่าสั้นๆ ร้านเริ่มยังไง ดูแลลูกค้ายังไง"><textarea className={area} rows={5} value={s.about} onChange={set("about")} maxLength={3000} /></Field>
				</Card>

				<Card title="โปรโมชั่น" desc="ป้ายสไลด์บนหน้าแรก (สูงสุด 8 ป้าย) รูปแนวนอนดีที่สุด - ไม่ต้องใส่ราคา">
					{s.promos.map((p, i) => (
						<div key={i} className="flex gap-3 rounded-xl border border-slate-200 p-3">
							{/* eslint-disable-next-line @next/next/no-img-element */}
							<img src={mediaUrl(p.image)} alt="" className="h-20 w-32 shrink-0 rounded-lg bg-slate-100 object-cover" />
							<div className="min-w-0 flex-1 space-y-2">
								<input className={input} placeholder="หัวข้อ เช่น ดาวน์เริ่มต้นสบายๆ" value={p.title} maxLength={80}
									onChange={(e) => setS({ ...s, promos: s.promos.map((x, j) => (j === i ? { ...x, title: e.target.value } : x)) })} />
								<input className={input} placeholder="รายละเอียดสั้นๆ (ไม่ใส่ก็ได้)" value={p.text} maxLength={200}
									onChange={(e) => setS({ ...s, promos: s.promos.map((x, j) => (j === i ? { ...x, text: e.target.value } : x)) })} />
							</div>
							<div className="flex flex-col gap-1">
								<Button size="icon" variant="ghost" aria-label="เลื่อนขึ้น" onClick={() => setS({ ...s, promos: move(s.promos, i, -1) })}><ArrowUp size={16} /></Button>
								<Button size="icon" variant="ghost" aria-label="เลื่อนลง" onClick={() => setS({ ...s, promos: move(s.promos, i, 1) })}><ArrowDown size={16} /></Button>
								<Button size="icon" variant="ghost" aria-label="ลบ" className="text-red-600" onClick={() => setS({ ...s, promos: s.promos.filter((_, j) => j !== i) })}><Trash2 size={16} /></Button>
							</div>
						</div>
					))}
					{s.promos.length < 8 && <UploadButton token={token} label="เพิ่มป้ายโปรโมชั่น" onDone={(urls) => setS((p) => p && { ...p, promos: [...p.promos, ...urls.map((image) => ({ image, title: "", text: "" }))].slice(0, 8) })} />}
				</Card>

				<Card title="รูปร้าน" desc="รูปหน้าร้าน โชว์รูม ศูนย์ซ่อม ทีมงาน (สูงสุด 24 รูป) เลือกหลายรูปพร้อมกันได้">
					<div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
						{s.gallery.map((p, i) => (
							<div key={i} className="overflow-hidden rounded-xl border border-slate-200">
								{/* eslint-disable-next-line @next/next/no-img-element */}
								<img src={mediaUrl(p.image)} alt="" className="aspect-[4/3] w-full bg-slate-100 object-cover" />
								<div className="space-y-1 p-2">
									<input className="h-9 w-full rounded-md border border-slate-300 px-2 text-sm" placeholder="คำบรรยาย" value={p.caption} maxLength={80}
										onChange={(e) => setS({ ...s, gallery: s.gallery.map((x, j) => (j === i ? { ...x, caption: e.target.value } : x)) })} />
									<div className="flex justify-between">
										<Button size="icon" variant="ghost" aria-label="เลื่อนซ้าย" onClick={() => setS({ ...s, gallery: move(s.gallery, i, -1) })}><ArrowUp className="-rotate-90" size={15} /></Button>
										<Button size="icon" variant="ghost" aria-label="ลบ" className="text-red-600" onClick={() => setS({ ...s, gallery: s.gallery.filter((_, j) => j !== i) })}><Trash2 size={15} /></Button>
										<Button size="icon" variant="ghost" aria-label="เลื่อนขวา" onClick={() => setS({ ...s, gallery: move(s.gallery, i, 1) })}><ArrowUp className="rotate-90" size={15} /></Button>
									</div>
								</div>
							</div>
						))}
					</div>
					{s.gallery.length < 24 && <UploadButton token={token} multiple label="เพิ่มรูปร้าน" onDone={(urls) => setS((p) => p && { ...p, gallery: [...p.gallery, ...urls.map((image) => ({ image, caption: "" }))].slice(0, 24) })} />}
				</Card>

				{/* ปุ่มบันทึกติดล่าง (อยู่ในกรอบหน้านี้ ไม่ทับแถบรายการสั่งซื้อ) */}
				<div className="sticky bottom-3 z-30 rounded-xl bg-white/95 p-3 shadow-lg ring-1 ring-slate-200 backdrop-blur">
				<div className="flex items-center gap-3">
					<span className="text-sm text-slate-600">{dirty ? "มีการแก้ไขที่ยังไม่บันทึก" : "บันทึกครบแล้ว"}</span>
					<Button className="ml-auto h-11 bg-orange-500 px-6 text-base font-bold hover:bg-orange-600" disabled={!dirty || busy} onClick={save}>
						{busy ? <Loader2 className="mr-1 animate-spin" size={18} /> : <Save className="mr-1" size={18} />} บันทึก
					</Button>
				</div>
				</div>
			</div>
		</div>
	);
}
