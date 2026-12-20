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
        # System Manager + HR Manager with NO Company permission at all, and two-company HR (the "CXO" shape)
        self.noscope_user = _user("s190.smnoscope", ("System Manager", "HR Manager"))
        frappe.db.delete("User Permission", {"user": self.noscope_user})
        self.both_user = _user("s190.smboth", ("System Manager", "HR Manager"))
        frappe.db.delete("User Permission", {"user": self.both_user})
        for company in (self.company_a, self.company_b):
            frappe.get_doc({"doctype": "User Permission", "user": self.both_user, "allow": "Company",
                            "for_value": company}).insert(ignore_permissions=True)
        self.goal_a = self.goal("Company A work", self.SALES)
        self.kpi_a = self.measure(self.goal_a, "Company A measure", 10)
        self.goal_b = self.goal("Company B work", self.SALES, employee=self.hr_b)
        self.kpi_b = self.measure(self.goal_b, "Company B measure", 10)
        for doctype, name in (("Individual Goal", self.goal_a.name), ("Individual Goal", self.goal_b.name),
                              ("KPI", self.kpi_a.name), ("KPI", self.kpi_b.name)):
            doc = frappe.get_doc(doctype, name)
            doc.target_value = 55
            doc.flags.ignore_permissions = True
            doc.save(ignore_version=False)   # Frappe skips Version rows while tests run, unless told not to
        self.versions = {name: frappe.db.get_value("Version", {"ref_doctype": dt, "docname": name}, "name")
                         for dt, name in (("Individual Goal", self.goal_a.name), ("Individual Goal", self.goal_b.name),
                                          ("KPI", self.kpi_a.name), ("KPI", self.kpi_b.name))}

    def tearDown(self):
        frappe.db.delete("User Permission", {"user": ["in", [self.smhr_user, self.noscope_user, self.both_user]]})
        super().tearDown()

    def listed(self, user):
        frappe.set_user(user)
        try:
            return set(frappe.get_list("Version", filters={"name": ["in", [v for v in self.versions.values() if v]]},
                                       pluck="name"))
        finally:
            frappe.set_user("Administrator")

    def test_alv713_probe_a_system_manager_who_is_hr_of_company_a_reads_company_a_history_only(self):
        a, ka = self.versions[self.goal_a.name], self.versions[self.kpi_a.name]
        self.assertTrue(a and ka and self.versions[self.goal_b.name] and self.versions[self.kpi_b.name])
        # A's objective and A's measure are readable; B's objective and B's measure are not
        self.assertEqual(self.listed(self.smhr_user), {a, ka})

    def test_alv713_a_system_manager_who_is_hr_with_no_company_permission_reads_no_goal_history(self):
        self.assertEqual(self.listed(self.noscope_user), set())
        frappe.set_user(self.noscope_user)
        try:
            with self.assertRaises(frappe.PermissionError):
                frappe.get_doc("Version", self.versions[self.goal_a.name]).check_permission("read")
        finally:
            frappe.set_user("Administrator")

    def test_alv713_hr_with_permission_on_both_companies_reads_the_history_of_both(self):
        self.assertEqual(self.listed(self.both_user), set(self.versions.values()))

    def test_alv713_administrator_and_a_system_manager_with_no_hr_role_read_all_history(self):
        everything = set(self.versions.values())
        self.assertEqual(self.listed("Administrator"), everything)
        self.assertEqual(self.listed(self.sm_user), everything)

    def test_alv713_opening_one_version_of_another_company_is_refused(self):
        frappe.set_user(self.smhr_user)
        try:
            frappe.get_doc("Version", self.versions[self.goal_a.name]).check_permission("read")
            frappe.get_doc("Version", self.versions[self.kpi_a.name]).check_permission("read")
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
