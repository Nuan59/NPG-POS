"""บันทึกการทำงานอ่านง่าย + พิมพ์/ดาวน์โหลด + เพิ่มรถโดยใคร"""
from django.db import connection

from api import activity, bike_added_by
from api.models import Bike, BikeSource, Storage

from .helpers import BaseTestCase, client_for, make_customer, make_user
from .test_activity_log import logs


class BikeAddedByTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.staff = make_user("somchai", "emp", name="สมชาย")
        self.boss = make_user("boss", "adm", name="บอส")
        self.storage = Storage.objects.create(storage_name="หน้าร้าน")
        self.src = BikeSource.objects.create(code="AP", name="เอพี")

    def add_bike(self, user, chassi="CH001", **kw):
        data = {"model_name": "PCX160", "model_code": "X1", "engine": "E1", "chassi": chassi, "color": "แดง",
                "category": "new", "brand": "Honda", "sale_price": 89000, "storage_place": self.storage.id,
                "source": self.src.id, "received_date": "2026-12-31", **kw}
        return client_for(user).post("/inventory/", data, format="json")

    def test_added_by_shows_in_list_and_detail(self):
        r = self.add_bike(self.staff)
        self.assertEqual(r.status_code, 201, r.content)
        bid = r.data["id"]
        detail = client_for(self.boss).get(f"/inventory/{bid}/").data
        self.assertEqual(detail["added_by"], "สมชาย")
        self.assertTrue(detail["added_at"])
        rows = client_for(self.boss).get("/inventory/").data
        rows = rows.get("results", rows) if isinstance(rows, dict) else rows
        self.assertEqual([x["added_by"] for x in rows if x["id"] == bid], ["สมชาย"])
        # log เป็นภาษาคน
        last = [l for l in logs() if l[1] == "เพิ่มรถเข้าสต็อก"][-1]
        self.assertIn("PCX160", last[2])
        self.assertIn("ตัวถัง CH001", last[2])

    def test_backfill_from_old_log(self):
        bike = Bike.objects.create(model_name="Wave", model_code="W", engine="E", chassi="OLD9", color="ดำ",
                                   storage_place=self.storage, source=self.src)
        activity.write(user=self.staff, method="POST", path="/inventory/", status=201, action="เพิ่มรถเข้าสต็อก",
                       payload='{"model_name": "Wave", "chassi": "OLD9"}')
        with connection.cursor() as c:
            c.execute(f"DROP TABLE IF EXISTS {bike_added_by.TABLE}")
        bike_added_by._ready = False
        self.assertEqual(bike_added_by.get_map([bike.id])[bike.id]["name"], "สมชาย")

    def test_edit_bike_note_before_after_hides_cost(self):
        bid = self.add_bike(self.boss).data["id"]
        r = client_for(self.boss).patch(f"/inventory/{bid}/", {"sale_price": 91000, "wholesale_price": "ABC"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        last = [l for l in logs() if l[1] == "แก้ไขข้อมูลรถ"][-1]
        self.assertIn("ราคาขาย 89,000 → 91,000", last[2])
        self.assertIn("ราคาทุน (แก้แล้ว)", last[2])
        self.assertNotIn("ABC", last[2])


class ReadableLogTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.boss = make_user("boss", "adm", name="บอส")

    def test_customer_edit_before_after(self):
        c = make_customer("สมหญิง")
        r = client_for(self.boss).patch(f"/customers/{c.id}/", {"phone": "0899999999"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        last = [l for l in logs() if l[1] == "แก้ไขข้อมูลลูกค้า"][-1]
        self.assertIn("ลูกค้า สมหญิง", last[2])
        self.assertIn("เบอร์โทร", last[2])
        self.assertIn("→ 0899999999", last[2])

    def test_employee_role_change(self):
        emp = make_user("a1", "emp", name="เอ")
        r = client_for(self.boss).put(f"/employees/{emp.id}/", {"name": "เอ", "username": "a1", "role": "mon", "password": ""}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        last = [l for l in logs() if l[1] == "แก้ไขพนักงาน / สิทธิ์"][-1]
        self.assertIn("ตำแหน่ง พนักงาน → ผู้ตรวจสอบ", last[2])

    def test_print_and_download_logged(self):
        staff = make_user("s1", "emp", name="น้องเอ")
        api = client_for(staff)
        api.post("/activity-logs/view/", {"kind": "download", "path": "/sales/5/receipt", "title": "ขาย #5 ใบเสร็จ",
                                          "file": "ใบเสร็จ-5.pdf"}, format="json")
        api.post("/activity-logs/view/", {"kind": "print", "path": "/sales/5/receipt", "title": "ขาย #5 ใบเสร็จ"}, format="json")
        got = [(l[0], l[1], l[2]) for l in logs() if l[1].endswith("เอกสาร")]
        self.assertEqual(got, [("s1", "ดาวน์โหลดเอกสาร", "ขาย #5 ใบเสร็จ · ใบเสร็จ-5.pdf"),
                               ("s1", "พิมพ์เอกสาร", "ขาย #5 ใบเสร็จ")])
        # ไม่ถูกซ่อนตอนกรองไม่เอาการเปิดหน้า
        res = client_for(self.boss).get("/activity-logs/", {"views": "0"}).data["results"]
        self.assertTrue(any(r["method"] == "PRINT" for r in res))
