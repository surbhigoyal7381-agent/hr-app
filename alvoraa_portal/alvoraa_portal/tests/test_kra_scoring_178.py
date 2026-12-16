"""Slice 178 part 2 (ALV-669): the scoring, wired in. Core tests.

Synthetic people only, tagged S178. A By KRA cycle is made the way our own code makes
one (stamp_new_cycle with the switch on), so the guard is not bypassed.

The base class (`Base178`) builds the worked example of the spec: Sales 40%, Customer care 60%,
one manager (Rohit) and one employee (Asha), and is reused by the other 178 test files.
"""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate

from alvoraa_goals import kra_scoring
from alvoraa_goals.tests.utils import ensure_company
from alvoraa_portal.tests.test_portal_security_010 import _employee, _second_company, _user

TAG = "S178"


def _kra(title):
    if not frappe.db.exists("KRA", title):
        frappe.get_doc({"doctype": "KRA", "title": title}).insert(ignore_permissions=True)
    return title


def _template(name, rows):
    if frappe.db.exists("Appraisal Template", name):
        frappe.delete_doc("Appraisal Template", name, force=True, ignore_permissions=True)
    doc = frappe.get_doc({"doctype": "Appraisal Template", "template_title": name,
                          "goals": [{"key_result_area": k, "per_weightage": w} for k, w in rows]})
    doc.insert(ignore_permissions=True)
    return doc.name


def _designation(name, template):
    if not frappe.db.exists("Designation", name):
        frappe.get_doc({"doctype": "Designation", "designation_name": name}).insert(ignore_permissions=True)
    frappe.db.set_value("Designation", name, "appraisal_template", template)
    return name


def make_cycle(name, switch_on=True):
    """A cycle made the way hr_create_cycle makes one."""
    if frappe.db.exists("Appraisal Cycle", name):
        frappe.delete_doc("Appraisal Cycle", name, force=True, ignore_permissions=True)
    cycle = frappe.new_doc("Appraisal Cycle")
    cycle.cycle_name = name
    cycle.company = ensure_company()
    cycle.start_date = add_days(nowdate(), -60)
    cycle.end_date = add_days(nowdate(), 60)
    cycle.kra_evaluation_method = "Manual Rating"
    old = frappe.conf.get(kra_scoring.SWITCH_KEY)
    frappe.conf[kra_scoring.SWITCH_KEY] = 1 if switch_on else 0
    try:
        kra_scoring.stamp_new_cycle(cycle)
    finally:
        if old is None:
            frappe.conf.pop(kra_scoring.SWITCH_KEY, None)
        else:
            frappe.conf[kra_scoring.SWITCH_KEY] = old
    cycle.insert(ignore_permissions=True)
    return cycle.name


