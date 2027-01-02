// ✅ วันที่แบบไทย (พ.ศ.) สำหรับเอกสาร - ใช้ร่วมกันทุกใบ จะได้ไม่ต้องเขียนวันที่เองตอนพิมพ์
const MONTHS = ["มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน", "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม"];

/** "2027-01-02" / Date → {d, m, y(ค.ศ.)} - อ่านวันที่แบบ YYYY-MM-DD ตรงๆ ไม่ผ่าน timezone (กันวันเลื่อน) */
function parts(v?: string | Date | null) {
	if (typeof v === "string") {
		const m = v.match(/^(\d{4})-(\d{2})-(\d{2})/);
		if (m) return { d: +m[3], m: +m[2], y: +m[1] };
	}
	const dt = v ? new Date(v) : new Date();
	const ok = !Number.isNaN(dt.getTime()) ? dt : new Date();
	return { d: ok.getDate(), m: ok.getMonth() + 1, y: ok.getFullYear() };
}

/** 02/01/2570 */
export function thaiShortDate(v?: string | Date | null): string {
	const p = parts(v);
	return `${String(p.d).padStart(2, "0")}/${String(p.m).padStart(2, "0")}/${p.y + 543}`;
}

/** 2 มกราคม 2570 */
export function thaiLongDate(v?: string | Date | null): string {
	const p = parts(v);
	return `${p.d} ${MONTHS[p.m - 1]} ${p.y + 543}`;
}

/** วันนี้ตามเวลาเครื่อง เป็น YYYY-MM-DD */
export function todayISO(): string {
	const d = new Date();
	return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
