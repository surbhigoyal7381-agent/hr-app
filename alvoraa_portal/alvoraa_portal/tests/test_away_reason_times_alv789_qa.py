"""ALV-789 (slice 207), independent QA round. Written by the test engineer, not the author of the feature.

Fixture shape is the 087 / 085 / 770-QA one (shift 09:00-18:00, punch window 05:00-22:00, a day marked Absent by the
auto-marking with no scan). Everything goes through the real endpoints (`ac.raise_correction`, `ac.raise_for_report`,
`ac.decide`, `ac.withdraw`, `frappe.client.insert`), not helper calls. Every refusal has a control beside it.
"""

import frappe
from frappe import client as fclient
from frappe.utils import add_days, nowdate

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import attendance_levels as lv
from alvoraa_portal import held_day, punch_fix
from alvoraa_portal.tests import test_bulk_fix_096 as bf
from alvoraa_portal.tests import test_no_time_request_alv770_qa as qa770
from alvoraa_portal.tests import test_punch_fix_087 as base

REQUEST, ATT, CHECKIN = "Attendance Request", "Attendance", "Employee Checkin"
FOUR = ("On Duty", "Work From Home", "Field Work", "Training")


def setUpModule():
	qa770.setUpModule()


class AwayQa(base.PunchFixCase):
	absent_day = qa770.Qa.absent_day
	as_user = qa770.Qa.as_user
	login = qa770.Qa.login
	desk_doc = qa770.Qa.desk_doc
	rule_set = qa770.Qa.rule_set
	day_values = qa770.Qa.day_values
	hhmm = qa770.Qa.hhmm
	night_worker = qa770.Qa.night_worker

	def setUp(self):
		super().setUp()
		for field in (held_day.PROOF_FIX, held_day.PROOF_HELD):
			frappe.db.set_value("Company", self.h.company, field, 0, update_modified=False)

	# ── helpers ──────────────────────────────────────────────────────────────
	def clear_day(self):
		frappe.db.delete(REQUEST, {"employee": self.emp})
		frappe.db.delete(CHECKIN, {"employee": self.emp})
		frappe.db.delete(ATT, {"employee": self.emp, "attendance_date": self.day})

	def file(self, reason, t1="09:40", t2="18:15", why="Client visit", user=None, **kw):
		return self.as_user(user or self.emp_user, lambda: ac.raise_correction(
			self.day, reason=reason, explanation=why, missing_time=t1, missing_time_2=t2, **kw))

	def request_doc(self, **over):
		d = {"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day, "reason": "On Duty",
		     "explanation": "Desk entry", "alvoraa_review_status": "Waiting"}
		d.update(over)
		return d

	def waiting(self):
		return frappe.db.exists(REQUEST, {"employee": self.emp, "from_date": self.day})

	# ── 1. each of the four, end to end ──────────────────────────────────────
	def test_Q01_each_of_the_four_reasons_files_approves_and_the_day_is_present_with_typed_punches_and_hours(self):
		from alvoraa_portal.payroll_rules_apply import _punches, evaluate_attendance
		self.rule_set()
		for reason in FOUR:
			self.clear_day()
			att, _n = self.absent_day()
			out = self.file(reason)
			doc = frappe.get_doc(REQUEST, out["name"])
			self.assertEqual((doc.docstatus, doc.reason), (0, reason))
			self.assertFalse(self.added(doc.name), reason + ": nothing on the day before approval")
			self.assertEqual(self.day_values(att).status, "Absent", reason + ": still Absent while waiting")
			self.decide(doc.name)
			d = self.day_values(att)
			self.assertEqual(d.status, "Work From Home" if reason == "Work From Home" else "Present", reason)
			self.assertAlmostEqual(float(d.working_hours), 8.583, places=2, msg=reason)
			self.assertEqual((self.hhmm(d.in_time), self.hhmm(d.out_time)), ("09:40", "18:15"), reason)
			self.assertEqual(d.alvoraa_held, 0, reason)
			self.assertNotIn("no punches", d.alvoraa_rules_why or "", reason)
			self.assertEqual(sorted((self.hhmm(c.time), c.log_type) for c in self.added(doc.name)),
			                 [("09:40", "IN"), ("18:15", "OUT")], reason)
			self.assertEqual(_punches(self.emp, self.day)[4:6], (True, True), reason + ": both ends are typed, not scanned")
			v = evaluate_attendance(att)
			self.assertFalse(v and v.held, reason + ": the pay engine does not hold it")

	def test_Q02_work_from_home_keeps_its_status_in_the_stored_row_and_in_the_after_snapshot(self):
		att, _n = self.absent_day()
		out = self.file("Work From Home")
		self.decide(out["name"])
		doc = frappe.get_doc(REQUEST, out["name"])
		self.assertIn("Work From Home", doc.alvoraa_fix_after)
		self.assertEqual(frappe.db.get_value(ATT, att, "status"), "Work From Home")

	def test_Q03_a_one_day_request_with_a_to_date_equal_to_the_from_date_is_fine_and_a_to_date_after_it_is_refused(self):
		self.absent_day()
		self.refused(lambda: self.as_user(self.emp_user, lambda: ac.raise_correction(
			self.day, add_days(self.day, 1), "On Duty", "x", missing_time="09:40", missing_time_2="18:15")),
			"one day at a time")
		self.assertFalse(self.waiting())
		self.assertTrue(self.as_user(self.emp_user, lambda: ac.raise_correction(
			self.day, self.day, "On Duty", "x", missing_time="09:40", missing_time_2="18:15"))["name"])

	# ── 2. the doors: employee, REST, Desk (HR), Data Import ─────────────────
	def test_Q04_rest_insert_as_the_employee_with_two_times_files_and_approves(self):
		att, _n = self.absent_day()
		res = self.as_user(self.emp_user, lambda: fclient.insert(self.request_doc(
			alvoraa_missing_time="09:40", **{punch_fix.SECOND: "18:15"})))
		self.decide(res["name"])
		self.assertEqual(frappe.db.get_value(ATT, att, "status"), "Present")

	def test_Q05_rest_insert_with_no_time_is_refused_for_the_employee_and_for_hr_on_every_one_of_the_four(self):
		self.absent_day()
		for who in (self.emp_user, self.hr):
			for reason in FOUR:
				self.refused(lambda: self.as_user(who, lambda: fclient.insert(self.request_doc(reason=reason))), "no punches")
		self.assertFalse(self.waiting(), "nothing was created")

	def test_Q06_a_data_import_style_insert_with_no_time_is_refused_and_with_two_times_is_accepted(self):
		def imp(**over):
			d = frappe.get_doc(self.request_doc(**over))
			d.flags.in_import = True
			d.flags.ignore_permissions = True
			return d.insert().name
		self.absent_day()
		self.refused(lambda: self.as_user("Administrator", lambda: imp()), "no punches")
		name = self.as_user("Administrator", lambda: imp(alvoraa_missing_time="09:40", **{punch_fix.SECOND: "18:15"}))
		self.assertEqual(frappe.db.get_value(REQUEST, name, "docstatus"), 0)

	def test_Q07_hr_on_the_desk_files_two_times_for_the_employee_and_a_different_hr_approves_but_the_filer_cannot(self):
		att, _n = self.absent_day()
		name = self.as_user(self.hr, lambda: frappe.get_doc(self.request_doc(
			alvoraa_missing_time="09:40", **{punch_fix.SECOND: "18:15"})).insert(ignore_permissions=True).name)
		print("Q07 filer approving own filing is refused with:", self.refused(lambda: self.decide(name, by=self.hr))[:160])
		self.assertEqual(frappe.db.get_value(REQUEST, name, "docstatus"), 0, "the filer's own approval changed nothing")
		self.decide(name, by=self.h.hr2)
		self.assertEqual(frappe.db.get_value(ATT, att, "status"), "Present")

	def test_Q08_the_employee_cannot_decide_their_own_request_and_cannot_post_one_for_a_colleague(self):
		self.absent_day()
		out = self.file("On Duty")
		print("Q08 employee deciding own is refused with:", self.refused(lambda: self.as_user(self.emp_user, lambda: ac.decide(
			out["name"], 1, None, punch_fix.seen_token(frappe.get_doc(REQUEST, out["name"])))))[:160])
		self.assertEqual(frappe.db.get_value(REQUEST, out["name"], "docstatus"), 0)
		other = self.h._employee("Colleague")
		att = self.h._attendance(other, status="Absent", in_time=False)
		att.submit()
		self.refused(lambda: self.as_user(self.emp_user, lambda: fclient.insert(self.request_doc(
			employee=other, alvoraa_missing_time="09:40", **{punch_fix.SECOND: "18:15"}))))
		self.assertFalse(frappe.db.exists(REQUEST, {"employee": other}))

	def test_Q09_an_hr_manager_of_another_company_cannot_file_or_decide_for_this_companys_employee(self):
		att, _n = self.absent_day()
		foreign_hr = self.login("fhr", ("HR Manager",))
		self.h._employee("Foreign", foreign_hr, company=self.h.other_company)
		self.refused(lambda: self.as_user(foreign_hr, lambda: frappe.get_doc(self.request_doc(
			alvoraa_missing_time="09:40", **{punch_fix.SECOND: "18:15"})).insert()))
		self.assertFalse(self.waiting())
		out = self.file("On Duty")
		print("Q09 foreign HR deciding is refused with:", self.refused(lambda: self.decide(out["name"], by=foreign_hr))[:160])
		self.assertEqual(frappe.db.get_value(ATT, att, "status"), "Absent")

	# ── 3. what must not have moved ──────────────────────────────────────────
	def test_Q10_an_old_waiting_no_time_request_is_still_approvable_for_each_of_the_four(self):
		for reason in FOUR:
			self.clear_day()
			att, _n = self.absent_day()
			name = self.desk_doc("Administrator", reason=reason, predate=True)
			self.decide(name)
			self.assertEqual(frappe.db.get_value(REQUEST, name, "docstatus"), 1, reason)
			print("Q10 old no-time %s approved: day is %s, %s h" % (reason, self.day_values(att).status, self.day_values(att).working_hours))

	def test_Q11_a_range_with_no_times_is_unchanged_and_a_range_with_times_is_refused(self):
		self.absent_day()
		day2 = add_days(self.day, 1)
		a2 = frappe.get_doc({"doctype": ATT, "employee": self.emp, "company": self.h.company, "attendance_date": day2,
		                     "status": "Absent", "shift": base.hd.SHIFT})
		a2.insert(ignore_permissions=True)
		a2.submit()
		out = self.as_user(self.emp_user, lambda: ac.raise_correction(self.day, day2, "Training", "Course"))
		self.assertEqual(frappe.db.get_value(REQUEST, out["name"], ["from_date", "to_date"]), (frappe.utils.getdate(self.day), frappe.utils.getdate(day2)))
		self.decide(out["name"])
		self.assertEqual(frappe.db.get_value(REQUEST, out["name"], "docstatus"), 1, "the range is approved as before")

	def test_Q12_a_half_day_with_times_is_refused_on_every_door_and_a_half_day_without_times_still_files(self):
		self.absent_day()
		self.refused(lambda: self.file("On Duty", half_day=1, half_day_date=self.day), "A half day cannot have times")
		for who in (self.hr, "Administrator"):
			self.refused(lambda: self.as_user(who, lambda: fclient.insert(self.request_doc(
				half_day=1, half_day_date=self.day, alvoraa_missing_time="09:40", **{punch_fix.SECOND: "13:00"}))),
				"A half day cannot have times")
		self.assertFalse(self.waiting())
		self.assertTrue(self.as_user(self.emp_user, lambda: ac.raise_correction(
			self.day, reason="On Duty", explanation="Half day on a visit", half_day=1, half_day_date=self.day))["name"])

	# ── 4. the order of the two times ────────────────────────────────────────
	def test_Q13_out_before_in_and_the_same_minute_are_refused_for_every_reason_and_nothing_is_swapped_or_stored(self):
		self.absent_day()
		for reason in FOUR:
			self.refused(lambda: self.file(reason, "18:15", "09:40"), "You left before you came in. Check the two times.")
			self.refused(lambda: self.file(reason, "09:40", "09:40"))
		self.assertFalse(self.waiting())

	def test_Q14_a_manager_who_types_out_before_in_gets_the_third_person_sentence_with_the_first_name_only(self):
		self.absent_day()
		boss_login = self.login("qboss", ("Employee",))
		boss = self.h._employee("Qboss", boss_login)
		e = frappe.get_doc("Employee", self.emp)
		e.reports_to = boss
		e.save(ignore_permissions=True)
		first = frappe.db.get_value("Employee", self.emp, "first_name")
		text = self.refused(lambda: self.as_user(boss_login, lambda: ac.raise_for_report(
			employee=self.emp, from_date=self.day, reason="Field Work", explanation="Client visit",
			missing_time="18:15", missing_time_2="09:40")), "left before coming in. Check the two times.")
		self.assertIn(first, text)
		self.assertFalse(self.waiting())
		out = self.as_user(boss_login, lambda: ac.raise_for_report(
			employee=self.emp, from_date=self.day, reason="Field Work", explanation="Client visit",
			missing_time="09:40", missing_time_2="18:15"))
		self.assertTrue(out["name"], "control: the right order from the same manager files")

	def test_Q15_a_night_shift_takes_the_out_time_on_the_next_day_through_the_new_form_and_ends_present(self):
		emp, login, att = self.night_worker()
		out = self.as_user(login, lambda: ac.raise_correction(self.day, reason="Field Work", explanation="Night delivery",
		                                                       missing_time="22:05", missing_time_2="05:55"))
		self.decide(out["name"])
		rows = sorted((str(c.time), c.log_type) for c in self.added(out["name"]))
		self.assertEqual(rows, [("%s 22:05:00" % self.day, "IN"), ("%s 05:55:00" % add_days(self.day, 1), "OUT")])
		d = self.day_values(att)
		self.assertEqual((d.status, d.alvoraa_held), ("Present", 0))
		self.assertAlmostEqual(float(d.working_hours), 7.833, places=2)

	def test_Q16_a_night_shift_out_time_in_the_evening_before_the_in_time_is_still_refused(self):
		emp, login, att = self.night_worker()
		self.refused(lambda: self.as_user(login, lambda: ac.raise_correction(
			self.day, reason="Field Work", explanation="x", missing_time="23:30", missing_time_2="22:05")))

	# ── 5. the shape of the day ──────────────────────────────────────────────
	def test_Q17_a_day_that_already_has_two_scans_refuses_two_times_and_a_no_time_away_request_still_files(self):
		self.day_of([("09:00", "IN"), ("17:30", "OUT")], status="Present")
		self.refused(lambda: self.file("On Duty"), "short day")
		self.assertFalse(self.waiting())
		self.assertTrue(self.as_user(self.emp_user, lambda: ac.raise_correction(self.day, reason="On Duty", explanation="Client visit"))["name"])

	def test_Q18_a_held_day_with_one_scan_takes_one_time_under_an_away_reason_and_keeps_the_reason(self):
		att, _n = self.day_of([("09:00", "IN")], status="Present")
		self.assertEqual(frappe.db.get_value(ATT, att, "status"), "Held", "fixture: one scan holds the day")
		out = self.file("On Duty", "18:10", None)
		doc = frappe.get_doc(REQUEST, out["name"])
		print("Q18 held day, On Duty + one time: reason=%s log=%s" % (doc.reason, doc.alvoraa_missing_log))
		self.decide(doc.name)
		self.assertEqual(frappe.db.get_value(ATT, att, "status"), "Present")

	def test_Q19_an_unmarked_day_refuses_times_in_words_and_still_files_with_no_times(self):
		text = self.refused(lambda: self.file("On Duty"))
		print("Q19 unmarked day with times is refused with:", text)
		self.assertFalse(self.waiting())
		self.assertTrue(self.as_user(self.emp_user, lambda: ac.raise_correction(self.day, reason="On Duty", explanation="Client visit"))["name"])

	def _take_the_day_off_back(self, holiday_list):
		frappe.db.delete("Holiday", {"parent": holiday_list, "holiday_date": self.day, "description": "Day off"})
		frappe.clear_cache()
		frappe.clear_document_cache("Holiday List", holiday_list)

	def test_Q20_a_day_off_with_times_files_and_either_approves_with_real_hours_or_is_refused_cleanly(self):
		# The list the employee really resolves to (the company's), with this day added as a day off. Rolled back with the test.
		from erpnext.setup.doctype.employee.employee import get_holiday_list_for_employee
		hl = frappe.get_doc("Holiday List", get_holiday_list_for_employee(self.emp, raise_exception=False))
		hl.append("holidays", {"holiday_date": self.day, "description": "Day off"})
		hl.save(ignore_permissions=True)
		frappe.clear_cache()
		self.addCleanup(self._take_the_day_off_back, hl.name)   # a list the whole site shares: put it back, whatever happens
		att, _n = self.absent_day()
		out = self.file("On Duty")
		print("Q20 day off, timed On Duty FILED:", frappe.db.get_value(REQUEST, out["name"], ["reason", "alvoraa_missing_time"]))
		try:
			self.decide(out["name"])
			d = self.day_values(att)
			print("Q20 day off, approved: status=%s hours=%s held=%s punches=%d" % (d.status, d.working_hours, d.alvoraa_held, len(self.added(out["name"]))))
			self.assertEqual(d.alvoraa_held, 0)
		except (frappe.ValidationError, frappe.PermissionError) as e:
			print("Q20 day off, approval refused:", str(e)[:200])
			self.assertEqual(frappe.db.get_value(ATT, att, "status"), "Absent", "refused, so the day is untouched")
			self.assertFalse(self.added(out["name"]), "and no punch was left behind")
		frappe.db.delete(REQUEST, {"employee": self.emp})
		text = self.refused(lambda: self.as_user(self.emp_user, lambda: ac.raise_correction(self.day, reason="On Duty", explanation="Client visit")), "Holiday")
		print("Q20 control: a no-time request on a day off is refused by Frappe HR itself, not by this slice")

	def test_Q21_a_person_with_no_shift_files_no_time_as_before_and_is_refused_times_in_words(self):
		frappe.db.set_value("Employee", self.emp, "default_shift", None)
		att = frappe.get_doc({"doctype": ATT, "employee": self.emp, "company": self.h.company, "attendance_date": self.day,
		                      "status": "Absent"})
		att.insert(ignore_permissions=True)
		att.submit()
		self.assertTrue(self.as_user(self.emp_user, lambda: ac.raise_correction(self.day, reason="On Duty", explanation="Client visit"))["name"])
		frappe.db.delete(REQUEST, {"employee": self.emp})
		self.refused(lambda: self.file("On Duty"), "No shift is set, so times cannot be added. Ask HR to set one.")   # D4, fixed in round 1

	def test_Q22_a_second_request_for_the_same_day_is_refused_while_the_first_is_waiting(self):
		self.absent_day()
		self.file("On Duty")
		self.refused(lambda: self.file("Training", "09:30", "17:30"))
		self.assertEqual(frappe.db.count(REQUEST, {"employee": self.emp, "from_date": self.day}), 1)

	# ── 6. taking it back, undoing it ────────────────────────────────────────
	def test_Q23_withdrawn_before_approval_leaves_the_day_absent_and_nothing_to_approve(self):
		att, _n = self.absent_day()
		out = self.file("On Duty")
		self.as_user(self.emp_user, lambda: ac.withdraw(out["name"]))
		self.assertEqual(frappe.db.get_value(REQUEST, out["name"], "alvoraa_review_status"), "Withdrawn")
		self.assertEqual(frappe.db.get_value(ATT, att, "status"), "Absent")
		self.assertFalse(self.added(out["name"]))
		self.refused(lambda: self.decide(out["name"]))
		self.assertTrue(self.file("On Duty")["name"], "and the day can be asked again")

	def test_Q24_undo_after_approval_takes_both_punches_back_and_the_day_is_judged_again_for_work_from_home_too(self):
		for reason in ("On Duty", "Work From Home"):
			self.clear_day()
			att, _n = self.absent_day()
			out = self.file(reason)
			self.decide(out["name"])
			self.assertNotEqual(frappe.db.get_value(ATT, att, "status"), "Absent")
			frappe.db.set_value(REQUEST, out["name"], {"alvoraa_disputed_on": frappe.utils.now_datetime(),
			                                           "alvoraa_dispute_reason": "not my times"})
			self.as_user(self.h.hr2, lambda: punch_fix.undo_change(out["name"], "the employee is right"))
			d = self.day_values(att)
			self.assertEqual(d.status, "Absent", reason + ": back to Absent with no punches")
			self.assertEqual(frappe.db.count(CHECKIN, {"employee": self.emp, "skip_auto_attendance": 0}), 0, reason)
			self.assertEqual(frappe.db.count(CHECKIN, {punch_fix.ADDED: out["name"]}), 2, reason + ": nothing deleted")

	def test_Q25_cancel_after_approval_is_refused_and_the_day_stays(self):
		att, _n = self.absent_day()
		out = self.file("Training")
		self.decide(out["name"])
		self.refused(lambda: self.as_user("Administrator", lambda: frappe.get_doc(REQUEST, out["name"]).cancel()), "Raise a new request")
		self.assertEqual(frappe.db.get_value(ATT, att, "status"), "Present")

	# ── 7. the stamp cannot be forged ────────────────────────────────────────
	def test_Q26_the_manager_stamp_posted_by_the_employee_hr_or_a_manager_on_any_door_is_cleared_or_refused(self):
		self.absent_day()
		boss_login = self.login("sboss", ("Employee",))
		boss = self.h._employee("Sboss", boss_login)
		for who in (self.emp_user, self.hr, boss_login, "Administrator"):
			frappe.db.delete(REQUEST, {"employee": self.emp})
			try:
				res = self.as_user(who, lambda: fclient.insert(self.request_doc(
					alvoraa_missing_time="09:40", **{punch_fix.SECOND: "18:15", ac.ACTING_BY: boss, ac.ACTING_TOLD: "Not needed"})))
			except (frappe.ValidationError, frappe.PermissionError):
				continue   # refused at the door: closed
			self.assertFalse(frappe.db.get_value(REQUEST, res["name"], ac.ACTING_BY), "the forged stamp was kept for " + str(who))

	def test_Q27_a_manager_cannot_file_for_a_skip_level_or_a_stranger_or_a_person_with_a_login_who_does_not_report_to_them(self):
		self.absent_day()
		boss_login = self.login("tboss", ("Employee",))
		boss = self.h._employee("Tboss", boss_login)
		mid_login = self.login("tmid", ("Employee",))
		mid = self.h._employee("Tmid", mid_login)
		e, m = frappe.get_doc("Employee", self.emp), frappe.get_doc("Employee", mid)
		e.reports_to, m.reports_to = mid, boss
		e.save(ignore_permissions=True)
		m.save(ignore_permissions=True)
		self.refused(lambda: self.as_user(boss_login, lambda: ac.raise_for_report(
			employee=self.emp, from_date=self.day, reason="On Duty", explanation="x", missing_time="09:40", missing_time_2="18:15")))
		self.assertFalse(self.waiting())
		self.assertTrue(self.as_user(mid_login, lambda: ac.raise_for_report(
			employee=self.emp, from_date=self.day, reason="On Duty", explanation="x", missing_time="09:40", missing_time_2="18:15"))["name"],
			"control: the direct manager files")

	# ── 8. slice 177 levels: the behaviour change ────────────────────────────
	def test_Q28_under_the_manager_only_rule_an_employees_timed_request_is_stamped_manager_then_hr_where_a_no_time_one_was_manager_only(self):
		was = frappe.db.get_default(lv.RULE_KEY)
		self.addCleanup(frappe.db.set_default, lv.RULE_KEY, was or "")
		frappe.db.set_default(lv.RULE_KEY, "manager_only")
		self.day_of([("09:00", "IN"), ("17:30", "OUT")], status="Present")
		no_time = self.as_user(self.emp_user, lambda: ac.raise_correction(self.day, reason="On Duty", explanation="Client visit"))
		stamp_old = frappe.db.get_value(REQUEST, no_time["name"], lv.F_RULE)
		self.clear_day()
		self.absent_day()
		timed = self.file("On Duty")
		stamp_new = frappe.db.get_value(REQUEST, timed["name"], lv.F_RULE)
		print("Q28 levels, rule manager_only: no-time On Duty =", stamp_old, "| timed On Duty =", stamp_new)
		self.assertEqual((stamp_old, stamp_new), ("Manager only", "Manager then HR"))

	def test_Q31_the_day_sheet_shows_a_waiting_away_request_with_both_typed_times_and_its_note(self):
		self.absent_day()
		self.file("Field Work", why="Delivery round")
		sheet = self.as_user(self.emp_user, lambda: punch_fix.day_sheet(self.day))
		r = sheet["request"]
		self.assertEqual((r["time"], r["time_2"], r["state"], r["note"]), ("09:40", "18:15", "waiting", "Delivery round"))

	def test_Q32_an_employees_timed_request_with_no_written_reason_is_refused_by_the_server_owner_decision_24_dec(self):
		self.absent_day()
		text = self.refused(lambda: self.file("On Duty", why=""), "A reason is needed")
		print("Q32 server says:", text)
		self.assertFalse(self.waiting())

	def test_Q33_a_second_time_sent_without_a_first_is_dropped_and_the_request_files_with_no_times(self):
		self.day_of([("09:00", "IN"), ("17:30", "OUT")], status="Present")
		out = self.as_user(self.emp_user, lambda: ac.raise_correction(
			self.day, reason="On Duty", explanation="Client visit", missing_time=None, missing_time_2="18:15"))
		doc = frappe.get_doc(REQUEST, out["name"])
		print("Q33 only a second time sent: first=%r second=%r" % (doc.alvoraa_missing_time, doc.get(punch_fix.SECOND)))
		self.assertFalse(doc.alvoraa_missing_time or doc.get(punch_fix.SECOND), "nothing half-stored")

	def test_Q34_a_timed_away_request_follows_the_missing_time_proof_switch_like_add_missing_time_and_not_the_other_one(self):
		"""`proof_needed(company, True)` reads the held / missing-time switch, the one `punch_fix.send` reads. The no-time
		away request read the other (typed-fix) switch. So a company with only the missing-time switch on is now asked for
		proof on a timed On Duty request, where it was not asked before."""
		self.absent_day()
		frappe.db.set_value("Company", self.h.company, held_day.PROOF_FIX, 1, update_modified=False)
		self.assertTrue(self.file("On Duty")["name"], "the other switch alone does not stop a timed away request")
		frappe.db.delete(REQUEST, {"employee": self.emp})
		frappe.db.set_value("Company", self.h.company, held_day.PROOF_FIX, 0, update_modified=False)
		frappe.db.set_value("Company", self.h.company, held_day.PROOF_HELD, 1, update_modified=False)
		text = self.refused(lambda: self.file("On Duty"))
		print("Q34 missing-time proof switch ON, timed On Duty, no file:", text)

	# ── 9. cost: database calls, measured ────────────────────────────────────
	def test_Q29_database_calls_for_filing_and_approving_a_timed_away_request_against_a_no_time_one(self):
		import frappe.database.database as dbmod
		counts = {}

		def counted(label, fn):
			n, orig = [0], dbmod.Database.sql

			def sql(self_, *a, **kw):
				n[0] += 1
				return orig(self_, *a, **kw)
			dbmod.Database.sql = sql
			try:
				res = fn()
			finally:
				dbmod.Database.sql = orig
			counts[label] = n[0]
			return res

		for r in (1, 2):
			self.clear_day()
			self.absent_day()
			timed = counted("file_timed_r%d" % r, lambda: self.file("On Duty"))
			counted("approve_timed_r%d" % r, lambda: self.decide(timed["name"]))
			self.clear_day()
			self.day_of([("09:00", "IN"), ("17:30", "OUT")], status="Present")
			plain = counted("file_notime_r%d" % r, lambda: self.as_user(self.emp_user, lambda: ac.raise_correction(
				self.day, reason="On Duty", explanation="Client visit")))
			counted("approve_notime_r%d" % r, lambda: self.decide(plain["name"]))
			# the same two times through the older missed-punch door (ALV-770), the like-for-like figure
			self.clear_day()
			self.absent_day()
			old = counted("file_770_r%d" % r, lambda: self.as_user(self.emp_user, lambda: punch_fix.send(
				self.day, '["09:40", "18:15"]', None, "Forgot to scan")))
			counted("approve_770_r%d" % r, lambda: self.decide(old["name"]))
		print("Q29 QUERY COUNTS", counts)
		self.assertLessEqual(counts["file_timed_r2"], counts["file_770_r2"] + 15, counts)
		self.assertLessEqual(counts["approve_timed_r2"], counts["approve_770_r2"] + 15, counts)


class AwayQaBulk096(bf.BulkCase):
	"""Slice 096 must not have moved: a manager's range of days with an away reason and no times."""

	def test_Q30_a_managers_five_day_range_with_no_times_files_as_before_and_one_day_too(self):
		emp, _login = self.staff("Kiran")
		self.absent_run(emp)
		out = self.file(emp, reason="On Duty", text="Client visits all week")
		self.assertTrue(out, "the range is filed")
		self.assertTrue(self.count(emp) >= 1)
		one_emp, _l = self.staff("Lata")
		self.absent(one_emp, self.day)
		out2 = self.file(one_emp, first=self.day, last=self.day, reason="Training", text="Course")
		self.assertTrue(out2)
		self.assertEqual(self.count(one_emp), 1)
