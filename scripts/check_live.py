"""
✅ เช็คระบบจริง (หลัง deploy) ทุก route ของ API - อ่านอย่างเดียว (GET) ไม่แก้ข้อมูล
  python scripts/check_live.py https://<backend>.up.railway.app
  python scripts/check_live.py https://<backend>.up.railway.app --user <username>    (ถามรหัสผ่าน)

- ไม่ล็อกอิน: ทุก route ต้องตอบ 401/403 (ห้ามเปิดข้อมูลได้ / ห้ามพัง 5xx)
- ล็อกอิน (--user): ทุก route ต้องไม่พัง (5xx) - ใช้บัญชี adm จะเช็คได้ครบที่สุด
ข้าม /dev/... และ /admin/ เสมอ
"""
import argparse
import getpass
import json
import os
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.test_settings")


def routes():
    import django
    django.setup()
    from api.tests.test_routes_smoke import all_routes
    return all_routes()


def call(url, token=None, data=None):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data else None,
                                 headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:  # noqa: BLE001
        return 0, str(e).encode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("base", help="URL ของ backend เช่น https://xxx.up.railway.app")
    ap.add_argument("--user", help="ชื่อผู้ใช้ (แนะนำบัญชี adm)")
    a = ap.parse_args()
    base = a.base.rstrip("/")
    paths = routes()
    public = {"", "login/", "auth/token/", "auth/token/refresh/"}
    bad = []

    print(f"▶ ไม่ล็อกอิน: เช็ค {len(paths)} route")
    for p in paths:
        code, _ = call(f"{base}/{p}")
        if code == 0 or code >= 500:
            bad.append(f"[ไม่ล็อกอิน] GET /{p} → {code or 'ติดต่อไม่ได้'}")
        elif p not in public and code < 300:
            bad.append(f"[ไม่ล็อกอิน] GET /{p} → {code} เปิดได้โดยไม่ล็อกอิน!")

    if a.user:
        pw = getpass.getpass(f"รหัสผ่านของ {a.user}: ")
        code, body = call(f"{base}/auth/token/", data={"username": a.user, "password": pw})
        try:
            token = json.loads(body).get("access")
        except Exception:  # noqa: BLE001
            token = None
        if not token:
            print(f"✘ ล็อกอินไม่สำเร็จ ({code})")
            sys.exit(2)
        print(f"▶ ล็อกอินเป็น {a.user}: เช็ค {len(paths)} route")
        for p in paths:
            code, body = call(f"{base}/{p}", token)
            if code == 0 or code >= 500:
                bad.append(f"[{a.user}] GET /{p} → {code or 'ติดต่อไม่ได้'} {body[:120]!r}")

    if bad:
        print(f"\n✘ พบปัญหา {len(bad)} จุด:")
        print("\n".join("  " + b for b in bad))
        sys.exit(1)
    print("\n✔ ทุก route ปกติ")


if __name__ == "__main__":
    main()
