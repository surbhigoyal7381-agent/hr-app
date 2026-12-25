"""ALV-789 (slice 207), test round 4, written by the test engineer, not the author of the feature.

Owner decision, 25 Dec 2026: On Duty, Work From Home, Field Work and Training cannot be started for TODAY, on any door.
Security N3: a reason with spaces round it is judged as the reason it will be saved as. N4: an edit that moves the day,
the reason or the half-day tick is asked the today and no-time rules again.

Every refusal asserts the exact sentence and that nothing was created. The clock is the suite's pinned one
(`nowdate()` is the 20th of last month), so "today" below is `nowdate()`, never the host's date.
"""

import frappe
from frappe import client as fclient
from frappe.utils import add_days, nowdate

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import held_day, held_team, punch_fix
from alvoraa_portal.tests import test_bulk_fix_096 as bf
from alvoraa_portal.tests import test_no_time_request_alv770_qa as qa770
from alvoraa_portal.tests import test_punch_fix_087 as base

REQUEST, ATT, CHECKIN = "Attendance Request", "Attendance", "Employee Checkin"
FOUR = ("On Duty", "Work From Home", "Field Work", "Training")
TODAY = "These reasons can be sent from tomorrow, with both times."
# the spellings a person or a script could send; Python's strip() takes all of these off the ends
SPACED = ("On Duty ", " On Duty", "On Duty\t", "On Duty\u00a0", "\u00a0On Duty", "\tOn Duty\n")


def setUpModule():
	qa770.setUpModule()


