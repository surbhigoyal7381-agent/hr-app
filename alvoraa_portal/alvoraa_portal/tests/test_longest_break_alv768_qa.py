"""ALV-768, independent QA round: the "Longest Break" setting, through real documents.

Written from the owner's requirement, not from the engineer's tests. Every day here goes through
real Employee, Shift Type, Alvoraa Payroll Rule Set, Employee Checkin and Attendance rows, and is
judged by the same `judge` / `breaks_by_day` / `marks_today` / Daily Attendance Workings report the
product uses. EVERY PERSON AND EVERY TIME IS MADE UP.

Shape of the DTC day that started this ticket (shift 10:30-20:30): machine 09:48:31, phone 09:51:12,
machine 20:35:20, added 20:40. Four punches; the gap between the 2nd and 3rd read as a 10-hour break
and cost four quarters.

Fixture shortcuts (said plainly): the half-day-leave day has its `leave_application` link set with
`db.set_value` to a made-up name, because `judge` only asks whether the link is filled in; the night
shift's punches get `shift_start` the same way test_midnight_punch_alv402 does.
"""

from datetime import datetime

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, add_months, get_first_day, getdate, nowdate

from alvoraa_portal import payroll_rules_apply as pra
from alvoraa_portal.day_marks import marks_today
from alvoraa_portal.alvoraa_portal.report.daily_attendance_workings import (
	daily_attendance_workings as report,
)
from alvoraa_portal.payroll_rules_apply import judge, prepare, rule_set_for
from alvoraa_portal.tests.utils import ensure_fiscal_years, ensure_warehouse_type

CO_A, CO_B, CO_NONE = "ALV768QA Co A", "ALV768QA Co B", "ALV768QA Co None"
ABBR = {CO_A: "Q768A", CO_B: "Q768B", CO_NONE: "Q768N"}
DAY, NIGHT = "ALV768QA Day 1030-2030", "ALV768QA Night 2030-0730"
SLABS = [{"percent_from": 0, "percent_to": 50, "quarters_off": 3, "raises_red": 1},
         {"percent_from": 50, "percent_to": 80, "quarters_off": 2, "raises_red": 0},
         {"percent_from": 80, "percent_to": 95, "quarters_off": 1, "raises_red": 0},
         {"percent_from": 95, "percent_to": 100, "quarters_off": 0, "raises_red": 0}]
LIMITS = {CO_A: 180, CO_B: 120}
MONTHS = report.MONTHS
GRADE = "ALV768QA Grade"

SHAPE = ("09:48:31", "09:51:12", "20:35:20", "20:40:00")  # the DTC day


def _gender():
	return frappe.db.get_value("Gender", {}, "name") or frappe.get_doc(
		{"doctype": "Gender", "gender": "Other"}).insert(ignore_permissions=True).name


def setUpModule():
	frappe.set_user("Administrator")
	ensure_fiscal_years()
	for co in (CO_A, CO_B, CO_NONE):
		if not frappe.db.exists("Company", co):
			ensure_warehouse_type()
			frappe.get_doc({"doctype": "Company", "company_name": co, "abbr": ABBR[co],
			                "default_currency": "INR", "country": "India"}).insert(ignore_permissions=True)
	for name, start, end in ((DAY, "10:30:00", "20:30:00"), (NIGHT, "20:30:00", "07:30:00")):
		if not frappe.db.exists("Shift Type", name):
			frappe.get_doc({"doctype": "Shift Type", "name": name, "start_time": start,
			                "end_time": end}).insert(ignore_permissions=True)
	if not frappe.db.exists("Employee Grade", GRADE):
		frappe.get_doc({"doctype": "Employee Grade", "__newname": GRADE}).insert(ignore_permissions=True)
	for co, limit in LIMITS.items():
		if not frappe.db.get_value("Alvoraa Payroll Rule Set", {"company": co}):
			frappe.get_doc({
				"doctype": "Alvoraa Payroll Rule Set", "company": co, "enabled": 1, "grace_minutes": 6,
				"free_reds_per_month": 2, "special_day_multiplier": 2, "leave_threshold_days": 15,
				"accrual_month_days": 30, "count_shift_hours_only": 1, "break_allowance_minutes": 40,
				"longest_break_minutes": limit, "slabs": SLABS,
				"mark_rates": [{"grade": GRADE, "amount_per_mark": 100}]}).insert(ignore_permissions=True)
	frappe.db.commit()


