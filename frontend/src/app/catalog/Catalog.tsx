"use client";
// ✅ เว็บร้าน หน้าแรก (สาธารณะ) - ไม่โชว์ราคาเด็ดขาด (เจ้าของร้านสั่ง)
// โชว์รูม: เลือกรุ่นแล้วรถวิ่งเข้ากลางเวที ป้ายสีแขวน กดสี = แถบส้มเอียงกวาดเปลี่ยนรูป / คนที่ตั้งค่าลดการเคลื่อนไหวจะไม่มีแอนิเมชัน
import { useEffect, useMemo, useRef, useState } from "react";
import { mediaUrl } from "@/lib/siteMedia";
import { About, Contact, FloatingContact, Services, SiteFooter, SiteHeader, Steps, tel } from "./Sections";
import { BikeFallback, BikeImage, ColorTags, FALLBACK_SHOP, InStock, Stage, share, swatchBg, useStill, type CatalogData, type CatalogModel } from "./ui";

export type { CatalogData } from "./ui";

const norm = (s: string) => s.toLowerCase().replace(/[\s\-_.]+/g, "");

function Promos({ promos }: { promos: NonNullable<CatalogData["site"]>["promos"] }) {
	const ref = useRef<HTMLUListElement>(null);
	const [at, setAt] = useState(0);
	if (!promos.length) return null;
	const go = (i: number) => {
		const row = ref.current;
		const el = row?.children[i] as HTMLElement | undefined;
		if (row && el) row.scrollTo({ left: el.offsetLeft - row.offsetLeft, behavior: "smooth" });
	};
	return (
		<section aria-label="โปรโมชั่น" className="mx-auto max-w-6xl px-4 pt-10">
			<h2 className="cat-accent moto text-2xl">โปรโมชั่น</h2>
			<ul ref={ref} onScroll={(e) => { const r = e.currentTarget; setAt(Math.round(r.scrollLeft / Math.max(r.clientWidth, 1))); }}
				className="mt-4 flex snap-x snap-mandatory gap-3 overflow-x-auto rounded-[24px] [scrollbar-width:none]">
				{promos.map((p, i) => (
					<li key={p.image + i} className="relative aspect-[16/9] w-full shrink-0 snap-start overflow-hidden rounded-[24px] bg-[var(--asphalt)] sm:aspect-[21/9]">
						{/* eslint-disable-next-line @next/next/no-img-element */}
						<img src={mediaUrl(p.image)} alt={p.title || "โปรโมชั่น"} loading={i ? "lazy" : "eager"} className="h-full w-full object-cover" />
						{(p.title || p.text) && (
							<div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/80 via-black/40 to-transparent p-5 pt-16 text-white sm:p-8">
								{p.title && <p className="moto text-2xl leading-tight sm:text-4xl">{p.title}</p>}
								{p.text && <p className="mt-1 max-w-xl text-sm text-white/85 sm:text-base">{p.text}</p>}
							</div>
						)}
					</li>
				))}
			</ul>
			{promos.length > 1 && (
				<div className="mt-3 flex justify-center gap-2">
					{promos.map((_, i) => (
						<button key={i} type="button" aria-label={`โปรโมชั่นที่ ${i + 1}`} onClick={() => go(i)}
							className={`h-2.5 rounded-full transition-all ${i === at ? "w-8 bg-[var(--brand)]" : "w-2.5 bg-[#1e2432]/25"}`} />
					))}
				</div>
			)}
		</section>
	);
}

