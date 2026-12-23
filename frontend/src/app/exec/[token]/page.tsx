"use client";
// ✅ หน้าผู้ตรวจสอบ - ลิงก์ส่วนตัว (1 บัญชี 1 ลิงก์) ไม่ต้องล็อกอิน ดูการเงิน + กดรับเงินในชื่อเจ้าของลิงก์
// ข้อมูลสดจาก POS อัปเดตเองทุก 1 นาที
import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, ChevronLeft, ChevronRight, RefreshCw, X } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const REFRESH_MS = 60_000;

const money = (n: number | null | undefined) =>
	(Number(n) || 0).toLocaleString("th-TH", { minimumFractionDigits: 0, maximumFractionDigits: 2 });
const thDate = (iso: string) =>
	new Date(iso + "T00:00:00").toLocaleDateString("th-TH", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
const thTime = (iso?: string | null) =>
	iso ? new Date(iso).toLocaleTimeString("th-TH", { hour: "2-digit", minute: "2-digit" }) : "";
const thDateTime = (iso?: string | null) =>
	iso ? new Date(iso).toLocaleString("th-TH", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "";
const shift = (iso: string, days: number) => {
	const d = new Date(iso + "T00:00:00");
	d.setDate(d.getDate() + days);
	return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

type Any = any;

function Card({ title, children, right }: { title: string; children: React.ReactNode; right?: React.ReactNode }) {
	return (
		<section className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
			<div className="mb-3 flex items-center justify-between gap-2">
				<h2 className="text-lg font-semibold text-slate-900">{title}</h2>
				{right}
			</div>
			{children}
		</section>
	);
}

function Line({ label, value, strong, tone }: { label: string; value: React.ReactNode; strong?: boolean; tone?: string }) {
	return (
		<div className={`flex items-baseline justify-between gap-3 py-1.5 ${strong ? "border-t border-slate-200 pt-2 mt-1" : ""}`}>
			<span className={`text-[15px] ${strong ? "font-semibold text-slate-900" : "text-slate-600"}`}>{label}</span>
			<span className={`text-right tabular-nums ${strong ? "text-lg font-bold" : "text-[15px] font-medium"} ${tone || "text-slate-900"}`}>
				{value}
			</span>
		</div>
	);
}

function Empty({ text }: { text: string }) {
	return <p className="py-2 text-[15px] text-slate-400">{text}</p>;
}

function Stat({ label, value, sub, tone }: { label: string; value: string; sub?: string; tone: string }) {
	return (
		<div className={`rounded-2xl p-4 ${tone}`}>
			<div className="text-sm opacity-80">{label}</div>
			<div className="mt-1 text-2xl font-bold tabular-nums">{value}</div>
			{sub && <div className="mt-0.5 text-xs opacity-80">{sub}</div>}
		</div>
	);
}

// ✅ กล่องรับเงิน (โผล่จากด้านล่าง) - ปุ่มใหญ่ "ได้รับครบ" / ยอดไม่ตรง ใส่ยอดที่ได้จริง
function ReceiveSheet({ h, token, onClose, onDone }: { h: Any; token: string; onClose: () => void; onDone: (msg: string) => void }) {
	const [mismatch, setMismatch] = useState(false);
	const [amount, setAmount] = useState(String(h.total));
	const [note, setNote] = useState("");
	const [busy, setBusy] = useState(false);
	const [err, setErr] = useState("");

	const send = async (full: boolean) => {
		if (busy) return;
		const amt = Number(amount);
		if (!full && (amount.trim() === "" || isNaN(amt) || amt < 0)) {
			setErr("ใส่ยอดที่ได้รับจริงเป็นตัวเลข");
			return;
		}
		setBusy(true);
		setErr("");
		try {
			const res = await fetch(`${API}/exec-view/${encodeURIComponent(token)}/receive/`, {
				method: "POST",
				headers: { "Content-Type": "application/json" },
				body: JSON.stringify(full ? { id: h.id } : { id: h.id, received_amount: amt, note }),
			});
			const body = await res.json().catch(() => ({}));
			if (!res.ok) throw new Error(body.error || "รับเงินไม่สำเร็จ");
			onDone(full ? `รับเงินจาก ${h.sender} ${money(h.total)} บาทแล้ว` : `บันทึกยอดที่รับ ${money(amt)} บาทแล้ว`);
		} catch (e: any) {
			setErr(e.message);
		} finally {
			setBusy(false);
		}
	};

	return (
		<div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 sm:items-center" onClick={onClose}>
			<div
				className="w-full max-w-md rounded-t-3xl bg-white p-5 pb-[max(1.25rem,env(safe-area-inset-bottom))] shadow-xl sm:rounded-3xl"
				onClick={(e) => e.stopPropagation()}
			>
				<div className="flex items-start justify-between gap-3">
					<div>
						<div className="text-sm text-slate-500">รับเงินจาก</div>
						<div className="text-xl font-semibold">{h.sender}</div>
						<div className="text-sm text-slate-500">
							{h.items} รายการ · ส่งเมื่อ {thDateTime(h.created_at)}
							{h.send_to && ` · ส่งให้ ${h.send_to}`}
						</div>
					</div>
					<button onClick={onClose} className="rounded-full bg-slate-100 p-2" aria-label="ปิด">
						<X size={18} />
					</button>
				</div>
				<div className="my-4 text-center text-4xl font-bold tabular-nums">{money(h.total)} <span className="text-xl">บาท</span></div>
				{!mismatch ? (
					<>
						<button
							onClick={() => send(true)}
							disabled={busy}
							className="flex w-full items-center justify-center gap-2 rounded-2xl bg-emerald-600 py-4 text-lg font-semibold text-white disabled:opacity-60"
						>
							<CheckCircle2 size={22} /> {busy ? "กำลังบันทึก..." : "ได้รับครบ"}
						</button>
						<button onClick={() => setMismatch(true)} className="mt-3 w-full rounded-2xl border border-amber-300 py-3 text-base font-semibold text-amber-800">
							ยอดไม่ตรง
						</button>
					</>
				) : (
					<div className="space-y-3">
						<label className="block text-sm font-semibold text-slate-700">
							ได้รับจริงกี่บาท
							<input
								inputMode="decimal"
								value={amount}
								onChange={(e) => setAmount(e.target.value)}
								className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-3 text-xl tabular-nums"
							/>
						</label>
						<label className="block text-sm font-semibold text-slate-700">
							หมายเหตุ
							<input
								value={note}
								onChange={(e) => setNote(e.target.value)}
								placeholder="เช่น ขาด 500 จะนำมาส่งพรุ่งนี้"
								className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-3 text-base"
							/>
						</label>
						<button
							onClick={() => send(false)}
							disabled={busy}
							className="w-full rounded-2xl bg-amber-500 py-4 text-lg font-semibold text-white disabled:opacity-60"
						>
							{busy ? "กำลังบันทึก..." : "ยืนยันยอดที่รับ"}
						</button>
						<button onClick={() => setMismatch(false)} className="w-full py-2 text-sm text-slate-500">
							กลับ
						</button>
					</div>
				)}
				{err && <p className="mt-3 rounded-lg bg-rose-50 p-2 text-sm text-rose-700">{err}</p>}
			</div>
		</div>
	);
}

export default function ExecPage({ params }: { params: { token: string } }) {
	const [date, setDate] = useState<string | null>(null);
	const [data, setData] = useState<Any>(null);
	const [error, setError] = useState("");
	const [loading, setLoading] = useState(false);
	const [recv, setRecv] = useState<Any>(null);
	const [flash, setFlash] = useState("");

	const load = useCallback(async () => {
		setLoading(true);
		try {
			const q = date ? `?date=${date}` : "";
			const res = await fetch(`${API}/exec-view/${encodeURIComponent(params.token)}/${q}`, { cache: "no-store" });
			const body = await res.json().catch(() => ({}));
			if (!res.ok) {
				setError(body.error || "เปิดข้อมูลไม่ได้");
				setData(null);
			} else {
				setError("");
				setData(body);
			}
		} catch {
			setError("เชื่อมต่อระบบไม่ได้ ลองใหม่อีกครั้ง");
		} finally {
			setLoading(false);
		}
	}, [date, params.token]);

	useEffect(() => {
		load();
		const t = setInterval(load, REFRESH_MS);
		return () => clearInterval(t);
	}, [load]);

	if (error && !data) {
		return (
			<main className="grid min-h-screen place-items-center bg-slate-100 p-6 text-center text-slate-800">
				<div>
					<p className="text-xl font-semibold">{error}</p>
					<p className="mt-2 text-slate-500">ขอลิงก์ใหม่จากเจ้าของร้าน (ลิงก์ถูกเปลี่ยน หรือบัญชีถูกปิด)</p>
				</div>
			</main>
		);
	}
	if (!data) {
		return <main className="grid min-h-screen place-items-center bg-slate-100 text-slate-500">กำลังโหลด...</main>;
	}

	const d = data;
	const isToday = d.date === d.today;
	const cash = d.cash;

	return (
		<main className="min-h-screen bg-slate-100 pb-10 text-slate-900">
			<header className="sticky top-0 z-10 bg-slate-900 px-4 pb-3 pt-[max(0.75rem,env(safe-area-inset-top))] text-white shadow">
				<div className="mx-auto max-w-3xl">
					<div className="flex items-center justify-between">
						<div className="text-sm opacity-80">
							สรุปการเงินร้าน{d.viewer?.name ? ` · ${d.viewer.name} (ผู้ตรวจสอบ)` : ""}
						</div>
						<button onClick={load} className="flex items-center gap-1 rounded-full bg-white/10 px-3 py-1 text-xs" aria-label="โหลดใหม่">
							<RefreshCw size={13} className={loading ? "animate-spin" : ""} /> {thTime(d.generated_at)}
						</button>
					</div>
					<div className="mt-2 flex items-center gap-2">
						<button onClick={() => setDate(shift(d.date, -1))} className="rounded-full bg-white/10 p-2" aria-label="วันก่อน">
							<ChevronLeft size={20} />
						</button>
						<div className="flex-1 text-center text-base font-semibold sm:text-lg">{thDate(d.date)}</div>
						<button
							onClick={() => setDate(shift(d.date, 1))}
							disabled={isToday}
							className="rounded-full bg-white/10 p-2 disabled:opacity-30"
							aria-label="วันถัดไป"
						>
							<ChevronRight size={20} />
						</button>
					</div>
					<div className="mt-2 flex justify-center gap-2">
						{!isToday && (
							<button onClick={() => setDate(null)} className="rounded-full bg-orange-500 px-4 py-1.5 text-sm font-semibold">
								กลับไปวันนี้
							</button>
						)}
						<input
							type="date"
							value={d.date}
							max={d.today}
							onChange={(e) => e.target.value && setDate(e.target.value)}
							className="rounded-full bg-white/10 px-3 py-1 text-sm text-white [color-scheme:dark]"
							aria-label="เลือกวันที่"
						/>
					</div>
				</div>
			</header>

			<div className="mx-auto mt-4 grid max-w-3xl gap-4 px-4">
				{flash && (
					<div className="flex items-center gap-2 rounded-2xl bg-emerald-600 p-3 text-[15px] font-semibold text-white">
						<CheckCircle2 size={20} /> {flash}
					</div>
				)}

				{/* ✅ เงินรอรับ - อยู่บนสุด กดรับได้เลย */}
				{d.handovers_pending.length > 0 && (
					<section className="rounded-2xl bg-amber-50 p-4 ring-2 ring-amber-300">
						<h2 className="mb-2 text-lg font-semibold text-amber-900">เงินรอรับ {d.handovers_pending.length} รายการ</h2>
						<ul className="divide-y divide-amber-200">
							{d.handovers_pending.map((h: Any) => (
								<li key={h.number} className="flex items-center gap-3 py-2.5">
									<div className="min-w-0 flex-1">
										<div className="font-semibold">
											{h.sender}
											{h.send_to && <span className="font-normal text-slate-600"> → {h.send_to}</span>}
										</div>
										<div className="text-sm text-slate-500">
											{money(h.total)} บาท · {h.items} รายการ · {thDateTime(h.created_at)}
										</div>
									</div>
									<button
										onClick={() => setRecv(h)}
										className="shrink-0 rounded-xl bg-emerald-600 px-4 py-2.5 text-base font-semibold text-white"
									>
										รับเงิน
									</button>
								</li>
							))}
						</ul>
					</section>
				)}

				{/* ตัวเลขหลัก */}
				<div className="grid grid-cols-2 gap-3">
					<Stat label="ขายรถ" value={`${d.sales.count} คัน`} sub={`${money(d.sales.amount)} บาท`} tone="bg-orange-500 text-white" />
					<Stat label="เงินสดในลิ้นชัก" value={money(cash.closing)} sub="บาท (คงเหลือ)" tone="bg-emerald-600 text-white" />
					<Stat label="เงินโอนเข้า" value={money(d.transfer.income)} sub="บาท" tone="bg-sky-600 text-white" />
					<Stat
						label="พนักงานค้างส่ง"
						value={money(d.unsent.total)}
						sub={`บาท · ${d.unsent.by_person.length} คน (ตอนนี้)`}
						tone={d.unsent.total > 0 ? "bg-rose-600 text-white" : "bg-slate-700 text-white"}
					/>
				</div>

				{/* ขายรถ */}
				<Card title="ขายรถ" right={<span className="text-sm text-slate-500">เดือนนี้ {d.sales.month_count} คัน · {money(d.sales.month_amount)}</span>}>
					{d.sales.by_type.length > 0 && (
						<div className="mb-2 flex flex-wrap gap-2">
							{d.sales.by_type.map((t: Any) => (
								<span key={t.type} className="rounded-full bg-orange-50 px-3 py-1 text-sm text-orange-700 ring-1 ring-orange-200">
									{t.type} {t.count} คัน · {money(t.amount)}
								</span>
							))}
						</div>
					)}
					{d.sales.rows.length === 0 ? (
						<Empty text="ไม่มีการขายในวันนี้" />
					) : (
						<ul className="divide-y divide-slate-100">
							{d.sales.rows.map((r: Any) => (
								<li key={r.doc} className="py-2.5">
									<div className="flex justify-between gap-3">
										<span className="font-semibold">{r.model}</span>
										<span className="tabular-nums font-semibold">{money(r.price)}</span>
									</div>
									<div className="mt-0.5 text-sm text-slate-500">
										{r.customer} · {r.method}
										{r.pay_with ? ` · จ่าย${r.pay_with}` : ""}
										{r.bank ? ` (${r.bank})` : ""}
										{r.down_payment > 0 ? ` · ดาวน์ ${money(r.down_payment)}` : ""}
									</div>
									<div className="text-xs text-slate-400">
										{r.doc} · ขายโดย {r.seller} · {thTime(r.time)}
										{r.pending && <span className="ml-1 rounded bg-amber-100 px-1.5 text-amber-700">รอจบรายการ</span>}
									</div>
								</li>
							))}
						</ul>
					)}
				</Card>

				{/* เงินสดในลิ้นชัก */}
				<Card title="เงินสดในลิ้นชัก">
					<Line label="ยอดยกมา" value={money(cash.opening)} />
					<Line label="+ รับเงินสด" value={money(cash.income)} tone="text-emerald-700" />
					{cash.cash_in > 0 && <Line label="+ เปิดบิล" value={money(cash.cash_in)} tone="text-emerald-700" />}
					<Line label="− ส่งเงิน (รับแล้ว)" value={money(cash.sent)} tone="text-rose-700" />
					<Line label="− รายจ่าย" value={money(cash.expense)} tone="text-rose-700" />
					{cash.change > 0 && <Line label="− ทอนเงิน" value={money(cash.change)} tone="text-rose-700" />}
					{cash.deposit_return > 0 && <Line label="− คืนมัดจำ" value={money(cash.deposit_return)} tone="text-rose-700" />}
					<Line label="คงเหลือในลิ้นชัก" value={money(cash.closing)} strong />
					{cash.counted !== null && (
						<div className={`mt-2 rounded-lg p-2.5 text-sm ${cash.diff === 0 ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-800"}`}>
							นับเงินจริง {money(cash.counted)} บาท {cash.counted_by ? `โดย ${cash.counted_by}` : ""}
							{cash.diff !== 0 && cash.diff !== null && ` · ${cash.diff > 0 ? "เกิน" : "ขาด"} ${money(Math.abs(cash.diff))} บาท`}
							{cash.diff === 0 && " · ตรงกับระบบ"}
						</div>
					)}
				</Card>

				{/* ส่งเงิน */}
				<Card title="ส่งเงิน (ใครส่ง · ใครรับ)">
					{d.handovers.filter((h: Any) => h.status !== "pending").length === 0 ? (
						<Empty text="ไม่มีการรับเงินในวันนี้" />
					) : (
						<ul className="divide-y divide-slate-100">
							{d.handovers
								.filter((h: Any) => h.status !== "pending")
								.map((h: Any) => (
									<li key={h.number} className="py-2.5">
										<div className="flex justify-between gap-3">
											<span className="font-semibold">
												{h.sender} → {h.received_by || "-"}
											</span>
											<span className="font-semibold tabular-nums">
												{money(h.received_amount ?? h.total)}
											</span>
										</div>
										<div className="mt-0.5 text-sm text-slate-500">
											{h.items} รายการ · รับเมื่อ {thDateTime(h.received_at)}
											{h.send_to && h.send_to !== h.received_by && ` · รับแทน ${h.send_to}`}
											{h.status === "mismatch" && (
												<span className="ml-1 rounded bg-rose-100 px-1.5 text-rose-700">
													ยอดไม่ตรง (ควรได้ {money(h.total)})
												</span>
											)}
										</div>
										{h.note && <div className="text-xs text-slate-400">หมายเหตุ: {h.note}</div>}
									</li>
								))}
						</ul>
					)}
				</Card>

				{/* ค้างส่ง */}
				<Card title="เงินสดค้างส่ง (ตอนนี้)">
					{d.unsent.by_person.length === 0 ? (
						<Empty text="ไม่มีใครค้างส่งเงิน" />
					) : (
						<>
							{d.unsent.by_person.map((p: Any) => (
								<div key={p.name} className="flex justify-between gap-3 py-1.5">
									<div>
										<div className="text-[15px] font-medium">{p.name}</div>
										<div className="text-xs text-slate-500">
											{p.count} รายการ {p.oldest ? `· ค้างตั้งแต่ ${thDateTime(p.oldest)}` : ""}
										</div>
									</div>
									<span className="font-semibold tabular-nums text-rose-700">{money(p.amount)}</span>
								</div>
							))}
							<Line label="รวมค้างส่ง" value={money(d.unsent.total)} strong tone="text-rose-700" />
						</>
					)}
				</Card>

				{/* เงินโอน */}
				<Card title="เงินโอนเข้า (แยกบัญชี)">
					{d.transfer.by_bank.length === 0 ? (
						<Empty text="ไม่มีเงินโอนเข้าในวันนี้" />
					) : (
						<>
							{d.transfer.by_bank.map((b: Any) => (
								<Line key={b.bank} label={`${b.bank} (${b.count} รายการ)`} value={money(b.amount)} />
							))}
							<Line label="รวมเงินโอนเข้า" value={money(d.transfer.income)} strong tone="text-sky-700" />
							<details className="mt-2 text-sm">
								<summary className="cursor-pointer text-slate-500">ดูรายการโอนทั้งหมด</summary>
								<ul className="mt-1 divide-y divide-slate-100">
									{d.transfer.rows.map((r: Any, i: number) => (
										<li key={i} className="flex justify-between gap-3 py-1.5">
											<span className="text-slate-600">
												{r.description} <span className="text-xs text-slate-400">· {r.bank}</span>
											</span>
											<span className="tabular-nums">{money(r.amount)}</span>
										</li>
									))}
								</ul>
							</details>
						</>
					)}
				</Card>

				{/* รายจ่าย */}
				<Card title="รายจ่าย">
					{d.expenses.rows.length === 0 ? (
						<Empty text="ไม่มีรายจ่ายในวันนี้" />
					) : (
						<>
							{d.expenses.rows.map((e: Any, i: number) => (
								<Line
									key={i}
									label={`${e.description || "-"}${e.by ? ` · ${e.by}` : ""}${e.section === "เงินโอน" ? " (โอน)" : ""}`}
									value={money(e.amount)}
								/>
							))}
							<Line label="รวมรายจ่าย" value={money(d.expenses.total)} strong tone="text-rose-700" />
						</>
					)}
					{d.expense_requests.count > 0 && (
						<div className="mt-3 rounded-xl bg-amber-50 p-3 text-sm ring-1 ring-amber-200">
							<div className="font-semibold text-amber-800">
								คำขอเบิกรออนุมัติ {d.expense_requests.count} รายการ · {money(d.expense_requests.total)} บาท
							</div>
							{d.expense_requests.rows.map((r: Any, i: number) => (
								<div key={i} className="flex justify-between gap-3 pt-1 text-amber-900">
									<span>
										{r.description} · {r.by}
									</span>
									<span className="tabular-nums">{money(r.amount)}</span>
								</div>
							))}
						</div>
					)}
				</Card>

				{/* งานบริการ */}
				<Card title="งานบริการ (ซ่อม / ต่อภาษี ฯลฯ)">
					{d.service.count === 0 ? (
						<Empty text="ไม่มีงานบริการในวันนี้" />
					) : (
						<>
							{d.service.by_type.map((s: Any) => (
								<Line key={s.type} label={`${s.type} (${s.count} งาน)`} value={money(s.amount)} />
							))}
							<Line label="รวม" value={money(d.service.amount)} strong />
						</>
					)}
				</Card>

				{/* NPG */}
				<Card title="ผ่อนกับร้าน (NPG)">
					<Line label={`รับค่างวด (${d.npg.payments_count} รายการ)`} value={money(d.npg.payments_amount)} />
					{d.npg.late_fee > 0 && <Line label="ค่าปรับที่เก็บได้" value={money(d.npg.late_fee)} />}
					{d.npg.fees_amount > 0 && <Line label="ค่าธรรมเนียม" value={money(d.npg.fees_amount)} />}
					<Line label="ลูกค้าที่ยังผ่อนอยู่" value={`${d.npg.active_accounts} ราย`} />
					<Line
						label="เลยกำหนดจ่าย (ตอนนี้)"
						value={`${d.npg.overdue_accounts} ราย`}
						tone={d.npg.overdue_accounts > 0 ? "text-rose-700" : undefined}
					/>
					<Line label="ยอดคงค้างทั้งหมด" value={money(d.npg.remaining)} strong />
				</Card>

				<p className="text-center text-xs text-slate-400">ข้อมูลอัปเดตเองทุก 1 นาที · หน้านี้ดูได้อย่างเดียว</p>
			</div>
			{recv && (
				<ReceiveSheet
					h={recv}
					token={params.token}
					onClose={() => setRecv(null)}
					onDone={(msg) => {
						setRecv(null);
						setFlash(msg);
						setTimeout(() => setFlash(""), 6000);
						load();
					}}
				/>
			)}
		</main>
	);
}
