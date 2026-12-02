"""ALV-502: one grace rule everywhere.

A late arrival inside the grace period must be treated the same by the pay engine,
the employee's own month, People trends, the team lists, HR's home figures and the
today banner. The rule is `payroll_rules_apply._pick_grace`: the employee's
category, then the shift (only when Enable Late Entry Marking is ticked), then the
payroll rule set, then the organisation's default (only where the company has no
rule set). It is the order the pay engine already used, so nothing here may move pay.
"""

import frappe
from frappe.utils import add_days, getdate

from alvoraa_portal import attendance_analytics as aa
from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import org_figures as of
from alvoraa_portal import payroll_rules_apply as pra
from alvoraa_portal.tests.test_late_minutes_017 import SHIFT, NIGHT, LateCase

# 09:30 shift, set up by LateCase. "Four minutes late" is 09:34.


def _employment_types():
	for name in ("Permanent", "Contract"):
		if not frappe.db.exists("Employment Type", name):
			frappe.get_doc({"doctype": "Employment Type",
			                "employee_type_name": name}).insert(ignore_permissions=True)


class GraceCase(LateCase):
	def setUp(self):
		super().setUp()
		_employment_types()
		self.addCleanup(frappe.db.set_default, aa.LATE_GRACE_KEY, "")
		frappe.db.set_default(aa.LATE_GRACE_KEY, "")
		self.shift_is(0, ticked=False)
		self.drop_rule_sets()

	def drop_rule_sets(self):
		"""Frappe rolls back per class, not per test: start each test with none."""
		for name in frappe.get_all("Alvoraa Payroll Rule Set",
		                           filters={"company": self.company}, pluck="name"):
			frappe.delete_doc("Alvoraa Payroll Rule Set", name, force=True,
			                  ignore_permissions=True)
		frappe.clear_cache(doctype="Alvoraa Payroll Rule Set")

	def shift_is(self, grace, ticked):
		frappe.db.set_value("Shift Type", SHIFT, {"late_entry_grace_period": grace,
		                                          "enable_late_entry_marking": 1 if ticked else 0})

	def rule_set(self, grace=6, categories=None):
		self.drop_rule_sets()
		doc = frappe.get_doc({
			"doctype": "Alvoraa Payroll Rule Set", "company": self.company, "enabled": 1,
			"grace_minutes": grace, "category_field": "employment_type",
			"slabs": [{"percent_from": 0, "percent_to": 100, "quarters_off": 0, "raises_red": 0}],
			"mark_rates": [{"grade": "Junior", "amount_per_mark": 100}],
			"categories": categories or [],
		})
		doc.flags.ignore_permissions = True
		doc.insert()
		return doc

	def arrive(self, employee, i, hhmm, late_entry=0):
		"""A submitted day with real punches, so the pay engine can judge it too.
		`late_entry` is what Frappe's own flag says (it knows only the shift's grace)."""
		date = self.d(i)
		for t in (hhmm, "18:30"):
			frappe.get_doc({"doctype": "Employee Checkin", "employee": employee,
			                "time": "%s %s:00" % (date, t), "shift": SHIFT,
			                "skip_auto_attendance": 1}).insert(ignore_permissions=True)
		a = frappe.get_doc({
			"doctype": "Attendance", "employee": employee, "attendance_date": date,
			"status": "Present", "working_hours": 9.0, "shift": SHIFT, "late_entry": late_entry,
			"in_time": "%s %s:00" % (date, hhmm), "out_time": "%s 18:30:00" % date,
			"company": self.company}).insert(ignore_permissions=True)
		a.submit()
		pra.evaluate_attendance(a.name)
		return a.name

	def person_of_type(self, first, employment_type):
		emp, email = self.person(first)
		frappe.db.set_value("Employee", emp, "employment_type", employment_type)
		return emp, email


