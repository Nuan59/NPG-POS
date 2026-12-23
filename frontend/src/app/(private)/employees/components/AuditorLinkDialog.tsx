"use client";
// ✅ ลิงก์ผู้ตรวจสอบ (adm เท่านั้น) - 1 บัญชีผู้ตรวจสอบ = 1 ลิงก์
// เปิดบนมือถือได้เลยไม่ต้องล็อกอิน: ดูการเงิน + กดรับเงินในนามบัญชีนั้น
// ปิดบัญชี / เปลี่ยนตำแหน่ง / กดเปลี่ยนลิงก์ใหม่ = ลิงก์เดิมใช้ไม่ได้ทันที
import { useCallback, useEffect, useState } from "react";
import { useSession } from "next-auth/react";
import { toast } from "sonner";
import { Copy, ExternalLink, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface Props {
	username: string;
	name: string;
	open: boolean;
	onOpenChange: (v: boolean) => void;
}

export default function AuditorLinkDialog({ username, name, open, onOpenChange }: Props) {
	const { data: session } = useSession();
	const token = (session as any)?.user?.accessToken as string | undefined;
	const [link, setLink] = useState("");
	const [busy, setBusy] = useState(false);

	const call = useCallback(
		async (reset = false) => {
			const res = await fetch(
				reset ? `${API}/exec-link/reset/` : `${API}/exec-link/?user=${encodeURIComponent(username)}`,
				{
					method: reset ? "POST" : "GET",
					headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
					body: reset ? JSON.stringify({ user: username }) : undefined,
				}
			);
			const data = await res.json().catch(() => ({}));
			if (!res.ok) throw new Error(data.error || "โหลดลิงก์ไม่สำเร็จ");
			setLink(`${window.location.origin}/exec/${data.token}`);
		},
		[token, username]
	);

	useEffect(() => {
		if (open && token) {
			setLink("");
			call().catch((e) => toast.error(e.message));
		}
	}, [open, token, call]);

	const copy = async () => {
		try {
			await navigator.clipboard.writeText(link);
			toast.success("คัดลอกลิงก์แล้ว");
		} catch {
			toast.error("คัดลอกไม่ได้ - กดค้างที่ลิงก์แล้วคัดลอกเอง");
		}
	};

	const reset = async () => {
		if (!confirm(`เปลี่ยนลิงก์ของ ${name} ใหม่? ลิงก์เดิมจะเปิดไม่ได้ทันที ต้องส่งลิงก์ใหม่ให้เขา`)) return;
		setBusy(true);
		try {
			await call(true);
			toast.success("เปลี่ยนลิงก์ใหม่แล้ว");
		} catch (e: any) {
			toast.error(e.message);
		} finally {
			setBusy(false);
		}
	};

	return (
		<Dialog open={open} onOpenChange={onOpenChange}>
			<DialogContent className="max-w-lg">
				<DialogHeader>
					<DialogTitle>ลิงก์ผู้ตรวจสอบ · {name}</DialogTitle>
					<DialogDescription>
						เปิดบนมือถือได้เลยไม่ต้องล็อกอิน ดูการเงินและกด <b>รับเงิน</b> ได้ในชื่อ {name} - ส่งให้เจ้าของบัญชีคนเดียว
					</DialogDescription>
				</DialogHeader>
				<div className="break-all rounded-md border bg-slate-50 px-3 py-2 text-sm text-slate-700">{link || "กำลังโหลด..."}</div>
				<div className="flex flex-wrap gap-2">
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
				<p className="text-xs text-slate-500">ปิดการใช้งานบัญชี หรือเปลี่ยนตำแหน่งจากผู้ตรวจสอบ ลิงก์จะใช้ไม่ได้ทันที</p>
			</DialogContent>
		</Dialog>
	);
}
