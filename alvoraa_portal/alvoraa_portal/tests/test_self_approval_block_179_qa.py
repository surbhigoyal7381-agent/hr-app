"""Slice 179 (ALV-692), test engineer's additions to test_self_approval_block_179.py.

What the engineer's file did not reach: the other whitelisted writers over HTTP, the evidence fields,
Administrator, a manager who has left, HR whose role is revoked mid-flow, the System Manager with an HR role
and Company or Branch limits, and evidence approve and reject by the wrong people.

Each refusal sits next to an allowed case, so a guard that refuses everything cannot pass.
"""

import json

from werkzeug.test import Client

import frappe
from frappe.app import application
from frappe.utils import add_days, get_datetime, getdate, nowdate

from alvoraa_portal.tests.test_self_approval_block_179 import TAG, Base


class TestOtherWritersOverHttp(Base):
    """A signed-in plain Employee sends the save by each whitelisted door Frappe offers (R1-R3, OPS-4)."""

    def setUp(self):
        super().setUp()
        self.site = frappe.local.site
        self.key = frappe.generate_hash(length=15)
        self.secret = frappe.generate_hash(length=15)
        user = frappe.get_doc("User", self.emp_user)
        user.api_key, user.api_secret = self.key, self.secret
        user.save(ignore_permissions=True)
        frappe.db.commit()
        self.h = {"Host": self.site, "Authorization": f"token {self.key}:{self.secret}", "Content-Type": "application/json"}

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

    def _doc_json(self, dt, name, **changes):
        doc = json.loads(frappe.as_json(frappe.get_doc(dt, name).as_dict()))
        doc.update(changes)
        return doc

    def _drop_kpis_named(self, like):
        for name in frappe.get_all("KPI", {"kpi_name": ["like", like]}, pluck="name"):
            frappe.delete_doc("KPI", name, force=True, ignore_permissions=True)
        frappe.db.commit()

    def test_alv692_frappe_client_insert_cannot_create_a_scored_or_approved_kpi(self):
        # The request commits, so if the guard ever fails the rows it wrongly makes must not outlive the test.
        self.addCleanup(self._drop_kpis_named, f"{TAG} http insert%")
        body = {"doctype": "KPI", "kpi_name": f"{TAG} http insert", "employee": self.emp, "target_value": 10}
        r = self.call("post", "/api/method/frappe.client.insert", {"doc": {**body, "actual_value": 9}})
        self.assertEqual(r.status_code, 403, r.get_data(as_text=True)[:300])
        r = self.call("post", "/api/method/frappe.client.insert", {"doc": {
            **body, "progress_log": [{"log_date": nowdate(), "value": 8, "approval_status": "Approved",
                                      "approved_by": self.emp_user}]}})
        self.assertEqual(r.status_code, 403, r.get_data(as_text=True)[:300])
        self.assertFalse(frappe.db.exists("KPI", {"kpi_name": f"{TAG} http insert"}))
        # Control: the same insert with nothing scored is accepted, so the refusals came from the guard.
        r = self.call("post", "/api/method/frappe.client.insert", {"doc": {**body, "kpi_name": f"{TAG} http insert ok"}})
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
        self._made.append(("KPI", frappe.db.get_value("KPI", {"kpi_name": f"{TAG} http insert ok"}, "name")))

    def test_alv692_bulk_update_cannot_set_the_number_or_approve_a_row(self):
        kpi = self.kpi("b1")
        row = kpi.progress_log[0]
        docs = [{"doctype": "KPI", "docname": kpi.name, "actual_value": 10}]
        r = self.call("post", "/api/method/frappe.client.bulk_update", {"docs": json.dumps(docs)})
        # bulk_update swallows the error and reports it in failed_docs, status 200: so the proof is the stored value.
        self.assertEqual(self.stored("KPI", kpi.name, "actual_value"), 0)
        failed = r.json["message"]["failed_docs"]
        self.assertEqual(len(failed), 1)
        self.assertIn("cannot be changed", failed[0]["exc"])
        docs = [{"doctype": "KPI", "docname": kpi.name, "description": "bulk edit by owner"}]
        r = self.call("post", "/api/method/frappe.client.bulk_update", {"docs": json.dumps(docs)})
        self.assertEqual(r.json["message"]["failed_docs"], [], "control: a harmless bulk change must not be refused")
        self.assertEqual(self.stored("KPI", kpi.name, "description"), "bulk edit by owner")
        self.assertEqual(self.stored("KPI Progress Log", row.name, "approval_status"), "Pending")

    def test_alv692_desk_savedocs_cannot_set_the_number_or_approve_a_row(self):
        kpi = self.kpi("d1")
        doc = self._doc_json("KPI", kpi.name, actual_value=10)
        doc["progress_log"][0].update(approval_status="Approved", approved_by=self.emp_user)
        r = self.call("post", "/api/method/frappe.desk.form.save.savedocs", {"doc": json.dumps(doc), "action": "Save"})
        self.assertEqual(r.status_code, 403, r.get_data(as_text=True)[:300])
        self.assertEqual(self.stored("KPI", kpi.name, "actual_value"), 0)
        self.assertEqual(self.stored("KPI Progress Log", kpi.progress_log[0].name, "approval_status"), "Pending")
        ok = self._doc_json("KPI", kpi.name, description="desk edit by owner")
        r = self.call("post", "/api/method/frappe.desk.form.save.savedocs", {"doc": json.dumps(ok), "action": "Save"})
        self.assertEqual(r.status_code, 200, "control: " + r.get_data(as_text=True)[:300])

    def test_alv692_run_doc_method_cannot_be_used_to_save_the_scored_document(self):
        """Framework reachability only: Frappe's own whitelist stops `save`, not our guard.
        The test pins that no whitelisted controller method on KPI saves a changed document."""
        kpi = self.kpi("m1")
        doc = self._doc_json("KPI", kpi.name, actual_value=10)
        r = self.call("post", "/api/method/run_doc_method", {"method": "save", "docs": json.dumps(doc)})
        self.assertNotEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
        self.assertEqual(self.stored("KPI", kpi.name, "actual_value"), 0)

    def test_alv692_client_set_value_on_the_child_row_cannot_approve_it(self):
        kpi = self.kpi("c1")
        row = kpi.progress_log[0].name
        r = self.call("post", "/api/method/frappe.client.set_value",
                      {"doctype": "KPI Progress Log", "name": row, "fieldname": "approval_status", "value": "Approved"})
        self.assertEqual(r.status_code, 403, r.get_data(as_text=True)[:300])
        self.assertEqual(self.stored("KPI Progress Log", row, "approval_status"), "Pending")

    def test_alv692_put_cannot_approve_an_evidence_row_on_a_goal(self):
        goal = self.goal("ev1")
        ev = goal.evidence_items[0].name
        evidence = [dict(r) for r in frappe.get_doc("Individual Goal", goal.name).as_dict().evidence_items]
        evidence[0].update(validation_status="Approved", approved_by=self.emp_user)
        r = self.call("put", f"/api/resource/Individual Goal/{goal.name}", {"evidence_items": evidence})
        self.assertEqual(r.status_code, 403, r.get_data(as_text=True)[:300])
        self.assertEqual(self.stored("Goal Evidence", ev, "validation_status"), "Pending")
        r = self.call("put", f"/api/resource/Individual Goal/{goal.name}", {"description": "owner edit"})
        self.assertEqual(r.status_code, 200, "control: " + r.get_data(as_text=True)[:300])

    def test_alv692_put_on_a_submitted_goal_cannot_set_progress(self):
        """On a submitted goal Frappe may refuse before our hook does; either way the number must not move."""
        goal = self.goal("sub1")
        frappe.db.set_value("Individual Goal", goal.name, "docstatus", 1)
        frappe.db.commit()
        try:
            r = self.call("put", f"/api/resource/Individual Goal/{goal.name}", {"progress_pct": 100, "actual_progress": 999})
            self.assertGreaterEqual(r.status_code, 400, r.get_data(as_text=True)[:300])
            self.assertEqual(self.stored("Individual Goal", goal.name, "progress_pct"), 0)
            self.assertEqual(self.stored("Individual Goal", goal.name, "actual_progress"), 0)
        finally:
            frappe.db.set_value("Individual Goal", goal.name, "docstatus", 0)
            frappe.db.commit()