class TheMonthPageFollowsThePayRules(GraceCase):

	def test_four_minutes_late_inside_the_rule_sets_grace_is_not_late(self):
		"""The ticket. DTC-like: the rule set says 6, the shift sets nothing, the
		organisation default is 0. Four minutes late was 'late' on the month page."""
		self.rule_set(grace=6)
		emp, email = self.person_of_type("G502Dtc", "Permanent")
		self.arrive(emp, 3, "09:34", late_entry=1)     # Frappe's flag knows no rule set
		frappe.set_user(email)
		day = self.my_day(email, 3)
		self.assertEqual(day["late_by_mins"], 4)
		self.assertEqual(day["grace_mins"], 6)
		self.assertFalse(day["is_late"])
		y, m = self.ym(3)
		self.assertEqual(ac.month(y, m)["totals"]["late_days"], 0)

	def test_seven_minutes_late_is_late_and_every_screen_says_so(self):
		self.rule_set(grace=6)
		emp, email = self.person_of_type("G502Seven", "Permanent")
		att = self.arrive(emp, 3, "09:37")
		self.assertEqual(frappe.db.get_value("Attendance", att, "alvoraa_late_arrival"), 1)
		frappe.set_user(email)
		self.assertTrue(self.my_day(email, 3)["is_late"])
		frappe.set_user("Administrator")
		per, _w, _m = aa._analyse([emp], self.d(3), self.d(3), 30)
		self.assertEqual(per[emp]["late"], 1)

	def test_the_screen_and_the_pay_engine_agree_on_every_arrival(self):
		"""Not a number copied twice: the month page's verdict against the engine's
		stored one, across arrivals either side of the grace, ticked and unticked."""
		self.rule_set(grace=6)
		emp, email = self.person_of_type("G502Agree", "Permanent")
		cases = [(False, 0), (True, 3), (True, 0)]
		i = 3
		for ticked, grace in cases:
			self.shift_is(grace, ticked)
			for hhmm in ("09:30", "09:33", "09:36", "09:37", "09:40"):
				i += 1
				att = self.arrive(emp, i, hhmm)
				frappe.set_user(email)
				screen = self.my_day(email, i)["is_late"]
				frappe.set_user("Administrator")
				pay = bool(frappe.db.get_value("Attendance", att, "alvoraa_late_arrival"))
				self.assertEqual(screen, pay, "ticked=%s grace=%s arrival=%s" % (ticked, grace, hhmm))


class ThePrecedence(GraceCase):

	def _grace(self, emp):
		return pra.grace_for(emp, aa._shift_row({}, SHIFT), pra.rule_set_for(self.company))

	def test_category_then_ticked_shift_then_rule_set(self):
		self.rule_set(grace=6, categories=[{"category": "Contract", "grace_minutes": 15}])
		contract, _ = self.person_of_type("G502Contract", "Contract")
		regular, _ = self.person_of_type("G502Regular", "Permanent")
		self.shift_is(3, ticked=True)
		self.assertEqual(self._grace(contract), (15, "category"))   # beats the shift
		self.assertEqual(self._grace(regular), (3, "shift"))        # beats the rule set
		self.shift_is(3, ticked=False)
		self.assertEqual(self._grace(regular), (6, "rule set"))     # the box is the switch
		self.shift_is(0, ticked=True)
		self.assertEqual(self._grace(regular), (0, "shift"))        # ticked 0 means none

	def test_a_category_grace_of_zero_means_no_override(self):
		self.rule_set(grace=6, categories=[{"category": "Contract", "grace_minutes": 0}])
		contract, _ = self.person_of_type("G502Zero", "Contract")
		self.assertEqual(self._grace(contract), (6, "rule set"))

	def test_the_organisation_default_never_overrides_a_rule_set(self):
		"""With a rule set the engine never looked at the organisation's number, and
		pay must not start to. A rule set of 0 stays 0."""
		self.rule_set(grace=0)
		frappe.db.set_default(aa.LATE_GRACE_KEY, "30")
		emp, _ = self.person_of_type("G502OrgNo", "Permanent")
		self.assertEqual(self._grace(emp), (0, "rule set"))

	def test_without_a_rule_set_the_shifts_number_then_the_organisation(self):
		"""No rule set: the shift's number counts ticked or not (Surbhi, 30 Nov
		2026, screens only); the organisation's default is the fallback."""
		emp, _ = self.person_of_type("G502None", "Permanent")
		frappe.db.set_default(aa.LATE_GRACE_KEY, "20")
		self.assertEqual(self._grace(emp), (20, "organisation"))
		self.shift_is(8, ticked=True)
		self.assertEqual(self._grace(emp), (8, "shift"))
		self.shift_is(8, ticked=False)
		self.assertEqual(self._grace(emp), (8, "shift"))

	def test_with_a_rule_set_an_unticked_shift_still_says_nothing(self):
		"""The decision above is for screens WITHOUT a rule set. Where the engine
		runs, an unticked shift number is ignored, exactly as the engine does."""
		self.rule_set(grace=6)
		emp, _ = self.person_of_type("G502Unt", "Permanent")
		self.shift_is(8, ticked=False)
		self.assertEqual(self._grace(emp), (6, "rule set"))


