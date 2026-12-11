import React from "react";
import { Navbar } from "@/components/global/Navbar";
import { Prompt } from "next/font/google";
import OrderCardDock from "@/components/global/OrderCardDock";
import PageViewLogger from "@/components/global/PageViewLogger";
import OrderProvider from "@/context/OrderContext";
import IssueLoginNotification from "@/components/global/IssueLoginNotification";
import TaskLoginNotification from "@/components/global/TaskLoginNotification";
import CashHandoverAlert from "@/components/global/CashHandoverAlert";
import DailyCloseBar from "@/components/global/DailyCloseBar";
import AnnouncementBar from "@/components/global/AnnouncementBar";
import PermissionGuard from "@/components/global/PermissionGuard";
const prompt = Prompt({ weight: "100", subsets: ["latin", "thai"] });

export default function PrivateLayout({
	children,
}: Readonly<{
	children: React.ReactNode;
}>) {
	return (
		<OrderProvider>
			<div className={`min-h-screen bg-slate-200 ${prompt.className}`}>
				{/* ✅ เช็คกระทู้ที่ยังเปิดอยู่แล้วเด้ง popup ครั้งเดียวตอน login
				    วางไว้ที่ layout นี้เพราะครอบทุกหน้าหลัง login ไม่ว่าจะเข้าหน้าไหนก่อนก็ทำงาน */}
				<IssueLoginNotification />
				<TaskLoginNotification />
				{/* ✅ adm: แจ้งเตือนทันทีเมื่อมีคนกดส่งเงิน */}
				<CashHandoverAlert />
				{/* ✅ แถบปิดร้าน (ส่งเงิน / รายรับ-รายจ่าย / note ปิดร้าน) - ขึ้นเฉพาะพนักงาน ช่วงก่อนปิดร้าน */}
				<DailyCloseBar />
				<PageViewLogger />
				<Navbar />
				<AnnouncementBar />
				<main className="flex flex-col lg:grid lg:grid-cols-[3fr_1fr] text-slate-900 gap-0 mt-0">
					{/* 📱 pb-24 = เว้นที่ให้ปุ่มลอย รายการสั่งซื้อ ไม่บังปุ่มท้ายหน้า */}
					<section className="m-2 sm:m-3 lg:m-8 bg-slate-50 font-bold p-3 lg:p-8 pb-24 lg:pb-8 min-h-[calc(100vh-80px)] lg:max-h-[calc(100vh-80px)] overflow-y-auto rounded-xl">
						<PermissionGuard>{children}</PermissionGuard>
					</section>
					{/* ✅ กล่องรายการสั่งซื้อ: จอใหญ่อยู่ด้านขวา / มือถือเป็นปุ่มลอย เปิดเต็มจอ */}
					<OrderCardDock />
				</main>
			</div>
		</OrderProvider>
	);
}