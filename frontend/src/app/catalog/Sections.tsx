// ✅ ส่วนอื่นของเว็บร้าน: บริการ / ขั้นตอนออกรถ / ติดต่อร้าน (ไม่มีราคา)
import type { CatalogData } from "./Catalog";

export const tel = (p: string) => `tel:${p.replace(/[^0-9+]/g, "")}`;
export const NAV: [string, string][] = [["new", "รถใหม่"], ["services", "บริการ"], ["steps", "ขั้นตอนออกรถ"], ["contact", "ติดต่อร้าน"]];

export function PhoneIcon({ className = "h-4 w-4" }: { className?: string }) {
	return (
		<svg aria-hidden viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2.2">
			<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2" />
		</svg>
	);
}

/** บริการที่ร้านทำจริง (ตรงกับเมนูในระบบ POS: ขาย ไฟแนนซ์ ทะเบียน ภาษี/พ.ร.บ. ซ่อม อะไหล่) */
const SERVICES: { t: string; d: string; icon: string }[] = [
	{ t: "รถใหม่ป้ายแดง", d: "Honda, Yamaha และยี่ห้ออื่นในร้าน เลือกรุ่นเลือกสีได้เลย", icon: "M5 17a3 3 0 1 0 6 0 3 3 0 1 0-6 0M15 17a3 3 0 1 0 6 0 3 3 0 1 0-6 0M8 17l3-7h5l2 4M12 7h3" },
	{ t: "ผ่อนกับไฟแนนซ์", d: "มีไฟแนนซ์หลายเจ้า ร้านช่วยเตรียมและยื่นเอกสารให้", icon: "M3 7h18v10H3zM3 11h18M7 15h3" },
	{ t: "ทะเบียน · ภาษี · พ.ร.บ.", d: "จดทะเบียน ต่อภาษี ทำ พ.ร.บ. จบที่ร้านเดียว", icon: "M6 3h9l4 4v14H6zM14 3v5h5M9 13h7M9 17h5" },
	{ t: "ศูนย์ซ่อม", d: "เช็กระยะ เปลี่ยนน้ำมันเครื่อง ซ่อมทั่วไป โดยช่างของร้าน", icon: "M14 6a4 4 0 0 0-5 5l-6 6 2 2 6-6a4 4 0 0 0 5-5l-2 2-2-2z" },
	{ t: "อะไหล่ · ของแต่ง", d: "อะไหล่และของแต่งหลายรุ่น โทรเช็กของได้", icon: "M12 8a4 4 0 1 0 0 8 4 4 0 1 0 0-8M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2" },
];

export function Services() {
	return (
		<section id="services" className="scroll-mt-28 bg-white py-16">
			<div className="mx-auto max-w-6xl px-4">
				<p className="kicker text-[var(--brand-strong)]">ครบจบในร้านเดียว</p>
				<h2 className="cat-accent moto mt-1 text-3xl">บริการของร้าน</h2>
				<div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
					{SERVICES.map((x) => (
						<div key={x.t} className="reveal group relative flex gap-4 overflow-hidden rounded-2xl bg-[var(--paper)] p-4 ring-1 sm:block sm:p-5 ring-[var(--line)] transition hover:-translate-y-1 hover:shadow-lg">
							<span aria-hidden className="absolute -right-6 -top-6 h-20 w-20 -skew-x-12 rounded-xl bg-[#f26b1d]/10 transition-transform duration-500 group-hover:scale-150" />
							<span className="relative grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-[var(--asphalt)] text-white transition-transform duration-300 group-hover:-rotate-6">
								<svg aria-hidden viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={x.icon} /></svg>
							</span>
							<span className="relative block">
								<span className="moto block text-lg leading-tight sm:mt-4">{x.t}</span>
								<span className="mt-1 block text-sm text-[var(--muted)]">{x.d}</span>
							</span>
						</div>
					))}
				</div>
			</div>
		</section>
	);
}

export function Steps({ phone }: { phone: string }) {
	const steps = [
		["เลือกรุ่นและสี", "ดูรถที่มีในร้านจากหน้านี้ กดแชร์ส่งให้คนที่บ้านดูก็ได้"],
		["โทรหรือแวะมาที่ร้าน", `โทร ${phone} ถามราคา โปรโมชั่น และนัดดูรถคันจริง`],
		["เลือกวิธีจ่าย", "เงินสด หรือผ่อนกับไฟแนนซ์ ร้านช่วยเตรียมเอกสาร"],
		["รับรถกลับบ้าน", "ร้านดำเนินเรื่องทะเบียนให้ ขี่กลับบ้านได้เลย"],
	];
	return (
		<section id="steps" className="cat-glow scroll-mt-28 overflow-hidden py-16 text-white">
			<div className="mx-auto max-w-6xl px-4">
				<p className="kicker text-[var(--brand-soft)]">ง่ายๆ 4 ขั้น</p>
				<h2 className="cat-accent moto mt-1 text-3xl">ขั้นตอนออกรถ</h2>
				<ol className="relative mt-10 grid gap-8 md:grid-cols-4 md:gap-6">
					<span aria-hidden className="road-line absolute left-6 right-6 top-6 hidden h-1 md:block" />
					{steps.map(([t, d], i) => (
						<li key={t} className="reveal relative">
							<span className="moto relative grid h-12 w-12 -skew-x-12 place-items-center rounded-lg bg-[var(--brand)] text-2xl shadow-lg">{i + 1}</span>
							<p className="moto mt-4 text-xl">{t}</p>
							<p className="mt-1 text-sm text-white/70">{d}</p>
						</li>
					))}
				</ol>
			</div>
		</section>
	);
}

export function Contact({ shop }: { shop: CatalogData["shop"] }) {
	const q = encodeURIComponent(`${shop.legal_name || shop.name} ${shop.address}`);
	return (
		<section id="contact" className="scroll-mt-28 bg-[var(--paper)] py-16">
			<div className="mx-auto grid max-w-6xl gap-6 px-4 md:grid-cols-[1fr_1.3fr]">
				<div className="reveal">
					<p className="kicker text-[var(--brand-strong)]">แวะมาดูรถคันจริงได้</p>
					<h2 className="cat-accent moto mt-1 text-3xl">ติดต่อร้าน</h2>
					<p className="moto mt-6 text-2xl">{shop.name}</p>
					{shop.address && <p className="mt-2 text-[15px] text-[var(--muted)]">{shop.address}</p>}
					<div className="mt-6 flex flex-wrap gap-2">
						<a href={tel(shop.phone)} className="inline-flex min-h-12 items-center gap-2 rounded-lg bg-[var(--brand)] px-5 text-lg font-semibold text-white hover:bg-[var(--brand-strong)]">
							<PhoneIcon className="h-5 w-5" /> {shop.phone}
						</a>
						<a href={`https://www.google.com/maps/search/?api=1&query=${q}`} target="_blank" rel="noreferrer"
							className="inline-flex min-h-12 items-center rounded-lg border border-[#1e2432]/25 bg-white px-5 font-semibold hover:bg-[var(--kerb)]">นำทางด้วย Google Maps</a>
					</div>
				</div>
				<div className="reveal overflow-hidden rounded-[24px] bg-white ring-1 ring-[var(--line)]">
					<iframe title="แผนที่ร้าน" src={`https://maps.google.com/maps?q=${q}&z=15&output=embed`} loading="lazy" referrerPolicy="no-referrer-when-downgrade"
						className="h-[320px] w-full border-0 md:h-full md:min-h-[340px]" />
				</div>
			</div>
		</section>
	);
}
