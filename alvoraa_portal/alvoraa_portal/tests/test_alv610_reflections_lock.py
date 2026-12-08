"""ALV-610: the employee's own words lock once the self-review is sent.

A send-back (return_for_revision) puts the stage back to Employee Review, which
opens them again. Synthetic people only, tagged by the _Team fixture.
"""

import frappe

from alvoraa_portal.tests.test_review_copies_010d import _Team

LOCKED = ("Manager Review", "Employee Final Review", "HR Review", "Completed")


class TestAlv610ReflectionsLock(_Team):
	def _reflections(self, ap):
		return frappe.db.get_value("Appraisal", ap, "reflections")

	def _plan(self, ap):
		return frappe.db.get_value("Alvoraa Appraisal Extension", ap, "next_period_goals_text")

	def test_self_assessment_is_refused_after_the_self_review_is_sent(self):
		import alvoraa_portal.goals_api as goals_api

		for stage in LOCKED:
			ap = self._review_of(self.subject, stage)
			before = self._reflections(ap)
			self._as(self.subject_user)
			with self.assertRaises(frappe.ValidationError, msg=stage):
				goals_api.save_self_assessment(ap, "<p>changed late</p>")
			frappe.set_user("Administrator")
			self.assertEqual(self._reflections(ap), before, stage)

	def test_save_reflections_is_refused_after_the_self_review_is_sent(self):
		import alvoraa_portal.performance_api as performance_api

		for stage in LOCKED:
			ap = self._review_of(self.subject, stage)
			before = self._reflections(ap)
			self._as(self.subject_user)
			with self.assertRaises(frappe.ValidationError, msg=stage):
				performance_api.save_reflections(ap, "<p>changed late</p>")
			frappe.set_user("Administrator")
			self.assertEqual(self._reflections(ap), before, stage)

	def test_employee_plan_is_refused_after_send_but_the_managers_is_not(self):
		import alvoraa_portal.performance_api as performance_api

		ap = self._review_of(self.subject, "Manager Review")
		self._as(self.subject_user)
		with self.assertRaises(frappe.ValidationError):
			performance_api.save_forward_planning(ap, "changed late")
		frappe.set_user("Administrator")
		self.assertNotEqual(self._plan(ap), "changed late")
		# The stage check is for the employee's own words only.
		self._as(self.manager_user)
		performance_api.save_forward_planning(ap, "manager plan")
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Alvoraa Appraisal Extension", ap, "manager_next_period_goals_text"),
		                 "manager plan")

	def test_a_send_back_opens_the_words_again(self):
		import alvoraa_portal.goals_api as goals_api
		import alvoraa_portal.performance_api as performance_api

		ap = self._review_of(self.subject, "Manager Review")
		self._as(self.manager_user)
		performance_api.return_for_revision(ap, "please add detail")
		self._as(self.subject_user)
		goals_api.save_self_assessment(ap, "<p>after send-back</p>")
		performance_api.save_forward_planning(ap, "plan after send-back")
		frappe.set_user("Administrator")
		self.assertEqual(self._reflections(ap), "<p>after send-back</p>")

	def test_the_first_save_works_when_no_review_record_exists_yet(self):
		import alvoraa_portal.goals_api as goals_api

		ap = self._review_of(self.subject, "Not Started")
		frappe.db.delete("Alvoraa Appraisal Extension", {"name": ap})
		self._as(self.subject_user)
		goals_api.save_self_assessment(ap, "<p>first words</p>")
		frappe.set_user("Administrator")
		self.assertEqual(self._reflections(ap), "<p>first words</p>")
