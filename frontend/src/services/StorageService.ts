"use server";
import { IStorage } from "@/types/Storage";
import { authorizedFetch } from "@/util/AuthorizedFetch";
import { getDate } from "@/util/GetDateString";
import { revalidatePath, revalidateTag } from "next/cache";

export const getStorages = async () => {
	"use server";
	const response = await authorizedFetch(`${process.env.API_URL}/storage/`, {
		next: {
			revalidate: 0,
		},
	});

	return response;
};

export const createStorage = async (payload: IStorage) => {
	"use server";
	const response = await authorizedFetch(`${process.env.API_URL}/storage/`, {
		method: "POST",
		headers: {
			"Content-Type": "application/json",
		},
		body: JSON.stringify(payload),
	});

	let status = "error";

	if (response?.status === 201) {
		revalidatePath("/storages");
		status = "success";
	}

	return { status, data: await response?.json().catch(() => null) };
};

export const getStorage = async (storage_id: number) => {
	"use server";
	const response = await authorizedFetch(
		`${process.env.API_URL}/storage/${storage_id}/`,
		{
			next: {
				tags: ["getStorage", `${storage_id}`],
				revalidate: 0,
			},
		}
	);

	return response;
};

export const editStorage = async (storage_id: number, payload: IStorage) => {
	"use server";
	const response = await authorizedFetch(
		`${process.env.API_URL}/storage/${storage_id}/`,
		{
			method: "PATCH",
			headers: {
				"Content-Type": "application/json",
			},
			body: JSON.stringify(payload),
		}
	);

	let status = "error";

	if (response?.status === 200) {
		revalidateTag("getStorage");
		status = "success";
	}

	return { status, data: await response?.json().catch(() => null) };
};

export const deleteStorage = async (storage_id: number) => {
	"use server";
	const response = await authorizedFetch(
		`${process.env.API_URL}/storage/${storage_id}/`,
		{
			method: "DELETE",
		}
	);

	if (response?.status === 200) {
		revalidatePath("/storages");
		return true;
	}

	return null;
};

type TransferStorageDataType = {
	origin: number;
	destination: number;
	bikes: number[];
};

export const transferProducts = async (payload: TransferStorageDataType) => {
	"use server";
	const response = await authorizedFetch(
		`${process.env.API_URL}/storage/transfer/`,
		{
			method: "POST",
			headers: {
				"Content-Type": "application/json",
			},
			body: JSON.stringify(payload),
		}
	);

	if (response?.status == 200) {
		revalidateTag("transferHistory");
		return { status: "success", data: await response?.json().catch(() => null) };
	} else {
		return { status: "error", data: await response?.json().catch(() => null) };
	}
};

export const getStorageTransferHistory = async (
	startDate?: Date | string,
	endDate?: Date | string
) => {
	"use server";
	let request_params = [] as string[];
	// ✅ รับได้ทั้ง "YYYY-MM-DD" และ Date (เดิมหน้าเว็บส่ง string มา → .toISOString() พัง กรองวันที่ไม่ได้)
	// Date → ใช้วันที่ตามเครื่อง ไม่แปลงเป็น UTC (กันวันที่เลื่อนไป 1 วัน)
	const ymd = (d: Date | string) =>
		typeof d === "string"
			? d.slice(0, 10)
			: `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

	if (startDate) {
		request_params.push(`startDate=${ymd(startDate)}`);
	}

	if (endDate) {
		request_params.push(`endDate=${ymd(endDate)}`);
	}
	const response = await authorizedFetch(
		`${process.env.API_URL}/storage/transfer/history/?${request_params.join(
			"&"
		)}`,
		{
			next: {
				tags: ["transferHistory"],
			},
		}
	).then((res) => res?.json());

	return response;
};

export const getTransferItem = async (itemId: number) => {
	"use server";
	const response = await authorizedFetch(
		`${process.env.API_URL}/storage/transfer/history/?id=${itemId}`,
		{}
	).then((res) => res?.json());

	return response[0];
};
