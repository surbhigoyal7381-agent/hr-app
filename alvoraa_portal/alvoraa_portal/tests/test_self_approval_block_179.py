"""Slice 179 (ALV-692): nobody approves their own reading or sets their own score.

Every test is named for the rule it keeps closed, so a bad merge that drops the guard fails here.
The refusal is always tested, and so is the allowed case next to it (a guard that refuses everything
passes a refusal-only test). Synthetic people only, tagged S179.

Two kinds of test:
  * in-process: the hook and the approve/log endpoints called as the right user;
  * over HTTP (TestForgedRequests): the request goes through Frappe's WSGI application as an
    employee with a real API key, because an in-process call skips the request layer.
"""

import json

from werkzeug.test import Client

import frappe
from frappe.app import application
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate

from alvoraa_goals.tests.utils import ensure_company
from alvoraa_portal.tests.test_portal_security_010 import _employee, _goal, _kpi, _second_company, _user

TAG = "S179"


def _mk_kpi(employee, suffix, approved=0):
    """A KPI with one Pending reading, and `approved` Approved readings of value 8 (written the server's way)."""
    doc = frappe.get_doc({"doctype": "KPI", "kpi_name": f"{TAG} KPI {suffix}", "employee": employee, "target_value": 10})
    doc.append("progress_log", {"log_date": nowdate(), "value": 8, "approval_status": "Pending"})
    for _ in range(approved):
        doc.append("progress_log", {"log_date": nowdate(), "value": 8, "approval_status": "Approved",
                                    "approved_by": "Administrator", "approved_on": "2026-01-01 10:00:00"})
    doc.flags.alvoraa_approval_write = True if approved else False
    doc.insert(ignore_permissions=True)
    return doc


