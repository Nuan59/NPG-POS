import type { Metadata } from "next";
import { Kanit } from "next/font/google";
import "./catalog.css";
import SlideIn from "./SlideIn";

// ✅ ฟอนต์หัวข้อแบบเอียงหนา (สไตล์เดียวกับเว็บ EzyRide)
const kanit = Kanit({ weight: ["400", "500", "600", "700", "800"], style: ["normal", "italic"], subsets: ["latin", "thai"], display: "swap", variable: "--font-moto" });

export const metadata: Metadata = {
	title: "นพดลมอเตอร์กรุ้ป · รถใหม่ป้ายแดง ร้องกวาง แพร่",
	description: "รถจักรยานยนต์ใหม่พร้อมขาย ไฟแนนซ์ ทะเบียน ศูนย์ซ่อม อะไหล่ นพดลมอเตอร์กรุ้ป ร้องกวาง แพร่ โทร 099-376-8889",
	openGraph: { title: "นพดลมอเตอร์กรุ้ป · รถใหม่ป้ายแดง ร้องกวาง แพร่", description: "ดูรุ่นและสีรถที่มีในร้านตอนนี้ โทรถามราคาและโปรโมชั่นได้เลย", images: ["/logo.png"] },
};

export default function CatalogLayout({ children }: { children: React.ReactNode }) {
	return <div className={`${kanit.variable} catalog-root`}><SlideIn />{children}</div>;
}
