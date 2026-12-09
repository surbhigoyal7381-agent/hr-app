"""ALV-637 - the shared link /hrms-employee?held=team survives sign-in, and sign-in
cannot be turned into an open redirect.

Pin tests, by name, so a bad merge that drops the sign-in half fails here:

  - a staff user who asked for the held link is sent back to it
  - every address that is not the portal page itself is dropped, and the person
    gets their normal home (the table is the open-redirect guard)
  - somebody whose home is not the portal (first-use password, platform
    operator) is never overridden by a good link
  - a signed-out visit to /hrms-employee keeps its query in `redirect-to`
"""

from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import frappe

from alvoraa_portal import auth
from alvoraa_portal.tests import test_home_page_024 as base
from alvoraa_portal.www import hrms_employee

GOOD = "/hrms-employee?held=team"


class TestHeldLinkSurvivesSignIn(base.LandingCase):
	def _asking(self, user, redirect_to):
		frappe.set_user(user)
		try:
			return auth.get_portal_redirect(redirect_to=redirect_to)
		finally:
			frappe.set_user("Administrator")

	def _staff(self):
		user = self.make_user()
		self.make_employee_for(user)
		return user

	def test_a_good_link_is_honoured_for_staff(self):
		self.assertEqual(self._asking(self._staff(), GOOD)["url"], GOOD)

	def test_the_bare_portal_address_is_also_fine(self):
		self.assertEqual(self._asking(self._staff(), "/hrms-employee")["url"], "/hrms-employee")

	def test_no_address_asked_gives_the_normal_home(self):
		self.assertEqual(self._asking(self._staff(), None)["url"], "/hrms-employee")

	def test_every_other_address_is_dropped(self):
		user = self._staff()
		bad = [
			"//evil.com", "https://evil.com", "http://evil.com/hrms-employee", "/\\evil.com",
			"/app", "/alvoraa-admin", "/hrms-employee/../app", "/hrms-employeeX",
			"/hrms-employee?x=<script>", "/hrms-employee?held=%2f%2fevil.com",
			"/hrms-employee?" + "a" * 300, "/hrms-employee\n", "/hrms-employee?a=1\n",
			"/hrms-employee#x", "", 5, ["/hrms-employee"],
		]
		for target in bad:
			with self.subTest(target=target):
				self.assertEqual(self._asking(user, target)["url"], "/hrms-employee")

	def test_a_good_link_never_overrides_first_use_or_an_operator(self):
		first_use = self.make_user(chose_own_password=False)
		self.make_employee_for(first_use)
		self.assertEqual(self._asking(first_use, GOOD)["url"], "/update-password")
		operator = self.make_user(roles=["System Manager"])
		self.assertEqual(self._asking(operator, GOOD)["url"], "/app")

	def test_a_signed_out_visit_keeps_its_query_through_sign_in(self):
		frappe.set_user("Guest")
		old = getattr(frappe.local, "request", None)
		frappe.local.request = SimpleNamespace(query_string=b"held=team")
		try:
			with self.assertRaises(frappe.Redirect):
				hrms_employee.get_context(frappe._dict())
			where = frappe.flags.redirect_location
		finally:
			frappe.local.request = old
			frappe.set_user("Administrator")
		url = urlparse(where)
		self.assertEqual(url.path, "/alvoraa-login")
		self.assertEqual(parse_qs(url.query)["redirect-to"], [GOOD])
