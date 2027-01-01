import Catalog, { CatalogData } from "./Catalog";

// ✅ หน้าสาธารณะ - ข้อมูลจากสต็อกจริงใน POS (อัปเดตทุก 1 นาที)
const API = process.env.API_URL || process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export const revalidate = 60;

async function load(): Promise<CatalogData | null> {
	try {
		const r = await fetch(`${API}/public/catalog/`, { next: { revalidate: 60 } });
		if (!r.ok) return null;
		return await r.json();
	} catch {
		return null;
	}
}

export default async function CatalogPage() {
	const data = await load();
	return <Catalog data={data} />;
}