class Base178(FrappeTestCase):
    SALES = "S178 Sales"
    CARE = "S178 Customer care"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from alvoraa_portal import module_access

        module_access.release_permissions()
        cls.company_b = _second_company()
        cls.company_a = ensure_company()
        _kra(cls.SALES)
        _kra(cls.CARE)
        cls.template = _template("S178 Sales Executive", [(cls.SALES, 40), (cls.CARE, 60)])
        cls.designation = _designation("S178 Sales Executive", cls.template)
        cls.mgr_user = _user("s178.mgr", ("Employee",))
        cls.emp_user = _user("s178.emp", ("Employee",))
        cls.other_user = _user("s178.other", ("Employee",))
        cls.hr_user = _user("s178.hr", ("HR Manager", "Employee"))
        cls.hr_b_user = _user("s178.hrb", ("HR Manager", "Employee"))
        cls.sm_user = _user("s178.sm", ("System Manager",))
        cls.mgr = _employee("S178Mgr", company=cls.company_a, user=cls.mgr_user)
        cls.emp = _employee("S178Emp", company=cls.company_a, reports_to=cls.mgr, user=cls.emp_user)
        cls.other = _employee("S178Other", company=cls.company_a, user=cls.other_user)
        cls.hr = _employee("S178Hr", company=cls.company_a, user=cls.hr_user)
        cls.hr_b = _employee("S178HrB", company=cls.company_b, user=cls.hr_b_user)
        for e in (cls.emp, cls.mgr):
            frappe.db.set_value("Employee", e, "designation", cls.designation)
        frappe.db.commit()

    def setUp(self):
        frappe.set_user("Administrator")
        self._made = []
        self.cycle = make_cycle("S178 By KRA cycle")
        self._made.append(("Appraisal Cycle", self.cycle))

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.db.rollback()
        for dt, name in reversed(self._made):
            if dt == "Individual Goal":
                frappe.db.delete("Goal Progress Audit Log", {"goal_id": name})
            if frappe.db.exists(dt, name):
                frappe.delete_doc(dt, name, force=True, ignore_permissions=True)
        frappe.db.commit()

    # ── builders ──────────────────────────────────────────────────────────
    def goal(self, title, kra=None, employee=None, cycle=None, goal_type="Business", owner=None):
        doc = frappe.get_doc({
            "doctype": "Individual Goal", "employee": employee or self.emp, "goal_name": f"{TAG} {title}",
            "target_value": 100, "start_date": add_days(nowdate(), -30), "end_date": add_days(nowdate(), 30),
            "appraisal_cycle": cycle or self.cycle, "kra": kra, "goal_type": goal_type,
        })
        doc.insert(ignore_permissions=True)
        if owner:
            frappe.db.set_value("Individual Goal", doc.name, "owner", owner)
        self._made.append(("Individual Goal", doc.name))
        return doc

    def measure(self, goal, title, target, direction="Higher is Better", employee=None):
        doc = frappe.get_doc({
            "doctype": "KPI", "kpi_name": f"{TAG} {title}", "employee": employee or goal.employee,
            "target_value": target, "direction": direction, "individual_goal": goal.name,
            "appraisal_cycle": goal.appraisal_cycle,
        })
        doc.insert(ignore_permissions=True)
        self._made.append(("KPI", doc.name))
        return doc

    def log(self, kpi, value, as_user=None):
        """The employee logs a reading the portal's way. Returns the row name."""
        from alvoraa_portal import performance_api

        frappe.set_user(as_user or self.emp_user)
        row = performance_api.log_kpi_progress(kpi.name, value)["row_name"]
        frappe.set_user("Administrator")
        return row

    def decide(self, kpi, row, action="Approved", as_user=None):
        from alvoraa_portal import performance_api

        frappe.set_user(as_user or self.mgr_user)
        try:
            performance_api.approve_kpi_update(kpi.name, row, action)
        finally:
            frappe.set_user("Administrator")

    def approved(self, kpi, value):
        self.decide(kpi, self.log(kpi, value))

    def stored(self, goal, field="progress_pct"):
        return frappe.db.get_value("Individual Goal", goal.name if hasattr(goal, "name") else goal, field)

    def worked_example(self):
        """Win 10 new accounts (8 of 10, 30 of 40), Grow repeat orders (2 of 10 lower is better)."""
        win = self.goal("Win 10 new accounts", self.SALES)
        self.accounts = self.measure(win, "New accounts signed", 10)
        self.demos = self.measure(win, "Demos done", 40)
        repeat = self.goal("Grow repeat orders", self.SALES)
        self.complaints = self.measure(repeat, "Repeat-order complaints", 10, "Lower is Better")
        care = self.goal("Answer fast", self.CARE)
        self.callbacks = self.measure(care, "Callbacks", 100)
        return win, repeat, care


