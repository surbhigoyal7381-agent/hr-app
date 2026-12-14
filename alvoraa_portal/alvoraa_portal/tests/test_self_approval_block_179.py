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

    def test_alv692_a_pending_reading_can_still_be_edited_and_a_new_one_added(self):
        """The guard must not be wider than the rule."""
        kpi = frappe.get_doc("KPI", self.kpi("a4").name)
        kpi.progress_log[0].value = 7
        kpi.append("progress_log", {"log_date": nowdate(), "value": 2, "approval_status": "Pending"})
        self._save_as(self.emp_user, kpi)
        frappe.set_user("Administrator")
        self.assertEqual(sorted(frappe.get_all("KPI Progress Log", {"parent": kpi.name}, pluck="value")), [2, 7])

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
