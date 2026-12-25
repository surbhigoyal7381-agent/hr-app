"""ALV-789 (slice 207): On Duty, Work From Home, Field Work and Training can carry the two times of the day,
and on a one-day request for a no-scan Absent day the times are a must.

Fixture shift 09:00-18:00 (the 085 tests). The day is marked Absent with no punch at all, as the auto-marking
leaves it. Every refusal has a control beside it showing the same act works where it should.
"""

import json
from unittest import mock

import frappe

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import held_day, held_reminders, punch_fix
from alvoraa_portal.tests import test_bulk_fix_096 as bf
from alvoraa_portal.tests import test_no_time_request_alv770 as nt
from alvoraa_portal.tests import test_punch_fix_087 as base

REQUEST = "Attendance Request"
ATT = "Attendance"
CHECKIN = "Employee Checkin"
AWAY = ("On Duty", "Work From Home", "Field Work", "Training")

EMPLOYEE_NO_TIME = ("This day has no punches, so HR needs the times. Open the day and press Add missing time, or "
                    "press Something wrong? Tell HR, choose On Duty, Work From Home, Field Work or Training, and "
                    "enter when you came in and when you left.")
DESK_NO_TIME = ("This day has no punches, so a request with no time would leave it held with no hours. Add the "
                "times the person came in and left.")


def setUpModule():
	nt.setUpModule()