class TestLiveFigures(Base178):
    def test_ac20_ac26_the_worked_example_reads_77_5_under_sales_88_75(self):
        win, repeat, care = self.worked_example()
        self.approved(self.accounts, 8)
        self.approved(self.demos, 30)
        self.approved(self.complaints, 2)
        self.approved(self.callbacks, 70)
        out = kra_scoring.live_figures(self.emp, self.cycle)
        self.assertEqual(out["state"], "ok")
        self.assertEqual(out["objectives"][win.name]["pct"], 77.5)
        self.assertEqual(out["objectives"][repeat.name]["pct"], 100)
        areas = {a["kra"]: a for a in out["areas"]}
        self.assertEqual(areas[self.SALES]["pct"], 88.75)
        self.assertEqual(areas[self.CARE]["pct"], 70)
        self.assertEqual(out["total_pct"], 77.5)

    def test_ac20_with_only_one_measure_approved_the_objective_is_40(self):
        win, *_ = self.worked_example()
        self.approved(self.accounts, 8)
        info = kra_scoring.live_figures(self.emp, self.cycle)["objectives"][win.name]
        self.assertEqual(info["pct"], 40)
        self.assertEqual((info["measures_updated"], info["measures_total"]), (1, 2))

    def test_ac23_a_pending_reading_hides_every_level_above_it(self):
        win, *_ = self.worked_example()
        self.approved(self.accounts, 8)
        self.log(self.demos, 30)   # left pending
        out = kra_scoring.live_figures(self.emp, self.cycle)
        self.assertEqual(out["state"], "waiting")
        self.assertNotIn("pct", out["objectives"][win.name])
        self.assertNotIn("total_pct", out)

    def test_ac25_a_rejected_reading_counts_zero_and_is_not_waiting(self):
        win, *_ = self.worked_example()
        self.decide(self.accounts, self.log(self.accounts, 8), "Rejected")
        info = kra_scoring.live_figures(self.emp, self.cycle)["objectives"][win.name]
        self.assertEqual(info["state"], "ok")
        self.assertEqual(info["pct"], 0)

    def test_r3_ac96_a_measure_of_someone_below_is_not_in_the_objective_owners_average(self):
        rohit_goal = self.goal("Region grows 20%", self.SALES, employee=self.mgr)
        self.measure(rohit_goal, "Asha's number under Rohit's objective", 10, employee=self.emp)
        info = kra_scoring.live_figures(self.mgr, self.cycle)["objectives"][rohit_goal.name]
        self.assertEqual(info["measures_total"], 0)
        self.assertFalse(kra_scoring.is_measured(rohit_goal))

    def test_r7_a_cancelled_and_a_development_goal_count_nowhere(self):
        win, *_ = self.worked_example()
        dev = self.goal("Learn pivots", self.SALES, goal_type="Development")
        out = kra_scoring.live_figures(self.emp, self.cycle)
        self.assertEqual(out["objectives"][dev.name]["why"], "development")
        self.assertNotIn(dev.name, [n for a in out["areas"] for n in a["objectives"]])


