"""ALV-603 security fix M-1: an employee's autosaved draft leaves no Desk history.

The page now saves at every 2-second pause. A sentence typed and deleted before
sending must not sit in the form history that a line manager with an HR role can
open. Frappe writes no Version row while tests run, so the test turns that off
(frappe.in_test = False) to be able to fail: with it off, a save that is not told
to skip history writes a row.
"""

import json
from unittest.mock import patch

import frappe

from alvoraa_portal.tests.test_review_copies_010d import _row_for
from alvoraa_portal.tests.test_review_screens_010d import _Screens


def _versions(appraisal):
	return frappe.get_all("Version", filters={"ref_doctype": "Alvoraa Appraisal Extension", "docname": appraisal})


class TestAlv603DraftsLeaveNoHistory(_Screens):
	def test_employee_draft_writes_no_version_row_but_a_manager_save_still_does(self):
		import alvoraa_portal.performance_api as pa

		r = self._review()
		row = _row_for(self._ext(r.ap), r.alone).name
		before = len(_versions(r.ap))

		self._as(self.subject_user)
		with patch.object(frappe, "in_test", False):
			pa.save_review_page(r.ap, "past-objectives", json.dumps({"kpis": {row: {"self_comment": "DRAFT-ALV603-ONE"}}}))
			pa.save_review_page(r.ap, "past-objectives", json.dumps({"kpis": {row: {"self_comment": ""}}}))
		frappe.set_user("Administrator")
		self.assertEqual(len(_versions(r.ap)), before, "an employee's draft must leave no Version row")

		# The positive control: a manager's save in Manager Review still keeps history.
		self._set_status(r.ap, "Manager Review")
		self._as(self.manager_user)
		with patch.object(frappe, "in_test", False):
			pa.save_manager_review(r.ap, "manager words ALV603")
		frappe.set_user("Administrator")
		self.assertGreater(len(_versions(r.ap)), before, "a manager's save keeps its history")
