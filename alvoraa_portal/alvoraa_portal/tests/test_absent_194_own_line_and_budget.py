"""Slice 194 (ALV-750): the person's own line, and what the tile costs (AC-42 to 45, 55, 49).

The own line is one more key on get_employee_dashboard, worked out by the same function the manager's tile
uses. Statement counts are asserted flat in the number of people; the real 286-candidate figure at a real
tenant is in 03-implementation-notes.md.
"""

from unittest import mock

import frappe
from frappe.tests.utils import FrappeTestCase

from alvoraa_portal import absent_without_leave as aw
# Load the modules that copy `rule_set_for` into themselves at import time BEFORE any test patches it.
# Otherwise the first import can happen inside the patch, keeps the mock for good, and every later
# test then sees a payroll rule set at every company (four test_day_change_088d errors in CI part 1).
from alvoraa_portal import grooming, leave_rules, payroll_slip  # noqa: F401
from alvoraa_portal.hr_api import get_employee_dashboard
from alvoraa_portal.tests.fixtures_194 import Kit, pin_today


class OwnLine194(FrappeTestCase):
	_slot = 0

	def setUp(self):
		frappe.set_user("Administrator")
		OwnLine194._slot += 1
		self.kit = Kit("Ow%d" % OwnLine194._slot)
		self.mgr_user = self.kit.user("mgr")
		self.mgr = self.kit.employee("Mgr", user=self.mgr_user)
		self.user = self.kit.user("anil")
		self.anil = self.kit.employee("Anil", user=self.user, reports_to=self.mgr)

	def tearDown(self):
		frappe.set_user("Administrator")

	def dashboard(self, user):
		frappe.set_user(user)
		try:
			with pin_today():
				return get_employee_dashboard()
		finally:
			frappe.set_user("Administrator")

	def tile(self):
		frappe.set_user(self.mgr_user)
		try:
			with pin_today():
				return aw.absent_without_leave(which="a")
		finally:
			frappe.set_user("Administrator")

	# AC-42, AC-45
	def test_line_appears_equals_the_managers_row_and_disappears(self):
		self.assertIsNone(self.dashboard(self.user)["absent_line"])
		self.kit.absent(self.anil, [0, 1, 3, 4, 5, 6, 7])
		line = self.dashboard(self.user)["absent_line"]
		row = self.tile()["a"]["rows"][0]
		self.assertEqual((line["kind"], line["days"], line["first"], line["last"], line["can_apply"]),
		                 ("a", row["days"], row["first"], row["last"], True))
		frappe.get_doc("Attendance", {"employee": self.anil, "attendance_date": "2026-12-11"}).cancel()
		self.assertIsNone(self.dashboard(self.user)["absent_line"], "gone on the next load once the day is fixed")

	# AC-44
	def test_dashboard_names_nobody_else(self):
		other = self.kit.employee("Zorro", reports_to=self.mgr)
		self.kit.absent(other, [0, 1, 3, 4, 5, 6, 7])
		self.kit.absent(self.anil, [0, 1, 3, 4, 5, 6, 7])
		blob = frappe.as_json(self.dashboard(self.user)["absent_line"])
		self.assertNotIn(other, blob)
		self.assertNotIn("Zorro", blob)
		self.assertEqual(set(self.dashboard(self.user)["absent_line"]), {"kind", "days", "first", "last", "can_apply"})

	# AC-43
	def test_ask_hr_when_the_employee_cannot_file(self):
		self.kit.absent(self.anil, [0, 1, 3, 4, 5, 6, 7])             # 7 days: more than 5
		with mock.patch("alvoraa_portal.payroll_rules_apply.rule_set_for", return_value=object()):
			self.assertFalse(self.dashboard(self.user)["absent_line"]["can_apply"])
		self.assertTrue(self.dashboard(self.user)["absent_line"]["can_apply"], "no rule set: they can apply")

	# AC-24 (own line)
	def test_agency_staff_have_no_line(self):
		self.kit.absent(self.anil, [0, 1, 3, 4, 5, 6, 7])
		frappe.db.set_value("Employee", self.anil, "employment_agency", "Some Agency")
		self.assertIsNone(self.dashboard(self.user)["absent_line"])

	# AC-55, AC-44
	def test_statements_are_flat_in_the_number_of_people(self):
		def statements(conds):
			seen = []
			real = frappe.db.sql

			def watch(q, *a, **k):
				seen.append(1)
				return real(q, *a, **k)

			with mock.patch.object(frappe.db, "sql", watch), pin_today():
				aw.lists_for(conds)
			return len(seen)

		few = [self.kit.employee("F%d" % i, reports_to=self.mgr) for i in range(3)]
		for p in few:
			self.kit.absent(p, [0, 1, 3, 4, 5, 6, 7])
		n_few = statements([["reports_to", "=", self.mgr]])
		many = [self.kit.employee("M%d" % i, reports_to=self.mgr) for i in range(25)]
		for p in many:
			self.kit.absent(p, [0, 1, 3, 4, 5, 6, 7])
		n_many = statements([["reports_to", "=", self.mgr]])
		self.assertEqual(n_few, n_many, "the number of statements does not grow with the number of people")
		self.assertLessEqual(n_many, 14)
		self.assertEqual(statements([["name", "=", self.anil]]), 1, "under 7 Absent rows the work stops after one statement")

	def test_one_read_per_source_up_to_a_thousand_people(self):
		self.assertEqual(len(aw._cut(list(range(1000)))), 1)
		self.assertEqual(len(aw._cut(list(range(1001)))), 2)

	# AC-49
	def test_nothing_is_stored(self):
		self.kit.absent(self.anil, [0, 1, 3, 4, 5, 6, 7])
		tables = ["Attendance", "Leave Application", "Employee Checkin", "Attendance Request", "Employee",
		          "Comment", "Version", "Notification Log", "Email Queue", "Error Log"]
		before = [frappe.db.count(t) for t in tables]
		self.tile()
		self.dashboard(self.user)
		self.assertEqual([frappe.db.count(t) for t in tables], before)