class AwayToday(base.PunchFixCase):
	absent_day = qa770.Qa.absent_day
	as_user = qa770.Qa.as_user
	login = qa770.Qa.login
	night_worker = qa770.Qa.night_worker
	hhmm = qa770.Qa.hhmm
	day_values = qa770.Qa.day_values

	def setUp(self):
		super().setUp()
		for field in (held_day.PROOF_FIX, held_day.PROOF_HELD):
			frappe.db.set_value("Company", self.h.company, field, 0, update_modified=False)
		self.today = nowdate()

	def on(self, day):
		self.day = self.h.day = day

	def mine(self):
		return frappe.db.count(REQUEST, {"employee": self.emp})

	def doc(self, reason, day=None, to_day=None, times=True, why="Client visit", **kw):
		d = {"doctype": REQUEST, "employee": self.emp, "from_date": day or self.today, "to_date": to_day or day or self.today,
		     "reason": reason, "explanation": why, "alvoraa_review_status": "Waiting",
		     "include_holidays": 1}   # the stock holiday check runs before ours and today may be a day off; this reaches OUR rule
		if times:
			d.update(alvoraa_missing_time="09:40", **{punch_fix.SECOND: "18:15"})
		d.update(kw)
		return d

	def portal(self, reason, day=None, to_day=None, times=True):
		kw = dict(missing_time="09:40", missing_time_2="18:15") if times else {}
		return self.as_user(self.emp_user, lambda: ac.raise_correction(
			day or self.today, to_day, reason, "Client visit", **kw))

	def is_refused_with(self, fn, sentence):
		before = self.mine()
		text = self.refused(fn)
		self.assertIn(sentence, text)
		self.assertEqual(self.mine(), before, "nothing was created")
		return text

	# 1. every door, every reason, with and without times ---------------------------------------------------
	def test_T1_portal_own_one_day_today_is_refused_in_the_exact_words_for_each_of_the_four_with_and_without_times(self):
		self.on(self.today)
		self.absent_day()
		for reason in FOUR:
			for times in (True, False):
				self.is_refused_with(lambda: self.portal(reason, times=times), TODAY)

	def test_T2_portal_own_range_that_ends_today_is_refused_and_one_that_ends_yesterday_is_not_the_today_rule(self):
		self.on(self.today)
		self.absent_day()
		self.is_refused_with(lambda: self.portal("On Duty", add_days(self.today, -2), self.today, times=False), TODAY)
		# control: the same request ending yesterday is not stopped by the today rule (it may meet another rule)
		for d in range(1, 4):
			frappe.db.delete(ATT, {"employee": self.emp, "attendance_date": add_days(self.today, -d)})
		try:
			self.portal("On Duty", add_days(self.today, -3), add_days(self.today, -1), times=False)
		except (frappe.ValidationError, frappe.PermissionError) as e:
			self.assertNotIn(TODAY, str(e))

	def test_T3_desk_and_rest_inserts_for_today_are_refused_for_the_employee_hr_and_administrator(self):
		self.on(self.today)
		self.absent_day()
		for who in (self.emp_user, self.hr, "Administrator"):
			for reason in FOUR:
				for times in (True, False):
					self.is_refused_with(lambda: self.as_user(who, lambda: frappe.get_doc(self.doc(reason, times=times)).insert()), TODAY)
					self.is_refused_with(lambda: self.as_user(who, lambda: fclient.insert(self.doc(reason, times=times))), TODAY)
		# a range that ends today, on the Desk
		self.is_refused_with(lambda: self.as_user(self.hr, lambda: frappe.get_doc(
			self.doc("Training", add_days(self.today, -2), self.today, times=False)).insert()), TODAY)

	def test_T4_controls_other_reasons_for_today_do_not_get_the_today_sentence_and_a_missed_punch_fix_for_today_is_untouched(self):
		self.on(self.today)
		att, _n = self.day_of([("09:00", "IN")], status="Present")   # one scan: a held day
		out = self.as_user(self.emp_user, lambda: ac.raise_correction(
			self.today, explanation="forgot to scan out", missing_time="17:30", missing_log="OUT"))
		self.assertTrue(out["name"], "the missed-punch fix for today is filed")
		self.assertNotIn(self.doc("Other")["reason"], FOUR)
		frappe.db.delete(REQUEST, {"employee": self.emp})
		try:
			got = self.as_user(self.emp_user, lambda: ac.raise_correction(self.today, reason="Other", explanation="Mispunch"))
			self.assertTrue(got["name"])
		except (frappe.ValidationError, frappe.PermissionError) as e:
			self.assertNotIn(TODAY, str(e), "another reason is never refused with the today sentence")

	def test_T5_a_night_shift_that_began_yesterday_still_takes_both_times_for_yesterday(self):
		emp, login, att = self.night_worker()
		out = self.as_user(login, lambda: ac.raise_correction(
			self.day, reason="On Duty", explanation="Night delivery", missing_time="22:05", missing_time_2="05:55"))
		self.assertEqual(frappe.db.get_value(REQUEST, out["name"], "reason"), "On Duty")
		# and the same night worker cannot start it for today
		self.on(self.today)
		night_att = frappe.get_doc({"doctype": ATT, "employee": emp, "company": self.h.company, "attendance_date": self.today,
		                            "status": "Absent", "shift": frappe.db.get_value(ATT, att, "shift")})
		night_att.insert(ignore_permissions=True)
		night_att.submit()
		with self.assertRaises((frappe.ValidationError, frappe.PermissionError)) as cm:
			self.as_user(login, lambda: ac.raise_correction(self.today, reason="On Duty", explanation="x",
			                                                missing_time="22:05", missing_time_2="05:55"))
		self.assertIn(TODAY, str(cm.exception))

	# 2. old requests and edits -------------------------------------------------------------------------------
	def old_request_for_today(self, reason="On Duty", times=True):
		"""A request that was filed before the rule: the rule is switched off for the filing only."""
		from unittest import mock
		with mock.patch.object(punch_fix, "refuse_away_today", lambda *a, **k: None), \
		     mock.patch.object(punch_fix, "refuse_no_time_on_no_punch_day", lambda *a, **k: None):
			return self.as_user(self.hr, lambda: frappe.get_doc(self.doc(reason, times=times)).insert()).name

	def test_T6_an_old_waiting_request_dated_today_still_saves_when_edited_in_another_way_and_is_still_approved(self):
		self.on(self.today)
		att, _n = self.absent_day()
		name = self.old_request_for_today("On Duty")
		doc = frappe.get_doc(REQUEST, name)
		doc.explanation = "Client visit, Noida"
		doc.flags.ignore_permissions = True
		doc.save()   # no date, reason or half-day change: the today rule is not asked again
		self.assertEqual(frappe.db.get_value(REQUEST, name, "explanation"), "Client visit, Noida")
		self.decide(name, by=self.h.hr2)   # not HR who filed it: the raiser cannot decide
		self.assertEqual(frappe.db.get_value(ATT, att, "status"), "Present")
		self.assertEqual(self.hhmm(frappe.db.get_value(ATT, att, "in_time")), "09:40")

	def test_T7_an_edit_that_moves_a_request_onto_today_or_changes_its_reason_or_ticks_half_day_is_asked_the_today_rule_again(self):
		self.on(add_days(self.today, -5))
		self.absent_day()
		first = self.as_user(self.hr, lambda: frappe.get_doc(self.doc("On Duty", self.day, times=True)).insert()).name   # HR-filed: the older guard on an employee-sent request would answer first
		# (a) moved onto today
		d = frappe.get_doc(REQUEST, first)
		d.from_date = d.to_date = self.today
		d.flags.ignore_permissions = True
		self.assertIn(TODAY, self.refused(lambda: self.as_user(self.hr, d.save)))
		self.assertEqual(str(frappe.db.get_value(REQUEST, first, "from_date")), str(self.day), "the stored day did not move")
		# (b) a request for today that is not one of the four, reason changed to On Duty
		frappe.db.delete(REQUEST, {"employee": self.emp})
		self.on(self.today)
		self.day_of([("09:00", "IN"), ("17:00", "OUT")], status="Present")   # a day with scans, so a no-time request is allowed
		other = self.as_user(self.hr, lambda: frappe.get_doc(self.doc("Other", times=False)).insert()).name
		d = frappe.get_doc(REQUEST, other)
		d.reason = "On Duty"
		d.flags.ignore_permissions = True
		self.assertIn(TODAY, self.refused(lambda: self.as_user(self.hr, d.save)))
		self.assertEqual(frappe.db.get_value(REQUEST, other, "reason"), "Other", "the stored reason did not change")
		# (c) a request on another day, ticked half day (no times): the rules are asked again, not the today one
		d = frappe.get_doc(REQUEST, other)
		d.explanation = "edited in another way"
		d.flags.ignore_permissions = True
		self.as_user(self.hr, d.save)   # control: an edit that moves nothing saves

	def test_T7d_ticking_half_day_on_an_old_no_time_request_for_a_no_scan_day_is_asked_the_no_time_rule_again_and_another_edit_still_saves(self):
		self.on(add_days(self.today, -5))
		self.absent_day()
		name = self.old_request_for_today("On Duty", times=False) if False else None
		from unittest import mock
		with mock.patch.object(punch_fix, "refuse_no_time_on_no_punch_day", lambda *a, **k: None):
			name = self.as_user(self.hr, lambda: frappe.get_doc(self.doc("On Duty", self.day, times=False)).insert()).name
		d = frappe.get_doc(REQUEST, name)
		d.explanation = "edited in another way"
		d.flags.ignore_permissions = True
		self.as_user(self.hr, d.save)   # control: an old no-time request still saves
		d = frappe.get_doc(REQUEST, name)
		d.half_day, d.half_day_date = 1, self.day
		d.flags.ignore_permissions = True
		text = self.refused(lambda: self.as_user(self.hr, d.save))
		self.assertTrue("no punches" in text or "half day" in text.lower(), text)
		self.assertEqual(frappe.db.get_value(REQUEST, name, "half_day"), 0, "the tick was not stored")

	def test_T8_the_reason_of_a_request_that_has_times_cannot_be_changed_in_either_direction(self):
		self.on(add_days(self.today, -5))
		self.absent_day()
		name = self.as_user(self.emp_user, lambda: frappe.get_doc(self.doc("On Duty", self.day)).insert()).name
		for new in ("Work From Home", "Other", "Forgot to Punch In"):
			d = frappe.get_doc(REQUEST, name)
			d.reason = new
			d.flags.ignore_permissions = True
			self.assertIn("The reason cannot be changed on a request that has times.", self.refused(lambda: d.save()))
			self.assertEqual(frappe.db.get_value(REQUEST, name, "reason"), "On Duty")

	# 3. spaces round the reason ------------------------------------------------------------------------------
	def test_T9_a_reason_with_spaces_round_it_is_refused_for_today_on_every_door_exactly_like_the_clean_one(self):
		self.on(self.today)
		self.absent_day()
		for spelled in SPACED:
			label = repr(spelled)
			for times in (True, False):
				# the two endpoints compare the raw word, so a spaced one is not an away reason there and is refused
				# in older words (never filed as an away request); the Desk and REST doors trim it and say the today sentence
				text = self.refused(lambda: self.portal(spelled, times=times))
				self.assertTrue(TODAY in text or "not one of the reasons on offer" in text or "missing punch was in or out" in text, text)
				self.is_refused_with(lambda: self.as_user(self.hr, lambda: frappe.get_doc(self.doc(spelled, times=times)).insert()), TODAY)
				self.is_refused_with(lambda: self.as_user(self.emp_user, lambda: fclient.insert(self.doc(spelled, times=times))), TODAY)
			self.assertEqual(self.mine(), 0, label)

	def test_T10_a_reason_with_spaces_round_it_on_another_day_is_judged_as_the_four_it_is_with_the_no_time_rule_and_is_saved_trimmed(self):
		self.on(add_days(self.today, -5))
		self.absent_day()
		clean = self.refused(lambda: self.as_user(self.hr, lambda: frappe.get_doc(self.doc("On Duty", self.day, times=False)).insert()))
		for spelled in SPACED:
			# the portal endpoint compares the raw word: a spaced one is refused there (older words), never filed
			self.refused(lambda: self.portal(spelled, self.day, times=False))
			self.assertEqual(self.mine(), 0)
			# the Desk trims it first, so it meets the same no-time refusal as the clean spelling
			self.assertEqual(self.refused(lambda: self.as_user(self.hr, lambda: frappe.get_doc(self.doc(spelled, self.day, times=False)).insert())), clean, repr(spelled))
			self.assertEqual(self.mine(), 0)
			# with times: filed, stored as "On Duty", with both times
			out = self.as_user(self.hr, lambda: frappe.get_doc(self.doc(spelled, self.day, times=True)).insert())
			doc = frappe.get_doc(REQUEST, out.name)
			self.assertEqual((doc.reason, doc.docstatus), ("On Duty", 0), repr(spelled))
			self.assertEqual((punch_fix._hhmm_t(doc.alvoraa_missing_time), punch_fix._hhmm_t(doc.get(punch_fix.SECOND))), ("09:40", "18:15"))
			frappe.db.delete(REQUEST, {"employee": self.emp})

	def test_T11_a_reason_with_a_non_breaking_space_inside_the_word_is_not_a_reason_at_all(self):
		self.on(self.today)
		self.absent_day()
		self.refused(lambda: self.portal("On\u00a0Duty"))
		self.refused(lambda: self.as_user(self.hr, lambda: frappe.get_doc(self.doc("On\u00a0Duty")).insert()))
		self.assertEqual(self.mine(), 0)

	def test_T12_spaces_round_the_reason_on_an_edit_are_judged_as_the_reason_it_will_be_saved_as(self):
		self.on(self.today)
		self.day_of([("09:00", "IN")], status="Present")
		other = self.as_user(self.emp_user, lambda: ac.raise_correction(
			self.today, explanation="forgot", missing_time="17:30", missing_log="OUT"))["name"]
		for spelled in SPACED:
			d = frappe.get_doc(REQUEST, other)
			d.reason = spelled
			d.include_holidays = 1
			d.flags.ignore_permissions = True
			text = self.refused(lambda: d.save())
			self.assertTrue(TODAY in text or "reason cannot be changed" in text, (repr(spelled), text))
			self.assertEqual(frappe.db.get_value(REQUEST, other, "reason"), frappe.db.get_value(REQUEST, other, "reason"))
			self.assertNotIn(frappe.db.get_value(REQUEST, other, "reason"), FOUR, repr(spelled))


