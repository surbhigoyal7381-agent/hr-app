"""Slice 180: manager phone actions. The server side of the card.

The only server change is one line: `today()` now sends each "not clocked in"
person as `{employee, employee_name}` instead of a bare name, so the browser
can match the opened card by id (SEC-3). These tests pin that shape and the
rules the card relies on: who appears, who does not, and that a reply carries
no money. They use the world and helpers of test_grooming_066.
"""

import json

import frappe

import alvoraa_portal.attendance_correction as ac
import alvoraa_portal.grooming as grooming
from alvoraa_portal.tests import test_grooming_066 as world
from alvoraa_portal.tests.test_grooming_066 import (
	COMPANY, JUNIOR, NORTH, P, TODAY, _employee, _insert, _mark, _punch, as_user, user,
)

setUpModule = world.setUpModule
tearDownModule = world.tearDownModule

TOP_KEYS = {"show", "day", "rows", "not_in", "count", "reasons", "other_max", "other_hint",
            "raise_reasons"}


def _ids(d):
	return {r["employee"] for r in d["rows"]}, {n["employee"] for n in d["not_in"]}


class TestCardShape(world.Case):
	def test_ac43_priv1_the_reply_has_exactly_these_keys(self):
		_mark("Ravi", "Rahul")
		with as_user("Ravi"):
			d = grooming.today()
		self.assertEqual(set(d), TOP_KEYS)
		self.assertEqual(set(d["not_in"][0]), {"employee", "employee_name"})
		by = {r["employee"]: r for r in d["rows"]}
		marked, open_ = by[P["Rahul"]], by[P["Aman"]]
		self.assertEqual(set(marked), {"employee", "employee_name", "first", "designation", "in_at",
		                               "half_day", "mark"})
		self.assertEqual(set(marked["mark"]), {"name", "reason", "at", "mine", "by", "marked_as",
		                                       "has_login"})
		self.assertEqual(set(open_), {"employee", "employee_name", "first", "designation", "in_at",
		                              "half_day", "can_mark", "why_not", "why_code", "has_login",
		                              "needs_told_tick"})
		self.assertNotIn("₹", json.dumps(d))

	def test_ac43_not_in_is_an_id_and_a_name_never_a_bare_string(self):
		with as_user("Ravi"):
			d = grooming.today()
		self.assertIn(P["Asha"], [n["employee"] for n in d["not_in"]])
		for n in d["not_in"]:
			self.assertIsInstance(n, dict)
			self.assertTrue(frappe.db.exists("Employee", n["employee"]))


class TestSameName(world.Case):
	def test_ac39_sec3_two_people_one_name_each_keeps_their_own_id(self):
		ids = []
		for i in range(2):
			ids.append(_insert({"doctype": "Employee", "first_name": "Twin", "last_name": "G180",
			                    "gender": world._gender(), "date_of_birth": "1990-01-01",
			                    "date_of_joining": frappe.utils.add_days(TODAY, -300),
			                    "create_user_permission": 0, "company": COMPANY, "grade": JUNIOR,
			                    "reports_to": P["Ravi"], "branch": NORTH,
			                    "holiday_list": world.HOLIDAYS}).name)
		try:
			_punch(ids[0], TODAY)
			with as_user("Ravi"):
				d = grooming.today()
			in_rows, in_not = _ids(d)
			self.assertIn(ids[0], in_rows)
			self.assertNotIn(ids[0], in_not)
			self.assertIn(ids[1], in_not)
			self.assertNotIn(ids[1], in_rows)
			self.assertEqual({r["employee_name"] for r in d["rows"] if r["employee"] == ids[0]},
			                 {n["employee_name"] for n in d["not_in"] if n["employee"] == ids[1]})
		finally:
			frappe.db.delete("Employee Checkin", {"employee": ("in", ids)})
			for i in ids:
				frappe.delete_doc("Employee", i, force=True, ignore_permissions=True)


class TestWhoIsOnTheList(world.Case):
	def test_ac38_sec1_only_a_direct_active_report_in_a_company_with_the_rule_on(self):
		with as_user("Ravi"):
			d = grooming.today()
		in_rows, in_not = _ids(d)
		seen = in_rows | in_not
		for first in ("Vikas", "Neha", "Omkar", "Pia", "Leaver", "Ravi", "Sunil", "Ritika", "Anil"):
			self.assertNotIn(P[first], seen, first)
		self.assertIn(P["Rahul"], seen)

	def test_ac38_a_manager_who_left_gets_show_false(self):
		with as_user("Lena"):
			self.assertEqual(grooming.today(), {"show": False})

	def test_ac38_a_person_who_is_nobodys_report_sees_nothing(self):
		with as_user("Ritika"):
			self.assertEqual(grooming.today(), {"show": False})

	def test_ac38_another_managers_team_is_not_mine(self):
		with as_user("Neha"):
			d = grooming.today()
		in_rows, in_not = _ids(d)
		self.assertEqual(in_rows | in_not, {P["Vikas"]})


