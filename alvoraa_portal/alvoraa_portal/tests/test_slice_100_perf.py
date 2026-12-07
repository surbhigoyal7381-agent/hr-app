"""Slice 100: the Positions reach figure is read in bulk, and gives the same answer as the one-user rule.

`permitted_employee_filters_many` restates `permitted_employee_filters` over bulk reads so that the warning panel
costs a handful of queries however many readers there are (measured: see the implementation notes). The pin below
is what stops the two from drifting apart. Synthetic people only.
"""
import frappe

from alvoraa_portal.tests import fixtures_078 as fx
from alvoraa_portal.tests.fixtures_045 import Wave4Base, own_user
from hrms.alvoraa_hr_core.access import permitted_employee_filters, permitted_employee_filters_many


def _norm(f):
	return {k: (sorted(v[1]) if v[0] == "in" else v) for k, v in f.items()}


class TestTheBulkScopeEqualsTheOneUserScope(Wave4Base):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.p = fx.people()
		cls.sm = own_user("s100perfsm", ("Employee", "System Manager"))
		cls.hr_nobody = own_user("s100perfhrnone", ("HR Manager",))          # an HR role, no employee, no permission
		cls.company_hr = own_user("s100perfcohr", ("Employee", "HR User"))
		cls.plain = own_user("s100perfplain", ("Employee",))
		company = frappe.db.get_value("Employee", cls.p["no_photo"], "company")
		if not frappe.db.exists("User Permission", {"user": cls.company_hr, "allow": "Company", "for_value": company}):
			frappe.get_doc({"doctype": "User Permission", "user": cls.company_hr, "allow": "Company",
			                "for_value": company}).insert(ignore_permissions=True)
		frappe.db.commit()

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.delete("User Permission", {"user": cls.company_hr})
		frappe.db.commit()
		super().tearDownClass()

	def test_slice100_perf_every_kind_of_reader_gets_the_same_scope_in_bulk_as_one_at_a_time(self):
		users = [self.p["hr_wide_user"], self.p["hr_store_user"], self.p["nobody_user"], self.sm, self.hr_nobody,
		         self.company_hr, self.plain, self.p["no_photo_user"]]
		bulk = permitted_employee_filters_many(users)
		for u in users:
			self.assertEqual(_norm(bulk[u]), _norm(permitted_employee_filters(u)), u)
		self.assertIn("branch", bulk[self.p["hr_store_user"]], "the store HR person is narrowed to her branch: the control")
		self.assertEqual(bulk[self.plain], {"name": ["in", []]}, "a plain employee matches nothing, and the dict is never empty")

	def test_slice100_perf_the_bulk_read_takes_a_fixed_number_of_queries(self):
		users = [self.p["hr_wide_user"], self.p["hr_store_user"], self.sm, self.company_hr, self.plain, self.hr_nobody]
		counted = {"n": 0}
		real = frappe.db.sql

		def counting(*a, **k):
			counted["n"] += 1
			return real(*a, **k)

		frappe.db.sql = counting
		try:
			permitted_employee_filters_many(users)
			many = counted["n"]
			counted["n"] = 0
			# Three more readers, none adding a new company permission: the count must not move.
			permitted_employee_filters_many(users + [self.p["nobody_user"], self.p["no_photo_user"], self.p["gps_user"]])
			few = counted["n"]
		finally:
			frappe.db.sql = real
		self.assertEqual(many, few, "the query count must not grow with the number of readers")
		self.assertLessEqual(many, 7)