class Base(FrappeTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from alvoraa_portal import module_access

        module_access.release_permissions()
        cls.company_b = _second_company()
        cls.company_a = ensure_company()
        cls.mgr_user = _user("s179.mgr", ("Employee",))
        cls.emp_user = _user("s179.emp", ("Employee",))
        cls.hr_user = _user("s179.hr", ("HR Manager", "Employee"))
        cls.hr_b_user = _user("s179.hrb", ("HR Manager", "Employee"))
        cls.sm_user = _user("s179.sm", ("System Manager",))
        cls.sm_hr_user = _user("s179.smhr", ("System Manager", "HR Manager"))
        cls.mgr = _employee("S179Mgr", company=cls.company_a, user=cls.mgr_user)
        cls.emp = _employee("S179Emp", company=cls.company_a, reports_to=cls.mgr, user=cls.emp_user)
        cls.hr = _employee("S179Hr", company=cls.company_a, user=cls.hr_user)
        cls.hr_b = _employee("S179HrB", company=cls.company_b, user=cls.hr_b_user)
        cls.sm = _employee("S179Sm", company=cls.company_a, user=cls.sm_user)
        cls.sm_hr = _employee("S179SmHr", company=cls.company_a, user=cls.sm_hr_user)
        frappe.db.commit()

    def setUp(self):
        frappe.set_user("Administrator")
        self._made = []

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.db.rollback()
        for dt, name in reversed(self._made):
            if frappe.db.exists(dt, name):
                frappe.delete_doc(dt, name, force=True, ignore_permissions=True)
        frappe.db.set_value("Employee", self.mgr, "status", "Active")
        frappe.db.commit()

    def kpi(self, suffix, approved=0):
        doc = _mk_kpi(self.emp, suffix, approved)
        # The employee made it, so Desk and REST let them write it: only the lock stops them.
        frappe.db.set_value("KPI", doc.name, "owner", self.emp_user)
        self._made.append(("KPI", doc.name))
        frappe.db.commit()
        return doc

    def goal(self, suffix):
        doc = _goal(self.emp, suffix)
        frappe.db.set_value("Individual Goal", doc.name, "owner", self.emp_user)
        self._made.append(("Individual Goal", doc.name))
        frappe.db.commit()
        return doc

    def stored(self, dt, name, field):
        return frappe.db.get_value(dt, name, field)


class TestTheLock(Base):
    """ALV-692 A1/A2: the hook, called as each user, with no flag."""

    def _save_as(self, user, doc):
        frappe.set_user(user)
        doc.flags.ignore_permissions = True  # the portal writers do this: the hook must still stop it
        doc.save()

    def test_alv692_employee_cannot_approve_own_reading(self):
        kpi = self.kpi("a1")
        row = kpi.progress_log[0]
        kpi = frappe.get_doc("KPI", kpi.name)
        kpi.progress_log[0].approval_status = "Approved"
        kpi.progress_log[0].approved_by = self.emp_user
        with self.assertRaises(frappe.PermissionError):
            self._save_as(self.emp_user, kpi)
        frappe.set_user("Administrator")
        self.assertEqual(self.stored("KPI Progress Log", row.name, "approval_status"), "Pending")

    def test_alv692_employee_cannot_set_own_kpi_number(self):
        kpi = frappe.get_doc("KPI", self.kpi("a2").name)
        kpi.actual_value = 10
        with self.assertRaises(frappe.PermissionError):
            self._save_as(self.emp_user, kpi)

    def test_alv692_a_new_kpi_cannot_arrive_scored_or_approved(self):
        for change in ({"actual_value": 9}, {"approved_row": 1}):
            doc = frappe.get_doc({"doctype": "KPI", "kpi_name": f"{TAG} new", "employee": self.emp, "target_value": 10,
                                  "actual_value": change.get("actual_value", 0)})
            if change.get("approved_row"):
                doc.append("progress_log", {"log_date": nowdate(), "value": 8, "approval_status": "Approved"})
            with self.assertRaises(frappe.PermissionError):
                doc.insert(ignore_permissions=True)

    def test_alv692_an_approved_reading_cannot_change_its_value_date_or_leave(self):
        kpi = self.kpi("a3", approved=1)
        approved = [r for r in kpi.progress_log if r.approval_status == "Approved"][0]
        for edit in ("value", "log_date", "remove"):
            doc = frappe.get_doc("KPI", kpi.name)
            row = [r for r in doc.progress_log if r.name == approved.name][0]
            if edit == "value":
                row.value = 10
            elif edit == "log_date":
                row.log_date = add_days(nowdate(), -1)
            else:
                doc.remove(row)
            with self.assertRaises(frappe.PermissionError, msg=edit):
                self._save_as(self.emp_user, doc)

    def test_alv692_a_pending_reading_value_and_date_are_frozen_but_a_new_reading_can_be_added(self):
        """F2: the number a manager approves must be the number they saw."""
        kpi = self.kpi("a4")
        for edit in ("value", "log_date"):
            doc = frappe.get_doc("KPI", kpi.name)
            if edit == "value":
                doc.progress_log[0].value = 7
            else:
                doc.progress_log[0].log_date = add_days(nowdate(), -1)
            with self.assertRaises(frappe.PermissionError, msg=edit):
                self._save_as(self.emp_user, doc)
            frappe.set_user("Administrator")
        doc = frappe.get_doc("KPI", kpi.name)
        doc.append("progress_log", {"log_date": nowdate(), "value": 2, "approval_status": "Pending"})
        self._save_as(self.emp_user, doc)
        frappe.set_user("Administrator")
        self.assertEqual(sorted(frappe.get_all("KPI Progress Log", {"parent": kpi.name}, pluck="value")), [2, 8])

    def test_alv692_a_pending_evidence_value_is_frozen_too(self):
        goal = self.goal("a4e")
        doc = frappe.get_doc("Individual Goal", goal.name)
        doc.evidence_items[0].value = 5000
        with self.assertRaises(frappe.PermissionError):
            self._save_as(self.emp_user, doc)

    def test_alv692_the_refusal_says_something_true_about_correcting(self):
        kpi = frappe.get_doc("KPI", self.kpi("a4m").name)
        kpi.actual_value = 3
        with self.assertRaises(frappe.PermissionError) as ctx:
            self._save_as(self.emp_user, kpi)
        text = str(ctx.exception)
        self.assertIn("tell HR", text)
        self.assertIn("ask your manager to reject it", text)
        self.assertNotIn("reject it from the approvals list", text)

    def test_alv692_goal_progress_and_goal_rows_are_locked_draft_goal(self):
        goal = self.goal("g1")
        for field, value in (("progress_pct", 100), ("actual_progress", 999)):
            doc = frappe.get_doc("Individual Goal", goal.name)
            doc.set(field, value)
            with self.assertRaises(frappe.PermissionError, msg=field):
                self._save_as(self.emp_user, doc)
        doc = frappe.get_doc("Individual Goal", goal.name)
        doc.progress_updates[0].approval_status = "Approved"
        with self.assertRaises(frappe.PermissionError):
            self._save_as(self.emp_user, doc)
        doc = frappe.get_doc("Individual Goal", goal.name)
        doc.evidence_items[0].validation_status = "Approved"
        doc.evidence_items[0].approved_by = self.emp_user
        with self.assertRaises(frappe.PermissionError):
            self._save_as(self.emp_user, doc)

    def test_alv692_goal_is_locked_when_submitted_too(self):
        goal = self.goal("g2")
        frappe.db.set_value("Individual Goal", goal.name, "docstatus", 1)
        frappe.db.commit()
        doc = frappe.get_doc("Individual Goal", goal.name)
        doc.progress_pct = 100
        doc.progress_updates[0].approval_status = "Approved"
        try:
            with self.assertRaises(frappe.PermissionError):
                self._save_as(self.emp_user, doc)
        finally:
            frappe.set_user("Administrator")
            frappe.db.set_value("Individual Goal", goal.name, "docstatus", 0)  # so tearDown may delete it
            frappe.db.commit()

    def test_alv692_the_server_flag_lets_the_server_write(self):
        kpi = frappe.get_doc("KPI", self.kpi("a5").name)
        kpi.progress_log[0].approval_status = "Approved"
        kpi.actual_value = 8
        kpi.flags.alvoraa_approval_write = True
        kpi.flags.ignore_permissions = True
        kpi.save()
        self.assertEqual(self.stored("KPI", kpi.name, "actual_value"), 8)

    def test_alv692_the_refusal_log_line_carries_no_name_or_value(self):
        from hrms.alvoraa_hr_core import access

        seen = []
        orig = access.log_refusal
        access.log_refusal = lambda *a, **k: seen.append((a, k))
        try:
            kpi = frappe.get_doc("KPI", self.kpi("a6").name)
            kpi.actual_value = 4321
            with self.assertRaises(frappe.PermissionError):
                self._save_as(self.emp_user, kpi)
        finally:
            access.log_refusal = orig
        text = json.dumps(seen, default=str)
        self.assertIn("SEC-3", text)
        self.assertNotIn("4321", text)
        self.assertNotIn("S179Emp", text)

    def test_alv692_pin_the_guard_is_wired_into_the_hooks(self):
        """If a merge drops a hook line, this fails (OPS-2)."""
        from alvoraa_goals import hooks

        want = "alvoraa_goals.controllers.approval_lock.refuse_self_approval"
        def listed(doctype, event):
            v = hooks.doc_events[doctype][event]
            return want in (v if isinstance(v, list) else [v])
        self.assertTrue(listed("KPI", "before_validate"))
        self.assertTrue(listed("Individual Goal", "before_validate"))
        self.assertTrue(listed("Individual Goal", "before_update_after_submit"))


class TestApproversAndWriters(Base):
    """The approve path still works, for the right people only; the other server writers still work."""

    def test_alv692_manager_approves_and_the_live_number_moves(self):
        from alvoraa_portal import performance_api

        kpi = self.kpi("p1")
        frappe.set_user(self.mgr_user)
        performance_api.approve_kpi_update(kpi.name, kpi.progress_log[0].name, "Approved")
        frappe.set_user("Administrator")
        self.assertEqual(self.stored("KPI", kpi.name, "actual_value"), 8)
        self.assertEqual(self.stored("KPI Progress Log", kpi.progress_log[0].name, "approval_status"), "Approved")

    def test_alv692_in_scope_hr_approves(self):
        from alvoraa_portal import performance_api

        kpi = self.kpi("p2")
        frappe.set_user(self.hr_user)
        performance_api.approve_kpi_update(kpi.name, kpi.progress_log[0].name, "Approved")
        frappe.set_user("Administrator")
        self.assertEqual(self.stored("KPI", kpi.name, "actual_value"), 8)

    def test_alv692_the_wrong_people_cannot_approve(self):
        from alvoraa_portal import performance_api

        kpi = self.kpi("p3")
        row = kpi.progress_log[0].name
        for who in (self.emp_user, self.hr_b_user, self.sm_user, self.sm_hr_user):
            frappe.set_user(who)
            with self.assertRaises(frappe.PermissionError, msg=who):
                performance_api.approve_kpi_update(kpi.name, row, "Approved")
        frappe.set_user("Administrator")
        self.assertEqual(self.stored("KPI Progress Log", row, "approval_status"), "Pending")

    def test_alv692_a_suspended_manager_cannot_approve(self):
        from alvoraa_portal import performance_api

        kpi = self.kpi("p4")
        frappe.db.set_value("Employee", self.mgr, "status", "Inactive")
        frappe.db.commit()
        frappe.set_user(self.mgr_user)
        with self.assertRaises(frappe.PermissionError):
            performance_api.approve_kpi_update(kpi.name, kpi.progress_log[0].name, "Approved")

    def test_alv692_hr_who_has_left_cannot_approve(self):
        from alvoraa_portal import performance_api

        kpi = self.kpi("p5")
        frappe.db.set_value("Employee", self.hr, "status", "Left")
        frappe.db.commit()
        try:
            frappe.set_user(self.hr_user)
            with self.assertRaises(frappe.PermissionError):
                performance_api.approve_kpi_update(kpi.name, kpi.progress_log[0].name, "Approved")
        finally:
            frappe.set_user("Administrator")
            frappe.db.set_value("Employee", self.hr, "status", "Active")
            frappe.db.commit()

    def test_alv692_the_screen_flag_matches_the_server_rule(self):
        from alvoraa_portal import performance_api

        kpi = self.kpi("p6")
        for who, expect in ((self.mgr_user, True), (self.hr_user, True), (self.emp_user, False), (self.sm_user, False)):
            frappe.set_user(who)
            log = performance_api.get_kpi_update_log(kpi.name) if who != self.sm_user else None
            if log is not None:
                self.assertEqual(all(r["can_action"] for r in log), expect, who)

    def test_alv692_logging_a_reading_still_works_and_stays_pending(self):
        from alvoraa_portal import performance_api

        kpi = self.kpi("w1")
        frappe.set_user(self.emp_user)
        out = performance_api.log_kpi_progress(kpi.name, 3)
        frappe.set_user("Administrator")
        self.assertEqual(self.stored("KPI Progress Log", out["row_name"], "approval_status"), "Pending")
        self.assertEqual(self.stored("KPI", kpi.name, "actual_value"), 0)

    def test_alv692_q1_a_pending_goal_update_does_not_move_the_goal_and_approval_does(self):
        from alvoraa_portal import goals_api

        goal = self.goal("q1")
        frappe.set_user(self.emp_user)
        out = goals_api.submit_goal_update(goal.name, 60)
        frappe.set_user("Administrator")
        self.assertEqual(self.stored("Individual Goal", goal.name, "progress_pct"), 0)
        self.assertEqual(self.stored("Individual Goal", goal.name, "actual_progress"), 0)
        frappe.set_user(self.mgr_user)
        goals_api.approve_goal_update(goal.name, out["row_name"], "Approved")
        frappe.set_user("Administrator")
        self.assertEqual(self.stored("Individual Goal", goal.name, "actual_progress"), 60)
        self.assertEqual(self.stored("Individual Goal", goal.name, "progress_pct"), 60)

    def test_alv692_goal_update_approval_by_the_subject_or_a_stranger_is_refused(self):
        from alvoraa_portal import goals_api

        goal = self.goal("q1b")
        row = goal.progress_updates[0].name
        for who in (self.emp_user, self.hr_b_user, self.sm_user):
            frappe.set_user(who)
            with self.assertRaises(frappe.PermissionError, msg=who):
                goals_api.approve_goal_update(goal.name, row, "Approved")

    def test_alv692_q2_the_goals_own_person_cannot_type_their_progress_but_the_manager_can(self):
        from alvoraa_portal import goals_api

        goal = self.goal("q2")
        frappe.db.set_value("Individual Goal", goal.name, "owner", self.emp_user)
        frappe.db.commit()
        frappe.set_user(self.emp_user)
        with self.assertRaises(frappe.PermissionError):
            goals_api.set_goal_progress(goal.name, 80)
        frappe.set_user("Administrator")
        self.assertEqual(self.stored("Individual Goal", goal.name, "actual_progress"), 0)
        frappe.set_user(self.hr_user)
        goals_api.set_goal_progress(goal.name, 40)
        frappe.set_user("Administrator")
        self.assertEqual(self.stored("Individual Goal", goal.name, "actual_progress"), 40)

    def test_alv692_evidence_approval_recalculation_and_the_hourly_job_still_work(self):
        from alvoraa_goals.controllers import evidence
        from alvoraa_goals.scheduled_jobs import recalculate_all_progress

        goal = self.goal("e1")
        frappe.db.set_value("Individual Goal", goal.name, {"status": "Active"})
        frappe.db.commit()
        row = goal.evidence_items[0].name
        frappe.set_user(self.mgr_user)
        evidence.approve_evidence(goal.name, row)
        frappe.set_user("Administrator")
        self.assertEqual(self.stored("Goal Evidence", row, "validation_status"), "Approved")
        self.assertEqual(self.stored("Individual Goal", goal.name, "actual_progress"), 5)
        recalculate_all_progress()  # nothing is refused, nothing is logged as an error
        self.assertFalse(frappe.db.exists("Error Log", {"method": ["like", f"%{goal.name}%"]}))
        # And the person themselves cannot approve their own evidence.
        goal2 = self.goal("e2")
        frappe.set_user(self.emp_user)
        with self.assertRaises(frappe.PermissionError):
            evidence.approve_evidence(goal2.name, goal2.evidence_items[0].name)


    def test_alv692_f3_set_goal_progress_uses_the_approver_rule(self):
        from alvoraa_portal import goals_api

        goal = self.goal("f3")
        frappe.db.set_value("Individual Goal", goal.name, "owner", self.mgr_user)
        frappe.db.commit()
        # System Manager alone, and System Manager with an HR role but no Company permission: refused.
        for who in (self.sm_user, self.sm_hr_user, self.hr_b_user):
            frappe.set_user(who)
            with self.assertRaises(frappe.PermissionError, msg=who):
                goals_api.set_goal_progress(goal.name, 90)
        # A manager who is no longer Active, and a goal creator who is no longer the manager: refused.
        frappe.set_user("Administrator")
        frappe.db.set_value("Employee", self.mgr, "status", "Inactive")
        frappe.db.commit()
        frappe.set_user(self.mgr_user)
        with self.assertRaises(frappe.PermissionError):
            goals_api.set_goal_progress(goal.name, 90)
        # HR who has left: refused.
        frappe.set_user("Administrator")
        frappe.db.set_value("Employee", self.hr, "status", "Left")
        frappe.db.commit()
        try:
            frappe.set_user(self.hr_user)
            with self.assertRaises(frappe.PermissionError):
                goals_api.set_goal_progress(goal.name, 90)
        finally:
            frappe.set_user("Administrator")
            frappe.db.set_value("Employee", self.hr, "status", "Active")
            frappe.db.set_value("Employee", self.mgr, "status", "Active")
            frappe.db.commit()
        self.assertEqual(self.stored("Individual Goal", goal.name, "actual_progress"), 0)
        # The real manager still can.
        frappe.set_user(self.mgr_user)
        goals_api.set_goal_progress(goal.name, 30)
        frappe.set_user("Administrator")
        self.assertEqual(self.stored("Individual Goal", goal.name, "actual_progress"), 30)

    def test_alv692_n1_a_manager_may_set_progress_on_a_goal_the_employee_created(self):
        """The employee owns the goal (Frappe's own write rule would refuse the manager); the approver rule is the gate."""
        from alvoraa_portal import goals_api

        goal = self.goal("n1")
        self.assertEqual(self.stored("Individual Goal", goal.name, "owner"), self.emp_user)
        frappe.set_user(self.mgr_user)
        out = goals_api.set_goal_progress(goal.name, 25)
        frappe.set_user("Administrator")
        self.assertEqual(out["actual_progress"], 25)
        self.assertEqual(self.stored("Individual Goal", goal.name, "actual_progress"), 25)

    def test_alv692_n1_the_employee_who_owns_the_goal_is_refused_with_words(self):
        from alvoraa_portal import goals_api

        goal = self.goal("n1b")
        frappe.set_user(self.emp_user)
        with self.assertRaises(frappe.PermissionError) as ctx:
            goals_api.set_goal_progress(goal.name, 25)
        self.assertIn("cannot decide your own request", str(ctx.exception))
        frappe.set_user("Administrator")
        self.assertEqual(self.stored("Individual Goal", goal.name, "actual_progress"), 0)

    def test_alv692_n1_no_refusal_on_this_path_has_an_empty_message(self):
        from alvoraa_portal import goals_api

        goal = self.goal("n1c")
        frappe.db.set_value("Individual Goal", goal.name, "owner", self.mgr_user)
        frappe.db.commit()
        for who in (self.emp_user, self.sm_user, self.sm_hr_user, self.hr_b_user):
            frappe.set_user(who)
            frappe.clear_messages()
            with self.assertRaises(frappe.PermissionError) as ctx:
                goals_api.set_goal_progress(goal.name, 25)
            self.assertTrue(str(ctx.exception).strip(), f"empty refusal message for {who}")

    def test_alv692_p4a_a_wrong_pending_reading_can_be_rejected_then_a_new_one_logged(self):
        from alvoraa_portal import performance_api

        kpi = self.kpi("p4a")
        row = kpi.progress_log[0].name
        frappe.set_user(self.mgr_user)
        performance_api.approve_kpi_update(kpi.name, row, "Rejected", "typo")
        frappe.set_user(self.emp_user)
        out = performance_api.log_kpi_progress(kpi.name, 5)
        frappe.set_user(self.mgr_user)
        performance_api.approve_kpi_update(kpi.name, out["row_name"], "Approved")
        frappe.set_user("Administrator")
        self.assertEqual(self.stored("KPI Progress Log", row, "approval_status"), "Rejected")
        self.assertEqual(self.stored("KPI", kpi.name, "actual_value"), 5)

    def test_alv692_the_save_progress_box_is_offered_only_to_someone_the_server_accepts(self):
        from alvoraa_portal import goals_api

        goal = self.goal("box")
        frappe.db.set_value("Individual Goal", goal.name, "owner", self.emp_user)
        # get_goal_detail reads `extracted_amount`, a field Goal Evidence no longer has (not 179's; reported
        # separately), so use a goal with no evidence rows.
        frappe.db.delete("Goal Evidence", {"parent": goal.name})
        frappe.db.commit()
        for who, expect in ((self.emp_user, 0), (self.mgr_user, 1), (self.hr_user, 1)):
            frappe.set_user(who)
            self.assertEqual(goals_api.get_goal_detail(goal.name)["can_set_progress"], expect, who)
        # The screen reads that field (not can_edit, which is true for the person's own goal).
        import os
        js = open(os.path.join(os.path.dirname(__file__), "..", "public", "js", "ess", "portal.js"), encoding="utf-8").read()
        self.assertIn("g.can_set_progress && g.status === \"Active\"", js)


class TestForgedRequests(Base):
    """A signed-in employee sends the save themselves, over the real request layer (OPS-4)."""

    def setUp(self):
        super().setUp()
        self.site = frappe.local.site
        self.key = frappe.generate_hash(length=15)
        self.secret = frappe.generate_hash(length=15)
        user = frappe.get_doc("User", self.emp_user)
        user.api_key, user.api_secret = self.key, self.secret
        user.save(ignore_permissions=True)
        frappe.db.commit()
        self.h = {"Host": self.site, "Authorization": f"token {self.key}:{self.secret}",
                  "Content-Type": "application/json"}

    def tearDown(self):
        frappe.init(site=self.site)
        frappe.connect()
        frappe.set_user("Administrator")
        super().tearDown()

    def call(self, method, path, body):
        r = getattr(Client(application), method)(path, headers=self.h, data=frappe.as_json(body))
        frappe.init(site=self.site)
        frappe.connect()
        frappe.set_user("Administrator")
        frappe.db.rollback()
        return r

    def test_alv692_put_cannot_approve_own_reading_or_set_the_number(self):
        kpi = self.kpi("h1")
        row = kpi.progress_log[0]
        full = frappe.get_doc("KPI", kpi.name).as_dict()
        rows = [dict(r) for r in full.progress_log]
        rows[0].update(approval_status="Approved", approved_by=self.emp_user)
        r = self.call("put", f"/api/resource/KPI/{kpi.name}", {"progress_log": rows, "actual_value": 10})
        self.assertIn(r.status_code, (403,), r.get_data(as_text=True)[:300])
        self.assertEqual(self.stored("KPI Progress Log", row.name, "approval_status"), "Pending")
        self.assertEqual(self.stored("KPI", kpi.name, "actual_value"), 0)

    def test_alv692_a_request_cannot_carry_the_server_flag(self):
        kpi = self.kpi("h2")
        r = self.call("put", f"/api/resource/KPI/{kpi.name}",
                      {"actual_value": 10, "flags": {"alvoraa_approval_write": True}})
        self.assertEqual(r.status_code, 403, r.get_data(as_text=True)[:300])
        self.assertEqual(self.stored("KPI", kpi.name, "actual_value"), 0)

    def test_alv692_frappe_client_set_value_and_save_cannot_set_it_either(self):
        kpi = self.kpi("h3")
        r = self.call("post", "/api/method/frappe.client.set_value",
                      {"doctype": "KPI", "name": kpi.name, "fieldname": "actual_value", "value": 10})
        self.assertEqual(r.status_code, 403, r.get_data(as_text=True)[:300])
        doc = frappe.get_doc("KPI", kpi.name).as_dict()
        doc["actual_value"] = 10
        doc["flags"] = {"alvoraa_approval_write": True}
        r = self.call("post", "/api/method/frappe.client.save", {"doc": json.loads(frappe.as_json(doc))})
        self.assertEqual(r.status_code, 403, r.get_data(as_text=True)[:300])
        self.assertEqual(self.stored("KPI", kpi.name, "actual_value"), 0)

    def test_alv692_put_cannot_set_goal_progress_or_approve_goal_rows(self):
        goal = self.goal("h4")
        full = frappe.get_doc("Individual Goal", goal.name).as_dict()
        updates = [dict(r) for r in full.progress_updates]
        updates[0].update(approval_status="Approved", approved_by=self.emp_user)
        r = self.call("put", f"/api/resource/Individual Goal/{goal.name}",
                      {"progress_pct": 100, "actual_progress": 999, "progress_updates": updates})
        self.assertEqual(r.status_code, 403, r.get_data(as_text=True)[:300])
        self.assertEqual(self.stored("Individual Goal", goal.name, "progress_pct"), 0)
        self.assertEqual(self.stored("Goal Progress Update", goal.progress_updates[0].name, "approval_status"), "Pending")

    def test_alv692_the_same_request_with_a_harmless_change_is_not_refused(self):
        """Proves the refusals above come from the guard, not from the user having no write right."""
        kpi = self.kpi("h5")
        r = self.call("put", f"/api/resource/KPI/{kpi.name}", {"description": "updated by owner"})
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])

    # --- F1: a row saved on its own never reached the parent's lock -------------------------------------
    def keys_for(self, user):
        key, secret = frappe.generate_hash(length=15), frappe.generate_hash(length=15)
        doc = frappe.get_doc("User", user)
        doc.api_key, doc.api_secret = key, secret
        doc.save(ignore_permissions=True)
        frappe.db.commit()
        return {"Host": self.site, "Authorization": f"token {key}:{secret}", "Content-Type": "application/json"}

    def row_call(self, method, path, body, headers=None):
        saved = self.h
        self.h = headers or saved
        try:
            return self.call(method, path, body)
        finally:
            self.h = saved

    def reading(self, row):
        return frappe.db.get_value("KPI Progress Log", row, ["approval_status", "approved_by", "value"], as_dict=True)

    def test_alv692_f1_every_door_to_one_reading_row_is_refused(self):
        kpi = self.kpi("f1")
        row = kpi.progress_log[0].name
        body = {"approval_status": "Approved", "approved_by": self.emp_user}
        doors = {
            "v1 PUT": lambda: self.call("put", f"/api/resource/KPI Progress Log/{row}", body),
            "v2 PUT": lambda: self.call("put", f"/api/v2/document/KPI Progress Log/{row}", body),
            "client.save": lambda: self.call("post", "/api/method/frappe.client.save", {"doc": json.loads(frappe.as_json(
                dict(frappe.get_doc("KPI Progress Log", row).as_dict(), **body)))}),
            "client.bulk_update": lambda: self.call("post", "/api/method/frappe.client.bulk_update", {"docs": json.dumps(
                [dict(body, doctype="KPI Progress Log", docname=row)])}),
            "savedocs": lambda: self.call("post", "/api/method/frappe.desk.form.save.savedocs", {"action": "Save", "doc": frappe.as_json(
                dict(frappe.get_doc("KPI Progress Log", row).as_dict(), **body))}),
            "set_value": lambda: self.call("post", "/api/method/frappe.client.set_value", {
                "doctype": "KPI Progress Log", "name": row, "fieldname": "approval_status", "value": "Approved"}),
        }
        for name, door in doors.items():
            r = door()
            self.assertNotEqual(self.reading(row).approval_status, "Approved", f"{name}: {r.status_code} {r.get_data(as_text=True)[:200]}")
            if name != "client.bulk_update":  # bulk_update answers 200 and lists the failed docs
                self.assertGreaterEqual(r.status_code, 400, name)
        self.assertEqual(self.reading(row).approved_by, None)

    def test_alv692_f1_an_approved_readings_value_cannot_be_changed_through_its_row(self):
        kpi = self.kpi("f1b", approved=1)
        row = [r for r in kpi.progress_log if r.approval_status == "Approved"][0].name
        r = self.call("put", f"/api/resource/KPI Progress Log/{row}", {"value": 999})
        self.assertGreaterEqual(r.status_code, 400, r.get_data(as_text=True)[:200])
        self.assertEqual(self.reading(row).value, 8)

    def test_alv692_f1_a_new_approved_row_naming_the_manager_cannot_be_posted(self):
        kpi = self.kpi("f1c")
        r = self.call("post", "/api/resource/KPI Progress Log", {
            "parent": kpi.name, "parenttype": "KPI", "parentfield": "progress_log", "log_date": nowdate(),
            "value": 50, "approval_status": "Approved", "approved_by": self.mgr_user})
        self.assertGreaterEqual(r.status_code, 400, r.get_data(as_text=True)[:200])
        self.assertEqual(frappe.db.count("KPI Progress Log", {"parent": kpi.name}), 1)

    def test_alv692_f1_an_approved_row_cannot_be_deleted_on_its_own(self):
        kpi = self.kpi("f1d", approved=1)
        row = [r for r in kpi.progress_log if r.approval_status == "Approved"][0].name
        r = self.call("delete", f"/api/resource/KPI Progress Log/{row}", {})
        self.assertGreaterEqual(r.status_code, 400, r.get_data(as_text=True)[:200])
        self.assertTrue(frappe.db.exists("KPI Progress Log", row))

    def test_alv692_f1_goal_update_and_evidence_rows_are_closed_too(self):
        goal = self.goal("f1e")
        upd, ev = goal.progress_updates[0].name, goal.evidence_items[0].name
        r1 = self.call("put", f"/api/resource/Goal Progress Update/{upd}", {"approval_status": "Approved", "approved_by": self.emp_user})
        r2 = self.call("put", f"/api/resource/Goal Evidence/{ev}", {"validation_status": "Approved", "approved_by": self.emp_user, "value": 1000})
        self.assertGreaterEqual(r1.status_code, 400)
        self.assertGreaterEqual(r2.status_code, 400)
        self.assertEqual(frappe.db.get_value("Goal Progress Update", upd, "approval_status"), "Pending")
        self.assertEqual(frappe.db.get_value("Goal Evidence", ev, ["validation_status", "value"], as_dict=True),
                         {"validation_status": "Pending", "value": 5})
        self.assertEqual(self.stored("Individual Goal", goal.name, "progress_pct"), 0)

    def test_alv692_f1_hr_of_another_company_is_stopped_at_the_row_too(self):
        kpi = self.kpi("f1f")
        row = kpi.progress_log[0].name
        headers = self.keys_for(self.hr_b_user)
        r = self.row_call("put", f"/api/resource/KPI Progress Log/{row}",
                          {"approval_status": "Approved", "approved_by": self.hr_b_user}, headers)
        self.assertGreaterEqual(r.status_code, 400, r.get_data(as_text=True)[:200])
        self.assertEqual(self.reading(row).approval_status, "Pending")

    def test_alv692_f1_the_portal_still_logs_and_approves_with_the_row_hooks_in_place(self):
        from alvoraa_portal import performance_api

        kpi = self.kpi("f1g")
        frappe.set_user(self.emp_user)
        out = performance_api.log_kpi_progress(kpi.name, 2)
        frappe.set_user(self.mgr_user)
        performance_api.approve_kpi_update(kpi.name, out["row_name"], "Approved")
        frappe.set_user("Administrator")
        self.assertEqual(self.reading(out["row_name"]).approval_status, "Approved")
        # And deleting the whole KPI (which removes its rows) is not blocked by the row hook.
        frappe.delete_doc("KPI", kpi.name, force=True, ignore_permissions=True)
        frappe.db.commit()  # tearDown rolls back; an uncommitted delete would bring the KPI back
        self._made.remove(("KPI", kpi.name))
        self.assertFalse(frappe.db.exists("KPI Progress Log", out["row_name"]))

    def test_alv692_pin_the_row_hooks_are_wired(self):
        from alvoraa_goals import hooks

        want = "alvoraa_goals.controllers.approval_lock.refuse_row_save"
        for dt in ("KPI Progress Log", "Goal Progress Update", "Goal Evidence"):
            for event in ("before_validate", "on_trash"):
                self.assertEqual(hooks.doc_events[dt][event], want, f"{dt} {event}")