class AwayTimes(base.PunchFixCase):
	# The ALV-770 fixtures, borrowed one by one: subclassing that case would run all of its tests again here.
	absent_day = nt.NoPunchDay.absent_day
	raise_as_employee = nt.NoPunchDay.raise_as_employee
	old_request = nt.NoPunchDay.old_request

	def setUp(self):
		super().setUp()
		for field in (held_day.PROOF_FIX, held_day.PROOF_HELD):
			frappe.db.set_value("Company", self.h.company, field, 0, update_modified=False)

	def rule_set(self):
		if frappe.db.exists("Alvoraa Payroll Rule Set", self.h.company):
			frappe.delete_doc("Alvoraa Payroll Rule Set", self.h.company, force=True, ignore_permissions=True)
		return nt.NoPunchDay.rule_set(self)

	def clear_day(self):
		frappe.db.delete(REQUEST, {"employee": self.emp})
		frappe.db.delete(CHECKIN, {"employee": self.emp})
		frappe.db.delete(ATT, {"employee": self.emp, "attendance_date": self.day})

	def raise_with_times(self, reason, times=("09:40", "18:15"), explanation="Visiting a client", **kw):
		frappe.set_user(self.emp_user)
		try:
			return ac.raise_correction(self.day, reason=reason, explanation=explanation,
			                           missing_time=times[0] if times else None,
			                           missing_time_2=times[1] if len(times) > 1 else None, **kw)
		finally:
			frappe.set_user("Administrator")

	def status(self):
		return frappe.db.get_value(ATT, {"employee": self.emp, "attendance_date": self.day}, "status")

	# ── the new path ───────────────────────────────────────────────────────
	def test_each_away_reason_with_two_times_keeps_its_reason_and_ends_present_with_hours_not_held(self):
		from alvoraa_portal.payroll_rules_apply import evaluate_attendance
		self.rule_set()
		for reason in AWAY:
			self.clear_day()
			att, _n = self.absent_day()
			out = self.raise_with_times(reason)
			doc = frappe.get_doc(REQUEST, out["name"])
			self.assertEqual(doc.reason, reason, "the reason the person chose is the reason stored")
			self.assertEqual((punch_fix._hhmm_t(doc.alvoraa_missing_time), punch_fix._hhmm_t(doc.get(punch_fix.SECOND))),
			                 ("09:40", "18:15"))
			self.assertTrue(punch_fix.is_punch_fix(doc))
			self.decide(doc.name)
			self.assertEqual(sorted((str(c.time)[11:16], c.log_type) for c in self.added(doc.name)),
			                 [("09:40", "IN"), ("18:15", "OUT")], reason)
			day = frappe.db.get_value(ATT, att, ["status", "working_hours", "attendance_request"], as_dict=True)
			self.assertEqual(day.status, "Work From Home" if reason == "Work From Home" else "Present", reason)
			self.assertGreater(float(day.working_hours), 8, reason)
			self.assertEqual(day.attendance_request, doc.name)
			verdict = evaluate_attendance(att)
			self.assertFalse(verdict and verdict.held, "%s: the pay engine does not hold the day" % reason)

	def test_the_client_never_chooses_in_or_out_and_cannot_pick_a_reason_outside_the_four(self):
		out = self.absent_day() and self.raise_with_times("On Duty", missing_log="OUT")
		self.assertEqual(frappe.db.get_value(REQUEST, out["name"], "alvoraa_missing_log"), "IN",
		                 "the server worked out In from the day; a client OUT is not read")
		self.clear_day()
		self.absent_day()
		# any other reason with a time still goes the old way: its In/Out is demanded, and the reason is forced
		self.refused(lambda: self.raise_with_times("Other"), "in or out")
		self.assertFalse(frappe.db.exists(REQUEST, {"employee": self.emp, "from_date": self.day}))

	def test_one_time_with_an_away_reason_on_a_no_scan_day_is_refused_with_the_two_times_sentence(self):
		self.absent_day()
		self.refused(lambda: self.raise_with_times("On Duty", times=("09:40",)),
		             "This day has no punches, so it needs two times: when you came in and when you left.")
		self.assertFalse(frappe.db.exists(REQUEST, {"employee": self.emp, "from_date": self.day}))

	def test_times_outside_the_shifts_window_are_refused_for_an_away_reason_too(self):
		self.absent_day()
		self.refused(lambda: self.raise_with_times("On Duty", times=("02:00", "03:00")), "outside the shift's punch window")

	def test_a_reason_is_needed_when_times_are_sent(self):
		self.absent_day()
		self.refused(lambda: self.raise_with_times("On Duty", explanation="  "), "A reason is needed")

	def test_a_half_day_cannot_carry_times_and_a_range_cannot_either(self):
		self.absent_day()
		self.refused(lambda: self.raise_with_times("On Duty", half_day=1, half_day_date=self.day),
		             "A half day cannot have times")
		frappe.set_user(self.emp_user)
		try:
			self.refused(lambda: ac.raise_correction(self.day, frappe.utils.add_days(self.day, 1), "On Duty", "Training week",
			                                         missing_time="09:40", missing_time_2="18:15"),
			             "Times can be added to one day at a time")
		finally:
			frappe.set_user("Administrator")

	def test_left_before_came_in_is_refused_in_words_for_the_employee_and_for_hr_and_is_not_swapped(self):
		"""Owner point 2 (24 Dec): never record the earlier time as IN quietly on a day shift."""
		self.absent_day()
		self.refused(lambda: self.raise_with_times("On Duty", times=("18:15", "09:40")),
		             "You left before you came in. Check the two times.")
		self.assertFalse(frappe.db.exists(REQUEST, {"employee": self.emp, "from_date": self.day}))
		frappe.set_user(self.hr)
		try:
			with self.assertRaises(frappe.ValidationError) as cm:
				frame = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
				                        "reason": "On Duty", "explanation": "Client visit", "alvoraa_missing_time": "18:15",
				                        punch_fix.SECOND: "09:40", "alvoraa_review_status": "Waiting"})
				frame.insert(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")
		self.assertIn("left before coming in. Check the two times.", str(cm.exception))

	def test_a_person_with_no_shift_who_is_sent_times_is_told_there_is_no_shift_not_that_the_day_is_not_short(self):
		"""Tester D4: the phone form hides the boxes for this person; a Desk or direct call still gets here."""
		frappe.db.set_value("Employee", self.emp, "default_shift", None)
		att = frappe.get_doc({"doctype": ATT, "employee": self.emp, "company": self.h.company,
		                      "attendance_date": self.day, "status": "Absent"})
		att.insert(ignore_permissions=True)
		att.submit()
		self.refused(lambda: self.raise_with_times("On Duty"), "No shift is set, so times cannot be added. Ask HR to set one.")

	def test_the_review_card_says_the_status_the_day_is_stored_with(self):
		"""Reviewer R4 / security F6: HR must approve the word that is stored. Work From Home stays Work From Home."""
		for reason, want in (("Work From Home", "Work From Home"), ("On Duty", "Present")):
			self.clear_day()
			att, _n = self.absent_day()
			name = self.raise_with_times(reason)["name"]
			card = punch_fix.card(frappe.get_doc(REQUEST, name).as_dict())
			self.assertEqual(card["after"]["status"], want, reason)
			self.decide(name)
			self.assertEqual(frappe.db.get_value(ATT, att, "status"), card["after"]["status"], reason)

	def _desk_timed(self, explanation, user=None):
		frame = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
		                        "reason": "Field Work", "explanation": explanation, "alvoraa_missing_time": "09:30",
		                        punch_fix.SECOND: "17:45", "alvoraa_review_status": "Waiting"})
		frappe.set_user(user or self.hr)
		try:
			return frame.insert(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")

	def test_a_timed_away_request_needs_words_on_the_desk_and_rest_and_an_old_one_without_words_still_saves_and_is_approved(self):
		"""Security F2 (owner 24 Dec: the reason stays required on every timed request)."""
		self.absent_day()
		words = "A reason is needed on every request."
		self.refused(lambda: self._desk_timed("  "), words)
		self.refused(lambda: self._desk_timed("", user=self.emp_user), words)
		self.assertFalse(frappe.db.exists(REQUEST, {"employee": self.emp, "from_date": self.day}))
		# a request that already exists with no words (made before this check) still saves and is approved
		doc = self._desk_timed("Delivery round")
		frappe.db.set_value(REQUEST, doc.name, "explanation", "", update_modified=False)
		old = frappe.get_doc(REQUEST, doc.name)
		old.save(ignore_permissions=True)
		self.decide(doc.name, by="Administrator")
		self.assertEqual(frappe.db.get_value(REQUEST, doc.name, "docstatus"), 1)
		# and one that had words cannot have them taken out afterwards
		self.clear_day()
		self.absent_day()
		doc = self._desk_timed("Delivery round")
		doc.explanation = ""
		self.refused(lambda: doc.save(ignore_permissions=True), words)

	def test_an_edit_cannot_take_the_times_off_or_tick_a_half_day_and_an_old_no_time_request_still_saves(self):
		"""Security F3."""
		self.absent_day()
		name = self.raise_with_times("On Duty")["name"]
		frappe.set_user(self.emp_user)
		try:
			doc = frappe.get_doc(REQUEST, name)
			doc.alvoraa_missing_time = None
			doc.set(punch_fix.SECOND, None)
			self.refused(lambda: doc.save(ignore_permissions=True), "This day has no punches")
			doc = frappe.get_doc(REQUEST, name)
			doc.half_day = 1
			doc.half_day_date = self.day
			self.refused(lambda: doc.save(ignore_permissions=True), "A half day cannot have times")
		finally:
			frappe.set_user("Administrator")
		# control: a request filed with no time before the rule, edited in some other way, still saves
		self.clear_day()
		self.absent_day()
		old = frappe.get_doc(REQUEST, self.old_request(reason="On Duty", explanation="Visiting a client"))
		old.explanation = "Visiting a client, Noida"
		old.save(ignore_permissions=True)
		self.assertEqual(frappe.db.get_value(REQUEST, old.name, "explanation"), "Visiting a client, Noida")

	def test_the_reason_of_a_request_with_times_cannot_be_changed_in_two_edits(self):
		"""Security N1 / architect N3: On Duty -> Other (clearing the times) -> On Duty would get past the rules."""
		self.absent_day()
		name = self.raise_with_times("On Duty")["name"]
		words = "The reason cannot be changed on a request that has times."
		frappe.set_user(self.emp_user)
		try:
			for new in ("Other", "Forgot to Punch In", "Field Work"):
				doc = frappe.get_doc(REQUEST, name)
				doc.reason = new
				self.refused(lambda: doc.save(ignore_permissions=True), words)
			doc = frappe.get_doc(REQUEST, name)
			doc.reason = "Other"
			doc.alvoraa_missing_time = None
			doc.set(punch_fix.SECOND, None)
			self.refused(lambda: doc.save(ignore_permissions=True), words)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(REQUEST, name, "reason"), "On Duty")
		# control: the same words changed, reason kept, still saves
		frappe.set_user(self.emp_user)
		try:
			doc = frappe.get_doc(REQUEST, name)
			doc.explanation = "Visiting a client, Noida"
			doc.save(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(REQUEST, name, "explanation"), "Visiting a client, Noida")

	# ── owner, 25 Dec 2026: none of the four reasons can be started for today ─────────────────
	TODAY_SENTENCE = "These reasons can be sent from tomorrow, with both times."

	def test_the_four_reasons_cannot_be_started_for_today_on_the_portal_desk_and_rest_doors(self):
		today = frappe.utils.nowdate()
		for fix, held in ((1, 1),):   # proof asked: the today sentence still comes first, so nobody attaches a file for nothing
			frappe.db.set_value("Company", self.h.company, held_day.PROOF_FIX, fix, update_modified=False)
			frappe.db.set_value("Company", self.h.company, held_day.PROOF_HELD, held, update_modified=False)
		for reason in AWAY:
			for times in (("09:40", "18:15"), None):
				frappe.set_user(self.emp_user)
				try:
					self.refused(lambda: ac.raise_correction(
						today, reason=reason, explanation="Client visit",
						missing_time=times[0] if times else None, missing_time_2=times[1] if times else None), self.TODAY_SENTENCE)
				finally:
					frappe.set_user("Administrator")
			# Desk and REST: the document itself, as HR, as the employee and as Administrator
			for who in (self.hr, self.emp_user, "Administrator"):
				frappe.set_user(who)
				try:
					self.refused(lambda: frappe.get_doc({
						"doctype": REQUEST, "employee": self.emp, "from_date": today, "to_date": today, "reason": reason,
						"explanation": "Desk entry", "include_holidays": 1, "alvoraa_review_status": "Waiting"}).insert(ignore_permissions=True),
						self.TODAY_SENTENCE)
				finally:
					frappe.set_user("Administrator")
		# a range that includes today is the same request
		self.refused(lambda: frappe.get_doc({
			"doctype": REQUEST, "employee": self.emp, "from_date": frappe.utils.add_days(today, -2), "to_date": today,
			"reason": "Work From Home", "explanation": "Desk range", "include_holidays": 1, "alvoraa_review_status": "Waiting"}
		).insert(ignore_permissions=True), self.TODAY_SENTENCE)
		self.assertFalse(frappe.db.exists(REQUEST, {"employee": self.emp, "to_date": today}), "nothing was created")

	def test_today_controls_other_reasons_are_untouched_and_yesterdays_night_shift_day_still_takes_times(self):
		today = frappe.utils.nowdate()
		# another reason for today is refused, if at all, in its own older words, never with the today sentence
		frappe.set_user(self.emp_user)
		try:
			with self.assertRaises((frappe.ValidationError, frappe.PermissionError)) as cm:
				ac.raise_correction(today, reason="Other", explanation="Mispunch")
		finally:
			frappe.set_user("Administrator")
		self.assertNotIn(self.TODAY_SENTENCE, str(cm.exception))
		# the shift day that began yesterday is yesterday: once marked it takes both times
		self.day = self.h.day = frappe.utils.add_days(today, -1)
		self.clear_day()
		self.absent_day()
		out = self.raise_with_times("On Duty")
		self.assertTrue(frappe.db.exists(REQUEST, out["name"]))

	def test_a_request_dated_today_that_is_already_waiting_still_saves_and_is_approved(self):
		today = frappe.utils.nowdate()
		frappe.set_user(self.hr)   # HR files it, Administrator decides: the raiser never decides their own
		with mock.patch.object(punch_fix, "refuse_away_today", lambda *a, **k: None):
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": today, "to_date": today,
			                      "reason": "Work From Home", "explanation": "Filed before the rule", "include_holidays": 1,
			                      "alvoraa_review_status": "Waiting"})
			doc.insert(ignore_permissions=True)
		frappe.set_user("Administrator")
		doc = frappe.get_doc(REQUEST, doc.name)
		doc.explanation = "Filed before the rule, home all day"
		doc.save(ignore_permissions=True)   # an edit never asks the today rule again
		self.decide(doc.name, by="Administrator")
		self.assertEqual(frappe.db.get_value(REQUEST, doc.name, "docstatus"), 1)

	# ── times are a must on a one-day no-scan Absent day ─────────────────
	# ── security N3 (25 Dec): a space round the reason must not walk round the away rules ─────────
	SPACED = ("On Duty ", " On Duty", "On Duty\t", "\nOn Duty\n", "On Duty\u00a0")

	def _desk_as_employee(self, reason, day=None, times=("09:30", "17:45"), explanation="Client visit", **kw):
		day = day or self.day
		doc = {"doctype": REQUEST, "employee": self.emp, "from_date": day, "to_date": day, "reason": reason,
		       "explanation": explanation, "include_holidays": 1, "alvoraa_review_status": "Waiting"}
		if times:
			doc.update({"alvoraa_missing_time": times[0], punch_fix.SECOND: times[1]})
		doc.update(kw)
		frappe.set_user(self.emp_user)
		try:
			return frappe.get_doc(doc).insert(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")

	def test_a_reason_with_spaces_round_it_is_judged_as_the_reason_it_will_be_saved_as(self):
		from alvoraa_portal import attendance_proof
		today = frappe.utils.nowdate()
		for spaced in self.SPACED:
			label = repr(spaced)
			# the today rule
			self.refused(lambda: self._desk_as_employee(spaced, day=today, times=None), self.TODAY_SENTENCE)
			# the written-reason rule
			self.clear_day()
			self.absent_day()
			self.refused(lambda: self._desk_as_employee(spaced, explanation=""), "A reason is needed on every request.")
			# the proof stamp, written before Frappe trims the word
			frappe.db.set_value("Company", self.h.company, held_day.PROOF_FIX, 1, update_modified=False)
			doc = self._desk_as_employee(spaced)
			self.assertEqual(doc.reason, "On Duty", label)
			self.assertEqual(frappe.db.get_value(REQUEST, doc.name, attendance_proof.STAMP), 1, label)
			frappe.db.set_value("Company", self.h.company, held_day.PROOF_FIX, 0, update_modified=False)
			self.clear_day()
			self.absent_day()
		# control: the plain word is judged the same way
		frappe.db.set_value("Company", self.h.company, held_day.PROOF_FIX, 1, update_modified=False)
		doc = self._desk_as_employee("On Duty")
		self.assertEqual(frappe.db.get_value(REQUEST, doc.name, attendance_proof.STAMP), 1)

	def test_a_reason_with_spaces_on_an_edit_is_judged_as_the_reason_it_will_be_saved_as(self):
		today = frappe.utils.nowdate()
		self.absent_day()
		name = self.old_request(reason="Other", explanation="Mispunch")
		doc = frappe.get_doc(REQUEST, name)
		doc.from_date = doc.to_date = today
		doc.reason = "On Duty "
		doc.include_holidays = 1   # the stock holiday check runs before ours, and today may be one
		self.refused(lambda: doc.save(ignore_permissions=True), self.TODAY_SENTENCE)
		# a spaced word that is already the stored one saves, as the stored word
		self.clear_day()
		self.absent_day()
		timed = self._desk_as_employee("Field Work")
		frappe.set_user(self.emp_user)
		try:
			again = frappe.get_doc(REQUEST, timed.name)
			again.reason = "Field Work "
			again.explanation = "Client visit, Noida"
			again.save(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(REQUEST, timed.name, "reason"), "Field Work")

	# ── security N4 / architect T6: the today rule and the no-time rule are asked again on an edit ────
	def test_an_edit_that_moves_the_date_or_the_reason_or_the_half_day_is_asked_the_rules_again(self):
		today = frappe.utils.nowdate()
		self.absent_day()
		# 1. a no-time request for another day, moved onto today
		name = self.old_request(reason="On Duty", explanation="Client visit")
		doc = frappe.get_doc(REQUEST, name)
		doc.from_date = doc.to_date = today
		doc.include_holidays = 1   # the stock holiday check runs before ours, and today may be one
		self.refused(lambda: doc.save(ignore_permissions=True), self.TODAY_SENTENCE)
		self.assertEqual(str(frappe.db.get_value(REQUEST, name, "from_date")), str(self.day))
		# 2. "Other" for today, changed to On Duty
		other = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": today, "to_date": today,
		                        "reason": "Other", "explanation": "Mispunch", "include_holidays": 1,
		                        "alvoraa_review_status": "Waiting"})
		with mock.patch.object(punch_fix, "refuse_no_time_on_no_punch_day", lambda d, at: None):
			other.insert(ignore_permissions=True)
		doc = frappe.get_doc(REQUEST, other.name)
		doc.reason = "On Duty"
		doc.include_holidays = 1
		self.refused(lambda: doc.save(ignore_permissions=True), self.TODAY_SENTENCE)
		# 3. a no-time half day, half day unticked, on a no-scan Absent day
		self.clear_day()
		self.absent_day()
		half = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
		                       "reason": "On Duty", "explanation": "Client visit", "half_day": 1, "half_day_date": self.day,
		                       "include_holidays": 1, "alvoraa_review_status": "Waiting"}).insert(ignore_permissions=True)
		doc = frappe.get_doc(REQUEST, half.name)
		doc.half_day = 0
		self.refused(lambda: doc.save(ignore_permissions=True), "This day has no punches")
		# 4. a timed missed-punch request changed to On Duty with its times cleared is refused too
		self.clear_day()
		self.absent_day()
		timed = self.raise_with_times("On Duty")["name"]
		frappe.set_user(self.emp_user)
		try:
			doc = frappe.get_doc(REQUEST, timed)
			doc.reason = "Other"
			doc.alvoraa_missing_time = None
			doc.set(punch_fix.SECOND, None)
			self.refused(lambda: doc.save(ignore_permissions=True), "The reason cannot be changed on a request that has times.")
		finally:
			frappe.set_user("Administrator")
		# control: an edit that touches none of the three still saves (the old waiting request, whatever its date)
		self.clear_day()
		self.absent_day()
		old = frappe.get_doc(REQUEST, self.old_request(reason="On Duty", explanation="Client visit"))
		old.explanation = "Client visit, Noida"
		old.save(ignore_permissions=True)
		self.assertEqual(frappe.db.get_value(REQUEST, old.name, "explanation"), "Client visit, Noida")

	def test_no_time_away_request_is_refused_on_a_one_day_no_scan_absent_day_at_the_employee_door_in_exact_words(self):
		self.absent_day()
		for reason in AWAY:
			self.assertIn(EMPLOYEE_NO_TIME, self.refused(lambda: self.raise_as_employee(reason)), reason)
		self.assertFalse(frappe.db.exists(REQUEST, {"employee": self.emp, "from_date": self.day}), "nothing was created")

	def test_no_time_away_request_is_refused_for_hr_the_desk_and_administrator_too(self):
		self.absent_day()
		sm = self.h._login("alv789sm", ("System Manager",))
		for who in (self.hr, sm, "Administrator"):
			frappe.set_user(who)
			try:
				text = self.refused(lambda: frappe.get_doc({
					"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
					"reason": "On Duty", "explanation": "Desk entry", "alvoraa_review_status": "Waiting"}
				).insert(ignore_permissions=True), "no punches")
			finally:
				frappe.set_user("Administrator")
			self.assertIn(DESK_NO_TIME, text, who)
		self.assertFalse(frappe.db.exists(REQUEST, {"employee": self.emp, "from_date": self.day}))

	def test_hr_on_the_desk_can_file_an_away_reason_with_two_times_and_decide_it(self):
		"""The Desk already had the time fields. This is the proof that HR can use them with these reasons."""
		att, _n = self.absent_day()
		frappe.set_user(self.hr)
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
			                      "reason": "Field Work", "explanation": "Delivery round", "alvoraa_missing_time": "09:30",
			                      punch_fix.SECOND: "17:45", "alvoraa_review_status": "Waiting"})
			doc.insert(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")
		self.decide(doc.name, by="Administrator")
		self.assertEqual(self.status(), "Present")
		self.assertEqual(len(self.added(doc.name)), 2)

	def test_what_was_allowed_before_is_still_allowed(self):
		"""Controls for every place the rule must NOT reach: a day with scans, a range, a half day, a day not marked
		yet, a hand-marked day, and a request that was already waiting (approval is never refused for these four)."""
		# a day with scans
		self.day_of([("09:00", "IN"), ("17:30", "OUT")], status="Present")
		self.assertTrue(self.raise_as_employee("On Duty", "Client visit")["name"])
		self.clear_day()
		# a range with a day that has no scan
		from frappe.utils import add_days
		self.absent_day()
		frappe.set_user(self.emp_user)
		try:
			self.assertTrue(ac.raise_correction(self.day, add_days(self.day, 1), "Training", "Course")["name"])
		finally:
			frappe.set_user("Administrator")
		self.clear_day()
		# a half day
		self.absent_day()
		frappe.set_user(self.emp_user)
		try:
			self.assertTrue(ac.raise_correction(self.day, reason="Work From Home", explanation="Half day at home",
			                                    half_day=1, half_day_date=self.day)["name"])
		finally:
			frappe.set_user("Administrator")
		self.clear_day()
		# a day that is not marked yet (no Attendance row)
		self.assertTrue(self.raise_as_employee("On Duty", "Client visit")["name"])
		self.clear_day()
		# a day somebody marked by hand: the day sheet cannot take times, so the request keeps working as it did
		att = self.h._attendance(self.emp, status="Absent", in_time=False)
		att.submit()
		frappe.db.set_value(ATT, att.name, "owner", self.hr, update_modified=False)
		self.assertEqual(punch_fix.day_state(self.emp, self.day), "hand", "control: the fixture reads as hand-marked")
		self.assertTrue(self.raise_as_employee("On Duty", "Client visit")["name"])
		self.clear_day()
		# a request that was filed before this rule and is still waiting is still approved
		self.absent_day()
		frappe.db.set_value("Company", self.h.company, held_day.PROOF_FIX, 0, update_modified=False)
		name = self.old_request(reason="On Duty", explanation="Visiting a client")
		self.decide(name)
		self.assertEqual(frappe.db.get_value(REQUEST, name, "docstatus"), 1)

	def test_a_missed_punch_reason_with_no_time_is_still_refused_in_the_older_words(self):
		"""Control: the rule for the other reasons did not move, apart from losing the way out through the four."""
		self.absent_day()
		self.assertIn(EMPLOYEE_NO_TIME, self.refused(lambda: self.raise_as_employee("Other")))

	def test_a_timed_away_request_asks_for_proof_when_either_switch_is_on_and_a_missed_punch_does_not_move(self):
		"""Owner, 24 Dec 2026: proof is asked when the ordinary switch OR the held-day switch is on. A missed-punch
		request keeps its own single switch (the proof_103 family is that control)."""
		from alvoraa_portal import attendance_proof
		for fix, held in ((0, 0), (1, 0), (0, 1), (1, 1)):
			self.clear_day()
			self.absent_day()
			frappe.db.set_value("Company", self.h.company, held_day.PROOF_FIX, fix, update_modified=False)
			frappe.db.set_value("Company", self.h.company, held_day.PROOF_HELD, held, update_modified=False)
			label = "ordinary=%s held-day=%s" % (fix, held)
			self.assertEqual(attendance_proof.proof_needed(self.h.company, False, away=True), bool(fix or held), label)
			if fix or held:
				with self.assertRaises(frappe.ValidationError) as cm:
					self.raise_with_times("On Duty")
				self.assertIn(attendance_proof.missing_sentence(), str(cm.exception), label)
				self.assertFalse(frappe.db.exists(REQUEST, {"employee": self.emp, "from_date": self.day}), label)
			else:
				self.assertTrue(self.raise_with_times("On Duty")["name"], label)
		# the missed-punch answer is still the held-day switch alone
		self.assertTrue(attendance_proof.proof_needed(self.h.company, True))
		frappe.db.set_value("Company", self.h.company, held_day.PROOF_HELD, 0, update_modified=False)
		self.assertFalse(attendance_proof.proof_needed(self.h.company, True))
		self.assertTrue(attendance_proof.proof_needed(self.h.company, False), "ordinary request: ordinary switch")

	def test_with_a_filing_limit_of_zero_the_four_reasons_cannot_be_sent_by_the_employee_at_all(self):
		"""Architect T4. The employee limit is the company default `alvoraa_employee_filing_window_days`; 0 means today
		only. Today is refused by the today rule and yesterday by the limit, so the four reasons have no day left. That
		is a consequence of the owner's two settings, kept as is until she decides; this test names it."""
		self.absent_day()
		frappe.db.set_default(ac.EMPLOYEE_FILING_WINDOW_KEY, "0")
		try:
			frappe.set_user(self.emp_user)
			try:
				self.refused(lambda: ac.raise_correction(frappe.utils.nowdate(), reason="On Duty", explanation="Client visit"),
				             self.TODAY_SENTENCE)
				said = self.refused(lambda: ac.raise_correction(self.day, reason="On Duty", explanation="Client visit",
				                                                missing_time="09:40", missing_time_2="18:15"))
				self.assertNotIn(self.TODAY_SENTENCE, said)
				self.assertIn("older than your organisation lets you raise yourself", said)
			finally:
				frappe.set_user("Administrator")
			self.assertFalse(frappe.db.exists(REQUEST, {"employee": self.emp, "reason": "On Duty"}))
		finally:
			frappe.db.set_default(ac.EMPLOYEE_FILING_WINDOW_KEY, None)

	def test_an_approved_typed_away_request_cannot_be_cancelled(self):
		att, _n = self.absent_day()
		out = self.raise_with_times("On Duty")
		self.decide(out["name"])
		frappe.set_user("Administrator")
		self.refused(lambda: frappe.get_doc(REQUEST, out["name"]).cancel(), "Raise a new request to change this day")
		self.assertEqual(self.status(), "Present")


class AwayTimesManagerDoor(bf.BulkCase):
	"""The manager raises for a direct report through `raise_for_report` (stamped)."""

	def setUp(self):
		super().setUp()
		for field in (held_day.PROOF_FIX, held_day.PROOF_HELD):
			frappe.db.set_value("Company", self.h.company, field, 0, update_modified=False)
		self.emp, _user = self.staff("Meera")
		self.absent(self.emp, self.day)

	def as_boss(self, fn):
		frappe.set_user(self.boss_email)
		try:
			return fn()
		finally:
			frappe.set_user("Administrator")

	def raise_for(self, employee, times=("09:40", "18:15"), reason="On Duty", **kw):
		return self.as_boss(lambda: ac.raise_for_report(
			employee=employee, from_date=self.day, reason=reason, explanation="Client visit",
			missing_time=times[0] if times else None, missing_time_2=times[1] if len(times) > 1 else None, **kw))

	def decide_as_hr(self, name):
		doc = frappe.get_doc(REQUEST, name)
		frappe.set_user(self.hr)
		try:
			return ac.decide(name, 1, None, punch_fix.seen_token(doc))
		finally:
			frappe.set_user("Administrator")

	def refused(self, fn, *needles):
		with self.assertRaises((frappe.ValidationError, frappe.PermissionError)) as cm:
			fn()
		for needle in needles:
			self.assertIn(needle, str(cm.exception))
		return str(cm.exception)

	def test_a_manager_files_two_times_for_a_direct_report_and_hr_approves_it(self):
		out = self.raise_for(self.emp)
		doc = frappe.get_doc(REQUEST, out["name"])
		self.assertEqual(doc.reason, "On Duty")
		self.assertTrue(doc.get(ac.ACTING_BY), "stamped by the manager door")
		self.assertEqual(doc.alvoraa_needs_confirm, 0, "a manager's addition needs no Confirm, the person can say Not right")
		self.decide_as_hr(doc.name)
		self.assertEqual(frappe.db.get_value(ATT, {"employee": self.emp, "attendance_date": self.day}, "status"), "Present")
		self.assertEqual(frappe.db.count(CHECKIN, {"employee": self.emp, punch_fix.ADDED: doc.name}), 2)

	def test_the_manager_who_raised_it_cannot_decide_it(self):
		out = self.raise_for(self.emp)
		doc = frappe.get_doc(REQUEST, out["name"])
		self.refused(lambda: self.as_boss(lambda: ac.decide(doc.name, 1, None, punch_fix.seen_token(doc))))
		self.assertEqual(frappe.db.get_value(REQUEST, doc.name, "docstatus"), 0)

	def test_one_time_from_a_manager_is_refused_and_a_person_who_is_not_a_direct_report_is_refused(self):
		self.refused(lambda: self.raise_for(self.emp, times=("09:40",)), "needs two times")
		stranger, _u = self.staff("Stranger", boss=self.boss)
		other_boss = self.h._login("otherboss", ("Employee",))
		self.h._employee("Otherboss", other_boss)
		frappe.set_user(other_boss)
		try:
			self.refused(lambda: ac.raise_for_report(employee=stranger, from_date=self.day, reason="On Duty",
			                                         explanation="x", missing_time="09:40", missing_time_2="18:15"))
		finally:
			frappe.set_user("Administrator")
		self.assertFalse(frappe.db.exists(REQUEST, {"employee": stranger}))

	def test_a_stamp_posted_straight_to_the_document_does_not_open_the_manager_door(self):
		"""The same fields through REST or the Desk, as a manager who is not HR: refused. The door is the portal's."""
		frappe.set_user(self.boss_email)
		try:
			self.refused(lambda: frappe.get_doc({
				"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day, "reason": "On Duty",
				"explanation": "x", "alvoraa_missing_time": "09:40", punch_fix.SECOND: "18:15",
				ac.ACTING_BY: self.boss, "alvoraa_review_status": "Waiting"}).insert(), "Only the employee")
		finally:
			frappe.set_user("Administrator")

	def test_the_manager_door_without_times_is_unchanged_for_slice_096(self):
		out = self.as_boss(lambda: ac.raise_for_report(employee=self.emp, from_date=self.day, reason="On Duty",
		                                               explanation="Client visit"))
		self.assertTrue(out["name"])


	# ── ALV-789 (owner, 24 Dec 2026): a manager's timed request tells the person at once, with both times ──────────
	def notices(self, name):
		return frappe.get_all("Notification Log", filters={"document_type": "Attendance", "document_name": name},
		                      fields=["for_user", "subject", "description", "type"])

	def test_a_manager_cannot_start_the_four_reasons_for_today_for_a_report_one_day_or_several(self):
		today = frappe.utils.nowdate()
		for reason in ("On Duty", "Work From Home", "Field Work", "Training"):
			self.refused(lambda: self.as_boss(lambda: ac.raise_for_report(
				employee=self.emp, from_date=today, reason=reason, explanation="Client visit",
				missing_time="09:40", missing_time_2="18:15")), "These reasons can be sent from tomorrow, with both times.")
		self.refused(lambda: self.as_boss(lambda: ac.raise_for_report(
			employee=self.emp, from_date=frappe.utils.add_days(today, -2), to_date=today, reason="On Duty",
			explanation="Client visits")), "These reasons can be sent from tomorrow.")
		self.assertFalse(frappe.db.exists(REQUEST, {"employee": self.emp, "to_date": today}))

	def test_the_manager_door_never_asks_for_proof_whatever_the_switches_say(self):
		for fix, held in ((1, 0), (0, 1), (1, 1)):
			frappe.db.delete(REQUEST, {"employee": self.emp})
			frappe.db.set_value("Company", self.h.company, held_day.PROOF_FIX, fix, update_modified=False)
			frappe.db.set_value("Company", self.h.company, held_day.PROOF_HELD, held, update_modified=False)
			doc = frappe.get_doc(REQUEST, self.raise_for(self.emp)["name"])
			self.assertEqual(doc.alvoraa_proof_required, 0, "ordinary=%s held-day=%s" % (fix, held))

	def test_the_person_is_told_at_once_with_both_times_the_day_the_reason_and_who_filed_it(self):
		out = self.raise_for(self.emp)
		rows = self.notices(out["name"])
		self.assertEqual(len(rows), 1)
		self.assertEqual(rows[0].for_user, frappe.db.get_value("Employee", self.emp, "user_id"))
		self.assertEqual(rows[0].type, "Alert", "Alert, so Frappe never emails it")
		boss = frappe.db.get_value("Employee", {"user_id": self.boss_email}, "employee_name")
		for needle in ("On Duty", "9:40 AM", "6:15 PM"):
			self.assertIn(needle, rows[0].subject)
		self.assertTrue(rows[0].subject.startswith(held_reminders.D3_START), "the portal shows it by this start")
		self.assertIn(boss, rows[0].description)
		self.assertIn("6:15 PM", rows[0].description)

	def test_a_request_the_person_files_for_themselves_sends_no_notice(self):
		frappe.set_user(frappe.db.get_value("Employee", self.emp, "user_id"))
		try:
			out = ac.raise_correction(self.day, reason="On Duty", explanation="Client visit",
			                          missing_time="09:40", missing_time_2="18:15")
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.notices(out["name"]), [])

	def test_filing_still_succeeds_when_the_notice_cannot_be_written(self):
		with mock.patch.object(held_reminders, "tell_employee", side_effect=RuntimeError("boom")):
			out = self.raise_for(self.emp)
		self.assertTrue(frappe.db.exists(REQUEST, out["name"]))
		self.assertEqual(self.notices(out["name"]), [])

	def test_a_failed_notice_leaves_a_log_row_with_no_times_names_or_words(self):
		"""Security N2: the row holds the kind of error and the request name, nothing the person said or was told."""
		frappe.db.delete("Error Log", {"reference_doctype": REQUEST})   # request names repeat between runs; old rows are not this test's
		with mock.patch.object(held_reminders, "tell_employee", side_effect=RuntimeError("Meera 09:40 Client visit")):
			out = self.raise_for(self.emp)
		rows = frappe.get_all("Error Log", filters={"reference_doctype": REQUEST, "reference_name": out["name"]},
		                      fields=["method", "error"])
		self.assertEqual(len(rows), 1)
		self.assertIn("RuntimeError", rows[0].error)
		for private in ("09:40", "Client visit", "Meera", "Arjun"):
			self.assertNotIn(private, rows[0].error)

	def test_a_failed_morning_repair_leaves_a_log_row_with_no_times_names_or_words(self):
		"""Security N2 (what was left): the repair's own log line too holds the kind of error and the request name only."""
		out = self.raise_for(self.emp)
		frappe.db.delete("Notification Log", {"document_type": "Attendance", "document_name": out["name"]})
		frappe.db.delete("Error Log", {"reference_doctype": REQUEST, "reference_name": out["name"]})
		with mock.patch.object(held_reminders, "tell_employee", side_effect=RuntimeError("Meera 09:40 Client visit")):
			held_reminders._repair_told(self.h.company, frappe.utils.nowdate())
		rows = frappe.get_all("Error Log", filters={"reference_doctype": REQUEST, "reference_name": out["name"]},
		                      fields=["method", "error"])
		self.assertEqual(len(rows), 1)
		self.assertIn("RuntimeError", rows[0].error)
		for private in ("09:40", "Client visit", "Meera", "Arjun"):
			self.assertNotIn(private, rows[0].error)

	def test_the_next_morning_does_not_tell_again_and_makes_a_missing_notice_with_both_times(self):
		out = self.raise_for(self.emp)
		today = frappe.utils.nowdate()
		first = self.notices(out["name"])
		held_reminders._repair_told(self.h.company, today)   # other leftovers on this company may be told here; this request must not be
		self.assertEqual(self.notices(out["name"]), first, "told once at filing, not again in the morning")
		frappe.db.delete("Notification Log", {"document_type": "Attendance", "document_name": out["name"]})
		held_reminders._repair_told(self.h.company, today)
		rows = self.notices(out["name"])
		self.assertEqual(len(rows), 1)
		for needle in ("On Duty", "9:40 AM", "6:15 PM"):
			self.assertIn(needle, rows[0].subject)
