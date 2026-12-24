"""ALV-770 (slice 203), independent QA round. Written by the test engineer, not the author of the feature.

Everything goes through real documents and the real endpoints (`punch_fix.send`, `ac.decide`, `ac.raise_for_report`,
`punch_fix.confirm`, `register_notice.open_notices`), not only helper calls. Fixture shape is the 087 / 085 one the
engineer's own file uses (shift 09:00-18:00, punch window 05:00-22:00, day marked Absent by the auto-marking with no scan).
"""

import json
import unittest
from unittest import mock
from datetime import datetime, time, timedelta

import frappe
from frappe.utils import add_days, get_datetime, getdate

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import held_day, punch_fix, register_notice
from alvoraa_portal.tests import test_punch_fix_087 as base

REQUEST = "Attendance Request"
CHECKIN = "Employee Checkin"
ATT = "Attendance"
NIGHT = "ALV770 QA Night Shift"

FILING = "This day has no punches, so HR needs the times."
APPROVAL = "This request has no times and the day has no punches"


def setUpModule():
	base.setUpModule()
	register_notice.after_migrate()
	frappe.clear_cache()


class Qa(base.PunchFixCase):
	# ── fixtures, built the way the app builds them ──────────────────────────
	def absent_day(self, employee=None, **extra):
		"""Marked Absent by the auto-marking: no scan, no in time, made by Administrator."""
		return self.day_of([], employee=employee, status="Absent", in_time=False, **extra)

	def as_user(self, user, fn):
		frappe.set_user(user)
		try:
			return fn()
		finally:
			frappe.set_user("Administrator")

	def send_as_employee(self, times, note="I worked but did not scan", user=None, day=None):
		return self.as_user(user or self.emp_user,
		                    lambda: punch_fix.send(day or self.day, json.dumps(times) if isinstance(times, list) else times, None, note))

	def raise_as_employee(self, reason, explanation="Mispunch"):
		return self.as_user(self.emp_user, lambda: ac.raise_correction(self.day, reason=reason, explanation=explanation))

	def desk_doc(self, by, reason="Other", times=None, predate=False, **extra):
		"""A request typed in as `by` the way the Desk / REST / Data Import do it (a plain document insert).
		`predate=True` skips only the filing refusal, to stand for a request filed before ALV-770 that is still waiting."""
		doc = {"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day, "reason": reason,
		       "explanation": "Desk entry", "alvoraa_review_status": "Waiting"}
		if times:
			doc["alvoraa_missing_time"] = times[0]
			if len(times) > 1:
				doc[punch_fix.SECOND] = times[1]
		doc.update(extra)

		real = punch_fix.refuse_no_time_on_no_punch_day

		def go():
			d = frappe.get_doc(doc)
			if predate:
				with mock.patch.object(punch_fix, "refuse_no_time_on_no_punch_day",
				                       lambda d_, at: None if at == "filing" else real(d_, at)):
					d.insert(ignore_permissions=True)
			else:
				d.insert(ignore_permissions=True)
			return d.name
		return self.as_user(by, go)

	def login(self, tag, roles):
		return self.h._login(tag, roles)

	def rule_set(self, special=None):
		if frappe.db.exists("Alvoraa Payroll Rule Set", self.h.company):
			frappe.delete_doc("Alvoraa Payroll Rule Set", self.h.company, force=True, ignore_permissions=True)
		rs = frappe.get_doc({"doctype": "Alvoraa Payroll Rule Set", "company": self.h.company, "enabled": 1,
		                     "grace_minutes": 6, "free_reds_per_month": 2, "special_day_multiplier": 2,
		                     "leave_threshold_days": 15, "accrual_month_days": 30,
		                     "special_day_holiday_list": special,
		                     "slabs": [{"percent_from": 0, "percent_to": 50, "quarters_off": 2, "raises_red": 0},
		                               {"percent_from": 50, "percent_to": 90, "quarters_off": 1, "raises_red": 0},
		                               {"percent_from": 90, "percent_to": 98.9, "quarters_off": 0, "raises_red": 1},
		                               {"percent_from": 98.9, "percent_to": 100, "quarters_off": 0, "raises_red": 0}],
		                     "mark_rates": [{"grade": "Junior", "amount_per_mark": 100}]})
		rs.flags.ignore_permissions = True
		rs.insert()
		frappe.clear_document_cache("Alvoraa Payroll Rule Set", rs.name)
		return rs

	def day_values(self, att):
		return frappe.db.get_value(ATT, att, ["status", "working_hours", "in_time", "out_time", "alvoraa_held",
		                                      "alvoraa_rules_why", "attendance_request"], as_dict=True)

	def hhmm(self, value):
		return str(value)[11:16]

	# ── 1. the whole journey, through the real endpoints ─────────────────────
	def test_QA1_employee_two_times_filed_then_approved_makes_two_added_punches_and_a_fresh_present_day(self):
		self.rule_set()
		att, _n = self.absent_day()
		from alvoraa_portal.payroll_rules_apply import evaluate_attendance
		evaluate_attendance(att)
		self.assertIn("Marked absent with no punches", frappe.db.get_value(ATT, att, "alvoraa_rules_why"), "control: old verdict")
		out = self.send_as_employee(["09:05", "18:00"])
		self.assertEqual(frappe.db.get_value(REQUEST, out["name"], "docstatus"), 0, "filed, not yet approved")
		self.assertFalse(self.added(out["name"]), "nothing is on the day before approval")
		self.decide(out["name"])
		added = sorted((self.hhmm(c.time), c.log_type) for c in self.added(out["name"]))
		self.assertEqual(added, [("09:05", "IN"), ("18:00", "OUT")])
		for c in self.added(out["name"]):
			self.assertEqual(c.attendance, att, "linked to the day")
		d = self.day_values(att)
		self.assertEqual(d.status, "Present")
		self.assertAlmostEqual(float(d.working_hours), 8.917, places=2)
		self.assertEqual((self.hhmm(d.in_time), self.hhmm(d.out_time)), ("09:05", "18:00"))
		self.assertEqual(d.alvoraa_held, 0)
		self.assertNotIn("no punches", d.alvoraa_rules_why or "")
		self.assertEqual(d.attendance_request, out["name"])
		# the record names what happened to the day
		doc = frappe.get_doc(REQUEST, out["name"])
		self.assertTrue(doc.alvoraa_fix_before and doc.alvoraa_fix_after)

	def test_QA2_the_two_time_day_costs_about_what_a_one_time_day_costs_in_database_calls_filing_and_approving(self):
		"""Each flow run twice; the second run of each is the figure, so first-call cache fills are not counted."""
		import frappe.database.database as dbmod
		counts = {}

		def counted(label, fn):
			n = [0]
			orig = dbmod.Database.sql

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

		def reset(day_times):
			frappe.db.delete(REQUEST, {"employee": self.emp})
			frappe.db.delete(ATT, {"employee": self.emp, "attendance_date": self.day})
			frappe.db.delete(CHECKIN, {"employee": self.emp})
			if day_times:
				self.day_of(day_times, status="Held")
			else:
				self.absent_day()

		for round_ in (1, 2):
			reset([])
			two = counted("file2_r%d" % round_, lambda: self.send_as_employee(["09:05", "18:00"]))
			counted("approve2_r%d" % round_, lambda: self.decide(two["name"]))
			reset([("09:00", "IN")])
			one = counted("file1_r%d" % round_, lambda: self.send_as_employee("18:00"))
			counted("approve1_r%d" % round_, lambda: self.decide(one["name"]))
		print("QUERY COUNTS", counts)
		self.assertLessEqual(counts["file2_r2"], counts["file1_r2"] * 2 + 10, counts)
		self.assertLessEqual(counts["approve2_r2"], counts["approve1_r2"] * 2 + 10, counts)

	# ── 2. refusals at filing and at approval ────────────────────────────────
	def test_QA3_no_time_is_refused_at_the_employees_own_door_for_every_missed_punch_reason_in_every_filing_shape(self):
		self.absent_day()
		for reason in ("Forgot to Punch In", "Forgot to Punch Out", "Missed Punch Both Ways", "Marked Absent by Mistake", "Other"):
			self.refused(lambda: self.raise_as_employee(reason), FILING)
			# the Desk / REST / import shape, signed in as the employee: a plain insert, with and without permission checks
			self.refused(lambda: self.desk_doc(self.emp_user, reason=reason), FILING)

			def data_import():
				d = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
				                    "reason": reason, "explanation": "import row", "alvoraa_review_status": "Waiting"})
				d.flags.in_import = True
				d.insert(ignore_permissions=True)
			self.refused(lambda: self.as_user(self.emp_user, data_import), FILING)
		self.assertFalse(frappe.db.exists(REQUEST, {"employee": self.emp, "from_date": self.day}))

	def test_QA4_a_half_day_and_a_request_already_waiting_with_a_work_away_reason_file_and_are_approved_as_before(self):
		"""ALV-789: a one-day, whole-day request with a work-away reason and no time is refused at filing on this kind
		of day. A half day (it cannot carry times) files as before, and one that was already waiting is approved."""
		for reason in ("On Duty", "Work From Home", "Field Work", "Training"):
			frappe.db.delete(REQUEST, {"employee": self.emp})
			frappe.db.delete(ATT, {"employee": self.emp, "attendance_date": self.day})
			self.absent_day()
			frappe.db.set_value("Company", self.h.company, held_day.PROOF_FIX, 0, update_modified=False)
			frappe.set_user(self.emp_user)
			try:
				half = ac.raise_correction(self.day, reason=reason, explanation="Half day away", half_day=1,
				                           half_day_date=self.day)
			except frappe.ValidationError as e:
				self.fail("%s half day was refused: %s" % (reason, e))
			finally:
				frappe.set_user("Administrator")
			self.assertTrue(half["name"], reason)
			frappe.db.delete(REQUEST, {"employee": self.emp})
			name = self.desk_doc("Administrator", reason=reason, predate=True)
			self.decide(name)
			self.assertTrue(frappe.db.get_value(ATT, {"employee": self.emp, "attendance_date": self.day}, "status"), reason)

	def test_QA5_the_desk_hole_is_closed_hr_system_manager_administrator_rest_and_import_cannot_approve_a_no_time_request(self):
		self.absent_day()
		sm = self.login("sm", ("System Manager",))
		hr_only = self.hr
		made = []
		for who, label in ((hr_only, "HR Manager"), (sm, "System Manager"), ("Administrator", "Administrator")):
			for reason in ("Missed Punch Both Ways", "Marked Absent by Mistake", "Forgot to Punch In", "Other"):
				frappe.db.delete(REQUEST, {"employee": self.emp})
				name = self.desk_doc(who, reason=reason, predate=True)
				made.append(name)
				self.assertIn(APPROVAL, self.refused(lambda: self.decide(name, by=self.h.hr2)), (label, reason, "decide"))

				# the direct document submit, bypassing the portal's decide endpoint
				def raw_submit():
					d = frappe.get_doc(REQUEST, name)
					d.flags.ignore_permissions = True
					d.submit()
				self.assertIn(APPROVAL, self.refused(lambda: self.as_user(self.h.hr2, raw_submit)), (label, reason, "submit"))
				self.assertEqual(frappe.db.get_value(ATT, {"employee": self.emp, "attendance_date": self.day}, "status"), "Absent")

	def test_QA6_rest_insert_with_a_forged_manager_stamp_does_not_buy_the_exemption(self):
		"""The stamp alvoraa_raised_by_manager is the only way past the approval refusal. A caller who types it in on the
		Desk / REST / import must not get it: it is cleared on insert (stamp_acting_fields) and cannot be added later."""
		self.absent_day()
		sm = self.login("sm2", ("System Manager",))
		for who in (self.hr, sm, "Administrator"):
			frappe.db.delete(REQUEST, {"employee": self.emp})
			name = self.desk_doc(who, reason="Missed Punch Both Ways", predate=True, **{ac.ACTING_BY: self.emp})
			self.assertFalse(frappe.db.get_value(REQUEST, name, ac.ACTING_BY), "the forged stamp was kept for " + who)
			self.assertIn(APPROVAL, self.refused(lambda: self.decide(name, by=self.h.hr2)))
		# a later save that adds the stamp is refused too
		frappe.db.delete(REQUEST, {"employee": self.emp})
		name = self.desk_doc(self.hr, reason="Missed Punch Both Ways", predate=True)

		def late_stamp():
			d = frappe.get_doc(REQUEST, name)
			d.set(ac.ACTING_BY, self.emp)
			d.save(ignore_permissions=True)
		self.refused(lambda: self.as_user("Administrator", late_stamp))
		self.assertFalse(frappe.db.get_value(REQUEST, name, ac.ACTING_BY))

		# and the real REST door as HR (frappe.client.insert) with the stamp in the body
		from frappe import client as fclient
		frappe.db.delete(REQUEST, {"employee": self.emp})

		def rest():
			return fclient.insert({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
			                             "reason": "Missed Punch Both Ways", "explanation": "rest",
			                             "alvoraa_review_status": "Waiting", ac.ACTING_BY: self.emp})
		try:
			res = self.as_user(self.hr, rest)
		except (frappe.PermissionError, frappe.ValidationError) as e:
			res = None   # refused at the door: also closed
		if res:
			self.assertFalse(frappe.db.get_value(REQUEST, res["name"], ac.ACTING_BY))
			self.assertIn(APPROVAL, self.refused(lambda: self.decide(res["name"], by=self.h.hr2)))

	def test_QA7_the_manager_door_with_a_slice_096_reason_and_no_time_still_files_and_is_approved(self):
		"""Through the real `raise_for_report`, as the employee's manager. Not a hand-stamped document."""
		self.absent_day()
		boss_login = self.login("boss", ("Employee",))
		boss = self.h._employee("Boss", boss_login)
		worker = frappe.get_doc("Employee", self.emp)
		worker.reports_to = boss
		worker.save(ignore_permissions=True)   # saving is what grants the manager's User Permission (as in test_held_team_086)
		frappe.clear_cache()
		for reason in held_day.RANGE_REASONS:
			frappe.db.delete(REQUEST, {"employee": self.emp})
			try:
				out = self.as_user(boss_login, lambda: ac.raise_for_report(
					self.emp, self.day, reason=reason, explanation="I saw them working"))
			except frappe.ValidationError as e:
				self.fail("the manager door refused %s: %s" % (reason, e))
			name = out["name"]
			self.assertEqual(frappe.db.get_value(REQUEST, name, ac.ACTING_BY), boss, "stamped by the real door: " + reason)
			frappe.db.set_value("Company", self.h.company, held_day.PROOF_FIX, 0, update_modified=False)
			self.decide(name)
			self.assertEqual(frappe.db.get_value(REQUEST, name, "docstatus"), 1, reason)
			frappe.db.delete(ATT, {"employee": self.emp, "attendance_date": self.day})
			self.absent_day()

	# ── 3. HR two times, Confirm on and off ─────────────────────────────────
	def hr_two(self, by=None, t=("09:05", "18:00")):
		return self.desk_doc(by or self.hr, reason="Forgot to Punch In", times=list(t))

	def test_QA8_hr_two_times_with_confirm_on_waits_for_the_employee_and_approval_still_makes_two_punches(self):
		att, _n = self.absent_day()
		name = self.hr_two()
		self.assertEqual(frappe.db.get_value(REQUEST, name, "alvoraa_needs_confirm"), 1)
		self.as_user(self.emp_user, lambda: punch_fix.confirm(name, 1))
		self.decide(name, by=self.h.hr2)
		self.assertEqual(sorted((self.hhmm(c.time), c.log_type) for c in self.added(name)), [("09:05", "IN"), ("18:00", "OUT")])
		d = self.day_values(att)
		self.assertEqual((d.status, d.alvoraa_held), ("Present", 0))
		self.assertAlmostEqual(float(d.working_hours), 8.917, places=2)

	def test_QA9_hr_two_times_with_confirm_off_needs_no_confirm_and_the_filer_cannot_approve_their_own(self):
		frappe.db.set_value("Company", self.h.company, punch_fix.CONFIRM_SWITCH, 0, update_modified=False)
		frappe.clear_cache()
		att, _n = self.absent_day()
		name = self.hr_two()
		self.assertFalse(frappe.db.get_value(REQUEST, name, "alvoraa_needs_confirm"))
		self.refused(lambda: self.decide(name, by=self.hr))   # raiser cannot approve
		self.decide(name, by=self.h.hr2)
		self.assertEqual(frappe.db.get_value(ATT, att, "status"), "Present")

	def test_QA10_not_right_on_a_pending_hr_two_time_request_cannot_be_answered_with_one_time_and_leaves_it_waiting(self):
		self.absent_day()
		name = self.hr_two()
		self.refused(lambda: self.as_user(self.emp_user, lambda: punch_fix.confirm(name, 0, "wrong", "09:30")), "two times")
		self.refused(lambda: self.as_user(self.emp_user, lambda: punch_fix.confirm(name, 0, "wrong", None)), "Enter the time first")
		self.assertEqual(frappe.db.get_value(REQUEST, name, "alvoraa_review_status"), "Waiting")
		self.assertEqual(frappe.db.get_value(REQUEST, name, "docstatus"), 0)

	def test_QA11_an_approved_hr_two_time_change_cannot_be_disputed_with_one_time_so_the_employee_has_no_in_app_way_back(self):
		"""Employee says Not right on an APPROVED HR two-time change and sends one replacement time. Refused (good: it
		would leave one scan). Pinned so a change that lets it through is noticed.
		Round 4 (owner, 23 Dec): the way back is both corrected times; that is tested in test_no_time_request_alv770.py.
		The assertions here are unchanged. Only this docstring was updated, because "no in-app way back" is no longer true."""
		att, _n = self.absent_day()
		name = self.hr_two()
		self.decide(name, by=self.h.hr2)
		self.assertEqual(frappe.db.get_value(ATT, att, "status"), "Present")
		self.refused(lambda: self.as_user(self.emp_user, lambda: punch_fix.confirm(name, 0, "My real times differ", "09:30")), "two times")
		self.assertEqual(len(self.added(name)), 2, "the approved punches are untouched")
		self.assertEqual(frappe.db.count(REQUEST, {"employee": self.emp, "alvoraa_replaces": name}), 0)

	def test_QA11b_the_refusal_to_a_dispute_does_not_tell_the_employee_the_day_has_no_punches_when_it_has_two(self):
		self.absent_day()
		name = self.hr_two()
		self.decide(name, by=self.h.hr2)
		text = self.refused(lambda: self.as_user(self.emp_user, lambda: punch_fix.confirm(name, 0, "x", "09:30")))
		self.assertNotIn("has no punches", text)

	# ── 4. window edges, including the approval step ─────────────────────────
	def test_QA12_the_exact_edges_of_the_punch_window_are_accepted_at_filing_and_at_approval(self):
		att, _n = self.absent_day()
		lo, hi = punch_fix.punch_window(base.hd.SHIFT, self.day)
		first, last = lo.strftime("%H:%M"), hi.strftime("%H:%M")
		out = self.send_as_employee([first, last])
		try:
			self.decide(out["name"])
		except frappe.ValidationError as e:
			self.fail("filed at the window edges %s-%s but approval refused: %s" % (first, last, e))
		self.assertEqual(sorted((self.hhmm(c.time)) for c in self.added(out["name"])), sorted([first, last]))
		self.assertEqual(frappe.db.get_value(ATT, att, "status"), "Present")

	def test_QA13_one_minute_outside_either_edge_is_refused_with_the_window_in_words_and_nothing_is_saved(self):
		self.absent_day()
		lo, hi = punch_fix.punch_window(base.hd.SHIFT, self.day)
		for bad in ((lo - timedelta(minutes=1)).strftime("%H:%M"), (hi + timedelta(minutes=1)).strftime("%H:%M")):
			times = [bad, "17:00"] if bad < "12:00" else ["10:00", bad]
			text = self.refused(lambda: self.send_as_employee(times), "outside the shift's punch window")
			self.assertIn(bad, text)
			self.assertIn("%s to %s" % (lo.strftime("%H:%M"), hi.strftime("%H:%M")), text)
		self.assertFalse(frappe.db.exists(REQUEST, {"employee": self.emp}))

	def test_QA14_a_window_widened_by_the_shift_type_is_followed_not_a_fixed_number(self):
		self.absent_day()
		frappe.db.set_value("Shift Type", base.hd.SHIFT, "begin_check_in_before_shift_start_time", 30)
		frappe.db.set_value("Shift Type", base.hd.SHIFT, "allow_check_out_after_shift_end_time", 30)
		frappe.clear_document_cache("Shift Type", base.hd.SHIFT)
		self.refused(lambda: self.send_as_employee(["08:20", "17:00"]), "outside the shift's punch window")
		self.assertTrue(self.send_as_employee(["08:30", "18:30"])["name"])

	# ── 5. a real overnight shift end to end ─────────────────────────────────
	def night_worker(self):
		if not frappe.db.exists("Shift Type", NIGHT):
			frappe.get_doc({"doctype": "Shift Type", "name": NIGHT, "start_time": "22:00:00", "end_time": "06:00:00",
			                "working_hours_threshold_for_absent": 4, "working_hours_threshold_for_half_day": 6,
			                "enable_auto_attendance": 1, "begin_check_in_before_shift_start_time": 120,
			                "allow_check_out_after_shift_end_time": 120,
			                "working_hours_calculation_based_on": "Every Valid Check-in and Check-out"}).insert(ignore_permissions=True)
		login = self.login("night", ())
		emp = self.h._employee("Night", login)
		doc = frappe.get_doc("Employee", emp)
		doc.default_shift = NIGHT
		doc.save(ignore_permissions=True)
		att = frappe.get_doc({"doctype": ATT, "employee": emp, "company": self.h.company, "attendance_date": self.day,
		                      "status": "Absent", "shift": NIGHT})
		att.insert(ignore_permissions=True)
		att.submit()
		return emp, login, att.name

	def test_QA15_an_overnight_shift_two_times_with_the_out_time_after_midnight_end_present_with_real_hours(self):
		emp, login, att = self.night_worker()
		out = self.as_user(login, lambda: punch_fix.send(self.day, json.dumps(["22:05", "05:55"]), None, "forgot to scan both"))
		doc = frappe.get_doc(REQUEST, out["name"])
		self.assertEqual((punch_fix._hhmm_t(doc.alvoraa_missing_time), punch_fix._hhmm_t(doc.get(punch_fix.SECOND))), ("22:05", "05:55"))
		self.decide(out["name"])
		rows = sorted((str(c.time), c.log_type) for c in self.added(out["name"]))
		self.assertEqual(rows, [("%s 22:05:00" % self.day, "IN"), ("%s 05:55:00" % add_days(self.day, 1), "OUT")])
		d = self.day_values(att)
		self.assertEqual((d.status, d.alvoraa_held), ("Present", 0))
		self.assertAlmostEqual(float(d.working_hours), 7.833, places=2)

	def test_QA16_overnight_one_time_and_out_of_window_times_are_still_refused(self):
		emp, login, att = self.night_worker()
		self.refused(lambda: self.as_user(login, lambda: punch_fix.send(self.day, "22:05", None, "x")), "needs two times")
		self.refused(lambda: self.as_user(login, lambda: punch_fix.send(self.day, json.dumps(["22:05", "09:00"]), None, "x")))
		self.refused(lambda: self.as_user(login, lambda: punch_fix.send(self.day, json.dumps(["15:00", "05:55"]), None, "x")))

	# ── 6. a special (weekend) day ───────────────────────────────────────────
	def test_QA17_a_special_day_two_time_request_ends_present_not_held_and_the_verdict_is_fresh(self):
		hl = frappe.get_doc({"doctype": "Holiday List", "holiday_list_name": "ALV770 QA special %s" % frappe.generate_hash(length=5),
		                     "from_date": add_days(self.day, -10), "to_date": add_days(self.day, 10),
		                     "holidays": [{"holiday_date": self.day, "description": "Sunday special"}]})
		hl.insert(ignore_permissions=True)
		self.rule_set(special=hl.name)
		att, _n = self.absent_day()
		out = self.send_as_employee(["10:00", "18:00"])
		self.decide(out["name"])
		d = frappe.db.get_value(ATT, att, ["status", "working_hours", "alvoraa_held", "alvoraa_rules_why", "alvoraa_special_day_doubled"], as_dict=True)
		print("QA17 special-day verdict:", d)
		self.assertEqual((d.status, d.alvoraa_held), ("Present", 0))
		self.assertAlmostEqual(float(d.working_hours), 8.0, places=2)
		self.assertNotIn("no punches", d.alvoraa_rules_why or "")

	# ── 7. a day that already has a request, a locked day, repeats ───────────
	def test_QA18_the_same_request_approved_twice_adds_the_punches_once(self):
		att, _n = self.absent_day()
		out = self.send_as_employee(["09:05", "18:00"])
		self.decide(out["name"])
		self.refused(lambda: self.decide(out["name"]))
		self.assertEqual(len(self.added(out["name"])), 2)
		self.assertEqual(frappe.db.get_value(ATT, att, "status"), "Present")

	def test_QA19_a_second_request_on_a_day_that_already_has_an_approved_two_time_request_is_refused(self):
		self.absent_day()
		out = self.send_as_employee(["09:05", "18:00"])
		self.decide(out["name"])
		self.refused(lambda: self.send_as_employee(["09:05", "18:00"]))                 # repeat
		self.refused(lambda: self.send_as_employee(["10:00", "17:00"]))                 # different times
		self.refused(lambda: self.raise_as_employee("Other"))                           # a no-time request
		self.assertEqual(frappe.db.count(REQUEST, {"employee": self.emp, "from_date": self.day}), 1)

	def test_QA20_two_waiting_requests_on_one_day_are_refused_and_a_declined_one_can_be_redone(self):
		self.absent_day()
		first = self.send_as_employee(["09:05", "18:00"])
		self.refused(lambda: self.send_as_employee(["09:10", "18:05"]), "not decided")
		self.as_user(self.hr, lambda: ac.decide(first["name"], 0, "Not clear", None))
		again = self.send_as_employee(["09:10", "18:05"])
		self.decide(again["name"])
		self.assertEqual(sorted(self.hhmm(c.time) for c in self.added(again["name"])), ["09:10", "18:05"])

	def test_QA21_a_locked_day_marked_by_hand_refuses_the_two_time_form(self):
		att, _n = self.absent_day()
		frappe.db.set_value(ATT, att, "owner", self.hr)
		self.refused(lambda: self.send_as_employee(["09:05", "18:00"]))
		self.assertFalse(frappe.db.exists(REQUEST, {"employee": self.emp}))

	def test_QA22_a_day_inside_a_final_slip_or_on_leave_refuses_two_times(self):
		att, _n = self.absent_day()
		frappe.db.set_value(ATT, att, "status", "On Leave")
		self.refused(lambda: self.send_as_employee(["09:05", "18:00"]))

	def test_QA23_future_and_same_minute_times_are_refused(self):
		self.absent_day()
		self.refused(lambda: self.send_as_employee(["09:05", "09:05"]))
		self.refused(lambda: self.send_as_employee(["09:05", "09:06"]), "minutes of each other")
		self.refused(lambda: self.send_as_employee(["09:05", "18:00"], day=add_days(frappe.utils.nowdate(), 1)))

	def test_QA24_three_times_and_a_missing_reason_are_refused(self):
		self.absent_day()
		self.refused(lambda: self.send_as_employee(["09:05", "12:00", "18:00"]))
		self.refused(lambda: self.send_as_employee(["09:05", "18:00"], note=" "), "Say why")

	# ── 8. taking an approved two-time change back ────────────────────────────
	def test_QA25_an_approved_two_time_request_cannot_be_cancelled_and_cannot_be_withdrawn(self):
		att, _n = self.absent_day()
		out = self.send_as_employee(["09:05", "18:00"])
		self.decide(out["name"])

		def cancel():
			frappe.get_doc(REQUEST, out["name"]).cancel()
		self.refused(lambda: self.as_user("Administrator", cancel), "new request")
		self.refused(lambda: self.as_user(self.hr, lambda: punch_fix.withdraw_filed(out["name"])))
		self.assertEqual(len(self.added(out["name"])), 2)
		self.assertEqual(frappe.db.get_value(ATT, att, "status"), "Present")

	def test_QA26_hr_withdraws_a_pending_hr_two_time_request_and_nothing_lands_on_the_day(self):
		att, _n = self.absent_day()
		name = self.hr_two()
		self.as_user(self.h.hr2, lambda: punch_fix.withdraw_filed(name))
		self.assertEqual(frappe.db.get_value(REQUEST, name, "alvoraa_review_status"), "Withdrawn")
		self.assertFalse(self.added(name))
		self.assertEqual(frappe.db.get_value(ATT, att, "status"), "Absent")
		self.refused(lambda: self.decide(name, by=self.h.hr2))

	def test_QA27_undo_of_an_approved_two_time_change_needs_a_dispute_and_a_time_request_cannot_be_disputed_without_a_time(self):
		att, _n = self.absent_day()
		name = self.hr_two()
		self.decide(name, by=self.h.hr2)
		# no dispute recorded yet, so undo is refused
		self.refused(lambda: self.as_user(self.h.hr2, lambda: punch_fix.undo_change(name, "wrong")), "disputed")
		# the employee cannot dispute without a time: "Enter the time first."
		self.refused(lambda: self.as_user(self.emp_user, lambda: punch_fix.confirm(name, 0, "wrong", None)), "Enter the time first")
		# simulate the dispute record, to prove the undo itself re-judges the day with both punches taken back
		frappe.db.set_value(REQUEST, name, {"alvoraa_disputed_on": frappe.utils.now_datetime(),
		                                    "alvoraa_dispute_reason": "not my times"})
		res = self.as_user(self.h.hr2, lambda: punch_fix.undo_change(name, "the employee is right"))
		added = frappe.get_all(CHECKIN, filters={punch_fix.ADDED: name}, fields=["skip_auto_attendance", punch_fix.ASIDE])
		self.assertEqual(len(added), 2, "nothing is deleted")
		self.assertTrue(all(a.skip_auto_attendance and a[punch_fix.ASIDE] == name for a in added), added)
		d = self.day_values(att)
		print("QA27 after the undo:", res, d.status, d.working_hours)
		self.assertNotEqual(d.status, "Present", "the day must be judged again from what is really there")

	# ── 9. gaps the engineer listed as not done ──────────────────────────────
	def test_QA28_known_gap_a_multi_day_no_time_request_on_no_scan_days_is_not_refused_at_filing(self):
		"""Engineer's F6, not done. Recorded so a decision is made: a RANGE of no-scan Absent days with a missed-punch reason
		and no time passes the filing check (the rule needs one day)."""
		self.absent_day()
		second_day = add_days(self.day, 1)
		doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": second_day,
		                      "reason": "Other", "explanation": "two days", "alvoraa_review_status": "Waiting"})
		try:
			self.as_user(self.emp_user, lambda: doc.insert(ignore_permissions=True))
			passed = True
		except frappe.ValidationError:
			passed = False
		print("QA28 multi-day no-time own request filed:", passed)
		if passed:
			self.decide(doc.name)
			print("QA28 after approval:", frappe.db.get_value(ATT, {"employee": self.emp, "attendance_date": self.day},
			      ["status", "working_hours", "in_time", "alvoraa_held"], as_dict=True))
		self.assertFalse(passed, "KNOWN GAP (F6): a two-day no-time request files; same hole as the one-day rule closes")

	def test_QA29_known_gap_a_no_time_request_on_an_unmarked_day_is_not_refused(self):
		self.assertFalse(frappe.db.exists(ATT, {"employee": self.emp, "attendance_date": self.day}), "control: no attendance row")
		try:
			out = self.as_user(self.emp_user, lambda: ac.raise_correction(self.day, reason="Other", explanation="no row"))
			passed = True
			self.decide(out["name"])
			print("QA29 after approval:", frappe.db.get_value(ATT, {"employee": self.emp, "attendance_date": self.day},
			      ["status", "working_hours", "in_time", "alvoraa_held"], as_dict=True))
		except frappe.ValidationError as e:
			passed = False
		print("QA29 no-time request on an unmarked day filed:", passed)
		self.assertFalse(passed, "KNOWN GAP (F6): an unmarked day takes a no-time request")


