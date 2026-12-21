"""Slice 194, Amendment 1 (AC-62 to 64, 68 to 70): the per-company Absence Follow-up tick.

Off means refused or empty on the server. Each test has a control beside it (the same person, the tick on),
so a test that is red for another reason cannot pass.
"""

from unittest import mock

import frappe
from frappe.tests.utils import FrappeTestCase

from alvoraa_portal import absent_without_leave as aw
from alvoraa_portal.hr_api import get_employee_dashboard
from alvoraa_portal.tests.fixtures_194 import Kit, pin_today
from alvoraa_portal.tests import test_absent_194_access as access


class Setting194(FrappeTestCase):
	"""Borrows the access tests' helpers without inheriting their tests."""
	_slot = 0
	_home_company = None
	listed, ask, ids, _hr, _second_company = (access.Access194.listed, access.Access194.ask, access.Access194.ids,
	                                          access.Access194._hr, access.Access194._second_company)

	def setUp(self):
		frappe.set_user("Administrator")
		Setting194._slot += 1
		self.kit = Kit("St%d" % Setting194._slot)
		# Kit takes whichever company Frappe returns first (not always the oldest); earlier tests here add companies, so pin the one this class started from.
		if Setting194._home_company is None:
			Setting194._home_company = self.kit.company
		self.kit.company = Setting194._home_company
		Kit.switch(self.kit.company, True)
		self.mgr_user = self.kit.user("mgr")
		self.mgr = self.kit.employee("Mgr", user=self.mgr_user)

	def tearDown(self):
		frappe.set_user("Administrator")

	def off(self, company=None):
		Kit.switch(company or self.kit.company, False)

	def on(self, company=None):
		Kit.switch(company or self.kit.company, True)

	# AC-62
	def test_off_by_default_refused_or_empty(self):
		other = self._second_company()
		self.assertEqual(frappe.db.get_value("Company", other, aw.SWITCH), 0, "a company never touched reads off")
		anil = self.listed()
		self.on()
		self.assertEqual(self.ids(self.ask(self.mgr_user)), [anil], "control: on, the manager sees the report")
		hr_user, _hr = self._hr("hroff")
		self.assertEqual(self.ids(self.ask(hr_user)), [anil], "control: on, HR sees the person")
		self.off()
		a = self.ask(self.mgr_user)
		self.assertEqual((a["a"]["total"], a["b"]["total"], a["a"]["rows"]), (0, 0, []))
		self.assertEqual(self.ask(self.mgr_user, which="a", start=0)["a"]["rows"], [])
		with self.assertRaises(frappe.PermissionError) as ctx:
			self.ask(hr_user)
		self.assertIn("switched off for your company", str(ctx.exception))
		with self.assertRaises(frappe.PermissionError):
			self.ask(hr_user, which="a", start=0)

	# AC-63
	def test_off_means_no_own_line(self):
		anil_user = self.kit.user("anilown")
		anil = self.kit.employee("AnilOwn", user=anil_user, reports_to=self.mgr)
		self.kit.absent(anil, [0, 1, 3, 4, 5, 6, 7])
		self.on()
		frappe.set_user(anil_user)
		with pin_today():
			self.assertEqual(get_employee_dashboard()["absent_line"]["kind"], "a", "control: on, the line shows")
		self.off()
		with pin_today(), mock.patch.object(aw, "lists_for") as lists:
			self.assertIsNone(get_employee_dashboard()["absent_line"])
		lists.assert_not_called()

	# AC-64
	def test_only_companies_that_are_on(self):
		other = self._second_company()
		x = self.listed("Xp")
		y = self.kit.employee("Yp", reports_to=self.mgr, company=other)
		self.kit.absent(y, [0, 1, 3, 4, 5, 6, 7])
		hr_user, _hr = self._hr("hrtwo", companies=[self.kit.company, other])
		self.on()
		self.off(other)
		a = self.ask(self.mgr_user)
		self.assertEqual((self.ids(a), a["a"]["total"]), ([x], 1), "the manager: only the company that is on")
		a = self.ask(hr_user, which="a")
		self.assertIn(x, self.ids(a))
		self.assertNotIn(y, self.ids(a), "HR: the company that is off never appears")
		self.on(other)
		self.assertEqual(sorted(self.ids(self.ask(self.mgr_user))), sorted([x, y]), "control: both on, both appear")
		self.assertIn(y, self.ids(self.ask(hr_user, which="a")))

	# AC-68
	def test_only_hr_of_that_company_may_change(self):
		other = self._second_company()
		hr_user, _hr = self._hr("hrx")
		plain = self.kit.user("plainx")

		def change(user, company):
			frappe.set_user(user)
			try:
				doc = frappe.get_doc("Company", company)
				doc.get_doc_before_save = lambda: frappe.get_doc("Company", company)
				setattr(doc, aw.SWITCH, 1)
				aw.guard_company_settings(doc)
			finally:
				frappe.set_user("Administrator")

		self.off()                                               # so that ticking it is a change
		change("Administrator", self.kit.company)
		change(hr_user, self.kit.company)                        # control: HR of this company
		with self.assertRaises(frappe.PermissionError):
			change(hr_user, other)                               # HR of another company
		with self.assertRaises(frappe.PermissionError):
			change(plain, self.kit.company)
		hooks = frappe.get_hooks("doc_events")["Company"]["validate"]
		self.assertIn("alvoraa_portal.absent_without_leave.guard_company_settings", hooks)

	# AC-69
	def test_who_and_when_is_recorded(self):
		self.off()
		frappe.set_user("Administrator")
		doc = frappe.get_doc("Company", self.kit.company)
		doc.set(aw.SWITCH, 1)
		doc.save(ignore_permissions=True, ignore_version=False)   # in a test run Frappe skips Version by default
		rows = frappe.get_all("Version", filters={"ref_doctype": "Company", "docname": self.kit.company},
		                      fields=["owner", "creation", "data"], order_by="creation desc", limit=1)
		self.assertTrue(rows and aw.SWITCH in rows[0].data, "a Version row holds the change, with owner and time")
		self.assertEqual(rows[0].owner, "Administrator")

	# AC-70
	def test_help_text_words(self):
		field = frappe.db.get_value("Custom Field", {"dt": "Company", "fieldname": aw.SWITCH},
		                            ["description", "default", "label", "fieldtype"], as_dict=True)
		self.assertEqual(field.description, aw.HELP)
		self.assertIn("'Unapproved absence counts (7 or more days) are visible to the employee, their direct "
		              "manager and HR, for attendance follow-up.'", field.description)
		self.assertEqual((field.default, field.label, field.fieldtype), ("0", "Absence Follow-up", "Check"))
