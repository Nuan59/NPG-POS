"use client";
// ✅ เว็บร้าน (สาธารณะ) - ไม่โชว์ราคาเด็ดขาด (เจ้าของร้านสั่ง) / โชว์รูม: เลือกรุ่นแล้วรถวิ่งเข้ามากลางเวที ป้ายสีแขวนอยู่ข้างๆ
// กดป้ายสี = เปลี่ยนรูปด้วยแถบเอียงกวาด / แถวรุ่นด้านล่างปัดซ้ายขวาได้บนมือถือ / คนที่ตั้งค่าลดการเคลื่อนไหวจะไม่มีแอนิเมชัน
import { useEffect, useMemo, useRef, useState } from "react";
import { Contact, NAV, PhoneIcon, Services, Steps, tel } from "./Sections";

export type CatalogColor = { name: string; swatch: string[]; image: string };
export type CatalogModel = { key: string; brand: string; name: string; codes: string[]; image: string; colors: CatalogColor[] };
export type CatalogData = {
	shop: { name: string; legal_name: string; address: string; phone: string };
	brands: string[];
	models: CatalogModel[];
};

const swatchBg = (s: string[]) =>
	s.length > 1 ? `linear-gradient(135deg, ${s.map((c, i) => `${c} ${(i / s.length) * 100}% ${((i + 1) / s.length) * 100}%`).join(",")})` : s[0];

/** รถยังไม่มีรูป: วาดเงารถ + ชื่อยี่ห้อแทน (ห้ามมีกล่องเทาเปล่า) */
function BikeFallback({ brand, name, small = false }: { brand: string; name: string; small?: boolean }) {
	if (small) {
		return (
			<div className="grid h-full w-full place-items-center text-[#1e2432]/30">
				<svg viewBox="0 0 220 120" className="w-[70%]" fill="none" stroke="currentColor" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
					<circle cx="48" cy="86" r="26" /><circle cx="172" cy="86" r="26" /><path d="M48 86l34-42h38l18 20h34M120 44l-10-16h-18M138 64l-26 22H74M172 86l-24-42h18" />
				</svg>
			</div>
		);
	}
	return (
		<div className="flex h-full w-full flex-col items-center justify-center text-[#1e2432]/35">
			<svg viewBox="0 0 220 120" className="w-[70%]" fill="none" stroke="currentColor" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
				<circle cx="48" cy="86" r="26" /><circle cx="172" cy="86" r="26" />
				<path d="M48 86l34-42h38l18 20h34M120 44l-10-16h-18M138 64l-26 22H74M172 86l-24-42h18" />
			</svg>
			<span className="moto mt-2 text-lg">{brand}</span>
			<span className="text-xs">{name}</span>
		</div>
	);
}

function BikeImage({ src, brand, name, className = "", small = false }: { src: string; brand: string; name: string; className?: string; small?: boolean }) {
	const [bad, setBad] = useState(false);
	const ref = useRef<HTMLImageElement>(null);
	// รูปเสียก่อนหน้าเว็บโหลดเสร็จ (onError ยังไม่ทันผูก) → เช็กซ้ำหลังโหลด จะได้ไม่ขึ้นไอคอนรูปแตก
	useEffect(() => { const el = ref.current; setBad(!!el && el.complete && el.naturalWidth === 0); }, [src]);
	if (!src || bad) return <BikeFallback brand={brand} name={name} small={small} />;
	// eslint-disable-next-line @next/next/no-img-element -- รูปจากเว็บแบรนด์ (คนละโดเมน)
	return <img ref={ref} src={src} alt={`${brand} ${name}`} referrerPolicy="no-referrer" loading="lazy" decoding="async" onError={() => setBad(true)} className={`h-full w-full object-contain ${className}`} />;
}

function Stage({ model, tone, still }: { model: CatalogModel; tone: number; still: boolean }) {
	// รูปที่โชว์อยู่ กับรูปที่กำลังกวาดเข้ามา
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
		<div className="relative aspect-[4/3] w-full">
			<span aria-hidden className="absolute inset-x-[12%] bottom-[7%] h-[8%] rounded-[50%] bg-black/25 blur-lg" />
			<div key={shown.id} className="absolute inset-0 roll-in">
				<BikeImage src={src(shown.model, shown.tone)} brand={shown.model.brand} name={shown.model.name} />
			</div>
			{incoming && (
				<>
					<div aria-hidden className="pointer-events-none absolute inset-0 z-20 flex overflow-hidden">
						{[0, 1, 2, 3, 4].map((i) => (
							<span key={i} className="wipe-bar h-full flex-1 bg-[var(--brand)]" style={{ animationDelay: `${i * 45}ms`, animationDirection: "normal", opacity: 0.9 - i * 0.12 }} />
						))}
					</div>
					<div className="absolute inset-0 z-30 wipe-in" style={{ background: "transparent" }}>
						<BikeImage src={src(incoming.model, incoming.tone)} brand={incoming.model.brand} name={incoming.model.name} />
					</div>
				</>
			)}
		</div>
	);
}

