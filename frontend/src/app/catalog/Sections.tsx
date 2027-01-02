// ✅ ส่วนของเว็บร้านที่ใช้ทุกหน้า: หัวเว็บ / ท้ายเว็บ / ปุ่มติดต่อลอย / บริการ / ขั้นตอนออกรถ / เกี่ยวกับร้าน / ติดต่อร้าน (ไม่มีราคา)
import type { CSSProperties } from "react";
import type { Shop, SiteSettings } from "./ui";
import { mediaUrl } from "@/lib/siteMedia";

export const tel = (p: string) => `tel:${p.replace(/[^0-9+]/g, "")}`;

export function PhoneIcon({ className = "h-4 w-4" }: { className?: string }) {
	return (
		<svg aria-hidden viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2.2">
			<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2" />
		</svg>
	);
}

export function LineIcon({ className = "h-4 w-4" }: { className?: string }) {
	return (
		<svg aria-hidden viewBox="0 0 24 24" className={className} fill="currentColor">
			<path d="M12 3C6.5 3 2 6.6 2 11c0 3.9 3.5 7.2 8.3 7.9.3.1.8.2.9.5.1.3.1.7 0 1l-.1.9c0 .3-.2 1 .9.6 1.1-.5 6-3.5 8.2-6 1.5-1.6 2.2-3.3 2.2-4.9C22.4 6.6 17.5 3 12 3zM8.1 13.4H6.2c-.3 0-.5-.2-.5-.5V9.1c0-.3.2-.5.5-.5s.5.2.5.5v3.3h1.4c.3 0 .5.2.5.5s-.2.5-.5.5zm2-.5c0 .3-.2.5-.5.5s-.5-.2-.5-.5V9.1c0-.3.2-.5.5-.5s.5.2.5.5v3.8zm4.6 0c0 .2-.1.4-.3.5h-.2c-.2 0-.3-.1-.4-.2L11.9 10.6v2.3c0 .3-.2.5-.5.5s-.5-.2-.5-.5V9.1c0-.2.1-.4.3-.5h.2c.2 0 .3.1.4.2l1.9 2.6V9.1c0-.3.2-.5.5-.5s.5.2.5.5v3.8zm3.1-2.4c.3 0 .5.2.5.5s-.2.5-.5.5h-1.4v.9h1.4c.3 0 .5.2.5.5s-.2.5-.5.5h-1.9c-.3 0-.5-.2-.5-.5V9.1c0-.3.2-.5.5-.5h1.9c.3 0 .5.2.5.5s-.2.5-.5.5h-1.4v.9h1.4z" />
		</svg>
	);
}

const NAV: [string, string][] = [["new", "รถใหม่"], ["services", "บริการ"], ["steps", "ขั้นตอนออกรถ"], ["about", "เกี่ยวกับร้าน"], ["contact", "ติดต่อร้าน"]];