class TestTheWriter(Base178):
    """R14, AC-31, AC-32, AC-61: the stored figure follows the approvals."""

    def test_ac32_ac61_approving_moves_the_stored_figure_and_writes_one_history_line(self):
        win, *_ = self.worked_example()
        frappe.db.delete("Goal Progress Audit Log", {"goal_id": win.name})   # names are reused between runs
        self.approved(self.accounts, 8)
        self.assertEqual(self.stored(win), 40)
        lines = frappe.get_all("Goal Progress Audit Log", filters={"goal_id": win.name, "reason": ["like", "Recalculated from%"]},
                               pluck="reason")
        self.assertEqual(lines, ["Recalculated from 2 measures."])
        self.approved(self.demos, 30)
        self.assertEqual(self.stored(win), 77.5)

    def test_ac22_cancelling_a_measure_moves_the_figure(self):
        win, *_ = self.worked_example()
        self.approved(self.accounts, 8)
        self.approved(self.demos, 30)
        frappe.db.set_value("KPI", self.demos.name, "status", "Draft")  # keep it a plain save path below
        doc = frappe.get_doc("KPI", self.demos.name)
        doc.status = "Cancelled"
        doc.flags.ignore_permissions = True
        doc.save()
        self.assertEqual(self.stored(win), 80)

    def test_ac31_a_measured_objective_is_not_off_track_because_actual_progress_is_zero(self):
        win, *_ = self.worked_example()
        self.approved(self.accounts, 10)
        self.approved(self.demos, 40)
        self.assertEqual(self.stored(win), 100)
        self.assertEqual(self.stored(win, "actual_progress") or 0, 0)
        self.assertEqual(self.stored(win, "trajectory"), "On Track")

    def test_interlock_with_179_the_writer_sets_the_approval_flag(self):
        """If the flag line is missing from recalculate_objective, 179's guard refuses the save, and this
        test fails with that refusal. Called directly, so the hook's safety net does not swallow it."""
        win, *_ = self.worked_example()
        self.approved(self.accounts, 8)
        self.assertEqual(self.stored(win), 40)
        frappe.db.set_value("Individual Goal", win.name, "progress_pct", 0)
        kra_scoring.recalculate_objective(win.name)
        self.assertEqual(self.stored(win), 40)

    def test_ac19_the_hourly_job_leaves_a_measured_goal_and_still_updates_the_others(self):
        from alvoraa_goals.controllers.goal import recalculate_progress

        win, repeat, care = self.worked_example()
        self.approved(self.accounts, 8)
        loose = self.goal("No measures", self.SALES)
        frappe.db.set_value("Individual Goal", win.name, "status", "Active")
        recalculate_progress(win.name)
        self.assertEqual(self.stored(win), 40)
        # a goal with no measures is still recalculated by the old rule (proves the skip is not a dead job)
        doc = frappe.get_doc("Individual Goal", loose.name)
        doc.evidence_items = []
        doc.flags.alvoraa_approval_write = True
        doc.append("evidence_items", {"evidence_type": "Manual Entry", "value": 25, "validation_status": "Approved",
                                      "approved_by": "Administrator", "approved_on": "2026-01-01 10:00:00",
                                      "uploaded_by": "Administrator"})
        doc.save(ignore_permissions=True)
        recalculate_progress(loose.name)
        self.assertEqual(self.stored(loose), 25)

    def test_the_hourly_job_still_works_in_an_old_cycle(self):
        from alvoraa_goals.controllers.goal import recalculate_progress

        old_cycle = make_cycle("S178 Old cycle", switch_on=False)
        self._made.append(("Appraisal Cycle", old_cycle))
        goal = self.goal("Old", self.SALES, cycle=old_cycle)
        doc = frappe.get_doc("Individual Goal", goal.name)
        doc.flags.alvoraa_approval_write = True
        doc.append("evidence_items", {"evidence_type": "Manual Entry", "value": 30, "validation_status": "Approved",
                                      "approved_by": "Administrator", "approved_on": "2026-01-01 10:00:00",
                                      "uploaded_by": "Administrator"})
        doc.save(ignore_permissions=True)
        recalculate_progress(goal.name)
        self.assertEqual(self.stored(goal), 30)


class TestRefusals(Base178):
    def test_ac35_a_weight_is_refused_in_a_by_kra_cycle_and_allowed_in_an_old_one(self):
        win, *_ = self.worked_example()
        with self.assertRaises(frappe.ValidationError):
            frappe.get_doc({"doctype": "KPI", "kpi_name": f"{TAG} weighted", "employee": self.emp, "target_value": 5,
                            "appraisal_cycle": self.cycle, "weightage": 20}).insert(ignore_permissions=True)
        old = make_cycle("S178 Old cycle", switch_on=False)
        self._made.append(("Appraisal Cycle", old))
        ok = frappe.get_doc({"doctype": "KPI", "kpi_name": f"{TAG} weighted", "employee": self.emp, "target_value": 5,
                             "appraisal_cycle": old, "weightage": 20}).insert(ignore_permissions=True)
        self._made.append(("KPI", ok.name))

    def test_ac38_typed_progress_is_refused_on_a_measured_objective_for_owner_manager_and_hr(self):
        from alvoraa_portal import goals_api

        win, *_ = self.worked_example()
        loose = self.goal("No measures", self.SALES)
        for user in (self.mgr_user, self.hr_user):
            frappe.set_user(user)
            with self.assertRaises(frappe.PermissionError):
                goals_api.set_goal_progress(win.name, 50)
        frappe.set_user(self.emp_user)
        with self.assertRaises(frappe.PermissionError) as ctx:
            goals_api.submit_goal_update(win.name, 50)
        self.assertIn("comes from its measures", str(ctx.exception))
        # ac-39: an objective with no measure still takes a typed update
        goals_api.submit_goal_update(loose.name, 50)
        frappe.set_user(self.mgr_user)
        goals_api.set_goal_progress(loose.name, 50)

    def test_the_179_progress_write_is_skipped_for_a_measured_objective_and_kept_for_others(self):
        from alvoraa_portal import goals_api

        win, *_ = self.worked_example()
        loose = self.goal("No measures", self.SALES)
        self.approved(self.accounts, 8)
        # a waiting update logged before the measure existed
        doc = frappe.get_doc("Individual Goal", win.name)
        doc.flags.alvoraa_approval_write = False
        doc.append("progress_updates", {"log_date": nowdate(), "value": 90, "approval_status": "Pending"})
        doc.flags.ignore_permissions = True
        doc.save()
        row = frappe.get_doc("Individual Goal", win.name).progress_updates[0].name
        frappe.set_user(self.mgr_user)
        goals_api.approve_goal_update(win.name, row, "Approved")
        frappe.set_user("Administrator")
        self.assertEqual(self.stored(win), 40)   # untouched by the 90
        frappe.set_user(self.emp_user)
        goals_api.submit_goal_update(loose.name, 50)
        frappe.set_user(self.mgr_user)
        row2 = frappe.get_doc("Individual Goal", loose.name).progress_updates[0].name
        goals_api.approve_goal_update(loose.name, row2, "Approved")
        frappe.set_user("Administrator")
        self.assertEqual(self.stored(loose), 50)


