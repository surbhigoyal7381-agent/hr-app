"""Slice 190 (ALV-713): the Goal Progress Audit Log follows the company of the goal it is about.

Before this, HR Manager and HR User read every row in the tenant through Desk and /api/resource. Synthetic people
only, tagged S178 (builders come from test_kra_scoring_178.Base178).
"""

import frappe
from frappe.utils import now_datetime

from alvoraa_goals import permissions
from alvoraa_goals.controllers import goal as goal_controller
from alvoraa_portal.tests.test_kra_scoring_178 import Base178
from alvoraa_portal.tests.test_portal_security_010 import _user

DT = "Goal Progress Audit Log"


class TestAuditLogScope(Base178):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.noscope_user = _user("s190.noscope", ("HR Manager",))   # HR role, no employee, no Company permission
        frappe.db.commit()

    def setUp(self):
        super().setUp()
        self.goal_a = self.goal("Company A work", self.SALES)
        self.goal_b = self.goal("Company B work", self.SALES, employee=self.hr_b)
        self.row_a = self.row(self.goal_a)
        self.row_b = self.row(self.goal_b)

    def row(self, goal):
        doc = frappe.get_doc({"doctype": DT, "goal_id": goal.name, "event_type": "Created", "old_value": "0",
                              "new_value": "10", "changed_by": "Administrator", "change_date": now_datetime()})
        doc.flags.ignore_permissions = True
        doc.insert()
        return doc.name

    def listed(self, user):
        frappe.set_user(user)
        try:
            return set(frappe.get_list(DT, filters={"name": ["in", [self.row_a, self.row_b]]}, pluck="name"))
        finally:
            frappe.set_user("Administrator")

    def test_alv713_hr_reads_the_rows_of_their_own_company_only(self):
        self.assertEqual(self.listed(self.hr_user), {self.row_a})
        self.assertEqual(self.listed(self.hr_b_user), {self.row_b})

    def test_alv713_administrator_and_a_system_manager_with_no_hr_role_read_all(self):
        self.assertEqual(self.listed("Administrator"), {self.row_a, self.row_b})
        self.assertEqual(self.listed(self.sm_user), {self.row_a, self.row_b})

    def test_alv713_hr_with_no_company_scope_gets_nothing_and_the_hook_says_1_equals_0(self):
        self.assertEqual(permissions.goal_progress_audit_log_query(self.noscope_user), "1=0")
        self.assertEqual(self.listed(self.noscope_user), set())

    def test_alv713_hr_with_permission_on_both_companies_reads_the_rows_of_both(self):
        both = _user("s190.auditboth", ("HR Manager",))   # the "CXO" shape: HR role, Company permission on A and B
        frappe.db.delete("User Permission", {"user": both})
        try:
            for company in (self.company_a, self.company_b):
                frappe.get_doc({"doctype": "User Permission", "user": both, "allow": "Company",
                                "for_value": company}).insert(ignore_permissions=True)
            self.assertEqual(self.listed(both), {self.row_a, self.row_b})
        finally:
            frappe.db.delete("User Permission", {"user": both})

    def test_alv713_opening_one_row_of_another_company_is_refused(self):
        frappe.set_user(self.hr_user)
        try:
            frappe.get_doc(DT, self.row_a).check_permission("read")
            with self.assertRaises(frappe.PermissionError):
                frappe.get_doc(DT, self.row_b).check_permission("read")
        finally:
            frappe.set_user("Administrator")

    def test_alv713_a_row_whose_goal_is_gone_is_for_administrator_only(self):
        frappe.db.delete("Individual Goal", {"name": self.goal_a.name})
        self.assertEqual(self.listed(self.hr_user), set())
        self.assertEqual(self.listed("Administrator"), {self.row_a, self.row_b})

    def test_alv713_the_portal_reader_and_our_own_writes_still_work(self):
        from alvoraa_goals.api import goal_api

        rows_b = frappe.db.count(DT, {"goal_id": self.goal_b.name})
        frappe.set_user(self.hr_user)
        try:
            self.assertEqual(len(goal_api.get_progress_audit_log(self.goal_a.name)), frappe.db.count(DT, {"goal_id": self.goal_a.name}))
            with self.assertRaises(frappe.PermissionError):
                goal_api.get_progress_audit_log(self.goal_b.name)
            # a write made as HR (ignore_permissions inside) is not held by the read rule, even for another company
            goal_controller._append_audit_log(self.goal_b.name, "Created", "", "5", self.hr_user, commit=False)
        finally:
            frappe.set_user("Administrator")
        self.assertEqual(frappe.db.count(DT, {"goal_id": self.goal_b.name}), rows_b + 1)

    def test_alv713_the_hook_paths_import(self):
        """OPS-3: a wrong dotted path breaks list views on every site, so import both by the path hooks.py names."""
        hooks = frappe.get_hooks("permission_query_conditions", app_name="alvoraa_goals")[DT]
        has = frappe.get_hooks("has_permission", app_name="alvoraa_goals")[DT]
        for path in (hooks[0], has[0]):
            self.assertTrue(callable(frappe.get_attr(path)), path)
