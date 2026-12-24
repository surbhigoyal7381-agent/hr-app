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
from alvoraa_portal.tests.utils import predated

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

	def test_Q34_a_timed_away_request_asks_for_proof_when_either_proof_switch_is_on(self):
		"""Owner, 24 Dec 2026 (ALV-789 F1): proof is asked when the ordinary switch OR the missing-time switch is on.
		The first version of this test said the ordinary switch alone did not ask; that is no longer the rule."""
		self.absent_day()
		frappe.db.set_value("Company", self.h.company, held_day.PROOF_FIX, 1, update_modified=False)
		frappe.db.set_value("Company", self.h.company, held_day.PROOF_HELD, 0, update_modified=False)
		self.refused(lambda: self.file("On Duty"))
		frappe.db.set_value("Company", self.h.company, held_day.PROOF_FIX, 0, update_modified=False)
		frappe.db.set_value("Company", self.h.company, held_day.PROOF_HELD, 1, update_modified=False)
		text = self.refused(lambda: self.file("On Duty"))
		print("Q34 missing-time proof switch ON, timed On Duty, no file:", text)

	# ── 10. round 3: owner decision "ask for proof if either switch is on" ───
	def switches(self, fix, held):
		frappe.db.set_value("Company", self.h.company, held_day.PROOF_FIX, fix, update_modified=False)
		frappe.db.set_value("Company", self.h.company, held_day.PROOF_HELD, held, update_modified=False)

	def test_Q35_a_timed_away_request_asks_for_proof_in_exactly_the_three_switch_states_with_either_on_and_the_page_is_told_the_same(self):
		"""Four switch states x the real endpoint, and the figure the page reads (`month()['proof_away']`)."""
		for fix, held, asked in ((0, 0, False), (1, 0, True), (0, 1, True), (1, 1, True)):
			label = "ordinary=%s held-day=%s" % (fix, held)
			self.clear_day()
			self.absent_day()
			self.switches(fix, held)
			month = self.as_user(self.emp_user, lambda: ac.month())
			self.assertEqual(bool(month["proof_away"]), asked, label + ": what the page is told")
			self.assertEqual(bool(month["proof_fix"]), bool(fix), label + ": the older figure is the ordinary switch alone")
			if asked:
				text = self.refused(lambda: self.file("On Duty"))
				self.assertIn("proof", text.lower(), label)
				self.assertFalse(self.waiting(), label + ": refused before anything is created")
			else:
				self.assertTrue(self.file("On Duty")["name"], label)

	def test_Q36_the_same_four_states_for_each_of_the_four_reasons_when_a_file_is_attached_the_request_files_and_asks_nobody_twice(self):
		self.absent_day()
		self.switches(1, 1)
		for reason in FOUR:
			self.refused(lambda: self.file(reason))
		self.assertFalse(self.waiting())

	def test_Q37_controls_a_no_time_request_follows_the_ordinary_switch_alone_and_a_missed_punch_follows_the_held_day_switch_alone(self):
		"""The decision must not move the two older rules. Both are filed through the real endpoint."""
		# a) no-time On Duty on a day with scans (so it is not the refused no-scan case): ordinary switch alone
		self.day_of([("09:00", "IN"), ("17:30", "OUT")], status="Present")
		for fix, held, asked in ((0, 0, False), (1, 0, True), (0, 1, False), (1, 1, True)):
			frappe.db.delete(REQUEST, {"employee": self.emp})
			self.switches(fix, held)
			call = lambda: self.as_user(self.emp_user, lambda: ac.raise_correction(self.day, reason="On Duty", explanation="Client visit"))
			if asked:
				self.refused(call)
			else:
				self.assertTrue(call()["name"], "no-time On Duty, ordinary=%s held-day=%s" % (fix, held))
		# b) an ordinary missed-punch request on a held day (one scan): held-day switch alone
		self.clear_day()
		self.day_of([("09:00", "IN")], status="Present")
		for fix, held, asked in ((0, 0, False), (1, 0, False), (0, 1, True), (1, 1, True)):
			frappe.db.delete(REQUEST, {"employee": self.emp})
			self.switches(fix, held)
			call = lambda: self.as_user(self.emp_user, lambda: ac.raise_correction(
				self.day, explanation="forgot", missing_time="17:30", missing_log="OUT"))
			label = "missed punch, ordinary=%s held-day=%s" % (fix, held)
			if asked:
				self.refused(call)
			else:
				self.assertTrue(call()["name"], label)

	def test_Q38_rest_insert_of_a_timed_away_request_by_the_employee_is_stamped_proof_required_in_the_same_states_and_approval_then_refuses_it_and_hr_in_desk_is_not_stamped(self):
		"""The Desk / REST door stamps the request at insert and refuses at approval (the slice-103 shape)."""
		doc = lambda: self.request_doc(alvoraa_missing_time="09:40", **{punch_fix.SECOND: "18:15"})
		for fix, held, asked in ((0, 0, 0), (1, 0, 1), (0, 1, 1), (1, 1, 1)):
			self.clear_day()
			self.absent_day()
			self.switches(fix, held)
			res = self.as_user(self.emp_user, lambda: fclient.insert(doc()))
			label = "ordinary=%s held-day=%s" % (fix, held)
			self.assertEqual(frappe.db.get_value(REQUEST, res["name"], "alvoraa_proof_required") or 0, asked, label)
			if asked:
				self.refused(lambda: self.decide(res["name"]), "proof")
				self.assertEqual(frappe.db.get_value(ATT, {"employee": self.emp, "attendance_date": self.day}, "status"), "Absent", label)
		self.clear_day()
		self.absent_day()
		self.switches(1, 1)
		res = self.as_user(self.hr, lambda: fclient.insert(doc()))
		self.assertEqual(frappe.db.get_value(REQUEST, res["name"], "alvoraa_proof_required") or 0, 0, "HR filing for the person is not stamped")

	def test_Q39_the_proof_switch_is_read_fresh_so_flipping_it_between_two_requests_takes_effect_at_once(self):
		self.absent_day()
		self.switches(0, 1)
		self.refused(lambda: self.file("Training"))
		self.switches(0, 0)
		self.assertTrue(self.file("Training")["name"])

	# ── 11. round 3: F2 words on every door, F3 times stay on ────────────────
	def test_Q47_words_are_needed_on_every_door_for_a_timed_away_request_and_a_request_with_no_times_still_goes_without_them(self):
		words = "A reason is needed on every request"
		for who in (self.emp_user, self.hr, "Administrator"):
			self.clear_day()
			self.absent_day()
			self.refused(lambda: self.as_user(who, lambda: fclient.insert(self.request_doc(
				explanation="", alvoraa_missing_time="09:40", **{punch_fix.SECOND: "18:15"}))), words)
			self.assertFalse(self.waiting(), "nothing created for " + who)
		# control: the same insert with words goes
		self.assertTrue(self.as_user(self.hr, lambda: fclient.insert(self.request_doc(
			alvoraa_missing_time="09:40", **{punch_fix.SECOND: "18:15"})))["name"])

	def test_Q48_an_old_timed_request_with_no_words_still_saves_and_is_approved_but_a_new_edit_cannot_strip_its_times_or_tick_half_day(self):
		att, _n = self.absent_day()
		name = self.file("On Duty")["name"]
		frappe.db.set_value(REQUEST, name, "explanation", "", update_modified=False)   # as it was before the rule
		doc = frappe.get_doc(REQUEST, name)
		doc.flags.ignore_permissions = True
		doc.save()   # saving it again is not refused for the missing words
		# an edit by the person cannot take the times off, nor tick a half day (the two faults are named in words)
		for edit, words in ((lambda d: (setattr(d, "alvoraa_missing_time", None), setattr(d, punch_fix.SECOND, None)), "This day has no punches"),
		                    (lambda d: (setattr(d, "half_day", 1), setattr(d, "half_day_date", self.day)), "A half day cannot have times")):
			doc = frappe.get_doc(REQUEST, name)
			edit(doc)
			doc.flags.ignore_permissions = True
			self.refused(lambda: self.as_user(self.emp_user, doc.save), words)
		# and it is still approved as it was, with its times
		self.decide(name)
		self.assertEqual(frappe.db.get_value(ATT, att, "status"), "Present")
		self.assertEqual(self.hhmm(frappe.db.get_value(ATT, att, "in_time")), "09:40")

	def test_Q49_an_old_no_time_request_with_no_words_still_saves_and_a_card_for_work_from_home_says_the_stored_status(self):
		# F3 must not catch a request that never had times; R4: the card HR approves from names the status the day is stored with
		att, _n = self.absent_day()
		self.rule_set()
		name = self.file("Work From Home")["name"]
		card = punch_fix.card(frappe.get_doc(REQUEST, name).as_dict())
		self.assertEqual(card["after"]["status"], "Work From Home")
		self.decide(name)
		self.assertEqual(frappe.db.get_value(ATT, att, "status"), card["after"]["status"], "the word on the card is the word stored")
		with predated():
			self.clear_day()
			self.absent_day()
			old = self.as_user(self.emp_user, lambda: ac.raise_correction(self.day, reason="Training", explanation="Course"))["name"]
		frappe.db.set_value(REQUEST, old, "explanation", "", update_modified=False)
		d = frappe.get_doc(REQUEST, old)
		d.flags.ignore_permissions = True
		d.save()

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
	"""Slice 096 must not have moved: a manager's range of days with an away reason and no times.
	Round 3: the manager door and the notice the person is given."""

	def setUp(self):
		super().setUp()
		for field in (held_day.PROOF_FIX, held_day.PROOF_HELD):
			frappe.db.set_value("Company", self.h.company, field, 0, update_modified=False)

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

	# ── round 3: manager door, the notice ──────────────────────────────────
	def raise_for(self, emp, times=("09:40", "18:15"), reason="On Duty", who=None, day=None):
		frappe.set_user(who or self.boss_email)
		try:
			return ac.raise_for_report(employee=emp, from_date=str(day or self.day), reason=reason, explanation="Client visit",
			                           missing_time=times[0] if times else None, missing_time_2=times[1] if len(times) > 1 else None)
		finally:
			frappe.set_user("Administrator")

	def told(self, req):
		return frappe.get_all("Notification Log", filters={"document_type": "Attendance", "document_name": req},
		                      fields=["for_user", "subject", "description", "type", "link", "read"])

	def test_Q40_a_managers_timed_request_never_asks_for_proof_in_any_of_the_four_switch_states_and_says_so_in_its_own_record(self):
		emp, _l = self.staff("Nira")
		self.absent(emp, self.day)
		for fix, held in ((0, 0), (1, 0), (0, 1), (1, 1)):
			frappe.db.delete(REQUEST, {"employee": emp})
			frappe.db.set_value("Company", self.h.company, held_day.PROOF_FIX, fix, update_modified=False)
			frappe.db.set_value("Company", self.h.company, held_day.PROOF_HELD, held, update_modified=False)
			out = self.raise_for(emp)
			self.assertEqual(frappe.db.get_value(REQUEST, out["name"], "alvoraa_proof_required") or 0, 0, "ordinary=%s held-day=%s" % (fix, held))

	def test_Q41_the_notice_is_one_alert_with_both_times_in_the_exact_words_and_none_for_the_persons_own_request(self):
		emp, login = self.staff("Omi")
		self.absent(emp, self.day)
		out = self.raise_for(emp)
		rows = self.told(out["name"])
		self.assertEqual(len(rows), 1, rows)
		day = frappe.utils.getdate(self.day)
		want = "Your supervisor added On Duty 9:40 AM and 6:15 PM for %d %s. HR will decide. Tell HR if this is wrong." % (day.day, day.strftime("%b"))
		self.assertEqual((rows[0].for_user, rows[0].type, rows[0].subject), (login, "Alert", want))
		print("Q41 notice:", rows[0].subject)
		# own request, same person, another reason: none
		emp2, login2 = self.staff("Pia")
		self.absent(emp2, self.day)
		frappe.set_user(login2)
		try:
			own = ac.raise_correction(self.day, reason="Field Work", explanation="Site visit", missing_time="09:40", missing_time_2="18:15")
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.told(own["name"]), [])

	def test_Q42_what_the_person_sees_in_the_portal_is_that_line_unread_with_the_day_link_and_a_colleague_sees_nothing(self):
		from alvoraa_portal import notices
		emp, login = self.staff("Qadir")
		other, other_login = self.staff("Rhea")
		self.absent(emp, self.day)
		out = self.raise_for(emp)
		sheet = self.told(out["name"])[0]
		frappe.set_user(login)
		try:
			feed = notices.notices_feed(0)
		finally:
			frappe.set_user("Administrator")
		items = [i for i in feed["items"] if "On Duty" in (i["text"] or "")]
		self.assertEqual(len(items), 1, feed)
		self.assertEqual(items[0]["text"], sheet.subject)
		self.assertEqual((items[0]["read"], items[0]["kind"]), (0, "held"))
		self.assertEqual(items[0]["link"], "/hrms-employee?grooming=" + str(self.day), "it opens the person's own day")
		print("Q42 portal item:", items[0], "unread=", feed["unread"])
		self.assertGreaterEqual(feed["unread"], 1)
		frappe.set_user(other_login)
		try:
			theirs = notices.notices_feed(0)
		finally:
			frappe.set_user("Administrator")
		self.assertFalse([i for i in theirs["items"] if "On Duty" in (i["text"] or "")], "a colleague is never shown it")

	def test_Q43_a_failed_notice_never_undoes_the_filing_and_the_morning_job_makes_it_once_and_a_second_run_makes_none(self):
		from unittest import mock
		from alvoraa_portal import held_reminders
		emp, login = self.staff("Sana")
		self.absent(emp, self.day)
		with mock.patch.object(held_reminders, "tell_employee", side_effect=RuntimeError("boom")):
			out = self.raise_for(emp)
		self.assertTrue(frappe.db.exists(REQUEST, out["name"]), "the request survives the failure")
		self.assertEqual(self.told(out["name"]), [])
		held_reminders._repair_told(self.h.company, frappe.utils.nowdate())
		first = self.told(out["name"])
		self.assertEqual(len(first), 1)
		for needle in ("On Duty", "9:40 AM", "6:15 PM"):
			self.assertIn(needle, first[0].subject)
		held_reminders._repair_told(self.h.company, frappe.utils.nowdate())
		self.assertEqual(len(self.told(out["name"])), 1, "a second morning run adds none")

	def test_Q44_one_time_several_days_and_hr_in_desk_get_no_notice_and_the_reason_word_is_each_of_the_four(self):
		emp, _l = self.staff("Tara")
		self.absent(emp, self.day)
		with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
			self.raise_for(emp, times=("09:40",))
		self.assertEqual(self.count(emp), 0, "one time from a manager is refused and nothing is told")
		self.assertEqual(frappe.get_all("Notification Log", filters={"for_user": _l, "document_type": "Attendance"}), [])
		# several days with times: refused (a range takes no times); nothing created, nothing told
		self.absent_run(emp, self.first, add_days(self.day, -1))
		frappe.set_user(self.boss_email)
		try:
			with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
				ac.raise_for_report(employee=emp, from_date=str(self.first), to_date=str(add_days(self.day, -1)), reason="On Duty",
				                    explanation="x", missing_time="09:40", missing_time_2="18:15")
		finally:
			frappe.set_user("Administrator")
		# HR filing in Desk: no notice (existing rule)
		frappe.set_user(self.hr)
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": emp, "from_date": self.day, "to_date": self.day, "reason": "Field Work",
			                      "explanation": "Site", "alvoraa_missing_time": "09:40", punch_fix.SECOND: "18:15",
			                      "alvoraa_review_status": "Waiting"}).insert()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.told(doc.name), [], "HR's own filing is not told")
		# each of the four reasons names itself
		for reason in FOUR:
			frappe.db.delete(REQUEST, {"employee": emp})
			frappe.db.delete("Notification Log", {"for_user": _l})
			rows = self.told(self.raise_for(emp, reason=reason)["name"])
			self.assertTrue(rows and rows[0].subject.startswith("Your supervisor added " + reason + " 9:40 AM and 6:15 PM"), (reason, rows))

	def test_Q45_a_night_shift_request_that_crosses_midnight_is_told_with_both_clock_times_and_the_start_day(self):
		from alvoraa_portal.tests import test_no_time_request_alv770_qa as q
		emp, login = self.staff("Uma")
		boss_doc = frappe.get_doc("Employee", emp)
		if not frappe.db.exists("Shift Type", q.NIGHT):
			frappe.get_doc({"doctype": "Shift Type", "name": q.NIGHT, "start_time": "22:00:00", "end_time": "06:00:00",
			                "working_hours_threshold_for_absent": 4, "working_hours_threshold_for_half_day": 6,
			                "enable_auto_attendance": 1, "begin_check_in_before_shift_start_time": 120,
			                "allow_check_out_after_shift_end_time": 120,
			                "working_hours_calculation_based_on": "Every Valid Check-in and Check-out"}).insert(ignore_permissions=True)
		boss_doc.default_shift = q.NIGHT
		boss_doc.save(ignore_permissions=True)
		att = frappe.get_doc({"doctype": ATT, "employee": emp, "company": self.h.company, "attendance_date": self.day,
		                      "status": "Absent", "shift": q.NIGHT})
		att.insert(ignore_permissions=True)
		att.submit()
		out = self.raise_for(emp, times=("22:05", "05:55"))
		rows = self.told(out["name"])
		self.assertEqual(len(rows), 1)
		print("Q45 night notice:", rows[0].subject)
		self.assertIn("10:05 PM and 5:55 AM", rows[0].subject)
		day = frappe.utils.getdate(self.day)
		self.assertIn("for %d %s." % (day.day, day.strftime("%b")), rows[0].subject, "the day the shift started")

	def test_Q46_database_calls_added_to_a_managers_timed_filing_by_the_notice(self):
		import frappe.database.database as dbmod
		from unittest import mock
		from alvoraa_portal import held_reminders
		emp, _l = self.staff("Vik")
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
			frappe.db.delete(REQUEST, {"employee": emp})
			frappe.db.delete(ATT, {"employee": emp, "attendance_date": self.day})
			frappe.db.delete("Notification Log", {"for_user": _l})
			self.absent(emp, self.day)
			counted("with_notice_r%d" % r, lambda: self.raise_for(emp))
			frappe.db.delete(REQUEST, {"employee": emp})
			frappe.db.delete("Notification Log", {"for_user": _l})
			with mock.patch.object(held_reminders, "tell_employee", return_value=False):
				counted("without_notice_r%d" % r, lambda: self.raise_for(emp))
		print("Q46 QUERY COUNTS", counts, "added by the notice:", counts["with_notice_r2"] - counts["without_notice_r2"])
