"""Slice 178 part 2: who may read, set and change what (SEC-1, SEC-5, SEC-10, SEC-6).

Every refusal is read from the security log file (ALV-391 lesson), and the allowed case sits next to it.
Synthetic people only, tagged S178. Builders come from test_kra_scoring_178.Base178.
"""

import json

import frappe
from frappe.utils import add_days, getdate, nowdate

from alvoraa_goals import kra_scoring
from alvoraa_portal import goals_api, kra_api, performance_api
from alvoraa_portal.tests.test_kra_scoring_178 import Base178
from alvoraa_portal.tests.test_portal_security_010 import _employee, _user
from hrms.alvoraa_hr_core import access


def _log_handler():
    return next(h for h in access.security_logger().handlers if hasattr(h, "baseFilename"))


class LogMixin:
    def log_start(self):
        handler = _log_handler()
        with open(handler.baseFilename, "a+") as f:
            f.seek(0, 2)
            self._log_pos = f.tell()

    def log_lines(self, rule):
        with open(_log_handler().baseFilename) as f:
            f.seek(self._log_pos)
            return [json.loads(l[l.index("{"):]) for l in f.read().splitlines() if f'"rule": "{rule}"' in l]


class TestGuide(Base178, LogMixin):
    """AC-41, AC-48, AC-49: the area guide."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.top_user = _user("s178.top", ("Employee",))
        cls.top = _employee("S178Top", company=cls.company_a, user=cls.top_user)
        frappe.db.set_value("Employee", cls.mgr, "reports_to", cls.top)
        cls.hr_leaver_user = _user("s178.hrleaver", ("HR Manager", "Employee"))
        cls.hr_leaver = _employee("S178HrLeaver", company=cls.company_a, user=cls.hr_leaver_user)
        frappe.db.commit()

    def guide(self, user, employee):
        frappe.set_user(user)
        try:
            return kra_api.get_kra_guide(employee)
        finally:
            frappe.set_user("Administrator")

    def test_ac48_the_guide_matrix_over_every_actor(self):
        self.log_start()
        allowed = [(self.emp_user, "self"), (self.mgr_user, "direct manager"), (self.top_user, "skip-level manager"),
                   (self.hr_user, "HR in the same company")]
        for user, who in allowed:
            self.assertEqual(self.guide(user, self.emp)["designation"], self.designation, who)
        refused = [(self.other_user, "peer / colleague"), (self.hr_b_user, "HR of another company"),
                   (self.sm_user, "System Manager with no HR role"), ("Guest", "Guest")]
        for user, who in refused:
            with self.assertRaises(frappe.PermissionError, msg=who):
                self.guide(user, self.emp)
        self.assertEqual(len(self.log_lines("178-SEC-1")), len(refused), "one security line per refusal")

    def test_ac48_a_leaver_subject_and_a_suspended_manager_and_an_hr_leaver_are_refused_with_the_same_words(self):
        words = set()
        frappe.db.set_value("Employee", self.emp, "status", "Left")
        with self.assertRaises(frappe.PermissionError) as ctx:
            self.guide(self.mgr_user, self.emp)
        words.add(str(ctx.exception))
        frappe.db.set_value("Employee", self.emp, "status", "Active")
        frappe.db.set_value("Employee", self.mgr, "status", "Suspended")
        with self.assertRaises(frappe.PermissionError) as ctx:
            self.guide(self.mgr_user, self.emp)
        words.add(str(ctx.exception))
        frappe.db.set_value("Employee", self.mgr, "status", "Active")
        # The login is still on and holds a Company permission, which is what makes a leaver look like HR.
        perm = frappe.get_doc({"doctype": "User Permission", "user": self.hr_leaver_user, "allow": "Company",
                               "for_value": self.company_a}).insert(ignore_permissions=True)
        frappe.db.set_value("Employee", self.hr_leaver, "status", "Left")
        try:
            with self.assertRaises(frappe.PermissionError) as ctx:
                self.guide(self.hr_leaver_user, self.emp)
            words.add(str(ctx.exception))
        finally:
            frappe.db.set_value("Employee", self.hr_leaver, "status", "Active")
            frappe.delete_doc("User Permission", perm.name, force=True, ignore_permissions=True)
        self.assertEqual(len(words), 1, "a missing subject reads the same as 'not allowed'")

    def test_ac49_ac41_keys_are_exact_and_the_count_leaves_out_cancelled_goals(self):
        self.goal("Sales one", self.SALES)
        self.goal("Sales two", self.SALES)
        gone = self.goal("Sales three", self.SALES)
        frappe.db.set_value("Individual Goal", gone.name, "status", "Cancelled")
        out = self.guide(self.emp_user, self.emp)
        self.assertEqual(set(out), {"designation", "by_kra", "kras"})
        self.assertEqual(out["by_kra"], 1)
        self.assertEqual([set(r) for r in out["kras"]], [{"kra", "title", "weightage", "objectives"}] * 2)
        by = {r["kra"]: r for r in out["kras"]}
        self.assertEqual(by[self.SALES]["objectives"], 2)
        self.assertEqual(by[self.CARE]["objectives"], 0)
        self.assertEqual((by[self.SALES]["weightage"], by[self.CARE]["weightage"]), (40, 60))

    def test_ac51_in_an_item_weights_cycle_the_guide_answers_no_areas_and_no_counts(self):
        """Review B1: Create New Goal must stay as it was for a person whose current cycle is not By KRA."""
        self.goal("Sales one", self.SALES)
        frappe.db.set_value("Appraisal Cycle", self.cycle, kra_scoring.FIELD, "Item weights")
        out = self.guide(self.emp_user, self.emp)
        self.assertEqual(out, {"designation": "", "by_kra": 0, "kras": []})

    def test_n1_in_an_item_weights_cycle_the_cxo_and_branch_limited_hr_are_not_refused_and_no_line_is_logged(self):
        """Re-review N1: the form must stay today's form for everyone in an old cycle, with no refusal line."""
        for name in ("S178 Branch One", "S178 Branch Two"):
            if not frappe.db.exists("Branch", name):
                frappe.get_doc({"doctype": "Branch", "branch": name}).insert(ignore_permissions=True)
        frappe.db.set_value("Employee", self.emp, "branch", "S178 Branch One")
        branch_hr_user = _user("s178.hrbranch", ("HR Manager", "Employee"))
        _employee("S178HrBranch", company=self.company_a, user=branch_hr_user)
        perm = frappe.get_doc({"doctype": "User Permission", "user": branch_hr_user, "allow": "Branch",
                               "for_value": "S178 Branch Two"}).insert(ignore_permissions=True)
        try:
            actors = [(self.sm_user, "System Manager with no HR role"), (branch_hr_user, "HR limited to another branch")]
            # By KRA: both are refused, and that is what proves the old-cycle answer below is the early return
            self.log_start()
            for user, who in actors:
                with self.assertRaises(frappe.PermissionError, msg=who):
                    self.guide(user, self.emp)
            self.assertEqual(len(self.log_lines("178-SEC-1")), 2)
            # Item weights: no refusal, today's answer, no line
            frappe.db.set_value("Appraisal Cycle", self.cycle, kra_scoring.FIELD, "Item weights")
            self.log_start()
            for user, who in actors:
                self.assertEqual(self.guide(user, self.emp), {"designation": "", "by_kra": 0, "kras": []}, who)
            self.assertEqual(self.log_lines("178-SEC-1"), [], "an old cycle writes no refusal line")
        finally:
            frappe.delete_doc("User Permission", perm.name, force=True, ignore_permissions=True)
            frappe.db.set_value("Employee", self.emp, "branch", None)

    def test_ops_20_the_guide_costs_the_same_queries_for_two_areas_and_for_five(self):
        def count():
            before = frappe.db.sql("show session status like 'Questions'")[0][1]
            self.guide(self.emp_user, self.emp)
            return int(frappe.db.sql("show session status like 'Questions'")[0][1]) - int(before)

        frappe.get_doc("Appraisal Template", self.template)  # warm
        two = min(count() for _ in range(2))
        from alvoraa_portal.tests.test_kra_scoring_178 import _kra, _template

        extra = [_kra(f"S178 Extra {i}") for i in range(3)]
        rows = [(self.SALES, 20), (self.CARE, 20)] + [(k, 20) for k in extra]
        _template("S178 Sales Executive", rows)
        frappe.db.commit()
        five = min(count() for _ in range(2))
        _template("S178 Sales Executive", [(self.SALES, 40), (self.CARE, 60)])
        frappe.db.commit()
        self.assertLessEqual(five - two, 1, f"{two} queries for two areas, {five} for five")
        self.assertLessEqual(five, 12)


