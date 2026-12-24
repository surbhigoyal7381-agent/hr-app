"""Reviewing your own attendance, and asking HR to fix a day that is wrong.

The engine underneath is Frappe HR's Attendance Request, which already creates
and overwrites Attendance rows on approval. Nothing here re-implements that. What
is tested is the part we own: that the reasons on offer can actually be saved,
that a person only ever sees and disputes their OWN days, and that the state
reported back to them is the true one.
"""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate

from unittest import mock

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import punch_fix
from alvoraa_portal.tests.utils import ensure_gender, today_is

SHIFT = "AC Test Shift"          # 09:00-18:00, nine hours


HOLIDAYS = "AC Test Holidays"


def setUpModule():
	"""The reasons and the review fields have to be on the site before any of
	this can pass.

	They arrive through after_install and after_migrate in production. A test
	run should not depend on which of those a particular site happened to go
	through - CI builds its site with `bench install-app` and nothing else, and
	before this line existed the whole file failed on "Unknown column
	alvoraa_review_status". Both calls run by themselves and cost nothing when
	the fields are already there.
	"""
	ac.after_migrate()
	frappe.clear_cache(doctype=ac.REQUEST)


def _company():
	return frappe.db.get_value("Company", {}, "name")


def _holiday_list(company):
	"""Attendance Request asks whether each day is a holiday before it marks it.

	Without one, Frappe HR throws "No Holiday List was found for Employee", so
	a test employee needs the same setup a real one does. In v16 that is a
	**Holiday List Assignment** - the `holiday_list` field on Employee is no
	longer what gets read, which is why setting it alone changed nothing.
	"""
	if not frappe.db.exists("Holiday List", HOLIDAYS):
		frappe.get_doc({
			"doctype": "Holiday List", "holiday_list_name": HOLIDAYS,
			"from_date": add_days(nowdate(), -2000), "to_date": add_days(nowdate(), 400),
			"holidays": [{"holiday_date": nowdate(), "description": "A day off"}],
		}).insert(ignore_permissions=True)

	# One assignment for the whole company covers every test employee, so this
	# does not have to be repeated per person.
	if not frappe.db.exists("Holiday List Assignment",
	                        {"assigned_to": company, "holiday_list": HOLIDAYS,
	                         "docstatus": 1}):
		# From the list's own start date, never a date worked out from today: the
		# list is made once per site, and a test that pins the clock earlier
		# (test_held_day_085 runs on the 20th of last month) would otherwise ask
		# for a start before the list begins - "Assignment start date cannot be
		# outside holiday list dates" - whenever a real-clock test made the list.
		frappe.get_doc({
			"doctype": "Holiday List Assignment", "holiday_list": HOLIDAYS,
			"applicable_for": "Company", "assigned_to": company,
			"from_date": frappe.db.get_value("Holiday List", HOLIDAYS, "from_date"),
		}).insert(ignore_permissions=True).submit()
	return HOLIDAYS


class ANewShiftsWindow(FrappeTestCase):
	"""ALV-211: every new shift accepts punches 4 hours either side (the ALV-337
	standard, approved 13 Nov 2026), unless somebody typed a different figure."""

	def make(self, name, **values):
		if frappe.db.exists("Shift Type", name):
			frappe.delete_doc("Shift Type", name, force=True)
		return frappe.get_doc(dict(doctype="Shift Type", name=name,
		                           start_time="09:00:00", end_time="18:00:00",
		                           **values)).insert(ignore_permissions=True)

	def test_frappes_default_becomes_four_hours(self):
		s = self.make("AC Window Default")
		self.assertEqual(s.begin_check_in_before_shift_start_time, 240)
		self.assertEqual(s.allow_check_out_after_shift_end_time, 240)

	def test_a_typed_figure_is_kept(self):
		s = self.make("AC Window Typed", begin_check_in_before_shift_start_time=90,
		              allow_check_out_after_shift_end_time=240)
		self.assertEqual(s.begin_check_in_before_shift_start_time, 90)
		self.assertEqual(s.allow_check_out_after_shift_end_time, 240)

	def test_it_is_wired_to_insert_only(self):
		"""An existing shift someone later set to 60 is theirs to keep."""
		s = self.make("AC Window Saved")
		s.allow_check_out_after_shift_end_time = 60
		s.save(ignore_permissions=True)
		self.assertEqual(s.allow_check_out_after_shift_end_time, 60)


class TheReasonsWeOffer(FrappeTestCase):
	def test_every_reason_the_portal_offers_can_be_saved(self):
		"""The bug this slice starts from.

		The portal's dropdown was hardcoded and had drifted from the field, so
		four of its six reasons threw on save. The list must come FROM the field,
		which is the only version of it that cannot drift.
		"""
		allowed = set(frappe.get_meta(ac.REQUEST)
		              .get_field("reason").options.split("\n"))
		for r in ac.reasons():
			self.assertIn(r["value"], allowed,
			              "the portal offers %r, which the field will refuse" % r["value"])

	def test_forgetting_to_punch_is_one_of_them(self):
		"""The case that prompted this work. If it is not on the list, the
		employee picks something untrue instead."""
		values = " ".join(r["value"] for r in ac.reasons()).lower()
		self.assertIn("punch", values)

	def test_a_reason_carries_the_status_it_will_produce(self):
		"""A person is agreeing to what the day will become, so it has to be on
		screen before they agree to it - not a surprise after HR approves."""
		for r in ac.reasons():
			self.assertIn(r["becomes"], ("Present", "Work From Home", "Half Day"))

	def test_widening_the_list_keeps_what_was_already_there(self):
		"""An organisation may have added reasons of their own. Replacing the
		list would invalidate every request that used one."""
		before = set(frappe.get_meta(ac.REQUEST).get_field("reason").options.split("\n"))
		ac.install_reasons()
		frappe.clear_cache(doctype=ac.REQUEST)
		after = set(frappe.get_meta(ac.REQUEST).get_field("reason").options.split("\n"))
		self.assertTrue(before <= after)

	def test_frappe_hrs_own_two_reasons_keep_their_exact_spelling(self):
		"""The controller reads `reason == "Work From Home"` to decide the
		status. Renaming it would silently mark those days Present."""
		values = {r["value"] for r in ac.reasons()}
		self.assertIn("Work From Home", values)
		self.assertIn("On Duty", values)


class TheFieldsReachEverySite(FrappeTestCase):
	"""How the columns get onto a site, which CI caught us getting wrong.

	The hook was wired to after_migrate only. A site is BUILT with
	`bench install-app`, which never runs a migrate, so a brand new tenant had
	no review columns and every correction died on "Unknown column
	alvoraa_review_status". Not a CI quirk - CI just happened to be the first
	fresh site anyone made.
	"""

	def test_it_is_wired_to_a_fresh_install_not_only_to_migrate(self):
		want = "alvoraa_portal.attendance_correction.after_migrate"
		self.assertIn(want, frappe.get_hooks("after_install", app_name="alvoraa_portal") or [],
		              "a fresh tenant would have no review columns")
		self.assertIn(want, frappe.get_hooks("after_migrate", app_name="alvoraa_portal") or [],
		              "an existing tenant would never receive them")

	def test_the_columns_actually_exist(self):
		"""The field being on the meta is not the same as the column being in
		the table, and it is the column that the write hits."""
		ac.after_migrate()
		columns = frappe.db.get_table_columns(ac.REQUEST)
		for field in ("alvoraa_review_status", "alvoraa_review_note",
		              "alvoraa_reviewed_by", "alvoraa_reviewed_on"):
			self.assertIn(field, columns)

	def test_running_it_twice_changes_nothing(self):
		"""It runs on every migrate for the life of the product."""
		ac.after_migrate()
		before = frappe.get_meta(ac.REQUEST).get_field("reason").options
		ac.after_migrate()
		frappe.clear_cache(doctype=ac.REQUEST)
		self.assertEqual(before, frappe.get_meta(ac.REQUEST).get_field("reason").options)

	def test_it_declines_quietly_when_frappe_hr_is_not_there_yet(self):
		"""Install order is not ours to choose. Failing here would fail the
		whole app install rather than wait for the next migrate."""
		real = frappe.db.exists
		frappe.db.exists = lambda dt, name=None, *a, **k: (
			None if (dt == "DocType" and name == ac.REQUEST) else real(dt, name, *a, **k))
		try:
			self.assertFalse(ac.after_migrate())
		finally:
			frappe.db.exists = real


class CorrectionCase(FrappeTestCase):
	# Same reason as the analytics tests: Frappe rolls a test back but does not
	# roll back the naming counter, so two tests can be handed the same employee
	# id. A window each keeps one test's attendance out of the next one's month.
	_slot = 0

	def setUp(self):
		# ALV-789: these tests are about other rules. A one-day request with no time on a no-scan Absent day is now
		# refused at filing for everyone, so they file as a request that predates that: only the filing check is off.
		real = punch_fix.refuse_no_time_on_no_punch_day
		patcher = mock.patch.object(punch_fix, "refuse_no_time_on_no_punch_day",
		                            lambda d, at: None if at == "filing" else real(d, at))
		patcher.start()
		self.addCleanup(patcher.stop)
		self.company = _company()
		# Slice 103: proof is on by default; these tests are about other rules.
		frappe.db.set_value("Company", self.company, {"alvoraa_require_proof_fix": 0,
		                    "alvoraa_require_proof_held": 0}, update_modified=False)
		self.caller = frappe.session.user
		frappe.set_user("Administrator")
		CorrectionCase._slot += 1
		self.offset = 400 + CorrectionCase._slot * 40
		if not frappe.db.exists("Shift Type", SHIFT):
			frappe.get_doc({"doctype": "Shift Type", "name": SHIFT,
			                "start_time": "09:00:00", "end_time": "18:00:00"}
			               ).insert(ignore_permissions=True)
		self.holidays = _holiday_list(self.company)

	def tearDown(self):
		frappe.set_user(self.caller)

	def d(self, i=0):
		"""A day inside this test's own window."""
		return add_days(nowdate(), -(self.offset + i))

	def ym(self, i=0):
		day = frappe.utils.getdate(self.d(i))
		return day.year, day.month

	def recent(self):
		"""The newest day that is not a day off, so inside the filing window.

		Picked, not assumed. Frappe HR refuses an Attendance Request that
		covers only holidays, and the shared list has a day off on the day it
		was built - so "yesterday" is not always a day a request can exist for.
		The newest non-holiday day is inside any window of one working day or
		more, which is every setting but the tightest.
		"""
		off = {str(frappe.utils.getdate(d)) for d in frappe.get_all(
			"Holiday",
			filters={"parent": self.holidays, "parenttype": "Holiday List",
			         "holiday_date": ["between", [add_days(nowdate(), -12), nowdate()]]},
			pluck="holiday_date")}
		for i in range(12):
			day = add_days(nowdate(), -i)
			if str(frappe.utils.getdate(day)) not in off:
				return day
		return nowdate()

	def person(self, first, roles=()):
		email = "%s.ac@example.com" % first.lower()
		if not frappe.db.exists("User", email):
			u = frappe.get_doc({"doctype": "User", "email": email, "first_name": first,
			                    "send_welcome_email": 0}).insert(ignore_permissions=True)
			for r in roles:
				u.add_roles(r)
		e = frappe.get_doc({
			"doctype": "Employee", "first_name": first, "company": self.company,
			"date_of_birth": "1970-01-01", "date_of_joining": "2000-01-01",
			"gender": ensure_gender(),
			"status": "Active", "default_shift": SHIFT, "user_id": email,
			"holiday_list": self.holidays,
		}).insert(ignore_permissions=True)
		# The person's OWN assignment, so the days these tests add to
		# `self.holidays` are the ones Frappe HR reads. Without it the company's
		# assignment decides, and a site that holds a second, newer assignment
		# for the first company (ALV-512: "ALV085 Slip Holidays") sends the count
		# to a list the test never touched.
		frappe.get_doc({
			"doctype": "Holiday List Assignment", "holiday_list": self.holidays,
			"applicable_for": "Employee", "assigned_to": e.name,
			"from_date": add_days(nowdate(), -2000),
		}).insert(ignore_permissions=True).submit()
		# Frappe HR matches the day's existing Attendance row BY SHIFT when it
		# applies a correction. With no Shift Assignment the request carries no
		# shift, the match misses, and it tries to insert a second row for the
		# same day - DuplicateAttendanceError. Real employees have one.
		frappe.get_doc({
			"doctype": "Shift Assignment", "employee": e.name, "shift_type": SHIFT,
			# Covers THIS test's own window. A fixed -2000 was fine until
			# enough classes existed to push `offset` past it, and then the
			# day fell outside the assignment, the request carried no shift,
			# the match missed and a SECOND attendance row was inserted -
			# surfacing as DuplicateAttendanceError on an unrelated test.
			"company": self.company,
			"start_date": add_days(nowdate(), -(self.offset + 200)),
			"end_date": add_days(nowdate(), 400),
		}).insert(ignore_permissions=True).submit()
		return e.name, email

	def day(self, employee, date, hours, status="Present", in_time=None, out_time=None):
		a = frappe.get_doc({
			"doctype": "Attendance", "employee": employee, "attendance_date": date,
			"status": status, "working_hours": hours, "shift": SHIFT,
			"in_time": in_time, "out_time": out_time,
			"company": self.company}).insert(ignore_permissions=True)
		a.submit()
		return a.name

	def punch(self, employee, when, log_type, attendance=None, where=None):
		# The attendance link is set AFTER the insert. Employee Checkin refuses
		# a time on a row that already carries one ("please cancel the
		# attendance before modifying time"), and the real auto-attendance job
		# writes them in this order for the same reason.
		# Coordinates supplied so these tests do not depend on whether the site
		# happens to have geolocation tracking on. They are about punches, not
		# about where somebody was, and a global setting should not decide
		# whether they can run.
		c = frappe.get_doc({
			"doctype": "Employee Checkin", "employee": employee, "time": when,
			"log_type": log_type, "device_id": where,
			"latitude": 28.6519, "longitude": 77.1906,
			"skip_auto_attendance": 1}).insert(ignore_permissions=True)
		if attendance:
			frappe.db.set_value("Employee Checkin", c.name, "attendance", attendance,
			                    update_modified=False)
		return c.name

	def my_day(self, email, i):
		y, m = self.ym(i)
		return [d for d in ac.month(y, m)["days"] if d["date"] == self.d(i)][0]


