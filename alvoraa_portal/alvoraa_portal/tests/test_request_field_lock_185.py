"""Slice 185 (ALV-701): the HR proof-checker fields on an Attendance Request are for HR.

An employee reads their own requests through `get_list` and `/api/resource`; those must not carry who checked the proof,
when, or which file. Fixtures are the slice 103 ones (one employee with a login, an HR Manager). Synthetic people only.
"""

import frappe
from frappe.tests.utils import FrappeTestCase  # noqa: F401
from frappe.permissions import add_permission, update_permission_property

from alvoraa_portal import attendance_levels as lv
from alvoraa_portal import held_day
from alvoraa_portal.tests.test_attendance_proof_103 import ProofCase, setUpModule  # noqa: F401

REQUEST = "Attendance Request"
HR_FIELDS = ("alvoraa_proof_verified_by", "alvoraa_proof_verified_on", "alvoraa_proof_file")
HR_ROLES = ("HR Manager", "HR User", "System Manager")


class FieldLock(ProofCase):
	def verified_request(self):
		name = self.own()
		frappe.db.set_value(REQUEST, name, {"alvoraa_proof_verified_by": self.hr,
		                                    "alvoraa_proof_verified_on": "2026-12-09 10:00:00",
		                                    "alvoraa_proof_file": "file-abc"}, update_modified=False)
		return name

	def read_as(self, user, fields=HR_FIELDS, **kw):
		frappe.set_user(user)
		try:
			return frappe.get_list(REQUEST, fields=["name", *fields], **kw)
		finally:
			frappe.set_user("Administrator")

	def test_t1_the_employee_gets_none_of_the_three_fields_in_a_list(self):
		name = self.verified_request()
		rows = self.read_as(self.emp_user, filters={"name": name})
		self.assertEqual([r.name for r in rows], [name], "the employee still reads their own request")
		for f in HR_FIELDS:
			self.assertNotIn(f, rows[0], f)

	def test_t2_a_single_document_read_drops_them_too(self):
		"""`/api/resource/<doctype>/<name>` is `get_doc` then `apply_fieldlevel_read_permissions` (frappe/api/v1.py)."""
		name = self.verified_request()
		frappe.set_user(self.emp_user)
		try:
			doc = frappe.get_doc(REQUEST, name)
			doc.check_permission("read")
			doc.apply_fieldlevel_read_permissions()
		finally:
			frappe.set_user("Administrator")
		for f in HR_FIELDS:
			self.assertIsNone(doc.get(f), f)

	def test_t3_the_employee_cannot_ask_who_checked_by_filtering(self):
		name = self.verified_request()
		try:
			rows = self.read_as(self.emp_user, fields=(), filters={"name": name, "alvoraa_proof_verified_by": self.hr})
		except (frappe.PermissionError, frappe.ValidationError):
			return
		self.assertEqual(rows, [], "a filter on the HR field must not match for the employee")

	def test_t4_migrate_sets_the_level_and_the_rows_once_and_changes_nothing_else(self):
		def level0():
			return sorted((r.role, r.read, r.write, r.submit) for r in frappe.get_all(
				"Custom DocPerm", filters={"parent": REQUEST, "permlevel": 0}, fields=["role", "read", "write", "submit"]))
		before = level0()
		held_day.after_migrate()
		held_day.after_migrate()
		for f in HR_FIELDS:
			self.assertEqual(frappe.db.get_value("Custom Field", {"dt": REQUEST, "fieldname": f}, "permlevel"), 1, f)
		rows = frappe.get_all("Custom DocPerm", filters={"parent": REQUEST, "permlevel": 1}, fields=["role", "read", "write"])
		roles = sorted(r.role for r in rows)
		self.assertEqual(roles, sorted(set(roles)), "one level-1 row per role, no duplicates")
		for role in HR_ROLES:
			self.assertIn(role, roles)
		self.assertNotIn("Employee", roles)
		self.assertFalse(any(r.write for r in rows), "read only at level 1")
		self.assertEqual(level0(), before, "the level-0 rows are exactly as they were")
		frappe.db.commit()

	def test_t5_hr_roles_and_a_role_given_submit_still_get_the_fields(self):
		held_day.after_migrate()
		name = self.verified_request()
		self.assertIn(self.hr, frappe.get_all("Has Role", filters={"role": "HR Manager"}, pluck="parent"))
		rows = self.read_as(self.hr, filters={"name": name})
		self.assertEqual(rows[0].get("alvoraa_proof_verified_by"), self.hr)
		# A tenant-granted approver (as DTC's Location Manager): read and submit at level 0.
		role = "S185 Approver"
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role}).insert(ignore_permissions=True)
		user = "s185.approver@example.com"
		if not frappe.db.exists("User", user):
			frappe.get_doc({"doctype": "User", "email": user, "first_name": "Approver", "send_welcome_email": 0}).insert(ignore_permissions=True)
		frappe.get_doc("User", user).add_roles(role)
		add_permission(REQUEST, role, 0)
		update_permission_property(REQUEST, role, 0, "submit", 1, validate=False)
		try:
			held_day.after_migrate()
			frappe.clear_cache(user=user)
			rows = self.read_as(user, filters={"name": name})
			self.assertEqual(rows[0].get("alvoraa_proof_verified_by"), self.hr)
		finally:
			frappe.db.delete("Custom DocPerm", {"parent": REQUEST, "role": role})
			frappe.db.delete("Has Role", {"role": role})
			frappe.db.delete("Has Role", {"parent": user})
			frappe.db.delete("User", {"name": user})
			frappe.db.delete("Role", {"name": role})
			frappe.clear_cache(doctype=REQUEST)
			frappe.db.commit()

	def test_t6_an_employee_hand_edit_of_a_locked_field_is_put_back(self):
		name = self.verified_request()
		frappe.set_user(self.emp_user)
		try:
			doc = frappe.get_doc(REQUEST, name)
			doc.set("alvoraa_proof_verified_by", self.emp_user)
			doc.set("alvoraa_proof_verified_on", "2026-12-10 10:00:00")
			doc.save()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(REQUEST, name, "alvoraa_proof_verified_by"), self.hr)
		self.assertEqual(str(frappe.db.get_value(REQUEST, name, "alvoraa_proof_verified_on")), "2026-12-09 10:00:00")

	def test_t7_the_manager_proof_fields_still_reach_the_employee(self):
		"""Deliberately NOT locked (decision D1): `clear_is_valid` reads them from the employee's own list."""
		name = self.own()
		frappe.db.set_value(REQUEST, name, {"alvoraa_mgr_proof_by": self.hr}, update_modified=False)
		rows = self.read_as(self.emp_user, fields=("alvoraa_mgr_proof_by",), filters={"name": name})
		self.assertEqual(rows[0].get("alvoraa_mgr_proof_by"), self.hr)