class RegisterNotice(base.PunchFixCase):
	"""The paper round for an HR-filed two-time change (register_notice.py reads SECOND)."""

	def setUp(self):
		super().setUp()
		self._notices_were = frappe.db.get_value("Company", self.h.company, register_notice.NOTICE_SWITCH)
		self.addCleanup(self._put_back, self.h.company)
		frappe.db.set_value("Company", self.h.company, register_notice.NOTICE_SWITCH, 1, update_modified=False)
		frappe.clear_cache()

	def _put_back(self, company):
		frappe.db.set_value("Company", company, register_notice.NOTICE_SWITCH, self._notices_were, update_modified=False)
		frappe.db.commit()
		frappe.clear_cache()

	def test_QA30_an_hr_filed_two_time_change_is_listed_and_the_printed_page_says_both_times_and_the_day_total(self):
		att, _n = self.day_of([], status="Absent", in_time=False)
		doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": self.day, "to_date": self.day,
		                      "reason": "Forgot to Punch In", "explanation": "Gate log shows both",
		                      "alvoraa_missing_time": "09:05", punch_fix.SECOND: "18:00", "alvoraa_review_status": "Waiting"})
		frappe.set_user(self.hr)
		try:
			doc.insert(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")
		self.decide(doc.name, by=self.h.hr2)
		month = frappe.utils.get_first_day(self.day)
		changes = register_notice.qualifying_changes(month, [self.emp], scope={"name": ("in", [self.emp])}, with_content=True)
		mine = [c for c in changes if c.name == doc.name]
		self.assertEqual(len(mine), 1, "the approved HR-filed two-time change is a change a notice is about")
		row = register_notice.sheet_rows(mine[0], self.emp_user)
		print("QA30 sheet row:", row)
		text = " | ".join(row["what"])
		self.assertIn("In time 09:05", text)
		self.assertNotIn(" 9:05", text)
		self.assertIn("18:00", text)
		self.assertEqual(len(row["what"]), 2, "one sentence per added time")
		self.assertEqual(row["counts"].replace(" ", ""), "8h55m", row["counts"])
		self.assertEqual(row["filed_role"], "HR")
		# and the real print endpoint, as HR
		sheet = self.as_user_(self.hr, lambda: register_notice.open_notices([self.emp], self.day))["sheets"][0]
		self.assertEqual(len(sheet["changes"]), 1)
		self.assertIn("18:00", " ".join(sheet["changes"][0]["what"]))
		# the change's fingerprint holds the second time: editing it later is detectable
		h1 = register_notice._content_hash(mine[0])
		changed = dict(mine[0]); changed[punch_fix.SECOND] = "18:30"
		self.assertNotEqual(h1, register_notice._content_hash(frappe._dict(changed)))

	def as_user_(self, user, fn):
		frappe.set_user(user)
		try:
			return fn()
		finally:
			frappe.set_user("Administrator")
