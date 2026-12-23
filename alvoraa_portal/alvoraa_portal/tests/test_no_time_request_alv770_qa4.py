"""ALV-770 (slice 203), independent QA round 4: the range and unmarked-day rule, the employee's two corrected times on
Not right (before and after approval), and the false-refusal hunt. Same fixture as test_no_time_request_alv770_qa.py."""

import json

import frappe
from frappe.utils import add_days

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import held_day, punch_fix
from alvoraa_portal.tests import test_punch_fix_087 as base

REQUEST = "Attendance Request"
CHECKIN = "Employee Checkin"
ATT = "Attendance"
RANGE_WORDS = "a day in it has no punches"
FILING = "This day has no punches, so HR needs the times."


def setUpModule():
	base.setUpModule()


class Round4(base.PunchFixCase):
	def as_user(self, user, fn):
		frappe.set_user(user)
		try:
			return fn()
		finally:
			frappe.set_user("Administrator")

	def absent_day(self):
		return self.day_of([], status="Absent", in_time=False)

	def mark(self, day, status, with_scans=False):
		"""A submitted Attendance row for `day`, as the auto-marking leaves it (Administrator, no in time unless scanned)."""
		if with_scans:
			for t, k in (("09:00", "IN"), ("18:00", "OUT")):
				frappe.get_doc({"doctype": CHECKIN, "employee": self.emp, "log_type": k, "time": "%s %s:00" % (day, t)}).insert(ignore_permissions=True)
		doc = frappe.get_doc({"doctype": ATT, "employee": self.emp, "company": self.h.company, "attendance_date": day,
		                      "status": status, "shift": base.hd.SHIFT,
		                      "in_time": ("%s 09:00:00" % day) if with_scans else None})
		doc.insert(ignore_permissions=True)
		doc.submit()
		return doc.name

	def ask(self, from_date, to_date, reason="Marked Absent by Mistake", by=None):
		def go():
			return ac.raise_correction(str(from_date), str(to_date), reason, "Mispunch")
		return self.as_user(by or self.emp_user, go)

	def send(self, times, day=None):
		return self.as_user(self.emp_user, lambda: punch_fix.send(day or self.day, json.dumps(times), None, "forgot to scan"))

	def hr_two(self, t=("09:05", "18:00")):
		def go():
			d = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
			                    "reason": "Forgot to Punch In", "explanation": "Gate log", "alvoraa_missing_time": t[0],
			                    punch_fix.SECOND: t[1], "alvoraa_review_status": "Waiting"})
			d.insert(ignore_permissions=True)
			return d.name
		return self.as_user(self.hr, go)

	def counting(self, att=None):
		return sorted((str(c.time)[11:16], c.log_type, c.get(punch_fix.ADDED))
		              for c in frappe.get_all(CHECKIN, filters={"employee": self.emp, "skip_auto_attendance": 0,
		                                                        "time": ("between", [self.day + " 00:00:00", self.day + " 23:59:59"])},
		                                      fields=["time", "log_type", punch_fix.ADDED]))

	def dayrow(self, att):
		return frappe.db.get_value(ATT, att, ["status", "working_hours", "alvoraa_held", "attendance_request"], as_dict=True)

	# ── D3: the range, each day looked at ───────────────────────────────────
	def test_R1_a_range_with_scans_on_day_one_and_no_scan_on_day_two_is_refused_with_the_range_sentence(self):
		"""Fails if the loop looks only at the first day (the engineer's own QA28 does not)."""
		self.mark(self.day, "Present", with_scans=True)
		day2 = add_days(self.day, 1)
		self.mark(day2, "Absent")
		text = self.refused(lambda: self.ask(self.day, day2), RANGE_WORDS)
		print("R1 sentence:", text)
		self.assertFalse(frappe.db.exists(REQUEST, {"employee": self.emp}))

	def test_R2_a_range_whose_days_all_have_scans_is_not_refused(self):
		"""Control: no false refusal when every day has punches."""
		self.mark(self.day, "Present", with_scans=True)
		day2 = add_days(self.day, 1)
		for t, k in (("09:00", "IN"), ("18:00", "OUT")):
			frappe.get_doc({"doctype": CHECKIN, "employee": self.emp, "log_type": k, "time": "%s %s:00" % (day2, t)}).insert(ignore_permissions=True)
		doc = frappe.get_doc({"doctype": ATT, "employee": self.emp, "company": self.h.company, "attendance_date": day2,
		                      "status": "Present", "shift": base.hd.SHIFT, "in_time": "%s 09:00:00" % day2})
		doc.insert(ignore_permissions=True)
		doc.submit()
		self.assertTrue(self.ask(self.day, day2)["name"])

	def test_R3_a_day_with_no_attendance_row_is_refused_for_the_employees_own_no_time_request(self):
		self.assertFalse(frappe.db.exists(ATT, {"employee": self.emp, "attendance_date": self.day}))
		# Round 5 (engineer): the day is not marked yet; the old "Ask HR" words were misleading.
		self.refused(lambda: self.ask(self.day, self.day), "This day has not been marked yet. You can fix it once it has.")

	# ── item 4: false-refusal hunt (each prints the exact sentence) ──────────
	def test_R4_a_range_over_a_weekly_off_with_no_row_between_two_worked_days(self):
		"""Worked Fri and Sun with scans, Saturday off with no Attendance row. Reason Marked Absent by Mistake, no time.
		Round 5 (engineer): Saturday is now really on the employee's holiday list, and the request is FILED, not refused.
		This pinned the false refusal before; it now pins the right behaviour. Without the holiday it is still refused."""
		d1, d2, d3 = self.day, add_days(self.day, 1), add_days(self.day, 2)
		self.mark(d1, "Present", with_scans=True)
		self.mark(d3, "Present", with_scans=True)
		self.refused(lambda: self.ask(d1, d3), RANGE_WORDS)
		from alvoraa_portal.tests.test_attendance_correction import _holiday_list
		name = _holiday_list(self.h.company)
		hl = frappe.get_doc("Holiday List", name)
		hl.append("holidays", {"holiday_date": d2, "description": "Weekly off", "weekly_off": 1})
		hl.save(ignore_permissions=True)
		self.addCleanup(lambda: frappe.db.delete("Holiday", {"parent": name, "holiday_date": d2}))
		frappe.clear_cache()
		out = self.ask(d1, d3)
		self.assertTrue(out["name"])

	def test_R5_a_future_day_with_no_row(self):
		future = add_days(frappe.utils.nowdate(), 3)
		try:
			self.ask(future, future)
			print("R5 future day: FILED")
		except frappe.ValidationError as e:
			print("R5 future day: REFUSED:", str(e))

	def test_R6_a_recent_day_not_yet_marked_and_today_before_the_hourly_job(self):
		yesterday = add_days(frappe.utils.nowdate(), -1)
		self.assertFalse(frappe.db.exists(ATT, {"employee": self.emp, "attendance_date": yesterday}))
		# Round 5 (engineer): the day is not marked yet, so the person is told that, not "Ask HR".
		self.refused(lambda: self.ask(yesterday, yesterday), "This day has not been marked yet. You can fix it once it has.")
		# today: the fixture's today is a listed holiday, so the stock holiday check speaks first; ask the rule itself
		doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": frappe.utils.nowdate(),
		                      "to_date": frappe.utils.nowdate(), "reason": "Other"})
		print("R6 today, no row yet: the rule says refuse =", punch_fix._no_time_on_no_punch_day(doc))

	def test_R6b_a_future_day_typed_in_by_hr_on_the_desk(self):
		future = add_days(frappe.utils.nowdate(), 3)

		def go():
			frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": future, "to_date": future, "reason": "Other",
			                "explanation": "planned", "alvoraa_review_status": "Waiting"}).insert(ignore_permissions=True)
		try:
			self.as_user(self.hr, go)
			print("R6b future day by HR: FILED")
		except frappe.ValidationError as e:
			print("R6b future day by HR: REFUSED:", str(e))

	def test_R7_a_day_on_approved_leave_is_not_refused(self):
		"""An On Leave row (what an approved leave leaves), no scans. A no-time request on it is not refused by this rule."""
		self.mark(self.day, "On Leave")
		try:
			out = self.ask(self.day, self.day)
			print("R7 on leave: FILED", out["name"])
		except frappe.ValidationError as e:
			print("R7 on leave: REFUSED:", str(e))
			self.assertNotIn("HR needs the times", str(e))

	def test_R8_a_managers_range_with_a_096_reason_over_unmarked_and_absent_days_still_goes(self):
		"""The slice 096 bulk send: the stamped manager door, range, reason in the six. Two Absent days and one with no row."""
		boss_login = self.h._login("boss", ("Employee",))
		boss = self.h._employee("Boss", boss_login)
		worker = frappe.get_doc("Employee", self.emp)
		worker.reports_to = boss
		worker.save(ignore_permissions=True)
		frappe.clear_cache()
		self.mark(self.day, "Absent")
		d3 = add_days(self.day, 2)       # day 2 has no row
		self.mark(d3, "Absent")
		out = self.as_user(boss_login, lambda: ac.raise_for_report(
			self.emp, self.day, to_date=d3, reason="Marked Absent by Mistake", explanation="I saw them"))
		self.assertTrue(out["name"])
		frappe.db.set_value("Company", self.h.company, held_day.PROOF_FIX, 0, update_modified=False)
		self.decide(out["name"])
		self.assertEqual(frappe.db.get_value(REQUEST, out["name"], "docstatus"), 1)

	def test_R9_a_manager_acting_for_a_report_with_other_and_no_time_on_a_no_scan_day(self):
		"""Slice 191 door with a reason outside the six: refused, with the sentence below. With On Duty it files."""
		boss_login = self.h._login("boss", ("Employee",))
		boss = self.h._employee("Boss", boss_login)
		worker = frappe.get_doc("Employee", self.emp)
		worker.reports_to = boss
		worker.save(ignore_permissions=True)
		frappe.clear_cache()
		self.absent_day()
		try:
			self.as_user(boss_login, lambda: ac.raise_for_report(self.emp, self.day, reason="Other", explanation="x"))
			print("R9 manager Other no time: FILED")
		except frappe.ValidationError as e:
			print("R9 manager Other no time: REFUSED:", str(e))
		self.assertTrue(self.as_user(boss_login, lambda: ac.raise_for_report(self.emp, self.day, reason="On Duty", explanation="x"))["name"])

	# ── D4: Not right with both corrected times ──────────────────────────────
	def not_right(self, name, t1, t2, reason="My real times"):
		return self.as_user(self.emp_user, lambda: punch_fix.confirm(name, 0, reason, t1, t2))

	def test_R10_before_approval_both_corrected_times_replace_hrs_request_and_only_the_employees_punches_land(self):
		att, _n = self.absent_day()
		hr = self.hr_two()
		out = self.not_right(hr, "09:30", "17:30")
		rep = out["replacement"]
		self.assertTrue(rep)
		self.assertEqual(frappe.db.get_value(REQUEST, hr, "alvoraa_review_status"), "Declined")
		new = frappe.get_doc(REQUEST, rep)
		self.assertEqual((punch_fix._hhmm_t(new.alvoraa_missing_time), punch_fix._hhmm_t(new.get(punch_fix.SECOND))), ("09:30", "17:30"))
		self.assertEqual(new.owner, self.emp_user)
		self.assertEqual(self.counting(), [], "nothing on the day while the replacement waits")
		self.assertEqual(self.dayrow(att).status, "Absent")
		self.refused(lambda: self.decide(rep, by=self.emp_user))             # the raiser cannot approve
		self.refused(lambda: self.decide(hr, by=self.h.hr2))                  # HR's declined request cannot be approved
		self.decide(rep, by=self.h.hr2)
		self.assertEqual([(a, b) for a, b, c in self.counting()], [("09:30", "IN"), ("17:30", "OUT")])
		self.assertEqual({c for a, b, c in self.counting()}, {rep})
		d = self.dayrow(att)
		self.assertEqual((d.status, d.alvoraa_held), ("Present", 0))
		self.assertAlmostEqual(float(d.working_hours), 8.0, places=2)

	def test_R11_after_approval_the_day_keeps_hrs_punches_until_the_replacement_is_approved_then_only_the_employees_count(self):
		att, _n = self.absent_day()
		hr = self.hr_two()
		self.decide(hr, by=self.h.hr2)
		self.assertEqual([(a, b) for a, b, c in self.counting()], [("09:05", "IN"), ("18:00", "OUT")])
		out = self.not_right(hr, "09:30", "17:30")
		rep = out["replacement"]
		self.assertTrue(rep)
		self.assertEqual(frappe.db.get_value(REQUEST, hr, "docstatus"), 1, "HR's approved request stays approved")
		# while the replacement waits: HR's two punches count, none of the employee's, nothing doubled, not held
		self.assertEqual(self.counting(), [("09:05", "IN", hr), ("18:00", "OUT", hr)])
		d = self.dayrow(att)
		self.assertEqual((d.status, d.alvoraa_held, d.attendance_request), ("Present", 0, hr))
		self.assertAlmostEqual(float(d.working_hours), 8.917, places=2)
		# approve it: HR's punches are set aside (kept, not deleted), the employee's two count
		self.decide(rep, by=self.h.hr2)
		self.assertEqual([(a, b) for a, b, c in self.counting()], [("09:30", "IN"), ("17:30", "OUT")])
		self.assertEqual({c for a, b, c in self.counting()}, {rep})
		aside = frappe.get_all(CHECKIN, filters={punch_fix.ADDED: hr}, fields=["skip_auto_attendance", punch_fix.ASIDE])
		self.assertEqual(len(aside), 2)
		self.assertTrue(all(a.skip_auto_attendance and a[punch_fix.ASIDE] == hr for a in aside), aside)   # the aside link names the request that was taken back (the undo record)
		d = self.dayrow(att)
		self.assertEqual((d.status, d.alvoraa_held, d.attendance_request), ("Present", 0, rep))
		self.assertAlmostEqual(float(d.working_hours), 8.0, places=2)
		self.assertEqual(len(frappe.get_all(CHECKIN, filters={"employee": self.emp, "skip_auto_attendance": 0,
		                                                       "time": ("between", [self.day + " 00:00:00", self.day + " 23:59:59"])})), 2,
		                 "no double set of counting punches")

	def test_R12_after_approval_a_declined_replacement_leaves_the_day_as_hr_approved_it(self):
		att, _n = self.absent_day()
		hr = self.hr_two()
		self.decide(hr, by=self.h.hr2)
		rep = self.not_right(hr, "09:30", "17:30")["replacement"]
		self.as_user(self.h.hr2, lambda: ac.decide(rep, 0, "Not clear", None))
		self.assertEqual(self.counting(), [("09:05", "IN", hr), ("18:00", "OUT", hr)])
		d = self.dayrow(att)
		self.assertEqual((d.status, d.alvoraa_held, d.attendance_request), ("Present", 0, hr))

	def test_R13_not_right_refusals_one_time_no_time_same_times_outside_window_and_nothing_changes(self):
		att, _n = self.absent_day()
		hr = self.hr_two()
		for args, words in (
				(("09:30", None), "two times"), ((None, None), "Enter the time first"), (("09:30", ""), "two times"),
				(("09:05", "18:00"), "Those are the times that were sent"), (("04:30", "17:30"), "punch window"),
				(("17:30", "17:30"), "minutes of each other")):
			self.refused(lambda: self.not_right(hr, *args), words)
		self.assertEqual(frappe.db.get_value(REQUEST, hr, "alvoraa_review_status"), "Waiting")
		self.assertEqual(frappe.db.count(REQUEST, {"employee": self.emp, "alvoraa_replaces": hr}), 0)
		# the same refusals hold after approval, and the approved day is untouched
		self.decide(hr, by=self.h.hr2)
		self.refused(lambda: self.not_right(hr, "09:30", None), "two times")
		self.refused(lambda: self.not_right(hr, "09:05", "18:00"), "Those are the times that were sent")
		self.assertEqual(self.counting(), [("09:05", "IN", hr), ("18:00", "OUT", hr)])

	def test_R14_not_right_on_a_one_time_request_still_takes_one_time(self):
		"""Control: a one-time HR request on a day with one scan is answered with one time, as before."""
		self.day_of([("09:00", "IN")], status="Held")
		name = self.fix(time="18:00", by=self.hr)
		out = self.as_user(self.emp_user, lambda: punch_fix.confirm(name, 0, "I left at 17:45", "17:45"))
		self.assertTrue(out["replacement"])

	def test_R15_employee_sends_two_times_normally_after_the_edit_to_the_repeat_rule(self):
		"""The one-line change to 'two times were already sent': a second two-time request on the same day is still refused."""
		self.absent_day()
		first = self.send(["09:05", "18:00"])
		self.decide(first["name"], by=self.h.hr2)
		self.refused(lambda: self.send(["09:10", "17:50"]))

	# ── D6: HR / System Manager / Administrator at filing ────────────────────
	def test_R16_hr_system_manager_and_administrator_are_refused_at_filing_with_the_person_sentence(self):
		self.absent_day()
		sm = self.h._login("smr4", ("System Manager",))
		for who in (self.hr, sm, "Administrator"):
			def go():
				frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
				                "reason": "Other", "explanation": "Desk", "alvoraa_review_status": "Waiting"}).insert(ignore_permissions=True)
			self.refused(lambda: self.as_user(who, go), "Add the times the person came in and left")
		self.assertFalse(frappe.db.exists(REQUEST, {"employee": self.emp}))
