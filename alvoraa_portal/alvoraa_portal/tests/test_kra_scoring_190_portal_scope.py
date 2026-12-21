"""Slice 190 round 2 (ALV-746): HR of one company reads and writes goal data of that company only.

M1: hr_api.get_employee_goals_for_manager. M2: goal comments through the portal (get/add) and through
/api/resource/Comment. Synthetic people only, tagged S178.
"""

import frappe

from alvoraa_portal import hr_api
from alvoraa_portal.tests.test_kra_scoring_178 import Base178
from alvoraa_portal.tests.test_portal_security_010 import _employee, _user


class TestPortalGoalDoors(Base178):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.noscope_user = _user("s190.noscope2", ("HR Manager",))   # HR role, no employee, no Company permission
        frappe.db.commit()

    def setUp(self):
        super().setUp()
        self.goal_a = self.goal("Company A work", self.SALES)
        self.goal_b = self.goal("Company B work", self.SALES, employee=self.hr_b)

    def as_user(self, user, fn, *a, **k):
        frappe.set_user(user)
        try:
            return fn(*a, **k)
        finally:
            frappe.set_user("Administrator")

    def comment(self, goal, text="hello"):
        doc = frappe.get_doc({"doctype": "Comment", "comment_type": "Comment", "reference_doctype": "Individual Goal",
                              "reference_name": goal.name, "content": text})
        doc.insert(ignore_permissions=True)
        return doc.name

    # ── M1 ──
    def test_alv746_m1_hr_of_company_a_is_refused_the_goals_of_a_company_b_employee(self):
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.hr_user, hr_api.get_employee_goals_for_manager, self.hr_b)

    def test_alv746_m1_hr_of_company_a_still_reads_company_a_and_a_direct_report_still_works(self):
        out = self.as_user(self.hr_user, hr_api.get_employee_goals_for_manager, self.emp)
        self.assertIn(self.goal_a.name, [g["name"] for g in out["goals"]])
        out = self.as_user(self.mgr_user, hr_api.get_employee_goals_for_manager, self.emp)
        self.assertIn(self.goal_a.name, [g["name"] for g in out["goals"]])

    def test_alv746_m1_hr_with_no_scope_gets_nothing(self):
        out = self.as_user(self.noscope_user, hr_api.get_employee_goals_for_manager, self.emp)
        self.assertEqual(out["goals"], [])

    # ── M2, portal ──
    def test_alv746_m2_hr_of_company_a_cannot_read_or_add_a_comment_on_a_company_b_goal(self):
        self.comment(self.goal_b, "secret")
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.hr_user, hr_api.get_goal_comments, self.goal_b.name)
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.hr_user, hr_api.add_goal_comment, self.goal_b.name, "planted")
        self.assertEqual(frappe.db.count("Comment", {"reference_name": self.goal_b.name, "content": "planted"}), 0)

    def test_alv746_m2_hr_of_company_a_reads_and_adds_on_a_company_a_goal_and_a_direct_report_still_can(self):
        self.comment(self.goal_a, "seen")
        out = self.as_user(self.hr_user, hr_api.get_goal_comments, self.goal_a.name)
        self.assertEqual([c["content"] for c in out["comments"]], ["seen"])
        self.as_user(self.hr_user, hr_api.add_goal_comment, self.goal_a.name, "from hr")
        self.as_user(self.mgr_user, hr_api.add_goal_comment, self.goal_a.name, "from manager")
        out = self.as_user(self.mgr_user, hr_api.get_goal_comments, self.goal_a.name)
        self.assertEqual(len(out["comments"]), 3)

    def test_alv746_m2_a_goal_that_does_not_exist_is_refused_for_hr(self):
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.hr_user, hr_api.get_goal_comments, "GD-IG-NO-SUCH-GOAL")

    # ── M2, REST ──
    def test_alv746_m2_a_system_manager_who_is_hr_of_company_a_lists_company_a_goal_comments_only(self):
        smhr = _user("s190.smhr2", ("System Manager", "HR Manager", "Employee"))
        _employee("S190SmHr2", company=self.company_a, user=smhr)
        frappe.db.delete("User Permission", {"user": smhr})
        frappe.get_doc({"doctype": "User Permission", "user": smhr, "allow": "Company",
                        "for_value": self.company_a}).insert(ignore_permissions=True)
        ca, cb = self.comment(self.goal_a), self.comment(self.goal_b)
        other = frappe.get_doc({"doctype": "Comment", "comment_type": "Comment", "reference_doctype": "Employee",
                                "reference_name": self.hr_b, "content": "not a goal"}).insert(ignore_permissions=True)

        def listed(user):
            frappe.set_user(user)
            try:
                return set(frappe.get_list("Comment", filters={"name": ["in", [ca, cb, other.name]]}, pluck="name"))
            finally:
                frappe.set_user("Administrator")

        self.assertEqual(listed(smhr), {ca, other.name})   # not B's goal comment; every other doctype unchanged
        self.assertEqual(listed("Administrator"), {ca, cb, other.name})
        self.assertEqual(listed(self.sm_user), {ca, cb, other.name})
        frappe.set_user(smhr)
        try:
            frappe.get_doc("Comment", ca).check_permission("read")
            with self.assertRaises(frappe.PermissionError):
                frappe.get_doc("Comment", cb).check_permission("read")
        finally:
            frappe.set_user("Administrator")
        frappe.db.delete("User Permission", {"user": smhr})


class TestHrWhoIsAlsoSystemManager(Base178):
    """Round 3 (security R2-1): an HR login that is also System Manager is held to its Company permissions."""

    as_user = TestPortalGoalDoors.as_user
    comment = TestPortalGoalDoors.comment

    def setUp(self):
        super().setUp()
        self.goal_a = self.goal("Company A work", self.SALES)
        self.goal_b = self.goal("Company B work", self.SALES, employee=self.hr_b)
        self.smhr = _user("s190.smhr3", ("System Manager", "HR Manager", "Employee"))
        _employee("S190SmHr3", company=self.company_a, user=self.smhr)
        frappe.db.delete("User Permission", {"user": self.smhr})
        frappe.get_doc({"doctype": "User Permission", "user": self.smhr, "allow": "Company",
                        "for_value": self.company_a}).insert(ignore_permissions=True)

    def tearDown(self):
        frappe.db.delete("User Permission", {"user": self.smhr})
        super().tearDown()

    def test_alv746_r21_hr_plus_system_manager_of_company_a_is_refused_company_b_in_all_three_calls(self):
        self.comment(self.goal_b, "secret")
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.smhr, hr_api.get_employee_goals_for_manager, self.hr_b)
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.smhr, hr_api.get_goal_comments, self.goal_b.name)
        with self.assertRaises(frappe.PermissionError):
            self.as_user(self.smhr, hr_api.add_goal_comment, self.goal_b.name, "planted")
        self.assertEqual(frappe.db.count("Comment", {"reference_name": self.goal_b.name, "content": "planted"}), 0)

    def test_alv746_r21_hr_plus_system_manager_of_company_a_still_reads_and_adds_for_company_a(self):
        self.comment(self.goal_a, "seen")
        out = self.as_user(self.smhr, hr_api.get_employee_goals_for_manager, self.emp)
        self.assertIn(self.goal_a.name, [g["name"] for g in out["goals"]])
        self.as_user(self.smhr, hr_api.add_goal_comment, self.goal_a.name, "from smhr")
        out = self.as_user(self.smhr, hr_api.get_goal_comments, self.goal_a.name)
        self.assertEqual(len(out["comments"]), 2)