class TheMonthYouSee(CorrectionCase):
	def test_it_is_your_own_month_and_nobody_elses(self):
		"""The whole screen is one person's personal data. The endpoint is
		whitelisted, so the employee it is about can never come from the caller."""
		mine, my_email = self.person("ACMine")
		theirs, _e = self.person("ACTheirs")
		self.day(mine, self.d(3), 9.0)
		self.day(theirs, self.d(3), 9.0)

		frappe.set_user(my_email)
		y, m = self.ym(3)
		out = ac.month(y, m)
		self.assertEqual(out["employee"], mine)
		self.assertEqual(len([d for d in out["days"] if d["attendance"]]), 1)

	def test_a_day_says_what_is_actually_wrong_with_it(self):
		"""A red mark you cannot explain is not reviewable. The old calendar
		fetched these fields and drew none of them."""
		p, email = self.person("ACDetail")
		self.day(p, self.d(3), 6.5)
		frappe.set_user(email)
		day = self.my_day(email, 3)
		self.assertEqual(day["status"], "Present")
		self.assertEqual(day["expected_hours"], 9.0)
		self.assertEqual(day["hours"], 6.5)
		self.assertGreater(day["short_by"], 0)

	def test_a_weekend_is_not_an_absence(self):
		"""Every day with no record is not a missing day. Marking them absent
		would put a red mark on every weekend and on today before you leave."""
		p, email = self.person("ACQuiet")
		frappe.set_user(email)
		y, m = self.ym()
		out = ac.month(y, m)
		self.assertEqual(out["totals"]["absent"], 0)
		self.assertTrue(all(d["state"] != "absent" for d in out["days"]))

	def test_a_day_with_no_shift_is_not_short(self):
		"""There is nothing to be short of, so a shortfall would be invented."""
		p, email = self.person("ACNoShift")
		frappe.db.set_value("Employee", p, "default_shift", None)
		a = frappe.get_doc({"doctype": "Attendance", "employee": p,
		                    "attendance_date": self.d(3), "status": "Present",
		                    "working_hours": 2.0, "company": self.company}
		                   ).insert(ignore_permissions=True)
		a.submit()
		frappe.set_user(email)
		self.assertEqual(self.my_day(email, 3)["short_by"], 0.0)

	def test_somebody_with_no_employee_record_is_told_so(self):
		email = "acnobody@example.com"
		if not frappe.db.exists("User", email):
			frappe.get_doc({"doctype": "User", "email": email, "first_name": "ACNo",
			                "send_welcome_email": 0}).insert(ignore_permissions=True)
		frappe.set_user(email)
		with self.assertRaises(frappe.PermissionError):
			ac.month()

	def test_a_month_that_is_not_a_month_is_refused(self):
		p, email = self.person("ACBadMonth")
		frappe.set_user(email)
		with self.assertRaises(frappe.ValidationError):
			ac.month(2026, 13)


class TheShapeOfADay(CorrectionCase):
	"""The part taken from what competitors do well: a strip of the day rather
	than one total. A missing second punch is invisible in a total and obvious
	in a strip, and it is the commonest reason a correction is needed."""

	def test_the_punches_come_back_in_order(self):
		p, email = self.person("ACPunches")
		att = self.day(p, self.d(3), 7.5)
		self.punch(p, self.d(3) + " 13:50:00", "IN", att, "Gate 2")
		self.punch(p, self.d(3) + " 09:32:00", "IN", att, "Gate 1")
		self.punch(p, self.d(3) + " 13:04:00", "OUT", att, "Gate 1")
		frappe.set_user(email)
		marks = self.my_day(email, 3)["punches"]
		self.assertEqual([m["at"] for m in marks], ["09:32", "13:04", "13:50"])
		self.assertEqual(marks[0]["where"], "Gate 1")

	def test_an_odd_number_of_punches_is_called_out(self):
		"""Two INs and one OUT means one never registered."""
		p, email = self.person("ACOdd")
		att = self.day(p, self.d(3), 4.0)
		self.punch(p, self.d(3) + " 09:00:00", "IN", att)
		self.punch(p, self.d(3) + " 13:00:00", "OUT", att)
		self.punch(p, self.d(3) + " 13:45:00", "IN", att)
		frappe.set_user(email)
		self.assertTrue(self.my_day(email, 3)["missing_punch"])

	def test_a_clean_pair_is_not_called_out(self):
		"""Crying wolf on a normal day is how a flag stops being read."""
		p, email = self.person("ACEven")
		att = self.day(p, self.d(3), 9.0)
		self.punch(p, self.d(3) + " 09:00:00", "IN", att)
		self.punch(p, self.d(3) + " 18:00:00", "OUT", att)
		frappe.set_user(email)
		self.assertFalse(self.my_day(email, 3)["missing_punch"])

	def test_alv210_unlabelled_punches_read_in_then_out_by_order(self):
		"""DTC's machines send no In/Out. HR-EMP-00171, 14 Oct: "Out 11:19,
		Out 21:33, Missing punch" on a clean day."""
		p, email = self.person("ACNoLabel")
		att = self.day(p, self.d(3), 10.2)
		self.punch(p, self.d(3) + " 21:33:00", None, att, "M2")
		self.punch(p, self.d(3) + " 11:19:00", None, att, "M1")
		frappe.set_user(email)
		day = self.my_day(email, 3)
		self.assertEqual([m["log_type"] for m in day["punches"]], ["IN", "OUT"])
		self.assertFalse(day["missing_punch"])

	def test_alv210_an_odd_count_of_unlabelled_punches_is_a_missing_punch(self):
		p, email = self.person("ACNoLabelOdd")
		att = self.day(p, self.d(3), 4.0)
		for t in ("09:00:00", "13:00:00", "13:45:00"):
			self.punch(p, self.d(3) + " " + t, None, att)
		frappe.set_user(email)
		self.assertTrue(self.my_day(email, 3)["missing_punch"])

	def test_alv210_a_day_mixing_labels_is_read_by_order(self):
		"""Two OUTs, one labelled and one not, are still in then out."""
		p, email = self.person("ACMixed")
		att = self.day(p, self.d(3), 9.0)
		self.punch(p, self.d(3) + " 09:00:00", "OUT", att)
		self.punch(p, self.d(3) + " 18:00:00", None, att)
		frappe.set_user(email)
		day = self.my_day(email, 3)
		self.assertEqual([m["log_type"] for m in day["punches"]], ["IN", "OUT"])
		self.assertFalse(day["missing_punch"])

	def test_alv315_a_duplicate_stops_a_complete_day_being_flagged(self):
		"""ALV-315, the 724-day case, and the commonest one.

		A clean in-and-out day plus one double-read is three stored punches.
		Three is odd, so the screen said a punch was missing and HR was asked
		to confirm a leaving time that is already recorded. At DTC 724 days of
		October's 1,315 flagged days - 55% - were this, so more than half the
		worklist was noise.
		"""
		p, email = self.person("ACDupPhantom")
		att = self.day(p, self.d(3), 9.0)
		self.punch(p, self.d(3) + " 09:00:00", None, att, "M1")
		self.punch(p, self.d(3) + " 09:00:05", None, att, "M1")   # the double read
		self.punch(p, self.d(3) + " 18:00:00", None, att, "M1")
		frappe.set_user(email)
		day = self.my_day(email, 3)
		self.assertEqual([m["at"] for m in day["punches"]], ["09:00", "18:00"])
		self.assertEqual([m["log_type"] for m in day["punches"]], ["IN", "OUT"])
		self.assertFalse(day["missing_punch"],
		                 "a double-read made a complete day look unfinished")

	def test_alv315_a_duplicate_no_longer_hides_a_real_missing_punch(self):
		"""ALV-315, the 88-day case, and the worse direction.

		Somebody arrived and never punched out. The reader double-read the
		arrival, so two punches were stored, two is even, and the screen said
		the day was complete. Nothing flagged it and nobody was asked. Silent.
		"""
		p, email = self.person("ACDupHidden")
		att = self.day(p, self.d(3), 0.0)
		self.punch(p, self.d(3) + " 09:00:00", None, att, "M1")
		self.punch(p, self.d(3) + " 09:00:05", None, att, "M1")
		frappe.set_user(email)
		day = self.my_day(email, 3)
		self.assertEqual([m["at"] for m in day["punches"]], ["09:00"])
		self.assertEqual([m["log_type"] for m in day["punches"]], ["IN"])
		self.assertTrue(day["missing_punch"],
		                "a double-read hid a day with no check-out at all")

	def test_alv315_punches_far_enough_apart_are_two_punches(self):
		"""The guard on the guard. Collapsing a real pair would erase somebody's
		working day, which is far worse than the bug being fixed, so the window
		has to be narrow enough that an ordinary day is untouched."""
		p, email = self.person("ACDupRealPair")
		att = self.day(p, self.d(3), 9.0)
		self.punch(p, self.d(3) + " 09:00:00", None, att)
		self.punch(p, self.d(3) + " 18:00:00", None, att)
		frappe.set_user(email)
		day = self.my_day(email, 3)
		self.assertEqual([m["at"] for m in day["punches"]], ["09:00", "18:00"])
		self.assertFalse(day["missing_punch"])

	def test_alv315_a_gap_wider_than_the_window_is_kept(self):
		"""Three minutes apart is not a double-read. The window is two minutes,
		and a punch just outside it must survive - otherwise the rule is doing
		more than it was asked to."""
		p, email = self.person("ACDupJustOutside")
		att = self.day(p, self.d(3), 8.5)
		self.punch(p, self.d(3) + " 09:00:00", None, att)
		self.punch(p, self.d(3) + " 09:03:00", None, att)
		frappe.set_user(email)
		self.assertEqual([m["at"] for m in self.my_day(email, 3)["punches"]],
		                 ["09:00", "09:03"])

	def test_alv315_a_night_shift_across_midnight_is_not_collapsed(self):
		"""The date matters, not only the clock.

		A night shift's punches sit on two calendar days and belong to one
		attendance. Read on the clock alone, 22:00 and the next morning's 06:00
		are 'minus sixteen hours' apart, which is inside any window - so a
		whole night's work would collapse to a single punch and then be held as
		a day with no check-out. Measuring the date too is what stops that.
		"""
		p, email = self.person("ACDupNight")
		att = self.day(p, self.d(3), 8.0)
		self.punch(p, self.d(3) + " 22:00:00", None, att, "M1")
		self.punch(p, add_days(self.d(3), 1) + " 06:00:00", None, att, "M1")
		frappe.set_user(email)
		day = self.my_day(email, 3)
		self.assertEqual([m["at"] for m in day["punches"]], ["22:00", "06:00"])
		self.assertFalse(day["missing_punch"])

	def test_alv210_a_punch_hr_typed_in_says_so(self):
		"""HR's punch carries the person's own badge number ("830") as its
		device, or was filed by an HR login. Either reads "added by HR"; a
		machine's punch keeps its device."""
		p, email = self.person("ACByHand")
		frappe.db.set_value("Employee", p, "attendance_device_id", "830")
		att = self.day(p, self.d(3), 9.0)
		self.punch(p, self.d(3) + " 09:00:00", "IN", att, "DTCCHD34F1")
		self.punch(p, self.d(3) + " 13:00:00", "OUT", att, "830")
		late = self.punch(p, self.d(3) + " 18:00:00", "IN", att, "Gate 9")
		frappe.db.set_value("Employee Checkin", late, "owner",
		                    "somebody.in.hr@example.com", update_modified=False)
		frappe.set_user(email)
		where = [m["where"] for m in self.my_day(email, 3)["punches"]]
		self.assertEqual(where, ["DTCCHD34F1", "added by HR", "added by HR"])

	def test_an_in_with_no_out_is_called_out_even_with_no_punch_rows(self):
		"""Not every tenant runs Employee Checkin. The attendance row alone
		still shows the commonest case, so the screen must not need punches."""
		p, email = self.person("ACNoDevice")
		self.day(p, self.d(3), 3.0, in_time=self.d(3) + " 09:00:00")
		frappe.set_user(email)
		day = self.my_day(email, 3)
		self.assertEqual(day["punches"], [])
		self.assertTrue(day["missing_punch"])

	def test_late_is_measured_not_just_flagged(self):
		"""Frappe's late_entry is a yes/no. "Late" without "by how much" is the
		kind of number that starts an unfair conversation."""
		p, email = self.person("ACLate")
		self.day(p, self.d(3), 8.0, in_time=self.d(3) + " 09:47:00")
		frappe.set_user(email)
		day = self.my_day(email, 3)
		self.assertEqual(day["late_by_mins"], 47)
		self.assertEqual(day["shift_starts"], "09:00")
		self.assertEqual(day["shift_ends"], "18:00")

	def test_arriving_on_time_is_zero_not_a_small_negative(self):
		p, email = self.person("ACOnTime")
		self.day(p, self.d(3), 9.0, in_time=self.d(3) + " 08:52:00")
		frappe.set_user(email)
		self.assertEqual(self.my_day(email, 3)["late_by_mins"], 0)

	def test_the_month_counts_what_the_list_leads_with(self):
		p, email = self.person("ACTotals")
		self.day(p, self.d(3), 6.0, in_time=self.d(3) + " 09:30:00")
		frappe.set_user(email)
		y, m = self.ym(3)
		totals = ac.month(y, m)["totals"]
		self.assertEqual(totals["late_days"], 1)
		self.assertEqual(totals["short_days"], 1)
		self.assertEqual(totals["hours_worked"], 6.0)