class PayDoesNotMove(GraceCase):
	"""No pay change. `_pick_grace` replaced three lines in the engine; the old
	lines are written out here as the oracle."""

	@staticmethod
	def old_engine_grace(category_grace, shift_grace, rule_set_grace):
		grace = category_grace
		if not grace:
			grace = rule_set_grace if shift_grace is None else shift_grace
		return grace

	def test_the_new_rule_gives_the_old_engine_answer_for_every_combination(self):
		for category in (None, 0, 15, 90):
			for shift in (None, 0, 3, 6, 45):
				for rule_set in (0, 6, 10):
					self.assertEqual(
						pra._pick_grace(category, shift, rule_set)[0],
						self.old_engine_grace(category, shift, rule_set),
						"category=%s shift=%s rule set=%s" % (category, shift, rule_set))

	def test_the_engine_still_judges_by_what_the_screen_calls_grace(self):
		"""day_rules_on is what pay and the banner ask; grace_for must be its twin."""
		self.rule_set(grace=6, categories=[{"category": "Contract", "grace_minutes": 90}])
		contract, _ = self.person_of_type("G502PayC", "Contract")
		regular, _ = self.person_of_type("G502PayR", "Permanent")
		rs = pra.rule_set_for(self.company)
		for ticked, grace in ((False, 0), (True, 3), (True, 45), (True, 0)):
			self.shift_is(grace, ticked)
			row = aa._shift_row({}, SHIFT)
			sg = pra.shift_grace_of(row)
			for emp in (contract, regular):
				self.assertEqual(
					pra.grace_for(emp, row, rs)[0],
					pra.day_rules_on(emp, getdate(self.d(3)), rs, sg)["grace_minutes"])


class TheOtherScreens(GraceCase):

	def test_trends_and_the_home_figure_do_not_count_a_day_inside_grace(self):
		self.rule_set(grace=6)
		emp, _ = self.person_of_type("G502Trends", "Permanent")
		self.arrive(emp, 3, "09:34", late_entry=1)     # inside the 6; Frappe flagged it
		self.arrive(emp, 4, "09:40", late_entry=1)     # outside it
		per, _w, _m = aa._analyse([emp], self.d(4), self.d(3), 30)
		self.assertEqual(per[emp]["late"], 1)
		figs = of.attendance_figures(of.Scope((self.company,), None), self.d(4), self.d(3))
		self.assertEqual(figs["late"], 1)

	def test_the_team_lists_use_the_same_rule(self):
		"""team_days and the person view call `late_on` with the row's own fields."""
		self.rule_set(grace=6)
		emp, _ = self.person_of_type("G502Team", "Permanent")
		self.arrive(emp, 3, "09:34", late_entry=1)
		r = frappe.get_all("Attendance", filters={"employee": emp},
		                   fields=["employee", "attendance_date", "shift", "in_time", "late_entry"])[0]
		self.assertFalse(aa.late_on(r, {}, pra.grace_resolver([emp])))

	def test_a_night_shift_arrival_after_midnight_is_late_not_early(self):
		"""The arithmetic is anchored to the attendance date, not to a clock face."""
		emp, _ = self.person("G502Night", shift=NIGHT)
		date = self.d(3)
		r = frappe._dict(employee=emp, attendance_date=date, shift=NIGHT,
		                 in_time="%s 00:10:00" % add_days(date, 1), late_entry=0)
		self.assertEqual(aa.late_on(r, {}, pra.grace_resolver([emp])), 1)

	def test_a_row_that_cannot_be_judged_keeps_frappes_flag(self):
		emp, _ = self.person("G502Nopunch")
		r = frappe._dict(employee=emp, attendance_date=self.d(3), shift=SHIFT,
		                 in_time=None, late_entry=1)
		self.assertEqual(aa.late_on(r, {}, pra.grace_resolver([emp])), 1)

	def test_without_a_rule_set_the_banners_answer_is_the_organisation_default(self):
		emp, _ = self.person("G502Banner")
		frappe.db.set_default(aa.LATE_GRACE_KEY, "10")
		self.assertEqual(pra.grace_for(emp, aa._shift_row({}, SHIFT), None),
		                 (10, "organisation"))