class TestEvidenceRowsAreLocked(Base):
    """Goal Evidence is covered by the same hook: its approved value and date are frozen too (R4)."""

    def _approved_evidence_goal(self):
        goal = self.goal("ea")
        row = goal.evidence_items[0]
        frappe.db.set_value("Goal Evidence", row.name, {
            "validation_status": "Approved", "approved_by": "Administrator", "approved_on": "2026-01-01 10:00:00",
            "extracted_date": nowdate()})
        frappe.db.commit()
        return goal.name, row.name

    def test_alv692_an_approved_evidence_row_cannot_change_value_date_or_leave(self):
        name, row_name = self._approved_evidence_goal()
        for edit in ("value", "extracted_date", "remove"):
            doc = frappe.get_doc("Individual Goal", name)
            row = [r for r in doc.evidence_items if r.name == row_name][0]
            if edit == "value":
                row.value = 99
            elif edit == "extracted_date":
                row.extracted_date = add_days(nowdate(), -3)
            else:
                doc.remove(row)
            frappe.set_user(self.emp_user)
            doc.flags.ignore_permissions = True
            with self.assertRaises(frappe.PermissionError, msg=edit):
                doc.save()
            frappe.set_user("Administrator")

    def test_alv716_an_approved_evidence_row_cannot_change_its_upload_date_but_may_resend_the_same_one(self):
        """The upload date dates a row that has no document date, so moving it moves the row into a review window."""
        name, row_name = self._approved_evidence_goal()
        old = "2026-01-05 09:30:00"
        frappe.db.set_value("Goal Evidence", row_name, {"extracted_date": None, "upload_date": old})
        frappe.db.commit()

        def save_with(upload_date):
            doc = frappe.get_doc("Individual Goal", name)
            [r for r in doc.evidence_items if r.name == row_name][0].upload_date = upload_date
            frappe.set_user(self.emp_user)
            doc.flags.ignore_permissions = True
            try:
                doc.save()
            finally:
                frappe.set_user("Administrator")

        with self.assertRaises(frappe.PermissionError):
            save_with(add_days(nowdate(), -1))
        self.assertEqual(str(frappe.db.get_value("Goal Evidence", row_name, "upload_date")), old)
        for same in (old, get_datetime(old), getdate(old)):   # a string, a datetime, a date: not a change
            save_with(same)

    def test_alv692_a_pending_evidence_row_can_still_be_added(self):
        goal = frappe.get_doc("Individual Goal", self.goal("eb").name)
        goal.append("evidence_items", {"evidence_type": "Manual Entry", "value": 2, "validation_status": "Pending",
                                       "uploaded_by": self.emp_user})
        frappe.set_user(self.emp_user)
        goal.flags.ignore_permissions = True
        goal.save()
        frappe.set_user("Administrator")
        self.assertEqual(frappe.db.count("Goal Evidence", {"parent": goal.name}), 2)