class TheSpanTheHoursWereMeasuredOver(FrappeTestCase):
	"""ALV-251. A shift set to "First Check-in and Last Check-out" does not
	pair anything - Frappe takes one span and measures it. The strip paired
	regardless, so at DTC on 27 Oct 2026 three punches (09:53, 09:53, 18:21)
	drew two slivers beside a correct 8.47-hour day.

	These are on the helper itself rather than through a site, because the
	whole rule is in it and a pure function can be asked every combination
	Frappe offers without building six Shift Types.
	"""

	FIRST_LAST = {"working_hours_calculation_based_on": "First Check-in and Last Check-out",
	              "determine_check_in_and_check_out":
	                  "Alternating entries as IN and OUT during the same shift"}
	EACH_PAIR = {"working_hours_calculation_based_on": "Every Valid Check-in and Check-out",
	             "determine_check_in_and_check_out":
	                 "Alternating entries as IN and OUT during the same shift"}
	BY_LABEL = {"working_hours_calculation_based_on": "First Check-in and Last Check-out",
	            "determine_check_in_and_check_out":
	                "Strictly based on Log Type in Employee Checkin"}

	def marks(self, *pairs):
		return [{"log_type": t, "at": a} for t, a in pairs]

	def test_the_dtc_day_spans_the_first_punch_to_the_last(self):
		marks = self.marks(("IN", "09:53"), ("OUT", "09:53"), ("IN", "18:21"))
		self.assertEqual(ac._worked_span(marks, self.FIRST_LAST), ["09:53", "18:21"])

	def test_a_shift_that_pairs_every_punch_is_left_alone(self):
		"""Pairing is right there, and this fix must not take it away."""
		marks = self.marks(("IN", "09:53"), ("OUT", "09:53"), ("IN", "18:21"))
		self.assertIsNone(ac._worked_span(marks, self.EACH_PAIR))

	def test_by_label_it_is_the_first_in_and_the_last_out(self):
		"""Not the first and last punch: a day can open with a stray Out, and
		Frappe looks for the labels. Here 08:50 is an Out and is skipped."""
		marks = self.marks(("OUT", "08:50"), ("IN", "09:10"),
		                   ("OUT", "13:00"), ("IN", "14:00"), ("OUT", "18:30"))
		self.assertEqual(ac._worked_span(marks, self.BY_LABEL), ["09:10", "18:30"])

	def test_by_label_with_no_out_at_all_falls_back_to_pairing(self):
		marks = self.marks(("IN", "09:10"), ("IN", "14:00"))
		self.assertIsNone(ac._worked_span(marks, self.BY_LABEL))

	def test_a_single_punch_falls_back_to_pairing(self):
		"""One punch means we do not know when they left, and the page draws
		that as an unfinished block. A zero-width mark would say less."""
		self.assertIsNone(ac._worked_span(self.marks(("IN", "09:00")), self.FIRST_LAST))

	def test_no_punches_and_no_shift_are_both_quiet(self):
		self.assertIsNone(ac._worked_span([], self.FIRST_LAST))
		self.assertIsNone(ac._worked_span(self.marks(("IN", "09:00"),
		                                             ("OUT", "18:00")), None))

	def test_a_shift_with_neither_setting_filled_in_keeps_pairing(self):
		"""Frappe computes zero hours for such a shift, so there is no span to
		agree with. Pairing is the behaviour that was there before."""
		marks = self.marks(("IN", "09:00"), ("OUT", "18:00"))
		self.assertIsNone(ac._worked_span(marks, {}))


class TheSpanReachesTheDay(CorrectionCase):
	"""The same rule, this time through a real site, so the wiring is proved
	and not only the arithmetic."""

	def test_the_day_carries_the_span_its_hours_were_measured_over(self):
		frappe.db.set_value("Shift Type", SHIFT, {
			"working_hours_calculation_based_on": "First Check-in and Last Check-out",
			"determine_check_in_and_check_out":
				"Alternating entries as IN and OUT during the same shift"})
		p, email = self.person("ACSpan")
		att = self.day(p, self.d(3), 8.47)
		for t in ("09:53:00", "09:53:30", "18:21:00"):
			self.punch(p, self.d(3) + " " + t, None, att, "GRCDARIA1")
		frappe.set_user(email)
		day = self.my_day(email, 3)
		self.assertEqual(day["worked_span"], ["09:53", "18:21"])

	def test_a_shift_that_pairs_sends_no_span(self):
		frappe.db.set_value("Shift Type", SHIFT, {
			"working_hours_calculation_based_on": "Every Valid Check-in and Check-out",
			"determine_check_in_and_check_out":
				"Alternating entries as IN and OUT during the same shift"})
		p, email = self.person("ACNoSpan")
		att = self.day(p, self.d(3), 8.47)
		for t in ("09:53:00", "09:53:30", "18:21:00"):
			self.punch(p, self.d(3) + " " + t, None, att)
		frappe.set_user(email)
		self.assertIsNone(self.my_day(email, 3)["worked_span"])

	def test_a_day_with_no_record_still_answers(self):
		"""Every key on the day is read by the page unconditionally, so a day
		that returns early must carry this one too."""
		p, email = self.person("ACSpanEmpty")
		frappe.set_user(email)
		self.assertIsNone(self.my_day(email, 5)["worked_span"])


class RaisingOne(CorrectionCase):
	def test_a_request_with_a_reason_that_needs_no_time_goes_through(self):
		"""Raising a request on an Absent day, end to end, with On Duty (ALV-770: a missed-punch
		reason with no time is refused on a no-punch day, see test_no_time_request_alv770.py)."""
		p, email = self.person("ACPunch")
		self.day(p, self.d(3), 0.0, status="Absent")
		frappe.set_user(email)
		# ALV-770: a no-time missed-punch reason on a no-punch day is refused now, so this test uses On Duty, which needs no time.
		out = ac.raise_correction(self.d(3), reason="On Duty",
		                          explanation="Badge would not read.")
		self.assertEqual(out["state"], "waiting")
		self.assertEqual(out["says"], "Waiting for HR")

	def test_a_reason_the_field_would_refuse_is_refused_here_first(self):
		"""With a clear message, rather than Frappe's "should be one of"."""
		p, email = self.person("ACBadReason")
		frappe.set_user(email)
		with self.assertRaises(frappe.ValidationError):
			ac.raise_correction(self.d(3), reason="Because I Say So")

	def test_other_has_to_be_explained(self):
		"""An unexplained "Other" gives HR nothing to decide on, so it would
		bounce back anyway - better to say so while the person is still typing."""
		p, email = self.person("ACOther")
		frappe.set_user(email)
		with self.assertRaises(frappe.ValidationError):
			ac.raise_correction(self.d(3), reason="Other", explanation="   ")

	def test_you_cannot_raise_one_for_tomorrow(self):
		p, email = self.person("ACFuture")
		frappe.set_user(email)
		with self.assertRaises(frappe.ValidationError):
			ac.raise_correction(add_days(nowdate(), 3), reason="On Duty")

	def test_it_is_raised_against_you_whatever_is_sent(self):
		"""The endpoint takes no employee argument at all. This pins that down,
		because adding one later would let anybody rewrite anybody's attendance."""
		p, email = self.person("ACSelfOnly")
		frappe.set_user(email)
		out = ac.raise_correction(self.d(3), reason="On Duty")
		self.assertEqual(frappe.db.get_value(ac.REQUEST, out["name"], "employee"), p)

	def test_the_day_shows_the_request_raised_against_it(self):
		"""So nobody raises the same day twice, and so they can see where the
		first one got to without leaving the calendar."""
		p, email = self.person("ACLinked")
		self.day(p, self.d(3), 0.0, status="Absent")
		frappe.set_user(email)
		# ALV-770: a no-time missed-punch reason on a no-punch day is refused now, so this test uses On Duty, which needs no time.
		ac.raise_correction(self.d(3), reason="On Duty")
		day = self.my_day(email, 3)
		self.assertIsNotNone(day["request"])
		self.assertEqual(day["request"]["state"], "waiting")


class WhatItSaysBack(CorrectionCase):
	def test_waiting_never_reads_as_draft(self):
		"""An employee cannot submit these, so every request they raise sits at
		docstatus 0 until HR acts. Calling that "Draft" told them they had not
		finished it."""
		p, email = self.person("ACWait")
		frappe.set_user(email)
		out = ac.raise_correction(self.d(3), reason="On Duty")
		self.assertEqual(out["state"], "waiting")
		self.assertNotIn("draft", out["says"].lower())

	def test_approving_from_the_desk_still_updates_what_the_employee_sees(self):
		"""HR will not always use the portal. If the Desk leaves the label at
		"Waiting", the employee is told the opposite of the truth."""
		p, email = self.person("ACDesk")
		self.day(p, self.d(3), 0.0, status="Absent")
		frappe.set_user(email)
		# ALV-770: a no-time missed-punch reason on a no-punch day is refused now, so this test uses On Duty, which needs no time.
		req = ac.raise_correction(self.d(3), reason="On Duty")

		frappe.set_user("Administrator")
		frappe.get_doc(ac.REQUEST, req["name"]).submit()

		frappe.set_user(email)
		mine = [r for r in ac.my_requests() if r["name"] == req["name"]][0]
		self.assertEqual(mine["state"], "approved")

	def test_approving_actually_corrects_the_day(self):
		"""The point of the whole screen. Frappe HR's own controller does this -
		the test is that we hand off to it rather than writing attendance."""
		p, email = self.person("ACFixed")
		self.day(p, self.d(3), 0.0, status="Absent")
		frappe.set_user(email)
		# ALV-770: a no-time missed-punch reason on a no-punch day is refused now, so this test uses On Duty, which needs no time.
		req = ac.raise_correction(self.d(3), reason="On Duty")

		frappe.set_user("Administrator")
		ac.decide(req["name"], approve=1, note="Checked the gate log.")

		self.assertEqual(
			frappe.db.get_value("Attendance",
			                    {"employee": p, "attendance_date": self.d(3),
			                     "docstatus": 1}, "status"),
			"Present")

	def test_a_declined_request_does_not_look_like_a_waiting_one(self):
		"""They were the same badge before this. A person chasing HR about a
		request that was already turned down is the failure that caused."""
		p, email = self.person("ACDeclined")
		frappe.set_user(email)
		req = ac.raise_correction(self.d(3), reason="On Duty")

		frappe.set_user("Administrator")
		ac.decide(req["name"], approve=0, note="No client visit was booked that day.")

		frappe.set_user(email)
		mine = [r for r in ac.my_requests() if r["name"] == req["name"]][0]
		self.assertEqual(mine["state"], "declined")
		self.assertIn("client visit", mine["note"])

	def test_declining_without_a_reason_is_refused(self):
		"""A bare "no" tells the employee nothing about what to do next."""
		p, email = self.person("ACNoReason")
		frappe.set_user(email)
		req = ac.raise_correction(self.d(3), reason="On Duty")
		frappe.set_user("Administrator")
		with self.assertRaises(frappe.ValidationError):
			ac.decide(req["name"], approve=0, note="  ")

	def test_withdrawing_is_not_the_same_as_being_declined(self):
		"""Flattening the two would tell somebody they were turned down when
		they simply changed their mind."""
		p, email = self.person("ACWithdraw")
		frappe.set_user(email)
		req = ac.raise_correction(self.d(3), reason="On Duty")
		out = ac.withdraw(req["name"])
		self.assertEqual(out["state"], "withdrawn")

	def test_you_cannot_withdraw_somebody_elses(self):
		p, email = self.person("ACOwner")
		other, other_email = self.person("ACNotOwner")
		frappe.set_user(email)
		req = ac.raise_correction(self.d(3), reason="On Duty")
		frappe.set_user(other_email)
		with self.assertRaises(frappe.PermissionError):
			ac.withdraw(req["name"])


class HRsSide(CorrectionCase):
	def test_an_employee_cannot_open_the_review_queue(self):
		"""It is every colleague's personal data. The page hides the panel, but
		the endpoint is whitelisted and the page is only a suggestion."""
		p, email = self.person("ACPlain")
		frappe.set_user(email)
		with self.assertRaises(frappe.PermissionError):
			ac.to_review()

	def test_an_employee_cannot_approve_their_own(self):
		"""The one that matters most: approving writes the attendance."""
		p, email = self.person("ACSelfApprove")
		frappe.set_user(email)
		req = ac.raise_correction(self.d(3), reason="On Duty")
		with self.assertRaises(frappe.PermissionError):
			ac.decide(req["name"], approve=1)

	def test_hr_sees_what_is_waiting(self):
		p, email = self.person("ACQueued")
		frappe.set_user(email)
		req = ac.raise_correction(self.d(3), reason="On Duty")
		frappe.set_user("Administrator")
		self.assertIn(req["name"], [r["name"] for r in ac.to_review(limit=200)])

	def test_a_decided_one_leaves_the_queue(self):
		"""Otherwise the queue only ever grows and stops being read."""
		p, email = self.person("ACLeaves")
		frappe.set_user(email)
		req = ac.raise_correction(self.d(3), reason="On Duty")
		frappe.set_user("Administrator")
		ac.decide(req["name"], approve=0, note="Not supported by the roster.")
		self.assertNotIn(req["name"], [r["name"] for r in ac.to_review(limit=200)])

	def test_the_same_one_cannot_be_decided_twice(self):
		p, email = self.person("ACTwice")
		frappe.set_user(email)
		req = ac.raise_correction(self.d(3), reason="On Duty")
		frappe.set_user("Administrator")
		ac.decide(req["name"], approve=0, note="Declined once.")
		with self.assertRaises(frappe.ValidationError):
			ac.decide(req["name"], approve=1, note="And again.")


