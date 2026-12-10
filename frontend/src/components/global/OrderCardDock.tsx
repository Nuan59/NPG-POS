"use client";
// ✅ กล่องรายการสั่งซื้อ (ขาย / ซ่อม / ภาษี / อะไหล่) ใช้ได้ทั้งจอใหญ่และมือถือ - มีตัวเดียว (state ไม่หาย)
// จอใหญ่ (lg+): อยู่ด้านขวาเหมือนเดิม
// มือถือ / แท็บเล็ต: ปุ่มลอย "รายการสั่งซื้อ" มุมขวาล่าง → กดแล้วเปิดเต็มจอ / เปลี่ยนหน้า (เช่น ไปเลือกรถ) ปิดให้เอง
import { useContext, useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { ShoppingCart, X } from "lucide-react";
import OrderCard from "@/components/global/OrderCard";
import { OrderContext } from "@/context/OrderContext";

export default function OrderCardDock() {
  const [open, setOpen] = useState(false);
  const pathname = usePathname();
  const { orderBike, orderCustomer } = useContext(OrderContext);
  const filled = (orderBike ? 1 : 0) + (orderCustomer ? 1 : 0);

  // เปลี่ยนหน้า → ปิด (เช่น กด เพิ่มรถ แล้วไปหน้าสินค้า / บันทึกแล้วไปหน้าใบเสร็จ)
  useEffect(() => setOpen(false), [pathname]);

  // เปิดเต็มจอ → ล็อกการเลื่อนหน้าข้างหลัง
  useEffect(() => {
    if (!open) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prev;
    };
  }, [open]);

  return (
    <>
      <aside
        className={`${
          open ? "fixed inset-0 z-50 overflow-y-auto bg-slate-100 pb-[env(safe-area-inset-bottom)]" : "hidden"
        } lg:block lg:sticky lg:inset-auto lg:top-0 lg:z-auto lg:h-screen lg:overflow-y-auto lg:bg-transparent lg:pb-0`}
      >
        {/* หัว (มือถือ) */}
        <div className="lg:hidden sticky top-0 z-10 flex items-center justify-between border-b bg-[#1e2432] px-4 py-3 text-white">
          <span className="flex items-center gap-2 font-semibold">
            <ShoppingCart size={18} /> รายการสั่งซื้อ
          </span>
          <button onClick={() => setOpen(false)} aria-label="ปิด" className="rounded-full p-2 hover:bg-white/10">
            <X size={20} />
          </button>
        </div>
        <OrderCard />
      </aside>

      {/* ปุ่มลอย (มือถือ) */}
      {!open && (
        <button
          onClick={() => setOpen(true)}
          aria-label="เปิดรายการสั่งซื้อ"
          className="lg:hidden fixed right-4 z-40 flex items-center gap-2 rounded-full bg-[#F26B1D] px-4 py-3 text-sm font-semibold text-white shadow-lg shadow-orange-900/30 active:scale-95"
          style={{ bottom: "calc(16px + env(safe-area-inset-bottom))" }}
        >
          <ShoppingCart size={18} />
          รายการสั่งซื้อ
          {filled > 0 && (
            <span className="flex h-5 min-w-5 items-center justify-center rounded-full bg-white px-1 text-[11px] font-bold text-[#F26B1D]">
              {filled}
            </span>
          )}
        </button>
      )}
    </>
  );
}