class TestAdministratorHasNoExemption(Base):
    def test_alv692_administrator_is_refused_without_the_flag_and_cannot_approve_by_role(self):
        from alvoraa_portal import performance_api

        kpi = frappe.get_doc("KPI", self.kpi("adm").name)
        kpi.actual_value = 10
        kpi.flags.ignore_permissions = True
        with self.assertRaises(frappe.PermissionError):
            kpi.save()
        # The approver rule on its own: Administrator holds every role, and is still nobody's approver.
        from alvoraa_goals.controllers.approval_lock import approver_kind

        self.assertIsNone(approver_kind(self.emp, "Administrator"))
        # The endpoint stops Administrator earlier still (no Employee record), with a ValidationError.
        with self.assertRaises(frappe.ValidationError):
            performance_api.approve_kpi_update(kpi.name, kpi.progress_log[0].name, "Approved")
        self.assertEqual(self.stored("KPI", kpi.name, "actual_value"), 0)
        # With the flag (a repair script on purpose) the same save goes through.
        kpi = frappe.get_doc("KPI", kpi.name)
        kpi.actual_value = 10
        kpi.flags.ignore_permissions = True
        kpi.flags.alvoraa_approval_write = True
        kpi.save()
        self.assertEqual(self.stored("KPI", kpi.name, "actual_value"), 10)


