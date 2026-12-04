/** @type {import('next').NextConfig} */
const nextConfig = {
  eslint: {
    ignoreDuringBuilds: true,
  },
  // ✅ ตรวจ type ตอน build (แก้ error เดิม 72 จุดหมดแล้ว) - type ผิด = build ไม่ผ่าน
  typescript: {
    ignoreBuildErrors: false,
  },
}

export default nextConfig
