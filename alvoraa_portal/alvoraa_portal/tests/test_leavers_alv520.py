"""People who left are on the Salary Components and Workings report (ALV-520).

The report listed only Active employees, so anyone marked Left before HR ran it
had no row and their last pay was missing from DTC's sheet. Rule (Surbhi,
2 Dec 2026): list Active people, and anyone whose relieving date is on or after
the start of the period, whatever their status - provided they had joined by the
end of it. A Left person with no relieving date is not listed, and the message
says how many were left out.
"""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, add_months, get_first_day, get_last_day, nowdate

from alvoraa_portal.alvoraa_portal.report.salary_components_and_workings import (
	salary_components_and_workings as report,
)
from alvoraa_portal.payroll_month import days_in_month
from alvoraa_portal.tests import test_salary_report as base
from alvoraa_portal.tests.utils import ensure_fiscal_years

BASIC = 22000
OTHER_COMPANY = "Leaver Other Co"


def setUpModule():
	base.setUpModule()
	if not frappe.db.exists("Company", OTHER_COMPANY):
		frappe.get_doc({"doctype": "Company", "company_name": OTHER_COMPANY, "abbr": "LOC",
		                "default_currency": "INR", "country": "India"}).insert(ignore_permissions=True)
	for b in ("Leaver Branch A", "Leaver Branch B"):
		if not frappe.db.exists("Branch", b):
			frappe.get_doc({"doctype": "Branch", "branch": b}).insert(ignore_permissions=True)
	frappe.db.commit()


class LeaverCase(FrappeTestCase):
	def setUp(self):
		self.m1 = get_first_day(add_months(nowdate(), -1))
		self.m0 = get_first_day(add_months(nowdate(), -2))
		self.to = get_last_day(self.m1)
		ensure_fiscal_years(self.m0, self.m1)
		self.ss = frappe.db.get_value("Salary Structure", {"docstatus": 1, "company": base.COMPANY}, "name")
		if not self.ss:
			case = base.SalaryReportCase()
			case.emp = self._person("Seed", status="Active")
			case._paid()
			self.ss = frappe.db.get_value("Salary Structure", {"docstatus": 1, "company": base.COMPANY}, "name")

	def _person(self, first, status="Active", relieving=None, company=None, branch=None, paid=False,
	            days=0):
		doc = frappe.get_doc({
			"doctype": "Employee", "first_name": first, "company": company or base.COMPANY,
			"date_of_birth": "1990-01-01", "date_of_joining": str(self.m0),
			"gender": base._gender(), "status": "Active", "default_shift": base.SHIFT,
			"branch": branch})
		doc.flags.ignore_permissions = True
		doc.insert()
		if paid:
			a = frappe.get_doc({"doctype": "Salary Structure Assignment", "employee": doc.name,
			                    "salary_structure": self.ss, "from_date": str(self.m0),
			                    "base": BASIC, "company": base.COMPANY})
			a.flags.ignore_permissions = True
			a.insert()
			a.submit()
		if days:
			self._attend(doc.name, days)
		# Status last: Frappe refuses Attendance for a person who is not Active.
		if status != "Active" or relieving:
			frappe.db.set_value("Employee", doc.name, {"status": status, "relieving_date": relieving})
		return doc.name

	def _attend(self, emp, count, company=None):
		for i in range(count):
			day = add_days(self.m1, i)
			att = frappe.get_doc({"doctype": "Attendance", "employee": emp, "company": company or base.COMPANY,
			                      "attendance_date": day, "status": "Present", "shift": base.SHIFT})
			att.flags.ignore_permissions = True
			att.insert()
			att.submit()
			for t in ("10:02:00", "17:45:00"):
				c = frappe.get_doc({"doctype": "Employee Checkin", "employee": emp,
				                    "time": "%s %s" % (day, t), "shift": base.SHIFT})
				c.flags.ignore_permissions = True
				c.insert()

	def run_it(self):
		out = report.execute({"company": base.COMPANY, "from_date": str(self.m1), "to_date": str(self.to)})
		return {r["employee"]: r for r in out[1]}, out[2]


