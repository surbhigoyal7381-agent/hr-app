"""ALV-602: while a review is in "Not Started" or "Employee Review", nobody but its
own employee opens it through get_appraisal_extension or get_team_appraisal (PRIV-2).

The review's own employee still gets it. From Manager Review on, the manager and
HR in the line get it as before. Synthetic people, made by the _Team fixture.
"""

import frappe

from alvoraa_portal.tests.test_review_copies_010d import _Team

DRAFT = ("Not Started", "Employee Review")
SENT = ("Manager Review", "Employee Final Review")
NOT_SENT = "has not been sent yet"


class TestAlv602StageLock(_Team):
	def _pa(self):
		import alvoraa_portal.performance_api as pa

		return pa

	def _call(self, user, fn):
		self._as(user)
		try:
			return fn()
		finally:
			frappe.set_user("Administrator")

	def _refused(self, user, fn):
		with self.assertRaises(frappe.PermissionError) as ctx:
			self._call(user, fn)
		return str(ctx.exception)

	def _reviews(self, stage):
		"""One review of the manager's report, and one of the HR manager's report."""
		report = self._review_of(self.subject, stage)
		hr_report = self._review_of(self.hr_report, stage)
		cycle = frappe.db.get_value("Appraisal", report, "appraisal_cycle")
		hr_cycle = frappe.db.get_value("Appraisal", hr_report, "appraisal_cycle")
		return report, cycle, hr_report, hr_cycle

	def test_manager_is_refused_both_calls_in_the_draft_stages(self):
		pa = self._pa()
		for stage in DRAFT:
			ap, cycle, _hr_ap, _hr_cycle = self._reviews(stage)
			msg = self._refused(self.manager_user, lambda: pa.get_appraisal_extension(ap))
			self.assertIn(NOT_SENT, msg, stage)
			msg = self._refused(self.manager_user, lambda: pa.get_team_appraisal(self.subject, cycle))
			self.assertIn(NOT_SENT, msg, stage)

	def test_hr_in_the_line_is_refused_both_calls_in_the_draft_stages(self):
		pa = self._pa()
		for stage in DRAFT:
			_ap, _cycle, hr_ap, hr_cycle = self._reviews(stage)
			msg = self._refused(self.hr_boss_user, lambda: pa.get_appraisal_extension(hr_ap))
			self.assertIn(NOT_SENT, msg, stage)
			msg = self._refused(self.hr_boss_user, lambda: pa.get_team_appraisal(self.hr_report, hr_cycle))
			self.assertIn(NOT_SENT, msg, stage)

	def test_hr_outside_the_line_is_still_refused_in_the_draft_stages(self):
		pa = self._pa()
		for stage in DRAFT:
			ap, cycle, _hr_ap, _hr_cycle = self._reviews(stage)
			self._refused(self.hr_user, lambda: pa.get_appraisal_extension(ap))
			self._refused(self.hr_user, lambda: pa.get_team_appraisal(self.subject, cycle))

	def test_the_employee_still_gets_their_own_review_in_the_draft_stages(self):
		pa = self._pa()
		for stage in DRAFT:
			ap, _cycle, _hr_ap, _hr_cycle = self._reviews(stage)
			ext = self._call(self.subject_user, lambda: pa.get_appraisal_extension(ap))
			self.assertEqual(ap, ext["appraisal"], stage)
			own_ap = self._review_of(self.hr_subject, stage)
			own_cycle = frappe.db.get_value("Appraisal", own_ap, "appraisal_cycle")
			got = self._call(self.hr_subject_user, lambda: pa.get_team_appraisal(self.hr_subject, own_cycle))
			self.assertEqual(own_ap, got["appraisal"]["name"], stage)

	def test_manager_and_hr_in_the_line_still_get_it_once_it_is_sent(self):
		pa = self._pa()
		for stage in SENT:
			ap, cycle, hr_ap, hr_cycle = self._reviews(stage)
			self.assertEqual(ap, self._call(self.manager_user, lambda: pa.get_appraisal_extension(ap))["appraisal"], stage)
			self.assertEqual(
				ap, self._call(self.manager_user, lambda: pa.get_team_appraisal(self.subject, cycle))["appraisal"]["name"], stage)
			self.assertEqual(hr_ap, self._call(self.hr_boss_user, lambda: pa.get_appraisal_extension(hr_ap))["appraisal"], stage)
			self.assertEqual(
				hr_ap, self._call(self.hr_boss_user, lambda: pa.get_team_appraisal(self.hr_report, hr_cycle))["appraisal"]["name"], stage)