class ReviewingSomebodyElse(CorrectionCase):
	"""HR and managers use this screen to look at a named person, so the whole
	thing becomes a record of one colleague's daily movements. That makes the
	boundary the most important part of it."""

	def test_an_employee_cannot_open_a_colleagues_month(self):
		p, email = self.person("ACNosy")
		other, _e = self.person("ACPrivate")
		self.day(other, self.d(3), 9.0)
		frappe.set_user(email)
		with self.assertRaises(frappe.PermissionError):
			ac.month(employee=other)

	def test_it_refuses_rather_than_quietly_showing_your_own(self):
		"""A silent fallback would leave somebody believing they had checked a
		colleague's record when they had checked their own."""
		p, email = self.person("ACFallback")
		other, _e = self.person("ACNotMine")
		frappe.set_user(email)
		with self.assertRaises(frappe.PermissionError):
			ac.month(employee=other)

	def test_a_manager_can_open_their_own_report(self):
		boss, boss_email = self.person("ACBoss")
		report, _e = self.person("ACReport")
		frappe.db.set_value("Employee", report, "reports_to", boss)
		self.day(report, self.d(3), 7.0)
		frappe.set_user(boss_email)
		out = ac.month(*self.ym(3), employee=report)
		self.assertEqual(out["employee"], report)
		self.assertFalse(out["is_self"])

	def test_a_manager_reaches_the_whole_line_not_just_direct_reports(self):
		boss, boss_email = self.person("ACHead")
		mid, _e = self.person("ACMid")
		junior, _e2 = self.person("ACJunior")
		frappe.db.set_value("Employee", mid, "reports_to", boss)
		frappe.db.set_value("Employee", junior, "reports_to", mid)
		frappe.set_user(boss_email)
		self.assertEqual(ac.month(*self.ym(3), employee=junior)["employee"], junior)

	def test_a_manager_cannot_open_somebody_outside_their_line(self):
		boss, boss_email = self.person("ACMgrA")
		stranger, _e = self.person("ACStranger")
		frappe.set_user(boss_email)
		with self.assertRaises(frappe.PermissionError):
			ac.month(employee=stranger)

	def test_hr_can_open_anybody_even_with_no_employee_record_of_their_own(self):
		"""Administrator is not on the payroll, and neither is most HR staff at
		a bigger company. Demanding an employee record before they may open
		anybody refused the screen to the people it is mostly built for."""
		p, _e = self.person("ACAnybody")
		self.day(p, self.d(3), 9.0)
		frappe.set_user("Administrator")
		self.assertEqual(ac.month(*self.ym(3), employee=p)["employee"], p)

	def test_hr_reviewing_somebody_offers_no_request_button(self):
		"""HR DECIDES corrections, so HR is not offered the button that asks
		for one. A reviewer who could also raise one would be deciding their
		own request, which `decide` refuses - the button would be a dead end
		dressed up as an action.

		Changed on 17 Oct 2026 only in what it claims: this used to be the
		rule for everybody who was not the employee. A direct manager now gets
		the button (see `AManagerRaisingItForSomebodyElse`); HR still does
		not.
		"""
		p, _e = self.person("ACNoButton")
		frappe.set_user("Administrator")
		out = ac.month(*self.ym(3), employee=p)
		self.assertFalse(out["can_request"])

	def test_your_own_month_still_offers_it(self):
		p, email = self.person("ACOwnButton")
		frappe.set_user(email)
		self.assertTrue(ac.month(*self.ym(3))["can_request"])

	def test_the_picker_is_empty_for_somebody_who_reviews_nobody(self):
		"""Otherwise it is a staff directory handed to every employee."""
		p, email = self.person("ACNoTeam")
		frappe.set_user(email)
		self.assertEqual(ac.whose_months_i_can_open(), [])

	def test_the_picker_gives_a_manager_their_own_line(self):
		boss, boss_email = self.person("ACPickBoss")
		report, _e = self.person("ACPickReport")
		outsider, _e2 = self.person("ACPickOutsider")
		frappe.db.set_value("Employee", report, "reports_to", boss)
		frappe.set_user(boss_email)
		names = [r["name"] for r in ac.whose_months_i_can_open(limit=500)]
		self.assertIn(report, names)
		self.assertNotIn(outsider, names)

	def test_the_picker_searches_on_name_and_on_employee_id(self):
		"""Both, because HR knows half the company by ID and nobody knows 403
		people by name. Surbhi, 19 Oct 2026, on the dropdown this replaces:
		"there should be a way to do a text based search"."""
		boss, boss_email = self.person("ACFindBoss")
		report, _e = self.person("ACFindReport")
		frappe.db.set_value("Employee", report, "reports_to", boss)
		frappe.set_user(boss_email)
		self.assertIn(report, [r["name"] for r in
		                       ac.whose_months_i_can_open(search="ACFindReport")])
		self.assertIn(report, [r["name"] for r in
		                       ac.whose_months_i_can_open(search=report)])

	def test_a_search_cannot_reach_outside_the_managers_line(self):
		"""The term narrows the answer; it never widens it.

		This is the whole reason the picker searches here rather than in the
		browser. A manager who types a colleague's name must still get
		nothing, or the control is a staff directory with a filter on it.
		"""
		boss, boss_email = self.person("ACScopeBoss")
		report, _e = self.person("ACScopeReport")
		outsider, _e2 = self.person("ACScopeOutsider")
		frappe.db.set_value("Employee", report, "reports_to", boss)
		frappe.set_user(boss_email)
		names = [r["name"] for r in ac.whose_months_i_can_open(search="ACScope")]
		self.assertIn(report, names)
		self.assertNotIn(outsider, names)
		self.assertEqual(
			ac.whose_months_i_can_open(search="ACScopeOutsider"), [])


class WhoMayAskFromSomebodyElsesMonth(CorrectionCase):
	"""`can_request` is what puts the button on a day, so it has to agree with
	`raise_for_report` exactly.

	Surbhi, 15 Oct 2026: "let's get the manager request the changes and the HR
	to confirm or reject it." Surbhi, 17 Oct 2026: "direct reports only." The
	flag used to be `is_self` alone, so the manager's route existed in the
	endpoint with no way to reach it from the day it is about.

	A flag that said yes where the endpoint says no would show a button that
	refuses when pressed, so each case below checks BOTH.
	"""

	def setUp(self):
		super().setUp()
		tag = CorrectionCase._slot
		self.boss, self.boss_email = self.person("Cqboss%d" % tag, roles=("Employee",))
		self.report, self.report_email = self.person("Cqrep%d" % tag, roles=("Employee",))
		self.deep, _ = self.person("Cqdeep%d" % tag, roles=("Employee",))
		# Saved rather than set_value: saving is what fires the hook that
		# grants the manager's User Permission in production, and the document
		# check inside `raise_for_report` depends on it.
		for who, boss in ((self.report, self.boss), (self.deep, self.report)):
			e = frappe.get_doc("Employee", who)
			e.reports_to = boss
			e.save(ignore_permissions=True)

	def as_boss(self, fn):
		frappe.set_user(self.boss_email)
		try:
			return fn()
		finally:
			frappe.set_user("Administrator")

	def test_a_direct_report_gets_the_button(self):
		y, m = self.ym(1)
		out = self.as_boss(lambda: ac.month(year=y, month=m, employee=self.report))
		self.assertTrue(out["can_request"],
		                "a manager must be able to ask from the day itself")

	def test_and_the_button_works(self):
		"""The flag is only honest if the endpoint behind it says yes too.

		Yesterday, not this test's own window 400-odd days back: the manager's
		path has a filing window now (SEC-9a), and this test is about who may
		ask, not about how far back they may ask.
		"""
		req = self.as_boss(
			lambda: ac.raise_for_report(self.report, self.recent(),
			                            reason="On Duty", explanation="Worked at the other site"))
		self.assertEqual(frappe.db.get_value("Attendance Request", req["name"],
		                                     "employee"), self.report)

	def test_a_skip_level_month_opens_but_offers_nothing(self):
		"""Reading reaches the whole line; asking stops at the direct reports.
		So the month still opens - taking that away would remove a screen
		managers use - and it opens read-only."""
		y, m = self.ym(1)
		out = self.as_boss(lambda: ac.month(year=y, month=m, employee=self.deep))
		self.assertEqual(out["employee"], self.deep, "reading must still work")
		self.assertFalse(out["can_request"], "acting stops at the direct reports")

	def test_and_the_endpoint_agrees_about_the_skip_level(self):
		with self.assertRaises(frappe.PermissionError):
			self.as_boss(
				lambda: ac.raise_for_report(self.deep, self.d(1), reason="On Duty"))



class NoQuietBypass(CorrectionCase):
	def test_this_module_never_ignores_permissions(self):
		"""The security review asked for this to stop spreading. Every read here
		is a get_list under the caller's own permissions AND narrowed to the
		employee it is about; every write goes through the document's own check.

		A source check rather than a behaviour test on purpose - the point is
		that the NEXT person to edit this file has to make the same decision
		deliberately, instead of copying the line in from a neighbouring module.
		"""
		import ast
		import inspect

		# Docstrings are blanked first. This module's own opening paragraph
		# explains that it never ignores permissions, and a plain substring
		# search accused it of doing exactly that.
		tree = ast.parse(inspect.getsource(ac))
		for node in ast.walk(tree):
			if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)):
				first = node.body[0] if node.body else None
				if (isinstance(first, ast.Expr)
						and isinstance(first.value, ast.Constant)
						and isinstance(first.value.value, str)):
					first.value.value = ""
		self.assertNotIn("ignore_permissions", ast.unparse(tree))


