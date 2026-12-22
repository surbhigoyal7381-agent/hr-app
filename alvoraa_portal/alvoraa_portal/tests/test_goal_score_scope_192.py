"""Slice 192 (ALV-748): goal and score scope.

B1  the Appraisal Overview report reads through the Appraisal permission rules (ALV-748)
B2  HR of one company cannot add, change, move or delete another company's measures
B3  the goals tree shows no other company's goals, and blanks the numbers outside your line or HR scope
M1  the live score and the review copy count the same measures and objectives
M3  a manager who has left keeps no review powers

Synthetic people only. Each test names what it pins; every one was seen failing before its fix.
"""

import frappe
from frappe.utils import add_days, nowdate

from alvoraa_goals import kra_scoring, review_items
from alvoraa_portal import performance_api as pa
from alvoraa_portal.tests.test_kra_scoring_178 import make_cycle
from alvoraa_portal.tests.test_kra_scoring_178_review import Gen178
from alvoraa_portal.tests.test_portal_security_010 import _employee, _user
from alvoraa_portal.tests.test_review_copies_010d import _Team


class _Scope192(_Team):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		# A real manager of somebody in the other company, with an HR role: the org chart gives that reach.
		cls.boss_user = _user("s192.crossboss", ("HR Manager", "Employee"))
		cls.boss = _employee("S192CrossBoss", company=cls.company_a, user=cls.boss_user)
		cls.boss_report = _employee("S192CrossReport", company=cls.company_b, reports_to=cls.boss)
		frappe.db.commit()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee", self.manager, "status", "Active")
		frappe.db.commit()
		super().tearDown()

	def _as(self, user):
		frappe.set_user(user)

	def _plain_cycle(self):
		return self._cycle()


# ── B1 · the report ───────────────────────────────────────────────────────


class TestB1ReportReadsThroughThePermissionRules(_Scope192):
	"""ALV-748 B1: the Appraisal Overview report followed no company, stage or own-record rule."""

	def _report_employees(self, user):
		from frappe.desk.query_report import run

		frappe.set_user(user)
		try:
			out = run("Appraisal Overview", filters={})
		finally:
			frappe.set_user("Administrator")
		return {r["employee"] for r in out["result"]}

	def test_alv748_b1_hr_of_one_company_sees_no_other_company_no_own_row_and_nothing_before_hr_review(self):
		visible = self._review_of(self.stranger, "HR Review")                      # A, at HR Review: the one HR may see
		other = self._review_of(self.subject_b, "HR Review", company=self.company_b)    # B
		own = self._review_of(self.hr, "HR Review")                                # her own
		early = self._review_of(self.subject, "Manager Review")                    # A, too early
		self.assertTrue(all((visible, other, own, early)))
		seen = self._report_employees(self.hr_user)
		self.assertIn(self.stranger, seen)
		self.assertNotIn(self.subject_b, seen, "another company's appraisal is in the report")
		self.assertNotIn(self.hr, seen, "HR's own appraisal is in the report")
		self.assertNotIn(self.subject, seen, "an appraisal before HR Review is in the report")

	def test_alv748_b1_administrator_still_sees_every_row_and_more_than_twenty(self):
		"""Pins the row limit: a report that quietly stopped at 20 people would be worse than the leak."""
		company = "G066 Co"
		people = frappe.get_all("Employee", filters={"status": "Active", "company": company}, pluck="name", limit=25)
		if len(people) < 25:
			self.skipTest("this site has fewer than 25 active employees in one company")
		cycle = self._cycle(company=company)
		for emp in people:
			self._appraisal(emp, cycle, with_extension=False)
		from frappe.desk.query_report import run

		frappe.set_user("Administrator")
		rows = [r for r in run("Appraisal Overview", filters={"appraisal_cycle": cycle})["result"]]
		self.assertEqual(len(rows), 25)


# ── B2 · measures across companies ────────────────────────────────────────


class TestB2HrCannotChangeAnotherCompanysMeasures(_Scope192):
	def setUp(self):
		super().setUp()
		self.cycle = self._plain_cycle()
		self.kpi_a = self._kpi(self.subject, self.cycle)
		self.kpi_b = self._kpi(self.subject_b, self.cycle)

	def _args(self):
		return ("S192 measure", 10, self.cycle)

	def test_alv748_b2_hr_cannot_create_update_or_move_a_measure_into_another_company(self):
		self._as(self.hr_user)
		with self.assertRaises(frappe.PermissionError):
			pa.hr_save_kpi(self.subject_b, *self._args())                          # create
		with self.assertRaises(frappe.PermissionError):
			pa.hr_save_kpi(self.subject_b, *self._args(), kpi=self.kpi_b)          # update B's own measure
		with self.assertRaises(frappe.PermissionError):
			pa.hr_save_kpi(self.subject_b, *self._args(), kpi=self.kpi_a)          # move A's measure to B
		with self.assertRaises(frappe.PermissionError):
			pa.hr_save_kpi(self.subject, *self._args(), kpi=self.kpi_b)            # take B's measure over to A
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("KPI", self.kpi_a, "employee"), self.subject)
		self.assertEqual(frappe.db.get_value("KPI", self.kpi_b, "employee"), self.subject_b)

	def test_alv748_b2_hr_cannot_retarget_leave_the_cycle_relink_or_delete_another_companys_measure(self):
		self._as(self.hr_user)
		with self.assertRaises(frappe.PermissionError):
			pa.save_kpi("S192 retarget", 1, self.cycle, kpi=self.kpi_b)
		with self.assertRaises(frappe.PermissionError):
			pa.save_kpi("S192 new", 1, self.cycle, employee=self.subject_b)
		with self.assertRaises(frappe.PermissionError):
			pa.set_cycle_membership("kpi", self.kpi_b, self.cycle, 0)
		with self.assertRaises(frappe.PermissionError):
			pa.relink_kpi(self.kpi_b, None)
		with self.assertRaises(frappe.PermissionError):
			pa.delete_kpi(self.kpi_b)
		frappe.set_user("Administrator")
		self.assertTrue(frappe.db.exists("KPI", self.kpi_b))

	def test_alv748_b2_hr_still_works_inside_their_own_company(self):
		self._as(self.hr_user)
		made = pa.hr_save_kpi(self.subject, *self._args())
		self._cleanup.append(("KPI", made["name"]))
		pa.hr_save_kpi(self.subject, "S192 renamed", 20, self.cycle, kpi=self.kpi_a)
		pa.relink_kpi(self.kpi_a, None)
		pa.delete_kpi(self.kpi_a)
		frappe.set_user("Administrator")
		self.assertFalse(frappe.db.exists("KPI", self.kpi_a))

	def test_alv748_b2_a_system_manager_and_a_real_cross_company_manager_keep_their_reach(self):
		self._as(self.sysman_user)
		made = pa.hr_save_kpi(self.subject_b, *self._args())
		self._cleanup.append(("KPI", made["name"]))
		frappe.set_user("Administrator")
		# The boss is in company A and is the actual manager of a company-B person: the org chart gives the reach.
		report_kpi = self._kpi(self.boss_report, self.cycle)
		self._as(self.boss_user)
		pa.delete_kpi(report_kpi)
		frappe.set_user("Administrator")
		self.assertFalse(frappe.db.exists("KPI", report_kpi))


