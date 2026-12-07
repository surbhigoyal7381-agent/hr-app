"""ALV-592: a company can stop showing salary slips to its own employees.

Surbhi, 6 Dec 2026. On by default; off per company; when off, only the Salary
Slips part of My Finances goes, not the tab.

**What these tests are really for.** The easy half of this feature is hiding a
button, and hiding a button proves nothing. Slice 043 AC-30 (ALV-114) is the
same mistake one floor down: `get_payslips` was taken out of the menu on a
tenant without payroll while the endpoint still answered anybody who called it
by hand. So the tests that matter here are the ones that call the five
endpoints directly, as a person with a browser and ten minutes can.

**Nothing here patches the gate.** `test_no_test_in_this_file_patches_the_gate`
reads this file and fails the build if any of it patches `shared`,
`shared_for_employee` or `endpoint`. A patched gate makes every one of these
tests green while proving nothing, and it has happened in this repository
before. The switch is changed where the product changes it: the field on
Company.

**One sentence, five causes.** A refusal that varies is a map. "That payslip is
not available." already covers four causes (not yours, does not exist, still a
draft, your tenant has no payroll); this adds a fifth, and
`test_the_fifth_cause_says_what_the_other_four_say` asserts it is the SAME
sentence rather than a new one.
"""

import ast
import os

import frappe
from frappe.tests.utils import FrappeTestCase

from alvoraa_portal import hr_api, pay_api, payslip_sharing
from alvoraa_portal.tests.fixtures_043 import ensure_company
from alvoraa_portal.tests.utils import ensure_gender

COMPANY = "ALV592 Company"
OTHER = "ALV592 Other Company"


def setUpModule():
	payslip_sharing.after_migrate()
	frappe.clear_cache()


class SharingCase(FrappeTestCase):
	_slot = 0

	def setUp(self):
		frappe.set_user("Administrator")
		SharingCase._slot += 1
		# Unique per run: `ensure_company` commits, and a committed fixture
		# survives Frappe's rollback into the next test.
		self.tag = "Ps%s%d" % (frappe.generate_hash(length=4), SharingCase._slot)
		self.company = ensure_company(COMPANY, "A592C")
		self.other = ensure_company(OTHER, "A592O")
		# Both companies start sharing, whatever an earlier test left behind.
		self.set_share(self.company, 1)
		self.set_share(self.other, 1)
		# A tenant that bought payroll, written where has_feature reads it, so
		# the plan gate is never the thing refusing in these tests.
		frappe.local.conf["features"] = ["payroll", "attendance", "leaves", "expenses"]
		self.user = self._login("emp", ())
		self.employee = self._employee("Worker", self.user)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.conf.pop("features", None)

	# ── fixtures ────────────────────────────────────────────────────────

	def set_share(self, company, share):
		"""Change the switch the way the product changes it: the field on Company."""
		frappe.db.set_value("Company", company, payslip_sharing.KEY, 0 if share else 1)
		frappe.clear_cache(doctype="Company")

	def _login(self, local, roles):
		email = "%s.%s.alv592@example.com" % (self.tag.lower(), local)
		u = frappe.get_doc({"doctype": "User", "email": email,
		                    "first_name": self.tag + local,
		                    "send_welcome_email": 0}).insert(ignore_permissions=True)
		for r in roles:
			u.add_roles(r)
		return email

	def _employee(self, first, user=None, company=None):
		doc = {"doctype": "Employee", "first_name": self.tag + first,
		       "company": company or self.company, "date_of_birth": "1970-01-01",
		       "date_of_joining": "2000-01-01", "gender": ensure_gender(),
		       "status": "Active"}
		if user:
			doc["user_id"] = user
			doc["create_user_permission"] = 0
		return frappe.get_doc(doc).insert(ignore_permissions=True).name