class TestWhoMayApprove(Base):
    """Every approve and reject door uses one rule. Refusal and the allowed case side by side (R7)."""

    def _expect(self, who, allowed, call, row_status_after, row_table, row_name):
        frappe.set_user(who)
        if allowed:
            call()
        else:
            with self.assertRaises(frappe.PermissionError, msg=who):
                call()
        frappe.set_user("Administrator")
        self.assertEqual(self.stored(row_table, row_name, "approval_status"), row_status_after)

    def test_alv692_a_manager_who_has_left_cannot_approve(self):
        from alvoraa_portal import performance_api

        kpi = self.kpi("left")
        row = kpi.progress_log[0].name
        frappe.db.set_value("Employee", self.mgr, "status", "Left")
        frappe.db.commit()
        self._expect(self.mgr_user, False, lambda: performance_api.approve_kpi_update(kpi.name, row, "Approved"),
                     "Pending", "KPI Progress Log", row)
        frappe.db.set_value("Employee", self.mgr, "status", "Active")
        frappe.db.commit()
        self._expect(self.mgr_user, True, lambda: performance_api.approve_kpi_update(kpi.name, row, "Approved"),
                     "Approved", "KPI Progress Log", row)

    def test_alv692_a_suspended_manager_cannot_approve_a_goal_update_or_evidence(self):
        from alvoraa_goals.controllers import evidence
        from alvoraa_portal import goals_api

        goal = self.goal("susp")
        urow, erow = goal.progress_updates[0].name, goal.evidence_items[0].name
        frappe.db.set_value("Employee", self.mgr, "status", "Inactive")
        frappe.db.commit()
        frappe.set_user(self.mgr_user)
        with self.assertRaises(frappe.PermissionError):
            goals_api.approve_goal_update(goal.name, urow, "Approved")
        with self.assertRaises(frappe.PermissionError):
            evidence.approve_evidence(goal.name, erow)
        with self.assertRaises(frappe.PermissionError):
            evidence.reject_evidence(goal.name, erow, "no")
        frappe.set_user("Administrator")
        self.assertEqual(self.stored("Goal Progress Update", urow, "approval_status"), "Pending")
        self.assertEqual(self.stored("Goal Evidence", erow, "validation_status"), "Pending")

    def test_alv692_hr_whose_role_is_revoked_mid_flow_cannot_approve(self):
        from alvoraa_portal import performance_api

        kpi = self.kpi("revoke")
        row = kpi.progress_log[0].name
        user = frappe.get_doc("User", self.hr_user)
        user.remove_roles("HR Manager")
        frappe.clear_cache(user=self.hr_user)
        frappe.db.commit()
        try:
            self._expect(self.hr_user, False, lambda: performance_api.approve_kpi_update(kpi.name, row, "Approved"),
                         "Pending", "KPI Progress Log", row)
        finally:
            frappe.set_user("Administrator")
            frappe.get_doc("User", self.hr_user).add_roles("HR Manager")
            frappe.clear_cache(user=self.hr_user)
            frappe.db.commit()
        self._expect(self.hr_user, True, lambda: performance_api.approve_kpi_update(kpi.name, row, "Approved"),
                     "Approved", "KPI Progress Log", row)

    def test_alv692_evidence_approve_and_reject_refuse_the_wrong_people_and_allow_the_right_ones(self):
        from alvoraa_goals.controllers import evidence

        goal = self.goal("evwho")
        row = goal.evidence_items[0].name
        for who in (self.emp_user, self.sm_user, self.sm_hr_user, self.hr_b_user):
            frappe.set_user(who)
            with self.assertRaises(frappe.PermissionError, msg=f"approve {who}"):
                evidence.approve_evidence(goal.name, row)
            with self.assertRaises(frappe.PermissionError, msg=f"reject {who}"):
                evidence.reject_evidence(goal.name, row, "no")
        frappe.set_user("Administrator")
        self.assertEqual(self.stored("Goal Evidence", row, "validation_status"), "Pending")
        frappe.set_user(self.hr_user)
        evidence.reject_evidence(goal.name, row, "not enough")
        frappe.set_user("Administrator")
        self.assertEqual(self.stored("Goal Evidence", row, "validation_status"), "Rejected")

    def test_alv692_system_manager_with_hr_role_is_held_to_their_company_permissions(self):
        from alvoraa_portal import performance_api

        kpi = self.kpi("smhr")
        row = kpi.progress_log[0].name
        made = []

        def permit(company):
            up = frappe.get_doc({"doctype": "User Permission", "user": self.sm_hr_user, "allow": "Company",
                                 "for_value": company}).insert(ignore_permissions=True)
            made.append(up.name)
            frappe.clear_cache(user=self.sm_hr_user)
            frappe.db.commit()

        try:
            permit(self.company_b)  # looks after company B only; the subject is in A
            self._expect(self.sm_hr_user, False, lambda: performance_api.approve_kpi_update(kpi.name, row, "Approved"),
                         "Pending", "KPI Progress Log", row)
            permit(self.company_a)
            self._expect(self.sm_hr_user, True, lambda: performance_api.approve_kpi_update(kpi.name, row, "Approved"),
                         "Approved", "KPI Progress Log", row)
        finally:
            frappe.set_user("Administrator")
            for name in made:
                frappe.delete_doc("User Permission", name, force=True, ignore_permissions=True)
            frappe.clear_cache(user=self.sm_hr_user)
            frappe.db.commit()

    def test_alv692_branch_limited_hr_approves_only_inside_their_branch(self):
        from alvoraa_portal import performance_api

        branch = frappe.get_doc({"doctype": "Branch", "branch": f"{TAG} Branch"}).insert(ignore_permissions=True) \
            if not frappe.db.exists("Branch", f"{TAG} Branch") else frappe.get_doc("Branch", f"{TAG} Branch")
        kpi = self.kpi("branch")
        row = kpi.progress_log[0].name
        up = frappe.get_doc({"doctype": "User Permission", "user": self.hr_user, "allow": "Branch",
                             "for_value": branch.name}).insert(ignore_permissions=True)
        frappe.clear_cache(user=self.hr_user)
        frappe.db.commit()
        try:
            # The subject has no branch: outside a branch-limited HR person's reach.
            self._expect(self.hr_user, False, lambda: performance_api.approve_kpi_update(kpi.name, row, "Approved"),
                         "Pending", "KPI Progress Log", row)
            frappe.db.set_value("Employee", self.emp, "branch", branch.name)
            frappe.db.commit()
            self._expect(self.hr_user, True, lambda: performance_api.approve_kpi_update(kpi.name, row, "Approved"),
                         "Approved", "KPI Progress Log", row)
        finally:
            frappe.set_user("Administrator")
            frappe.db.set_value("Employee", self.emp, "branch", None)
            frappe.delete_doc("User Permission", up.name, force=True, ignore_permissions=True)
            frappe.clear_cache(user=self.hr_user)
            frappe.db.commit()
