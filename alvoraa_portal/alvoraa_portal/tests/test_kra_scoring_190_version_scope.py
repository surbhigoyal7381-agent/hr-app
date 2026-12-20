"""Slice 190 (ALV-713): the change history (Version rows) of an objective or measure follows the goal's company.

The probe on 20 Dec showed the leak: a System Manager who is also HR for Company A read Company B's history.
A System Manager who is also HR for one company must not read another company's objective history.
"""

import frappe

from alvoraa_portal.tests.test_kra_scoring_178 import Base178
from alvoraa_portal.tests.test_portal_security_010 import _employee, _user


class TestVersionScope(Base178):
    def setUp(self):
        super().setUp()
        self.smhr_user = _user("s190.smhr", ("System Manager", "HR Manager", "Employee"))
        _employee("S190SmHr", company=self.company_a, user=self.smhr_user)
        frappe.db.delete("User Permission", {"user": self.smhr_user})
        frappe.get_doc({"doctype": "User Permission", "user": self.smhr_user, "allow": "Company",
                        "for_value": self.company_a}).insert(ignore_permissions=True)
        self.goal_a = self.goal("Company A work", self.SALES)
        self.goal_b = self.goal("Company B work", self.SALES, employee=self.hr_b)
        self.kpi_b = self.measure(self.goal_b, "Company B measure", 10)
        for doctype, name in (("Individual Goal", self.goal_a.name), ("Individual Goal", self.goal_b.name),
                              ("KPI", self.kpi_b.name)):
            doc = frappe.get_doc(doctype, name)
            doc.target_value = 55
            doc.flags.ignore_permissions = True
            doc.save(ignore_version=False)   # Frappe skips Version rows while tests run, unless told not to
        self.versions = {name: frappe.db.get_value("Version", {"ref_doctype": dt, "docname": name}, "name")
                         for dt, name in (("Individual Goal", self.goal_a.name), ("Individual Goal", self.goal_b.name),
                                          ("KPI", self.kpi_b.name))}

    def tearDown(self):
        frappe.db.delete("User Permission", {"user": self.smhr_user})
        super().tearDown()

    def listed(self, user):
        frappe.set_user(user)
        try:
            return set(frappe.get_list("Version", filters={"name": ["in", [v for v in self.versions.values() if v]]},
                                       pluck="name"))
        finally:
            frappe.set_user("Administrator")

    def test_alv713_probe_a_system_manager_who_is_hr_of_company_a_reads_company_a_history_only(self):
        a, b, k = (self.versions[n] for n in (self.goal_a.name, self.goal_b.name, self.kpi_b.name))
        self.assertEqual(self.listed(self.smhr_user), {a})   # not B's objective, not B's measure

    def test_alv713_administrator_and_a_system_manager_with_no_hr_role_read_all_history(self):
        everything = set(self.versions.values())
        self.assertEqual(self.listed("Administrator"), everything)
        self.assertEqual(self.listed(self.sm_user), everything)

    def test_alv713_opening_one_version_of_another_company_is_refused(self):
        frappe.set_user(self.smhr_user)
        try:
            frappe.get_doc("Version", self.versions[self.goal_a.name]).check_permission("read")
            for other in (self.goal_b.name, self.kpi_b.name):
                with self.assertRaises(frappe.PermissionError):
                    frappe.get_doc("Version", self.versions[other]).check_permission("read")
        finally:
            frappe.set_user("Administrator")

    def test_alv713_pin_hr_with_no_system_manager_role_still_has_no_version_door_at_all(self):
        frappe.set_user(self.hr_user)
        try:
            with self.assertRaises(frappe.PermissionError):
                frappe.get_list("Version", filters={"ref_doctype": "Individual Goal"})
        finally:
            frappe.set_user("Administrator")

    def test_alv713_a_system_manager_with_no_hr_role_still_reads_the_history_of_a_deleted_goal(self):
        frappe.db.delete("Individual Goal", {"name": self.goal_b.name})
        self.assertIn(self.versions[self.goal_b.name], self.listed(self.sm_user))