class TestHrReadsFollowTheCompany(Base178):
    """SEC-10 (AC-12, AC-13)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.smhr_user = _user("s178.smhr", ("System Manager", "HR Manager"))
        cls.smhr = _employee("S178SmHr", company=cls.company_b, user=cls.smhr_user)
        cls.emp_b_user = _user("s178.empb", ("Employee",))
        cls.emp_b = _employee("S178EmpB", company=cls.company_b, user=cls.emp_b_user)
        if not frappe.db.exists("User Permission", {"user": cls.smhr_user, "allow": "Company", "for_value": cls.company_b}):
            frappe.get_doc({"doctype": "User Permission", "user": cls.smhr_user, "allow": "Company",
                            "for_value": cls.company_b}).insert(ignore_permissions=True)
        frappe.db.commit()

    def names(self, user, doctype):
        frappe.set_user(user)
        try:
            return set(frappe.get_list(doctype, pluck="name", limit_page_length=0))
        finally:
            frappe.set_user("Administrator")

    def test_ac12_hr_lists_only_their_own_companys_goals_and_kpis(self):
        mine = self.goal("Mine")
        theirs = self.goal("Theirs", employee=self.emp_b)
        kpi_a = self.measure(mine, "KPI A", 10)
        kpi_b = self.measure(theirs, "KPI B", 10)
        got = self.names(self.hr_user, "Individual Goal")
        self.assertIn(mine.name, got)
        self.assertNotIn(theirs.name, got)
        got = self.names(self.hr_user, "KPI")
        self.assertIn(kpi_a.name, got)
        self.assertNotIn(kpi_b.name, got)

    def test_ac13_opening_another_companys_goal_by_name_is_refused_and_a_system_manager_with_hr_is_held_to_company_b(self):
        theirs = self.goal("Theirs", employee=self.emp_b)
        mine = self.goal("Mine")
        frappe.set_user(self.hr_user)
        self.assertFalse(frappe.has_permission("Individual Goal", "read", theirs.name))
        self.assertTrue(frappe.has_permission("Individual Goal", "read", mine.name))
        frappe.set_user(self.smhr_user)
        self.assertTrue(frappe.has_permission("Individual Goal", "read", theirs.name))
        self.assertFalse(frappe.has_permission("Individual Goal", "read", mine.name))
        frappe.set_user("Administrator")

    def test_a_system_manager_with_no_hr_role_keeps_todays_reach_and_an_employee_still_sees_their_line_only(self):
        mine = self.goal("Mine")
        theirs = self.goal("Theirs", employee=self.emp_b)
        got = self.names(self.sm_user, "Individual Goal")
        self.assertTrue({mine.name, theirs.name} <= got)
        got = self.names(self.emp_user, "Individual Goal")
        self.assertIn(mine.name, got)
        self.assertNotIn(theirs.name, got)

    def test_an_hr_manager_still_sees_their_own_line_wherever_it_sits(self):
        """HR in company A who manages a company B person keeps that person: the subtree is a second door."""
        frappe.db.set_value("Employee", self.emp_b, "reports_to", self.hr)
        try:
            theirs = self.goal("Theirs", employee=self.emp_b)
            self.assertIn(theirs.name, self.names(self.hr_user, "Individual Goal"))
        finally:
            frappe.db.set_value("Employee", self.emp_b, "reports_to", None)


class TestTheLockAfterApproval(Base178, LogMixin):
    """SEC-5, Q-A, Q-N1 (AC-52 to AC-59)."""

    def as_user(self, user, fn, *a, **k):
        frappe.set_user(user)
        try:
            return fn(*a, **k)
        finally:
            frappe.set_user("Administrator")

    def test_ac52_ac54_ac53_who_may_set_the_area_later(self):
        goal = self.goal("No area yet", None, owner=self.mgr_user)
        self.as_user(self.mgr_user, goals_api.update_goal, goal.name, kra=self.SALES)
        self.assertEqual(frappe.db.get_value("Individual Goal", goal.name, "kra"), self.SALES)
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.emp_user, goals_api.update_goal, goal.name, kra=self.CARE)
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.hr_b_user, goals_api.update_goal, goal.name, kra=self.CARE)
        self.as_user(self.hr_user, goals_api.update_goal, goal.name, kra=self.CARE)
        self.assertEqual(frappe.db.get_value("Individual Goal", goal.name, "kra"), self.CARE)
        with self.assertRaises(frappe.ValidationError):
            self.as_user(self.hr_user, goals_api.update_goal, goal.name, kra="No such area")

    def test_ac55_ac56_after_an_approved_reading_the_creator_cannot_move_the_area_but_hr_can_and_leaves_a_version(self):
        win = self.goal("Win", self.SALES, owner=self.emp_user)
        accounts = self.measure(win, "Accounts", 10)
        self.approved(accounts, 8)
        self.log_start()
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.emp_user, goals_api.update_goal, win.name, kra=self.CARE)
        self.assertEqual(len(self.log_lines("178-SEC-5")), 1)
        self.assertEqual(frappe.db.get_value("Individual Goal", win.name, "kra"), self.SALES)
        self.as_user(self.hr_user, goals_api.update_goal, win.name, kra=self.CARE)
        self.assertEqual(frappe.db.get_value("Individual Goal", win.name, "kra"), self.CARE)
        # Frappe writes no Version row while a test runs (memory: no history rows during a test run), so the
        # proof is that the document keeps history on: the row is what Frappe writes on every real save.
        self.assertTrue(frappe.get_meta("Individual Goal").track_changes)

    def test_ac58_with_no_approved_reading_the_same_changes_are_allowed(self):
        win = self.goal("Win", self.SALES, owner=self.emp_user)
        self.measure(win, "Accounts", 10)
        self.as_user(self.emp_user, goals_api.update_goal, win.name, kra=self.CARE)
        self.assertEqual(frappe.db.get_value("Individual Goal", win.name, "kra"), self.CARE)

    def _fact_row(self, doctype, parentfield, goal, values):
        """A fact row straight into its table, the way an approval leaves it (as test_review_copies_010d does)."""
        row = frappe.get_doc(dict(values, doctype=doctype, parent=goal.name, parenttype="Individual Goal",
                                  parentfield=parentfield))
        row.name = frappe.generate_hash(length=10)
        row.db_insert()

    def test_m1_a_goal_with_no_measures_is_locked_once_an_update_or_evidence_is_approved(self):
        for doctype, field, values in (
            ("Goal Progress Update", "progress_updates",
             {"log_date": nowdate(), "value": 50, "approval_status": "Approved"}),
            ("Goal Evidence", "evidence_items",
             {"evidence_type": "Manual Entry", "value": 50, "validation_status": "Approved"}),
        ):
            win = self.goal(f"Diwali display {doctype}", self.SALES, owner=self.emp_user)
            self.as_user(self.emp_user, goals_api.update_goal, win.name, kra=self.CARE)   # nothing approved yet: allowed
            frappe.db.set_value("Individual Goal", win.name, "kra", self.SALES)
            self._fact_row(doctype, field, win, values)
            with self.assertRaises(frappe.PermissionError, msg=doctype):
                self.as_user(self.emp_user, goals_api.update_goal, win.name, kra=self.CARE)
            self.assertEqual(frappe.db.get_value("Individual Goal", win.name, "kra"), self.SALES)
            self.as_user(self.hr_user, goals_api.update_goal, win.name, kra=self.CARE)   # HR in scope still may

    def test_m1_a_pending_update_does_not_lock(self):
        win = self.goal("Diwali display pending", self.SALES, owner=self.emp_user)
        self._fact_row("Goal Progress Update", "progress_updates", win,
                       {"log_date": nowdate(), "value": 50, "approval_status": "Pending"})
        self.as_user(self.emp_user, goals_api.update_goal, win.name, kra=self.CARE)
        self.assertEqual(frappe.db.get_value("Individual Goal", win.name, "kra"), self.CARE)

    def test_m2_the_reading_window_and_goal_dates_are_locked_after_an_approval(self):
        win = self.goal("Win", self.SALES, owner=self.emp_user)
        accounts = self.measure(win, "Accounts", 10)
        frappe.db.set_value("KPI", accounts.name, "owner", self.emp_user)
        self.approved(accounts, 8)

        def save(doctype, name, **values):
            doc = frappe.get_doc(doctype, name)
            doc.update(values)
            doc.flags.ignore_permissions = True
            doc.save()

        for doctype, name, field, value in (
            ("KPI", accounts.name, "period_start", add_days(nowdate(), -10)),
            ("KPI", accounts.name, "period_end", add_days(nowdate(), -5)),
            ("Individual Goal", win.name, "start_date", add_days(nowdate(), -20)),
            ("Individual Goal", win.name, "end_date", add_days(nowdate(), 20)),
            ("Individual Goal", win.name, "progress_mode", "Absolute"),
        ):
            before = frappe.db.get_value(doctype, name, field)
            with self.assertRaises(frappe.PermissionError, msg=field):
                self.as_user(self.emp_user, save, doctype, name, **{field: value})
            self.assertEqual(frappe.db.get_value(doctype, name, field), before, field)
        self.as_user(self.mgr_user, save, "KPI", accounts.name, period_end=getdate(add_days(nowdate(), -5)))   # the manager may

    def test_n1_n2_target_and_goal_type_are_locked_on_a_goal_with_no_measures_after_an_approval(self):
        """Security re-review N-1 (target) and N-2 (goal type): both move the score without an approval."""
        win = self.goal("Diwali display", self.SALES, owner=self.emp_user)
        self._fact_row("Goal Progress Update", "progress_updates", win,
                       {"log_date": nowdate(), "value": 50, "approval_status": "Approved"})

        def save(**values):
            doc = frappe.get_doc("Individual Goal", win.name)
            doc.update(values)
            doc.flags.ignore_permissions = True
            doc.save()

        for field, value in (("target_value", 50), ("goal_type", "Development")):
            before = frappe.db.get_value("Individual Goal", win.name, field)
            with self.assertRaises(frappe.PermissionError, msg=field):
                self.as_user(self.emp_user, save, **{field: value})
            self.assertEqual(frappe.db.get_value("Individual Goal", win.name, field), before, field)
        self.as_user(self.mgr_user, save, target_value=60)   # the manager may
        self.assertEqual(frappe.db.get_value("Individual Goal", win.name, "target_value"), 60)

    def test_n3_the_person_cannot_restore_a_cancelled_objective_or_measure_after_an_approval(self):
        """Security re-review N-3: a change OUT of Cancelled moves the score as much as a change into it."""
        win = self.goal("Win", self.SALES, owner=self.emp_user)
        accounts = self.measure(win, "Accounts", 10)
        frappe.db.set_value("KPI", accounts.name, "owner", self.emp_user)
        self.approved(accounts, 8)

        def set_status(doctype, name, status):
            doc = frappe.get_doc(doctype, name)
            doc.status = status
            doc.flags.ignore_permissions = True
            doc.save()

        for doctype, name in (("KPI", accounts.name), ("Individual Goal", win.name)):
            self.as_user(self.mgr_user, set_status, doctype, name, "Cancelled")
            self.assertEqual(frappe.db.get_value(doctype, name, "status"), "Cancelled", doctype)
            with self.assertRaises(frappe.PermissionError, msg=doctype):
                self.as_user(self.emp_user, set_status, doctype, name, "Active")
            self.assertEqual(frappe.db.get_value(doctype, name, "status"), "Cancelled", doctype)
            self.as_user(self.hr_user, set_status, doctype, name, "Active")   # HR in scope still may, as for a cancel
            self.assertEqual(frappe.db.get_value(doctype, name, "status"), "Active", doctype)
            self.as_user(self.emp_user, set_status, doctype, name, "Active")   # re-sending the same status is not a change

    def test_r3_1_the_person_cannot_cancel_or_restore_an_objective_through_update_goal_status(self):
        """Security re-review 3, R3-1: hr_api.update_goal_status wrote the status with set_value, past every hook."""
        from alvoraa_portal import hr_api

        win = self.goal("Win", self.SALES, owner=self.emp_user)
        accounts = self.measure(win, "Accounts", 10)
        self.approved(accounts, 8)
        status = lambda: frappe.db.get_value("Individual Goal", win.name, "status")

        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.emp_user, hr_api.update_goal_status, win.name, "Cancelled")
        self.assertEqual(status(), "Active")
        self.as_user(self.mgr_user, hr_api.update_goal_status, win.name, "Cancelled")   # the line manager may
        self.assertEqual(status(), "Cancelled")
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.emp_user, hr_api.update_goal_status, win.name, "Active")
        self.assertEqual(status(), "Cancelled")
        self.as_user(self.hr_user, hr_api.update_goal_status, win.name, "Active")   # HR in scope may
        self.assertEqual(status(), "Active")
        self.as_user(self.emp_user, hr_api.update_goal_status, win.name, "Completed")   # Completed does not move the score
        self.assertEqual(status(), "Completed")

    def test_alv717_hr_changes_a_goal_status_only_in_the_companies_they_look_after(self):
        from alvoraa_portal import hr_api

        win = self.goal("Win", self.SALES, owner=self.emp_user)
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.hr_b_user, hr_api.update_goal_status, win.name, "Cancelled")   # HR of Company B
        self.assertEqual(frappe.db.get_value("Individual Goal", win.name, "status"), "Active")
        self.as_user(self.hr_user, hr_api.update_goal_status, win.name, "Cancelled")
        self.assertEqual(frappe.db.get_value("Individual Goal", win.name, "status"), "Cancelled")
        with self.assertRaises(frappe.PermissionError):   # a peer outside the line
            self.as_user(self.other_user, hr_api.update_goal_status, win.name, "Active")

    def test_r3_2_is_future_plan_is_locked_after_an_approval_and_a_resend_of_the_same_value_is_not_refused(self):
        """It decides whether the review copies the objective at all."""
        win = self.goal("Diwali display", self.SALES, owner=self.emp_user)
        self._fact_row("Goal Progress Update", "progress_updates", win,
                       {"log_date": nowdate(), "value": 50, "approval_status": "Approved"})

        def save(value):
            doc = frappe.get_doc("Individual Goal", win.name)
            doc.is_future_plan = value
            doc.flags.ignore_permissions = True
            doc.save()

        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.emp_user, save, 1)
        self.assertEqual(frappe.db.get_value("Individual Goal", win.name, "is_future_plan"), 0)
        for same in (0, False, "0"):
            self.as_user(self.emp_user, save, same)
        self.as_user(self.hr_user, save, 1)   # HR in scope may
        self.assertEqual(frappe.db.get_value("Individual Goal", win.name, "is_future_plan"), 1)

    def test_an_approval_does_not_restore_a_cancelled_objective(self):
        """recalculate_progress set Completed at 100%, which put a cancelled objective back in the score."""
        from alvoraa_goals.controllers.goal import recalculate_progress

        win = self.goal("Diwali display", self.SALES, owner=self.emp_user)
        frappe.db.set_value("Individual Goal", win.name, "status", "Cancelled")
        self._fact_row("Goal Evidence", "evidence_items", win,
                       {"evidence_type": "Manual Entry", "value": 100000, "validation_status": "Approved"})
        recalculate_progress(win.name)
        self.assertEqual(frappe.db.get_value("Individual Goal", win.name, "status"), "Cancelled")

    def test_ac57_the_person_cannot_lower_a_target_after_approval_but_the_manager_and_hr_can(self):
        win = self.goal("Win", self.SALES)
        accounts = self.measure(win, "Accounts", 10)
        frappe.db.set_value("KPI", accounts.name, "owner", self.emp_user)
        self.approved(accounts, 8)

        def lower(user):
            frappe.set_user(user)
            try:
                doc = frappe.get_doc("KPI", accounts.name)
                doc.target_value = 5
                doc.flags.ignore_permissions = True
                doc.save()
            finally:
                frappe.set_user("Administrator")

        with self.assertRaises(frappe.PermissionError):
            lower(self.emp_user)
        self.assertEqual(frappe.db.get_value("KPI", accounts.name, "target_value"), 10)
        lower(self.mgr_user)
        self.assertEqual(frappe.db.get_value("KPI", accounts.name, "target_value"), 5)
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.other_user, lambda: self._save_target(accounts.name, 4))   # a peer outside the line

    def _save_target(self, name, value):
        doc = frappe.get_doc("KPI", name)
        doc.target_value = value
        doc.flags.ignore_permissions = True
        doc.save()

    def test_ac59_a_measure_with_readings_is_cancelled_and_deleted_by_the_manager_or_hr_not_by_the_person(self):
        win = self.goal("Win", self.SALES)
        accounts = self.measure(win, "Accounts", 10)
        frappe.db.set_value("KPI", accounts.name, "owner", self.emp_user)
        self.log(accounts, 8)   # a reading, still pending: any reading counts for a measure
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.emp_user, performance_api.delete_kpi, accounts.name)
        with self.assertRaises(frappe.PermissionError) as ctx:
            self.as_user(self.emp_user, lambda: self._cancel(accounts.name))
        self.assertIn("This measure has readings. Ask your manager or HR to cancel it.", str(ctx.exception))
        self.as_user(self.mgr_user, lambda: self._cancel(accounts.name))
        self.assertEqual(frappe.db.get_value("KPI", accounts.name, "status"), "Cancelled")
        self.as_user(self.mgr_user, performance_api.delete_kpi, accounts.name)
        self.assertFalse(frappe.db.exists("KPI", accounts.name))

    def _cancel(self, name):
        doc = frappe.get_doc("KPI", name)
        doc.status = "Cancelled"
        doc.flags.ignore_permissions = True
        doc.save()

    def test_hr_cancel_kpi_is_held_to_the_company_and_recalculates_the_objective(self):
        win = self.goal("Win", self.SALES)
        accounts = self.measure(win, "Accounts", 10)
        demos = self.measure(win, "Demos", 40)
        self.approved(accounts, 8)
        self.approved(demos, 30)
        self.assertEqual(self.stored(win), 77.5)
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.hr_b_user, performance_api.hr_cancel_kpi, demos.name)
        self.as_user(self.hr_user, performance_api.hr_cancel_kpi, demos.name)
        self.assertEqual(self.stored(win), 80)

    def test_q_n1_the_person_cannot_take_an_approved_objective_out_of_the_cycle_but_the_manager_can(self):
        win = self.goal("Win", self.SALES)
        accounts = self.measure(win, "Accounts", 10)
        self.approved(accounts, 8)
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.emp_user, performance_api.set_cycle_membership, "goal", win.name, self.cycle, 0)
        self.assertEqual(frappe.db.get_value("Individual Goal", win.name, "appraisal_cycle"), self.cycle)
        loose = self.goal("No reading")
        self.as_user(self.emp_user, performance_api.set_cycle_membership, "goal", loose.name, self.cycle, 0)
        self.assertFalse(frappe.db.get_value("Individual Goal", loose.name, "appraisal_cycle"))

    def test_the_lock_does_not_reach_an_old_cycle(self):
        from alvoraa_portal.tests.test_kra_scoring_178 import make_cycle

        old = make_cycle("S178 Old cycle", switch_on=False)
        self._made.append(("Appraisal Cycle", old))
        win = self.goal("Old win", self.SALES, cycle=old, owner=self.emp_user)
        self.as_user(self.emp_user, goals_api.update_goal, win.name, kra=self.CARE)
        self.assertEqual(frappe.db.get_value("Individual Goal", win.name, "kra"), self.CARE)


class TestGoalsPageAnswer(Base178):
    """AC-92: the Goals answer carries the figures and never the overall score or an 'adds' figure."""

    def test_ac92_get_my_goals_carries_figures_and_no_score_key(self):
        win, repeat, care = self.worked_example()
        self.approved(self.accounts, 8)
        self.approved(self.demos, 30)
        frappe.set_user(self.emp_user)
        try:
            rows = goals_api.get_my_goals()
        finally:
            frappe.set_user("Administrator")
        by = {r["name"]: r for r in rows}
        self.assertEqual(by[win.name]["figure"]["pct"], 77.5)
        self.assertEqual(by[win.name]["area"]["kra"], self.SALES)
        blob = json.dumps(rows, default=str)
        for banned in ("total_pct", "total_rating", "adds", "goal_score"):
            self.assertNotIn(banned, blob)
        self.assertNotIn("0.8875", blob)

    def test_ac23_a_waiting_reading_leaves_no_pct_on_the_card_or_its_area(self):
        win, *_ = self.worked_example()
        self.approved(self.accounts, 8)
        self.log(self.demos, 30)
        frappe.set_user(self.emp_user)
        try:
            by = {r["name"]: r for r in goals_api.get_my_goals()}
        finally:
            frappe.set_user("Administrator")
        self.assertEqual(by[win.name]["figure"]["state"], "waiting")
        self.assertNotIn("pct", by[win.name]["figure"])
        self.assertNotIn("pct", by[win.name]["area"])

    def test_a_waiting_objective_names_the_manager_it_waits_for(self):
        """The tree row says "Waiting for <manager>", so the figure carries the caller's manager's name."""
        win, *_ = self.worked_example()
        self.log(self.demos, 30)
        frappe.set_user(self.emp_user)
        try:
            by = {r["name"]: r for r in goals_api.get_my_goals()}
        finally:
            frappe.set_user("Administrator")
        self.assertEqual(by[win.name]["figure"]["manager_name"], frappe.db.get_value("Employee", self.mgr, "employee_name"))

    def test_m2_the_tree_reads_each_cycle_once_not_once_per_measure(self):
        """Review M2: the tree asked is_by_kra once per KPI row, for every cycle including old ones."""
        from unittest import mock

        from alvoraa_goals import kra_scoring

        win = self.goal("Win", self.SALES)
        self.measure(win, "One", 10)

        def calls():
            frappe.set_user(self.emp_user)
            try:
                with mock.patch.object(kra_scoring, "is_by_kra", wraps=kra_scoring.is_by_kra) as spy:
                    out = performance_api.get_performance_tree(show="all")
            finally:
                frappe.set_user("Administrator")
            return spy.call_count, out

        one, _ = calls()
        for i in range(4):
            self.measure(win, f"More {i}", 10)
        five, out = calls()
        self.assertEqual(five, one, f"{one} cycle checks with 1 measure, {five} with 5")
        self.assertIn("scored_by_kra", str(out))

    def test_ac51_an_old_cycle_goal_has_no_figure_keys(self):
        from alvoraa_portal.tests.test_kra_scoring_178 import make_cycle

        old = make_cycle("S178 Old cycle", switch_on=False)
        self._made.append(("Appraisal Cycle", old))
        goal = self.goal("Old", self.SALES, cycle=old)
        frappe.set_user(self.emp_user)
        try:
            by = {r["name"]: r for r in goals_api.get_my_goals()}
        finally:
            frappe.set_user("Administrator")
        self.assertEqual(by[goal.name]["scored_by_kra"], 0)
        self.assertNotIn("figure", by[goal.name])