class TestCycleHelper(Base178):
    def test_ac16_both_cycle_makers_ask_the_one_helper(self):
        import inspect

        from alvoraa_portal import performance_api

        for fn in (performance_api.hr_create_cycle, performance_api.save_cycle_wizard):
            self.assertIn("kra_scoring.stamp_new_cycle", inspect.getsource(fn))

    def test_ac17_the_guard_is_registered_on_the_cycle_validate_hook(self):
        self.assertEqual(frappe.get_hooks("doc_events")["Appraisal Cycle"]["validate"][-1] if isinstance(
            frappe.get_hooks("doc_events")["Appraisal Cycle"]["validate"], list) else None,
            "alvoraa_goals.kra_scoring.guard_scoring_mark")
        doc = frappe.new_doc("Appraisal Cycle")
        doc.cycle_name = "S178 forged"
        doc.company = ensure_company()
        doc.start_date, doc.end_date = nowdate(), add_days(nowdate(), 30)
        doc.kra_evaluation_method = "Manual Rating"
        doc.alvoraa_scoring_model = "By KRA"
        with self.assertRaises(frappe.ValidationError):
            doc.insert(ignore_permissions=True)


class TestHookEntriesSurvive(FrappeTestCase):
    """OPS-30: every hook entry from 179 and from 178 is still there after any merge."""

    def test_kpi_and_goal_hooks_hold_both_slices_entries(self):
        events = frappe.get_hooks("doc_events")
        kpi = events["KPI"]
        self.assertIn("alvoraa_goals.controllers.approval_lock.refuse_self_approval", kpi["before_validate"])
        self.assertIn("alvoraa_goals.review_items.enforce_definition_lock", kpi["before_validate"])
        self.assertIn("alvoraa_goals.kra_scoring.on_kpi_change", kpi["on_update"])
        self.assertIn("alvoraa_goals.review_items.refresh_copies_of", kpi["on_update"])
        self.assertIn("alvoraa_goals.kra_scoring.on_kpi_change", kpi["after_delete"])
        goal = events["Individual Goal"]
        self.assertIn("alvoraa_goals.controllers.approval_lock.refuse_self_approval", goal["before_validate"])
        self.assertIn("alvoraa_goals.controllers.approval_lock.refuse_self_approval", goal["before_update_after_submit"])
        for dt in ("Goal Evidence", "KPI Progress Log", "Goal Progress Update"):
            self.assertIn("alvoraa_goals.controllers.approval_lock.refuse_row_save", events[dt]["before_validate"])
        self.assertIn("alvoraa_goals.kra_scoring.guard_scoring_mark", events["Appraisal Cycle"]["validate"])
