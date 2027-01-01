import type { Metadata } from "next";
import { Kanit } from "next/font/google";
import "./catalog.css";

// ✅ ฟอนต์หัวข้อแบบเอียงหนา (สไตล์เดียวกับเว็บ EzyRide)
const kanit = Kanit({ weight: ["400", "500", "600", "700", "800"], style: ["normal", "italic"], subsets: ["latin", "thai"], display: "swap", variable: "--font-moto" });

export const metadata: Metadata = {
	title: "รถใหม่ป้ายแดง · นพดลมอเตอร์กรุ้ป",
	description: "รถจักรยานยนต์ใหม่พร้อมขาย ดูรุ่น สี และราคา นพดลมอเตอร์กรุ้ป ร้องกวาง แพร่ โทร 099-376-8889",
	openGraph: { title: "รถใหม่ป้ายแดง · นพดลมอเตอร์กรุ้ป", description: "ดูรุ่น สี และราคารถที่มีในร้านตอนนี้", images: ["/logo.png"] },
};

export default function CatalogLayout({ children }: { children: React.ReactNode }) {
	return <div className={`${kanit.variable} catalog-root`}>{children}</div>;
}
