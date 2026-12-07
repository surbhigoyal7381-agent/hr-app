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


class TestTheRefusalIsTheSameForARealRowAndAMadeUpOne(Wave4Base):
	"""AC-26, AC-27. A store HR person outside a row's branch must not be able to tell a real row from a made-up one,
	by the words or by how much work the refusal took (queries are the measure here: a clock is noise)."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.p = fx.people()
		fx.give_documents(cls.p["other_branch"])

	def _refusal(self, row):
		from alvoraa_portal import employee_documents_read as docs

		counted = {"n": 0}
		real = frappe.db.sql

		def counting(*a, **k):
			counted["n"] += 1
			return real(*a, **k)

		frappe.set_user(self.p["hr_store_user"])
		frappe.db.sql = counting
		try:
			with self.assertRaises(frappe.PermissionError) as c:
				docs.open_employee_document(row=row)
		finally:
			frappe.db.sql = real
			frappe.set_user("Administrator")
		return str(c.exception), counted["n"]

	def test_slice100_ac26_ac27_a_real_row_out_of_scope_and_a_made_up_row_refuse_alike(self):
		real_row = frappe.db.get_value("Employee Document", {"parent": self.p["other_branch"], "attachment": ["is", "set"]}, "name")
		self.assertTrue(real_row, "the other store's employee has a document: the control")
		self._refusal(real_row)   # warm Frappe's own permission caches, so the two timed calls start level
		real_text, real_queries = self._refusal(real_row)
		fake_text, fake_queries = self._refusal("does-not-exist-s100")
		self.assertEqual(real_text, fake_text)
		self.assertLessEqual(abs(real_queries - fake_queries), 1, f"{real_queries} queries for the real row, {fake_queries} for the made-up one")
