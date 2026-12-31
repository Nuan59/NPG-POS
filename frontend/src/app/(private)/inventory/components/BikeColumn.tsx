"use client";

import { IBike } from "@/types/Bike";
import { ColumnDef } from "@tanstack/react-table";

import BikeRowButtons from "./BikeRowButtons";
import BikeRowBadge from "./BikeRowBadge";

export const BikeColumns: ColumnDef<IBike>[] = [
	{
		accessorKey: "brand",
		header: "ยี่ห้อ",
		cell: ({ row }) => row.original.brand || "-",
	},
	{
		// ✅ ที่มาของรถ (โค้ด)
		accessorKey: "source_code",
		header: "ที่มา",
		cell: ({ row }) => row.original.source_code || "-",
	},
	{
		accessorKey: "model_name",
		header: "ชื่อรุ่น",
		cell: ({ row }) => row.original.model_name || "-",
	},
	{
		accessorKey: "model_code",
		header: "รหัสรุ่น",
		cell: ({ row }) => row.original.model_code || "-",
	},
	{
		accessorKey: "engine",
		header: "เลขตัวเครื่อง",
		cell: ({ row }) => {
			const engine = row.original.engine;
			return engine ? String(engine) : "-";
		},
	},
	{
		accessorKey: "chassi",  // ✅ แก้เป็น chassis
		header: "เลขตัวถัง",
		cell: ({ row }) => {
			const chassi = row.original.chassi;
			return chassi ? String(chassi) : "-";
		},
	},
	{
		// ✅ ใครเพิ่มรถเข้าสต็อก (เหมือน ขายโดย)
		accessorKey: "added_by",
		header: "เพิ่มโดย",
		cell: ({ row }) => {
			const { added_by, added_at } = row.original;
			if (!added_by) return <span className="text-slate-400">-</span>;
			return (
				<span className="whitespace-nowrap">
					{added_by}
					{added_at && (
						<span className="block text-[11px] text-slate-400">
							{new Date(added_at).toLocaleDateString("th-TH", { day: "numeric", month: "short", year: "2-digit" })}
						</span>
					)}
				</span>
			);
		},
	},
	{
		accessorKey: "sold",
		header: "สถานะ",
		cell: ({ row }) => {
			const bike = row.original;
			if (!bike) return "-";
			return <BikeRowBadge bike={bike} />;
		},
	},
	{
		id: "actions",
		cell: ({ row }) => {
			const bike = row.original;
			if (!bike) return null;
			return <BikeRowButtons bike={bike} />;
		},
	},
];