export default function Catalog({ data }: { data: CatalogData | null }) {
	const [brand, setBrand] = useState<string>("");
	const [pick, setPick] = useState(0);
	const [tone, setTone] = useState(0);
	const [still, setStill] = useState(false);
	const stageRef = useRef<HTMLDivElement>(null);
	const rowRef = useRef<HTMLUListElement>(null);

	useEffect(() => {
		const m = window.matchMedia("(prefers-reduced-motion: reduce)");
		setStill(m.matches);
		const on = () => setStill(m.matches);
		m.addEventListener("change", on);
		return () => m.removeEventListener("change", on);
	}, []);

	const models = useMemo(() => (data?.models || []).filter((m) => !brand || m.brand === brand), [data, brand]);
	const model = models[Math.min(pick, Math.max(models.length - 1, 0))];
	const colorCount = (data?.models || []).reduce((n, m) => n + m.colors.length, 0);

	useEffect(() => { setPick(0); setTone(0); }, [brand]);
	// เลื่อนเฉพาะแถวรุ่นไปหาคันที่เลือก (ห้ามใช้ scrollIntoView - มันเลื่อนทั้งหน้าด้วย)
	useEffect(() => {
		const row = rowRef.current;
		const el = row?.querySelector<HTMLElement>(`[data-i="${pick}"]`);
		if (!row || !el) return;
		row.scrollTo({ left: el.offsetLeft - (row.clientWidth - el.clientWidth) / 2, behavior: still ? "auto" : "smooth" });
	}, [pick, still]);
	useEffect(() => {
		const onKey = (e: KeyboardEvent) => {
			if (!models.length || (e.target as HTMLElement)?.tagName === "INPUT") return;
			if (e.key === "ArrowRight") { setPick((p) => (p + 1) % models.length); setTone(0); }
			if (e.key === "ArrowLeft") { setPick((p) => (p - 1 + models.length) % models.length); setTone(0); }
		};
		window.addEventListener("keydown", onKey);
		return () => window.removeEventListener("keydown", onKey);
	}, [models.length]);

	const choose = (i: number, scroll = false) => {
		setPick(i); setTone(0);
		if (scroll) stageRef.current?.scrollIntoView({ block: "start", behavior: still ? "auto" : "smooth" });
	};
	const shop = data?.shop || { name: "นพดลมอเตอร์กรุ้ป", legal_name: "", address: "", phone: "099-376-8889" };
	const hero = (data?.models || []).find((m) => m.image);
	const col = model?.colors[tone];

	return (
		<div>
			{/* แถบบน */}
			<header className="sticky top-0 z-40 border-b border-white/10 bg-[#1e2432]/95 text-white backdrop-blur">
				<div className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-2.5">
					{/* eslint-disable-next-line @next/next/no-img-element */}
					<img src="/logo.png" alt={shop.name} className="h-9 w-auto rounded bg-white px-1.5 py-0.5" />
					<span className="moto hidden text-lg lg:block">{shop.name}</span>
					<nav className="ml-auto hidden items-center gap-1 text-sm font-semibold md:flex">
						{NAV.map(([id, label]) => <a key={id} href={`#${id}`} className="rounded-full px-3 py-2 text-white/80 hover:bg-white/10 hover:text-white">{label}</a>)}
					</nav>
					<a href={tel(shop.phone)} className="ml-auto md:ml-2 inline-flex min-h-10 items-center gap-2 rounded-full bg-[var(--brand)] px-4 text-sm font-semibold text-white shadow hover:bg-[var(--brand-strong)]">
						<PhoneIcon />
						<span className="hidden sm:inline">{shop.phone}</span><span className="sm:hidden">โทร</span>
					</a>
				</div>
				<nav className="flex gap-1 overflow-x-auto px-3 pb-2 text-[13px] font-semibold [scrollbar-width:none] md:hidden">
					{NAV.map(([id, label]) => <a key={id} href={`#${id}`} className="shrink-0 rounded-full bg-white/10 px-3 py-1.5 text-white/85">{label}</a>)}
				</nav>
				<div className="cat-stripe" />
			</header>

			{/* hero */}
			<section className="cat-glow relative overflow-hidden text-white">
				<div className="mx-auto grid max-w-6xl items-center gap-6 px-4 pb-10 pt-10 sm:pt-14 md:grid-cols-[1.05fr_1fr]">
					<div>
						<p className="kicker hero-in text-[var(--brand-soft)]">{shop.name.toUpperCase()} · ร้องกวาง แพร่</p>
						<h1 className="moto hero-in-2 mt-3 text-[2.6rem] leading-[1.05] sm:text-6xl">
							รถใหม่ <span className="text-[var(--brand)]">ป้ายแดง</span>
							<br />พร้อมออกจากร้าน
						</h1>
						<p className="hero-in-3 mt-4 max-w-md text-[15px] text-white/75">
							ดูรุ่นและสีของรถที่มีอยู่ในร้านตอนนี้ อัปเดตตามสต็อกจริงทุกวัน ราคาและโปรโมชั่น โทรถามร้านได้เลย
						</p>
						<div className="hero-in-3 mt-6 flex flex-wrap gap-2 text-sm">
							<span className="rounded-full bg-white/10 px-3 py-1.5"><b className="moto text-base">{data?.models.length ?? 0}</b> รุ่น</span>
							<span className="rounded-full bg-white/10 px-3 py-1.5"><b className="moto text-base">{colorCount}</b> สี</span>
							{(data?.brands || []).slice(0, 4).map((b) => <span key={b} className="rounded-full border border-white/20 px-3 py-1.5">{b}</span>)}
						</div>
						<div className="hero-in-3 mt-7 flex flex-wrap gap-3">
							<a href="#new" className="inline-flex min-h-11 items-center rounded-lg bg-[var(--brand)] px-5 font-semibold hover:bg-[var(--brand-strong)]">ดูรถทุกรุ่น →</a>
							<a href={tel(shop.phone)} className="inline-flex min-h-11 items-center rounded-lg border border-white/30 px-5 font-semibold hover:bg-white/10">โทรถามร้าน</a>
						</div>
					</div>
					<div className="relative mx-auto aspect-[4/3] w-full max-w-[340px] md:max-w-[520px]">
						<span aria-hidden className="absolute inset-[8%] -skew-x-12 rounded-3xl bg-[#f26b1d]/15" />
						<span aria-hidden className="absolute bottom-[8%] left-[10%] right-[10%] h-[7%] rounded-[50%] bg-black/40 blur-lg" />
						<div className="roll-in relative h-full w-full">
							{hero ? <BikeImage src={hero.image} brand={hero.brand} name={hero.name} /> : <div className="text-white/40"><BikeFallback brand={shop.name} name="" /></div>}
						</div>
					</div>
				</div>
				<div className="cat-lanes" aria-hidden />
			</section>

			{/* แถบชื่อรุ่นวิ่ง */}
			{!!data?.models.length && (
				<div className="overflow-hidden bg-[var(--brand)] py-2.5 text-white" aria-hidden>
					<div className="marquee flex w-max gap-8 whitespace-nowrap">
						{[0, 1].map((k) => (
							<div key={k} className="flex gap-8">
								{data.models.map((m) => <span key={m.key + k} className="moto text-lg">{m.brand} {m.name} <span className="px-2 text-white/60">/</span></span>)}
							</div>
						))}
					</div>
				</div>
			)}

			<main className="mx-auto max-w-6xl px-4 pb-16">
				{!data ? (
					<p className="py-24 text-center text-[var(--muted)]">โหลดข้อมูลไม่สำเร็จ ลองรีเฟรชอีกครั้ง หรือโทร {shop.phone}</p>
				) : !data.models.length ? (
					<p className="py-24 text-center text-[var(--muted)]">ตอนนี้รถใหม่หมดชั่วคราว โทรสอบถามร้านได้เลย {shop.phone}</p>
				) : (
					<>
						{/* เลือกยี่ห้อ */}
						<div id="new" className="flex scroll-mt-28 flex-wrap items-center gap-2 pt-10">
							<h2 className="cat-accent moto mr-3 text-2xl">โชว์รูม</h2>
							{["", ...data.brands].map((b) => (
								<button key={b || "all"} type="button" onClick={() => setBrand(b)}
									className={`min-h-9 rounded-full px-4 text-sm font-semibold transition ${brand === b ? "bg-[var(--asphalt)] text-white" : "bg-white text-[var(--asphalt)] ring-1 ring-[var(--line)] hover:ring-[var(--asphalt)]"}`}>
									{b || "ทุกยี่ห้อ"}
								</button>
							))}
						</div>

						{/* เวที */}
						{model && (
							<div ref={stageRef} className="mt-5 scroll-mt-20 overflow-hidden rounded-[28px]" style={{ background: "radial-gradient(130% 90% at 50% 10%,#dedddb 0%,#d8d7d5 60%,#cfcdca 100%)" }}>
								<div className="grid items-center gap-2 p-4 sm:p-8 md:grid-cols-[1.35fr_1fr]">
									<div className="relative">
										<Stage model={model} tone={tone} still={still} />
										<button type="button" aria-label="รุ่นก่อนหน้า" onClick={() => choose((pick - 1 + models.length) % models.length)} className="absolute left-0 top-1/2 grid h-11 w-11 -translate-y-1/2 place-items-center rounded-full bg-white/80 text-xl shadow hover:bg-white">‹</button>
										<button type="button" aria-label="รุ่นถัดไป" onClick={() => choose((pick + 1) % models.length)} className="absolute right-0 top-1/2 grid h-11 w-11 -translate-y-1/2 place-items-center rounded-full bg-white/80 text-xl shadow hover:bg-white">›</button>
									</div>
									<div key={model.key} className="roll-in">
										<p className="kicker text-[var(--brand-strong)]">{model.brand.toUpperCase()}</p>
										<h3 className="moto mt-1 text-4xl leading-tight sm:text-5xl">{model.name}</h3>
										{!!model.codes.length && <p className="mt-1 text-xs text-[var(--muted)]">รหัสรุ่น {model.codes.join(" · ")}</p>}
										<p className="mt-4 inline-flex items-center gap-2 rounded-full bg-[var(--asphalt)] px-3 py-1 text-xs font-semibold text-white">
											<span className="h-2 w-2 animate-pulse rounded-full bg-emerald-400" /> มีรถพร้อมส่งในร้าน
										</p>
										{/* ป้ายสีแขวน */}
										<p className="mt-5 text-sm font-semibold">สีที่มีในร้าน{col ? ` · ${col.name}` : ""}</p>
										<div className="mt-2 flex flex-wrap gap-3">
											{model.colors.map((c, i) => (
												<button key={c.name} type="button" onClick={() => setTone(i)} aria-pressed={i === tone} title={c.name}
													className={`tag-swing flex flex-col items-center gap-1 rounded-lg px-1 pb-1 pt-0 text-[11px] font-semibold ${i === tone ? "text-[var(--asphalt)]" : "text-[var(--muted)]"}`}
													style={{ animationDelay: `${i * 70}ms` }}>
													<span aria-hidden className="h-3 w-px bg-[#1e2432]/40" />
													<span className={`block h-9 w-9 rounded-full ring-2 transition ${i === tone ? "scale-110 ring-[var(--brand)]" : "ring-white"}`} style={{ background: swatchBg(c.swatch) }} />
													<span className="max-w-[5.5rem] truncate">{c.name}</span>
												</button>
											))}
										</div>
										<div className="mt-6 flex flex-wrap gap-2">
											<a href={tel(shop.phone)} className="inline-flex min-h-11 items-center rounded-lg bg-[var(--asphalt)] px-5 font-semibold text-white hover:bg-black">โทรถามราคา / จองคันนี้</a>
											<button type="button" onClick={() => {
												const text = `${model.brand} ${model.name}${col ? ` สี${col.name}` : ""} - ${shop.name}`;
												if (navigator.share) navigator.share({ title: text, url: window.location.href }).catch(() => {});
												else navigator.clipboard?.writeText(`${text} ${window.location.href}`);
											}} className="inline-flex min-h-11 items-center rounded-lg border border-[#1e2432]/25 bg-white/60 px-5 font-semibold hover:bg-white">แชร์</button>
										</div>
									</div>
								</div>
								{/* แถวรุ่น */}
								<ul ref={rowRef} className="flex snap-x snap-mandatory gap-2 overflow-x-auto border-t border-black/5 px-4 pb-5 pt-3 [scrollbar-width:none] sm:px-8">
									{models.map((m, i) => (
										<li key={m.key} data-i={i} className="w-[42vw] max-w-[180px] shrink-0 snap-center sm:w-[160px]">
											<button type="button" onClick={() => choose(i)} aria-pressed={i === pick}
												className={`group block w-full rounded-2xl p-2 text-left transition ${i === pick ? "bg-white shadow-md" : "hover:bg-white/50"}`}>
												<span className="block aspect-[4/3] transition-transform duration-500 group-hover:-translate-y-1 group-hover:scale-105">
													<BikeImage src={m.image} brand={m.brand} name={m.name} small />
												</span>
												<span className="mt-1 block truncate text-center text-[13px] font-semibold">{m.name}</span>
												<span className="flex justify-center gap-1 pt-1">
													{m.colors.slice(0, 6).map((c) => <span key={c.name} className="h-2.5 w-2.5 rounded-full ring-1 ring-black/15" style={{ background: swatchBg(c.swatch) }} />)}
												</span>
											</button>
										</li>
									))}
								</ul>
							</div>
						)}

						{/* ทุกรุ่น */}
						<h2 id="all" className="cat-accent moto mt-14 scroll-mt-28 text-2xl">ทุกรุ่นในร้านตอนนี้</h2>
						<div className="mt-5 grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-3 lg:grid-cols-4">
							{models.map((m, i) => (
								<button key={m.key} type="button" onClick={() => choose(i, true)}
									className="reveal group overflow-hidden rounded-2xl bg-white text-left ring-1 ring-[var(--line)] transition hover:-translate-y-1 hover:shadow-xl hover:ring-[#1e2432]/30">
									<span className="relative block aspect-[4/3] bg-[var(--kerb)]">
										<span className="absolute left-2 top-2 z-10 rounded bg-[var(--asphalt)] px-2 py-0.5 text-[10px] font-bold tracking-wider text-white">{m.brand.toUpperCase()}</span>
										<span className="block h-full p-3 transition-transform duration-500 group-hover:scale-105"><BikeImage src={m.image} brand={m.brand} name={m.name} /></span>
									</span>
									<span className="block p-3">
										<span className="moto block truncate text-lg leading-tight">{m.name}</span>
										<span className="mt-0.5 block text-xs font-semibold text-[var(--brand-strong)]">{m.codes[0] ? `รหัส ${m.codes[0]}` : m.brand}</span>
										<span className="mt-2 flex items-center gap-1">
											{m.colors.slice(0, 6).map((c) => <span key={c.name} title={c.name} className="h-3.5 w-3.5 rounded-full ring-1 ring-black/15" style={{ background: swatchBg(c.swatch) }} />)}
											<span className="ml-1 text-[11px] text-[var(--muted)]">{m.colors.length} สี</span>
										</span>
									</span>
								</button>
							))}
						</div>
					</>
				)}
			</main>
			<Services />
			<Steps phone={shop.phone} />
			<Contact shop={shop} />

			<footer className="cat-glow text-white">
				<div className="cat-stripe" />
				<div className="mx-auto grid max-w-6xl gap-4 px-4 py-10 sm:grid-cols-2">
					<div>
						<p className="moto text-2xl">{shop.name}</p>
						{shop.address && <p className="mt-2 text-sm text-white/70">{shop.address}</p>}
						<p className="mt-1 text-xs text-white/50">รุ่นและสีเปลี่ยนตามสต็อก โทรเช็กก่อนเดินทางได้</p>
						<p className="mt-4 text-xs text-white/40">© {new Date().getFullYear()} {shop.legal_name || shop.name}</p>
					</div>
					<div className="flex flex-wrap items-start gap-2 sm:justify-end">
						<a href={tel(shop.phone)} className="inline-flex min-h-11 items-center rounded-lg bg-[var(--brand)] px-5 font-semibold hover:bg-[var(--brand-strong)]">โทร {shop.phone}</a>
						{shop.address && (
							<a href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(shop.legal_name || shop.name + " " + shop.address)}`} target="_blank" rel="noreferrer"
								className="inline-flex min-h-11 items-center rounded-lg border border-white/30 px-5 font-semibold hover:bg-white/10">แผนที่ร้าน</a>
						)}
					</div>
				</div>
			</footer>
			<a href={tel(shop.phone)} aria-label={`โทร ${shop.phone}`}
				className="call-pop fixed bottom-4 right-4 z-50 grid h-14 w-14 place-items-center rounded-full bg-[var(--brand)] text-white shadow-[0_10px_30px_rgb(242_107_29/.5)] md:hidden">
				<PhoneIcon className="h-6 w-6" />
			</a>
		</div>
	);
}