class TestB2TheReviewGuardsToo(_Scope192):
	def test_alv748_hr_cannot_suggest_ratings_or_open_the_team_appraisal_of_another_company(self):
		"""`_require_can_review` was the same any-HR-role early return (decision 7, 21 Dec)."""
		cycle = self._plain_cycle()
		self._appraisal(self.subject_b, cycle, status="Manager Review")
		self._as(self.hr_user)
		with self.assertRaises(frappe.PermissionError):
			pa.suggest_ratings(self.subject_b, cycle)
		with self.assertRaises(frappe.PermissionError):
			pa.get_team_appraisal(self.subject_b, cycle)

	def test_alv748_hr_cannot_pass_the_review_guard_for_another_company_but_can_for_their_own(self):
		frappe.set_user(self.hr_user)
		pa._require_can_review(self.subject)       # own company: no refusal
		with self.assertRaises(frappe.PermissionError):
			pa._require_can_review(self.subject_b)
		frappe.set_user(self.sysman_user)
		pa._require_can_review(self.subject_b)     # System Manager reaches every company


# ── B3 · the goals tree ───────────────────────────────────────────────────

_NUMBERS_GOAL = ("target_value", "actual_progress", "progress_pct", "trajectory", "status")
_NUMBERS_KPI = ("target_value", "actual_value", "attainment_pct", "trajectory", "status", "baseline_value", "weightage")


def _walk(nodes):
	for n in nodes or []:
		yield n
		yield from _walk(n.get("children"))


def _every_row(tree):
	rows = {}
	for g in _walk(tree["roots"]):
		rows[g["name"]] = g
		for k in g.get("kpis") or []:
			rows[k["name"]] = k
	for k in tree["unattached_kpis"]:
		rows[k["name"]] = k
	return rows


class _B3Fixture(_Scope192):
	def setUp(self):
		super().setUp()
		self.cycle = self._plain_cycle()
		self.goals = {}
		self.kpis = {}
		for key, emp in (("manager", self.manager), ("subject", self.subject), ("stranger", self.stranger),
		                 ("other", self.subject_b)):
			g = self._goal(emp, None, "2026-01-01", "2026-12-31", target=100)
			frappe.db.set_value("Individual Goal", g, {"progress_pct": 40, "actual_progress": 40, "trajectory": "At Risk"})
			k = self._kpi(emp, self.cycle, target=50, goal=g)
			frappe.db.set_value("KPI", k, {"attainment_pct": 60, "actual_value": 30})
			self.goals[key], self.kpis[key] = g, k
		frappe.db.commit()

	def _tree(self, user, **kw):
		frappe.set_user(user)
		try:
			return pa.get_performance_tree(**kw)
		finally:
			frappe.set_user("Administrator")


class TestB3TheGoalsTree(_B3Fixture):
	def test_alv748_b3_a_manager_sees_no_goal_of_another_company(self):
		rows = _every_row(self._tree(self.manager_user, scope="organisation"))
		self.assertNotIn(self.goals["other"], rows)
		self.assertNotIn(self.kpis["other"], rows)
		self.assertIn(self.goals["stranger"], rows)

	def test_alv748_b3_numbers_outside_the_line_are_blank_and_inside_it_are_kept(self):
		rows = _every_row(self._tree(self.manager_user, scope="organisation"))
		for key in ("manager", "subject"):          # self, and a report
			self.assertEqual(rows[self.goals[key]]["progress_pct"], 40, key)
			self.assertEqual(rows[self.kpis[key]]["attainment_pct"], 60, key)
		hidden_goal, hidden_kpi = rows[self.goals["stranger"]], rows[self.kpis["stranger"]]
		self.assertEqual(hidden_goal["goal_name"], frappe.db.get_value("Individual Goal", self.goals["stranger"], "goal_name"))
		for f in _NUMBERS_GOAL:
			self.assertIsNone(hidden_goal[f], f)
		for f in _NUMBERS_KPI:
			self.assertIsNone(hidden_kpi[f], f)

	def test_alv748_b3_a_number_filter_cannot_find_a_hidden_number(self):
		for kw in ({"progress_min": 40}, {"progress_max": 40}):       # each side of the range, on its own
			rows = _every_row(self._tree(self.manager_user, scope="organisation", **kw))
			self.assertIn(self.goals["subject"], rows, kw)
			self.assertNotIn(self.goals["stranger"], rows, f"a hidden number matched {kw}")
			self.assertNotIn(self.kpis["stranger"], rows, f"a hidden measure matched {kw}")
		tree = self._tree(self.manager_user, scope="organisation", trajectory="At Risk")
		self.assertNotIn(self.goals["stranger"], _every_row(tree))
		for g in tree["flat_goals"]:
			self.assertNotEqual(g["name"], self.goals["stranger"])

	def test_alv748_b3_a_measure_filter_cannot_find_a_hidden_low_measure(self):
		"""Added by the test pass. The setUp measures sit at 60%, so "at most 40" and "Off Track" could not reach a
		hidden measure at all; this one sits at 30%, where those two filters do match it."""
		low = self._kpi(self.stranger, self.cycle, target=50, goal=self.goals["stranger"])
		frappe.db.set_value("KPI", low, {"attainment_pct": 30, "actual_value": 15})
		frappe.db.commit()
		mine = self._kpi(self.subject, self.cycle, target=50, goal=self.goals["subject"])
		frappe.db.set_value("KPI", mine, {"attainment_pct": 30, "actual_value": 15})
		frappe.db.commit()
		for kw in ({"progress_max": 40}, {"trajectory": "Off Track"}):
			rows = _every_row(self._tree(self.manager_user, scope="organisation", **kw))
			self.assertIn(mine, rows, kw)                                  # a line report's 30% matches
			self.assertNotIn(low, rows, f"a hidden measure matched {kw}")    # a colleague's 30% does not

	def test_alv748_b3_a_parent_goal_in_another_company_is_not_pulled_in(self):
		frappe.db.set_value("Individual Goal", self.goals["subject"], "parent_goal", self.goals["other"])
		frappe.db.commit()
		tree = self._tree(self.manager_user, scope="organisation")
		self.assertNotIn(self.goals["other"], _every_row(tree))
		self.assertIn(self.goals["subject"], {g["name"] for g in tree["roots"]})

	def test_alv748_b3_hr_sees_their_company_with_numbers_and_not_the_other(self):
		rows = _every_row(self._tree(self.hr_user, scope="organisation"))
		self.assertNotIn(self.goals["other"], rows)
		self.assertEqual(rows[self.goals["stranger"]]["progress_pct"], 40)
		rows = _every_row(self._tree(self.hr_user, scope="team"))
		self.assertNotIn(self.goals["other"], rows)

	def test_alv748_b3_a_system_manager_still_sees_every_company_with_numbers(self):
		rows = _every_row(self._tree(self.sysman_user, scope="organisation"))
		self.assertEqual(rows[self.goals["other"]]["progress_pct"], 40)

	def test_alv748_b3_an_employee_in_my_department_sees_colleagues_goals_without_numbers(self):
		dept = frappe.get_all("Department", pluck="name", limit=1)
		if not dept:
			self.skipTest("no Department on this site")
		frappe.db.set_value("Employee", {"name": ["in", [self.stranger, self.subject, self.subject_b]]}, "department", dept[0])
		frappe.db.commit()
		rows = _every_row(self._tree(self.stranger_user, scope="department"))
		self.assertEqual(rows[self.goals["stranger"]]["progress_pct"], 40)
		self.assertIsNone(rows[self.goals["subject"]]["progress_pct"])
		self.assertNotIn(self.goals["other"], rows)

	def test_alv748_b3_the_tree_costs_a_bounded_number_of_queries(self):
		"""OPS-8: one number, before and after. Printed so the notes can quote it; the cap catches an N+1."""
		def count():
			frappe.set_user(self.manager_user)
			before = int(frappe.db.sql("show session status like 'Questions'")[0][1])
			pa.get_performance_tree(scope="organisation")
			after = int(frappe.db.sql("show session status like 'Questions'")[0][1])
			frappe.set_user("Administrator")
			return after - before

		n = min(count() for _ in range(3))
		print(f"\nS192 QUERIES get_performance_tree(organisation) as a manager, 4 people with goals: {n}")
		self.assertLess(n, 120)



