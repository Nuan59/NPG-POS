// ✅ โหลดข้อมูลเว็บร้านจากสต็อกจริงใน POS (ฝั่ง server, อัปเดตทุก 1 นาที)
import type { CatalogData } from "./ui";

export const API = process.env.API_URL || process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export const PUBLIC_API = process.env.NEXT_PUBLIC_API_URL || API;

export async function loadCatalog(): Promise<CatalogData | null> {
	try {
		const r = await fetch(`${API}/public/catalog/`, { next: { revalidate: 60 } });
		if (!r.ok) return null;
		return await r.json();
	} catch {
		return null;
	}
}

/** รูปสำหรับพรีวิวตอนแชร์ลิงก์ (ต้องเป็นลิงก์เต็ม) */
export function absImage(u: string | undefined): string | undefined {
	if (!u) return undefined;
	return u.startsWith("/public/media/") ? `${PUBLIC_API}${u}` : u;
}