/** หัวเว็บ: home = อยู่หน้าแรก (ลิงก์เป็น #section) / หน้าอื่นลิงก์กลับ /catalog#section */
export function SiteHeader({ shop, site, home = true }: { shop: Shop; site?: SiteSettings; home?: boolean }) {
	const href = (id: string) => (home ? `#${id}` : `/catalog#${id}`);
	const nav = NAV.filter(([id]) => id !== "about" || !!(site?.about || site?.gallery?.length));
	return (
		<header className="sticky top-0 z-40 border-b border-white/10 bg-[#1e2432]/95 text-white backdrop-blur">
			<div className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-2.5">
				<a href="/catalog" className="flex items-center gap-3 rounded focus-visible:outline focus-visible:outline-2 focus-visible:outline-[var(--brand)]">
					{/* eslint-disable-next-line @next/next/no-img-element */}
					<img src="/logo.png" alt={shop.name} className="h-9 w-auto rounded bg-white px-1.5 py-0.5" />
					<span className="moto hidden text-lg lg:block">{shop.name}</span>
				</a>
				<nav aria-label="เมนูเว็บ" className="ml-auto hidden items-center gap-1 text-sm font-semibold md:flex">
					{nav.map(([id, label]) => <a key={id} href={href(id)} className="rounded-full px-3 py-2 text-white/80 hover:bg-white/10 hover:text-white">{label}</a>)}
				</nav>
				{site?.line_url && (
					<a href={site.line_url} target="_blank" rel="noreferrer" aria-label="แชทกับร้านทาง LINE" className="ml-auto inline-flex min-h-10 items-center gap-2 rounded-full bg-[#06c755] px-3 text-sm font-semibold text-white md:ml-2">
						<LineIcon className="h-5 w-5" /><span className="hidden sm:inline">LINE</span>
					</a>
				)}
				<a href={tel(shop.phone)} className={`${site?.line_url ? "" : "ml-auto md:ml-2"} inline-flex min-h-10 items-center gap-2 rounded-full bg-[var(--brand)] px-4 text-sm font-semibold text-white shadow hover:bg-[var(--brand-strong)]`}>
					<PhoneIcon />
					<span className="hidden sm:inline">{shop.phone}</span><span className="sm:hidden">โทร</span>
				</a>
			</div>
			<nav aria-label="เมนูเว็บ" className="flex gap-1 overflow-x-auto px-3 pb-2 text-[13px] font-semibold [scrollbar-width:none] md:hidden">
				{nav.map(([id, label]) => <a key={id} href={href(id)} className="shrink-0 rounded-full bg-white/10 px-3 py-1.5 text-white/85">{label}</a>)}
			</nav>
			<div className="cat-stripe" />
		</header>
	);
}

/** บริการที่ร้านทำจริง (ตรงกับเมนูในระบบ POS: ขาย ไฟแนนซ์ ทะเบียน ภาษี/พ.ร.บ. ซ่อม อะไหล่) */
const SERVICES: { t: string; d: string; icon: string }[] = [
	{ t: "รถใหม่ป้ายแดง", d: "Honda, Yamaha และยี่ห้ออื่นในร้าน เลือกรุ่นเลือกสีได้เลย", icon: "M5 17a3 3 0 1 0 6 0 3 3 0 1 0-6 0M15 17a3 3 0 1 0 6 0 3 3 0 1 0-6 0M8 17l3-7h5l2 4M12 7h3" },
	{ t: "ผ่อนกับไฟแนนซ์", d: "มีไฟแนนซ์หลายเจ้า ร้านช่วยเตรียมและยื่นเอกสารให้", icon: "M3 7h18v10H3zM3 11h18M7 15h3" },
	{ t: "ทะเบียน ภาษี พ.ร.บ.", d: "จดทะเบียน ต่อภาษี ทำ พ.ร.บ. จบที่ร้านเดียว", icon: "M6 3h9l4 4v14H6zM14 3v5h5M9 13h7M9 17h5" },
	{ t: "ศูนย์ซ่อม", d: "เช็กระยะ เปลี่ยนน้ำมันเครื่อง ซ่อมทั่วไป โดยช่างของร้าน", icon: "M14 6a4 4 0 0 0-5 5l-6 6 2 2 6-6a4 4 0 0 0 5-5l-2 2-2-2z" },
	{ t: "อะไหล่และของแต่ง", d: "อะไหล่และของแต่งหลายรุ่น โทรเช็กของได้", icon: "M12 8a4 4 0 1 0 0 8 4 4 0 1 0 0-8M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2" },
];

