import React from "react";
import {
	Breadcrumb,
	BreadcrumbList,
	BreadcrumbItem,
	BreadcrumbLink,
	BreadcrumbSeparator,
	BreadcrumbPage,
} from "@/components/ui/breadcrumb";
import { Separator } from "@/components/ui/separator";
import EmployeeForm from "./components/EmployeeForm";
import Link from "next/link";

const CreateEmployee = () => {
	return (
		<>
			<Breadcrumb>
				<BreadcrumbList>
					<BreadcrumbItem>
						<BreadcrumbLink asChild>
							<Link href="/employees">พนักงาน</Link>
						</BreadcrumbLink>
					</BreadcrumbItem>
					<BreadcrumbSeparator />
					<BreadcrumbItem>
						<BreadcrumbPage>Register new employee</BreadcrumbPage>
					</BreadcrumbItem>
				</BreadcrumbList>
			</Breadcrumb>

			<Separator className="my-2" />

			<div className="py-2 grid grid-cols-1 md:grid-cols-2 gap-y-4 place-content-start gap-x-5 h-full">
				<div className="md:col-span-2 max-h-[20%]">
					<h2 className="text-2xl sm:text-3xl font-semibold prompt">New employee</h2>
				</div>

				<EmployeeForm />
			</div>
		</>
	);
};

export default CreateEmployee;
