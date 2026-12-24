"""ALV-770 (slice 203): a day with no punch takes two times from the person, and a missed-punch request
with no time can no longer be approved into a Held, 0-hour day.

Fixture shift 09:00-18:00 from the 085 tests. The day is marked Absent with no punch at all, as the
auto-marking leaves it. Every refusal has a control beside it showing the same act works where it should.
"""

import json
from unittest import mock

import frappe

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import held_day, punch_fix
from alvoraa_portal.tests import test_punch_fix_087 as base

REQUEST = "Attendance Request"

FILING = ("This day has no punches, so HR needs the times. Open the day and press Add missing time, or "
          "press Something wrong? Tell HR, choose On Duty, Work From Home, Field Work or Training, and "
          "enter when you came in and when you left.")
APPROVAL = ("This request has no times and the day has no punches, so approving it would leave the day "
            "held with no hours. Decline it and ask the employee to open the day, press Add missing time "
            "and enter when they came in and left. Then approve that request.")


def setUpModule():
	base.setUpModule()


class NoPunchDay(base.PunchFixCase):
	def absent_day(self):
		"""Marked Absent by the auto-marking: no punch, no in time, made by Administrator."""
		return self.day_of([], status="Absent", in_time=False)

	def send_as_employee(self, time, note="I worked but did not scan"):
		frappe.set_user(self.emp_user)
		try:
			return punch_fix.send(self.day, time, None, note)
		finally:
			frappe.set_user("Administrator")

	def raise_as_employee(self, reason, explanation="Mispunch"):
		frappe.set_user(self.emp_user)
		try:
			return ac.raise_correction(self.day, reason=reason, explanation=explanation)
		finally:
			frappe.set_user("Administrator")

	def old_request(self, reason="Other", explanation="Mispunch", by="Administrator"):
		"""A no-time request that already exists, as the DTC one did. Raised by `by`, so it is not the employee's own."""
		frappe.set_user(by)
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day,
			                      "to_date": self.day, "reason": reason, "explanation": explanation,
			                      "alvoraa_review_status": "Waiting"})
			real = punch_fix.refuse_no_time_on_no_punch_day
			# It was filed before the filing check existed, so only the filing refusal is switched off.
			with mock.patch.object(punch_fix, "refuse_no_time_on_no_punch_day",
			                       lambda d, at: None if at == "filing" else real(d, at)):
				doc.insert(ignore_permissions=True)
			return doc.name
		finally:
			frappe.set_user("Administrator")

	def rule_set(self):
		rs = frappe.get_doc({"doctype": "Alvoraa Payroll Rule Set", "company": self.h.company, "enabled": 1,
		                     "grace_minutes": 6, "free_reds_per_month": 2, "special_day_multiplier": 2,
		                     "leave_threshold_days": 15, "accrual_month_days": 30,
		                     "slabs": [{"percent_from": 0, "percent_to": 50, "quarters_off": 2, "raises_red": 0},
		                               {"percent_from": 50, "percent_to": 90, "quarters_off": 1, "raises_red": 0},
		                               {"percent_from": 90, "percent_to": 98.9, "quarters_off": 0, "raises_red": 1},
		                               {"percent_from": 98.9, "percent_to": 100, "quarters_off": 0, "raises_red": 0}],
		                     "mark_rates": [{"grade": "Junior", "amount_per_mark": 100}]})
		rs.flags.ignore_permissions = True
		rs.insert()
		frappe.clear_document_cache("Alvoraa Payroll Rule Set", rs.name)
		return rs

	# ── (a) two times on a no-punch day ────────────────────────────────────
	def test_two_times_on_a_no_punch_day_end_present_with_those_times_and_a_fresh_verdict(self):
		from alvoraa_portal.payroll_rules_apply import _punches, evaluate_attendance
		self.rule_set()
		att, _n = self.absent_day()
		evaluate_attendance(att)
		self.assertIn("Marked absent with no punches", frappe.db.get_value("Attendance", att, "alvoraa_rules_why"),
		              "control: the stored verdict starts as the old one")
		out = self.send_as_employee(json.dumps(["09:05", "18:00"]))
		doc = frappe.get_doc(REQUEST, out["name"])
		self.assertEqual((punch_fix._hhmm_t(doc.alvoraa_missing_time), punch_fix._hhmm_t(doc.get(punch_fix.SECOND))), ("09:05", "18:00"))
		self.decide(doc.name)
		added = [(str(c.time)[11:16], c.log_type) for c in self.added(doc.name)]
		self.assertEqual(sorted(added), [("09:05", "IN"), ("18:00", "OUT")])
		day = frappe.db.get_value("Attendance", att, ["status", "working_hours", "in_time", "out_time", "alvoraa_held",
		                                              "alvoraa_rules_why", "alvoraa_greens"],
		                          as_dict=True)
		self.assertEqual(day.status, "Present")
		self.assertGreater(float(day.working_hours), 8.5)
		self.assertEqual((str(day.in_time)[11:16], str(day.out_time)[11:16]), ("09:05", "18:00"))
		self.assertEqual(day.alvoraa_held, 0)
		self.assertNotIn("no punches", day.alvoraa_rules_why)
		# typed at both ends, so it earns no green and no special-day doubling, as a typed punch does today (ALV-492)
		self.assertEqual(_punches(self.emp, self.day)[4:6], (True, True))
		self.assertEqual(day.alvoraa_greens, 0)   # (a special-day "not doubled" check is not here: this rule set has no special days, so it could not fail)

	def test_one_time_on_a_no_punch_day_is_still_refused_with_its_own_words(self):
		self.absent_day()
		self.refused(lambda: self.send_as_employee("09:05"),
		             "This day has no punches, so it needs two times: when you came in and when you left.")

	def test_two_times_are_still_refused_on_a_full_day_that_has_punches(self):
		"""Control: the short-day rule is unchanged for a day that has scans."""
		self.day_of([("09:00", "IN"), ("17:30", "OUT")], status="Present")
		self.refused(lambda: self.send_as_employee(["13:00", "14:00"]), "Two times can be added only to a short day")

	def test_the_day_sheet_says_a_no_punch_day_takes_two_times_and_a_day_with_scans_does_not(self):
		self.absent_day()
		frappe.set_user(self.emp_user)
		try:
			self.assertTrue(punch_fix.day_sheet(self.day)["no_punch"])
		finally:
			frappe.set_user("Administrator")
		frappe.db.delete("Attendance", {"employee": self.emp, "attendance_date": self.day})
		self.day_of([("09:00", "IN"), ("17:30", "OUT")], status="Present")
		frappe.set_user(self.emp_user)
		try:
			self.assertFalse(punch_fix.day_sheet(self.day)["no_punch"])
		finally:
			frappe.set_user("Administrator")

	# ── (c) a missed-punch request with no time ────────────────────────────
	def test_a_no_time_missed_punch_is_refused_at_the_employees_own_door_in_exact_words(self):
		self.absent_day()
		for reason in ("Missed Punch Both Ways", "Forgot to Punch In", "Marked Absent by Mistake", "Other"):
			self.assertIn(FILING, self.refused(lambda: self.raise_as_employee(reason)), reason)
		self.assertFalse(frappe.db.exists(REQUEST, {"employee": self.emp, "from_date": self.day}), "nothing was created")

	def test_a_no_time_missed_punch_with_the_same_words_is_refused_at_approval(self):
		self.absent_day()
		name = self.old_request()
		self.assertIn(APPROVAL, self.refused(lambda: self.decide(name)))
		self.assertEqual(frappe.db.get_value("Attendance", {"employee": self.emp, "attendance_date": self.day}, "status"),
		                 "Absent")

	def test_work_away_from_the_office_filed_with_no_time_before_ALV789_is_still_approved(self):
		"""ALV-789: a one-day request for these reasons on a no-scan day now needs its times at filing (see
		test_away_reason_times_alv789). One that was already waiting is still approved, so nothing gets stuck."""
		for reason in ("On Duty", "Work From Home"):
			frappe.db.delete(REQUEST, {"employee": self.emp})
			frappe.db.delete("Attendance", {"employee": self.emp, "attendance_date": self.day})
			self.absent_day()
			frappe.db.set_value("Company", self.h.company, held_day.PROOF_FIX, 0, update_modified=False)
			name = self.old_request(reason=reason, explanation="Visiting a client")
			self.decide(name)
			self.assertEqual(frappe.db.get_value("Attendance", {"employee": self.emp, "attendance_date": self.day}, "status"),
			                 "Work From Home" if reason == "Work From Home" else "Present", reason)

	def test_a_request_the_portals_manager_door_stamped_keeps_slice_096s_no_time_fix(self):
		"""Round 3: the exemption is the stamp `alvoraa_raised_by_manager`, which only `raise_for_report` sets (inside
		`portal_filing()`). Stamped here the same way; the real manager door is covered by the 096 suites."""
		self.absent_day()
		frappe.set_user("Administrator")
		with ac.portal_filing():
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
			                      "reason": "Missed Punch Both Ways", "explanation": "Manager vouches",
			                      "alvoraa_review_status": "Waiting", ac.ACTING_BY: self.emp})
			doc.insert(ignore_permissions=True)
		self.assertEqual(frappe.db.get_value(REQUEST, doc.name, ac.ACTING_BY), self.emp, "control: the stamp is stored")
		self.decide(doc.name)
		self.assertEqual(frappe.db.get_value(REQUEST, doc.name, "docstatus"), 1)

	def test_an_hr_or_desk_request_with_a_slice_096_reason_and_no_time_is_refused_at_approval(self):
		self.absent_day()
		for reason in ("Missed Punch Both Ways", "Marked Absent by Mistake"):
			name = self.old_request(reason=reason, explanation="HR filed this on the Desk")
			self.assertIn(APPROVAL, self.refused(lambda: self.decide(name)), reason)
			frappe.db.delete(REQUEST, {"name": name})

	def test_round4_hr_the_desk_and_administrator_cannot_file_a_no_time_missed_punch_on_a_no_scan_day(self):
		"""D6: the filing refusal holds for every filer, not only the employee. The sentence is not the employee's
		("press Add missing time"), because HR has no such button on this day."""
		self.absent_day()
		sm = self.h._login("alv770sm", ("System Manager",))
		for who in (self.hr, sm, "Administrator"):
			for reason in ("Other", "Missed Punch Both Ways"):
				frappe.set_user(who)
				try:
					text = self.refused(lambda: frappe.get_doc({
						"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
						"reason": reason, "explanation": "Desk entry", "alvoraa_review_status": "Waiting"}
					).insert(ignore_permissions=True), "no punches")
				finally:
					frappe.set_user("Administrator")
				self.assertIn("Add the times the person came in and left", text, (who, reason))
		self.assertFalse(frappe.db.exists(REQUEST, {"employee": self.emp, "from_date": self.day}))

	def test_round4_a_range_is_refused_when_any_day_in_it_has_no_punches_and_not_when_each_day_has_some(self):
		"""D3: day one has scans, day two is Absent with none. Looking at the first day only would let it through."""
		from frappe.utils import add_days
		self.day_of([("09:00", "IN"), ("17:30", "OUT")], status="Present")
		second = add_days(self.day, 1)
		frappe.db.delete("Attendance", {"employee": self.emp, "attendance_date": second})
		doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": second,
		                      "reason": "Other", "explanation": "two days", "alvoraa_review_status": "Waiting"})
		self.assertTrue(punch_fix._no_time_on_no_punch_day(doc), "day two has no row and no scan")
		text = self.refused(lambda: self.as_user_insert(doc), "Send each such day on its own")
		self.assertNotIn("Open the day", text)
		doc.to_date = self.day
		self.assertFalse(punch_fix._no_time_on_no_punch_day(doc), "control: day one alone has scans")

	def as_user_insert(self, doc):
		frappe.set_user(self.emp_user)
		try:
			doc.insert(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")

	def test_round4_the_notice_clock_pads_the_hour_so_both_times_read_alike(self):
		from datetime import timedelta
		from alvoraa_portal import register_notice
		for given in (timedelta(hours=9, minutes=5), "9:05:00", "09:05:00"):
			self.assertEqual(register_notice._clock(given), "09:05", repr(given))
		self.assertEqual(register_notice._clock("18:00:00"), "18:00")

	def not_right(self, name, t1, t2=None, why="My times were different"):
		frappe.set_user(self.emp_user)
		try:
			return punch_fix.confirm(name, 0, why, t1, t2)
		finally:
			frappe.set_user("Administrator")

	def test_round4_not_right_with_both_corrected_times_replaces_the_request_and_the_day_ends_present_with_the_employees_times(self):
		"""Owner, 23 Dec: HR entered two times for a no-scan day; the employee gives both of their own."""
		att, _n = self.absent_day()
		name = self.hr_two_times()
		out = self.not_right(name, "09:30", "17:45")
		new = out["replacement"]
		self.assertTrue(new)
		self.assertEqual(frappe.db.get_value(REQUEST, name, "alvoraa_review_status"), "Declined")
		self.assertEqual(frappe.db.get_value(REQUEST, new, "alvoraa_replaces"), name)
		self.assertEqual(sorted(punch_fix._hhmm_t(frappe.db.get_value(REQUEST, new, f))
		                        for f in ("alvoraa_missing_time", punch_fix.SECOND)), ["09:30", "17:45"])
		# the raiser cannot approve their own replacement; a different approver can
		self.refused(lambda: self.decide(new, by=self.emp_user))
		self.decide(new, by=self.h.hr2)
		self.assertEqual(frappe.db.get_value("Attendance", att, "status"), "Present")
		self.assertEqual(sorted(c.time.strftime("%H:%M") for c in self.added(new)), ["09:30", "17:45"])
		self.assertEqual(self.added(name), [], "HR's own two times were never added")

	def test_round4_not_right_after_approval_with_both_times_files_a_new_request_and_the_approved_day_stays(self):
		att, _n = self.absent_day()
		name = self.hr_two_times()
		self.decide(name, by=self.h.hr2)
		out = self.not_right(name, "09:30", "17:45")
		self.assertTrue(out["replacement"] and not out["disputed"])
		self.assertEqual(len(self.added(name)), 2, "until HR decides the approved punches stay")
		self.decide(out["replacement"], by=self.h.hr2)
		self.assertEqual(sorted(c.time.strftime("%H:%M") for c in self.added(out["replacement"])), ["09:30", "17:45"])

	def test_round4_not_right_with_two_times_outside_the_window_or_the_same_as_sent_is_refused_and_nothing_changes(self):
		self.absent_day()
		name = self.hr_two_times()
		self.refused(lambda: self.not_right(name, "04:00", "17:45"), "outside the shift's punch window")
		self.refused(lambda: self.not_right(name, "09:30", "23:00"), "outside the shift's punch window")
		self.refused(lambda: self.not_right(name, "09:05", "18:00"), "times that were sent")
		self.refused(lambda: self.not_right(name, "09:30", None), "two times")
		self.refused(lambda: self.not_right(name, None, None), "Enter the time first")
		self.assertEqual(frappe.db.get_value(REQUEST, name, "alvoraa_review_status"), "Waiting")
		self.assertEqual(frappe.db.count(REQUEST, {"employee": self.emp, "alvoraa_replaces": name}), 0)

	def test_round5_a_half_day_no_time_request_on_a_no_scan_day_is_refused_like_a_whole_day(self):
		"""Round 5: a half day with no time on a no-scan day would end as a Half Day with no hours. Held to the same rule."""
		self.absent_day()
		doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
		                      "reason": "Other", "explanation": "Half day", "half_day": 1, "half_day_date": self.day,
		                      "alvoraa_review_status": "Waiting"})
		self.assertTrue(punch_fix._no_time_on_no_punch_day(doc))
		self.refused(lambda: doc.insert(ignore_permissions=True), "no punches")

	def test_the_raiser_still_cannot_approve_their_own_request(self):
		self.absent_day()
		out = self.send_as_employee(["09:05", "18:00"])
		self.refused(lambda: self.decide(out["name"], by=self.emp_user))
		self.assertEqual(frappe.db.get_value(REQUEST, out["name"], "docstatus"), 0)

	# ── review round 2 ─────────────────────────────────────────────────────
	def test_the_day_sheet_offers_no_time_form_on_an_absent_day_with_no_request_and_not_on_one_with_a_request(self):
		att, _n = self.absent_day()
		frappe.set_user(self.emp_user)
		try:
			self.assertTrue(punch_fix.day_sheet(self.day)["no_punch"], "control: no request on the day")
		finally:
			frappe.set_user("Administrator")
		wfh = self.old_request(reason="Work From Home", explanation="At home")
		self.decide(wfh)
		frappe.set_user(self.emp_user)
		try:
			sheet = punch_fix.day_sheet(self.day)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Attendance", att, "attendance_request"), wfh)
		self.assertFalse(sheet["no_punch"], "an approved request is on the day")

	def test_a_day_marked_absent_by_hand_is_told_to_ask_hr_not_to_press_a_button_that_is_not_there(self):
		att, _n = self.absent_day()
		frappe.db.set_value("Attendance", att, "owner", self.hr)
		text = self.refused(lambda: self.raise_as_employee("Marked Absent by Mistake"), "Ask HR")
		self.assertNotIn("press Add missing time", text)

	def test_an_out_time_after_midnight_is_accepted_for_an_overnight_shift_on_an_empty_day(self):
		from datetime import datetime, time, timedelta
		night = frappe._dict(start_time=timedelta(hours=22), end_time=timedelta(hours=6))
		day = held_day.getdate(self.day)
		self.assertEqual(held_day.extra_when(night, day, time(22, 0)), datetime.combine(day, time(22, 0)))
		self.assertEqual(held_day.extra_when(night, day, time(6, 0)), datetime.combine(day, time(6, 0)) + timedelta(days=1))
		# control: a day shift does not move, and a day with a first punch is judged as before
		dayshift = frappe._dict(start_time=timedelta(hours=9), end_time=timedelta(hours=18))
		self.assertEqual(held_day.extra_when(dayshift, day, time(6, 0)), datetime.combine(day, time(6, 0)))

	# ── round 3 ────────────────────────────────────────────────────────────
	def hr_two_times(self, t1="09:05", t2="18:00", by=None):
		frappe.set_user(by or self.hr)
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
			                      "reason": "Forgot to Punch In", "explanation": "Gate log shows both",
			                      "alvoraa_missing_time": t1, punch_fix.SECOND: t2, "alvoraa_review_status": "Waiting"})
			doc.insert(ignore_permissions=True)
			return doc.name
		finally:
			frappe.set_user("Administrator")

	def test_hr_can_enter_both_times_for_a_no_scan_day_and_the_day_ends_present(self):
		att, _n = self.absent_day()
		name = self.hr_two_times()
		self.assertEqual(frappe.db.get_value(REQUEST, name, "alvoraa_needs_confirm"), 1, "HR's own request asks the employee to confirm")
		self.decide(name, by="Administrator")
		day = frappe.db.get_value("Attendance", att, ["status", "working_hours"], as_dict=True)
		self.assertEqual(day.status, "Present")
		self.assertGreater(float(day.working_hours), 8.5)
		self.assertEqual(sorted((str(c.time)[11:16], c.log_type) for c in self.added(name)), [("09:05", "IN"), ("18:00", "OUT")])

	def test_hr_two_times_are_still_refused_on_a_day_that_has_scans(self):
		"""Control: the HR allowance is for a day with no scan at all."""
		self.day_of([("09:00", "IN"), ("12:00", "OUT")], status="Half Day")
		self.refused(lambda: self.hr_two_times("13:30", "17:30"), "Only the employee can send a punch fix for an ordinary day")

	def test_the_employee_can_confirm_an_hr_two_time_request_and_hr_still_approves(self):
		att, _n = self.absent_day()
		name = self.hr_two_times()
		frappe.set_user(self.emp_user)
		try:
			punch_fix.confirm(name, 1)
		finally:
			frappe.set_user("Administrator")
		self.assertTrue(frappe.db.get_value(REQUEST, name, "alvoraa_confirmed_on"))
		self.decide(name, by="Administrator")
		self.assertEqual(frappe.db.get_value("Attendance", att, "status"), "Present")

	def test_not_right_with_one_time_on_an_hr_two_time_request_is_refused_and_leaves_the_request_waiting(self):
		"""The employee's one-time replacement would leave a day with one scan, so it is refused with the two-time sentence."""
		self.absent_day()
		name = self.hr_two_times()
		frappe.set_user(self.emp_user)
		try:
			self.refused(lambda: punch_fix.confirm(name, 0, "Not my times", "09:30"), "needs two times")
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(REQUEST, name, "alvoraa_review_status"), "Waiting")

	def test_two_times_just_inside_the_punch_window_are_accepted_and_just_outside_are_refused(self):
		self.absent_day()
		from datetime import timedelta
		lo, hi = punch_fix.punch_window(base.hd.SHIFT, self.day)
		before = (lo - timedelta(minutes=1)).strftime("%H:%M")
		first = lo.strftime("%H:%M")
		last = hi.strftime("%H:%M")
		after = (hi + timedelta(minutes=1)).strftime("%H:%M")
		text = self.refused(lambda: self.send_as_employee([before, "17:00"]), "is outside the shift's punch window, which runs")
		self.assertIn(before + " is outside", text)
		self.refused(lambda: self.send_as_employee(["10:00", after]), after + " is outside the shift's punch window")
		self.assertTrue(self.send_as_employee([first, last])["name"], "the two edges of the window are inside")

	def test_hr_one_time_on_a_no_scan_day_is_refused_with_the_two_time_sentence(self):
		self.absent_day()
		self.refused(lambda: self.hr_one_time(), "needs two times: when the person came in and when they left")

	def hr_one_time(self):
		frappe.set_user(self.hr)
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
			                      "reason": "Forgot to Punch In", "explanation": "x", "alvoraa_missing_time": "09:05",
			                      "alvoraa_review_status": "Waiting"})
			doc.insert(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")

	def test_the_day_sheet_carries_the_punch_window_in_minutes_for_the_screen(self):
		self.absent_day()
		lo, hi = punch_fix.punch_window(base.hd.SHIFT, self.day)
		frappe.set_user(self.emp_user)
		try:
			win = punch_fix.day_sheet(self.day)["window"]
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(win, {"from": lo.hour * 60 + lo.minute, "to": hi.hour * 60 + hi.minute})


class RoundFive(base.PunchFixCase):
	"""ALV-770 round 5: night-shift early arrival and a shift ending at 00:00; a range over a day off; a day not marked yet."""

	def night_employee(self, start, end, tag):
		name = "ALV770 R5 %s %s" % (tag, frappe.generate_hash(length=5))
		frappe.get_doc({"doctype": "Shift Type", "name": name, "start_time": start, "end_time": end,
		                "working_hours_threshold_for_absent": 4, "working_hours_threshold_for_half_day": 6,
		                "enable_auto_attendance": 1, "begin_check_in_before_shift_start_time": 120,
		                "allow_check_out_after_shift_end_time": 120,
		                "working_hours_calculation_based_on": "Every Valid Check-in and Check-out"}).insert(ignore_permissions=True)
		login = self.h._login("r5" + tag, ())
		emp = self.h._employee("R5" + tag, login)
		doc = frappe.get_doc("Employee", emp)
		doc.default_shift = name
		doc.save(ignore_permissions=True)
		att = frappe.get_doc({"doctype": "Attendance", "employee": emp, "company": self.h.company,
		                      "attendance_date": self.day, "status": "Absent", "shift": name})
		att.insert(ignore_permissions=True)
		att.submit()
		return emp, login, att.name

	def send_as(self, login, times):
		frappe.set_user(login)
		try:
			return punch_fix.send(self.day, json.dumps(times), None, "forgot to scan both")
		finally:
			frappe.set_user("Administrator")

	def test_round5_a_night_shift_early_arrival_stays_on_the_day_and_the_day_ends_present(self):
		"""22:00-06:00, window 20:00 to 08:00. 21:45 is the same evening; 05:55 is the next morning."""
		from frappe.utils import add_days
		emp, login, att = self.night_employee("22:00:00", "06:00:00", "early")
		out = self.send_as(login, ["21:45", "05:55"])
		self.decide(out["name"])
		rows = sorted((str(c.time), c.log_type) for c in self.added(out["name"]))
		self.assertEqual(rows, [("%s 21:45:00" % self.day, "IN"), ("%s 05:55:00" % add_days(self.day, 1), "OUT")])
		self.assertEqual(frappe.db.get_value("Attendance", att, "status"), "Present")

	def test_round5_a_shift_ending_exactly_at_midnight_moves_a_time_after_midnight_to_the_next_day(self):
		"""16:00-00:00: the end time is zero, which reads as false. 00:30 is the next day."""
		from frappe.utils import add_days
		emp, login, att = self.night_employee("16:00:00", "00:00:00", "mid")
		out = self.send_as(login, ["16:05", "00:30"])
		self.decide(out["name"])
		rows = sorted((str(c.time), c.log_type) for c in self.added(out["name"]))
		self.assertEqual(rows, [("%s 16:05:00" % self.day, "IN"), ("%s 00:30:00" % add_days(self.day, 1), "OUT")])
		self.assertEqual(frappe.db.get_value("Attendance", att, "status"), "Present")

	def test_round5_the_day_sheet_window_for_a_night_shift_runs_past_midnight(self):
		emp, login, att = self.night_employee("22:00:00", "06:00:00", "win")
		frappe.set_user(login)
		try:
			win = punch_fix.day_sheet(self.day)["window"]
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(win, {"from": 20 * 60, "to": 24 * 60 + 8 * 60})

	def worked(self, *days):
		first = self.day
		try:
			for d in days:
				self.day = self.h.day = d
				self.day_of([("09:00", "IN"), ("17:30", "OUT")], status="Present")
		finally:
			self.day = self.h.day = first

	def holiday_between(self, d2):
		from alvoraa_portal.tests.test_attendance_correction import _holiday_list
		name = _holiday_list(self.h.company)
		hl = frappe.get_doc("Holiday List", name)
		hl.append("holidays", {"holiday_date": d2, "description": "Weekly off", "weekly_off": 1})
		hl.save(ignore_permissions=True)
		self.addCleanup(lambda: frappe.db.delete("Holiday", {"parent": name, "holiday_date": d2}))
		frappe.clear_cache()

	def test_round5_a_range_over_a_day_off_is_not_refused_but_one_over_a_working_gap_is(self):
		from frappe.utils import add_days
		d1, d2, d3 = add_days(self.day, -6), add_days(self.day, -5), add_days(self.day, -4)
		self.worked(d1, d3)
		def ask(first, last):
			frappe.set_user(self.emp_user)
			try:
				return frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": first, "to_date": last,
				                       "reason": "Other", "explanation": "x", "alvoraa_review_status": "Waiting"})
			finally:
				frappe.set_user("Administrator")
		self.assertTrue(punch_fix._no_time_on_no_punch_day(ask(d1, d3)), "control: no day off, no row on d2")
		self.holiday_between(d2)
		doc = ask(d1, d3)
		self.assertFalse(punch_fix._no_time_on_no_punch_day(doc), "d2 is the weekly off")
		doc.include_holidays = 1
		self.assertTrue(punch_fix._no_time_on_no_punch_day(doc), "include holidays is ticked, so the day is marked and checked")

	def test_round5_approving_a_range_over_a_day_off_never_marks_the_day_off(self):
		from frappe.utils import add_days
		d1, d2, d3 = add_days(self.day, -6), add_days(self.day, -5), add_days(self.day, -4)
		self.worked(d1, d3)
		self.holiday_between(d2)
		name = self.old_request_range(d1, d3)
		self.decide(name, by=self.h.hr2)
		self.assertFalse(frappe.db.exists("Attendance", {"employee": self.emp, "attendance_date": d2, "docstatus": 1}))

	def old_request_range(self, first, last):
		frappe.set_user(self.hr)
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": first, "to_date": last,
			                      "reason": "Other", "explanation": "range", "alvoraa_review_status": "Waiting"})
			real = punch_fix.refuse_no_time_on_no_punch_day
			with mock.patch.object(punch_fix, "refuse_no_time_on_no_punch_day",
			                       lambda d, at: None if at == "filing" else real(d, at)):
				doc.insert(ignore_permissions=True)
			return doc.name
		finally:
			frappe.set_user("Administrator")

	def test_round5_a_day_not_marked_yet_says_so_and_does_not_say_ask_hr(self):
		from frappe.utils import add_days
		day = add_days(frappe.utils.nowdate(), -1)
		frappe.db.delete("Attendance", {"employee": self.emp, "attendance_date": day})
		frappe.set_user(self.emp_user)
		try:
			text = self.refused(lambda: ac.raise_correction(day, day, "Other", "Mispunch"),
			                    "This day has not been marked yet. You can fix it once it has.")
		finally:
			frappe.set_user("Administrator")
		self.assertNotIn("Ask HR", text)

	def test_round5_the_approval_sentence_does_not_point_at_a_button_for_a_range_or_an_unmarked_day(self):
		from frappe.utils import add_days
		self.day_of([], status="Absent", in_time=False)
		name = self.old_request_range(self.day, add_days(self.day, 1))
		text = self.refused(lambda: self.decide(name, by=self.h.hr2), "has not been marked")
		self.assertNotIn("press Add missing time", text)
