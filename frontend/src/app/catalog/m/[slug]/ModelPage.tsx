"use client";
// ✅ หน้ารุ่น: เวทีเปลี่ยนสี + จุดเด่น + รูปเพิ่ม + คลิป + รุ่นอื่นในร้าน (ไม่มีราคา)
import { useEffect, useRef, useState, type CSSProperties } from "react";
import { mediaUrl } from "@/lib/siteMedia";
import { Contact, FloatingContact, LineIcon, PhoneIcon, SiteFooter, SiteHeader, tel } from "../../Sections";
import { BikeImage, ColorTags, FALLBACK_SHOP, InStock, isReady, SPEC_FIELDS, Stage, share, swatchBg, useStill, type CatalogData } from "../../ui";

/** ลิงก์ YouTube → ลิงก์ฝัง (youtube-nocookie) / ลิงก์อื่นไม่ฝัง */
function youtubeEmbed(u: string): string {
	const m = u.match(/(?:youtube\.com\/(?:watch\?v=|shorts\/|embed\/)|youtu\.be\/)([\w-]{11})/);
	return m ? `https://www.youtube-nocookie.com/embed/${m[1]}` : "";
}

/** ✅ เมนูหัวข้อของหน้ารุ่น: ติดใต้แถบเมนูหลักตอนเลื่อน + ไฮไลต์หัวข้อที่กำลังดู */
function SectionMenu({ items }: { items: [string, string][] }) {
	const [top, setTop] = useState(60);
	const [on, setOn] = useState(items[0]?.[0] || "");
	const bar = useRef<HTMLDivElement>(null);
	useEffect(() => {
		const h = document.querySelector("header");
		if (!h) return;
		const fit = () => setTop(h.getBoundingClientRect().height);
		fit();
		const ro = new ResizeObserver(fit); ro.observe(h);
		return () => ro.disconnect();
	}, []);
	useEffect(() => {
		const onScroll = () => {
			let cur = items[0]?.[0] || "";
			for (const [id] of items) {
				const el = document.getElementById(id);
				if (el && el.getBoundingClientRect().top < top + 120) cur = id;
			}
			setOn(cur);
		};
		onScroll();
		window.addEventListener("scroll", onScroll, { passive: true });
		return () => window.removeEventListener("scroll", onScroll);
	}, [items, top]);
	// เลื่อนแถบเมนูให้เห็นหัวข้อที่เลือก (มือถือ)
	useEffect(() => {
		const el = bar.current?.querySelector<HTMLElement>(`[data-id="${on}"]`);
		const row = bar.current;
		if (el && row) row.scrollTo({ left: el.offsetLeft - 16, behavior: "smooth" });
	}, [on]);
	return (
		<div className="sticky z-30 -mx-4 mt-6 border-y border-[var(--line)] bg-[var(--paper)]/95 px-4 backdrop-blur" style={{ top }}>
			<div ref={bar} className="flex gap-1 overflow-x-auto py-2 [scrollbar-width:none]">
				{items.map(([id, label]) => (
					<a key={id} data-id={id} href={`#${id}`} aria-current={on === id ? "true" : undefined}
						className={`shrink-0 rounded-full px-4 py-2 text-sm font-semibold transition ${on === id ? "bg-[var(--asphalt)] text-white" : "text-[var(--muted)] hover:bg-white hover:text-[var(--asphalt)]"}`}>{label}</a>
				))}
			</div>
		</div>
	);
}