export default function Catalog({ data }: { data: CatalogData | null }) {
	const [brand, setBrand] = useState("");
	const [cat, setCat] = useState("");
	const [q, setQ] = useState("");
	const [pick, setPick] = useState(0);
	const [tone, setTone] = useState(0);
	const still = useStill();
	const rowRef = useRef<HTMLUListElement>(null);

	const shop = data?.shop || FALLBACK_SHOP;
	const site = data?.site;
	const all = useMemo(() => data?.models || [], [data]);
	const cats = (data?.categories || []).filter(([v]) => all.some((m) => m.info?.category === v));
	const models = useMemo(() => all.filter((m) =>
		(!brand || m.brand === brand) && (!cat || m.info?.category === cat) && (!q || norm(`${m.brand}${m.name}${m.codes.join("")}`).includes(norm(q)))
	), [all, brand, cat, q]);
	const model: CatalogModel | undefined = models[Math.min(pick, Math.max(models.length - 1, 0))];
	const hero = all.find((m) => m.image);

	useEffect(() => { setPick(0); setTone(0); }, [brand, cat, q]);
	// เลื่อนเฉพาะแถวรุ่นไปหาคันที่เลือก (ห้ามใช้ scrollIntoView - มันเลื่อนทั้งหน้าด้วย)
	useEffect(() => {
		const row = rowRef.current;
		const el = row?.querySelector<HTMLElement>(`[data-i="${pick}"]`);
		if (row && el) row.scrollTo({ left: el.offsetLeft - (row.clientWidth - el.clientWidth) / 2, behavior: still ? "auto" : "smooth" });
	}, [pick, still]);
	const step = (d: number) => { if (models.length) { setPick((p) => (p + d + models.length) % models.length); setTone(0); } };

	return (
		<div>
			<SiteHeader shop={shop} site={site} />

			{/* hero */}
			<section className="cat-glow relative overflow-hidden text-white">
				<div className="mx-auto grid max-w-6xl items-center gap-6 px-4 pb-10 pt-10 sm:pt-14 md:grid-cols-[1.05fr_1fr]">
					<div>
						<p className="hero-in text-sm font-semibold text-[var(--brand-soft)]">{shop.name} ร้องกวาง แพร่</p>
						<h1 className="moto hero-in-2 mt-3 max-w-[14ch] text-[2.6rem] leading-[1.05] sm:text-6xl">{site?.tagline || "รถใหม่ป้ายแดง พร้อมออกจากร้าน"}</h1>
						{site?.intro && <p className="hero-in-3 mt-4 max-w-md text-[15px] text-white/75">{site.intro}</p>}
						<div className="hero-in-3 mt-7 flex flex-wrap gap-3">
							<a href="#new" className="inline-flex min-h-11 items-center rounded-lg bg-[var(--brand)] px-5 font-semibold hover:bg-[var(--brand-strong)]">ดูรถที่มีในร้าน ({all.length} รุ่น)</a>
							<a href={tel(shop.phone)} className="inline-flex min-h-11 items-center rounded-lg border border-white/30 px-5 font-semibold hover:bg-white/10">โทรถามร้าน</a>
						</div>
					</div>
					<div className="relative mx-auto aspect-[4/3] w-full max-w-[340px] md:max-w-[520px]">
						<span aria-hidden className="absolute inset-[8%] -skew-x-12 rounded-3xl bg-[#f26b1d]/15" />
						<span aria-hidden className="absolute bottom-[8%] left-[10%] right-[10%] h-[7%] rounded-[50%] bg-black/40 blur-lg" />
						<div className="roll-in relative h-full w-full">
							{hero ? <BikeImage eager src={hero.image} brand={hero.brand} name={hero.name} /> : <div className="h-full text-white/40"><BikeFallback brand={shop.name} name="" /></div>}
						</div>
					</div>
				</div>
				<div className="cat-lanes" aria-hidden />
			</section>

			{/* แถบชื่อรุ่นวิ่ง */}
			{!!all.length && (
				<div className="overflow-hidden bg-[var(--brand)] py-2.5 text-white" aria-hidden>
					<div className="marquee flex w-max gap-8 whitespace-nowrap">
						{[0, 1].map((k) => (
							<div key={k} className="flex gap-8">
								{all.map((m) => <span key={m.key + k} className="moto text-lg">{m.brand} {m.name} <span className="px-2 text-white/60">/</span></span>)}
							</div>
						))}
					</div>
				</div>
			)}

			<Promos promos={site?.promos || []} />

			<main className="mx-auto max-w-6xl px-4 pb-16">
				{!data ? (
					<p className="py-24 text-center text-[var(--muted)]">โหลดข้อมูลรถไม่สำเร็จ ลองรีเฟรชอีกครั้ง หรือโทร {shop.phone}</p>
				) : !all.length ? (
					<p className="py-24 text-center text-[var(--muted)]">ตอนนี้รถใหม่หมดชั่วคราว โทรถามร้านได้เลย {shop.phone}</p>
				) : (
					<>
						<div id="new" className="scroll-mt-28 pt-12">
							<h2 className="cat-accent moto text-3xl">โชว์รูม</h2>
							{/* ค้นหา + กรอง */}
							<div className="mt-4 flex flex-col gap-3 md:flex-row md:items-center">
								<label className="relative md:w-72">
									<span className="sr-only">ค้นหารุ่น</span>
									<svg aria-hidden viewBox="0 0 24 24" className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--muted)]" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
									<input value={q} onChange={(e) => setQ(e.target.value)} placeholder="ค้นหารุ่น เช่น PCX, Wave, NMAX" type="search"
										className="h-11 w-full rounded-full border border-[var(--line)] bg-white pl-9 pr-4 text-[15px] focus:border-[var(--brand)] focus:outline-none focus:ring-2 focus:ring-[#f26b1d]/30" />
								</label>
								<div className="flex flex-wrap gap-2" role="group" aria-label="ยี่ห้อ">
									{["", ...(data.brands || [])].map((b) => (
										<button key={b || "all"} type="button" onClick={() => setBrand(b)} aria-pressed={brand === b}
											className={`min-h-9 rounded-full px-4 text-sm font-semibold transition ${brand === b ? "bg-[var(--asphalt)] text-white" : "bg-white text-[var(--asphalt)] ring-1 ring-[var(--line)] hover:ring-[var(--asphalt)]"}`}>
											{b || "ทุกยี่ห้อ"}
										</button>
									))}
								</div>
							</div>
							{!!cats.length && (
								<div className="mt-2 flex flex-wrap gap-2" role="group" aria-label="ประเภทรถ">
									{[["", "ทุกประเภท"] as [string, string], ...cats].map(([v, l]) => (
										<button key={v || "all"} type="button" onClick={() => setCat(v)} aria-pressed={cat === v}
											className={`min-h-8 rounded-full px-3 text-[13px] font-semibold transition ${cat === v ? "bg-[var(--brand)] text-white" : "text-[var(--muted)] hover:text-[var(--asphalt)]"}`}>{l}</button>
									))}
								</div>
							)}
						</div>

						{!model ? (
							<p className="mt-6 rounded-2xl bg-white p-8 text-center text-[var(--muted)] ring-1 ring-[var(--line)]">
								ไม่เจอรุ่นที่ค้นหาในร้านตอนนี้ <button type="button" className="font-semibold text-[var(--brand-strong)] underline" onClick={() => { setQ(""); setBrand(""); setCat(""); }}>ดูทุกรุ่น</button> หรือโทรถามร้าน {shop.phone}
							</p>
						) : (
							<div className="mt-5 overflow-hidden rounded-[28px]" style={{ background: "radial-gradient(130% 90% at 50% 10%,#dedddb 0%,#d8d7d5 60%,#cfcdca 100%)" }}>
								<div className="grid items-center gap-2 p-4 sm:p-8 md:grid-cols-[1.35fr_1fr]">
									<div className="relative">
										<Stage model={model} tone={tone} still={still} />
										{models.length > 1 && <>
											<button type="button" aria-label="รุ่นก่อนหน้า" onClick={() => step(-1)} className="absolute left-0 top-1/2 grid h-11 w-11 -translate-y-1/2 place-items-center rounded-full bg-white/80 text-xl shadow hover:bg-white">‹</button>
											<button type="button" aria-label="รุ่นถัดไป" onClick={() => step(1)} className="absolute right-0 top-1/2 grid h-11 w-11 -translate-y-1/2 place-items-center rounded-full bg-white/80 text-xl shadow hover:bg-white">›</button>
										</>}
									</div>
									<div key={model.key} className="roll-in">
										<p className="text-sm font-semibold text-[var(--brand-strong)]">{model.brand}</p>
										<h3 className="moto mt-1 text-4xl leading-tight sm:text-5xl">{model.name}</h3>
										{model.info?.tagline && <p className="mt-2 text-[15px] text-[#3b4250]">{model.info.tagline}</p>}
										<InStock />
										<ColorTags model={model} tone={tone} onPick={setTone} />
										<div className="mt-6 flex flex-wrap gap-2">
											<a href={`/catalog/m/${model.slug}`} className="inline-flex min-h-11 items-center rounded-lg bg-[var(--asphalt)] px-5 font-semibold text-white hover:bg-black">ดูรายละเอียดรุ่นนี้</a>
											<a href={tel(shop.phone)} className="inline-flex min-h-11 items-center rounded-lg bg-[var(--brand)] px-5 font-semibold text-white hover:bg-[var(--brand-strong)]">โทรถามราคา</a>
											<button type="button" onClick={() => share(`${model.brand} ${model.name} - ${shop.name}`)} className="inline-flex min-h-11 items-center rounded-lg border border-[#1e2432]/25 bg-white/60 px-5 font-semibold hover:bg-white">แชร์</button>
										</div>
									</div>
								</div>
								{/* แถวรุ่น */}
								<ul ref={rowRef} className="flex snap-x snap-mandatory gap-2 overflow-x-auto border-t border-black/5 px-4 pb-5 pt-3 [scrollbar-width:none] sm:px-8">
									{models.map((m, i) => (
										<li key={m.key} data-i={i} className="w-[42vw] max-w-[180px] shrink-0 snap-center sm:w-[160px]">
											<button type="button" onClick={() => { setPick(i); setTone(0); }} aria-pressed={i === pick}
												className={`group block w-full rounded-2xl p-2 text-left transition ${i === pick ? "bg-white shadow-md" : "hover:bg-white/50"}`}>
												<span className="block aspect-[4/3] transition-transform duration-500 group-hover:-translate-y-1"><BikeImage src={m.image} brand={m.brand} name={m.name} small /></span>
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

						{/* ทุกรุ่น: กดแล้วไปหน้ารุ่น (ลิงก์แชร์ได้) */}
						{!!models.length && <>
							<h2 className="cat-accent moto mt-14 text-2xl">ทุกรุ่นในร้านตอนนี้</h2>
							<ul className="mt-5 grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-3 lg:grid-cols-4">
								{models.map((m) => (
									<li key={m.key}>
										<a href={`/catalog/m/${m.slug}`} className="group block h-full overflow-hidden rounded-2xl bg-white ring-1 ring-[var(--line)] transition hover:shadow-xl hover:ring-[#1e2432]/30 focus-visible:outline focus-visible:outline-2 focus-visible:outline-[var(--brand)]">
											<span className="relative block aspect-[4/3] bg-[var(--kerb)]">
												<span className="absolute left-2 top-2 z-10 rounded bg-[var(--asphalt)] px-2 py-0.5 text-[11px] font-bold text-white">{m.brand}</span>
												<span className="block h-full p-3 transition-transform duration-500 group-hover:scale-105"><BikeImage src={m.image} brand={m.brand} name={m.name} /></span>
											</span>
											<span className="block p-3">
												<span className="moto block truncate text-lg leading-tight">{m.name}</span>
												{m.info?.tagline && <span className="mt-0.5 line-clamp-1 block text-xs text-[var(--muted)]">{m.info.tagline}</span>}
												<span className="mt-2 flex items-center gap-1">
													{m.colors.slice(0, 6).map((c) => <span key={c.name} title={c.name} className="h-3.5 w-3.5 rounded-full ring-1 ring-black/15" style={{ background: swatchBg(c.swatch) }} />)}
													<span className="ml-1 text-[11px] text-[var(--muted)]">{m.colors.length} สี</span>
												</span>
											</span>
										</a>
									</li>
								))}
							</ul>
						</>}
					</>
				)}
			</main>

			<Services />
			<Steps phone={shop.phone} />
			<About shop={shop} site={site} />
			<Contact shop={shop} site={site} />
			<SiteFooter shop={shop} />
			<FloatingContact shop={shop} site={site} />
		</div>
	);
}
