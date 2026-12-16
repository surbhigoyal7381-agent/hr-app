"""ALV-666: the goal form's KRA list loads, and it offers the same KRAs as the "My role" card.

Before: the portal asked `alvoraa_portal.performance_api.kra_api.get_my_kras` (no such method, HTTP 417, swallowed),
and the server read only the person's latest appraisal template, so a role whose KRAs sit on the Designation
showed them on the card while the goal form offered none, and an old template from another role could be offered.
"""

import os
import re

import frappe

from alvoraa_portal import kra_api, my_profile
from alvoraa_portal.tests.test_role_card_097a import KRAS, R1, R2, TEMPLATE, _Base, _template

OTHER = "S097 Template Other"
OTHER_KRAS = ("S097 Old Role KRA",)


class TestTheGoalFormKras666(_Base):
	def _form(self):
		frappe.set_user(self.emp_user)
		return kra_api.get_my_kras()

	def test_a_role_with_kras_on_its_designation_offers_them_with_no_appraisal_at_all(self):
		got = self._form()
		self.assertTrue(got["available"])
		self.assertEqual([k["title"] for k in got["kras"]], list(KRAS))
		self.assertEqual([k["kra"] for k in got["kras"]], list(KRAS), "the form needs the KRA id to link a goal")

	def test_the_role_template_wins_over_an_appraisal_with_another_template(self):
		_template(OTHER, (100,), kras=OTHER_KRAS)
		self._appraisal(R1, template=OTHER)
		self.assertEqual([k["title"] for k in self._form()["kras"]], list(KRAS))

	def test_an_old_template_from_another_role_is_never_offered(self):
		self._set_role(self.emp, R2)              # R2 has no template of its own
		self._appraisal(R1, template=TEMPLATE)    # made while the person held R1
		got = self._form()
		self.assertEqual(got["kras"], [])
		self.assertFalse(got["available"])

	def test_a_cancelled_appraisal_for_the_same_role_is_skipped(self):
		self._set_role(self.emp, R2)
		self._appraisal(R2, template=TEMPLATE, docstatus=2)
		self.assertEqual(self._form()["kras"], [])

	def test_the_card_and_the_form_show_the_same_kras_in_every_state(self):
		_template(OTHER, (100,), kras=OTHER_KRAS)
		states = (
			lambda: None,
			lambda: self._appraisal(R1, template=OTHER),
			lambda: (frappe.db.delete("Appraisal", {"name": ["like", "S097-%"]}), self._set_role(self.emp, R2),
			         self._appraisal(R2, template=OTHER, name="S097-APR-2")),
		)
		for i, make in enumerate(states):
			frappe.set_user("Administrator")
			make()
			card = [k["title"] for k in self._mine().get("kras", [])]
			form = [k["title"] for k in self._form()["kras"]]
			self.assertEqual(form, card, "state %d" % i)


class TestThePortalAsksTheRightAddress666(_Base):
	"""A source check, labelled as one: every KRA call in portal.js must name a method that exists and is whitelisted.
	It failed before the fix, because the call went through `pf`, which puts `performance_api.` in front."""

	def test_every_kra_call_in_the_portal_names_a_real_whitelisted_method(self):
		path = os.path.join(frappe.get_app_path("alvoraa_portal"), "public", "js", "ess", "portal.js")
		src = open(path, encoding="utf-8").read()
		self.assertNotIn('pf("kra_api.', src)
		calls = re.findall(r'gpFetch\("(alvoraa_portal\.kra_api\.\w+)"', src)
		self.assertEqual(sorted(set(calls)), ["alvoraa_portal.kra_api.get_kra_guide",
		                                      "alvoraa_portal.kra_api.get_my_kras",
		                                      "alvoraa_portal.kra_api.report_missing_kra"])   # 178 added the guide
		for dotted in calls:
			fn = frappe.get_attr(dotted)
			self.assertIn(fn, frappe.whitelisted, dotted)
