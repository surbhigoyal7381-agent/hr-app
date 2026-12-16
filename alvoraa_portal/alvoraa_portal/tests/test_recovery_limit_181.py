"""Slice 181 (ALV-704): the recovery-limit warning. Loan EMI + Advance Recovery + Loss Recovery above a
company's limit of a slip's gross pay shows an orange banner on the slip (HR roles only) and one line on the
Payroll Entry. It only warns: nothing here may stop a save, a submit or a payroll run.

Strategy gate C1 to C5 (00-impact-analysis.md): a Data field (blank stays blank), no slip note, no validate hook
(the answer is worked out at form load), onload hooks, names escaped on the Payroll Entry line.

How the data is built (and where it differs from what the app writes):
  * People, companies and logins come from fixtures_095 (the same builder slice 095 uses): real Employee, User and
    Company documents, with the "Employee = self" User Permission a real login carries.
  * Slips and Payroll Entries are written straight to their tables (`db_insert`), holding only what the check reads
    (gross, company, status, the deduction rows, the entry link). Frappe HR's own calculation is not what this slice
    changes. This differs from a slip HR's payroll run makes; the report says so. The 500-slip case would be too slow
    to build any other way.
  * HTTP calls go through Frappe's WSGI application with an API token, so the method check, the permission engine
    and the hooks all run as they do for a browser. A session cookie would add only the CSRF check.
Everything here is invented. Every record carries the tag T181 and is removed again.
"""

import ast
import json
import os
import re
import subprocess
import time
import types
from unittest import mock

from werkzeug.test import Client

import frappe
from frappe.app import application
from frappe.tests.utils import FrappeTestCase

from alvoraa_portal import advance_loans as al
from alvoraa_portal import recovery_limit as rl
from alvoraa_portal.tests import fixtures_095 as fx

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)  # .../alvoraa_portal/alvoraa_portal
FIELD = rl.FIELD
LOAN, ADV, LOSS = rl.NAMES
A, B = fx.COMPANY_A, fx.COMPANY_B
TITLE = "Recovery limit check failed"
PREFIX = "T181-"
DOCTYPE_JS_BEFORE = [
	"HR Settings", "Employee Advance", "Additional Salary", "Employee", "Payroll Entry", "Alvoraa Joiner Submission",
]


# ── helpers shared by every class ───────────────────────────────────────────────────────────────────────


def set_limit(company, value):
	frappe.db.set_value("Company", company, FIELD, value, update_modified=False)
	frappe.clear_document_cache("Company", company)


def add_slip(company, gross, loan=0, adv=0, loss=0, other=(), docstatus=0, entry=None, employee="T181 Person",
             employee_id=None, name=None):
	"""One slip, written to the tables the check reads. `other` is a list of (component, amount)."""
	name = name or PREFIX + frappe.generate_hash(length=8)
	frappe.get_doc({
		"doctype": "Salary Slip", "name": name, "employee": employee_id or "T181-NOONE", "employee_name": employee,
		"company": company, "gross_pay": gross, "docstatus": docstatus, "payroll_entry": entry,
		"start_date": "2026-11-01", "end_date": "2026-11-30", "posting_date": "2026-11-30", "currency": "INR",
	}).db_insert()
	rows = [(LOAN, loan), (ADV, adv), (LOSS, loss), *other]
	for i, (component, amount) in enumerate(rows):
		if amount is None or amount == 0 and component in (LOAN, ADV, LOSS):
			continue
		frappe.get_doc({
			"doctype": "Salary Detail", "name": "%s-d%d" % (name, i), "parent": name, "parenttype": "Salary Slip",
			"parentfield": "deductions", "idx": i + 1, "salary_component": component, "amount": amount,
		}).db_insert()
	return name


def add_entry(company, name, docstatus=1):
	frappe.get_doc({
		"doctype": "Payroll Entry", "name": name, "company": company, "docstatus": docstatus,
		"posting_date": "2026-11-30", "start_date": "2026-11-01", "end_date": "2026-11-30",
		"payroll_frequency": "Monthly", "currency": "INR",
	}).db_insert()
	return name


def wipe():
	frappe.set_user("Administrator")
	frappe.db.delete("Salary Detail", {"parent": ["like", PREFIX + "%"]})
	frappe.db.delete("Salary Slip", {"name": ["like", PREFIX + "%"]})
	frappe.db.delete("Payroll Entry", {"name": ["like", PREFIX + "%"]})
	frappe.db.delete("Error Log", {"method": TITLE})
	for company in (A, B):
		set_limit(company, None)
	frappe.db.commit()


def loaded(name, user="Administrator", key="alvoraa_recovery"):
	"""What the form would receive: the document loaded as `user`, onload hooks run."""
	frappe.set_user(user)
	try:
		doc = frappe.get_doc("Salary Slip", name)
		doc.run_method("onload")
		return (doc.get("__onload") or {}).get(key)
	finally:
		frappe.set_user("Administrator")


def entry_loaded(name, user="Administrator"):
	frappe.set_user(user)
	try:
		doc = frappe.get_doc("Payroll Entry", name)
		doc.run_method("onload")
		return (doc.get("__onload") or {}).get("alvoraa_recovery_entry")
	finally:
		frappe.set_user("Administrator")


def counted(*doctypes):
	return {d: frappe.db.count(d) for d in doctypes}


