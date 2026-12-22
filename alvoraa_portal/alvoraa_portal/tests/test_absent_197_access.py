"""Slice 197 (ALV-756): what the tile now says to whom (AC-4, 15 to 17, 20; PRIV-2)."""

import frappe
from frappe.utils import add_days, nowdate

from alvoraa_portal.tests.fixtures_194 import day
from alvoraa_portal.tests.fixtures_197 import Base197

ROW_A = {"employee", "employee_name", "days", "first", "last"}
REPORTER = {"reported_by", "reported_on", "reported_day"}


class Access197(Base197):
	def own_confirmers(self, *users):
		import hrms.alvoraa_org_structure.settings as org
		from unittest import mock

		if not frappe.db.exists("Role", "S197 Confirmer"):
			frappe.get_doc({"doctype": "Role", "role_name": "S197 Confirmer"}).insert(ignore_permissions=True)
		for u in users:
			frappe.get_doc("User", u).add_roles("S197 Confirmer")
		patcher = mock.patch.object(org, "confirm_role", return_value="S197 Confirmer")
		patcher.start()
		self.addCleanup(patcher.stop)

	def report(self, manager_user, person, back=3):
		frappe.set_user(manager_user)
		try:
			from alvoraa_portal.leaver_report import send_leaver_report
			send_leaver_report(employee=person, last_working_day=str(add_days(nowdate(), -back)))
		finally:
			frappe.set_user("Administrator")

	def rows(self, a, which="a"):
		return {r["employee"]: r for r in a[which]["rows"]}

	# AC-4
	def test_manager_row_reported_flag_only(self):
		self.own_confirmers(self.conf_user)
		p, q = self.listed("Anil"), self.listed("Bina")
		self.report(self.mgr_user, p)
		a = self.tile(self.mgr_user)
		rows = self.rows(a)
		self.assertTrue(rows[p]["reported"])
		self.assertEqual(set(rows[p]), ROW_A | {"reported"})
		self.assertEqual(set(rows[q]), ROW_A, "the other row is unchanged")
		self.assertNotIn("can_mark_left", a)
		self.assertFalse(REPORTER & {k for r in a["a"]["rows"] for k in r})
		self.assertEqual(a["a"]["total"], 2, "the row stays on the list")

	# AC-15
	def test_button_only_for_confirmers(self):
		self.listed("Anil")
		self.assertTrue(self.tile(self.conf_user)["can_mark_left"])
		user, _ = self.hr("hruser", roles=("HR User",))
		a = self.tile(user)
		self.assertIs(a["can_mark_left"], False)
		self.assertEqual(a["a"]["total"], 1, "the same rows, only no button")

	# AC-16, AC-17
	def test_hr_row_reporter_line_and_nobody_else_gets_it(self):
		self.own_confirmers(self.conf_user)
		p, q = self.listed("Anil"), self.listed("Bina")
		self.report(self.mgr_user, p, back=9)
		a = self.tile(self.conf_user)
		rows = self.rows(a)
		full = frappe.db.get_value("User", self.mgr_user, "full_name")
		self.assertEqual(rows[p]["reported_by"], full)
		self.assertEqual(rows[p]["reported_on"], nowdate())
		self.assertEqual(rows[p]["reported_day"], str(add_days(nowdate(), -9)))
		self.assertFalse(REPORTER & set(rows[q]), "no other row has one")
		# an HR User who is not a confirmer, and a manager: no reporter key anywhere
		user, _ = self.hr("hruser", roles=("HR User",))
		self.assertFalse(REPORTER & {k for r in self.tile(user)["a"]["rows"] for k in r})
		self.assertFalse(REPORTER & {k for r in self.tile(self.mgr_user)["a"]["rows"] for k in r})
		# HR of another company never learns of this one's reporter
		other = self.second_company()
		from alvoraa_portal.tests.fixtures_194 import Kit
		Kit.switch(other, True)
		y_user, _ = self.hr("yhr", companies=[other])
		self.own_confirmers(y_user)
		y = self.kit.employee("InY", company=other)
		self.kit.absent(y, [0, 1, 3, 4, 5, 6, 7])
		ya = self.tile(y_user)
		self.assertEqual(list(self.rows(ya)), [y])
		self.assertFalse(REPORTER & {k for r in ya["a"]["rows"] for k in r})

	# AC-20
	def test_hr_view_wins(self):
		self.own_confirmers(self.conf_user)
		mine = self.kit.employee("Boss2", reports_to=self.conf)
		self.kit.absent(mine, [0, 1, 3, 4, 5, 6, 7])
		a = self.tile(self.conf_user)
		self.assertIn("can_mark_left", a)
		self.assertFalse([r for r in a["a"]["rows"] if "reported" in r])