# ── Personas, added by the test pass ─────────────────────────────────────


class TestPersonaProbes192(_B3Fixture):
	"""Who sees what: HR of both companies, HR plus System Manager with no Company rows, an employee with no line,
	and a manager who has left, each calling the endpoints directly. Reuses the B3 goals (one per person)."""

	def _make_user(self, local, roles, companies=()):
		user = _user(local, roles)
		for c in companies:
			frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company", "for_value": c}).insert(
				ignore_permissions=True)
		frappe.clear_cache(user=user)
		frappe.db.commit()
		return user

	def tearDown(self):
		frappe.db.delete("User Permission", {"user": ["like", "s010.s192.%"]})
		frappe.clear_cache()
		frappe.db.commit()
		super().tearDown()

	def test_persona_hr_of_two_companies_sees_both_with_numbers_and_may_edit_both(self):
		user = self._make_user("s192.hrboth", ("HR Manager", "Employee"), (self.company_a, self.company_b))
		rows = _every_row(self._tree(user, scope="organisation"))
		for key in ("stranger", "other"):
			self.assertEqual(rows[self.goals[key]]["progress_pct"], 40, key)
		frappe.set_user(user)
		pa._require_manages(self.subject_b)       # no refusal in either company
		pa._require_manages(self.subject)

	def test_persona_hr_plus_system_manager_current_wide_scope_pending_her_decision(self):
		"""Records today's behaviour, NOT an approved rule: HR plus System Manager with no Company rows reads every
		company, because System Manager is every company. Surbhi has not decided whether it should (05-review M-B).
		One such login exists on DTC and one on Grace (00-STATUS)."""
		user = self._make_user("s192.hrsm", ("HR Manager", "System Manager"))
		rows = _every_row(self._tree(user, scope="organisation"))
		self.assertEqual(rows[self.goals["other"]]["progress_pct"], 40)
		frappe.set_user(user)
		pa._require_manages(self.subject_b)

	def test_persona_employee_with_no_line_has_no_organisation_view_and_no_hr_writes(self):
		frappe.set_user(self.stranger_user)
		with self.assertRaises(frappe.PermissionError):
			pa.get_performance_tree(scope="organisation")
		with self.assertRaises(frappe.PermissionError):
			pa.hr_save_kpi(self.stranger, "S192 x", 10, self._plain_cycle())
		frappe.set_user("Administrator")
		rows = _every_row(self._tree(self.stranger_user, scope="mine"))
		self.assertEqual(rows[self.goals["stranger"]]["progress_pct"], 40)
		self.assertNotIn(self.goals["subject"], rows)

	def test_persona_a_manager_who_has_left_reads_no_tree_and_is_told_why(self):
		frappe.db.set_value("Employee", self.manager, "status", "Left")
		frappe.db.commit()
		frappe.set_user(self.manager_user)
		try:
			with self.assertRaises(frappe.PermissionError) as ctx:
				pa.get_performance_tree(scope="organisation")
		finally:
			frappe.set_user("Administrator")
		# ALV-748 (D1): the clear message, not "No Employee record is linked to your account."
		self.assertIn("no longer Active", str(ctx.exception))


# ── M3 · a manager who has left ───────────────────────────────────────────


