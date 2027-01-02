import type { Metadata } from "next";
import ModelPage from "./ModelPage";
import { absImage, loadCatalog } from "../../data";

// ✅ หน้ารุ่น /catalog/m/<slug> - ลิงก์แชร์ในไลน์/เฟซบุ๊กได้ มีรูปพรีวิว (ไม่มีราคา)
export const revalidate = 60;

export async function generateMetadata({ params }: { params: { slug: string } }): Promise<Metadata> {
	const data = await loadCatalog();
	const m = data?.models.find((x) => x.slug === decodeURIComponent(params.slug));
	const shop = data?.shop.name || "นพดลมอเตอร์กรุ้ป";
	if (!m) return { title: `รุ่นนี้ขายหมดแล้ว · ${shop}` };
	const title = `${m.brand} ${m.name} · ${shop}`;
	const description = m.info.tagline || `${m.brand} ${m.name} มีในร้าน ${m.colors.length} สี (${m.colors.map((c) => c.name).join(", ")}) โทรถามราคาและโปรโมชั่นได้เลย`;
	const img = absImage(m.image);
	return { title, description, openGraph: { title, description, images: img ? [img] : ["/logo.png"] } };
}

export default async function Page({ params }: { params: { slug: string } }) {
	const data = await loadCatalog();
	return <ModelPage data={data} slug={decodeURIComponent(params.slug)} />;
}
