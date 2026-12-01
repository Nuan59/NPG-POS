"""
🔒 สิทธิ์ที่ต้องกันที่ backend (ไม่ใช่แค่ซ่อนปุ่มบนหน้าเว็บ)
- จัดการพนักงาน: พนักงานทั่วไปห้ามสร้าง adm / เลื่อนตัวเองเป็น adm / เปลี่ยนรหัส adm / ลบ adm
- พนักงานที่ปิดเมนูไว้ → ลบข้อมูลของเมนูนั้นไม่ได้
"""
from api.models import Bike, Customer, NPGAccount, Order, User

from .helpers import BaseTestCase, client_for, make_customer, make_npg_account, make_order, make_user

ALL_KEYS = ("sale", "customer", "inventory", "storage", "gifts", "parts", "service_history", "registration",
            "calculator", "npg", "cashflow", "board", "employees", "reports", "tax_invoice", "input_tax")


def perms(on=(), off_rest=True):
    return {k: (k in on) for k in ALL_KEYS} if off_rest else {k: True for k in on}


class EmployeeManagementPermissionTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.admin = make_user("boss", "adm")
        self.emp = make_user("staff", "emp")
        self.emp.permissions = perms(on=("sale",))
        self.emp.save()
        self.hr = make_user("hr", "emp")
        self.hr.permissions = perms(on=("employees",))
        self.hr.save()
        self.other = make_user("other", "emp")

    def _body(self, **kw):
        b = {"name": "x", "username": "x", "password": "pw12345", "role": "emp"}
        b.update(kw)
        return b

    def test_plain_employee_cannot_manage_employees(self):
        c = client_for(self.emp)
        self.assertEqual(c.post("/employees/", self._body(username="evil", role="adm"), format="json").status_code, 403)
        self.assertFalse(User.objects.filter(username="evil").exists())
        # เลื่อนตัวเองเป็น adm
        r = c.put(f"/employees/{self.emp.id}/", self._body(username="staff", role="adm"), format="json")
        self.assertEqual(r.status_code, 403)
        self.emp.refresh_from_db()
        self.assertEqual(self.emp.role, "emp")
        # เปลี่ยนรหัส adm
        r = c.put(f"/employees/{self.admin.id}/", self._body(username="boss", role="adm", password="hacked"), format="json")
        self.assertEqual(r.status_code, 403)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password("pw12345"))
        # ลบ / ปิดการใช้งาน adm
        self.assertEqual(c.delete(f"/employees/{self.admin.id}/").status_code, 403)
        self.assertEqual(c.post(f"/employees/{self.admin.id}/toggle_active/").status_code, 403)
        self.assertTrue(User.objects.get(pk=self.admin.id).is_active)

    def test_employee_with_menu_can_manage_only_emp_accounts(self):
        c = client_for(self.hr)
        r = c.post("/employees/", self._body(username="newbie"), format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(c.post("/employees/", self._body(username="boss2", role="adm"), format="json").status_code, 403)
        self.assertEqual(c.post("/employees/", self._body(username="mon2", role="mon"), format="json").status_code, 403)
        r = c.put(f"/employees/{self.other.id}/", self._body(name="อื่น", username="other"), format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(c.put(f"/employees/{self.other.id}/", self._body(username="other", role="adm"),
                               format="json").status_code, 403)
        self.assertEqual(c.put(f"/employees/{self.admin.id}/", self._body(username="boss", role="adm"),
                               format="json").status_code, 403)
        # แก้สิทธิ์ตัวเองไม่ได้
        self.assertEqual(c.put(f"/employees/{self.hr.id}/", {**self._body(username="hr"), "permissions": perms(ALL_KEYS)},
                               format="json").status_code, 403)
        self.assertEqual(c.post(f"/employees/{self.other.id}/toggle_active/").status_code, 200)
        # ลบ = adm เท่านั้น
        self.assertEqual(c.delete(f"/employees/{self.other.id}/").status_code, 403)

    def test_admin_still_can_do_everything(self):
        c = client_for(self.admin)
        self.assertEqual(c.post("/employees/", self._body(username="boss2", role="adm"), format="json").status_code, 200)
        self.assertEqual(c.put(f"/employees/{self.emp.id}/", self._body(username="staff", role="mon"),
                               format="json").status_code, 200)
        self.assertEqual(c.delete(f"/employees/{self.other.id}/").status_code, 204)
        self.assertEqual(c.delete(f"/employees/{self.admin.id}/").status_code, 400)  # ลบตัวเองไม่ได้
        self.assertEqual(c.put("/employees/999999/", self._body(), format="json").status_code, 404)


class MenuDeletePermissionTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.customer = make_customer()
        self.order = make_order(customer=self.customer)
        self.bike = Bike.objects.create(model_name="Wave", model_code="W1", chassi="CH-PERM")
        self.account = make_npg_account(order=make_order(customer=self.customer))

    def test_locked_employee_cannot_delete(self):
        u = make_user("locked", "emp")
        u.permissions = perms()
        u.save()
        c = client_for(u)
        for url in (f"/customers/{self.customer.id}/", f"/inventory/{self.bike.id}/", f"/order/{self.order.id}/",
                    f"/npg/accounts/{self.account.id}/"):
            self.assertEqual(c.delete(url).status_code, 403, url)
        self.assertTrue(Customer.objects.filter(pk=self.customer.id).exists())
        self.assertTrue(Bike.objects.filter(pk=self.bike.id).exists())
        self.assertTrue(Order.objects.filter(pk=self.order.id).exists())
        self.assertTrue(NPGAccount.objects.filter(pk=self.account.id).exists())

    def test_employee_with_menu_can_delete(self):
        u = make_user("inv", "emp")
        u.permissions = perms(on=("inventory", "customer"))
        u.save()
        c = client_for(u)
        self.assertLess(c.delete(f"/inventory/{self.bike.id}/").status_code, 300)
        self.assertEqual(c.delete(f"/order/{self.order.id}/").status_code, 403)  # ไม่มีสิทธิ์ขาย


class CostAndProfitHiddenFromStaffTests(BaseTestCase):
    """ตัวเลขทุน / กำไร / ดอกเบี้ย ต้องไม่หลุดไปถึงพนักงานผ่าน API"""

    def setUp(self):
        super().setUp()
        self.admin = make_user("boss", "adm")
        self.staff = make_user("staff", "emp")
        self.staff.permissions = {k: True for k in ALL_KEYS}
        self.staff.save()
        self.account = make_npg_account()

    def test_financial_reports_are_admin_only(self):
        for url in ("/reports/financial/summary/", "/reports/financial/by_model/", "/reports/financial/overview/"):
            self.assertEqual(client_for(self.staff).get(url).status_code, 403, url)
            self.assertEqual(client_for(self.admin).get(url).status_code, 200, url)
            self.assertEqual(client_for(make_user(f"mon-{url[-8:-1]}", "mon")).get(url).status_code, 200, url)

    def test_npg_profit_hidden_from_staff(self):
        hidden = ("principal_paid", "interest_received", "realized_profit")
        m = client_for(self.staff).get(f"/npg/accounts/{self.account.id}/").data["metrics"]
        self.assertFalse(set(hidden) & set(m), m)
        self.assertIn("paid", m)
        m = client_for(self.admin).get(f"/npg/accounts/{self.account.id}/").data["metrics"]
        self.assertTrue(set(hidden) <= set(m))
        rows = client_for(self.staff).get("/npg/accounts/").data
        rows = rows.get("results", rows) if isinstance(rows, dict) else rows
        self.assertFalse(any(set(hidden) & set(r.get("metrics") or {}) for r in rows))