class Base(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.w = fx.build()
		# HR Manager and HR User of the OTHER company (the strangers of SEC-1).
		cls.w.hrb, cls.w.hrb_user = fx.person("Hema", cls.w.b, "hrb", ("Employee", "HR Manager"))
		cls.w.hub, cls.w.hub_user = fx.person("Harsh", cls.w.b, "hub", ("Employee", "HR User"))
		frappe.db.commit()
		frappe.clear_cache()

	def setUp(self):
		frappe.set_user("Administrator")
		wipe()

	def tearDown(self):
		wipe()


# ── 1. The rule itself: no database ──────────────────────────────────────────────────────────────────────


class TestTheRule(FrappeTestCase):
	"""AC-13, 14, 15, 18, 19, 21, 22, 28. `result()` is the one rule both screens read."""

	def r(self, gross, loan=0, adv=0, loss=0, limit=50, other=0):
		return rl.result(gross, {LOAN: loan, ADV: adv, LOSS: loss}, limit)

	def test_ac13_55_percent_is_over_with_the_three_parts(self):
		got = self.r(40000, 12000, 6000, 4000)
		self.assertEqual((got["state"], got["pct"], got["limit"], got["total"]), ("over", "55", "50", 22000))
		self.assertEqual(got["parts"], {LOAN: 12000, ADV: 6000, LOSS: 4000})

	def test_ac14_exactly_at_the_limit_is_within_and_a_rupee_forty_over_is_50_point_1(self):
		self.assertEqual(self.r(40000, 20000)["state"], "within")
		self.assertEqual(self.r(40000, 20000)["pct"], "50")
		over = self.r(40000, 20040)
		self.assertEqual((over["state"], over["pct"]), ("over", "50.1"))

	def test_a_paisa_over_is_over_and_never_shows_50_beside_a_limit_of_50(self):
		got = self.r(40000, 20000.01)
		self.assertEqual(got["state"], "over")
		self.assertNotEqual(got["pct"], "50", "'50%' next to 'limit 50%' while over would read as a mistake")

	def test_ac15_limit_60_makes_55_percent_within(self):
		self.assertEqual(self.r(40000, 12000, 6000, 4000, limit=60)["state"], "within")

	def test_ac17_limit_zero_is_off(self):
		self.assertIsNone(self.r(40000, 39000, limit=0))

	def test_ac18_gross_zero_negative_or_missing_gives_nothing_and_never_divides(self):
		for gross in (0, -5, None, ""):
			self.assertIsNone(self.r(gross, 100), repr(gross))

	def test_ac19_loss_recovery_alone_is_counted(self):
		got = self.r(40000, loss=24000)
		self.assertEqual((got["state"], got["pct"]), ("over", "60"))

	def test_ac21_no_component_gives_zero_percent_within(self):
		got = self.r(40000)
		self.assertEqual((got["state"], got["total"], got["pct"]), ("within", 0, "0"))

	def test_ac22_the_percentage_uses_the_slips_own_part_period_gross(self):
		got = self.r(36000, 20000)
		self.assertEqual((got["gross"], got["pct"], got["state"]), (36000, "55.6", "over"))

	def test_ac28_a_leavers_final_slip_is_100_percent_over(self):
		got = self.r(5000, 5000)
		self.assertEqual((got["state"], got["pct"]), ("over", "100"))

	def test_a_decimal_limit_and_a_none_amount_do_not_break_it(self):
		self.assertEqual(self.r(10000, 5050, limit=50.5)["state"], "within")
		self.assertEqual(rl.result(10000, {LOAN: None, ADV: 6000}, 50)["state"], "over")


# ── 2. The slip form's data: onload, in-process and over HTTP ───────────────────────────────────────────


class TestSlipOnload(Base):
	def test_ac16_ac11_a_company_with_the_field_blank_reads_50_with_no_patch(self):
		self.assertIsNone(frappe.db.get_value("Company", A, FIELD), "control: the field is empty")
		self.assertEqual(rl.limit_of(A), 50)
		slip = add_slip(A, 40000, 12000, 6000, 4000)
		got = loaded(slip, self.w.hr_user)
		self.assertEqual((got["state"], got["pct"], got["limit"]), ("over", "55", "50"))

	def test_ac15_a_company_limit_of_60_makes_the_same_slip_within(self):
		set_limit(A, "60")
		got = loaded(add_slip(A, 40000, 12000, 6000, 4000), self.w.hr_user)
		self.assertEqual((got["state"], got["pct"], got["limit"]), ("within", "55", "60"))

	def test_ac17_ac67_limit_zero_means_no_data_at_all(self):
		set_limit(A, "0")
		self.assertIsNone(loaded(add_slip(A, 40000, 30000), self.w.hr_user))

	def test_ac19_ac21_only_the_three_named_components_count(self):
		pf = (("Provident Fund", 25000),)
		self.assertEqual(loaded(add_slip(A, 40000, loan=5000, other=pf), self.w.hr_user)["state"], "within")
		self.assertEqual(loaded(add_slip(A, 40000, loss=24000), self.w.hr_user)["pct"], "60")

	def test_ac20_a_slip_with_none_of_the_three_shows_within_zero_and_raises_nothing(self):
		got = loaded(add_slip(A, 40000, other=(("Provident Fund", 25000),)), self.w.hr_user)
		self.assertEqual((got["state"], got["total"]), ("within", 0))
		self.assertEqual(frappe.db.count("Error Log", {"method": TITLE}), 0)

	def test_ac22_a_part_period_slip_reports_its_own_gross(self):
		got = loaded(add_slip(A, 36000, loan=20000), self.w.hr_user)
		self.assertEqual((got["gross"], got["state"]), (36000, "over"))

	def test_ac34_a_cancelled_slip_has_no_data(self):
		self.assertIsNone(loaded(add_slip(A, 40000, 30000, docstatus=2), self.w.hr_user))

	def test_ac33_a_submitted_over_slip_still_has_data(self):
		self.assertEqual(loaded(add_slip(A, 40000, 30000, docstatus=1), self.w.hr_user)["state"], "over")

	def test_ac18_gross_zero_gives_no_data_and_no_error_log(self):
		self.assertIsNone(loaded(add_slip(A, 0, 100), self.w.hr_user))
		self.assertEqual(frappe.db.count("Error Log", {"method": TITLE}), 0)

	def test_ac37_ac62_only_hr_roles_get_data_and_it_is_not_computed_for_the_rest(self):
		slip = add_slip(A, 40000, 30000, employee_id=self.w.e1)
		for user, expected in ((self.w.hr_user, True), (self.w.hu_user, True), (self.w.sm_user, True),
		                       (self.w.e1_user, False), (self.w.mgr_user, False), (self.w.e2_user, False),
		                       (self.w.la_user, False)):
			got = loaded(slip, user)
			self.assertEqual(bool(got), expected, user)
		# the server must not even work it out for them: the rule is never reached
		with mock.patch.object(rl, "result", side_effect=AssertionError("worked out for a non-HR user")):
			self.assertIsNone(loaded(slip, self.w.e1_user))
			self.assertIsNone(loaded(slip, self.w.mgr_user))

	def test_priv1_the_data_holds_only_this_slips_own_figures(self):
		got = loaded(add_slip(A, 40000, 12000, 6000, 4000), self.w.hr_user)
		self.assertEqual(sorted(got), ["gross", "limit", "parts", "pct", "state", "total"])
		self.assertEqual(sorted(got["parts"]), sorted(rl.NAMES))

	def test_nothing_is_stored_and_no_comment_or_notice_is_made(self):
		"""AC-31, AC-45, AC-46, AC-71, PRIV-4: a load writes nothing; changing the limit re-checks nothing."""
		slip = add_slip(A, 40000, 30000, employee_id=self.w.e1)
		before = counted("Comment", "Email Queue", "Notification Log", "ToDo", "Version")
		modified = frappe.db.get_value("Salary Slip", slip, "modified")
		self.assertEqual(loaded(slip, self.w.hr_user)["state"], "over")
		set_limit(A, "80")
		self.assertEqual(loaded(slip, self.w.hr_user)["state"], "within", "AC-31: the next load follows the new limit")
		set_limit(A, "0")
		self.assertIsNone(loaded(slip, self.w.hr_user))
		self.assertEqual(counted("Comment", "Email Queue", "Notification Log", "ToDo", "Version"), before)
		self.assertEqual(frappe.db.get_value("Salary Slip", slip, "modified"), modified)

	def test_ac70_the_answer_does_not_depend_on_the_reporting_line(self):
		slip = add_slip(A, 40000, 30000, employee_id=self.w.e1)
		first = loaded(slip, self.w.hr_user)
		frappe.db.set_value("Employee", self.w.e1, "reports_to", self.w.la, update_modified=False)
		try:
			self.assertEqual(loaded(slip, self.w.hr_user), first)
		finally:
			frappe.db.set_value("Employee", self.w.e1, "reports_to", self.w.mgr, update_modified=False)

	def test_ops_slip_budget_zero_queries_when_the_company_is_cached_and_at_most_one_when_not(self):
		"""OPS-4 and the slip onload budget: one cached Company read, nothing per row."""
		slip = add_slip(A, 40000, 12000, 6000, 4000)
		frappe.set_user(self.w.hr_user)
		doc = frappe.get_doc("Salary Slip", slip)
		frappe.get_roles()
		rl.limit_of(A)  # warm
		with mock.patch.object(frappe.db, "sql", wraps=frappe.db.sql) as sql:
			rl.slip_onload(doc)
		self.assertEqual(sql.call_count, 0, "a warm company read must cost no query")
		frappe.clear_document_cache("Company", A)
		with mock.patch.object(frappe.db, "sql", wraps=frappe.db.sql) as sql:
			rl.slip_onload(doc)
		self.assertLessEqual(sql.call_count, 1, "a cold read costs at most the one Company read")
		frappe.set_user("Administrator")


class TestTheCheckNeverRaises(Base):
	"""AC-23, AC-24, PRIV-3, OPS-21 to 23: a failing check opens the form with no banner and logs the slip name only."""

	def setUp(self):
		super().setUp()
		# Error Log ignores rollback (its table keeps rows), so each test removes its own rows, pass or fail.
		self.addCleanup(lambda: (frappe.db.delete("Error Log", {"method": TITLE}), frappe.db.commit()))
		self.slip = add_slip(A, 40000, 12000, 6000, 4000, employee="Zorba Quillfeather")

	def bad_company(self):
		return mock.patch.object(rl, "limit_of", side_effect=Exception("boom 40000 Zorba Quillfeather %s" % A))

	def test_a_failing_check_does_not_raise_gives_no_banner_and_logs_the_slip_name_only(self):
		with self.bad_company():
			self.assertIsNone(loaded(self.slip, self.w.hr_user))
		rows = frappe.get_all("Error Log", filters={"method": TITLE}, fields=["method", "error"])
		self.assertEqual(len(rows), 1)
		self.assertEqual(rows[0].error, self.slip, "the log holds the slip name and nothing else")
		for leak in ("40000", "Quillfeather", A, "boom", "Traceback"):
			self.assertNotIn(leak, rows[0].error + rows[0].method)

	def test_b1_a_failed_check_on_a_desk_save_keeps_no_pay_or_bank_data_in_the_error_log_and_sends_nothing_to_sentry(self):
		"""Fix round 1, B1. frappe.log_error stores the request form (on a Desk Save, the whole slip) in the row's
		metadata. Simulate savedocs: the form holds the slip with made-up pay and bank figures."""
		form = {"cmd": "frappe.desk.form.save.savedocs", "action": "Save",
		        "doc": json.dumps({"name": self.slip, "employee_name": "Zorba Quillfeather", "gross_pay": 40000,
		                           "bank_account_no": "999911112222", "deductions": [{"amount": 12000}]})}
		sentry = mock.MagicMock()
		request = types.SimpleNamespace(method="POST", path="/api/method/frappe.desk.form.save.savedocs", referrer=None)
		def fail_with_the_form_in_place(company):
			frappe.local.form_dict = frappe._dict(form)  # set_user() in loaded() clears it, so set it here
			raise Exception("boom")

		with mock.patch.object(rl, "limit_of", side_effect=fail_with_the_form_in_place), \
		        mock.patch("frappe.utils.sentry.capture_exception", sentry), \
		        mock.patch.object(frappe.local, "request", request, create=True):
			self.assertIsNone(loaded(self.slip, self.w.hr_user))
		rows = frappe.get_all("Error Log", filters={"method": TITLE}, fields=["error", "metadata"])
		self.assertEqual(len(rows), 1)
		self.assertEqual(rows[0].error, self.slip)
		self.assertFalse(rows[0].metadata, "no request metadata is stored")
		for leak in ("Quillfeather", "40000", "12000", "999911112222", "bank_account_no"):
			self.assertNotIn(leak, (rows[0].metadata or "") + rows[0].error, leak)
		sentry.assert_not_called()

	def test_a_missing_amount_or_gross_never_raises(self):
		for gross in (None, 0, -10):
			self.assertIsNone(loaded(add_slip(A, gross, 100), self.w.hr_user), repr(gross))
		odd = add_slip(A, 40000, other=((LOAN, None),))
		self.assertEqual(loaded(odd, self.w.hr_user)["total"], 0)
		self.assertEqual(frappe.db.count("Error Log", {"method": TITLE}), 0)

	def test_ac24_a_log_call_that_itself_fails_is_swallowed(self):
		with self.bad_company(), mock.patch("frappe.log_error", side_effect=Exception("log is down")):
			self.assertIsNone(loaded(self.slip, self.w.hr_user))

	def test_the_payroll_entry_check_never_raises_either(self):
		entry = add_entry(A, PREFIX + "PE-FAIL")
		add_slip(A, 40000, 30000, entry=entry)
		with self.bad_company():
			self.assertIsNone(entry_loaded(entry, self.w.hr_user))
		rows = frappe.get_all("Error Log", filters={"method": TITLE}, fields=["error"])
		self.assertEqual([r.error for r in rows], [entry])


# ── 3. The Payroll Entry line ───────────────────────────────────────────────────────────────────────────


class TestPayrollEntryLine(Base):
	def make_entry(self, entry_name, total, over_names, company=A, gross_zero=0, cancelled=0):
		"""`total` slips: the people in `over_names` are over 50%, the rest are at 30%."""
		entry = add_entry(company, entry_name)
		for who in over_names:
			add_slip(company, 40000, 22000, entry=entry, employee=who)
		for i in range(total - len(over_names) - gross_zero - cancelled):
			add_slip(company, 40000, 12000, entry=entry, employee="Within %04d" % i)
		for i in range(gross_zero):
			add_slip(company, 0, 500, entry=entry, employee="Zero %02d" % i)
		for i in range(cancelled):
			add_slip(company, 40000, 30000, entry=entry, employee="Cancelled %02d" % i, docstatus=2)
		return entry

	def test_ac47_ac54_names_and_counts_only_three_over_of_forty_in_a_to_z_order(self):
		entry = self.make_entry(PREFIX + "PE-1", 40, ["Meera Nair", "arjun Rao", "Kavita Iyer"])
		got = entry_loaded(entry, self.w.hr_user)
		self.assertEqual((got["over"], got["total"]), (3, 40))
		self.assertEqual([n["name"] for n in got["names"]], ["arjun Rao", "Kavita Iyer", "Meera Nair"], "AC-56: A to Z")
		self.assertEqual(sorted(got), ["names", "over", "total"])
		for n in got["names"]:
			self.assertEqual(sorted(n), ["name", "slip"])
			self.assertTrue(frappe.db.exists("Salary Slip", n["slip"]))
		# Slip names are random hashes and can hold "55" by chance, so judge the person names, not the slip ids.
		blob = json.dumps({**got, "names": [n["name"] for n in got["names"]]})
		for money in ("40000", "22000", "55", "%", "gross", "pct"):
			self.assertNotIn(money, blob, "AC-54/PRIV-1: no amount or percentage reaches the line")

	def test_m1_an_hr_manager_limited_by_employee_sees_only_the_slips_in_their_reach(self):
		"""Fix round 1, M1. Over-limit slips of e1, e2 and a third person; the HR Manager's User Permission allows
		e1 only. The line must count and name e1 alone. Before the fix it read every slip of the entry."""
		entry = add_entry(A, PREFIX + "PE-SCOPE")
		add_slip(A, 40000, 30000, entry=entry, employee="Ramesh Inreach", employee_id=self.w.e1)
		add_slip(A, 40000, 30000, entry=entry, employee="Meena Outofreach", employee_id=self.w.e2)
		add_slip(A, 40000, 12000, entry=entry, employee="Tarun Outofreach", employee_id=self.w.e3)
		perm = frappe.get_doc({"doctype": "User Permission", "user": self.w.hr_user, "allow": "Employee",
		                       "for_value": self.w.e1}).insert(ignore_permissions=True)
		frappe.clear_cache(user=self.w.hr_user)
		try:
			got = entry_loaded(entry, self.w.hr_user)
		finally:
			frappe.delete_doc("User Permission", perm.name, force=True, ignore_permissions=True)
			frappe.clear_cache(user=self.w.hr_user)
		self.assertEqual([n["name"] for n in got["names"]], ["Ramesh Inreach"])
		self.assertEqual((got["over"], got["total"]), (1, 1), "the people outside the reach are not even counted")

	def test_m1_a_user_without_an_hr_role_gets_nothing_even_if_they_can_read_slips(self):
		"""The lock is the HR role test the slip banner uses, not has_permission (which every Employee passes)."""
		entry = add_entry(A, PREFIX + "PE-ROLE")
		add_slip(A, 40000, 30000, entry=entry, employee="Meera Nair")
		self.assertIsNotNone(entry_loaded(entry, self.w.hr_user), "control: HR does get the line")
		self.assertTrue(frappe.has_permission("Salary Slip", "read", user=self.w.e1_user), "the old lock let this through")
		self.assertIsNone(entry_loaded(entry, self.w.e1_user))

	def test_ac48_fourteen_over_gives_ten_names_and_the_counts(self):
		over = ["%s%02d Over" % ("q" if i % 2 else "Q", i) for i in range(14)]
		entry = self.make_entry(PREFIX + "PE-2", 40, over)
		got = entry_loaded(entry, self.w.hr_user)
		self.assertEqual((got["over"], got["total"], len(got["names"])), (14, 40, 10))
		self.assertEqual([n["name"][1:3] for n in got["names"]], ["%02d" % i for i in range(10)])

	def test_ac49_zero_over_still_reports_the_total(self):
		got = entry_loaded(self.make_entry(PREFIX + "PE-3", 40, []), self.w.hr_user)
		self.assertEqual((got["over"], got["total"], got["names"]), (0, 40, []))

	def test_ac50_limit_zero_says_the_limit_is_off(self):
		set_limit(A, "0")
		self.assertEqual(entry_loaded(self.make_entry(PREFIX + "PE-4", 10, ["X One"]), self.w.hr_user), {"limit_off": 1})

	def test_ac51_ac52_gross_zero_counts_in_the_total_not_as_over_and_cancelled_slips_are_not_counted(self):
		entry = self.make_entry(PREFIX + "PE-5", 20, ["Meera Nair"], gross_zero=2, cancelled=3)
		got = entry_loaded(entry, self.w.hr_user)
		self.assertEqual((got["over"], got["total"]), (1, 17), "20 made, 3 cancelled leaves 17, two of them gross 0")

	def test_ac52_an_entry_with_no_slips_or_a_cancelled_entry_has_no_line(self):
		self.assertIsNone(entry_loaded(add_entry(A, PREFIX + "PE-6"), self.w.hr_user))
		cancelled = self.make_entry(PREFIX + "PE-7", 5, ["Meera Nair"])
		frappe.db.set_value("Payroll Entry", cancelled, "docstatus", 2, update_modified=False)
		self.assertIsNone(entry_loaded(cancelled, self.w.hr_user))

	def test_ac57_the_limit_is_the_entrys_own_company(self):
		set_limit(A, "10")
		set_limit(B, "90")
		entry = self.make_entry(PREFIX + "PE-8", 3, ["Meera Nair"], company=B)
		self.assertEqual(entry_loaded(entry, self.w.hr_user)["over"], 0, "B's limit of 90 applies, not A's 10")

	def test_ac53_ac68_one_query_whatever_the_size_and_the_budget_in_time(self):
		"""OPS-18/19/20: 40 slips and 500 slips ask the database the same, and 500 loads in under 3 s."""
		small = self.make_entry(PREFIX + "PE-S", 40, ["Meera Nair"])
		over = ["%s%02d Over" % ("q" if i % 2 else "Q", i) for i in range(14)]
		big = self.make_entry(PREFIX + "PE-L", 500, over)
		frappe.db.commit()
		counts = {}
		for label, entry in (("40", small), ("500", big)):
			frappe.set_user(self.w.hr_user)
			doc = frappe.get_doc("Payroll Entry", entry)
			rl.entry_onload(doc)  # warm the company read and the permission cache
			# Count only statements on the slip tables. A cache cleared by another session between the
			# warm-up and the count adds Company or role reads; those are not what this test judges.
			with mock.patch.object(frappe.db, "sql", wraps=frappe.db.sql) as sql:
				started = time.perf_counter()
				rl.entry_onload(doc)
				took = time.perf_counter() - started
			slip_sql = [c for c in sql.call_args_list if "tabSalary Slip" in str(c.args[:1]) or "tabSalary Detail" in str(c.args[:1])]
			counts[label] = (len(slip_sql), took)
			frappe.set_user("Administrator")
		self.assertEqual(counts["40"][0], counts["500"][0], "the same query count for 40 and 500 slips")
		self.assertLessEqual(counts["500"][0], 2)
		self.assertLess(counts["500"][1], 3.0)
		self.assertEqual(entry_loaded(big, self.w.hr_user)["over"], 14)
		print("\n[T181 NFR] Payroll Entry line: queries 40 slips=%d, 500 slips=%d; 500 slips took %.3f s" % (
			counts["40"][0], counts["500"][0], counts["500"][1]))


# ── 4. Over real HTTP ───────────────────────────────────────────────────────────────────────────────────


class TestOverHttp(Base):
	"""The doors as a browser or script uses them: login token, WSGI application, the permission engine, the hooks."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.site = frappe.local.site
		cls.tokens = {}
		for user in (cls.w.e1_user, cls.w.mgr_user, cls.w.hr_user, cls.w.hu_user, cls.w.sm_user, cls.w.hrb_user, cls.w.hub_user):
			key, secret = frappe.generate_hash(length=15), frappe.generate_hash(length=15)
			doc = frappe.get_doc("User", user)
			doc.api_key, doc.api_secret = key, secret
			doc.save(ignore_permissions=True)
			cls.tokens[user] = "token %s:%s" % (key, secret)
		# HR Manager of B limited to B, the way a real second-company HR login is set up
		if not frappe.db.exists("User Permission", {"user": cls.w.hrb_user, "allow": "Company", "for_value": cls.w.b}):
			frappe.get_doc({"doctype": "User Permission", "user": cls.w.hrb_user, "allow": "Company",
			                "for_value": cls.w.b, "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
		frappe.db.commit()

	def setUp(self):
		super().setUp()
		frappe.db.commit()

	def call(self, user, method, path, **kw):
		headers = {"Host": self.site}
		if user:
			headers["Authorization"] = self.tokens[user]
		try:
			return Client(application).open(path, method=method, headers=headers, **kw)
		finally:
			frappe.init(site=self.site)
			frappe.connect()
			frappe.set_user("Administrator")
			frappe.db.rollback()

	def getdoc(self, user, doctype, name):
		r = self.call(user, "GET", "/api/method/frappe.desk.form.load.getdoc",
		              query_string={"doctype": doctype, "name": name})
		return r, r.get_data(as_text=True)

	def onload_of(self, body, key):
		docs = json.loads(body).get("docs") or []
		return (docs[0].get("__onload") or {}).get(key) if docs else None

	def put_company(self, user, company, **values):
		r = self.call(user, "PUT", "/api/resource/Company/" + company, json=values)
		return r.status_code, r.get_data(as_text=True)

	def stored(self, company=A):
		return frappe.db.get_value("Company", company, FIELD)

	# --- the slip form ---------------------------------------------------------------------------------
	def test_ac37_ac62_getdoc_carries_the_banner_data_for_hr_and_never_for_an_employee_or_the_manager(self):
		slip = add_slip(A, 40000, 12000, 6000, 4000, docstatus=1, employee_id=self.w.e1)
		frappe.db.commit()
		for user in (self.w.hr_user, self.w.hu_user):
			r, body = self.getdoc(user, "Salary Slip", slip)
			self.assertEqual(r.status_code, 200, user)
			self.assertEqual(self.onload_of(body, "alvoraa_recovery")["state"], "over", "control: HR does get it")
		for user in (self.w.e1_user, self.w.mgr_user):
			r, body = self.getdoc(user, "Salary Slip", slip)
			self.assertNotIn("alvoraa_recovery", body, "no key, no figure, for %s (status %s)" % (user, r.status_code))
			self.assertNotIn("Over limit", body)
		r, body = self.getdoc(self.w.e1_user, "Salary Slip", slip)
		print("\n[T181 note] the employee's own getdoc of their own submitted slip returned HTTP %s" % r.status_code)

	def test_the_check_returns_the_same_over_http_when_it_fails_and_the_form_still_loads(self):
		slip = add_slip(A, 40000, 30000, employee_id=self.w.e1)
		frappe.db.commit()
		with mock.patch.object(rl, "limit_of", side_effect=Exception("down")):
			r, body = self.getdoc(self.w.hr_user, "Salary Slip", slip)
		self.assertEqual(r.status_code, 200)
		self.assertIsNone(self.onload_of(body, "alvoraa_recovery"))
		self.assertEqual(json.loads(body)["docs"][0]["name"], slip)

	# --- the Payroll Entry line --------------------------------------------------------------------------
	def test_ac55_ac62_the_entry_line_reaches_hr_only(self):
		entry = add_entry(A, PREFIX + "PE-H")
		add_slip(A, 40000, 30000, entry=entry, employee="Meera Nair")
		frappe.db.commit()
		r, body = self.getdoc(self.w.hr_user, "Payroll Entry", entry)
		self.assertEqual(r.status_code, 200)
		self.assertEqual(self.onload_of(body, "alvoraa_recovery_entry")["names"][0]["name"], "Meera Nair")
		for user in (self.w.e1_user, self.w.mgr_user, self.w.hu_user):
			r, body = self.getdoc(user, "Payroll Entry", entry)
			self.assertNotIn("Meera Nair", body, user)
			self.assertNotIn("alvoraa_recovery_entry", body, user)
			self.assertIn(r.status_code, (403, 404), "Frappe refuses these roles the entry itself: " + user)
		r, body = self.getdoc(None, "Payroll Entry", entry)
		self.assertNotIn("Meera Nair", body)
		self.assertIn(r.status_code, (401, 403))

	def test_ac55_an_hr_manager_limited_to_company_b_cannot_open_company_as_entry(self):
		entry = add_entry(A, PREFIX + "PE-X")
		add_slip(A, 40000, 30000, entry=entry, employee="Meera Nair")
		frappe.db.commit()
		r, body = self.getdoc(self.w.hrb_user, "Payroll Entry", entry)
		self.assertEqual(r.status_code, 403)
		self.assertNotIn("Meera Nair", body)

	# --- SEC-1 and SEC-2: the Company setting, over the REST door -----------------------------------------
	def test_sec1_ac5_ac6_a_stranger_cannot_change_company_as_limit_and_the_value_stays(self):
		set_limit(A, "40")
		frappe.db.commit()
		for user in (self.w.hrb_user, self.w.hub_user, self.w.hu_user, self.w.e1_user, self.w.mgr_user):
			status, body = self.put_company(user, A, **{FIELD: "99"})
			self.assertGreaterEqual(status, 400, user)
			self.assertEqual(self.stored(), "40", "unchanged after %s tried (%s)" % (user, status))

	def test_sec1_the_set_value_door_refuses_a_stranger_too(self):
		set_limit(A, "40")
		frappe.db.commit()
		for user in (self.w.hrb_user, self.w.hub_user, self.w.e1_user):
			r = self.call(user, "POST", "/api/method/frappe.client.set_value",
			              json={"doctype": "Company", "name": A, "fieldname": FIELD, "value": "99"})
			self.assertGreaterEqual(r.status_code, 400, user)
			self.assertEqual(self.stored(), "40", user)

	def test_sec1_ac7_hr_manager_of_a_and_a_system_manager_can(self):
		for user, value in ((self.w.hr_user, "60"), (self.w.sm_user, "70")):
			status, body = self.put_company(user, A, **{FIELD: value})
			self.assertEqual(status, 200, body[:300])
			self.assertEqual(self.stored(), value, user)

	def test_sec2_ac8_bad_values_are_refused_with_the_message_and_never_clamped(self):
		set_limit(A, "40")
		frappe.db.commit()
		for bad in ("abc", "-1", "100.01", "999", "nan", "1e2", "50,5"):
			status, body = self.put_company(self.w.hr_user, A, **{FIELD: bad})
			self.assertGreaterEqual(status, 400, bad)
			self.assertIn("Enter a number from 0 to 100, or leave empty for 50.", body, bad)
			self.assertEqual(self.stored(), "40", "nothing clamped or stored after %r" % bad)

	def test_sec2_ac8_blank_zero_fifty_point_five_and_100_are_accepted_and_stored_as_typed(self):
		for good in ("0", "50.5", "100", ""):
			status, body = self.put_company(self.w.hr_user, A, **{FIELD: good})
			self.assertEqual(status, 200, "%r: %s" % (good, body[:300]))
			self.assertEqual(self.stored() or "", good, "stored exactly as typed")

	def test_ac10_an_unrelated_save_over_rest_leaves_a_blank_limit_blank_and_the_banner_still_shows_at_50(self):
		self.assertIsNone(self.stored(), "control: blank")
		status, body = self.put_company(self.w.hr_user, A, website="https://example.test/181")
		self.assertEqual(status, 200, body[:300])
		self.assertIsNone(self.stored())
		self.assertEqual(rl.limit_of(A), 50)
		frappe.db.set_value("Company", A, "website", None, update_modified=False)


# ── 5. The Company field and its guard, in-process ───────────────────────────────────────────────────────


class TestTheCompanyField(Base):
	def save_as(self, user, **values):
		frappe.set_user(user)
		try:
			doc = frappe.get_doc("Company", A)
			doc.update(values)
			doc.save()
		finally:
			frappe.set_user("Administrator")

	def test_ac1_ac2_ops29_the_field_label_placeholder_help_and_position(self):
		meta = frappe.get_meta("Company", cached=False)
		field = meta.get_field(FIELD)
		self.assertEqual(
			(field.fieldtype, field.label, field.placeholder),
			("Data", "Recovery limit (% of gross pay)", "50"),
		)
		self.assertEqual(
			field.description,
			"Caps the TOTAL taken back each month on one Salary Slip: Loan EMI + Advance Recovery + Loss Recovery. "
			"HR is warned when it goes over; the slip is not stopped. Empty means 50. 0 turns the warning off.",
		)
		self.assertEqual(
			meta.get_field(al.P_CAP).description,
			"Caps the size of ONE advance request. It does not look at what is already being recovered.",
		)
		names = [f.fieldname for f in meta.fields]
		self.assertEqual(names.index(FIELD), names.index(al.P_CAP) + 1, "next to Advance limit")
		self.assertNotEqual(FIELD, al.P_CAP)
		self.assertEqual(meta.get_field(al.P_CAP).fieldtype, "Float", "the Advance limit field kept its type")

	def test_ac12_ops26_the_field_is_not_a_loan_policy_field_and_setting_it_does_not_switch_loans_on(self):
		self.assertNotIn(FIELD, al.POLICY_FIELDS)
		fx.policy(A)
		self.assertFalse(al.policy_set(al.policy(A)), "control: no policy before")
		self.save_as(self.w.sm_user, **{FIELD: "60"})
		self.assertEqual(frappe.db.get_value("Company", A, FIELD), "60", "control: the value really is set")
		self.assertFalse(al.policy_set(al.policy(A)), "setting the recovery limit must not switch loans on")

	def test_ops28_the_column_is_text_that_can_be_empty_and_after_migrate_twice_one_row_and_no_company_touched(self):
		column = frappe.db.sql(
			"select data_type, is_nullable from information_schema.columns where table_schema=database() "
			"and table_name='tabCompany' and column_name=%s", FIELD, as_dict=True)
		self.assertEqual((column[0].data_type, column[0].is_nullable), ("varchar", "YES"))
		modified = frappe.db.get_value("Company", A, "modified")
		for _ in range(2):
			al.after_migrate()
		self.assertEqual(frappe.db.count("Custom Field", {"dt": "Company", "fieldname": FIELD}), 1)
		self.assertEqual(frappe.db.get_value("Custom Field", "Company-" + FIELD, "fieldtype"), "Data")
		self.assertEqual(frappe.db.get_value("Company", A, "modified"), modified)
		self.assertIsNone(frappe.db.get_value("Company", A, FIELD))
		self.assertEqual(frappe.db.get_value("Custom Field", "Company-" + al.P_CAP, "fieldtype"), "Float")
		self.assertEqual(frappe.db.get_value("Custom Field", "Company-" + al.P_PER_MONTH, "fieldtype"), "Int")

	def test_ac65_no_patch_line_for_this_slice(self):
		text = open(os.path.join(PKG, "patches.txt")).read()
		self.assertNotIn("recovery", text.lower())

	def test_sec1_ac5_ac6_the_guard_refuses_a_stranger_who_does_have_company_write(self):
		"""HR Manager of company B holds Company write (stock role), so only the guard stands between them and A."""
		self.assertTrue(frappe.db.exists("Custom DocPerm", {"parent": "Company", "role": "HR Manager", "write": 1})
		                or frappe.db.exists("DocPerm", {"parent": "Company", "role": "HR Manager", "write": 1}),
		                "control: the stranger can write a Company, so a refusal below is the guard's")
		set_limit(A, "40")
		with self.assertRaises(frappe.PermissionError) as caught:
			self.save_as(self.w.hrb_user, **{FIELD: "99"})
		self.assertIn("Only an HR Manager of this company or a System Manager can change the recovery limit.",
		              str(caught.exception))
		self.assertEqual(frappe.db.get_value("Company", A, FIELD), "40")
		# and the same stranger can save something else on A? not our business: only this field is guarded
		with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
			self.save_as(self.w.hu_user, **{FIELD: "99"})  # HR User B: no Company write at all
		self.assertEqual(frappe.db.get_value("Company", A, FIELD), "40")

	def test_sec1_ac7_the_right_people_save(self):
		for user, value in ((self.w.hr_user, "55"), (self.w.sm_user, "65"), ("Administrator", "75")):
			self.save_as(user, **{FIELD: value})
			self.assertEqual(frappe.db.get_value("Company", A, FIELD), value, user)

	def test_sec2_the_guard_refuses_abc_minus_1_100_01_and_nan_and_accepts_blank_0_and_100(self):
		set_limit(A, "40")
		for bad in ("abc", "-1", "100.01", "nan", "inf", "1e2", "50,5", "5 0"):
			with self.assertRaises(frappe.ValidationError, msg=bad) as caught:
				self.save_as(self.w.sm_user, **{FIELD: bad})
			self.assertIn("Enter a number from 0 to 100, or leave empty for 50.", str(caught.exception), bad)
			self.assertEqual(frappe.db.get_value("Company", A, FIELD), "40", "not clamped or stored: " + bad)
		for good in ("", "0", "100", "50.5", " 60 "):
			self.save_as(self.w.sm_user, **{FIELD: good})
			self.assertEqual(frappe.db.get_value("Company", A, FIELD) or "", good, "stored as typed, not rewritten")

	def test_ac10_a_blank_limit_survives_an_unrelated_save_and_doc_save(self):
		self.assertIsNone(frappe.db.get_value("Company", A, FIELD))
		self.save_as(self.w.hr_user, website="https://example.test/181b")
		self.assertIsNone(frappe.db.get_value("Company", A, FIELD))
		frappe.db.set_value("Company", A, "website", None, update_modified=False)
		frappe.clear_document_cache("Company", A)
		frappe.set_user(self.w.sm_user)
		frappe.client.set_value("Company", A, "website", "https://example.test/181c")
		frappe.set_user("Administrator")
		self.assertIsNone(frappe.db.get_value("Company", A, FIELD))
		frappe.db.set_value("Company", A, "website", None, update_modified=False)

	def test_an_unrelated_save_by_a_stranger_is_not_blocked_by_this_guard(self):
		"""The guard fires only when this field changes (old == new returns early)."""
		set_limit(A, "40")
		self.save_as(self.w.hrb_user, website="https://example.test/181d")
		self.assertEqual(frappe.db.get_value("Company", A, FIELD), "40")
		frappe.db.set_value("Company", A, "website", None, update_modified=False)

	def test_sec3_ac9_a_change_leaves_a_version_row_with_old_and_new(self):
		before = frappe.db.count("Version", {"ref_doctype": "Company", "docname": A})
		frappe.set_user(self.w.sm_user)
		try:
			doc = frappe.get_doc("Company", A)
			doc.set(FIELD, "60")
			doc.save(ignore_version=False)
		finally:
			frappe.set_user("Administrator")
		rows = frappe.get_all("Version", filters={"ref_doctype": "Company", "docname": A}, fields=["data", "owner"],
		                      order_by="creation desc")
		self.assertEqual(len(rows), before + 1)
		data = json.loads(rows[0].data)
		self.assertIn([FIELD, None, "60"], data["changed"])
		self.assertEqual(rows[0].owner, self.w.sm_user)

	def test_ops37_a_brand_new_company_inserts_with_the_field_blank_and_with_a_value(self):
		"""Provisioning creates the first Company as Administrator, with no 'before save' copy. The guard must pass."""
		from alvoraa_portal.tests import fixtures_043 as f43

		f43._ensure_erpnext_company_prerequisites()
		made = []
		try:
			for suffix, value in (("N", None), ("V", "60")):
				name = "T181 New Co %s %s" % (suffix, frappe.generate_hash(length=5))
				doc = frappe.get_doc({"doctype": "Company", "company_name": name, "abbr": "T1" + suffix + frappe.generate_hash(length=3).upper(),
				                      "default_currency": "INR", "country": "India", FIELD: value})
				doc.insert()
				made.append(doc.name)
				self.assertEqual(frappe.db.get_value("Company", doc.name, FIELD), value)
		finally:
			frappe.db.rollback()
		self.assertFalse(frappe.db.exists("Company", {"name": ["in", made]}) if made else False,
		                 "rolled back: no test company is left on the site")

	def test_ops37_a_new_company_created_by_a_non_admin_with_a_value_is_still_guarded(self):
		"""The other half: the new-document path is not an open door. HR Manager of B setting a limit on a new company."""
		doc = frappe.get_doc({"doctype": "Company", "company_name": "T181 Guarded", "abbr": "T1G",
		                      "default_currency": "INR", "country": "India", FIELD: "10"})
		doc.name = "T181 Guarded"
		frappe.set_user(self.w.hu_user)  # HR User: no HR Manager role, no permitted company
		try:
			with self.assertRaises(frappe.PermissionError):
				rl.guard_company_settings(doc)
		finally:
			frappe.set_user("Administrator")


# ── 6. Static pins: what a bad merge would silently drop ────────────────────────────────────────────────


class TestPins(FrappeTestCase):
	def tree(self, name):
		with open(os.path.join(PKG, name)) as fh:
			return ast.parse(fh.read())

	def assigned(self, tree, name):
		return [n for n in tree.body if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == name for t in n.targets)]

	def test_ac38_ops30_one_doctype_js_dict_every_old_key_kept_and_two_new_ones(self):
		tree = self.tree("hooks.py")
		dicts = self.assigned(tree, "doctype_js")
		self.assertEqual(len(dicts), 1, "a second dict silently drops every entry of the first")
		keys = [k.value for k in dicts[0].value.keys]
		for old in DOCTYPE_JS_BEFORE:
			self.assertIn(old, keys)
		self.assertIn("Salary Slip", keys)
		self.assertIn("Company", keys)
		self.assertEqual(len(keys), len(set(keys)), "a repeated key silently overwrites the first")
		for new in ("public/js/salary_slip_recovery.js", "public/js/company_recovery_limit.js"):
			self.assertTrue(os.path.exists(os.path.join(PKG, new)), new)
		from alvoraa_portal import hooks

		self.assertEqual(hooks.doctype_js["Salary Slip"], "public/js/salary_slip_recovery.js")
		self.assertEqual(hooks.doctype_js["Company"], "public/js/company_recovery_limit.js")
		self.assertEqual(hooks.doctype_js["Payroll Entry"], "public/js/payroll_entry_reprocess.js")

	def test_ops38_the_hooks_are_registered_and_the_earlier_company_guards_survived(self):
		from alvoraa_portal import hooks

		events = hooks.doc_events
		self.assertIn("alvoraa_portal.recovery_limit.slip_onload", self.flat(events["Salary Slip"]["onload"]))
		self.assertEqual(self.flat(events["Payroll Entry"]["onload"]), ["alvoraa_portal.recovery_limit.entry_onload"])
		company = self.flat(events["Company"]["validate"])
		for guard in ("alvoraa_portal.recovery_limit.guard_company_settings",
		              "alvoraa_portal.advance_loans.guard_company_settings",
		              "alvoraa_portal.goal_checkins.guard_company_settings"):
			self.assertIn(guard, company)
		self.assertNotIn("validate", events["Payroll Entry"], "C3: no validate hook, nothing runs while a payroll run saves")
		self.assertNotIn("alvoraa_portal.recovery_limit", " ".join(self.flat(events["Salary Slip"].get("validate", []))))
		for dotted in self.flat(events["Salary Slip"]["onload"]) + self.flat(events["Payroll Entry"]["onload"]):
			self.assertTrue(frappe.get_attr(dotted), dotted)

	@staticmethod
	def flat(value):
		return [value] if isinstance(value, str) else list(value)

	def test_ac26_the_check_functions_never_message_throw_publish_or_alert(self):
		"""Code, not comments: the call names in the two onload bodies and the rule."""
		tree = self.tree("recovery_limit.py")
		banned = {"msgprint", "throw", "publish_realtime", "show_alert", "sendmail", "insert", "add_comment"}
		for node in tree.body:
			if isinstance(node, ast.FunctionDef) and node.name in ("slip_onload", "entry_onload", "result", "limit_of"):
				used = {n.attr for n in ast.walk(node) if isinstance(n, ast.Attribute)} | \
				       {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
				self.assertEqual(used & banned, set(), node.name)

	def test_sec4_ac61_no_new_door_no_allow_guest_no_whitelist_no_ignore_permissions_no_get_all(self):
		tree = self.tree("recovery_limit.py")
		used = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | \
		       {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
		       {k.arg for n in ast.walk(tree) if isinstance(n, ast.Call) for k in n.keywords}
		self.assertEqual(used & {"whitelist", "allow_guest", "get_all", "db_set", "set_value"}, set())
		# B1: exactly one ignore_permissions that skips the check, the Error Log insert in _log_failure, and nowhere
		# else. `ignore_permissions=False` (the Payroll Entry subquery asking for the reader's scope) is not a bypass.
		hits = [(f.name, k.arg) for f in tree.body if isinstance(f, ast.FunctionDef) for n in ast.walk(f)
		        if isinstance(n, ast.Call) for k in n.keywords if k.arg == "ignore_permissions"
		        and not (isinstance(k.value, ast.Constant) and k.value.value is False)]
		self.assertEqual(hits, [("_log_failure", "ignore_permissions")])

	def test_ac60_ops34_no_forbidden_word_in_any_text_the_user_sees(self):
		words = re.compile(r"blocked|refused|violation|compliant|lawful", re.I)
		shown = []
		tree = self.tree("recovery_limit.py")
		for node in ast.walk(tree):
			if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "_":
				shown += [a.value for a in node.args if isinstance(a, ast.Constant)]
		for js in ("salary_slip_recovery.js", "company_recovery_limit.js"):
			text = open(os.path.join(PKG, "public", "js", js)).read()
			shown += [m[1] for m in re.findall(r"__\((['\"`])(.*?)\1", text)]
		text = open(os.path.join(PKG, "public", "js", "payroll_entry_reprocess.js")).read()
		start = text.index("function recovery_limit_line")
		shown += [m[1] for m in re.findall(r"__\((['\"`])(.*?)\1", text[start:text.index("function selected_employees")])]
		shown += [al_field for al_field in [frappe.get_meta("Company", cached=False).get_field(FIELD).description,
		                                    frappe.get_meta("Company", cached=False).get_field(FIELD).label]]
		self.assertGreaterEqual(len(shown), 12, "control: the scan really found the sentences")
		self.assertEqual([s for s in shown if words.search(s)], [])


# ── 7. The three screens' JavaScript, run in Node with the form stubbed ──────────────────────────────────


NODE_HEAD = r"""
const fs = require("fs");
const forms = {};
global.__ = (s, a) => (a ? s.replace(/\{(\d+)\}/g, (m, i) => a[i]) : s);
global.get_currency_symbol = () => "₹";
global.frappe = { ui: { form: { on: (dt, h) => { forms[dt] = h; } } },
  utils: { escape_html: (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;") }, show_alert: (a) => { global.__alert = a; } };
function run(file) { (0, eval)(fs.readFileSync(file, "utf8")); }
function frm(onload, docstatus) {
  const out = { headline: null, colour: null, indicator: null };
  return { out, doc: { docstatus, currency: "INR", __onload: onload },
    dashboard: { set_headline_alert: (h, c) => { out.headline = h; out.colour = c; } },
    page: { set_indicator: (t, c) => { out.indicator = [t, c]; } } };
}
"""


class TestTheScreensDrawWhatTheServerSends(FrappeTestCase):
	"""AC-3, AC-29, AC-33, AC-47 to 50, C5. Node runs the shipped files. Frappe's escape_html is stubbed with the same
	five replacements; the real one is exercised in the browser journey (report section 7)."""

	def node(self, body):
		js = os.path.join(PKG, "public", "js")
		script = NODE_HEAD + "const JS=%s;\n" % json.dumps(js) + body
		done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=60)
		self.assertEqual(done.returncode, 0, done.stderr[-800:])
		return json.loads(done.stdout.strip().splitlines()[-1])

	def test_ac3_the_live_line_under_the_company_field(self):
		got = self.node("""run(JS+"/company_recovery_limit.js");
		  console.log(JSON.stringify(["", null, "60", "0", "150", "abc", "50.5", "-1", " 7 "].map(recovery_limit_line)));""")
		self.assertEqual(got, ["Empty: the limit is 50%.", "Empty: the limit is 50%.", "The limit is 60%.",
		                       "0: the warning is off for this company.",
		                       "Enter a number from 0 to 100, or leave empty for 50.",
		                       "Enter a number from 0 to 100, or leave empty for 50.",
		                       "The limit is 50.5%.", "Enter a number from 0 to 100, or leave empty for 50.",
		                       "The limit is 7%."])

	def test_ac4_the_save_note_shows_only_when_the_value_changed(self):
		got = self.node("""run(JS+"/company_recovery_limit.js"); const h = forms["Company"];
		  const f = { doc: { alvoraa_recovery_limit_pct: "60" }, fields_dict: {}, is_dirty: () => false };
		  h.refresh(f); h.after_save(f); const unchanged = global.__alert || null;
		  f.doc.alvoraa_recovery_limit_pct = "70"; h.after_save(f);
		  console.log(JSON.stringify([unchanged, global.__alert]));""")
		self.assertIsNone(got[0])
		self.assertEqual(got[1]["message"], "Saved. The new limit shows the next time HR opens a slip or a payroll run.")

	OVER = {"state": "over", "total": 22000, "gross": 40000, "pct": "55", "limit": "50",
	        "parts": {"Loan EMI": 12000, "Advance Recovery": 6000, "Loss Recovery": 4000}}

	def banner(self, data, docstatus):
		return self.node("""run(JS+"/salary_slip_recovery.js");
		  const f = frm({ alvoraa_recovery: %s }, %d); forms["Salary Slip"].refresh(f); console.log(JSON.stringify(f.out));"""
		                 % (json.dumps(data), docstatus))

	def test_ac29_the_draft_banner_words_figures_and_chip(self):
		out = self.banner(self.OVER, 0)
		self.assertEqual(out["colour"], "orange")
		for text in ("Over limit",
		             "Loan and advance recovery is ₹22,000, which is 55% of gross pay ₹40,000 on this slip. "
		             "The company limit is 50%.",
		             "Loan EMI ₹12,000 · Advance Recovery ₹6,000 · Loss Recovery ₹4,000 · Total ₹22,000",
		             "You can still submit this slip."):
			self.assertIn(text, out["headline"])
		self.assertEqual(out["indicator"], ["Draft · Over limit", "orange"])

	def test_ac33_a_submitted_slip_keeps_the_banner_without_the_submit_sentence_or_chip(self):
		out = self.banner(self.OVER, 1)
		self.assertIn("Over limit", out["headline"])
		self.assertNotIn("You can still submit this slip.", out["headline"])
		self.assertIsNone(out["indicator"])

	def test_ac32_ac34_ac35_within_cancelled_or_missing_data_draws_nothing(self):
		self.assertIsNone(self.banner(dict(self.OVER, state="within"), 0)["headline"])
		self.assertIsNone(self.banner(self.OVER, 2)["headline"])
		self.assertIsNone(self.banner(None, 0)["headline"])

	def test_ac37_a_form_with_no_onload_key_draws_nothing_for_an_employee(self):
		got = self.node("""run(JS+"/salary_slip_recovery.js");
		  const f = frm({}, 1); forms["Salary Slip"].refresh(f); console.log(JSON.stringify(f.out));""")
		self.assertIsNone(got["headline"])

	def entry_line(self, data):
		return self.node("""run(JS+"/payroll_entry_reprocess.js"); const f = frm({ alvoraa_recovery_entry: %s }, 1);
		  recovery_limit_line(f); console.log(JSON.stringify(f.out));""" % json.dumps(data))

	def test_ac47_ac48_the_entry_line_with_names_as_links_and_and_n_more(self):
		names = [{"slip": "SAL-1", "name": "Meera Nair"}, {"slip": "SAL-2", "name": "Arjun Rao"}]
		out = self.entry_line({"total": 40, "over": 2, "names": names})
		self.assertEqual(out["colour"], "orange")
		self.assertIn("2 of 40 slips are over the recovery limit", out["headline"])
		self.assertIn('<a href="/app/salary-slip/SAL-1">Meera Nair</a>, <a href="/app/salary-slip/SAL-2">Arjun Rao</a>',
		              out["headline"])
		self.assertNotIn("more", out["headline"])
		ten = [{"slip": "S%d" % i, "name": "P%d" % i} for i in range(10)]
		self.assertIn("and 4 more", self.entry_line({"total": 40, "over": 14, "names": ten})["headline"])

	def test_ac49_ac50_neutral_when_none_over_and_off_message(self):
		neutral = self.entry_line({"total": 40, "over": 0, "names": []})
		# Her decision, 16 Dec 2026: neutral, not green. Green reads as "lawful", but only 3 deduction heads are counted.
		self.assertEqual(neutral["colour"], "blue")
		self.assertIn("0 of 40 slips are over the recovery limit.", neutral["headline"])
		off = self.entry_line({"limit_off": 1})
		self.assertIn("The recovery limit is off for this company, so slips are not checked.", off["headline"])

	def test_c5_a_name_with_markup_is_drawn_as_text_and_the_slip_id_is_url_encoded(self):
		evil = "<img src=x onerror=alert(1)>"
		out = self.entry_line({"total": 1, "over": 1, "names": [{"slip": 'S"><script>1</script>', "name": evil}]})
		self.assertNotIn("<img", out["headline"])
		self.assertNotIn("<script", out["headline"])
		self.assertIn("&lt;img src=x onerror=alert(1)&gt;", out["headline"])
		self.assertIn("/app/salary-slip/S%22%3E%3Cscript%3E1%3C%2Fscript%3E", out["headline"])

	def test_c5_the_slip_banner_escapes_a_hostile_component_name(self):
		data = dict(self.OVER, parts={"<b onmouseover=1>Loan": 5})
		self.assertNotIn("<b onmouseover", self.banner(data, 0)["headline"])