class TestM3ALeaverKeepsNoManagerPowers(_Scope192):
	def _leave(self):
		frappe.db.set_value("Employee", self.manager, "status", "Left")
		frappe.db.commit()

	def test_alv748_m3_a_manager_who_has_left_is_nobodys_manager_and_has_no_record(self):
		self._as(self.manager_user)
		self.assertTrue(pa._is_manager_of(self.subject))                   # Active: still the manager
		self.assertEqual(pa._employee_id(), self.manager)
		self._leave()
		self.assertFalse(pa._is_manager_of(self.subject))
		self.assertIsNone(pa._employee_id())

	def test_alv748_m3_a_manager_who_has_left_cannot_act_in_a_review_or_through_the_direct_report_paths(self):
		cycle = self._plain_cycle()
		ap = self._appraisal(self.subject, cycle, status="Manager Review")
		self._as(self.manager_user)
		self.assertEqual(pa._review_actor(ap, "S192", ("manager", "hr", "subject"))[2], "manager")
		self._leave()
		with self.assertRaises(frappe.PermissionError) as ctx:
			pa._review_actor(ap, "S192", ("manager", "hr", "subject"))
		self.assertIn("no longer Active", str(ctx.exception))
		with self.assertRaises(frappe.PermissionError):
			pa._require_can_review(self.subject)

	def test_alv748_m3_a_manager_who_has_left_cannot_move_a_measure_in_or_out_of_a_cycle(self):
		cycle = self._plain_cycle()
		kpi = self._kpi(self.subject, cycle)
		self._as(self.manager_user)
		pa.set_cycle_membership("kpi", kpi, cycle, 1)      # Active: allowed
		self._leave()
		with self.assertRaises(frappe.PermissionError):
			pa.set_cycle_membership("kpi", kpi, cycle, 0)

	def test_alv748_m3_the_desk_line_of_a_leaver_is_empty(self):
		from alvoraa_goals.permissions import manageable_employees

		self.assertIn(self.subject, manageable_employees(self.manager_user))
		self._leave()
		self.assertEqual(manageable_employees(self.manager_user), [])


# ── M1 · live score and review copy ───────────────────────────────────────


class TestM1LiveAndReviewCountTheSame(Gen178):
	def _total(self, figures):
		return figures["total_pct"]

	def test_alv748_m1_a_measure_filed_in_no_cycle_counts_in_the_review_as_it_does_live(self):
		win, repeat, care = self.ready_example()
		for k, v in ((self.accounts, 8), (self.demos, 30), (self.complaints, 2), (self.callbacks, 70)):
			self.approved(k, v)
		stray = self.measure(win, "Stray measure", 10)
		frappe.db.set_value("KPI", stray.name, "appraisal_cycle", None)
		frappe.db.commit()
		live = kra_scoring.live_figures(self.emp, self.cycle)
		self.generate()
		from alvoraa_portal import performance_api

		ext = performance_api._get_or_create_extension(self.appraisal())
		review_items.open_review(ext)
		frappe.db.commit()
		review, _ = kra_scoring.review_figures(self.appraisal())
		self.assertEqual(self._total(live), self._total(review), "the score moved when the review opened")

	def test_alv748_m1_a_measure_filed_in_another_cycle_is_copied_with_its_objective(self):
		win, repeat, care = self.ready_example()
		other = make_cycle("S178 Other cycle 192", switch_on=False)
		self._made.append(("Appraisal Cycle", other))
		stray = self.measure(win, "Elsewhere", 10)
		frappe.db.set_value("KPI", stray.name, "appraisal_cycle", other)
		ap = frappe._dict(employee=self.emp, appraisal_cycle=self.cycle)
		_goals, kpis = review_items._items_for_review(
			frappe._dict(name="S192-none"), ap, add_days(nowdate(), -20), add_days(nowdate(), 20))
		self.assertIn(stray.name, {k.name for k in kpis})

	def test_alv748_m1_an_old_model_cycle_still_copies_by_the_measures_own_cycle(self):
		win, repeat, care = self.ready_example()
		frappe.db.set_value("Appraisal Cycle", self.cycle, kra_scoring.FIELD, "Item weights")
		other = make_cycle("S178 Other cycle 192b", switch_on=False)
		self._made.append(("Appraisal Cycle", other))
		stray = self.measure(win, "Elsewhere", 10)
		frappe.db.set_value("KPI", stray.name, "appraisal_cycle", other)
		ap = frappe._dict(employee=self.emp, appraisal_cycle=self.cycle)
		_goals, kpis = review_items._items_for_review(
			frappe._dict(name="S192-none"), ap, add_days(nowdate(), -20), add_days(nowdate(), 20))
		self.assertNotIn(stray.name, {k.name for k in kpis})

	def test_alv748_m1_a_future_plan_objective_counts_nowhere_live(self):
		sales = self.goal("Normal sales", self.SALES)
		self.measure(sales, "Sales measure", 10)
		future = self.goal("Care for next year", self.CARE)
		frappe.db.set_value("Individual Goal", future.name, "is_future_plan", 1)
		figures = kra_scoring.live_figures(self.emp, self.cycle)
		self.assertNotIn(future.name, figures["objectives"])
		care = {a["kra"]: a for a in figures["areas"]}[self.CARE]
		self.assertEqual(care["state"], "no_objectives")

	def test_alv748_m1_generation_holds_an_area_whose_only_objective_is_a_future_plan(self):
		"""Decision 6 at the generation check: the same objectives the live score counts."""
		sales = self.goal("Normal sales", self.SALES)
		self.measure(sales, "Sales measure", 10)
		future = self.goal("Care for next year", self.CARE)
		frappe.db.set_value("Individual Goal", future.name, "is_future_plan", 1)
		causes = kra_scoring.generation_report(self.cycle, [self.emp])[self.emp]["causes"]
		self.assertIn(self.CARE, causes.get("empty_areas", []))

	def test_alv748_m1_generation_counts_a_waiting_reading_on_a_measure_filed_in_no_cycle(self):
		"""The live figure and the review reach a measure through its objective; so must the generation check."""
		win, repeat, care = self.ready_example()
		stray = self.measure(win, "Stray measure", 10)
		frappe.db.set_value("KPI", stray.name, "appraisal_cycle", None)
		frappe.db.commit()
		self.log(stray, 8)
		causes = kra_scoring.generation_report(self.cycle, [self.emp])[self.emp]["causes"]
		self.assertEqual(causes.get("waiting"), 1)

	def test_alv748_m1_the_single_objective_writer_does_not_fail_on_a_future_plan_goal(self):
		future = self.goal("Care for next year", self.CARE)
		self.measure(future, "Future measure", 10)
		frappe.db.set_value("Individual Goal", future.name, "is_future_plan", 1)
		kra_scoring.recalculate_objective(future.name)    # must not raise


# ── Round 2 · N1, N2 and M-a (security review of 21 Dec) ───────────────────