def _month_start():
	return get_first_day(add_months(nowdate(), -1))


class Case(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.d = str(_month_start())
		self._restore = []

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		for co in (CO_NONE,):  # a rule set a test made and a broken validation let through
			if frappe.db.exists("Alvoraa Payroll Rule Set", co):
				frappe.delete_doc("Alvoraa Payroll Rule Set", co, force=1)
		for co in LIMITS:
			self.set_limit(co, LIMITS[co])
			frappe.db.set_value("Alvoraa Payroll Rule Set", {"company": co},
			                    {"enabled": 1, "break_allowance_minutes": 40})
		frappe.clear_cache(doctype="Alvoraa Payroll Rule Set")
		frappe.db.commit()

	# -- fixture builders ------------------------------------------------------------------------
	def employee(self, company=CO_A, shift=DAY, name="Subject", user_id=None):
		doc = frappe.get_doc({
			"doctype": "Employee", "first_name": "QA768 " + name, "company": company,
			"date_of_birth": "1990-01-01", "date_of_joining": str(add_days(self.d, -100)),
			"gender": _gender(), "status": "Active", "default_shift": shift, "user_id": user_id})
		doc.flags.ignore_permissions = True
		doc.insert()
		return doc.name

	def punches(self, emp, times, shift=DAY, day=None):
		"""`times` are "HH:MM[:SS]"; a leading "+" means the next calendar morning."""
		day = day or self.d
		for t in times:
			stamp = "%s %s" % (add_days(day, 1) if t.startswith("+") else day, t.lstrip("+"))
			c = frappe.get_doc({"doctype": "Employee Checkin", "employee": emp, "time": stamp, "shift": shift})
			c.flags.ignore_permissions = True
			c.insert()
			if shift == NIGHT:
				frappe.db.set_value("Employee Checkin", c.name, "shift_start", "%s 20:30:00" % day,
				                    update_modified=False)

	def attendance(self, emp, company=CO_A, shift=DAY, status="Present", day=None):
		"""Punches first, then submit: the submit hook stores the verdict, as it does for a real day."""
		att = frappe.get_doc({"doctype": "Attendance", "employee": emp, "company": company,
		                      "attendance_date": day or self.d, "status": status, "shift": shift})
		att.flags.ignore_permissions = True
		att.insert()
		att.submit()
		return att.name

	def day(self, times, company=CO_A, shift=DAY, status="Present"):
		emp = self.employee(company, shift)
		self.punches(emp, times, shift)
		return emp, self.attendance(emp, company, shift, status)

	def set_limit(self, company, minutes):
		frappe.db.set_value("Alvoraa Payroll Rule Set", {"company": company}, "longest_break_minutes", minutes)
		frappe.clear_cache(doctype="Alvoraa Payroll Rule Set")

	def ctx(self, company, emp):
		return prepare(rule_set_for(company), self.d, self.d, employee=emp)

	def verdict(self, att_name, company=CO_A):
		att = frappe.db.get_value("Attendance", att_name,
		                          ["name", "employee", "attendance_date", "status", "shift", "company"]
		                          + list(pra.LEAVE_FIELDS), as_dict=True)
		return judge(att, self.ctx(company, att.employee))

	def stored(self, att_name):
		return frappe.db.get_value("Attendance", att_name, list(pra.VERDICT_FIELDS), as_dict=True)

	def portal_break(self, emp, company, shift, times):
		stamps = [datetime.strptime("%s %s" % (add_days(self.d, 1) if t.startswith("+") else self.d,
		                                       t.lstrip("+") if t.count(":") == 2 else t.lstrip("+") + ":00"),
		                            "%Y-%m-%d %H:%M:%S") for t in times]
		status = "Present"
		return pra.breaks_by_day(emp, company, {self.d: (status, shift)}, {self.d: stamps})[1].get(self.d)

	def ladder_break_over(self, emp, company, shift, times):
		rows = [{"time": datetime.strptime("%s %s" % (self.d, t if t.count(":") == 2 else t + ":00"),
		                                   "%Y-%m-%d %H:%M:%S")} for t in times]
		srow = frappe.db.get_value("Shift Type", shift, ["start_time", "end_time"], as_dict=True)
		s = {"name": shift, "start": str(srow.start_time), "end": str(srow.end_time)}
		erow = frappe.db.get_value("Employee", emp, ["name", "company"], as_dict=True)
		return marks_today(emp, erow, s, rows, self.d)["ladder"]["break_over"]

	def report_row(self, emp):
		args = {"employee": emp, "month": MONTHS[getdate(self.d).month - 1], "year": getdate(self.d).year}
		_c, rows, _m = report.execute(args)
		return [r for r in rows if r.get("date") == self.d][0], [r for r in rows if r.get("is_total")][0]


# ===================================================================================================
class TestTheDtcDayAndItsShapes(Case):
	def test_the_dtc_day_loses_no_quarter(self):
		emp, att = self.day(SHAPE)
		v = self.verdict(att)
		self.assertEqual(v.attendance_percent, 100.0)
		self.assertEqual(v.total_quarters, 0)
		self.assertFalse(v.held)
		s = self.stored(att)  # the submit hook stored the same thing
		self.assertEqual(s.alvoraa_attendance_percent, 100.0)
		self.assertEqual(s.alvoraa_slab_quarters, 0)

	def test_machine_then_app_in_the_morning_and_app_then_machine_in_the_evening(self):
		emp, att = self.day(("09:50:10", "09:56:40", "20:31:05", "20:34:30"))
		v = self.verdict(att)
		self.assertEqual((v.attendance_percent, v.total_quarters), (100.0, 0))

	def test_three_taps_at_the_end_of_the_day_plus_an_added_punch(self):
		emp, att = self.day(("10:25:00", "10:28:00", "20:30:00", "20:33:00", "20:36:00", "20:40:00"))
		v = self.verdict(att)
		self.assertEqual((v.attendance_percent, v.total_quarters), (100.0, 0))
		self.assertFalse(v.held)

	def test_a_real_sixty_minute_lunch_is_still_charged_past_the_forty_minute_allowance(self):
		emp, att = self.day(("10:25:00", "13:00:00", "14:00:00", "20:35:00"))
		v = self.verdict(att)
		self.assertAlmostEqual(v.attendance_percent, 580 / 600 * 100, places=1)  # 20 over the allowance
		self.assertTrue(any("Breaks: 60 minutes" in r for r in v.reasons), v.reasons)
		self.assertFalse(any("not counted as a break" in r for r in v.reasons), v.reasons)

	def test_a_gap_of_exactly_the_limit_is_a_break_and_one_minute_over_is_not(self):
		_e1, at = self.day(("10:30:00", "13:00:00", "16:00:00", "20:35:00"))     # 180
		_e2, over = self.day(("10:30:00", "13:00:00", "16:01:00", "20:35:00"))   # 181
		self.assertAlmostEqual(self.verdict(at).attendance_percent, 460 / 600 * 100, places=1)
		self.assertEqual(self.verdict(over).attendance_percent, 100.0)

	def test_the_odd_count_is_still_held_and_no_gap_is_cut_on_it(self):
		emp, att = self.day(("09:48:31", "09:51:12", "20:35:20"))
		v = self.verdict(att)
		self.assertTrue(v.held)
		self.assertFalse(any("not counted as a break" in r for r in v.reasons), v.reasons)
		self.assertEqual(self.stored(att).alvoraa_held, 1)

	def test_the_two_minute_repeat_scan_fold_is_unchanged(self):
		"""10:25 and 10:26:30 are one scan: four counted punches, lunch charged, not held (five would be held)."""
		emp, att = self.day(("10:25:00", "10:26:30", "13:00:00", "14:00:00", "20:35:00"))
		v = self.verdict(att)
		self.assertFalse(v.held)
		self.assertAlmostEqual(v.attendance_percent, 580 / 600 * 100, places=1)

	def test_an_overnight_shift_pair_at_the_start_is_not_a_break(self):
		emp, att = self.day(("20:28:10", "20:31:40", "+07:35:00", "+07:40:00"), shift=NIGHT)
		v = self.verdict(att)
		self.assertFalse(v.held, v.reasons)
		self.assertEqual((v.attendance_percent, v.total_quarters), (100.0, 0))
		self.assertTrue(any("not counted as a break" in r for r in v.reasons), v.reasons)

	def test_a_half_day_leave_day_reads_the_limit_too(self):
		emp = self.employee()
		self.punches(emp, ("10:25:00", "11:00:00", "18:00:00", "20:35:00"))   # a 420-minute gap
		att = self.attendance(emp, status="Half Day")
		frappe.db.set_value("Attendance", att, "leave_application", "ALV768QA-MADE-UP")  # fixture shortcut
		v = self.verdict(att)
		self.assertTrue(v.half_leave)
		self.assertTrue(any("not counted as a break" in r for r in v.reasons), v.reasons)
		self.set_limit(CO_A, 0)  # no limit: the 420-minute gap is charged, so the day is worse
		self.assertLess(self.verdict(att).attendance_percent, v.attendance_percent)


# ===================================================================================================
class TestTheSettingItself(Case):
	def test_two_companies_with_different_limits_are_judged_in_the_same_run_without_leaking(self):
		times = ("10:30:00", "13:00:00", "15:30:00", "20:35:00")  # a 150-minute gap
		ea, aa = self.day(times, CO_A)
		eb, ab = self.day(times, CO_B)
		order = []
		for _ in range(2):  # twice, A-B-A-B, in one process: nothing is carried from one to the next
			order.append((round(self.verdict(aa, CO_A).attendance_percent, 1),
			              round(self.verdict(ab, CO_B).attendance_percent, 1)))
		self.assertEqual(order, [(81.7, 100.0)] * 2)  # A charges 110 of 600; B (120) does not charge it
		# and the portal's own break figure follows each company's own limit
		self.assertEqual(self.portal_break(ea, CO_A, DAY, times)["break_minutes"], 150)
		self.assertEqual(self.portal_break(eb, CO_B, DAY, times)["break_minutes"], 0)

	def test_changing_the_setting_changes_the_next_judgement_but_not_a_stored_day(self):
		times = ("10:25:00", "13:00:00", "15:30:00", "20:35:00")
		emp, att = self.day(times)
		before = self.stored(att)
		self.assertAlmostEqual(before.alvoraa_attendance_percent, 81.67, places=1)
		rs = frappe.get_doc("Alvoraa Payroll Rule Set", {"company": CO_A})
		rs.longest_break_minutes = 120   # the real save path, as the form does it
		rs.save()
		frappe.db.commit()
		# the day on the record has NOT moved
		self.assertEqual(self.stored(att).alvoraa_attendance_percent, before.alvoraa_attendance_percent)
		# a live judgement (the salary report does this) has
		self.assertEqual(self.verdict(att).attendance_percent, 100.0)
		# and so does a re-judgement that stores it
		pra.evaluate_attendance(att)
		self.assertEqual(self.stored(att).alvoraa_attendance_percent, 100.0)

	def test_a_rule_set_not_yet_migrated_reads_zero_and_is_judged_as_before(self):
		emp, att = self.day(SHAPE)
		self.set_limit(CO_A, 0)
		v = self.verdict(att)
		self.assertAlmostEqual(v.attendance_percent, 40 / 600 * 100, places=1)  # "Counted 40 of 600"
		self.assertEqual(v.slab_quarters, 3)

	def test_a_company_with_no_rule_set_behaves_as_before(self):
		emp = self.employee(CO_NONE)
		self.punches(emp, SHAPE)
		att = self.attendance(emp, CO_NONE)
		self.assertIsNone(rule_set_for(CO_NONE))
		self.assertEqual(pra.breaks_by_day(emp, CO_NONE, {self.d: ("Present", DAY)},
		                                   {self.d: [datetime.strptime(self.d + " 09:48:31", "%Y-%m-%d %H:%M:%S")]}),
		                 (0, {}))
		self.assertIsNone(pra.evaluate_attendance(att))
		self.assertFalse(frappe.db.get_value("Attendance", att, "alvoraa_evaluated_on"))

	def test_a_new_rule_set_starts_at_180_through_the_real_insert(self):
		doc = frappe.get_doc({
			"doctype": "Alvoraa Payroll Rule Set", "company": CO_NONE, "enabled": 0, "grace_minutes": 6,
			"free_reds_per_month": 2, "special_day_multiplier": 2, "leave_threshold_days": 15,
			"accrual_month_days": 30, "slabs": SLABS,
			"mark_rates": [{"grade": GRADE, "amount_per_mark": 100}]})
		doc.insert()
		try:
			self.assertEqual(frappe.db.get_value("Alvoraa Payroll Rule Set", doc.name, "longest_break_minutes"), 180)
		finally:
			frappe.delete_doc("Alvoraa Payroll Rule Set", doc.name, force=1)


# ===================================================================================================
class TestEverySurfaceAgrees(Case):
	def test_verdict_stored_fields_portal_break_day_marks_and_report_row_agree_for_the_dtc_day(self):
		emp, att = self.day(SHAPE)
		v = self.verdict(att)
		stored = self.stored(att)
		portal = self.portal_break(emp, CO_A, DAY, SHAPE)
		row, total = self.report_row(emp)
		self.assertEqual((v.attendance_percent, v.total_quarters), (100.0, 0))
		self.assertEqual((stored.alvoraa_attendance_percent, stored.alvoraa_slab_quarters), (100.0, 0))
		self.assertEqual(portal["break_minutes"], 0)
		self.assertNotIn("break_over", portal)
		self.assertEqual(self.ladder_break_over(emp, CO_A, DAY, SHAPE), 0)
		self.assertEqual(row.get("break_minutes") or 0, 0)
		self.assertEqual(total.get("break_minutes") or 0, 0)
		self.assertIn("is longer than the 180 minute limit, so it is not counted as a break", row["remarks"])
		self.assertIn("is longer than the 180 minute limit", stored.alvoraa_rules_why)

	def test_the_surfaces_agree_on_a_real_lunch_too(self):
		times = ("10:25:00", "13:00:00", "14:00:00", "20:35:00")
		emp, att = self.day(times)
		portal = self.portal_break(emp, CO_A, DAY, times)
		row, total = self.report_row(emp)
		self.assertEqual(portal["break_minutes"], 60)
		self.assertEqual(portal["break_over"], 20)
		self.assertEqual(self.ladder_break_over(emp, CO_A, DAY, times), 20)
		self.assertEqual(row["break_minutes"], 60)
		self.assertEqual(total["break_minutes"], 60)

	def test_the_report_row_and_total_follow_a_changed_limit(self):
		emp, att = self.day(SHAPE)
		self.set_limit(CO_A, 700)   # nothing is too long any more: the 644-minute gap is a break again
		row, total = self.report_row(emp)
		self.assertEqual(row["break_minutes"], 644)
		self.assertEqual(total["break_minutes"], 644)
		# The portal clips a break to the shift (10:30-20:30) as the engine does; the report has always
		# measured first punch to last. Not this ticket's doing (it only shows once a long gap is a break).
		self.assertEqual(self.portal_break(emp, CO_A, DAY, SHAPE)["break_minutes"], 600)
		self.assertEqual(self.verdict(att).total_quarters, 3)


# ===================================================================================================
class TestValidationAndWho(Case):
	def _doc(self, **fields):
		args = {"doctype": "Alvoraa Payroll Rule Set", "company": CO_NONE, "enabled": 0, "grace_minutes": 6,
		        "free_reds_per_month": 2, "special_day_multiplier": 2, "leave_threshold_days": 15,
		        "accrual_month_days": 30, "break_allowance_minutes": 40, "slabs": SLABS,
		        "mark_rates": [{"grade": GRADE, "amount_per_mark": 100}]}
		args.update(fields)
		return frappe.get_doc(args)

	def test_zero_negative_and_not_above_the_allowance_are_refused_with_these_words(self):
		for bad in (0, -5, 40, 39):
			with self.assertRaises(frappe.ValidationError, msg=str(bad)) as cm:
				self._doc(longest_break_minutes=bad).insert()
			self.assertEqual(
				frappe.utils.strip_html(str(cm.exception)),
				"Longest break (%d minutes) must be more than the break allowance (40 minutes). A gap "
				"longer than it is not counted as a break, so a smaller number would stop real breaks "
				"being deducted. The standard value is 180." % bad)
		self.assertFalse(frappe.db.exists("Alvoraa Payroll Rule Set", CO_NONE))

	def test_one_minute_above_the_allowance_is_accepted_and_an_allowance_of_zero_needs_a_limit_above_zero(self):
		for allowance, limit in ((40, 41), (0, 1)):
			doc = self._doc(break_allowance_minutes=allowance, longest_break_minutes=limit)
			doc.insert()
			try:
				self.assertEqual(frappe.db.get_value("Alvoraa Payroll Rule Set", doc.name, "longest_break_minutes"), limit)
			finally:
				frappe.delete_doc("Alvoraa Payroll Rule Set", doc.name, force=1)

	def test_raising_the_allowance_to_the_limit_on_a_saved_rule_set_is_refused(self):
		rs = frappe.get_doc("Alvoraa Payroll Rule Set", {"company": CO_A})
		rs.break_allowance_minutes = 180
		with self.assertRaises(frappe.ValidationError) as cm:
			rs.save()
		self.assertIn("Longest break (180 minutes) must be more than the break allowance (180 minutes)",
		              frappe.utils.strip_html(str(cm.exception)))

	def test_a_category_allowance_at_or_above_the_limit_is_refused_with_these_words(self):
		et = "ALV768QA Contract"
		if not frappe.db.exists("Employment Type", et):
			frappe.get_doc({"doctype": "Employment Type", "employee_type_name": et}).insert()
		rs = frappe.get_doc("Alvoraa Payroll Rule Set", {"company": CO_A})
		rs.category_field = "employment_type"
		rs.append("categories", {"category": et, "break_allowance_minutes": 180})
		with self.assertRaises(frappe.ValidationError) as cm:
			rs.validate()   # the full validation the save runs; nothing is written, so a failure leaves no row behind
		self.assertIn("Row 1: the break allowance (180 minutes) must be less than the longest break "
		              "(180 minutes) set above.", frappe.utils.strip_html(str(cm.exception)))

	def _user(self, email, *roles):
		if not frappe.db.exists("User", email):
			u = frappe.get_doc({"doctype": "User", "email": email, "first_name": "QA768", "send_welcome_email": 0})
			u.insert(ignore_permissions=True)
			for r in roles:
				u.add_roles(r)
		return email

	def test_only_a_system_manager_can_change_the_field_and_it_is_no_looser_than_its_neighbour(self):
		name = frappe.db.get_value("Alvoraa Payroll Rule Set", {"company": CO_A})
		frappe.clear_cache(doctype="Alvoraa Payroll Rule Set")  # never trust a cached permission table
		users = {"hr_manager": self._user("alv768qa.hrm@example.com", "HR Manager"),
		         "hr_user": self._user("alv768qa.hru@example.com", "HR User"),
		         "employee": self._user("alv768qa.emp@example.com", "Employee")}
		for who, email in users.items():
			frappe.set_user(email)
			try:
				for field, value in (("longest_break_minutes", 30 + 100), ("break_allowance_minutes", 41)):
					with self.assertRaises(frappe.PermissionError, msg="%s may change %s" % (who, field)):
						frappe.client.set_value("Alvoraa Payroll Rule Set", name, field, value)
				if who == "hr_manager":
					self.assertTrue(frappe.has_permission("Alvoraa Payroll Rule Set", "read", name))
					self.assertFalse(frappe.has_permission("Alvoraa Payroll Rule Set", "write", name))
				else:
					self.assertFalse(frappe.has_permission("Alvoraa Payroll Rule Set", "read", name))
			finally:
				frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Alvoraa Payroll Rule Set", name, "longest_break_minutes"), 180)
		# the control: a System Manager can, and the engine then reads the new number
		frappe.client.set_value("Alvoraa Payroll Rule Set", name, "longest_break_minutes", 150)
		self.assertEqual(frappe.db.get_value("Alvoraa Payroll Rule Set", name, "longest_break_minutes"), 150)


class TestThePortalEndpointCarriesTheCutBreak(Case):
	"""The screen a person opens (attendance_correction.month, the whitelisted call the portal makes), as that
	person, not the helper behind it."""

	def test_the_employees_own_month_says_break_0_for_the_dtc_day_and_60_over_20_for_a_real_lunch(self):
		from alvoraa_portal import attendance_correction as ac
		email = "alv768qa.own@example.com"
		if not frappe.db.exists("User", email):
			frappe.get_doc({"doctype": "User", "email": email, "first_name": "QA768",
			                "send_welcome_email": 0}).insert(ignore_permissions=True)
		# The Employee save is what gives its login the Employee role, as it does for a real person.
		emp = self.employee(name="Own", user_id=email)
		self.punches(emp, SHAPE)
		self.attendance(emp)
		d2 = str(add_days(self.d, 1))
		self.punches(emp, ("10:25:00", "13:00:00", "14:00:00", "20:35:00"), day=d2)
		self.attendance(emp, day=d2)
		frappe.set_user(email)
		d = getdate(self.d)
		out = ac.month(year=d.year, month=d.month)
		days = {x["date"]: x for x in out["days"]}
		self.assertEqual(days[self.d].get("break_state"), "measured")
		self.assertEqual(days[self.d].get("break_minutes"), 0)
		self.assertNotIn("break_over", days[self.d])
		self.assertEqual((days[d2].get("break_minutes"), days[d2].get("break_over")), (60, 20))