class AManagersWholeTeamOnOnePage(CorrectionCase):
	"""Surbhi, 17 Oct 2026: "we would need one page with filter for all the
	reporting persons first", and "only attendance facts".

	Before this, a manager could open ONE report's month if they knew to look -
	there was no screen that showed the team at once, and nothing surfaced the
	days somebody has to act on.
	"""

	def setUp(self):
		super().setUp()
		tag = CorrectionCase._slot
		self.boss, self.boss_email = self.person("Tdboss%d" % tag, roles=("Employee",))
		self.a, self.a_email = self.person("Tdone%d" % tag, roles=("Employee",))
		self.b, self.b_email = self.person("Tdtwo%d" % tag)
		self.outsider, _ = self.person("Tdout%d" % tag)
		for who in (self.a, self.b):
			frappe.db.set_value("Employee", who, "reports_to", self.boss)

	def team(self, **kw):
		frappe.set_user(self.boss_email)
		try:
			return ac.team_days(from_date=self.d(5), to_date=self.d(0), **kw)
		finally:
			frappe.set_user("Administrator")

	def test_the_page_opens_on_the_direct_reports_not_the_whole_line(self):
		"""Surbhi, 17 Oct 2026: "direct reports only". The page opens on the
		people a manager can actually DO something about, because acting stops
		at the direct reports - offering a skip-level day with a button that
		then refuses would be worse than not offering it."""
		below, _ = self.person("Tddeep%d" % CorrectionCase._slot)
		frappe.db.set_value("Employee", below, "reports_to", self.a)
		self.day(below, self.d(1), 9)
		self.day(self.a, self.d(1), 9)
		seen = {r["employee"] for r in self.team()["rows"]}
		self.assertIn(self.a, seen)
		self.assertNotIn(below, seen, "a grandchild is not a direct report")

	def test_the_whole_line_is_there_when_it_is_asked_for(self):
		"""The same choice Attendance Insights already offers, so a manager can
		still see what they are accountable for."""
		below, _ = self.person("Tdwide%d" % CorrectionCase._slot)
		frappe.db.set_value("Employee", below, "reports_to", self.a)
		self.day(below, self.d(1), 9)
		seen = {r["employee"] for r in self.team(depth="all")["rows"]}
		self.assertIn(below, seen)

	def test_a_page_says_how_many_there_were_altogether(self):
		"""Without a total, somebody reaching the end of page one cannot tell
		whether they are finished."""
		for i in range(1, 5):
			self.day(self.a, self.d(i), 9)
		out = self.team(page_length=2)
		self.assertEqual(len(out["rows"]), 2)
		self.assertGreaterEqual(out["total"], 4)
		self.assertEqual(out["page_length"], 2)

	def test_the_second_page_carries_on_where_the_first_stopped(self):
		for i in range(1, 5):
			self.day(self.a, self.d(i), 9)
		first = self.team(page_length=2)
		second = self.team(page_length=2, start=2)
		self.assertEqual(second["start"], 2)
		keys = lambda o: {(r["employee"], r["date"]) for r in o["rows"]}
		self.assertFalse(keys(first) & keys(second), "a page must not repeat rows")

	def test_the_counts_are_for_the_whole_period_not_the_page(self):
		"""A chip reading "4 need a look" has to mean four altogether. Counting
		only the page would tell a manager they were done at the end of page
		one."""
		for i in range(1, 5):
			day = self.d(i)
			self.day(self.a, day, 0, status="Absent", in_time=day + " 09:04:00")
			self.punch(self.a, day + " 09:04:00", "IN")
		out = self.team(page_length=1)
		self.assertEqual(len(out["rows"]), 1)
		self.assertGreaterEqual(out["counts"].get("no_clock_out", 0), 4)

	def test_a_page_cannot_be_asked_to_exceed_the_safety_net(self):
		self.day(self.a, self.d(1), 9)
		self.assertLessEqual(self.team(page_length=99999, limit=5)["page_length"], 5)

	def test_narrowing_by_branch_empties_the_person_filter_too(self):
		"""The picker and the rows must agree. A branch filter that left every
		colleague in the picker would read as a broken page."""
		self.day(self.a, self.d(1), 9)
		out = self.team(branch="No Such Branch")
		self.assertEqual(out["rows"], [])
		self.assertEqual(out["people"], [])

	def test_a_manager_sees_both_reports_and_not_the_outsider(self):
		self.day(self.a, self.d(1), 9, in_time=self.d(1) + " 09:00:00",
		         out_time=self.d(1) + " 18:00:00")
		self.day(self.b, self.d(1), 9, in_time=self.d(1) + " 09:00:00",
		         out_time=self.d(1) + " 18:00:00")
		self.day(self.outsider, self.d(1), 9)
		out = self.team()
		seen = {r["employee"] for r in out["rows"]}
		self.assertIn(self.a, seen)
		self.assertIn(self.b, seen)
		self.assertNotIn(self.outsider, seen,
		                 "a manager must not see somebody outside their line")

	def test_the_people_filter_lists_only_the_team(self):
		out = self.team()
		ids = {p["name"] for p in out["people"]}
		self.assertEqual(ids, {self.a, self.b})

	def test_one_punch_reads_as_no_clock_out_not_as_a_short_day(self):
		"""ATT-06. A day with one punch is unfinished, not short - and it is
		the commonest thing a manager is asked about."""
		day = self.d(2)
		self.day(self.a, day, 0, status="Absent", in_time=day + " 09:04:00")
		self.punch(self.a, day + " 09:04:00", "IN")
		row = [r for r in self.team()["rows"] if r["employee"] == self.a][0]
		self.assertEqual(row["flag"], "no_clock_out")
		self.assertEqual(row["punches"], 1)

	def test_alv351_three_punches_read_as_no_clock_out(self):
		"""ALV-351. Three punches leave the last one without a partner; the pay
		engine holds the day, so the manager is asked for the leaving time."""
		day = self.d(3)
		self.day(self.a, day, 0, status="Present", in_time=day + " 11:35:00")
		self.punch(self.a, day + " 11:35:00", "IN")
		self.punch(self.a, day + " 15:36:00", "OUT")
		self.punch(self.a, day + " 22:23:00", "IN")
		row = [r for r in self.team()["rows"] if r["employee"] == self.a and r["date"] == day][0]
		self.assertEqual(row["flag"], "no_clock_out")

	def test_a_double_read_arrival_on_a_present_day_still_needs_a_look(self):
		"""ALV-338 review. With no hour thresholds (13 Nov rule) a reader's double
		scan of one arrival makes a Present row the pay engine HOLDS. Counted raw
		it read as a finished two-punch day, "ok", and nobody was asked."""
		day = self.d(4)
		self.day(self.a, day, 0, status="Present", in_time=day + " 09:58:10")
		self.punch(self.a, day + " 09:58:10", "IN")
		self.punch(self.a, day + " 09:58:40", "OUT")
		row = [r for r in self.team()["rows"] if r["employee"] == self.a and r["date"] == day][0]
		self.assertEqual(row["flag"], "no_clock_out")

	def test_alv649_a_double_read_says_how_many_scans_were_saved_and_how_many_count(self):
		"""ALV-649. The real shape from DTC: HR-EMP-00001 on 5 Dec 2026 had scans at
		21:01:48 and 21:01:52, four seconds apart, so FOUR rows were saved and THREE
		events counted. The sheet printed 4, the phone said one scan was missing, and
		the team went looking for a fault that was not there. The row now carries both
		numbers, so the odd count that caused the hold is visible."""
		day = self.d(5)
		self.day(self.a, day, 0, status="Present", in_time=day + " 11:20:00")
		self.punch(self.a, day + " 11:20:00", "IN")
		self.punch(self.a, day + " 21:01:48", "OUT")
		self.punch(self.a, day + " 21:01:52", "IN")   # the same walk-out, read twice
		self.punch(self.a, day + " 21:56:04", "OUT")
		row = [r for r in self.team()["rows"] if r["employee"] == self.a and r["date"] == day][0]
		self.assertEqual(row["punches"], 4, "all four scans are kept, nothing is thrown away")
		self.assertEqual(row["counted"], 3, "the two four seconds apart are one event")
		self.assertEqual(row["flag"], "no_clock_out",
		                 "three is odd, which is exactly why the day needs a look")

	def test_alv649_an_ordinary_day_counts_every_scan_it_saved(self):
		"""The control. With no double-read the two numbers are the same, so the
		screen keeps saying "2 punches" and nothing new appears on an ordinary row."""
		day = self.d(2)   # `team()` asks d(5)..d(0); a day outside that window returns no row
		self.day(self.a, day, 9, status="Present", in_time=day + " 09:00:00",
		         out_time=day + " 18:00:00")
		self.punch(self.a, day + " 09:00:00", "IN")
		self.punch(self.a, day + " 18:00:00", "OUT")
		rows = [r for r in self.team()["rows"] if r["employee"] == self.a and r["date"] == day]
		self.assertEqual(len(rows), 1, "the day must be inside the window team() asks for")
		self.assertEqual((rows[0]["punches"], rows[0]["counted"]), (2, 2))

	def test_alv649_the_counted_number_is_the_one_the_flag_is_judged_on(self):
		"""The guard that keeps ALV-649 fixed. `counted` and the flag come from ONE
		fold, so a day can never show an even count beside a "needs a look" that was
		decided on an odd one.

		It lays down its own days first - an odd one, an even one and a double-read
		one - so it is never checking an empty list and quietly passing."""
		odd, even, doubled = self.d(1), self.d(2), self.d(3)
		self.day(self.a, odd, 0, status="Present", in_time=odd + " 09:00:00")
		self.punch(self.a, odd + " 09:00:00", "IN")

		self.day(self.a, even, 9, status="Present", in_time=even + " 09:00:00",
		         out_time=even + " 18:00:00")
		self.punch(self.a, even + " 09:00:00", "IN")
		self.punch(self.a, even + " 18:00:00", "OUT")

		self.day(self.a, doubled, 0, status="Present", in_time=doubled + " 09:00:00")
		self.punch(self.a, doubled + " 09:00:00", "IN")
		self.punch(self.a, doubled + " 18:00:00", "OUT")
		self.punch(self.a, doubled + " 18:00:04", "IN")   # one walk-out, read twice

		rows = [r for r in self.team()["rows"] if r["employee"] == self.a
		        and r["date"] in (odd, even, doubled)]
		self.assertEqual(len(rows), 3, "all three days must be there, or this guard proves nothing")
		for r in rows:
			self.assertEqual(r["counted"] % 2 == 1, r["flag"] == "no_clock_out",
			                 "%s counted %s of %s saved, flag %s"
			                 % (r["date"], r["counted"], r["punches"], r["flag"]))
		by_day = {r["date"]: r for r in rows}
		self.assertEqual((by_day[doubled]["punches"], by_day[doubled]["counted"]), (3, 2),
		                 "the double-read day saved three scans and counts an even two")
		self.assertEqual(by_day[doubled]["flag"], "ok",
		                 "even, so it does NOT ask for a leaving time")

	def test_absent_with_punches_is_told_apart_from_absent(self):
		"""Two people marked Absent, one of whom badged in twice inside the
		shift. They need opposite answers, and on the attendance row alone they
		look alike. ALV-211: both punches counted, so the day is short."""
		day = self.d(3)
		self.day(self.a, day, 0, status="Absent")
		self.day(self.b, day, 0, status="Absent")
		self.punch(self.b, day + " 09:02:00", "IN")
		self.punch(self.b, day + " 10:05:00", "OUT")
		rows = {r["employee"]: r for r in self.team()["rows"] if r["date"] == day}
		self.assertEqual(rows[self.a]["flag"], "absent")
		self.assertEqual(rows[self.b]["flag"], "absent_short")

	def night(self):
		"""A 22:00-06:00 shift with a 3-hour window each side and a 2-hour
		absent threshold: its window runs 19:00 to 09:00 the next day."""
		name = "AC Test Night"
		if not frappe.db.exists("Shift Type", name):
			frappe.get_doc({"doctype": "Shift Type", "name": name,
			                "start_time": "22:00:00", "end_time": "06:00:00",
			                "begin_check_in_before_shift_start_time": 180,
			                "allow_check_out_after_shift_end_time": 180,
			                "working_hours_threshold_for_absent": 2}
			               ).insert(ignore_permissions=True)
		return name

	def absent_night(self, *times):
		"""An Absent night-shift day for `b`, with punches at `times` that
		Frappe linked to a shift."""
		day = self.d(3)
		att = self.day(self.b, day, 0, status="Absent")
		frappe.db.set_value("Attendance", att, "shift", self.night())
		for t in times:
			c = self.punch(self.b, day + " " + t, None)
			frappe.db.set_value("Employee Checkin", c, "shift_start", day + " 22:00:00")
		return [r for r in self.team()["rows"]
		        if r["employee"] == self.b and r["date"] == day][0]

	def test_alv211_a_punch_never_linked_to_a_shift_is_not_counted(self):
		"""ALV-211. Frappe could not fit the punch to a shift, so it never
		counted - a setup fault, not a short day."""
		day = self.d(3)
		self.day(self.b, day, 0, status="Absent")
		self.punch(self.b, day + " 09:02:00", "IN")
		late = self.punch(self.b, day + " 10:05:00", "OUT")
		frappe.db.set_value("Employee Checkin", late, "shift_start", None)
		row = [r for r in self.team()["rows"]
		       if r["employee"] == self.b and r["date"] == day][0]
		self.assertEqual(row["flag"], "absent_not_counted")

	def test_alv211_a_punch_outside_the_shift_window_is_not_counted(self):
		"""12:00 is after a night shift's 09:00 close and before its 19:00
		opening."""
		self.assertEqual(self.absent_night("12:00:00", "23:00:00")["flag"],
		                 "absent_not_counted")

	def test_alv211_a_night_shift_window_runs_into_the_next_day(self):
		"""Read as one calendar day, 22:00-06:00 plus three hours closes at
		09:00 that morning and 23:00 would fall outside it."""
		row = self.absent_night("22:05:00", "23:30:00")
		self.assertEqual(row["flag"], "absent_short")

	def test_alv211_the_short_day_carries_the_shifts_own_threshold(self):
		"""The screen says "under 2 hours worked" from the shift itself."""
		self.assertEqual(self.absent_night("22:05:00", "23:30:00")["absent_under"], 2.0)

	def test_alv211_no_threshold_sends_no_number(self):
		"""Without one the screen says "too few hours", not a made-up figure."""
		frappe.db.set_value("Shift Type", SHIFT, "working_hours_threshold_for_absent", 0)
		day = self.d(3)
		self.day(self.b, day, 0, status="Absent")
		self.punch(self.b, day + " 09:02:00", "IN")
		self.punch(self.b, day + " 10:05:00", "OUT")
		row = [r for r in self.team()["rows"]
		       if r["employee"] == self.b and r["date"] == day][0]
		self.assertEqual(row["flag"], "absent_short")
		self.assertIsNone(row["absent_under"])

	def test_alv211_the_two_absent_flags_come_first_after_no_clock_out(self):
		self.assertEqual(ac.NEEDS, ("no_clock_out", "absent_not_counted",
		                            "absent_short", "absent", "short", "ok"))

	def test_the_days_needing_a_look_come_first(self):
		"""The ordering IS the value of the page. A manager should meet the
		days somebody must act on, not scroll to them."""
		self.day(self.a, self.d(1), 9, in_time=self.d(1) + " 09:00:00",
		         out_time=self.d(1) + " 18:00:00")
		bad = self.d(2)
		self.day(self.b, bad, 0, status="Absent", in_time=bad + " 09:04:00")
		self.punch(self.b, bad + " 09:04:00", "IN")
		flags = [r["flag"] for r in self.team()["rows"]]
		self.assertEqual(flags[0], "no_clock_out",
		                 "the unfinished day must be at the top")

	def test_it_can_be_narrowed_to_one_person(self):
		self.day(self.a, self.d(1), 9)
		self.day(self.b, self.d(1), 9)
		out = self.team(employee=self.a)
		self.assertEqual({r["employee"] for r in out["rows"]}, {self.a})

	def test_narrowing_to_somebody_outside_the_team_is_refused(self):
		"""Naming an employee must not be a way around the reporting line."""
		frappe.set_user(self.boss_email)
		try:
			with self.assertRaises(frappe.PermissionError):
				ac.team_days(from_date=self.d(5), to_date=self.d(0),
				             employee=self.outsider)
		finally:
			frappe.set_user("Administrator")

	def test_it_carries_no_pay_figures(self):
		"""Surbhi, 17 Oct 2026: "only attendance facts". A manager confirming
		what happened on a Tuesday does not need their team's pay, and this
		screen must not become a way to see it."""
		self.day(self.a, self.d(1), 9)
		row = self.team()["rows"][0]
		for money in ("quarters", "quarter_days", "paid_days", "basic", "gross",
		              "net", "green_pay", "red_deduction", "greens", "reds",
		              "daily_rate", "base"):
			self.assertNotIn(money, row, "%s is pay, not an attendance fact" % money)

	def test_somebody_who_manages_nobody_gets_an_empty_page_that_says_so(self):
		frappe.set_user(self.a_email)
		try:
			out = ac.team_days(from_date=self.d(5), to_date=self.d(0))
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(out["rows"], [])
		self.assertTrue(out.get("nobody"))

	def test_a_period_longer_than_three_months_is_refused(self):
		frappe.set_user(self.boss_email)
		try:
			with self.assertRaises(frappe.ValidationError):
				ac.team_days(from_date=add_days(nowdate(), -200), to_date=nowdate())
		finally:
			frappe.set_user("Administrator")


