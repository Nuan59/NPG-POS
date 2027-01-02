"use client";
// ✅ ท่าสไลด์ทั้งเว็บร้าน: อะไรที่ติด data-slide จะสไลด์เข้ามาตอนเลื่อนจอถึง (ทีละชิ้นตาม --i)
// - data-slide="" = เข้าจากซ้าย / "right" = เข้าจากขวา / "up" = ขึ้นจากล่าง
// - ของที่โผล่มาทีหลัง (เช่น กดกรองยี่ห้อ) ก็สไลด์เข้าเหมือนกัน
// - ตั้งเครื่องลดการเคลื่อนไหว / JS ไม่ทำงาน = เห็นทุกอย่างนิ่งๆ ตามปกติ
import { useEffect } from "react";

export default function SlideIn() {
	useEffect(() => {
		const root = document.querySelector(".catalog-root");
		if (!root || window.matchMedia("(prefers-reduced-motion: reduce)").matches || !("IntersectionObserver" in window)) return;
		const io = new IntersectionObserver((entries) => {
			for (const e of entries) {
				if (e.isIntersecting) { e.target.classList.add("is-in"); io.unobserve(e.target); }
			}
		}, { rootMargin: "0px 0px -8% 0px", threshold: 0.12 });
		const watch = (el: Element) => { if (!el.classList.contains("is-in")) io.observe(el); };
		root.querySelectorAll("[data-slide]").forEach(watch);
		const mo = new MutationObserver((list) => {
			for (const m of list) m.addedNodes.forEach((n) => {
				if (!(n instanceof Element)) return;
				if (n.hasAttribute("data-slide")) watch(n);
				n.querySelectorAll?.("[data-slide]").forEach(watch);
			});
		});
		mo.observe(root, { childList: true, subtree: true });
		root.classList.add("sl-ready");
		return () => { io.disconnect(); mo.disconnect(); root.classList.remove("sl-ready"); };
	}, []);
	return null;
}