class TestSharingIsOnUntilSomebodySwitchesItOff(SharingCase):
	"""The pin. Every company on every tenant shares today, and a new switch that
	changed that for anybody would be a far worse bug than the feature is worth."""

	def test_a_company_nobody_has_touched_shares(self):
		self.assertTrue(payslip_sharing.shared(self.company))
		frappe.set_user(self.user)
		self.assertTrue(hr_api.get_available_features()["payslips_shared"])
		# Not refused. An empty list is the right answer for an employee with no
		# slips; being refused would not be.
		self.assertIn("payslips", hr_api.get_payslips())

	def test_a_company_that_does_not_exist_shares(self):
		"""The one cause that fails OPEN: the field cannot be read at all.

		A deploy that has not migrated yet has no column, so no company can have
		switched sharing off, so there is nothing to protect. Failing closed
		would hide every payslip on every tenant the moment a migrate was late.
		Exercised through a name with no Company row, which is what an unreadable
		read looks like from inside `shared`.
		"""
		self.assertTrue(payslip_sharing.shared("ALV592 No Such Company"))

	def test_no_employee_record_is_not_a_company_decision(self):
		other_user = self._login("nobody", ())
		frappe.set_user(other_user)
		self.assertTrue(payslip_sharing.shared_for_employee())


class TestSwitchingItOff(SharingCase):

	def test_the_list_and_the_pay_screen_both_refuse(self):
		"""The two endpoints that take no argument, so on and off are visibly
		different answers rather than the same sentence twice."""
		frappe.set_user(self.user)
		self.assertIn("payslips", hr_api.get_payslips())      # before

		frappe.set_user("Administrator")
		self.set_share(self.company, 0)
		frappe.set_user(self.user)

		self.assertFalse(hr_api.get_available_features()["payslips_shared"])
		for call in (hr_api.get_payslips, pay_api.get_pay):
			with self.assertRaises(frappe.PermissionError) as caught:
				call()
			self.assertEqual(str(caught.exception).strip("\n "), hr_api.PAYSLIP_UNAVAILABLE)

	def test_the_fifth_cause_says_what_the_other_four_say(self):
		"""One sentence, or the refusal becomes a map of what to go after.

		WHAT THIS TEST CAN AND CANNOT SEE. The three endpoints that take a name
		refuse an unknown name with the same sentence whether sharing is on or
		off - that is the whole point, and it also means this test cannot tell
		the gate is there. So it asserts the thing it CAN see and the thing that
		matters: the sentence with sharing off is the same sentence as with
		sharing on. Give the sharing refusal its own wording and this fails.

		That the gate is on these three at all is proven by
		`test_the_sharing_gate_sits_on_exactly_the_payslip_endpoints`, which
		reads the decorators, and by the two endpoints in the test above, where
		on and off are different answers.
		"""
		calls = ((hr_api.get_payslip, ("SAL-SLIP-NOPE",)),
		         (hr_api.download_payslip, ("SAL-SLIP-NOPE",)),
		         (pay_api.get_deduction_explanation, ("ADD-SAL-NOPE",)))

		def refusals():
			said = []
			for call, args in calls:
				with self.assertRaises(frappe.PermissionError) as caught:
					call(*args)
				said.append(str(caught.exception).strip("\n "))
			return said

		frappe.set_user(self.user)
		with_sharing = refusals()
		frappe.set_user("Administrator")
		self.set_share(self.company, 0)
		frappe.set_user(self.user)
		without_sharing = refusals()

		self.assertEqual(with_sharing, without_sharing)
		self.assertEqual(set(without_sharing), {hr_api.PAYSLIP_UNAVAILABLE})

	def test_one_companys_switch_does_not_reach_another(self):
		"""Per company is the whole requirement. A site-wide switch would pass
		every other test in this file."""
		their_user = self._login("theirs", ())
		self._employee("Theirs", their_user, company=self.other)
		self.set_share(self.company, 0)

		frappe.set_user(their_user)
		self.assertTrue(payslip_sharing.shared_for_employee())
		self.assertIn("payslips", hr_api.get_payslips())

		frappe.set_user(self.user)
		self.assertFalse(payslip_sharing.shared_for_employee())


