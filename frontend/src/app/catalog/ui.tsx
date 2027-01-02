"use client";
// ✅ ชิ้นส่วนที่ใช้ร่วมกันของเว็บร้าน: รูปรถ (มีเงารถแทนถ้ารูปเสีย) / เวทีเปลี่ยนสีแบบแถบเอียงกวาด / ป้ายสีแขวน
import { useEffect, useRef, useState } from "react";
import { mediaUrl } from "@/lib/siteMedia";

/** ready: มีในสต็อก = พร้อมส่ง / false = ต้องสั่งจอง (ไม่ส่งมา = ถือว่าพร้อมส่ง) */
export type CatalogColor = { name: string; swatch: string[]; image: string; ready?: boolean };
export type ModelInfo = { category: string; highlights: string; tagline: string; gallery: string[]; video_url: string; specs?: Record<string, string> };
/** ช่องสเปก (ตรงกับ backend site.SPEC_FIELDS) */
export const SPEC_FIELDS: [string, string][] = [
	["engine_cc", "ขนาดเครื่องยนต์"], ["engine", "แบบเครื่องยนต์"], ["gear", "ระบบเกียร์"],
	["brake", "ระบบเบรก"], ["front_tire", "ล้อ/ยางหน้า"], ["rear_tire", "ล้อ/ยางหลัง"],
	["fuel", "น้ำมันที่ใช้"], ["tank", "ความจุถังน้ำมัน"], ["start", "ระบบสตาร์ท"],
	["seat_height", "ความสูงเบาะ"], ["weight", "น้ำหนักรถ"], ["other", "อื่นๆ"],
];
export const SPEC_HINTS: Record<string, string> = {
	engine_cc: "เช่น 125 ซีซี", engine: "เช่น 4 จังหวะ สูบเดียว หัวฉีด", gear: "เช่น อัตโนมัติ CVT", brake: "เช่น หน้าดิสก์ ABS / หลังดั้ม",
	front_tire: "เช่น 100/80-14", rear_tire: "เช่น 120/70-14", fuel: "เช่น แก๊สโซฮอล์ 91, 95, E20", tank: "เช่น 8.1 ลิตร",
	start: "เช่น สตาร์ทมือ", seat_height: "เช่น 764 มม.", weight: "เช่น 130 กก.", other: "เช่น กุญแจรีโมต",
};
export type CatalogModel = { key: string; slug: string; brand: string; name: string; codes: string[]; image: string; colors: CatalogColor[]; info: ModelInfo; ready?: boolean };
export const isReady = (x?: { ready?: boolean }) => x?.ready !== false;
export type SiteSettings = {
	tagline: string; intro: string; about: string; founded_year: string; hours: string;
	line_url: string; line_id: string; facebook_url: string; tiktok_url: string;
	promos: { image: string; title: string; text: string }[];
	gallery: { image: string; caption: string }[];
};
export type Shop = { name: string; legal_name: string; address: string; phone: string };
export type CatalogData = { shop: Shop; brands: string[]; models: CatalogModel[]; site?: SiteSettings; categories?: [string, string][] };

export const FALLBACK_SHOP: Shop = { name: "นพดลมอเตอร์กรุ้ป", legal_name: "", address: "", phone: "099-376-8889" };

export const swatchBg = (s: string[]) =>
	s.length > 1 ? `linear-gradient(135deg, ${s.map((c, i) => `${c} ${(i / s.length) * 100}% ${((i + 1) / s.length) * 100}%`).join(",")})` : s[0];

export function useStill() {
	const [still, setStill] = useState(false);
	useEffect(() => {
		const m = window.matchMedia("(prefers-reduced-motion: reduce)");
		setStill(m.matches);
		const on = () => setStill(m.matches);
		m.addEventListener("change", on);
		return () => m.removeEventListener("change", on);
	}, []);
	return still;
}

const BIKE_PATH = "M48 86l34-42h38l18 20h34M120 44l-10-16h-18M138 64l-26 22H74M172 86l-24-42h18";

/** รถยังไม่มีรูป: วาดเงารถ + ชื่อยี่ห้อแทน */
export function BikeFallback({ brand, name, small = false }: { brand: string; name: string; small?: boolean }) {
	return (
		<div className="flex h-full w-full flex-col items-center justify-center text-[#1e2432]/30">
			<svg viewBox="0 0 220 120" className="w-[70%]" fill="none" stroke="currentColor" strokeWidth={small ? 6 : 5} strokeLinecap="round" strokeLinejoin="round" aria-hidden>
				<circle cx="48" cy="86" r="26" /><circle cx="172" cy="86" r="26" /><path d={BIKE_PATH} />
			</svg>
			{!small && <><span className="moto mt-2 text-lg">{brand}</span><span className="text-xs">{name}</span></>}
		</div>
	);
}

export function BikeImage({ src, brand, name, className = "", small = false, eager = false }: { src: string; brand: string; name: string; className?: string; small?: boolean; eager?: boolean }) {
	const [bad, setBad] = useState(false);
	const ref = useRef<HTMLImageElement>(null);
	// รูปเสียก่อนหน้าเว็บโหลดเสร็จ (onError ยังไม่ทันผูก) → เช็กซ้ำ จะได้ไม่ขึ้นไอคอนรูปแตก
	useEffect(() => { const el = ref.current; setBad(!!el && el.complete && el.naturalWidth === 0); }, [src]);
	if (!src || bad) return <BikeFallback brand={brand} name={name} small={small} />;
	// eslint-disable-next-line @next/next/no-img-element -- รูปจากเว็บแบรนด์/ระบบ (คนละโดเมน)
	return <img ref={ref} src={mediaUrl(src)} alt={`${brand} ${name}`} referrerPolicy="no-referrer" loading={eager ? "eager" : "lazy"} decoding="async" onError={() => setBad(true)} className={`h-full w-full object-contain ${className}`} />;
}

