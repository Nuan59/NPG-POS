"use client";
// ✅ ลิงก์ผู้บริหาร (adm เท่านั้น) - ลิงก์เดียว ใช้ได้ตลอด ผู้บริหารเปิดดูการเงินได้โดยไม่ต้องล็อกอิน
import { useCallback, useEffect, useState } from "react";
import { useSession } from "next-auth/react";
import { toast } from "sonner";
import { Copy, ExternalLink, Eye, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export default function ExecLinkCard() {
	const { data: session } = useSession();
	const role = (session as any)?.user?.role;
	const token = (session as any)?.user?.accessToken as string | undefined;
	const [link, setLink] = useState("");
	const [busy, setBusy] = useState(false);

	const call = useCallback(
		async (path: string, method = "GET") => {
			const res = await fetch(`${API}${path}`, { method, headers: { Authorization: `Bearer ${token}` } });
			const data = await res.json().catch(() => ({}));
			if (!res.ok) throw new Error(data.error || "โหลดลิงก์ไม่สำเร็จ");
			setLink(`${window.location.origin}/exec/${data.token}`);
		},
		[token]
	);

	useEffect(() => {
		if (role === "adm" && token) call("/exec-link/").catch((e) => toast.error(e.message));
	}, [role, token, call]);

	if (role !== "adm") return null;

	const copy = async () => {
		try {
			await navigator.clipboard.writeText(link);
			toast.success("คัดลอกลิงก์แล้ว");
		} catch {
			toast.error("คัดลอกไม่ได้ - กดค้างที่ลิงก์แล้วคัดลอกเอง");
		}
	};

	const reset = async () => {
		if (!confirm("เปลี่ยนลิงก์ใหม่? ลิงก์เดิมจะเปิดไม่ได้ทันที ต้องส่งลิงก์ใหม่ให้ผู้บริหาร")) return;
		setBusy(true);
		try {
			await call("/exec-link/reset/", "POST");
			toast.success("เปลี่ยนลิงก์ใหม่แล้ว");
		} catch (e: any) {
			toast.error(e.message);
		} finally {
			setBusy(false);
		}
	};

	return (
		<div className="mt-3 rounded-xl border border-orange-200 bg-orange-50 p-4">
			<div className="flex items-center gap-2 text-base font-semibold text-slate-800">
				<Eye size={18} className="text-orange-500" /> ลิงก์ผู้บริหาร (ดูการเงินอย่างเดียว)
			</div>
			<p className="mt-1 text-sm font-normal text-slate-600">
				เปิดได้เลยไม่ต้องล็อกอิน ข้อมูลอัปเดตตาม POS ตลอด - ใครมีลิงก์ก็เปิดได้ ให้เฉพาะผู้บริหาร
			</p>
			<div className="mt-3 break-all rounded-md border bg-white px-3 py-2 text-sm font-normal text-slate-700">
				{link || "กำลังโหลด..."}
			</div>
			<div className="mt-3 flex flex-wrap gap-2">
				<Button size="sm" onClick={copy} disabled={!link}>
					<Copy size={15} className="mr-1" /> คัดลอกลิงก์
				</Button>
				<Button size="sm" variant="outline" asChild disabled={!link}>
					<a href={link || "#"} target="_blank" rel="noreferrer">
						<ExternalLink size={15} className="mr-1" /> เปิดดู
					</a>
				</Button>
				<Button size="sm" variant="outline" onClick={reset} disabled={busy}>
					<RefreshCw size={15} className="mr-1" /> เปลี่ยนลิงก์ใหม่
				</Button>
			</div>
		</div>
	);
}