class TestLeavers(LeaverCase):
	def test_a_leaver_relieved_mid_range_is_paid_to_the_relieving_date(self):
		emp = self._person("Mid", status="Left", relieving=add_days(self.m1, 9), paid=True, days=10)
		rows, _msg = self.run_it()
		self.assertIn(emp, rows)
		self.assertEqual(rows[emp]["days_with_record"], 10)
		self.assertAlmostEqual(rows[emp]["basic"], 10 * BASIC / days_in_month(self.m1), 1)

	def test_a_leaver_relieved_before_the_range_is_not_listed(self):
		emp = self._person("Early", status="Left", relieving=add_days(self.m1, -5), paid=True)
		rows, _msg = self.run_it()
		self.assertNotIn(emp, rows)

	def test_an_active_employee_is_unchanged(self):
		emp = self._person("Stays", paid=True, days=3)
		rows, _msg = self.run_it()
		self.assertEqual(rows[emp]["days_with_record"], 3)

	def test_an_inactive_person_relieved_in_the_range_is_listed_too(self):
		emp = self._person("Inact", status="Inactive", relieving=add_days(self.m1, 4), paid=True, days=5)
		rows, _msg = self.run_it()
		self.assertIn(emp, rows)

	def test_a_left_person_with_no_relieving_date_is_counted_not_listed(self):
		before = report._leavers_without_date(base.COMPANY, {}, self.to)
		emp = self._person("NoDate", status="Left", paid=True)
		rows, msg = self.run_it()
		self.assertNotIn(emp, rows)
		self.assertIn("{0} employee(s) are marked Left with no relieving date".format(before + 1), msg)
		self.assertNotIn("NoDate", msg)

	def test_a_person_who_joins_after_the_range_is_not_listed(self):
		emp = self._person("Later", status="Left", relieving=add_days(self.to, 40), paid=True)
		frappe.db.set_value("Employee", emp, "date_of_joining", add_days(self.to, 5))
		rows, _msg = self.run_it()
		self.assertNotIn(emp, rows)

	def test_another_companys_leaver_does_not_appear(self):
		emp = self._person("Elsewhere", status="Left", relieving=add_days(self.m1, 9),
		                   company=OTHER_COMPANY, paid=False)
		frappe.db.set_value("Employee", emp, "company", OTHER_COMPANY)
		rows, _msg = self.run_it()
		self.assertNotIn(emp, rows)

	def test_an_hr_login_scoped_to_one_branch_does_not_see_another_branchs_leaver(self):
		mine = self._person("Mine", status="Left", relieving=add_days(self.m1, 9), branch="Leaver Branch A", paid=True, days=3)
		theirs = self._person("Theirs", status="Left", relieving=add_days(self.m1, 9), branch="Leaver Branch B", paid=True, days=3)
		user = "alv520.branch.hr@example.com"
		if not frappe.db.exists("User", user):
			u = frappe.get_doc({"doctype": "User", "email": user, "first_name": "Branch",
			                    "send_welcome_email": 0})
			u.insert(ignore_permissions=True)
			u.add_roles("HR User")
		for allow, value in (("Company", base.COMPANY), ("Branch", "Leaver Branch A")):
			if not frappe.db.exists("User Permission", {"user": user, "allow": allow, "for_value": value}):
				frappe.get_doc({"doctype": "User Permission", "user": user, "allow": allow,
				                "for_value": value, "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
		as_admin, _msg = self.run_it()
		self.assertIn(theirs, as_admin)
		frappe.set_user(user)
		try:
			rows, _msg = self.run_it()
		finally:
			frappe.set_user("Administrator")
		self.assertNotIn(theirs, rows)
		self.assertIn(mine, rows)