class TestGuest(world.Case):
	def test_ac46_guest_is_refused_on_the_three_calls_the_card_reads(self):
		"""The gate Frappe runs before a call from the web (`is_whitelisted`):
		Guest is refused unless the function is `allow_guest`."""
		from alvoraa_portal.hr_api import get_employee_scorecard
		frappe.set_user("Guest")
		try:
			for fn in (grooming.today, ac.month, get_employee_scorecard):
				with self.assertRaises(frappe.PermissionError):
					frappe.is_whitelisted(fn)
		finally:
			frappe.set_user("Administrator")

	def test_ac46_a_signed_in_user_passes_the_same_gate(self):
		from alvoraa_portal.hr_api import get_employee_scorecard
		with as_user("Ravi"):
			for fn in (grooming.today, ac.month, get_employee_scorecard):
				frappe.is_whitelisted(fn)


class TestEmployeeStillTold(world.Case):
	def test_ac44_mark_tells_the_person_and_undo_keeps_the_record(self):
		name = _mark("Ravi", "Rahul")
		bells = world._bells(name)
		self.assertTrue(any(b["for_user"] == user("Rahul") for b in bells))
		with as_user("Ravi"):
			grooming.undo(name)
		self.assertEqual(frappe.db.get_value(grooming.MARK, name, "docstatus"), 2)
		self.assertEqual(frappe.db.get_value(grooming.MARK, name, "removal_reason"), "Marked by mistake")

	def test_ac44_a_person_with_no_login_needs_the_told_tick(self):
		with as_user("Ravi"):
			with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
				grooming.mark(P["Aman"], "Not in uniform", told_in_person=0)


class TestManagerChanged(world.Case):
	def test_ac62_after_a_move_the_new_manager_lists_the_person_the_old_one_does_not(self):
		frappe.db.set_value("Employee", P["Aman"], "reports_to", P["Neha"])
		try:
			with as_user("Ravi"):
				self.assertNotIn(P["Aman"], set().union(*_ids(grooming.today())))
			with as_user("Neha"):
				self.assertIn(P["Aman"], set().union(*_ids(grooming.today())))
		finally:
			frappe.db.set_value("Employee", P["Aman"], "reports_to", P["Ravi"])


class TestFlatQueries(world.Case):
	"""The two calls ask the database the same number of questions for 13, 93 and 173 reports.

	Frappe's own permission look-ups (`tabDocShare`, `tabPermission Type`) come and go with what its
	cache holds: dev CI saw 2 more, then 1 fewer, and one run here saw `tabPermission Type` appear once
	in 30. They never depend on how many people report to the manager, so they are counted apart and
	held to a small ceiling. Everything else may differ by at most 2 between sizes. One query per
	person would add 80 and 160, so a tolerance of 2 cannot hide it."""

	def test_ac49_ops_r3_queries_do_not_grow_with_the_team(self):
		from unittest.mock import patch

		def count(fn):
			n, share = [0], [0]
			real = frappe.db.sql

			def wrap(*a, **k):
				if "tabDocShare" in str(a[0]) or "tabPermission Type" in str(a[0]):
					share[0] += 1
				else:
					n[0] += 1
				return real(*a, **k)
			with as_user("Ravi"), patch.object(frappe.db, "sql", wrap):
				fn()
			return n[0], share[0]

		def today():
			return grooming.today()

		def month():
			return ac.month(TODAY.year, TODAY.month, P["Rahul"])

		def measure():
			for f in (today, month, today, month):
				count(f)                  # warm: the caches fill on the first calls
			t, m = count(today), count(month)
			return (t[0], m[0]), max(t[1], m[1])

		extra = []

		def grow(first, last):
			for i in range(first, last):
				e = _employee("Flat%03d" % i, reports_to=P["Ravi"], base=0)
				if i % 2:
					_punch(e, TODAY)
				extra.append(e)

		try:
			small, share0 = measure()
			grow(0, 80)
			with as_user("Ravi"):
				grew = len(grooming.today()["rows"]) + len(grooming.today()["not_in"])
			mid, share1 = measure()
			grow(80, 160)
			big, share2 = measure()
			self.assertGreaterEqual(grew, 80)
			for got, label in ((mid, "+80"), (big, "+160")):
				for k, name in ((0, "today"), (1, "month")):
					self.assertLessEqual(abs(got[k] - small[k]), 2,
					                     "%s queries at 13 reports (%d) and at %s (%d)" % (name, small[k], label, got[k]))
			self.assertLessEqual(max(share0, share1, share2), 6, "permission look-ups stay a small fixed number")
			print("ac49 measured query counts (today, month), permission look-ups apart:", small, (share0, share1, share2))
		finally:
			frappe.db.delete("Employee Checkin", {"employee": ("in", extra)})
			frappe.db.set_value("Employee", {"name": ("in", extra)}, "reports_to", None)