class AManagerRaisingItForSomebodyElse(CorrectionCase):
	"""Surbhi, 15 Oct 2026: "let's get the manager request the changes and the
	HR to confirm or reject it."
	"""

	def setUp(self):
		super().setUp()
		tag = CorrectionCase._slot
		self.boss, self.boss_email = self.person("Rfboss%d" % tag, roles=("Employee",))
		self.report, self.report_email = self.person("Rfrep%d" % tag, roles=("Employee",))
		self.outsider, _ = self.person("Rfout%d" % tag)
		# The reporting line, and the permission that goes with it. Saving the
		# employee is what fires the hook in production; set_value alone would
		# leave the line without its permission, which is a state the product
		# never reaches.
		e = frappe.get_doc("Employee", self.report)
		e.reports_to = self.boss
		e.save(ignore_permissions=True)

	def test_a_skip_level_report_is_refused_and_told_whose_job_it_is(self):
		"""Surbhi, 17 Oct 2026: "direct reports only."

		This also closes a real gap rather than only narrowing a rule.
		`manager_scope` grants the Frappe permission for DIRECT reports only, so
		before this a request for somebody further down passed our own check and
		then failed on the document's permission check - a confusing refusal,
		and only ever for skip-level reports, which is the case nobody tries by
		hand. The refusal now happens here, in words that say what to do.
		"""
		below, _ = self.person("Rfdeep%d" % CorrectionCase._slot)
		e = frappe.get_doc("Employee", below)
		e.reports_to = self.report
		e.save(ignore_permissions=True)

		frappe.set_user(self.boss_email)
		try:
			with self.assertRaises(frappe.PermissionError) as caught:
				ac.raise_for_report(below, self.d(1), reason="On Duty")
		finally:
			frappe.set_user("Administrator")
		self.assertIn("report directly", str(caught.exception))

	def test_reading_a_skip_level_month_still_works(self):
		"""Narrowing who a manager may ACT for must not take away a screen they
		already use. Reading the whole line is a different question, and
		`_subject` still answers yes to it."""
		below, _ = self.person("Rfread%d" % CorrectionCase._slot)
		e = frappe.get_doc("Employee", below)
		e.reports_to = self.report
		e.save(ignore_permissions=True)

		frappe.set_user(self.boss_email)
		try:
			y, m = self.ym(1)
			out = ac.month(year=y, month=m, employee=below)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(out["employee"], below)

	def test_a_manager_can_raise_one_for_a_report(self):
		# Yesterday: the manager's path is bounded by the filing window
		# (SEC-9a), which has its own class below.
		frappe.set_user(self.boss_email)
		try:
			out = ac.raise_for_report(self.report, self.recent(),
			                          reason="On Duty", explanation="Worked at the other site")
		finally:
			frappe.set_user("Administrator")
		doc = frappe.get_doc("Attendance Request", out["name"])
		self.assertEqual(doc.employee, self.report)
		self.assertEqual(doc.alvoraa_review_status, "Waiting")

	def test_it_records_who_vouched_for_the_day(self):
		"""HR should read a request that says a manager is standing behind it,
		not one that appears to have come from the employee."""
		frappe.set_user(self.boss_email)
		try:
			out = ac.raise_for_report(self.report, self.recent(),
			                          reason="On Duty", explanation="Worked at the other site")
		finally:
			frappe.set_user("Administrator")
		doc = frappe.get_doc("Attendance Request", out["name"])
		self.assertIn("Raised by", doc.explanation or "")

	def test_raising_one_for_somebody_who_does_not_report_to_you_is_refused(self):
		"""THE WHOLE GUARD. `raise_correction` refuses to take an employee from
		the request at all, because a field naming somebody else would let
		anyone rewrite anyone's attendance. Here the name is CHECKED."""
		frappe.set_user(self.boss_email)
		try:
			with self.assertRaises(frappe.PermissionError):
				ac.raise_for_report(self.outsider, self.d(1), reason="On Duty")
		finally:
			frappe.set_user("Administrator")

	def test_naming_yourself_goes_through_the_ordinary_path(self):
		"""Their own day keeps its own rules, and is not stamped as raised on
		somebody's behalf."""
		frappe.set_user(self.report_email)
		try:
			out = ac.raise_for_report(self.report, self.d(1), reason="On Duty", explanation="Worked at the other site")
		finally:
			frappe.set_user("Administrator")
		doc = frappe.get_doc("Attendance Request", out["name"])
		self.assertEqual(doc.employee, self.report)
		self.assertNotIn("Raised by", doc.explanation or "")

	def test_a_day_that_has_not_happened_is_refused(self):
		frappe.set_user(self.boss_email)
		try:
			with self.assertRaises(frappe.ValidationError):
				ac.raise_for_report(self.report, add_days(nowdate(), 3),
				                    reason="On Duty")
		finally:
			frappe.set_user("Administrator")

	def test_a_reason_the_field_would_refuse_is_caught_here_first(self):
		frappe.set_user(self.boss_email)
		try:
			with self.assertRaises(frappe.ValidationError):
				ac.raise_for_report(self.report, self.d(1), reason="Made Up")
		finally:
			frappe.set_user("Administrator")


class TheManagersFilingWindow(CorrectionCase):
	"""SEC-9a: may a manager file at all, and how far back.

	TWO SETTINGS SINCE 18 OCT 2026, after Surbhi tested it live: a switch -
	"allow manager to approve request for attendance and leaves on behalf of
	their reporting" - and under it the window she had asked for on 15 Oct,
	"how many working days is allowed for manager to raise approval request,
	default to blank meaning no limit".

	**Blank now means NO LIMIT and is the default**, which reverses the two
	working days this class used to pin. 0 still means today only, and blank
	and 0 must never be read as each other - they are opposite answers now.

	The old wording of this class, kept because it is the reason the window
	exists at all:

	Surbhi, 15 Oct 2026: "let's keep it a customizable window default to 48
	hrs. else HR will do the manual adjustments themselves in case of some
	genuine case." Settled the same day as two whole WORKING days, per tenant.

	Every day used here is counted from today on purpose. The rest of this file
	works in a window 400-odd days back so two tests cannot collide on the same
	attendance row, and the window is exactly the rule that cares what today is.
	"""

	def setUp(self):
		super().setUp()
		tag = CorrectionCase._slot
		self.boss, self.boss_email = self.person("Fwboss%d" % tag, roles=("Employee",))
		self.report, self.report_email = self.person("Fwrep%d" % tag, roles=("Employee",))
		e = frappe.get_doc("Employee", self.report)
		e.reports_to = self.boss
		e.save(ignore_permissions=True)
		self._saved_window = frappe.db.get_default(ac.MANAGER_FILING_WINDOW_KEY)
		self._saved_switch = frappe.db.get_default(ac.MANAGER_ON_BEHALF_KEY)
		# The shared holiday list carries a day off on the day it was built,
		# which moves with the calendar and would make the arithmetic below
		# depend on which day the suite happens to run. Cleared for this test
		# only - Frappe rolls it back - so each case puts its own days off in.
		frappe.db.delete("Holiday", {"parent": self.holidays,
		                             "holiday_date": [">=", add_days(nowdate(), -40)]})

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.set_default(ac.MANAGER_FILING_WINDOW_KEY, self._saved_window or "")
		frappe.db.set_default(ac.MANAGER_ON_BEHALF_KEY, self._saved_switch or "")
		super().tearDown()

	def window(self, days):
		frappe.db.set_default(ac.MANAGER_FILING_WINDOW_KEY, str(days))

	def switch(self, on):
		frappe.db.set_default(ac.MANAGER_ON_BEHALF_KEY, "1" if on else "0")

	def back(self, i):
		return add_days(nowdate(), -i)

	def file_for(self, date, employee=None):
		frappe.set_user(self.boss_email)
		try:
			return ac.raise_for_report(employee or self.report, date, reason="On Duty", explanation="Worked at the other site")
		finally:
			frappe.set_user("Administrator")

	def as_boss_month(self, employee):
		"""This month, read as the manager - the month the window is about."""
		today = frappe.utils.getdate(nowdate())
		frappe.set_user(self.boss_email)
		try:
			return ac.month(year=today.year, month=today.month, employee=employee)
		finally:
			frappe.set_user("Administrator")

	def as_boss_team(self, start=3):
		frappe.set_user(self.boss_email)
		try:
			return ac.team_days(from_date=self.back(start), to_date=nowdate())
		finally:
			frappe.set_user("Administrator")

	def day_off(self, date, weekly_off=0):
		"""Make one day a non-working day on this employee's own holiday list."""
		hl = frappe.get_doc("Holiday List", self.holidays)
		hl.append("holidays", {"holiday_date": date, "description": "Closed",
		                       "weekly_off": weekly_off})
		hl.save(ignore_permissions=True)

	def test_nothing_stored_means_no_limit(self):
		"""Surbhi, 18 Oct 2026: "default to blank meaning no limit"."""
		frappe.db.set_default(ac.MANAGER_FILING_WINDOW_KEY, "")
		self.assertIsNone(ac.manager_filing_window_days())

	def test_blank_and_zero_are_never_confused(self):
		"""One is no limit, the other is today only. Proved on behaviour and
		not just on the reader: blank takes a day a month old, 0 refuses
		yesterday."""
		frappe.db.set_default(ac.MANAGER_FILING_WINDOW_KEY, "")
		out = self.file_for(self.back(30))
		self.assertEqual(frappe.db.get_value("Attendance Request", out["name"],
		                                     "employee"), self.report)
		self.window(0)
		with self.assertRaises(frappe.ValidationError):
			self.file_for(self.back(1))

	def test_no_limit_takes_any_past_day(self):
		frappe.db.set_default(ac.MANAGER_FILING_WINDOW_KEY, "")
		out = self.file_for(self.back(40))
		self.assertEqual(frappe.db.get_value("Attendance Request", out["name"],
		                                     "employee"), self.report)

	def test_a_stored_zero_is_not_read_as_unset(self):
		"""The trap next door: `get_default(KEY) or DEFAULT` would turn the
		tightest setting a tenant can choose into the default one."""
		self.window(0)
		self.assertEqual(ac.manager_filing_window_days(), 0)

	def test_a_day_inside_the_window_goes_through(self):
		self.window(2)
		out = self.file_for(self.back(1))
		self.assertEqual(frappe.db.get_value("Attendance Request", out["name"],
		                                     "employee"), self.report)

	def test_a_day_outside_the_window_is_refused_and_sent_to_hr(self):
		self.window(2)
		with self.assertRaises(frappe.ValidationError) as caught:
			self.file_for(self.back(20))
		self.assertIn("ask HR", str(caught.exception))

	def test_the_refusal_carries_the_configured_number(self):
		"""Not a hardcoded two, or the message stops being true the day a
		tenant changes the setting."""
		self.window(5)
		with self.assertRaises(frappe.ValidationError) as caught:
			self.file_for(self.back(20))
		said = str(caught.exception)
		self.assertIn("5 working days", said)
		self.assertNotIn("2 working days", said)

	def test_a_holiday_in_the_range_pushes_the_reach_further_back(self):
		"""The count is working days, so a day the store was shut does not use
		the window up. If this ever stops being true the range was built the
		wrong way round and the refusal is lying about how it counted."""
		self.window(2)
		with self.assertRaises(frappe.ValidationError):
			self.file_for(self.back(3))          # two working days reach day -2
		self.day_off(self.back(1))
		self.file_for(self.back(3))              # now day -1 is skipped, so -3 counts

	def test_a_weekly_off_counts_the_same_way(self):
		"""Frappe keeps the weekly offs as rows on the same holiday list, so
		there is no Monday-to-Friday assumption anywhere in the count."""
		self.window(2)
		self.day_off(self.back(1), weekly_off=1)
		self.file_for(self.back(3))

	def test_zero_means_today_only(self):
		self.window(0)
		self.file_for(nowdate())
		with self.assertRaises(frappe.ValidationError) as caught:
			self.file_for(self.back(1))
		self.assertIn("today", str(caught.exception))

	def test_an_employees_own_old_day_is_not_touched_by_the_manager_window(self):
		"""The MANAGER window bounds a manager filing for somebody else, and
		nobody's own day. An employee's own day has its own, separate setting
		(`TheEmployeesFilingWindow`)."""
		frappe.set_user(self.report_email)
		try:
			out = ac.raise_correction(self.d(1), reason="On Duty")
			through_the_other_door = ac.raise_for_report(self.report, self.d(2),
			                                            reason="On Duty")
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Attendance Request", out["name"],
		                                     "employee"), self.report)
		self.assertEqual(frappe.db.get_value("Attendance Request",
		                                     through_the_other_door["name"],
		                                     "employee"), self.report)

	def test_hr_is_never_bounded_by_it(self):
		"""HR's manual route is the way out when a day is too old, so the
		window must not reach it. HR files on the desk, which is the document,
		and the window lives in the manager's endpoint."""
		self.window(1)
		doc = frappe.get_doc({
			"doctype": ac.REQUEST, "employee": self.report,
			"company": self.company, "from_date": self.d(1), "to_date": self.d(1),
			"reason": "On Duty", "alvoraa_review_status": "Waiting",
		}).insert(ignore_permissions=True)
		self.assertEqual(doc.employee, self.report)

	# ── the switch above the window (18 Oct 2026) ─────────────────────

	def test_unset_means_the_capability_is_on(self):
		"""It already ships. A switch that failed closed would take it away
		from every existing tenant the day it was added."""
		frappe.db.set_default(ac.MANAGER_ON_BEHALF_KEY, "")
		self.assertTrue(ac.manager_on_behalf_on())
		self.assertTrue(self.file_for(self.back(1))["name"])

	def test_switched_off_refuses_in_plain_words(self):
		self.switch(False)
		with self.assertRaises(frappe.PermissionError) as caught:
			self.file_for(self.back(1))
		said = str(caught.exception)
		self.assertIn("does not let a manager", said)
		self.assertIn("Ask HR", said)

	def test_switched_off_hides_the_form_in_the_month_view(self):
		self.switch(False)
		out = self.as_boss_month(self.report)
		self.assertFalse(out["can_request"], "no form where the guard refuses")
		self.assertFalse(out["on_behalf_enabled"])

	def test_switched_off_hides_the_button_on_the_team_list(self):
		self.day(self.report, self.back(1), 8)
		self.switch(False)
		out = self.as_boss_team()
		self.assertTrue(out["rows"], "the days must still be readable")
		self.assertFalse(any(r["can_raise"] for r in out["rows"]))

	def test_switched_on_the_month_view_offers_it_again(self):
		self.switch(True)
		out = self.as_boss_month(self.report)
		self.assertTrue(out["can_request"])
		self.assertTrue(out["on_behalf_enabled"])

	def test_the_manager_settings_leave_an_employees_own_day_alone(self):
		"""Neither MANAGER setting - the switch or its window - may touch what
		somebody asks about their own attendance. That is the employee window's
		job, and it is blank here."""
		self.switch(False)
		self.window(0)
		frappe.set_user(self.report_email)
		try:
			out = ac.raise_correction(self.d(1), reason="On Duty")
			day = frappe.utils.getdate(self.d(1))
			mine = ac.month(year=day.year, month=day.month)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Attendance Request", out["name"],
		                                     "employee"), self.report)
		self.assertTrue(mine["can_request"], "my own month keeps its form")
		self.assertIsNone(mine["can_request_from"], "and no window on my own day")

	# ── the screens never offer a day the guard would refuse ────────────

	def test_no_limit_means_the_month_view_hides_nothing(self):
		frappe.db.set_default(ac.MANAGER_FILING_WINDOW_KEY, "")
		out = self.as_boss_month(self.report)
		self.assertTrue(out["can_request"])
		self.assertIsNone(out["can_request_from"],
		                  "None is what the page reads as 'offer every day'")

	def test_the_month_views_boundary_is_the_one_the_guard_enforces(self):
		"""The screen's oldest day and the guard's oldest day come from one
		call. A boundary worked out twice is one that drifts, and then the page
		offers a day the server throws on."""
		self.window(2)
		boundary = self.as_boss_month(self.report)["can_request_from"]
		self.assertTrue(boundary)
		self.file_for(boundary)
		with self.assertRaises(frappe.ValidationError):
			self.file_for(add_days(boundary, -1))

	def test_the_month_view_returns_the_days_and_not_the_window(self):
		"""A real bug in the first attempt at this: the window's day count was
		assigned to the same name as the list of days, so a manager's month came
		back as a number."""
		self.window(2)
		out = self.as_boss_month(self.report)
		self.assertIsInstance(out["days"], list)
		self.assertTrue(out["days"])

	def test_the_team_list_drops_the_button_on_a_day_too_old(self):
		"""Same question, same answer: `can_raise` is about a DAY as well as a
		person, because the guard refuses by date."""
		old_day, new_day = self.back(20), self.back(1)
		self.day(self.report, old_day, 8)
		self.day(self.report, new_day, 8)
		self.window(2)
		out = self.as_boss_team(start=25)
		by_date = {r["date"]: r["can_raise"] for r in out["rows"]}
		self.assertFalse(by_date.get(old_day), "a day the guard refuses")
		self.assertTrue(by_date.get(new_day), "a day the guard accepts")

	def test_hr_gets_the_same_answer_on_both_screens(self):
		"""The disagreement found live on 18 Oct 2026: the same HR user got no
		form in the month view and a button on every row of the team list.
		Settled as direct reports only, for everybody."""
		self.day(self.report, self.back(1), 8)
		hr = self.person("Fwhrx%d" % CorrectionCase._slot, roles=("HR Manager",))[1]
		frappe.set_user(hr)
		try:
			today = frappe.utils.getdate(nowdate())
			month = ac.month(year=today.year, month=today.month, employee=self.report)
			team = ac.team_days(from_date=self.back(3), to_date=nowdate(),
			                    employee=self.report)
		finally:
			frappe.set_user("Administrator")
		self.assertFalse(month["can_request"], "HR decides, and does not raise")
		self.assertFalse(any(r["can_raise"] for r in team["rows"]),
		                 "and the team list must say the same thing")

	def test_an_incomplete_call_gets_a_sentence_not_a_crash(self):
		"""The phantom second request of 18 Oct 2026 arrived with no body at
		all, and Frappe could only answer "missing 2 required positional
		arguments" - which is the message that reached the screen."""
		frappe.set_user(self.boss_email)
		try:
			for args in ({}, {"employee": self.report},
			             {"from_date": self.back(1)}):
				with self.assertRaises(frappe.ValidationError) as caught:
					ac.raise_for_report(**args)
				self.assertIn("incomplete", str(caught.exception))
		finally:
			frappe.set_user("Administrator")

	def test_the_setting_refuses_a_value_outside_its_range(self):
		"""The endpoint HR saves it through holds the same range the server
		counts with.

		`frappe.db.commit` is stubbed out for this one test. `set_org_setting`
		commits, which would take this test's own employees and users out of
		the rollback and leave them on the site for the next run to trip over -
		which is exactly what happened the first time this was run.
		"""
		from unittest.mock import patch

		from alvoraa_portal import hr_api

		hr = self.person("Fwhr%d" % CorrectionCase._slot, roles=("HR Manager",))[1]
		frappe.set_user(hr)
		try:
			with patch("frappe.db.commit"):
				self.assertEqual(
					hr_api.set_org_setting(ac.MANAGER_FILING_WINDOW_KEY, "3"),
					{"ok": True})
				self.assertEqual(
					hr_api.get_org_setting(ac.MANAGER_FILING_WINDOW_KEY), "3")
				for bad in ("31", "-1", "2.5", "two", "999"):
					with self.assertRaises(frappe.PermissionError, msg=bad):
						hr_api.set_org_setting(ac.MANAGER_FILING_WINDOW_KEY, bad)
				self.assertEqual(
					frappe.db.get_default(ac.MANAGER_FILING_WINDOW_KEY), "3")
				# BLANK IS NOT A BAD VALUE any more - it is the default, and it
				# means no limit. It has to be settable, or a tenant that once
				# chose a window could never undo it.
				self.assertEqual(
					hr_api.set_org_setting(ac.MANAGER_FILING_WINDOW_KEY, ""),
					{"ok": True})
				self.assertIsNone(ac.manager_filing_window_days())
				# The switch beside it takes 0 or 1 and nothing else.
				for good in ("0", "1"):
					self.assertEqual(
						hr_api.set_org_setting(ac.MANAGER_ON_BEHALF_KEY, good),
						{"ok": True})
				for bad in ("", "2", "yes"):
					with self.assertRaises(frappe.PermissionError, msg=bad):
						hr_api.set_org_setting(ac.MANAGER_ON_BEHALF_KEY, bad)
		finally:
			frappe.set_user("Administrator")


