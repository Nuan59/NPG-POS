#!/usr/bin/env bash
# ✅ ตรวจทั้งระบบก่อน merge / deploy (ชุดเดียวกับ GitHub Actions)
#   bash scripts/check_all.sh
# 1) backend: ตั้งค่าถูกไหม + test ทั้งหมด (รวมเช็คทุก route อัตโนมัติ)
# 2) frontend: ตรวจ type ทั้งโปรเจกต์ (tsc) + build ทุกหน้า (โค้ดผิด / type ผิด = ไม่ผ่าน)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ok() { printf "\n\033[32m✔ %s\033[0m\n" "$1"; }

echo "▶ Backend: ตรวจการตั้งค่า"
( cd "$ROOT/backend" && python manage.py check --settings=core.test_settings )
echo "▶ Backend: รัน test ทั้งหมด (รวมเช็คทุก route)"
( cd "$ROOT/backend" && python manage.py test api.tests --settings=core.test_settings )
ok "Backend ผ่าน"

echo "▶ Frontend: ตรวจ type (TypeScript)"
( cd "$ROOT/frontend" && npx tsc --noEmit -p . )
echo "▶ Frontend: build ทุกหน้า"
( cd "$ROOT/frontend" && NEXT_PUBLIC_API_URL="${NEXT_PUBLIC_API_URL:-https://example.invalid}" \
    NEXTAUTH_SECRET="${NEXTAUTH_SECRET:-check-only}" npm run build )
ok "Frontend ผ่าน"

ok "ผ่านทั้งหมด พร้อม merge"