class TestRound2ReadersFollowTheCompany(_B3Fixture):
	"""N1 goal_api.get_employee_goals, N2 performance_api.get_kpi_update_log, M-a goals_api.get_team_goals."""

	def _make_user(self, local, roles, companies=(), employee=None):
		user = _user(local, roles)
		if employee:       # first: saving an Employee for a login resets that login's User Permissions
			_employee(employee, company=self.company_a, user=user)
		for c in companies:
			frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company", "for_value": c}).insert(
				ignore_permissions=True)
		frappe.clear_cache(user=user)
		frappe.db.commit()
		return user

	def tearDown(self):
		# Submitted goals cannot be deleted by the base class: put them back to draft first.
		frappe.set_user("Administrator")
		frappe.db.set_value("Individual Goal", {"employee": ["in", [*self.goals_owners(), self.boss_report]]}, "docstatus", 0)
		frappe.db.delete("User Permission", {"user": ["like", "s010.s192.%"]})
		frappe.clear_cache()
		frappe.db.commit()
		super().tearDown()

	def setUp(self):
		super().setUp()
		# get_employee_goals lists submitted goals only.
		frappe.db.set_value("Individual Goal", {"name": ["in", list(self.goals.values())]}, "docstatus", 1)
		frappe.db.commit()

	def goals_owners(self):
		return [self.manager, self.subject, self.stranger, self.subject_b]

	def _goals(self, user, employee):
		from alvoraa_goals.api import goal_api

		frappe.set_user(user)
		try:
			return goal_api.get_employee_goals(employee)
		finally:
			frappe.set_user("Administrator")

	def _log(self, user, kpi):
		frappe.set_user(user)
		try:
			return pa.get_kpi_update_log(kpi)
		finally:
			frappe.set_user("Administrator")

	# N1
	def test_alv748_n1_hr_of_one_company_reads_goals_of_their_company_only(self):
		self.assertEqual(len(self._goals(self.hr_user, self.subject)), 1)
		with self.assertRaises(frappe.PermissionError):
			self._goals(self.hr_user, self.subject_b)

	def test_alv748_n1_hr_of_two_companies_reads_both(self):
		user = self._make_user("s192.n1both", ("HR Manager", "Employee"), (self.company_a, self.company_b))
		self.assertEqual(len(self._goals(user, self.subject)), 1)
		self.assertEqual(len(self._goals(user, self.subject_b)), 1)

	def test_alv748_n1_a_system_manager_and_administrator_still_read_every_company(self):
		self.assertEqual(len(self._goals(self.sysman_user, self.subject_b)), 1)
		self.assertEqual(len(self._goals("Administrator", self.subject_b)), 1)

	def test_alv748_n1_hr_who_manages_someone_in_another_company_still_reads_that_person(self):
		g = self._goal(self.boss_report, None, "2026-01-01", "2026-12-31", target=100)
		frappe.db.set_value("Individual Goal", g, "docstatus", 1)
		frappe.db.commit()
		self.assertEqual(len(self._goals(self.boss_user, self.boss_report)), 1)

	def test_alv748_n1_a_manager_who_has_left_reads_no_report_goals(self):
		self.assertEqual(len(self._goals(self.manager_user, self.subject)), 1)      # while Active
		frappe.db.set_value("Employee", self.manager, "status", "Left")
		frappe.db.commit()
		with self.assertRaises(frappe.PermissionError):
			self._goals(self.manager_user, self.subject)

	# N2
	def test_alv748_n2_hr_of_one_company_reads_the_log_of_their_company_only(self):
		self._log(self.hr_user, self.kpis["subject"])
		with self.assertRaises(frappe.PermissionError):
			self._log(self.hr_user, self.kpis["other"])

	def test_alv748_n2_hr_of_two_companies_reads_both_logs(self):
		# This reader needs an Employee record, so the login has one.
		user = self._make_user("s192.n2both", ("HR Manager", "Employee"), (self.company_a, self.company_b),
		                       employee="S192N2Both")
		self._log(user, self.kpis["subject"])
		self._log(user, self.kpis["other"])

	def test_alv748_n2_a_system_manager_reads_every_company_and_a_manager_reads_a_report(self):
		self._log(self.sysman_user, self.kpis["other"])
		self._log(self.manager_user, self.kpis["subject"])
		self._log(self.subject_user, self.kpis["subject"])

	# M-a
	def test_alv748_ma_a_manager_who_has_left_reads_no_team_goals_but_keeps_his_own_screens(self):
		from alvoraa_portal import goals_api

		frappe.set_user(self.manager_user)
		try:
			self.assertTrue(goals_api.get_team_goals())          # Active: his team shows
		finally:
			frappe.set_user("Administrator")
		frappe.db.set_value("Employee", self.manager, "status", "Left")
		frappe.db.commit()
		frappe.set_user(self.manager_user)
		try:
			with self.assertRaises(frappe.PermissionError) as ctx:
				goals_api.get_team_goals()
			self.assertIn("no longer Active", str(ctx.exception))
			self.assertEqual(goals_api._employee_id(), self.manager)     # his own goals screens are untouched
		finally:
			frappe.set_user("Administrator")


# ── Round 3 · R2-A: the goal cascade reader (architect review of round 2) ───