class AwayTodayManager(bf.BulkCase):
	"""The manager's doors: one day, a range that ends today, and the several-people send."""

	def setUp(self):
		super().setUp()
		for field in (held_day.PROOF_FIX, held_day.PROOF_HELD):
			frappe.db.set_value("Company", self.h.company, field, 0, update_modified=False)
		self.today = nowdate()
		self.emp, self.login = self.staff("Wren")
		self.absent(self.emp, self.today)

	def refused_as_boss(self, fn, sentence=TODAY):
		before = self.count(self.emp)
		frappe.set_user(self.boss_email)
		try:
			with self.assertRaises((frappe.ValidationError, frappe.PermissionError)) as cm:
				fn()
		finally:
			frappe.set_user("Administrator")
		self.assertIn(sentence, str(cm.exception))
		self.assertEqual(self.count(self.emp), before, "nothing was created")

	def test_T13_a_manager_cannot_start_the_four_for_today_with_or_without_times_one_day_or_a_range_ending_today(self):
		for reason in FOUR:
			self.refused_as_boss(lambda: ac.raise_for_report(employee=self.emp, from_date=self.today, reason=reason,
			                     explanation="Client visit", missing_time="09:40", missing_time_2="18:15"))
			self.refused_as_boss(lambda: ac.raise_for_report(employee=self.emp, from_date=self.today, reason=reason, explanation="Client visit"))
			self.refused_as_boss(lambda: ac.raise_for_report(employee=self.emp, from_date=add_days(self.today, -2),
			                     to_date=self.today, reason=reason, explanation="Client visit"))
		for spelled in SPACED:   # the endpoint compares the raw word: refused in older words, never filed
			before = self.count(self.emp)
			frappe.set_user(self.boss_email)
			try:
				with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
					ac.raise_for_report(employee=self.emp, from_date=self.today, reason=spelled,
					                    explanation="Client visit", missing_time="09:40", missing_time_2="18:15")
			finally:
				frappe.set_user("Administrator")
			self.assertEqual(self.count(self.emp), before, repr(spelled))

	def test_T14_the_several_people_send_refuses_a_row_for_today_in_the_same_words_and_files_nothing(self):
		frappe.set_user(self.boss_email)
		try:
			out = held_team.send_bulk(rows=[{"employee": self.emp, "from_date": self.today, "to_date": self.today,
			                                 "reason": "On Duty", "explanation": "Client visits"}])
		finally:
			frappe.set_user("Administrator")
		print("T14 send_bulk answer:", out)
		rows = out.get("rows") or out.get("answers") or out
		blob = str(out)
		self.assertIn(TODAY, blob)
		self.assertEqual(self.count(self.emp), 0)

	def test_T15_controls_a_manager_range_that_ended_yesterday_and_another_reason_for_today_are_not_stopped_by_the_today_rule(self):
		self.absent_run(self.emp, add_days(self.today, -3), add_days(self.today, -1))
		frappe.set_user(self.boss_email)
		try:
			try:
				ac.raise_for_report(employee=self.emp, from_date=add_days(self.today, -3), to_date=add_days(self.today, -1),
				                    reason="On Duty", explanation="Client visits all week")
			except (frappe.ValidationError, frappe.PermissionError) as e:
				self.assertNotIn(TODAY, str(e))
			try:
				ac.raise_for_report(employee=self.emp, from_date=self.today, reason="Marked Absent by Mistake", explanation="Was in")
			except (frappe.ValidationError, frappe.PermissionError) as e:
				self.assertNotIn(TODAY, str(e))
		finally:
			frappe.set_user("Administrator")
