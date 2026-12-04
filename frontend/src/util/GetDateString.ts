// ✅ รับได้ทั้ง Date และ string จาก API ("2026-12-01") / ไม่มีวันที่ = "-"
export const getDate = (date: Date | string | null | undefined) => {
	if (!date) return "-";
	return new Date(date).toLocaleDateString("th-TH", {
		year: "numeric",
		month: "long",
		day: "numeric",
	});
};