class TestRound3GoalCascade(_B3Fixture):
	"""goal_api.get_goal_cascade / cascade.get_cascade_tree follow the goal rules and blank numbers outside the
	caller's line or HR scope; get_cascade_alignment checks the caller may read the cascade."""

	def setUp(self):
		super().setUp()
		cascade = frappe.get_doc({
			"doctype": "Goal Cascade", "cascade_name": "S192 cascade", "company": self.company_a, "unit": "Orders",
			"period_start": add_days(nowdate(), -30), "period_end": add_days(nowdate(), 60),
			"company_target": 400, "status": "Active"})
		cascade.insert(ignore_permissions=True)
		self.cascade = cascade.name
		for g in self.goals.values():
			frappe.db.set_value("Individual Goal", g, "goal_cascade", self.cascade)
		frappe.db.commit()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.set_value("Individual Goal", {"name": ["in", list(self.goals.values())]}, "goal_cascade", None)
		frappe.db.delete("Cascade Alignment Report", {"goal_cascade": self.cascade})
		frappe.delete_doc("Goal Cascade", self.cascade, force=True, ignore_permissions=True)
		frappe.db.delete("User Permission", {"user": ["like", "s010.s192.%"]})
		frappe.db.set_value("Employee", self.subject, "branch", None)
		if frappe.db.exists("Branch", "S192 Branch"):
			frappe.delete_doc("Branch", "S192 Branch", force=True, ignore_permissions=True)
		frappe.clear_cache()
		frappe.db.commit()
		super().tearDown()

	def _make_user(self, local, roles, companies=(), branch=None):
		user = _user(local, roles)
		for allow, value in [("Company", c) for c in companies] + ([("Branch", branch)] if branch else []):
			frappe.get_doc({"doctype": "User Permission", "user": user, "allow": allow, "for_value": value}).insert(
				ignore_permissions=True)
		frappe.clear_cache(user=user)
		frappe.db.commit()
		return user

	def _read(self, user):
		from alvoraa_goals.api import goal_api

		frappe.set_user(user)
		try:
			flat = goal_api.get_goal_cascade(self.cascade)["flat_goals"]
		finally:
			frappe.set_user("Administrator")
		return {g["name"]: g for g in flat}

	def test_alv748_r2a_a_plain_employee_sees_neither_a_colleague_nor_another_company(self):
		rows = self._read(self.stranger_user)
		self.assertEqual(set(rows), {self.goals["stranger"]})
		self.assertEqual(rows[self.goals["stranger"]]["progress_pct"], 40)      # her own number stays

	def test_alv748_r2a_a_manager_sees_the_numbers_of_the_line_and_nothing_else(self):
		rows = self._read(self.manager_user)
		self.assertEqual(set(rows), {self.goals["manager"], self.goals["subject"]})
		for g in rows.values():
			self.assertEqual((g["progress_pct"], g["numbers_hidden"]), (40, 0))

	def test_alv748_r2a_hr_of_one_company_reads_that_company_only(self):
		rows = self._read(self.hr_user)
		self.assertEqual(set(rows), {self.goals[k] for k in ("manager", "subject", "stranger")})
		self.assertTrue(all(g["progress_pct"] == 40 for g in rows.values()))

	def test_alv748_r2a_hr_of_two_companies_reads_both(self):
		user = self._make_user("s192.r3both", ("HR Manager", "Employee"), (self.company_a, self.company_b))
		rows = self._read(user)
		self.assertEqual(set(rows), set(self.goals.values()))
		self.assertTrue(all(g["progress_pct"] == 40 for g in rows.values()))

	def test_alv748_r2a_administrator_and_a_system_manager_read_every_goal_with_numbers(self):
		for user in ("Administrator", self.sysman_user):
			rows = self._read(user)
			self.assertEqual(set(rows), set(self.goals.values()), user)
			self.assertTrue(all(g["progress_pct"] == 40 for g in rows.values()), user)

	def test_alv748_r2a_hr_limited_to_a_branch_sees_the_company_but_reads_only_that_branchs_numbers(self):
		frappe.get_doc({"doctype": "Branch", "branch": "S192 Branch"}).insert(ignore_permissions=True)
		frappe.db.set_value("Employee", self.subject, "branch", "S192 Branch")
		user = self._make_user("s192.r3branch", ("HR Manager", "Employee"), (self.company_a,), branch="S192 Branch")
		rows = self._read(user)
		self.assertIn(self.goals["stranger"], rows)
		self.assertEqual((rows[self.goals["subject"]]["progress_pct"], rows[self.goals["subject"]]["numbers_hidden"]), (40, 0))
		hidden = rows[self.goals["stranger"]]
		self.assertEqual((hidden["numbers_hidden"], hidden["progress_pct"], hidden["target_value"],
		                  hidden["status"], hidden["trajectory"], hidden["actual_progress"]), (1, None, None, None, None, None))

	def test_alv748_a_the_cascade_reader_shows_the_target_of_a_chain_owner_and_nothing_else_of_it(self):
		"""A branch-limited HR whose own manager (the stranger) has a goal in the cascade: that goal is listed with its
		numbers hidden (not her branch) but its target kept (her manager chain); another hidden goal keeps nothing."""
		frappe.get_doc({"doctype": "Branch", "branch": "S192 Branch"}).insert(ignore_permissions=True)
		frappe.db.set_value("Employee", self.subject, "branch", "S192 Branch")
		user = _user("s192.r5chain", ("HR Manager", "Employee"))
		chain_employee = _employee("S192R5Chain", company=self.company_a, reports_to=self.stranger, user=user)    # first: it resets User Permissions
		self.addCleanup(self._remove_employee, chain_employee)      # a left-over report would make the stranger a manager for every later test
		for allow, value in (("Company", self.company_a), ("Branch", "S192 Branch")):
			frappe.get_doc({"doctype": "User Permission", "user": user, "allow": allow, "for_value": value}).insert(
				ignore_permissions=True)
		frappe.clear_cache(user=user)
		frappe.db.commit()
		rows = self._read(user)
		own_line = rows[self.goals["stranger"]]
		self.assertEqual((own_line["numbers_hidden"], own_line["target_value"]), (1, 100))
		for f in ("actual_progress", "progress_pct", "trajectory", "status"):
			self.assertIsNone(own_line[f], f)
		other = rows[self.goals["manager"]]
		self.assertEqual((other["numbers_hidden"], other["target_value"], other["progress_pct"]), (1, None, None))
		self.assertEqual((rows[self.goals["subject"]]["numbers_hidden"], rows[self.goals["subject"]]["progress_pct"]), (0, 40))

	def _remove_employee(self, employee):
		frappe.set_user("Administrator")
		frappe.delete_doc("Employee", employee, force=True, ignore_permissions=True)
		frappe.db.commit()

	def test_alv748_r2a_the_server_side_alignment_totals_do_not_follow_the_caller(self):
		from alvoraa_goals.controllers.cascade import run_alignment_check

		for user in ("Administrator", self.stranger_user):
			frappe.set_user(user)
			try:
				report = run_alignment_check(self.cascade)
			finally:
				frappe.set_user("Administrator")
			self.assertEqual(report.sum_division_targets, 400, user)       # four goals of 100, whoever calls

	def test_alv748_r2a_a_goal_whose_parent_the_caller_cannot_see_is_a_root(self):
		"""R3-4: the subject's goal has the other company's goal as its parent; she must still find it in `goals`."""
		from alvoraa_goals.api import goal_api

		frappe.db.set_value("Individual Goal", self.goals["subject"], "parent_goal", self.goals["other"])
		frappe.db.commit()
		frappe.set_user(self.subject_user)
		try:
			roots = {g["name"] for g in goal_api.get_goal_cascade(self.cascade)["goals"]}
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(roots, {self.goals["subject"]})

	def test_alv748_r2a_the_alignment_reader_checks_the_cascade_before_it_reads_or_writes(self):
		from alvoraa_goals.api import goal_api

		nobody = self._make_user("s192.r3nobody", ("Desk User",))
		frappe.set_user(nobody)
		try:
			with self.assertRaises(frappe.PermissionError):
				goal_api.get_cascade_alignment(self.cascade)
		finally:
			frappe.set_user("Administrator")
		self.assertFalse(frappe.db.exists("Cascade Alignment Report", {"goal_cascade": self.cascade}), "it wrote a report")
		# R3-1: the report holds the sum of goal targets, which the DocType gives to HR and System Manager only.
		frappe.set_user(self.stranger_user)
		try:
			with self.assertRaises(frappe.PermissionError):
				goal_api.get_cascade_alignment(self.cascade)
		finally:
			frappe.set_user("Administrator")
		self.assertFalse(frappe.db.exists("Cascade Alignment Report", {"goal_cascade": self.cascade}), "it wrote a report")
		for user in (self.hr_user, self.sysman_user):
			frappe.set_user(user)
			try:
				self.assertTrue(goal_api.get_cascade_alignment(self.cascade), user)
			finally:
				frappe.set_user("Administrator")


