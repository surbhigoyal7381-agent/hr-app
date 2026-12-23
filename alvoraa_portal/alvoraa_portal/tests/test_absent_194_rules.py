"""Slice 194 (ALV-750), the counting rules of spec section 8, one fixture each (AC-11 to AC-29).

Every test names a person who would be on a list if its rule were missing. The site date is pinned to
Wed 16 Dec 2026 (see fixtures_194). The caller is always a manager whose people are the fixture.
"""

import datetime
from unittest import mock

import frappe
from frappe.tests.utils import FrappeTestCase

from alvoraa_portal.absent_without_leave import absent_without_leave
from alvoraa_portal.tests.fixtures_194 import D, Kit, day, pin_today

MIN_GROUP = ("alvoraa_portal.alvoraa_portal.doctype.alvoraa_leader_view_settings."
             "alvoraa_leader_view_settings.min_group_size")


class Rules194(FrappeTestCase):
	_slot = 0

	def setUp(self):
		frappe.set_user("Administrator")
		Rules194._slot += 1
		self.kit = Kit("Ru%d" % Rules194._slot)
		self.mgr_user = self.kit.user("mgr")
		self.mgr = self.kit.employee("Mgr", user=self.mgr_user)

	def tearDown(self):
		frappe.set_user("Administrator")

	def person(self, first, **kw):
		return self.kit.employee(first, reports_to=self.mgr, **kw)

	def call(self, today=None, **args):
		"""Both lists, a full page of each (the Home call shows only 3 rows)."""
		frappe.set_user(self.mgr_user)
		try:
			with pin_today() if today is None else mock.patch(
					"alvoraa_portal.absent_without_leave.today", return_value=today):
				if args:
					return absent_without_leave(**args)
				a, b = absent_without_leave(which="a"), absent_without_leave(which="b")
				return {"checked_up_to": a["checked_up_to"], "a": a["a"], "b": b["b"]}
		finally:
			frappe.set_user("Administrator")

	def ids(self, answer, which):
		return [r["employee"] for r in answer[which]["rows"]]

	def row(self, answer, which, emp):
		return next((r for r in answer[which]["rows"] if r["employee"] == emp), None)

	def seven_with_a_sunday(self, emp):
		"""Tue 8 to Sat 12 and Mon 14, Tue 15 Dec: 7 working days, the Sunday between has no row."""
		self.kit.absent(emp, [0, 1, 3, 4, 5, 6, 7])

	# AC-11
	def test_anil_run_with_a_sunday(self):
		anil = self.person("Anil")
		self.seven_with_a_sunday(anil)
		a = self.call()
		r = self.row(a, "a", anil)
		self.assertEqual((r["days"], r["first"], r["last"]), (7, "2026-12-08", "2026-12-15"))
		self.assertIsNone(self.row(a, "b", anil), "a person on A is never on B")
		self.assertEqual(a["checked_up_to"], "2026-12-15")

	# AC-12
	def test_own_holiday_list_neither_counts_nor_breaks(self):
		sun = self.person("Sun")
		mon = self.person("Mon", off=self.kit.monday)
		short = self.person("Short")
		self.kit.absent(sun, range(0, 8))     # Dec 8 to 15, the Sunday row too
		self.kit.absent(mon, range(0, 8))
		self.kit.absent(short, range(0, 7))   # Dec 9 to 15: 7 rows, one of them a Sunday
		a = self.call()
		self.assertEqual(self.row(a, "a", sun)["days"], 7, "the Sunday is skipped, not counted")
		self.assertEqual(self.row(a, "a", mon)["days"], 7, "Monday is HER off day: skipped, not counted")
		self.assertNotIn(short, self.ids(a, "a") + self.ids(a, "b"), "7 rows with an off day is 6 working days")

	# AC-13
	def test_any_punch_removes_the_day(self):
		kinds = {}
		for label, aside in (("plain", False), ("aside", True)):
			p = self.person(label)
			self.kit.absent(p, range(0, 8))
			self.kit.punch(p, "2026-12-11 09:10:00", aside=aside)
			kinds[label] = p
		a = self.call()
		for label, p in kinds.items():
			self.assertNotIn(p, self.ids(a, "a") + self.ids(a, "b"), label)
		# A punch at 00:30 on the 8th that belongs to the shift of the 7th breaks the 7th, not the 8th.
		night = self.person("Night")
		self.kit.absent(night, range(0, 9))   # Dec 7 to 15
		self.kit.punch(night, "2026-12-08 00:30:00", shift_start="2026-12-07 20:00:00")
		a = self.call()
		r = self.row(a, "a", night)
		self.assertEqual((r["days"], r["first"]), (7, "2026-12-08"))

	# AC-14
	def test_held_day_neither_counts_nor_breaks(self):
		held = self.person("Held")
		self.kit.absent(held, [0, 1, 3, 4, 6, 7, 8])      # 15 14 12 11 and 9 8 7 ...
		self.kit.mark(held, day(5), "Held")               # Thu 10 Dec
		six = self.person("Six")
		self.kit.absent(six, [0, 1, 3, 4, 6, 7])          # six counted days and a Held day
		self.kit.mark(six, day(5), "Held")
		a = self.call()
		self.assertEqual(self.row(a, "a", held)["days"], 7)
		self.assertNotIn(six, self.ids(a, "a") + self.ids(a, "b"), "Held is not added to the count")

	# AC-15
	def test_present_type_days_end_a_run(self):
		who = {}
		for status in ("Present", "On Leave", "Work From Home", "Half Day"):
			p = self.person(status.replace(" ", ""))
			self.kit.absent(p, [0, 1, 3, 5, 6, 7])
			for n in (40, 41, 42):   # earlier absences, so the person is a candidate even without the day
				self.kit.absent(p, [n])
			extra = {"half_day_status": "Present"} if status == "Half Day" else (
				{"leave_type": "Leave Without Pay"} if status == "On Leave" else {})
			self.kit.mark(p, day(4), status, **extra)
			who[status] = p
		a = self.call()
		for status, p in who.items():
			self.assertNotIn(p, self.ids(a, "a"), status)
			self.assertNotIn(p, self.ids(a, "b"), status)

	# AC-16
	def test_leave_application_statuses(self):
		cases = {"Open": (0, False), "Approved": (1, False), "Rejected": (0, True),
		         "Cancelled": (2, True), "Docstatus2": (2, True)}
		who = {}
		for label, (ds, listed) in cases.items():
			p = self.person(label)
			self.seven_with_a_sunday(p)
			status = "Approved" if label == "Docstatus2" else label
			self.kit.leave(p, day(4), day(4), status=status, docstatus=ds)
			who[label] = (p, listed)
		meena = self.person("Meena")
		self.seven_with_a_sunday(meena)
		self.kit.leave(meena, day(6), day(3), status="Approved", docstatus=1)
		a = self.call()
		for label, (p, listed) in who.items():
			self.assertEqual(p in self.ids(a, "a"), listed, label)
		self.assertNotIn(meena, self.ids(a, "a") + self.ids(a, "b"))

	# AC-17
	def test_open_fix_request_removes_the_day(self):
		who = {}
		for label in ("Open", "Declined", "Withdrawn"):
			p = self.person(label)
			self.seven_with_a_sunday(p)
			req = frappe.get_doc({"doctype": "Attendance Request", "employee": p, "company": self.kit.company,
			                      "from_date": day(4), "to_date": day(4), "reason": "Work From Home"})
			req.flags.ignore_validate = True
			req.flags.ignore_mandatory = True
			req.insert(ignore_permissions=True)
			if label != "Open":
				frappe.db.set_value("Attendance Request", req.name, "alvoraa_review_status", label)
			who[label] = p
		a = self.call()
		self.assertNotIn(who["Open"], self.ids(a, "a"))
		self.assertIn(who["Declined"], self.ids(a, "a"))
		self.assertIn(who["Withdrawn"], self.ids(a, "a"))

	# AC-18
	def test_doubtful_branch_day_is_skipped(self):
		branch = self.kit.branch("Shop")
		crowd = [self.person("Crowd%d" % i, branch=branch) for i in range(6)]
		loner = self.person("Loner")                                    # no branch: never judged doubtful
		for p in crowd + [loner]:
			self.seven_with_a_sunday(p)
		with mock.patch(MIN_GROUP, return_value=5):
			a = self.call()
		self.assertEqual(self.row(a, "a", loner)["days"], 7)
		for p in crowd:
			self.assertNotIn(p, self.ids(a, "a"), "Dec 11 is a day the whole branch was marked absent with no punch")
		self.assertEqual(frappe.db.count("Employee", {"branch": branch}), 6)

	# AC-19
	def test_before_joining_after_leaving(self):
		joiner, leaver = self.person("Joiner"), self.person("Leaver")
		self.kit.absent(joiner, range(0, 15))                            # Dec 1 to 15
		frappe.db.set_value("Employee", joiner, "date_of_joining", "2026-12-10")
		self.kit.absent(leaver, range(0, 7))                             # Dec 9 to 15
		frappe.db.set_value("Employee", leaver, "relieving_date", "2026-12-12")
		a = self.call()
		for p in (joiner, leaver):
			self.assertNotIn(p, self.ids(a, "a") + self.ids(a, "b"))

	# AC-20
	def test_today_excluded(self):
		p = self.person("Today")
		self.kit.absent(p, [0, 1, 3, 4, 5, 6])                           # six counted days
		self.kit.mark(p, D(2026, 12, 16))                                # today
		a = self.call()
		self.assertNotIn(p, self.ids(a, "a") + self.ids(a, "b"))
		self.assertEqual(a["checked_up_to"], "2026-12-15")

	# AC-21
	def test_came_back_leaves_a_keeps_b(self):
		p = self.person("Back")
		self.kit.absent(p, range(3, 16))                                 # Dec 1 to 12
		self.kit.mark(p, day(0), "Present")
		self.kit.mark(p, day(1), "Present")
		a = self.call()
		self.assertNotIn(p, self.ids(a, "a"))
		self.assertEqual(self.row(a, "b", p)["days"], 11)

	# AC-22
	def test_list_b_once_and_month_turn(self):
		b_only, on_a = self.person("Scattered"), self.person("Run")
		self.kit.mark(b_only, day(0), "Present")                         # back yesterday: not a run still going
		self.kit.absent(b_only, (1, 3, 4, 5, 6, 7, 8, 10))               # 8 counted days this month
		self.kit.absent(on_a, range(0, 11))
		a = self.call()
		self.assertEqual(self.row(a, "b", b_only)["days"], 8)
		self.assertIn(on_a, self.ids(a, "a"))
		self.assertNotIn(on_a, self.ids(a, "b"))
		# 1 December: B is empty, and A still holds a run that began in November.
		p = self.person("Nov")
		for d in (18, 19, 20, 21, 23, 24, 25, 26, 27, 28, 30):
			self.kit.mark(p, D(2026, 11, d))
		a = self.call(today="2026-12-01")
		self.assertEqual(a["b"]["rows"], [])
		self.assertEqual(self.row(a, "a", p)["days"], 11)

	# AC-23
	def test_seven_is_the_line(self):
		six, seven, split = self.person("Six"), self.person("Seven"), self.person("Split")
		self.kit.absent(six, [0, 1, 3, 4, 5, 6])
		self.kit.absent(seven, [0, 1, 3, 4, 5, 6, 7])
		self.kit.absent(split, [0, 1, 3, 4, 6, 7, 8])                    # 4 + a punched day + 3
		self.kit.punch(split, "2026-12-10 09:00:00")
		a = self.call()
		self.assertNotIn(six, self.ids(a, "a") + self.ids(a, "b"))
		self.assertIn(seven, self.ids(a, "a"))
		self.assertNotIn(split, self.ids(a, "a"))
		self.assertEqual(self.row(a, "b", split)["days"], 7)

	# AC-24
	def test_agency_staff_excluded(self):
		p = self.person("Agency")
		self.seven_with_a_sunday(p)
		self.assertIn(p, self.ids(self.call(), "a"))
		frappe.db.set_value("Employee", p, "employment_agency", "Some Agency")
		self.assertNotIn(p, self.ids(self.call(), "a"))
		# On a site with no such field the call still answers.
		real = frappe.get_meta("Employee").has_field
		with mock.patch.object(type(frappe.get_meta("Employee")), "has_field",
		                       lambda meta, f: False if f == "employment_agency" else real(f)):
			self.assertIn(p, self.ids(self.call(), "a"))

	# AC-25
	def test_no_row_breaks_the_run(self):
		missing, draft, cancelled = self.person("Missing"), self.person("Draft"), self.person("Cancelled")
		for p, hole in ((missing, 4), (draft, 4), (cancelled, 4)):
			self.kit.absent(p, [n for n in range(0, 14) if n not in (2, hole)])
		self.kit.mark(draft, day(4), submit=False)
		doc = self.kit.mark(cancelled, day(4))
		doc.cancel()
		a = self.call()
		for p in (missing, draft, cancelled):
			self.assertNotIn(p, self.ids(a, "a"))
			self.assertEqual(self.row(a, "b", p)["days"], 11, "the empty day is not counted")

	# AC-26
	def test_order_once_and_totals(self):
		eight, seven_b, seven_a = self.person("Zeight"), self.person("Sevenb"), self.person("Sevena")
		self.kit.absent(eight, [0, 1, 3, 4, 5, 6, 7, 8])
		self.kit.absent(seven_b, [0, 1, 3, 4, 5, 6, 7])
		self.kit.absent(seven_a, [0, 1, 3, 4, 5, 6, 7])
		a = self.call(which="a")
		self.assertEqual(a["a"]["total"], 3)
		got = [r["employee"] for r in a["a"]["rows"]]
		self.assertEqual(got[0], eight)
		self.assertEqual(sorted(got), sorted([eight, seven_a, seven_b]))
		names = [frappe.db.get_value("Employee", e, "employee_name") for e in got[1:]]
		self.assertEqual(names, sorted(names), "equal days: by name")
		self.assertNotIn("b", a, "one list was asked for")

	# AC-27
	def test_window_bounds_the_run(self):
		p = self.person("Long")
		d = D(2026, 10, 20)
		while d <= D(2026, 12, 1):
			if d.weekday() != 6:
				self.kit.mark(p, d)
			d += datetime.timedelta(days=1)
		a = self.call(today="2026-12-02")
		r = self.row(a, "a", p)
		self.assertEqual((r["days"], r["first"]), (26, "2026-11-02"), "only the days inside the window count")

	# AC-28
	def test_fix_shows_on_next_call(self):
		p = self.person("Fixed")
		self.seven_with_a_sunday(p)
		self.assertIn(p, self.ids(self.call(), "a"))
		att = frappe.get_doc("Attendance", {"employee": p, "attendance_date": day(4)})
		att.cancel()
		self.assertNotIn(p, self.ids(self.call(), "a"))

	# AC-29
	def test_function_is_read_only(self):
		p = self.person("Quiet")
		self.seven_with_a_sunday(p)
		seen = []
		real = frappe.db.sql

		def watch(query, *a, **k):
			seen.append(str(query).strip().split()[0].lower())
			return real(query, *a, **k)

		with mock.patch.object(frappe.db, "sql", watch):
			self.assertIn(p, self.ids(self.call(), "a"))
		self.assertTrue(seen)
		self.assertEqual(set(seen), {"select"}, "nothing but reads reached the database")
