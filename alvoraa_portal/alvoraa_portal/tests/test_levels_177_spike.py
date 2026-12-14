"""Slice 177. Spike tests, then the scope check they asked for.

AC-44: a line manager who holds only the Employee role opens a direct report's proof through
`open_evidence`, and it is logged. AC-70 mechanism: `flags.ignore_permissions` plus `submit()` by that
manager writes the corrected Attendance. The first FAILED before the clause in `open_evidence` existed.
"""

import frappe

from alvoraa_portal import attendance_levels as lv
from alvoraa_portal import expense_evidence
from alvoraa_portal.tests import test_attendance_proof_103 as p103
from alvoraa_portal.tests import test_punch_fix_087 as base

REQUEST = "Attendance Request"
LOG = "Alvoraa Photo Access Log"


def setUpModule():
	base.setUpModule()
	lv.install_fields()
	frappe.clear_cache(doctype=REQUEST)


class Spike(p103.ProofCase):
	def setUp(self):
		# Existing code on this path commits (proof bulk-approve, evidence files, settings save). A commit takes the
		# test's employees, users and requests out of the rollback and leaves them for the next file: 13 drafts a
		# run were seen left behind. Stub it for the whole test, as test_attendance_correction does for one.
		from unittest.mock import patch

		stub = patch("frappe.db.commit")
		stub.start()
		self.addCleanup(stub.stop)
		super().setUp()
		self.mgr_user = self.h._login("mgr", ())
		self.mgr = self.h._employee("Mgr", self.mgr_user)
		frappe.db.set_value("Employee", self.emp, "reports_to", self.mgr)
		self.col_user = self.h._login("col", ())
		self.h._employee("Col", self.col_user)
		self.addCleanup(self._rule, None)

	def _rule(self, value):
		frappe.db.set_default(lv.RULE_KEY, value or "")

	def _request_with_file(self, rule="manager_then_hr"):
		self._rule(rule)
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

	def opens(self, user, name):
		frappe.set_user(user)
		try:
			expense_evidence.open_evidence(kind="dayfix", parent=name)
			return True
		except frappe.PermissionError:
			return False
		finally:
			frappe.set_user("Administrator")

	def test_the_stamp_is_written(self):
		name, _ = self._request_with_file()
		self.assertEqual(frappe.db.get_value(REQUEST, name, lv.F_RULE), "Manager then HR")

	def test_manager_with_only_the_employee_role_opens_a_reports_proof_and_it_is_logged(self):
		self.assertEqual(set(frappe.get_roles(self.mgr_user)) & {"HR Manager", "HR User", "System Manager"}, set())
		name, _ = self._request_with_file()
		before = frappe.db.count(LOG, {"viewed_by": self.mgr_user, "reference_name": name})
		self.assertTrue(self.opens(self.mgr_user, name))
		self.assertEqual(frappe.db.count(LOG, {"viewed_by": self.mgr_user, "reference_name": name}), before + 1)

	def test_a_colleague_cannot_open_it(self):
		name, _ = self._request_with_file()
		self.assertFalse(self.opens(self.col_user, name))

	def test_a_former_manager_cannot_open_it(self):
		name, _ = self._request_with_file()
		frappe.db.set_value("Employee", self.emp, "reports_to", None)
		self.assertFalse(self.opens(self.mgr_user, name))

	def test_a_disabled_manager_cannot_open_it(self):
		name, _ = self._request_with_file()
		frappe.db.set_value("User", self.mgr_user, "enabled", 0)
		self.assertFalse(self.opens(self.mgr_user, name))

	def test_a_left_manager_cannot_open_it(self):
		name, _ = self._request_with_file()
		frappe.db.set_value("Employee", self.mgr, "status", "Left")
		self.assertFalse(self.opens(self.mgr_user, name))

	def test_a_request_with_no_stamp_is_refused(self):
		name, _ = self._request_with_file(rule=None)
		self.assertFalse(frappe.db.get_value(REQUEST, name, lv.F_RULE))
		self.assertFalse(self.opens(self.mgr_user, name))

	def test_a_request_stamped_hr_only_is_refused(self):
		name, _ = self._request_with_file(rule="hr_only")
		self.assertEqual(frappe.db.get_value(REQUEST, name, lv.F_RULE), "HR only")
		self.assertFalse(self.opens(self.mgr_user, name))

	def test_manager_submit_with_the_skip_flag_writes_the_attendance(self):
		name, day = self._request_with_file()
		frappe.set_user(self.mgr_user)
		try:
			doc = frappe.get_doc(REQUEST, name, for_update=True)
			self.assertFalse(doc.has_permission("submit"))
			doc.flags.ignore_permissions = True
			# `before_submit` (attendance_levels) now refuses a non-HR submit; the manager's own approval
			# passes it with the one flag `_approve_as_manager` sets after its gates.
			with self.assertRaises(frappe.PermissionError):
				doc.submit()
			doc = frappe.get_doc(REQUEST, name, for_update=True)
			doc.flags.ignore_permissions = True
			doc.flags.level_one_approval = True
			doc.submit()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(REQUEST, name, "docstatus"), 1)
		att = frappe.db.get_value("Attendance", {"employee": self.emp, "attendance_date": day, "docstatus": 1},
		                          ["status", "attendance_request"], as_dict=True)
		self.assertEqual(att.attendance_request, name)
		self.assertEqual(att.status, "Work From Home")