export default function ModelPage({ data, slug }: { data: CatalogData | null; slug: string }) {
	const shop = data?.shop || FALLBACK_SHOP;
	const site = data?.site;
	const model = data?.models.find((m) => m.slug === slug);
	const [tone, setTone] = useState(0);
	const [photo, setPhoto] = useState<string | null>(null);
	const still = useStill();

	if (!model) {
		return (
			<div>
				<SiteHeader shop={shop} site={site} home={false} />
				<main className="mx-auto max-w-xl px-4 py-24 text-center">
					<h1 className="moto text-3xl">รุ่นนี้ขายหมดแล้ว</h1>
					<p className="mt-3 text-[var(--muted)]">รถในร้านเปลี่ยนทุกวัน ดูรุ่นที่มีตอนนี้ หรือโทรถามว่าจะมีรถเข้าเมื่อไหร่</p>
					<div className="mt-6 flex justify-center gap-2">
						<a href="/catalog#new" className="inline-flex min-h-11 items-center rounded-lg bg-[var(--asphalt)] px-5 font-semibold text-white">ดูรถที่มีในร้าน</a>
						<a href={tel(shop.phone)} className="inline-flex min-h-11 items-center rounded-lg bg-[var(--brand)] px-5 font-semibold text-white">โทร {shop.phone}</a>
					</div>
				</main>
				<SiteFooter shop={shop} />
			</div>
		);
	}

	const info = model.info;
	const highlights = (info.highlights || "").split("\n").filter(Boolean);
	const video = info.video_url ? youtubeEmbed(info.video_url) : "";
	const others = (data?.models || []).filter((m) => m.slug !== model.slug && (m.brand === model.brand || (info.category && m.info.category === info.category))).slice(0, 8);
	const col = model.colors[tone];
	const specs = SPEC_FIELDS.filter(([k]) => info.specs?.[k]).map(([k, l]) => [l, info.specs![k]] as [string, string]);
	const catName = (data?.categories || []).find(([v]) => v === info.category)?.[1] || "";
	const readyColors = model.colors.filter((c) => isReady(c)).length;
	const quick: [string, string][] = [
		["ยี่ห้อ", model.brand], ["รุ่น", model.name],
		...(catName ? [["ประเภท", catName] as [string, string]] : []),
		...(model.codes.length ? [["รหัสรุ่น", model.codes.join(", ")] as [string, string]] : []),
		["สีที่มี", `${model.colors.length} สี`],
		["สถานะ", isReady(model) ? `พร้อมส่ง ${readyColors} สี` : "สั่งจอง โทรถามวันรถเข้า"],
	];
	const menu: [string, string][] = [["overview", "ภาพรวม"], ["spec", "ข้อมูลและสเปก"],
		...(highlights.length ? [["highlights", "จุดเด่น"] as [string, string]] : []),
		...(info.gallery.length || video ? [["media", "รูปและคลิป"] as [string, string]] : []),
		...(others.length ? [["others", "รุ่นอื่น"] as [string, string]] : []),
		["contact", "ติดต่อซื้อรถ"]];

	return (
		<div>
			<SiteHeader shop={shop} site={site} home={false} />
			<main className="mx-auto max-w-6xl px-4 pb-16">
				<nav aria-label="ตำแหน่งหน้า" className="pt-5 text-sm text-[var(--muted)]">
					<a href="/catalog#new" className="font-semibold text-[var(--asphalt)] hover:underline">รถในร้าน</a>
					<span className="px-2">/</span>{model.brand}<span className="px-2">/</span><span className="text-[var(--asphalt)]">{model.name}</span>
				</nav>

				<section id="overview" className="mt-4 scroll-mt-40 overflow-hidden rounded-[28px]" style={{ background: "linear-gradient(180deg,#f4f6f7 0%,#e6e9eb 100%)" }}>
					<div className="grid items-center gap-4 p-4 sm:p-8 md:grid-cols-[1.35fr_1fr]">
						<Stage model={model} tone={tone} still={still} />
						<div>
							<p className="text-sm font-semibold text-[var(--brand-strong)]">{model.brand}</p>
							<h1 className="moto mt-1 text-5xl leading-[1.05] sm:text-6xl">{model.name}</h1>
							{info.tagline && <p className="mt-3 max-w-sm text-base text-[#3b4250]">{info.tagline}</p>}
							{!!model.codes.length && <p className="mt-2 text-xs text-[var(--muted)]">รหัสรุ่น {model.codes.join(", ")}</p>}
							<InStock model={model} color={model.colors[tone]} />
							<ColorTags model={model} tone={tone} onPick={setTone} />
							<div className="mt-6 grid gap-2 sm:flex sm:flex-wrap">
								<a href={tel(shop.phone)} className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg bg-[var(--brand)] px-5 text-lg font-semibold text-white hover:bg-[var(--brand-strong)]">
									<PhoneIcon className="h-5 w-5" /> {isReady(model) ? "โทรถามราคา" : "โทรจองรุ่นนี้"}
								</a>
								{site?.line_url && (
									<a href={site.line_url} target="_blank" rel="noreferrer" className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg bg-[#06c755] px-5 font-semibold text-white">
										<LineIcon className="h-5 w-5" /> ทักไลน์ถามรุ่นนี้
									</a>
								)}
								<button type="button" onClick={() => share(`${model.brand} ${model.name}${col ? ` สี${col.name}` : ""} - ${shop.name}`)}
									className="inline-flex min-h-12 items-center justify-center rounded-lg border border-[#1e2432]/25 bg-white/60 px-5 font-semibold hover:bg-white">แชร์รุ่นนี้</button>
							</div>
						</div>
					</div>
				</section>

				<SectionMenu items={menu} />

				{/* ข้อมูลรุ่น + สเปก */}
				<section id="spec" className="mt-10 scroll-mt-40 grid gap-6 lg:grid-cols-[1fr_1.4fr]">
					<div>
						<h2 data-slide="" className="cat-accent moto text-2xl">ข้อมูลรุ่น</h2>
						<dl className="mt-5 divide-y divide-[var(--line)] rounded-2xl bg-white ring-1 ring-[var(--line)]">
							{quick.map(([k, v]) => (
								<div key={k} className="flex gap-4 px-4 py-3 text-[15px]">
									<dt className="w-24 shrink-0 text-[var(--muted)]">{k}</dt>
									<dd className={`font-semibold ${k === "สถานะ" ? (isReady(model) ? "text-emerald-700" : "text-amber-700") : ""}`}>{v}</dd>
								</div>
							))}
						</dl>
						<div className="mt-4 rounded-2xl bg-[var(--asphalt)] p-5 text-white">
							<p className="moto text-xl">สนใจรุ่นนี้?</p>
							<p className="mt-1 text-sm text-white/75">ถามราคา โปรโมชั่น ดาวน์ ผ่อน หรือนัดดูรถที่ร้านได้เลย</p>
							<div className="mt-4 grid gap-2 sm:grid-cols-2">
								<a href={tel(shop.phone)} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-[var(--brand)] px-4 font-semibold hover:bg-[var(--brand-strong)]"><PhoneIcon className="h-5 w-5" /> โทร {shop.phone}</a>
								{site?.line_url && <a href={site.line_url} target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-[#06c755] px-4 font-semibold"><LineIcon className="h-5 w-5" /> ทักไลน์</a>}
							</div>
						</div>
					</div>
					<div>
						<h2 data-slide="" className="cat-accent moto text-2xl">สเปกรถ</h2>
						{specs.length ? (
							<table className="mt-5 w-full overflow-hidden rounded-2xl bg-white text-[15px] ring-1 ring-[var(--line)]">
								<tbody>
									{specs.map(([k, v], i) => (
										<tr key={k} className={i % 2 ? "bg-[#f7f6f3]" : ""}>
											<th scope="row" className="w-40 px-4 py-3 text-left align-top font-normal text-[var(--muted)]">{k}</th>
											<td className="px-4 py-3 font-semibold">{v}</td>
										</tr>
									))}
								</tbody>
							</table>
						) : (
							<p className="mt-5 rounded-2xl bg-white p-6 text-[var(--muted)] ring-1 ring-[var(--line)]">ร้านกำลังใส่สเปกรุ่นนี้ อยากรู้ข้อไหนโทรหรือทักไลน์ถามได้เลย</p>
						)}
						<p className="mt-2 text-xs text-[var(--muted)]">สเปกอาจต่างกันตามปีรุ่น ถามร้านเพื่อยืนยันอีกครั้ง</p>
					</div>
				</section>

				{(highlights.length > 0 || info.gallery.length > 0 || video) && (
					<div className="mt-12 grid gap-10 lg:grid-cols-[1fr_1.4fr]">
						{highlights.length > 0 && (
							<section id="highlights" className="scroll-mt-40">
								<h2 data-slide="" className="cat-accent moto text-2xl">จุดเด่นของรุ่นนี้</h2>
								<ul className="mt-5 space-y-3">
									{highlights.map((h, i) => (
										<li key={h} data-slide="" style={{ "--i": i + 1 } as CSSProperties} className="flex gap-3 text-[15px]">
											<span aria-hidden className="mt-1.5 h-3 w-5 shrink-0 -skew-x-12 rounded-sm bg-[var(--brand)]" />
											<span>{h}</span>
										</li>
									))}
								</ul>
							</section>
						)}
						{(info.gallery.length > 0 || video) && (
							<section id="media" className={`scroll-mt-40 ${highlights.length ? "" : "lg:col-span-2"}`}>
								<h2 data-slide="" className="cat-accent moto text-2xl">รูปและคลิป</h2>
								{video && (
									<div className="mt-5 aspect-video overflow-hidden rounded-2xl bg-black">
										<iframe src={video} title={`คลิป ${model.brand} ${model.name}`} loading="lazy" allow="accelerometer; encrypted-media; gyroscope; picture-in-picture" allowFullScreen className="h-full w-full border-0" />
									</div>
								)}
								{info.gallery.length > 0 && (
									<ul className="mt-3 grid grid-cols-3 gap-2 sm:grid-cols-4">
										{info.gallery.map((u, i) => (
											<li key={u + i}>
												<button type="button" onClick={() => setPhoto(u)} className="block aspect-square w-full overflow-hidden rounded-xl bg-white ring-1 ring-[var(--line)] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[var(--brand)]">
													{/* eslint-disable-next-line @next/next/no-img-element */}
													<img src={mediaUrl(u)} alt={`${model.name} รูปที่ ${i + 1}`} loading="lazy" referrerPolicy="no-referrer" className="h-full w-full object-cover transition-transform duration-500 hover:scale-105" />
												</button>
											</li>
										))}
									</ul>
								)}
							</section>
						)}
					</div>
				)}

				{others.length > 0 && (
					<section id="others" className="mt-14 scroll-mt-40">
						<h2 data-slide="" className="cat-accent moto text-2xl">รุ่นอื่นในร้าน</h2>
						<ul className="mt-5 flex snap-x gap-3 overflow-x-auto pb-2 [scrollbar-width:none]">
							{others.map((m, i) => (
								<li key={m.slug} data-slide="right" style={{ "--i": i } as CSSProperties} className="w-[46vw] max-w-[220px] shrink-0 snap-start">
									<a href={`/catalog/m/${m.slug}`} className="group block overflow-hidden rounded-2xl bg-white ring-1 ring-[var(--line)] hover:shadow-lg">
										<span className="block aspect-[4/3] bg-[var(--kerb)] p-3"><BikeImage src={m.image} brand={m.brand} name={m.name} /></span>
										<span className="block p-3">
											<span className="moto block truncate text-lg">{m.name}</span>
											<span className="mt-1 flex gap-1">{m.colors.slice(0, 6).map((c) => <span key={c.name} className="h-3 w-3 rounded-full ring-1 ring-black/15" style={{ background: swatchBg(c.swatch) }} />)}</span>
										</span>
									</a>
								</li>
							))}
						</ul>
					</section>
				)}
			</main>

			<Contact shop={shop} site={site} />
			<SiteFooter shop={shop} />
			<FloatingContact shop={shop} site={site} />

			{photo && (
				<div role="dialog" aria-modal="true" aria-label="ดูรูปใหญ่" className="fixed inset-0 z-[60] grid place-items-center bg-black/85 p-4" onClick={() => setPhoto(null)}
					onKeyDown={(e) => e.key === "Escape" && setPhoto(null)}>
					{/* eslint-disable-next-line @next/next/no-img-element */}
					<img src={mediaUrl(photo)} alt="" referrerPolicy="no-referrer" className="max-h-[85vh] max-w-full rounded-xl object-contain" />
					<button type="button" autoFocus onClick={() => setPhoto(null)} className="absolute right-4 top-4 grid h-11 w-11 place-items-center rounded-full bg-white/15 text-2xl text-white">×</button>
				</div>
			)}
		</div>
	);
}