class TheTeamScreensFollowTheRuleToo(GraceCase):
	"""team_days and person() are wired to `late_on`; a revert must fail here."""

	def _manager_and_report(self, first):
		boss, boss_mail = self.person(first + "Boss")
		emp, email = self.person_of_type(first, "Permanent")
		frappe.db.set_value("Employee", emp, "reports_to", boss)
		return boss, boss_mail, emp

	def _shiftless_day(self, emp, i, hhmm, late_entry):
		date = self.d(i)
		frappe.get_doc({
			"doctype": "Attendance", "employee": emp, "attendance_date": date,
			"status": "Present", "working_hours": 9.0, "shift": None, "late_entry": late_entry,
			"in_time": "%s %s:00" % (date, hhmm), "out_time": "%s 18:30:00" % date,
			"company": self.company}).insert(ignore_permissions=True).submit()

	def test_team_days_and_person_judge_a_row_with_no_shift_by_the_default_shift(self):
		self.rule_set(grace=6)
		boss, boss_mail, emp = self._manager_and_report("G502Tm")
		self._shiftless_day(emp, 3, "09:34", late_entry=1)     # inside 6; Frappe's flag says late
		self._shiftless_day(emp, 4, "09:40", late_entry=0)     # past 6; Frappe's flag says on time
		frappe.set_user(boss_mail)
		rows = {str(r["date"]): r["late"] for r in ac.team_days(
			from_date=self.d(4), to_date=self.d(3), employee=emp)["rows"]}
		self.assertEqual(rows, {str(self.d(3)): False, str(self.d(4)): True})
		days = {d["date"]: d["late"] for d in aa.person(emp, self.d(4), self.d(3))["days"]}
		self.assertEqual((days[str(self.d(3))], days[str(self.d(4))]), (0, 1))


class TheBannerIgnoresADisabledRuleSet(GraceCase):

	def test_a_disabled_rule_set_does_not_set_the_banners_grace(self):
		from alvoraa_portal.day_marks import marks_today
		rs = self.rule_set(grace=6)
		emp, _ = self.person("G502Dis")
		shift = {"name": SHIFT, "start": "09:30:00", "end": "18:30:00"}
		until = lambda: marks_today(emp, {"company": self.company}, shift, [], self.d(3))["on_time_until"]
		self.assertEqual(until(), "09:36")
		frappe.db.set_value("Alvoraa Payroll Rule Set", rs.name, "enabled", 0)
		frappe.clear_cache(doctype="Alvoraa Payroll Rule Set")
		self.assertEqual(until(), "09:30")


class TheCategoryIsNotReadOnePersonAtATime(GraceCase):
	"""nfr-budget: the count of queries is the same for 3 people as for 30."""

	def _team(self, first, n):
		boss, boss_mail = self.person(first + "Boss")
		emps = []
		for i in range(n):
			emp, _ = self.person_of_type("%s%02d" % (first, i), "Permanent")
			frappe.db.set_value("Employee", emp, "reports_to", boss)
			self.day(emp, self.d(3), 9.0, in_time=self.d(3) + " 09:40:00")
			emps.append(emp)
		return boss_mail, emps

	def test_trends_and_team_days_cost_the_same_for_three_people_and_thirty(self):
		from alvoraa_portal.tests.leader_fixtures_012 import QueryCounter
		mail3, few = self._team("G502Q3", 3)
		mail30, many = self._team("G502Q30", 30)
		self.rule_set(grace=6, categories=[{"category": "Contract", "grace_minutes": 15}])
		date = self.d(3)

		def trends(emps):
			with QueryCounter() as q:
				aa._analyse(emps, date, date, 30)
			return q.count

		def team(mail):
			frappe.set_user(mail)
			with QueryCounter() as q:
				ac.team_days(from_date=date, to_date=date)
			frappe.set_user("Administrator")
			return q.count

		trends(few), team(mail3), team(mail30)   # warm Frappe's own caches (and each user's) first
		self.assertEqual(trends(many), trends(few))
		self.assertEqual(team(mail30), team(mail3))