/** เวที: เปลี่ยนรุ่น/สี = แถบส้มเอียง 5 แถบกวาดผ่าน แล้วรูปใหม่เผยออกมา */
export function Stage({ model, tone, still }: { model: CatalogModel; tone: number; still: boolean }) {
	const want = `${model.key}#${tone}`;
	const [shown, setShown] = useState({ id: want, model, tone });
	const [incoming, setIncoming] = useState<{ id: string; model: CatalogModel; tone: number } | null>(null);
	useEffect(() => {
		if (want === shown.id) return;
		if (still) { setShown({ id: want, model, tone }); return; }
		setIncoming({ id: want, model, tone });
		const t = setTimeout(() => { setShown({ id: want, model, tone }); setIncoming(null); }, 760);
		return () => clearTimeout(t);
		// eslint-disable-next-line react-hooks/exhaustive-deps
	}, [want]);
	const src = (m: CatalogModel, t: number) => m.colors[t]?.image || m.image;
	return (
		<div className="stage-glass relative aspect-[4/3] w-full overflow-hidden rounded-[20px]">
			<span aria-hidden className="absolute inset-x-[22%] bottom-[13%] h-[4%] rounded-[50%] bg-black/35 blur-md" />
			<div key={shown.id} className="absolute bottom-[15%] left-[15%] right-[15%] top-[14%] roll-in">
				<BikeImage eager className="object-bottom" src={src(shown.model, shown.tone)} brand={shown.model.brand} name={shown.model.name} />
			</div>
			{incoming && (
				<>
					<div aria-hidden className="pointer-events-none absolute inset-0 z-20 flex overflow-hidden">
						{[0, 1, 2, 3, 4].map((i) => (
							<span key={i} className="wipe-bar h-full flex-1 bg-[var(--brand)]" style={{ animationDelay: `${i * 45}ms`, opacity: 0.9 - i * 0.12 }} />
						))}
					</div>
					<div className="absolute bottom-[15%] left-[15%] right-[15%] top-[14%] z-30 wipe-in">
						<BikeImage eager className="object-bottom" src={src(incoming.model, incoming.tone)} brand={incoming.model.brand} name={incoming.model.name} />
					</div>
				</>
			)}
		</div>
	);
}

/** ป้ายสีแขวน (กด = เปลี่ยนสีบนเวที) */
export function ColorTags({ model, tone, onPick }: { model: CatalogModel; tone: number; onPick: (i: number) => void }) {
	const col = model.colors[tone];
	return (
		<>
			<p className="mt-5 text-sm font-semibold">สี{col ? `: ${col.name}` : ""}{col && !isReady(col) && <span className="ml-1 font-normal text-amber-700">(สั่งจอง)</span>}</p>
			<div className="mt-2 flex flex-wrap gap-3">
				{model.colors.map((c, i) => (
					<button key={c.name} type="button" onClick={() => onPick(i)} aria-pressed={i === tone} title={c.name}
						className={`tag-swing flex flex-col items-center gap-1 rounded-lg px-1 pb-1 text-[11px] font-semibold ${i === tone ? "text-[var(--asphalt)]" : "text-[var(--muted)]"}`}
						style={{ animationDelay: `${i * 70}ms` }}>
						<span aria-hidden className="h-3 w-px bg-[#1e2432]/40" />
						<span className={`relative block h-9 w-9 rounded-full ring-2 transition ${i === tone ? "scale-110 ring-[var(--brand)]" : "ring-white"} ${isReady(c) ? "" : "opacity-60"}`} style={{ background: swatchBg(c.swatch) }} />
						<span className="max-w-[5.5rem] truncate">{c.name}</span>
						<span className={`rounded px-1 text-[10px] leading-4 ${isReady(c) ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"}`}>{isReady(c) ? "พร้อมส่ง" : "สั่งจอง"}</span>
					</button>
				))}
			</div>
		</>
	);
}

/** ✅ สถานะรุ่น/สีที่เลือก: พร้อมส่ง (มีในสต็อก) / สั่งจอง (ไม่มีในสต็อก) */
export function InStock({ model, color }: { model?: CatalogModel; color?: CatalogColor }) {
	const ready = isReady(model) && isReady(color);
	if (ready) return (
		<p className="mt-4 inline-flex items-center gap-2 rounded-full bg-[var(--asphalt)] px-3 py-1 text-xs font-semibold text-white">
			<span className="h-2 w-2 animate-pulse rounded-full bg-emerald-400" /> มีรถพร้อมส่งในร้าน
		</p>
	);
	return (
		<p className="mt-4 inline-flex items-center gap-2 rounded-full bg-amber-100 px-3 py-1 text-xs font-semibold text-amber-900 ring-1 ring-amber-300">
			<span className="h-2 w-2 rounded-full bg-amber-500" /> {isReady(model) ? "สีนี้ต้องสั่งจอง" : "รุ่นนี้สั่งจองได้"} · โทรถามวันรถเข้า
		</p>
	);
}

/** ป้ายเล็กบนการ์ดรุ่น */
export function StatusTag({ model, className = "" }: { model: CatalogModel; className?: string }) {
	return isReady(model)
		? <span className={`rounded bg-emerald-600 px-2 py-0.5 text-[11px] font-bold text-white ${className}`}>พร้อมส่ง</span>
		: <span className={`rounded bg-amber-400 px-2 py-0.5 text-[11px] font-bold text-[#3b2a00] ${className}`}>สั่งจอง</span>;
}

export function share(title: string) {
	const url = window.location.href;
	if (navigator.share) navigator.share({ title, url }).catch(() => {});
	else navigator.clipboard?.writeText(`${title} ${url}`);
}
