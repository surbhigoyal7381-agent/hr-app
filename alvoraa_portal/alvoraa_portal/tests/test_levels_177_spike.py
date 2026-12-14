"""Slice 177, the two spike tests that settle the two unknowns before any other code.

AC-44: can a line manager who holds only the Employee role open a direct report's proof
file through `open_evidence`?
AC-70 (mechanism): does `flags.ignore_permissions = True` plus `submit()`, run by that same
manager, write the corrected Attendance row and run every `before_submit` hook?
"""

import unittest

import frappe

from alvoraa_portal import expense_evidence
from alvoraa_portal.tests import test_attendance_proof_103 as p103
from alvoraa_portal.tests import test_punch_fix_087 as base

REQUEST = "Attendance Request"


def setUpModule():
	base.setUpModule()


class Spike(p103.ProofCase):
	def setUp(self):
		super().setUp()
		self.mgr_user = self.h._login("mgr", ())
		self.mgr = self.h._employee("Mgr", self.mgr_user)
		frappe.db.set_value("Employee", self.emp, "reports_to", self.mgr)
		self.col_user = self.h._login("col", ())
		self.h._employee("Col", self.col_user)

	def _request_with_file(self):
		day = self.ord_day()
		frappe.set_user(self.emp_user)
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": day, "to_date": day,
			                      "reason": "Work From Home", "explanation": "x",
			                      "alvoraa_review_status": "Waiting"}).insert()
		finally:
			frappe.set_user("Administrator")
		self.attach(doc.name)
		return doc.name, day

	@unittest.expectedFailure
	def test_manager_with_only_the_employee_role_opens_a_reports_proof(self):
		"""RESULT 14 Dec 2026: FAILS. Frappe's User Permission on Employee (the manager's own record)
		refuses the read of a report's Attendance Request, so `open_evidence` says "You cannot open
		that file." The role itself has read. Remove expectedFailure when the scope check for direct
		reports (OPS-4) is built."""
		self.assertEqual(set(frappe.get_roles(self.mgr_user)) & {"HR Manager", "HR User", "System Manager"}, set())
		name, _ = self._request_with_file()
		frappe.set_user(self.mgr_user)
		try:
			expense_evidence.open_evidence(kind="dayfix", parent=name)
			self.assertEqual(frappe.local.response.type, "download")
		finally:
			frappe.set_user("Administrator")

	def test_a_colleague_cannot_open_it(self):
		name, _ = self._request_with_file()
		frappe.set_user(self.col_user)
		try:
			with self.assertRaises(frappe.PermissionError):
				expense_evidence.open_evidence(kind="dayfix", parent=name)
		finally:
			frappe.set_user("Administrator")

	def test_manager_submit_with_the_skip_flag_writes_the_attendance(self):
		name, day = self._request_with_file()
		frappe.set_user(self.mgr_user)
		try:
			doc = frappe.get_doc(REQUEST, name, for_update=True)
			self.assertFalse(doc.has_permission("submit"))
			doc.flags.ignore_permissions = True
			doc.submit()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(REQUEST, name, "docstatus"), 1)
		att = frappe.db.get_value("Attendance", {"employee": self.emp, "attendance_date": day, "docstatus": 1},
		                          ["status", "attendance_request"], as_dict=True)
		self.assertEqual(att.attendance_request, name)
		self.assertEqual(att.status, "Work From Home")
		self.assertEqual(frappe.db.get_value(REQUEST, name, "alvoraa_review_status"), "Approved")
