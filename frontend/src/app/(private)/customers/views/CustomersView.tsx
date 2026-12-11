"use client";

import SearchBar from "@/components/global/SearchBar";
import { DataTable } from "@/components/ui/data-table";
import { ICustomer } from "@/types/Customer";
import {
	TooltipProvider,
	Tooltip,
	TooltipTrigger,
	TooltipContent,
} from "@/components/ui/tooltip";
import { Plus, Download, Upload } from "lucide-react";
import { Suspense, useEffect, useState } from "react";
import { CustomerColumns } from "../components/CustomerColumns";
import Link from "next/link";
import { getSession } from "next-auth/react";
import { CSVLink } from "react-csv";
import { handleFilter } from "@/app/hooks/useFilter";
import TableLoading from "@/components/global/TableLoading";

interface CustomersViewProps {
	isAdmin: boolean;
}

const CustomersView = ({ isAdmin }: CustomersViewProps) => {
	const [searchTerm, setSearchTerm] = useState("");
	const [customers, setCustomers] = useState<ICustomer[]>([]);
	const [customersDisplay, setCustomersDisplay] = useState<ICustomer[]>([]);
	const [loading, setLoading] = useState(true);

	useEffect(() => {
		const fetchCustomers = async () => {
			const apiBase = process.env.NEXT_PUBLIC_API_URL;
			console.log("API Base:", apiBase);
			try {
				// ✅ แนบ token - backend ไม่เปิดรายชื่อลูกค้าให้คนที่ไม่ได้ล็อกอินแล้ว
				const session = await getSession();
				const token = (session as any)?.user?.accessToken;
				const res = await fetch(`${apiBase}/customers`, {
					headers: token ? { Authorization: `Bearer ${token}` } : {},
				});
				console.log("Response status:", res.status);
				if (res.ok) {
					const data = await res.json();
					console.log("Customers loaded:", data.length);
					setCustomers(data);
					setCustomersDisplay(data);
				}
			} catch (e) {
				console.error("Error loading customers:", e);
			} finally {
				setLoading(false);
			}
		};
		fetchCustomers();
	}, []);

	useEffect(() => {
		setCustomersDisplay(
			handleFilter({ objList: customers, searchTerm }) as ICustomer[]
		);
	}, [searchTerm, customers]);

	return (
		<>
			<div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
				<div>
					<h2 className="text-2xl sm:text-3xl font-semibold">ลูกค้า</h2>
					<h6>รวมทั้งหมด: {customersDisplay.length}</h6>
				</div>

				<div className="flex flex-col gap-2">
					<SearchBar value={searchTerm} onChange={setSearchTerm} />

					<div className="flex justify-end gap-1">
						<TooltipProvider>
							<Tooltip>
								<Link href="/customers/new">
									<TooltipTrigger className="border rounded-sm shadow-sm p-1 hover:bg-slate-100">
										<Plus />
									</TooltipTrigger>
								</Link>
								<TooltipContent>เพิ่มลูกค้า</TooltipContent>
							</Tooltip>

							<Tooltip>
								<Link href="/customers/import">
									<TooltipTrigger className="border rounded-sm shadow-sm p-1 hover:bg-slate-100">
										<Download />
									</TooltipTrigger>
								</Link>
								<TooltipContent>นำเข้าลูกค้า</TooltipContent>
							</Tooltip>

							{isAdmin && (
								<Tooltip>
									<TooltipTrigger className="border rounded-sm shadow-sm p-1 hover:bg-slate-100">
										<CSVLink filename="customers.csv" data={customers}>
											<Upload />
										</CSVLink>
									</TooltipTrigger>
									<TooltipContent>ส่งออกข้อมูลลูกค้า</TooltipContent>
								</Tooltip>
							)}
						</TooltipProvider>
					</div>
				</div>
			</div>

			<Suspense fallback={<TableLoading />}>
				<div className="h-[85%] mt-3 overflow-auto">
					{loading ? (
						<TableLoading />
					) : (
						<DataTable data={customersDisplay} columns={CustomerColumns} />
					)}
				</div>
			</Suspense>
		</>
	);
};

export default CustomersView;