# ── Round 3 · L1: the goal detail screen (route sweep 06c) ─────────────────


class TestRound3GoalDetail(_B3Fixture):
	"""goals_api.get_goal_detail opens a goal held above the caller. Numbers of people outside the caller's line
	or HR scope arrive blank: the goal's own, its measures, its contributors and its child goals."""

	def setUp(self):
		super().setUp()
		g = self.goals["manager"]
		self.own_kpi = self._kpi(self.subject, self.cycle, target=50, goal=g)           # the subject's own measure
		frappe.db.set_value("KPI", self.own_kpi, {"attainment_pct": 80, "actual_value": 40})
		self.evidence = frappe.get_doc({
			"doctype": "Goal Evidence", "parent": g, "parenttype": "Individual Goal", "parentfield": "evidence_items",
			"evidence_type": "Manual Entry", "value": 55, "validation_status": "Approved"})
		self.evidence.flags.alvoraa_approval_write = True          # the server's own write: rows are not saved on their own
		self.evidence.insert(ignore_permissions=True)
		self.child_mgr = self._goal(self.manager, None, "2026-01-01", "2026-12-31", target=100)
		self.child_own = self._goal(self.subject, None, "2026-01-01", "2026-12-31", target=100)
		for c in (self.child_mgr, self.child_own):
			frappe.db.set_value("Individual Goal", c, {"parent_goal": g, "progress_pct": 40})
		frappe.db.commit()

	def tearDown(self):
		frappe.db.delete("User Permission", {"user": ["like", "s010.s192.%"]})
		frappe.clear_cache()
		frappe.db.commit()
		super().tearDown()

	def _detail(self, user, goal):
		from alvoraa_portal import goals_api

		frappe.set_user(user)
		try:
			return goals_api.get_goal_detail(goal)
		finally:
			frappe.set_user("Administrator")

	def _hr_with_record(self, local, companies):
		user = _user(local, ("HR Manager", "Employee"))
		_employee("S192" + local.replace(".", ""), company=self.company_a, user=user)   # first: it resets User Permissions
		for c in companies:
			frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company", "for_value": c}).insert(
				ignore_permissions=True)
		frappe.clear_cache(user=user)
		frappe.db.commit()
		return user

	def test_alv748_l1_a_goal_held_above_you_arrives_without_its_numbers_or_other_peoples_measures(self):
		d = self._detail(self.subject_user, self.goals["manager"])
		self.assertEqual(d["numbers_hidden"], 1)
		for f in ("actual_progress", "progress_pct", "trajectory", "status"):
			self.assertIsNone(d[f], f)
		self.assertEqual(d["target_value"], 100)      # her decision A: the manager is above her, so the target shows
		self.assertEqual(d["evidence"], [])           # a real row exists; it is not shown
		self.assertEqual(d["goal_name"], frappe.db.get_value("Individual Goal", self.goals["manager"], "goal_name"))
		by_kpi = {k["name"]: k for k in d["linked_kpis"]}
		self.assertEqual(set(by_kpi), {self.kpis["manager"], self.own_kpi})
		other = by_kpi[self.kpis["manager"]]                          # the manager's own measure
		self.assertEqual(other["numbers_hidden"], 1)
		for f in ("target_value", "actual_value", "attainment_pct", "weightage", "status"):
			self.assertIsNone(other[f], f)
		mine = by_kpi[self.own_kpi]                                   # her own measure stays
		self.assertEqual((mine["numbers_hidden"], mine["attainment_pct"], mine["actual_value"]), (0, 80, 40))
		contributors = {c["employee"]: c for c in d["contributors"]}
		self.assertIsNone(contributors[self.manager]["avg_attainment"])
		self.assertEqual(contributors[self.subject]["avg_attainment"], 80)
		kids = {c["name"]: c for c in d["child_goals"]}
		self.assertEqual((kids[self.child_mgr]["numbers_hidden"], kids[self.child_mgr]["progress_pct"],
		                  kids[self.child_mgr]["status"]), (1, None, None))
		self.assertEqual((kids[self.child_own]["numbers_hidden"], kids[self.child_own]["progress_pct"]), (0, 40))
		self.assertNotIn("employee", kids[self.child_mgr])             # the id was only used to decide

	def test_alv748_l1_your_own_goal_and_your_lines_goals_keep_their_numbers(self):
		own = self._detail(self.subject_user, self.goals["subject"])
		self.assertEqual((own["numbers_hidden"], own["progress_pct"], own["target_value"]), (0, 40, 100))
		line = self._detail(self.manager_user, self.goals["subject"])
		self.assertEqual((line["numbers_hidden"], line["progress_pct"]), (0, 40))
		top = self._detail(self.manager_user, self.goals["manager"])
		self.assertEqual([e["value"] for e in top["evidence"]], [55])      # whoever may see the numbers gets the evidence
		self.assertEqual({k["name"]: k["numbers_hidden"] for k in top["linked_kpis"]},
		                 {self.kpis["manager"]: 0, self.own_kpi: 0})

	def test_alv748_l1_hr_of_one_company_reads_numbers_in_that_company_and_is_still_refused_in_the_other(self):
		user = self._hr_with_record("s192.l1one", (self.company_a,))
		d = self._detail(user, self.goals["manager"])
		self.assertEqual((d["numbers_hidden"], d["progress_pct"]), (0, 40))
		self.assertTrue(all(k["numbers_hidden"] == 0 for k in d["linked_kpis"]))
		with self.assertRaises(frappe.PermissionError):
			self._detail(user, self.goals["other"])

	def test_alv748_l1_hr_of_two_companies_reads_numbers_in_both_and_a_system_manager_in_every_one(self):
		user = self._hr_with_record("s192.l1both", (self.company_a, self.company_b))
		for who in (user, self.sysman_user):
			d = self._detail(who, self.goals["other"])
			self.assertEqual((d["numbers_hidden"], d["progress_pct"]), (0, 40), who)


