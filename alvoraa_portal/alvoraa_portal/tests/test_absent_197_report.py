"""Slice 197 (ALV-756): the manager's report form on the server (AC-11, 12; D4)."""

import frappe
from frappe.utils import add_days, nowdate

from alvoraa_portal.tests.fixtures_197 import Base197


class Report197(Base197):
	def setUp(self):
		super().setUp()
		import hrms.alvoraa_org_structure.settings as org
		from unittest import mock

		if not frappe.db.exists("Role", "S197 Confirmer"):
			frappe.get_doc({"doctype": "Role", "role_name": "S197 Confirmer"}).insert(ignore_permissions=True)
		frappe.get_doc("User", self.conf_user).add_roles("S197 Confirmer")
		patcher = mock.patch.object(org, "confirm_role", return_value="S197 Confirmer")
		patcher.start()
		self.addCleanup(patcher.stop)
		self.p = self.kit.employee("Anil", reports_to=self.mgr)

	def send(self, when):
		from alvoraa_portal.leaver_report import send_leaver_report
		frappe.set_user(self.mgr_user)
		try:
			return send_leaver_report(employee=self.p, last_working_day=when)
		finally:
			frappe.set_user("Administrator")

	def todos(self):
		return frappe.get_all("ToDo", filters={"alv_leaver_employee": self.p})

	# AC-11
	def test_over_31_days_says_ask_hr(self):
		first = frappe.db.get_value("Employee", self.p, "first_name")
		with self.assertRaises(frappe.PermissionError) as c:
			self.send(str(add_days(nowdate(), -40)))
		self.assertEqual(str(c.exception), "That day is more than 31 days ago, so it cannot be reported here. "
		                 "Ask HR to mark %s as left." % first)
		self.assertEqual(self.todos(), [])

	# AC-12
	def test_before_joining_is_its_own_sentence(self):
		frappe.db.set_value("Employee", self.p, "date_of_joining", add_days(nowdate(), -5))
		with self.assertRaises(frappe.PermissionError) as c:
			self.send(str(add_days(nowdate(), -10)))
		self.assertIn("cannot be before", str(c.exception))
		self.assertNotIn("Ask HR", str(c.exception))
		self.assertEqual(self.todos(), [])

	# D4: `getdate("")` is today, so the server itself must refuse an empty date
	def test_empty_date_is_refused_on_the_server(self):
		for empty in ("", "   ", None):
			with self.assertRaises(frappe.PermissionError) as c:
				self.send(empty)
			self.assertEqual(str(c.exception), "Give the last working day as a date.")
		self.assertEqual(self.todos(), [])
		self.assertTrue(self.send(str(add_days(nowdate(), -3)))["ok"], "control")
