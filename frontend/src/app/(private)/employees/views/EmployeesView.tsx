"use client";
import SearchBar from "@/components/global/SearchBar";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import { ScrollArea } from "@/components/ui/scroll-area";
import { IEmployee } from "@/types/IEmployee";
import {
	TooltipProvider,
	Tooltip,
	TooltipTrigger,
	TooltipContent,
} from "@/components/ui/tooltip";
import { Plus } from "lucide-react";
import { Suspense, useEffect, useState } from "react";
import { EmployeeColumns } from "../components/EmployeeColumns";
import Link from "next/link";
import { handleFilter } from "@/app/hooks/useFilter";
import TableLoading from "@/components/global/TableLoading";
import WorkHoursSettings from "../components/WorkHoursSettings";
import ExecLinkCard from "../components/ExecLinkCard";
import TaskBoard from "../components/TaskBoard";
import EmployeeTabs, { EmployeeTab } from "../components/EmployeeTabs";
import { useRouter, useSearchParams } from "next/navigation";

interface EmployeesViewProps {
	employees: IEmployee[];
}

const EmployeesView = ({ employees }: EmployeesViewProps) => {
	const router = useRouter();
	const tabParam = useSearchParams().get("tab");
	const tab: EmployeeTab = tabParam === "tasks" || tabParam === "done" ? tabParam : "staff";
	const [searchTerm, setSearchTerm] = useState<string>("");
	const [EmployeesDisplay, setEmployeesDisplay] =
		useState<IEmployee[]>(employees);

	useEffect(() => {
		setEmployeesDisplay(
			handleFilter({ searchTerm, objList: employees }) as IEmployee[]
		);
	}, [searchTerm, employees]);

	return (
		<>
			<div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
				<div>
					<h2 className="text-2xl sm:text-3xl font-semibold prompt">พนักงาน</h2>
					<h6 className="prompt">รวมทั้งหมด: {EmployeesDisplay.length}</h6>
				</div>
				<div className="flex flex-col gap-2">
					{tab === "staff" && <SearchBar value={searchTerm} onChange={setSearchTerm} />}
					<div className="flex justify-end gap-1">
						<TooltipProvider>
							<Tooltip>
								<Link href={`/employees/new`}>
									<TooltipTrigger className="border rounded-sm shadow-sm p-1 hover:bg-slate-100">
										<Plus />
									</TooltipTrigger>
								</Link>
								<TooltipContent>
									<p>เพิ่มพนักงาน</p>
								</TooltipContent>
							</Tooltip>
						</TooltipProvider>
					</div>
				</div>
			</div>

			<div className="mt-3">
				<EmployeeTabs active={tab} />
			</div>

			{tab === "staff" && (
				<>
					<ExecLinkCard />
					<WorkHoursSettings />
					<Suspense fallback={<TableLoading />}>
						<ScrollArea className="mt-3">
							<DataTable data={EmployeesDisplay} columns={EmployeeColumns} />
						</ScrollArea>
					</Suspense>
				</>
			)}

			{/* ✅ งานที่ยังไม่เสร็จ / งานที่เสร็จแล้ว (ทุกคนกด ทำแล้ว) - ใช้กล่องเดียวกัน แค่กรองต่างกัน */}
			{tab !== "staff" && (
				<TaskBoard
					employees={employees}
					view={tab === "done" ? "done" : "active"}
					onViewChange={(v) => router.push(v === "done" ? "/employees?tab=done" : "/employees?tab=tasks")}
				/>
			)}
		</>
	);
};

export default EmployeesView;