class TestWhoMayChangeIt(SharingCase):
	"""Surbhi, 6 Dec 2026: an HR Manager of that company, or a System Manager.
	The same rule as the held-day settings (SEC-6)."""

	def setUp(self):
		super().setUp()
		self.hr = self._login("hr", ("HR Manager",))
		self._employee("Hr", self.hr)                       # their company: self.company
		self.hr_other = self._login("hrother", ("HR Manager",))
		self._employee("HrOther", self.hr_other, company=self.other)

	def test_an_hr_manager_switches_their_own_company_off(self):
		frappe.set_user(self.hr)
		payslip_sharing.save_sharing(self.company, 0)
		frappe.set_user("Administrator")
		frappe.clear_cache(doctype="Company")
		self.assertFalse(payslip_sharing.shared(self.company))

	def test_an_hr_manager_of_another_company_is_refused(self):
		frappe.set_user(self.hr_other)
		with self.assertRaises(frappe.PermissionError):
			payslip_sharing.save_sharing(self.company, 0)
		frappe.set_user("Administrator")
		frappe.clear_cache(doctype="Company")
		self.assertTrue(payslip_sharing.shared(self.company))

	def test_an_employee_is_refused(self):
		frappe.set_user(self.user)
		with self.assertRaises(frappe.PermissionError):
			payslip_sharing.save_sharing(self.company, 0)

	def test_the_guard_holds_on_a_company_save_too(self):
		"""Not only the endpoint. The hook is the rule, on every door - Desk,
		REST and import - so `ignore_permissions` does not get past it.
		"""
		frappe.set_user(self.hr_other)
		doc = frappe.get_doc("Company", self.company)
		doc.set(payslip_sharing.KEY, 1)
		with self.assertRaises(frappe.PermissionError):
			doc.save(ignore_permissions=True)

	def test_a_company_save_that_changes_nothing_else_is_not_refused(self):
		"""The guard must look at this field, not at the save. An HR Manager of
		another company edits that company's own rows all the time."""
		frappe.set_user(self.hr_other)
		doc = frappe.get_doc("Company", self.other)
		doc.set(payslip_sharing.KEY, 1)
		doc.save(ignore_permissions=True)                   # their own company: allowed
		frappe.set_user("Administrator")
		frappe.clear_cache(doctype="Company")
		self.assertFalse(payslip_sharing.shared(self.other))

	def test_the_card_shows_only_the_companies_this_person_looks_after(self):
		frappe.set_user(self.hr_other)
		rows = payslip_sharing.sharing_settings()
		self.assertEqual([r["company"] for r in rows], [self.other])
		self.assertTrue(rows[0]["can_edit"])
		self.assertEqual(rows[0]["share"], 1)

	def test_an_employee_gets_no_card(self):
		frappe.set_user(self.user)
		self.assertEqual(payslip_sharing.sharing_settings(), [])


# ── the two rules that keep the suite honest ────────────────────────────────

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE_NAMES = ("shared", "shared_for_employee", "endpoint")


def _patched_targets(path):
	"""Every string handed to patch(...) or patch.object(...) in a file."""
	tree = ast.parse(open(path, encoding="utf-8").read())
	out = []
	for node in ast.walk(tree):
		if not isinstance(node, ast.Call):
			continue
		fn = node.func
		name = getattr(fn, "attr", None) or getattr(fn, "id", None)
		if name not in ("patch", "object"):
			continue
		for arg in node.args:
			if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
				out.append(arg.value)
			elif isinstance(arg, ast.Attribute):
				out.append(arg.attr)
	return out


class TestTheSuiteCannotCheatAlv592(FrappeTestCase):

	def test_no_test_in_this_file_patches_the_gate(self):
		"""043 AC-30(b), applied to this slice. A patched gate is a green suite
		that proves nothing."""
		for target in _patched_targets(os.path.abspath(__file__)):
			self.assertFalse(
				target.split(".")[-1] in GATE_NAMES,
				"This file patches the gate (%s). Change the field on Company instead." % target,
			)

	def test_the_sharing_gate_sits_on_exactly_the_payslip_endpoints(self):
		"""The plan gate and the sharing gate carry the same list, or one of them
		is missing from a new endpoint.

		This is the test that catches the next payslip endpoint somebody adds.
		Two gates kept in step by a human reading two files is how ALV-114
		happened; this reads both files instead.
		"""
		for module in ("hr_api.py", "pay_api.py"):
			plan, sharing = set(), set()
			tree = ast.parse(open(os.path.join(APP, module), encoding="utf-8").read())
			for node in ast.walk(tree):
				if not isinstance(node, ast.FunctionDef):
					continue
				for dec in node.decorator_list:
					if not isinstance(dec, ast.Call):
						continue
					# `requires_feature` is imported by name, `payslip_sharing.endpoint`
					# is reached through its module, so both shapes are read.
					name = getattr(dec.func, "attr", None) or getattr(dec.func, "id", None) or ""
					if name == "requires_feature" and dec.args \
					   and getattr(dec.args[0], "value", None) == "payroll":
						plan.add(node.name)
					elif name == "endpoint":
						sharing.add(node.name)
			self.assertEqual(plan, sharing,
			                 "%s: the payroll plan gate and the salary-slip sharing gate "
			                 "are on different endpoints." % module)
