"use client";

// ✅ กันเปิดหน้าเมนูที่ adm ปิดสิทธิ์ไว้ โดยพิมพ์ URL ตรงๆ
// เดิมสิทธิ์เมนูแค่ซ่อนลิงก์ในแถบเมนู: พนักงานที่ปิดทุกเมนูพิมพ์ /customers /cashflow /sales แล้วเห็นข้อมูลครบ
// หน้าเอกสาร (ใบเสร็จ / ใบกำกับภาษี / ใบส่งของ ฯลฯ) ที่เปิดต่อจากงานอื่นไม่ถูกกัน
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEmployeePermissions } from "@/app/hooks/useEmployeePermissions";
import { getRequiredPermission } from "@/util/RoutePermissions";

const DOCUMENT_PAGES = /\/(receipt|TempReceipt|tax-invoice|documents|delivery-note|pdi)(\/|$)/;

export default function PermissionGuard({ children }: { children: React.ReactNode }) {
	const pathname = usePathname() || "";
	const { loaded, canAccess } = useEmployeePermissions();
	const key = DOCUMENT_PAGES.test(pathname) ? null : getRequiredPermission(pathname);

	if (!key) return <>{children}</>;
	if (!loaded) return <div className="p-6 text-slate-500 font-normal">กำลังโหลด...</div>;
	if (!canAccess(key)) {
		return (
			<div className="p-6 text-center">
				<p className="text-lg">ไม่มีสิทธิ์เข้าหน้านี้</p>
				<p className="mt-2 text-sm font-normal text-slate-600">ให้ adm เปิดสิทธิ์ที่หน้าพนักงาน</p>
				<Link href="/dashboard" className="mt-4 inline-block rounded-lg bg-[#F26B1D] px-4 py-2 text-white">
					กลับหน้าหลัก
				</Link>
			</div>
		);
	}
	return <>{children}</>;
}