export function Services() {
	return (
		<section id="services" className="scroll-mt-28 bg-white py-16">
			<div className="mx-auto max-w-6xl px-4">
				<h2 data-slide="" className="cat-accent moto text-3xl">บริการของร้าน</h2>
				<p data-slide="" style={{ "--i": 1 } as CSSProperties} className="mt-2 max-w-xl text-[15px] text-[var(--muted)]">ซื้อรถ ทำเรื่องไฟแนนซ์ ทะเบียน ไปจนถึงเช็กระยะ ทำได้ที่ร้านเดียว</p>
				<ul className="mt-8 grid gap-x-8 gap-y-6 sm:grid-cols-2 lg:grid-cols-3">
					{SERVICES.map((x, i) => (
						<li key={x.t} data-slide={i % 2 ? "right" : ""} style={{ "--i": i % 3 } as CSSProperties} className="flex gap-4">
							<span className="grid h-12 w-12 shrink-0 -skew-x-6 place-items-center rounded-xl bg-[var(--asphalt)] text-white">
								<svg aria-hidden viewBox="0 0 24 24" className="h-6 w-6 skew-x-6" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={x.icon} /></svg>
							</span>
							<span>
								<span className="moto block text-lg leading-tight">{x.t}</span>
								<span className="mt-1 block text-sm text-[var(--muted)]">{x.d}</span>
							</span>
						</li>
					))}
				</ul>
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
				<h2 data-slide="" className="cat-accent moto text-3xl">ขั้นตอนออกรถ</h2>
				<ol className="relative mt-10 grid gap-8 md:grid-cols-4 md:gap-6">
					<span aria-hidden data-slide="" className="road-line absolute left-6 right-6 top-6 hidden h-1 md:block" />
					{steps.map(([t, d], i) => (
						<li key={t} data-slide="" style={{ "--i": i + 1 } as CSSProperties} className="relative">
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

/** เกี่ยวกับร้าน: โชว์เฉพาะเมื่อ adm ใส่เรื่องร้าน/รูปร้านแล้ว */
export function About({ shop, site }: { shop: Shop; site?: SiteSettings }) {
	if (!site || (!site.about && !site.gallery.length)) return null;
	const years = site.founded_year ? new Date().getFullYear() - Number(site.founded_year) : 0;
	const pics = site.gallery.slice(0, 7);
	return (
		<section id="about" className="scroll-mt-28 bg-white py-16">
			<div className="mx-auto grid max-w-6xl gap-10 px-4 lg:grid-cols-[1fr_1.2fr]">
				<div>
					<h2 data-slide="" className="cat-accent moto text-3xl">เกี่ยวกับร้าน</h2>
					{years > 0 && (
						<p data-slide="" style={{ "--i": 1 } as CSSProperties} className="mt-6 flex items-baseline gap-3">
							<span className="moto text-7xl leading-none text-[var(--brand)]">{years}</span>
							<span className="text-lg font-semibold">ปี ที่{shop.name}ดูแลลูกค้า<br /><span className="text-sm font-normal text-[var(--muted)]">เปิดร้านตั้งแต่ปี {Number(site.founded_year) + 543}</span></span>
						</p>
					)}
					{site.about && <div data-slide="" style={{ "--i": 2 } as CSSProperties} className="mt-6 max-w-prose space-y-3 whitespace-pre-line text-[15px] leading-7 text-[#3b4250]">{site.about}</div>}
				</div>
				{!!pics.length && (
					<ul className="grid auto-rows-[120px] grid-cols-3 gap-2 sm:auto-rows-[150px]">
						{pics.map((p, i) => (
							<li key={p.image + i} data-slide="right" style={{ "--i": i } as CSSProperties} className={`group relative overflow-hidden rounded-xl bg-[var(--kerb)] ${i === 0 ? "col-span-2 row-span-2" : ""}`}>
								{/* eslint-disable-next-line @next/next/no-img-element */}
								<img src={mediaUrl(p.image)} alt={p.caption || shop.name} loading="lazy" className="h-full w-full object-cover transition-transform duration-700 group-hover:scale-105" />
								{p.caption && <span className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/70 to-transparent p-2 pt-6 text-xs font-semibold text-white">{p.caption}</span>}
							</li>
						))}
					</ul>
				)}
			</div>
		</section>
	);
}

export function Contact({ shop, site }: { shop: Shop; site?: SiteSettings }) {
	const q = encodeURIComponent(`${shop.legal_name || shop.name} ${shop.address}`);
	const hours = (site?.hours || "").split("\n").map((s) => s.trim()).filter(Boolean);
	return (
		<section id="contact" className="scroll-mt-28 bg-[var(--paper)] py-16">
			<div className="mx-auto grid max-w-6xl gap-8 px-4 md:grid-cols-[1fr_1.3fr]">
				<div>
					<h2 data-slide="" className="cat-accent moto text-3xl">ติดต่อร้าน</h2>
					<div data-slide="" style={{ "--i": 1 } as CSSProperties}>
					<p className="moto mt-6 text-2xl">{shop.name}</p>
					{shop.address && <p className="mt-2 max-w-sm text-[15px] text-[var(--muted)]">{shop.address}</p>}
					{!!hours.length && (
						<div className="mt-5">
							<p className="text-sm font-semibold">เวลาเปิดร้าน</p>
							<ul className="mt-1 space-y-0.5 text-[15px] text-[#3b4250]">{hours.map((h) => <li key={h}>{h}</li>)}</ul>
						</div>
					)}
					<div className="mt-6 flex flex-wrap gap-2">
						<a href={tel(shop.phone)} className="inline-flex min-h-12 items-center gap-2 rounded-lg bg-[var(--brand)] px-5 text-lg font-semibold text-white hover:bg-[var(--brand-strong)]">
							<PhoneIcon className="h-5 w-5" /> {shop.phone}
						</a>
						{site?.line_url && (
							<a href={site.line_url} target="_blank" rel="noreferrer" className="inline-flex min-h-12 items-center gap-2 rounded-lg bg-[#06c755] px-5 font-semibold text-white">
								<LineIcon className="h-5 w-5" /> {site.line_id || "แชท LINE"}
							</a>
						)}
						<a href={`https://www.google.com/maps/search/?api=1&query=${q}`} target="_blank" rel="noreferrer"
							className="inline-flex min-h-12 items-center rounded-lg border border-[#1e2432]/25 bg-white px-5 font-semibold hover:bg-[var(--kerb)]">นำทางด้วย Google Maps</a>
					</div>
					{(site?.facebook_url || site?.tiktok_url) && (
						<p className="mt-5 flex flex-wrap gap-4 text-sm font-semibold">
							{site.facebook_url && <a href={site.facebook_url} target="_blank" rel="noreferrer" className="text-[#1877f2] underline-offset-4 hover:underline">เพจเฟซบุ๊กของร้าน</a>}
							{site.tiktok_url && <a href={site.tiktok_url} target="_blank" rel="noreferrer" className="underline-offset-4 hover:underline">TikTok ของร้าน</a>}
						</p>
					)}
					</div>
				</div>
				<div data-slide="right" className="overflow-hidden rounded-[24px] bg-white ring-1 ring-[var(--line)]">
					<iframe title="แผนที่ร้าน" src={`https://maps.google.com/maps?q=${q}&z=15&output=embed`} loading="lazy" referrerPolicy="no-referrer-when-downgrade"
						className="h-[320px] w-full border-0 md:h-full md:min-h-[360px]" />
				</div>
			</div>
		</section>
	);
}

export function SiteFooter({ shop }: { shop: Shop }) {
	return (
		<footer className="cat-glow pb-24 text-white md:pb-0">
			<div className="cat-stripe" />
			<div className="mx-auto flex max-w-6xl flex-wrap items-end justify-between gap-4 px-4 py-10">
				<div>
					<p className="moto text-2xl">{shop.name}</p>
					{shop.address && <p className="mt-2 max-w-md text-sm text-white/70">{shop.address}</p>}
					<p className="mt-1 text-xs text-white/50">รุ่นและสีเปลี่ยนตามสต็อก โทรเช็กก่อนเดินทางได้</p>
				</div>
				<p className="text-xs text-white/40">© {new Date().getFullYear()} {shop.legal_name || shop.name}</p>
			</div>
		</footer>
	);
}

/** ปุ่มติดต่อลอยบนมือถือ (โทร + LINE) */
export function FloatingContact({ shop, site }: { shop: Shop; site?: SiteSettings }) {
	return (
		<div className="fixed bottom-4 right-4 z-50 flex flex-col gap-3 md:hidden">
			{site?.line_url && (
				<a href={site.line_url} target="_blank" rel="noreferrer" aria-label="แชทกับร้านทาง LINE" className="call-pop grid h-14 w-14 place-items-center rounded-full bg-[#06c755] text-white shadow-lg">
					<LineIcon className="h-7 w-7" />
				</a>
			)}
			<a href={tel(shop.phone)} aria-label={`โทร ${shop.phone}`} className="call-pop call-ring grid h-14 w-14 place-items-center rounded-full bg-[var(--brand)] text-white shadow-[0_10px_30px_rgb(242_107_29/.5)]">
				<PhoneIcon className="h-6 w-6" />
			</a>
		</div>
	);
}
