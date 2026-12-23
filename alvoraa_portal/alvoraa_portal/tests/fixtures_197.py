"""Slice 197 (ALV-756): the shared setup for the Mark left tests. Everything is made up and rolled back.

Built on slice 194's Kit (site date pinned to Wed 16 Dec 2026). `last_worked` is Mon 7 Dec, the day before
the seven-day run starts, so a person from `listed()` is on list A and 7 Dec is a true "last day worked"."""

import frappe
from frappe.tests.utils import FrappeTestCase

from alvoraa_portal import absent_without_leave as aw
from alvoraa_portal.tests.fixtures_194 import Kit, day, pin_today

LAST_WORKED = str(day(8))
NOT_HERE = "This person cannot be marked as left from this list. Nothing was changed."


class Base197(FrappeTestCase):
	_slot = 0

	def setUp(self):
		frappe.set_user("Administrator")
		Base197._slot += 1
		self.kit = Kit("M%d%s" % (Base197._slot, type(self).__name__[:3]))
		self.mgr_user = self.kit.user("mgr")
		self.mgr = self.kit.employee("Mgr", user=self.mgr_user)
		self.conf_user, self.conf = self.hr("conf")

	def tearDown(self):
		frappe.set_user("Administrator")

	def hr(self, local, roles=("HR Manager",), companies=None, branches=()):
		user = self.kit.user(local, roles)
		emp = self.kit.employee(local.title(), user=user)
		for company in companies or [self.kit.company]:
			frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company", "for_value": company,
			                "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
		for b in branches:
			frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Branch", "for_value": b,
			                "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
		return user, emp

	def listed(self, first="Anil", reports_to=None, login=True, **kw):
		"""A person on list A (7 working days). With a login by default, so ERPNext has a User to switch off."""
		user = self.kit.user(first.lower()) if login else None
		p = self.kit.employee(first, user=user, reports_to=reports_to or self.mgr, **kw)
		self.kit.absent(p, [0, 1, 3, 4, 5, 6, 7])
		return p

	def second_company(self):
		name = "A197 Co %s" % self.kit.tag
		if not frappe.db.exists("Company", name):
			frappe.get_doc({"doctype": "Company", "company_name": name, "abbr": "Y%s" % self.kit.tag[-2:].upper(),
			                "default_currency": "INR", "country": "India"}).insert(ignore_permissions=True)
		return name

	def call(self, user, employee, day_=LAST_WORKED, confirmed=1, **extra):
		"""Press Mark left as `user`, with the site date pinned. Returns the answer; refusals raise."""
		frappe.set_user(user)
		try:
			with pin_today():
				return frappe.call(aw.mark_left_from_absent_list, employee=employee, last_working_day=day_,
				                   confirmed=confirmed, **extra)
		finally:
			frappe.set_user("Administrator")

	def tile(self, user, **args):
		frappe.set_user(user)
		try:
			with pin_today():
				return aw.absent_without_leave(**args)
		finally:
			frappe.set_user("Administrator")

	def refused(self, user, employee, words=None, **kw):
		with self.assertRaises(frappe.PermissionError) as c:
			self.call(user, employee, **kw)
		if words:
			self.assertEqual(str(c.exception), words)
		return str(c.exception)

	def status(self, employee):
		return frappe.db.get_value("Employee", employee, ["status", "relieving_date"], as_dict=True)

	def notes(self, employee):
		return frappe.get_all("Comment", filters={"reference_doctype": "Employee", "reference_name": employee,
		                                          "comment_type": "Info",
		                                          "content": ["like", "Marked as left from the Absent%"]},
		                      fields=["name", "content", "owner"])

	def assert_untouched(self, employee):
		self.assertEqual(self.status(employee).status, "Active")
		self.assertEqual(self.notes(employee), [])
