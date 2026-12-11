"""ALV-637 - the shared link /hrms-employee?held=team survives sign-in, and sign-in
cannot be turned into an open redirect.

Pin tests, by name, so a bad merge that drops the sign-in half fails here:

  - a staff user who asked for the held link is sent back to it
  - every address that is not the portal page itself is dropped, and the person
    gets their normal home (the table is the open-redirect guard)
  - somebody on a first-use password is never overridden by a good link
  - a signed-out visit to /hrms-employee keeps its query in `redirect-to`
"""

import os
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

	def test_a_good_link_never_overrides_first_use(self):
		first_use = self.make_user(chose_own_password=False)
		self.make_employee_for(first_use)
		self.assertEqual(self._asking(first_use, GOOD)["url"], "/update-password")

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


class TestDeskSignInStaysOnThisSite(base.LandingCase):
	"""ALV-638. A desk user (no Employee record) used to be sent wherever
	`?redirect-to=` said, with no check, by the login page itself."""

	def _asking(self, user, redirect_to):
		frappe.set_user(user)
		try:
			return auth.get_portal_redirect(redirect_to=redirect_to)
		finally:
			frappe.set_user("Administrator")

	def test_a_page_on_this_site_is_honoured(self):
		operator = self.make_user(roles=["System Manager"])
		for target in ("/alvoraa-admin", "/app/employee", "/vendor-portal"):
			with self.subTest(target=target):
				self.assertEqual(self._asking(operator, target)["url"], target)

	def test_another_site_is_dropped(self):
		operator = self.make_user(roles=["System Manager"])
		for target in ("//evil.com", "https://evil.com", "/\\evil.com", "javascript:alert(1)",
		               "/../x", "/app/../x", "/app\n", "/", "", None, 5, ["/app"]):
			with self.subTest(target=target):
				self.assertEqual(self._asking(operator, target)["url"], "/app")

	def test_the_login_page_goes_only_where_the_server_said(self):
		"""Weak by nature (it reads the page's text): the real proof is the two
		tests above. It stops the old line coming back in a merge."""
		page = os.path.join(frappe.get_app_path("alvoraa_portal"), "www", "alvoraa-login.html")
		with open(page, encoding="utf-8") as f:
			text = f.read()
		self.assertIn("window.location.href = dest;", text)
		self.assertNotIn("(isAdmin && redir)", text)