class TheEmployeesFilingWindow(CorrectionCase):
	"""Slice 084: how far back a person may raise their OWN day.

	One setting, `EMPLOYEE_FILING_WINDOW_KEY`, in working days on the person's
	own holiday list. Blank is no limit and the default; 0 is today only.

	Every day is counted back from today and the shared holiday list is cleared
	near today, so a window of N reaches exactly N calendar days back and the
	arithmetic does not depend on the weekday the suite runs on. Every case
	has a non-blank setting and an employee whose joining date is OLDER than
	the boundary unless it says otherwise, or a test of "refused" would pass on
	a fixture the guard never looked at.
	"""

	def setUp(self):
		super().setUp()
		from unittest.mock import patch

		# `submit_attendance_request` and `set_org_setting` commit. A commit
		# here would take this test's people out of the rollback.
		self._commit = patch("frappe.db.commit")
		self._commit.start()
		# addCleanup, not tearDown: tearDown does not run when setUp fails, and a
		# commit left patched takes out every later test file in the same CI part
		# (ALV-747). test_late_minutes_017 and test_levels_177 do it this way too.
		self.addCleanup(self._commit.stop)
		tag = CorrectionCase._slot
		self.emp, self.email = self.person("Ewin%d" % tag, roles=("Employee",))
		self._saved = frappe.db.get_default(ac.EMPLOYEE_FILING_WINDOW_KEY)
		self._saved_mgr = frappe.db.get_default(ac.MANAGER_FILING_WINDOW_KEY)
		frappe.db.delete("Holiday", {"parent": self.holidays,
		                             "holiday_date": [">=", add_days(nowdate(), -40)]})

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.set_default(ac.EMPLOYEE_FILING_WINDOW_KEY, self._saved or "")
		frappe.db.set_default(ac.MANAGER_FILING_WINDOW_KEY, self._saved_mgr or "")
		super().tearDown()

	def window(self, days):
		frappe.db.set_default(ac.EMPLOYEE_FILING_WINDOW_KEY, str(days))

	def back(self, i):
		return add_days(nowdate(), -i)

	def joined(self, date):
		frappe.db.set_value("Employee", self.emp, "date_of_joining", date)

	def count(self):
		return frappe.db.count(ac.REQUEST, {"employee": self.emp})

	def by(self, route, from_date, to_date=None, email=None, employee=None):
		"""Raise a request by one of the three ways in, as the employee."""
		from alvoraa_portal import hr_api

		to_date = to_date or from_date
		frappe.set_user(email or self.email)
		try:
			if route == "a":
				return ac.raise_correction(from_date, to_date, reason="On Duty")
			if route == "b":
				return hr_api.submit_attendance_request(from_date, to_date, "On Duty")
			return frappe.get_doc({
				"doctype": ac.REQUEST, "employee": employee or self.emp,
				"company": self.company, "from_date": from_date, "to_date": to_date,
				"reason": "On Duty", "alvoraa_review_status": "Waiting",
			}).insert()
		finally:
			frappe.set_user("Administrator")

	def refused(self, route, from_date, to_date=None, **kw):
		before = self.count()
		with self.assertRaises(frappe.ValidationError) as caught:
			self.by(route, from_date, to_date, **kw)
		self.assertEqual(self.count(), before, "a refused request leaves no row")
		return str(caught.exception)

	def say(self, date):
		return frappe.utils.formatdate(date, "EEE d MMM")

	# ── the setting ───────────────────────────────────────────────────

	def test_the_readers_keep_blank_and_zero_apart(self):
		frappe.db.set_default(ac.EMPLOYEE_FILING_WINDOW_KEY, "")
		self.assertIsNone(ac.employee_filing_window_days())
		self.assertEqual(ac.employee_filing_from(self.emp), (None, None))
		self.window(0)
		self.assertEqual(ac.employee_filing_window_days(), 0,
		                 "a stored zero is today only, not the unset answer")
		self.assertEqual(ac.employee_filing_from(self.emp)[0], nowdate())

	def test_the_two_windows_never_read_each_other(self):
		self.window(3)
		frappe.db.set_default(ac.MANAGER_FILING_WINDOW_KEY, "")
		self.assertIsNone(ac.manager_filing_window_days())
		self.assertEqual(ac.employee_filing_window_days(), 3)
		frappe.db.set_default(ac.MANAGER_FILING_WINDOW_KEY, "0")
		self.assertEqual(ac.employee_filing_window_days(), 3)

	def test_hr_can_set_a_number_and_can_clear_it_again(self):
		"""The blank-value trap: leave the one line in `set_org_setting` as it
		was and HR could set a limit and never remove it."""
		from alvoraa_portal import hr_api

		hr = self.person("Ewhr%d" % CorrectionCase._slot, roles=("HR Manager",))[1]
		frappe.set_user(hr)
		try:
			for v in ("0", "3", "30"):
				hr_api.set_org_setting(ac.EMPLOYEE_FILING_WINDOW_KEY, v)
				self.assertEqual(frappe.db.get_default(ac.EMPLOYEE_FILING_WINDOW_KEY), v)
				self.assertEqual(ac.employee_filing_window_days(), int(v))
			hr_api.set_org_setting(ac.EMPLOYEE_FILING_WINDOW_KEY, "3")
			for bad in ("31", "-1", "3 ", "abc", "999", "1.5"):
				with self.assertRaises(frappe.PermissionError, msg=bad):
					hr_api.set_org_setting(ac.EMPLOYEE_FILING_WINDOW_KEY, bad)
			self.assertEqual(frappe.db.get_default(ac.EMPLOYEE_FILING_WINDOW_KEY), "3")
			self.assertEqual(hr_api.set_org_setting(ac.EMPLOYEE_FILING_WINDOW_KEY, ""),
			                 {"ok": True})
			self.assertIsNone(ac.employee_filing_window_days())
			self.assertEqual(hr_api.set_org_setting(ac.EMPLOYEE_FILING_WINDOW_KEY, "0"),
			                 {"ok": True, "today": nowdate()},
			                 "the save line for 0 names today, from the server")
		finally:
			frappe.set_user("Administrator")
		# And once cleared, the employee can raise an old day again.
		frappe.db.set_default(ac.EMPLOYEE_FILING_WINDOW_KEY, "")
		for i, route in enumerate("abc"):
			self.assertTrue(self.by(route, self.back(40 + i * 3)))

	def test_a_plain_employee_cannot_save_or_read_the_setting(self):
		from alvoraa_portal import hr_api

		frappe.set_user(self.email)
		try:
			with self.assertRaises(frappe.PermissionError):
				hr_api.set_org_setting(ac.EMPLOYEE_FILING_WINDOW_KEY, "3")
			with self.assertRaises(frappe.PermissionError):
				hr_api.get_org_setting(ac.EMPLOYEE_FILING_WINDOW_KEY)
		finally:
			frappe.set_user("Administrator")
		self.assertIsNone(ac.employee_filing_window_days())

	# ── the guard, by each way in ─────────────────────────────────────

	def test_blank_changes_nothing_on_any_route(self):
		self.assertIsNone(ac.employee_filing_window_days())
		for i, route in enumerate("abc"):
			self.assertTrue(self.by(route, self.back(60 + i * 3)))

	def test_every_route_refuses_an_old_day_and_names_the_date_and_hr(self):
		self.window(3)
		boundary = self.back(3)
		for i, route in enumerate("abc"):
			said = self.refused(route, self.back(20 + i * 3))
			self.assertIn("older than your organisation lets you raise yourself", said)
			self.assertIn(self.say(boundary), said, route)
			self.assertIn("working days on this person's own holiday list", said)
			self.assertIn("tell HR which day it was and why", said)

	def test_a_refusal_is_dates_and_fixed_words_and_is_not_logged(self):
		"""PRIV-2, PRIV-4: nothing about the person in the sentence, and no
		record that a refusal happened."""
		from unittest.mock import patch

		self.window(3)
		name = frappe.db.get_value("Employee", self.emp, "employee_name")
		with patch("hrms.alvoraa_hr_core.access.log_refusal") as log_refusal, \
		     patch("frappe.log_error") as log_error:
			said = [self.refused(r, self.back(20)) for r in "abc"]
		for text in said:
			self.assertNotIn(self.emp, text)
			self.assertNotIn(name, text)
			self.assertNotIn(self.holidays, text)
			self.assertNotIn(self.company, text)
		log_refusal.assert_not_called()
		log_error.assert_not_called()

	def test_the_boundary_day_is_allowed_and_the_day_before_is_not(self):
		self.window(3)
		for i, route in enumerate("abc"):
			boundary = self.back(3 + i * 40)   # a different day each time: no overlap
			self.window(3 + i * 40)
			self.assertTrue(self.by(route, boundary))
			self.refused(route, add_days(boundary, -1))

	def test_a_range_that_starts_too_early_is_refused_whole(self):
		self.window(3)
		for route in "abc":
			said = self.refused(route, self.back(10), nowdate())
			self.assertIn(self.say(self.back(3)), said)

	def test_zero_means_today_only(self):
		self.window(0)
		said = self.refused("a", self.back(1))
		self.assertIn(self.say(nowdate()), said)
		self.assertTrue(self.by("a", nowdate()))

	def test_a_holiday_pushes_the_boundary_further_back(self):
		"""One counter, the manager's. A day the employee's list shuts does not
		use the window up."""
		self.window(3)
		self.refused("a", self.back(4))
		hl = frappe.get_doc("Holiday List", self.holidays)
		hl.append("holidays", {"holiday_date": self.back(1), "description": "Closed"})
		hl.save(ignore_permissions=True)
		self.assertEqual(ac.employee_filing_from(self.emp)[0], self.back(4))
		self.assertTrue(self.by("a", self.back(4)))

	def test_no_holiday_list_counts_calendar_days_and_says_so(self):
		from unittest.mock import patch

		self.window(5)
		with patch.object(ac, "holiday_list_for", return_value=None):
			earliest, basis = ac.employee_filing_from(self.emp)
		self.assertEqual(earliest, self.back(5))
		self.assertIn("calendar days", basis)

	def test_a_future_end_is_not_limited(self):
		self.window(3)
		self.assertTrue(self.by("a", self.back(1), add_days(nowdate(), 5)))

	# ── editing a draft's dates, and the employee field ───────────────

	def test_moving_a_draft_back_is_refused_and_the_old_dates_stay(self):
		"""The Employee role may write a draft. Raise today, then move it six
		months back: only a hook on `validate` stops that."""
		self.window(3)
		out = self.by("a", nowdate())
		frappe.set_user(self.email)
		try:
			doc = frappe.get_doc(ac.REQUEST, out["name"])
			doc.from_date = self.back(180)
			with self.assertRaises(frappe.ValidationError):
				doc.save()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(str(frappe.db.get_value(ac.REQUEST, out["name"], "from_date")),
		                 nowdate())

	def test_putting_your_own_name_on_somebody_elses_old_draft_is_refused(self):
		"""The hook also fires when `employee` changes, or an old-dated draft
		could be taken over by editing that one field."""
		self.window(3)
		other, _email = self.person("Ewoth%d" % CorrectionCase._slot, roles=("Employee",))
		old = frappe.get_doc({
			"doctype": ac.REQUEST, "employee": other, "company": self.company,
			"from_date": self.back(30), "to_date": self.back(30),
			"reason": "On Duty", "alvoraa_review_status": "Waiting"}).insert()
		frappe.set_user(self.email)
		try:
			doc = frappe.get_doc(ac.REQUEST, old.name)
			doc.employee = self.emp
			with self.assertRaises(frappe.ValidationError):
				doc.save()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(ac.REQUEST, old.name, "employee"), other)

	def test_editing_only_the_explanation_of_an_old_draft_still_works(self):
		"""A draft raised under a wider window, then HR tightens it. The person
		may still fix a typo, and HR may still decide it."""
		out = self.by("a", self.back(30))
		self.window(3)
		frappe.set_user(self.email)
		try:
			doc = frappe.get_doc(ac.REQUEST, out["name"])
			doc.explanation = "Corrected a typo"
			doc.save()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(ac.REQUEST, out["name"], "explanation"),
		                 "Corrected a typo")

	# ── the joining day ───────────────────────────────────────────────

	def test_the_joining_day_is_allowed_on_its_own_and_only_that(self):
		self.window(3)
		self.joined(self.back(10))
		for route in "abc":
			frappe.db.delete(ac.REQUEST, {"employee": self.emp})
			self.assertTrue(self.by(route, self.back(10)), route)
		frappe.db.delete(ac.REQUEST, {"employee": self.emp})   # else Frappe's overlap check answers first
		for route in "abc":
			said = self.refused(route, self.back(10), nowdate())
			self.assertIn("Your joining day, %s, can be asked about on its own" %
			              self.say(self.back(10)), said)
			self.assertIn("older than %s" % self.say(self.back(3)), said)
			said = self.refused(route, self.back(9))
			self.assertIn("older than your organisation lets you raise yourself", said)
			self.assertIn("The one exception is your joining day, %s." %
			              self.say(self.back(10)), said)

	def test_a_blank_joining_date_gives_no_exception_and_does_not_crash(self):
		# The month page needs a day older than the window. On the 1st or 2nd of a
		# month there is none, so "today" is pinned to the 20th of last month: that
		# month always has 16 days before the window. (ALV-512)
		first_of_this = frappe.utils.get_first_day(nowdate())
		pinned = add_days(frappe.utils.get_first_day(add_days(first_of_this, -1)), 19)
		with today_is(pinned):
			self.window(3)
			self.joined(None)
			for route in "abc":
				said = self.refused(route, self.back(10))
				self.assertNotIn("joining", said)
			month = self.as_me_month()
			self.assertNotIn("joined_on", month)
			self.assertTrue(any(d.get("own_window") == "outside" for d in month["days"]))

	def test_whatever_the_caller_sends_the_joining_date_comes_from_the_employee(self):
		"""The endpoints take no joining date, and a made-up one is ignored."""
		self.window(3)
		self.joined(self.back(10))
		frappe.set_user(self.email)
		try:
			with self.assertRaises(TypeError):
				ac.raise_correction(self.back(9), reason="On Duty", date_of_joining=self.back(9))
		finally:
			frappe.set_user("Administrator")
		self.refused("a", self.back(9))

	def test_a_leaver_is_refused_before_the_window_is_asked(self):
		self.window(3)
		frappe.db.set_value("Employee", self.emp, "status", "Left")
		frappe.set_user(self.email)
		try:
			with self.assertRaises(frappe.PermissionError):
				ac.raise_correction(self.back(1), reason="On Duty")
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.count(), 0)

	# ── who is bound, and who is not ──────────────────────────────────

	def test_hr_is_bound_on_their_own_day_and_free_for_everybody_elses(self):
		self.window(3)
		hr, hr_email = self.person("Ewhrb%d" % CorrectionCase._slot,
		                           roles=("HR Manager", "Employee"))
		before = frappe.db.count(ac.REQUEST, {"employee": hr})
		for route in "ac":
			with self.assertRaises(frappe.ValidationError):
				self.by(route, self.back(20), email=hr_email, employee=hr)
		self.assertEqual(frappe.db.count(ac.REQUEST, {"employee": hr}), before)
		# HR raising for ANOTHER person, a year back, by the Desk route.
		frappe.set_user(hr_email)
		try:
			doc = frappe.get_doc({
				"doctype": ac.REQUEST, "employee": self.emp, "company": self.company,
				"from_date": self.back(300), "to_date": self.back(300),
				"reason": "On Duty", "alvoraa_review_status": "Waiting"}).insert()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(doc.employee, self.emp)

	def test_the_manager_window_does_not_bind_the_employee_and_vice_versa(self):
		frappe.db.set_default(ac.MANAGER_FILING_WINDOW_KEY, "0")
		self.window(3)
		self.assertTrue(self.by("a", self.back(3)), "the manager's 0 is not mine")
		frappe.db.set_default(ac.MANAGER_FILING_WINDOW_KEY, "")
		self.assertIsNone(ac.manager_filing_window_days())

	def test_the_hook_is_registered_on_validate(self):
		"""The pin: the guard lives on `validate`, so a drafted request's dates
		are checked when they change. A hook on `before_insert` alone is how
		the draft-edit hole would reopen."""
		hooks = frappe.get_hooks("doc_events")["Attendance Request"]
		self.assertIn("alvoraa_portal.attendance_correction.refuse_own_day_outside_window",
		              hooks["validate"])
		self.assertNotIn("alvoraa_portal.attendance_correction.refuse_own_day_outside_window",
		                 hooks.get("before_insert"))

	# ── what the screens are told ─────────────────────────────────────

	def as_me_month(self, employee=None, email=None):
		today = frappe.utils.getdate(nowdate())
		frappe.set_user(email or self.email)
		try:
			return ac.month(year=today.year, month=today.month, employee=employee)
		finally:
			frappe.set_user("Administrator")

	def test_my_month_carries_the_boundary_a_flag_per_old_day_and_my_joining_day(self):
		self.window(3)
		self.joined(self.back(10))
		month = self.as_me_month()
		self.assertEqual(month["can_request_from"], self.back(3))
		self.assertIn("working days", month["can_request_basis"])
		self.assertEqual(month["joined_on"], self.back(10))
		by_date = {d["date"]: d.get("own_window") for d in month["days"]}
		old = [d for d in by_date if d < self.back(3)]
		if not old:
			self.skipTest("the first of the month is inside the window today")
		for d in old:
			self.assertEqual(by_date[d], "joining" if d == self.back(10) else "outside", d)
		for d in by_date:
			if d >= self.back(3):
				self.assertIsNone(by_date[d], "an open day carries no key")

	def test_with_no_limit_my_month_carries_nothing_new(self):
		month = self.as_me_month()
		self.assertIsNone(month["can_request_from"])
		self.assertNotIn("joined_on", month)
		self.assertFalse(any("own_window" in d for d in month["days"]))

	def test_somebody_reading_my_month_gets_no_joining_date_and_no_flags(self):
		"""PRIV-3. HR reads a person's month, a manager reads a report's: the
		joining date and the employee boundary are for the person themselves."""
		self.window(3)
		self.joined(self.back(10))
		month = self.as_me_month(employee=self.emp, email="Administrator")
		self.assertFalse(month["is_self"])
		self.assertNotIn("joined_on", month)
		self.assertFalse(any("own_window" in d for d in month["days"]))
		self.assertIsNone(month["can_request_from"])
		# The manager is the reader who DOES get a boundary - their own - and
		# must still get nothing of the employee's.
		boss, boss_email = self.person("Ewboss%d" % CorrectionCase._slot, roles=("Employee",))
		frappe.db.set_value("Employee", self.emp, "reports_to", boss)
		frappe.db.set_default(ac.MANAGER_FILING_WINDOW_KEY, "5")
		month = self.as_me_month(employee=self.emp, email=boss_email)
		self.assertFalse(month["is_self"])
		self.assertEqual(month["can_request_from"], self.back(5), "the manager's own boundary")
		self.assertNotIn("joined_on", month)
		self.assertFalse(any("own_window" in d for d in month["days"]))

	def test_the_request_page_is_told_the_boundary_and_the_joining_day(self):
		from alvoraa_portal import hr_api

		def history():
			frappe.set_user(self.email)
			try:
				return hr_api.get_requests_history()
			finally:
				frappe.set_user("Administrator")

		self.assertNotIn("att_window", history(), "no limit, no block")
		self.window(3)
		self.joined(self.back(10))
		w = history()["att_window"]
		self.assertEqual(w["from"], self.back(3))
		self.assertEqual(w["joined_on"], self.back(10))
		self.assertIn("working days", w["basis"])
		self.joined(self.back(2))
		self.assertNotIn("joined_on", history()["att_window"],
		                 "a joining day inside the window is no exception")

	def test_the_screens_and_the_refusal_name_the_same_day(self):
		"""One function: the month's boundary, the history's boundary and the
		date inside the refusal are the same day."""
		from alvoraa_portal import hr_api

		self.window(3)
		frappe.set_user(self.email)
		try:
			hist = hr_api.get_requests_history()["att_window"]["from"]
		finally:
			frappe.set_user("Administrator")
		month = self.as_me_month()["can_request_from"]
		self.assertEqual(hist, month)
		for route in "abc":
			self.assertIn(self.say(month), self.refused(route, self.back(20)))

	def test_blank_costs_no_holiday_or_employee_read_and_a_long_list_costs_no_more(self):
		"""OPS-1, OPS-2, OPS-7. Blank returns before any holiday or employee
		read; a limit costs the same statements for a long holiday list as for
		a short one."""
		from alvoraa_portal.tests.test_scale_flatness_044 import _Spy

		blank = frappe.new_doc(ac.REQUEST)
		blank.update({"employee": self.emp, "from_date": self.back(30),
		              "to_date": self.back(30)})
		with _Spy() as spy:
			ac.refuse_own_day_outside_window(blank)
		self.assertFalse([q for q in spy.statements if "tabHoliday" in q or "tabEmployee" in q],
		                 "no limit: no holiday and no employee read")

		self.window(3)

		def month_statements():
			self.as_me_month()                       # warm
			with _Spy() as spy:
				self.as_me_month()
			return len(spy.statements)

		short = month_statements()
		hl = frappe.get_doc("Holiday List", self.holidays)
		for i in range(300):         # distinct days: Frappe refuses a date twice
			hl.append("holidays", {"holiday_date": add_days(nowdate(), 20 + i),
			                       "description": "Future closure"})
		hl.save(ignore_permissions=True)
		self.assertEqual(month_statements(), short,
		                 "a month costs the same with 300 more holiday rows")

	def test_the_boundary_is_not_in_the_portal_context(self):
		"""OPS-9: `get_portal_context` is cached and open to guests."""
		from alvoraa_portal import hr_api

		self.window(3)
		frappe.set_user(self.email)
		try:
			ctx = hr_api.get_portal_context()
		finally:
			frappe.set_user("Administrator")
		self.assertNotIn(ac.EMPLOYEE_FILING_WINDOW_KEY, str(ctx))
		self.assertNotIn(self.back(3), str(ctx))
