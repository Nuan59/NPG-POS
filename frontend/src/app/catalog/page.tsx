import Catalog from "./Catalog";
import { loadCatalog } from "./data";

// ✅ เว็บร้าน หน้าแรก - ข้อมูลจากสต็อกจริงใน POS (อัปเดตทุก 1 นาที)
export const revalidate = 60;

export default async function CatalogPage() {
	return <Catalog data={await loadCatalog()} />;
}
