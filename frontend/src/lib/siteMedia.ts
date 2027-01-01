// ✅ รูปของเว็บร้าน: ย่อรูปในเบราว์เซอร์ก่อนอัปโหลด (รูปจากมือถือ 5-10MB → ~200KB) แล้วเก็บในระบบ
const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

/** ลิงก์รูปที่อัปโหลดไว้ในระบบ ("/public/media/12/") → ลิงก์เต็มของหลังบ้าน / ลิงก์ภายนอกคงเดิม */
export function mediaUrl(u: string | undefined | null, base: string = API): string {
	if (!u) return "";
	return u.startsWith("/public/media/") ? `${base}${u}` : u;
}

async function shrink(file: File, max = 1600, quality = 0.82): Promise<Blob> {
	const img = await new Promise<HTMLImageElement>((ok, bad) => {
		const el = new Image();
		el.onload = () => ok(el);
		el.onerror = () => bad(new Error("เปิดรูปไม่ได้ ลองรูปอื่น"));
		el.src = URL.createObjectURL(file);
	});
	const scale = Math.min(1, max / Math.max(img.naturalWidth, img.naturalHeight));
	const canvas = document.createElement("canvas");
	canvas.width = Math.round(img.naturalWidth * scale);
	canvas.height = Math.round(img.naturalHeight * scale);
	const ctx = canvas.getContext("2d");
	if (!ctx) throw new Error("เบราว์เซอร์นี้ย่อรูปไม่ได้");
	ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
	URL.revokeObjectURL(img.src);
	// PNG โปร่งใส (รูปรถตัดพื้น) เก็บเป็น WebP จะได้พื้นใส / รูปถ่ายทั่วไปเป็น JPEG
	const type = file.type === "image/png" ? "image/webp" : "image/jpeg";
	const blob = await new Promise<Blob | null>((ok) => canvas.toBlob(ok, type, quality));
	if (!blob) throw new Error("ย่อรูปไม่สำเร็จ");
	return blob;
}

/** เลือกไฟล์รูป → ย่อ → อัปโหลด → ได้ลิงก์ "/public/media/<id>/" */
export async function uploadSiteImage(file: File, token: string): Promise<string> {
	if (!file.type.startsWith("image/")) throw new Error("เลือกได้เฉพาะไฟล์รูป");
	const blob = await shrink(file);
	const fd = new FormData();
	fd.append("file", blob, blob.type === "image/webp" ? "photo.webp" : "photo.jpg");
	const r = await fetch(`${API}/site/media/`, { method: "POST", headers: { Authorization: `Bearer ${token}` }, body: fd });
	const d = await r.json().catch(() => null);
	if (!r.ok || !d?.url) throw new Error(d?.error || "อัปโหลดไม่สำเร็จ");
	return d.url as string;
}