# ── Round 4 · A: the target of a goal held above you; D: the empty report line ─


class TestRound4TargetOfGoalsAboveYou(_B3Fixture):
	"""Her decision of 21 Dec: for a goal held by someone in your own manager chain (the chain the align picker uses)
	the goal's target is shown; its actual, progress, trajectory, status and evidence stay hidden, and so do the
	measures of that person. Goals of anyone else outside the line or HR scope stay fully hidden, target included."""

	def setUp(self):
		super().setUp()
		self.up2 = _employee("S192Up2", company=self.company_a)
		self.up2_goal = self._goal(self.up2, None, "2026-01-01", "2026-12-31", target=250)
		frappe.db.set_value("Individual Goal", self.up2_goal, {"progress_pct": 40, "actual_progress": 100, "trajectory": "At Risk"})
		frappe.db.set_value("Employee", self.manager, "reports_to", self.up2)         # subject -> manager -> up2
		frappe.db.set_value("Individual Goal", self.goals["subject"], "parent_goal", self.goals["manager"])
		frappe.db.commit()

	def tearDown(self):
		frappe.db.delete("User Permission", {"user": ["like", "s010.s192.%"]})
		frappe.db.set_value("Employee", self.manager, "reports_to", None)
		frappe.clear_cache()
		frappe.db.commit()
		super().tearDown()

	def _detail(self, user, goal):
		from alvoraa_portal import goals_api

		frappe.set_user(user)
		try:
			return goals_api.get_goal_detail(goal)
		finally:
			frappe.set_user("Administrator")

	def _shown_target_only(self, d, target):
		self.assertEqual(d["numbers_hidden"], 1)
		self.assertEqual(d["target_value"], target)
		for f in ("actual_progress", "progress_pct", "trajectory", "status"):
			self.assertIsNone(d[f], f)
		self.assertEqual(d["evidence"], [])

	def test_alv748_a_the_manager_above_shows_the_target_and_nothing_else(self):
		d = self._detail(self.subject_user, self.goals["manager"])
		self._shown_target_only(d, 100)
		self.assertTrue(all(k["numbers_hidden"] == 1 and k["target_value"] is None for k in d["linked_kpis"] if k["employee"] == self.manager))

	def test_alv748_a_a_manager_two_levels_up_shows_the_target_too(self):
		self._shown_target_only(self._detail(self.subject_user, self.up2_goal), 250)

	def test_alv748_a_the_tree_shows_the_target_of_the_goal_above_and_hides_the_rest(self):
		rows = _every_row(self._tree(self.subject_user, scope="mine"))
		above = rows[self.goals["manager"]]
		self.assertEqual((above["numbers_hidden"], above["target_value"]), (1, 100))
		for f in ("actual_progress", "progress_pct", "trajectory", "status"):
			self.assertIsNone(above[f], f)
		self.assertEqual(rows[self.goals["subject"]]["progress_pct"], 40)      # her own stays complete

	def test_alv748_a_a_colleague_outside_the_line_shows_nothing_not_even_the_target(self):
		with self.assertRaises(frappe.PermissionError):
			self._detail(self.stranger_user, self.goals["subject"])
		dept = frappe.get_all("Department", pluck="name", limit=1)
		if dept:
			frappe.db.set_value("Employee", {"name": ["in", [self.stranger, self.subject]]}, "department", dept[0])
			frappe.db.commit()
			rows = _every_row(self._tree(self.stranger_user, scope="department"))
			self.assertEqual((rows[self.goals["subject"]]["numbers_hidden"], rows[self.goals["subject"]]["target_value"]), (1, None))

	def test_alv748_a_hr_of_another_company_shows_nothing_of_this_company(self):
		user = _user("s192.r4hrb", ("HR Manager", "Employee"))
		_employee("S192R4HrB", company=self.company_b, user=user)
		frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company", "for_value": self.company_b}).insert(
			ignore_permissions=True)
		frappe.clear_cache(user=user)
		frappe.db.commit()
		with self.assertRaises(frappe.PermissionError):
			self._detail(user, self.goals["manager"])
		rows = _every_row(self._tree(user, scope="organisation"))
		self.assertNotIn(self.goals["manager"], rows)

	def test_alv748_a_a_manager_who_has_left_still_shows_the_target_as_the_align_picker_does(self):
		from alvoraa_portal import goals_api

		frappe.db.set_value("Employee", self.manager, "status", "Left")
		frappe.db.commit()
		self._shown_target_only(self._detail(self.subject_user, self.goals["manager"]), 100)
		frappe.set_user(self.subject_user)
		try:
			options = {o["value"]: o for o in goals_api.get_alignment_options()["options"]}
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(options[self.goals["manager"]]["target"], 100)       # the picker lists the leaver's goal today

	def test_alv748_a_the_rule_is_one_shared_list(self):
		from alvoraa_goals.permissions import employees_with_target

		frappe.set_user(self.subject_user)
		try:
			self.assertEqual({self.manager, self.up2} <= employees_with_target(), True)
			self.assertNotIn(self.stranger, employees_with_target())
		finally:
			frappe.set_user("Administrator")


class TestRound4EmptyReportLine(_Scope192):
	def _message(self, user):
		from frappe.desk.query_report import run

		frappe.set_user(user)
		try:
			return run("Appraisal Overview", filters={}).get("message")
		finally:
			frappe.set_user("Administrator")

	def test_alv748_d_an_empty_report_for_hr_says_when_reviews_appear(self):
		self.assertIn("HR Review", self._message(self.hr_user) or "")

	def test_alv748_d_a_report_with_rows_has_no_line(self):
		visible = self._review_of(self.stranger, "HR Review")
		self.assertTrue(visible)
		self.assertFalse(self._message(self.hr_user))
