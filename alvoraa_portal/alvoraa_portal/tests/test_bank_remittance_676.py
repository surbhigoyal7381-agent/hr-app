"""ALV-676: the bank file says who it leaves out.

The Bank Remittance report decides, per salary slip, whether that person goes into
the file for the bank. A slip that fails any of its four conditions was dropped in
silence - no count, no warning, no list - so a file missing 146 of DTC's 494 active
people looked exactly like a finished one. (146 of 494 is real: read on
dtc.alvoraa.co on 13 Dec 2026. Every one of them has no account number, no bank
name and no IFSC.)

The conditions are unchanged. What these tests hold in place is that the report now
returns a third value naming everybody it left out, grouped by what to do about it,
and that it still returns nothing extra when it left nobody out.

WHY THIS FILE LIVES IN alvoraa_portal AND NOT NEXT TO THE REPORT. The `payroll` CI
part builds its own site and runs `bench run-tests --doctype` for six named doctypes
(Expense Claim, Employee Advance, Leave Encashment, Gratuity, Full and Final
Statement, Salary Withholding). It runs no reports at all. A test next to the report
would never be executed - green for ever, proving nothing. CI parts 1-6 do run
alvoraa_portal's tests, and `test_site` installs hrms (ci.yml:640), so the import
below resolves and these tests actually run.

No site rows are created. `omission_reason` and `omission_message` are pure
functions over the slip dicts the report already builds, and the one `execute` test
stands in for the three functions that read the database, so the real loop runs on
known slips.
"""

import unittest
from datetime import datetime
from unittest import mock

import frappe

from hrms.payroll.report.bank_remittance.bank_remittance import (
	NO_BANK_DETAILS,
	NO_COMPANY_ACCOUNT,
	NOT_SUBMITTED,
	WITHHELD,
	execute,
	omission_reason,
	report_message,
)

MODULE = "hrms.payroll.report.bank_remittance.bank_remittance"


def slip(employee="HR-0001", name="Ramesh Kumar", **over):
	"""A salary slip shaped the way get_salary_slips returns it."""
	row = frappe._dict(
		employee=employee,
		employee_name=name,
		bank_name="State Bank of India",
		bank_account_no="30012345678",
		ifsc_code="SBIN0001234",
		debit_acc_no="90098765432",
		status="Submitted",
		net_pay=25000,
		payroll_entry="PE-0001",
		modified=datetime(2026, 12, 13, 10, 0, 0),
	)
	row.update(over)
	return row


class TestOmissionReason(unittest.TestCase):
	"""Which single reason a slip is reported under."""

	def test_a_complete_submitted_slip_is_in_the_file(self):
		self.assertIsNone(omission_reason(slip()))

	def test_paid_counts_as_in_the_file(self):
		self.assertIsNone(omission_reason(slip(status="Paid")))

	def test_no_account_number_is_the_bank_details_reason(self):
		self.assertEqual(omission_reason(slip(bank_account_no="")), NO_BANK_DETAILS)

	def test_no_bank_name_is_the_bank_details_reason(self):
		self.assertEqual(omission_reason(slip(bank_name=None)), NO_BANK_DETAILS)

	def test_a_draft_slip_is_the_not_submitted_reason(self):
		self.assertEqual(omission_reason(slip(status="Draft")), NOT_SUBMITTED)

	def test_a_withheld_slip_is_its_own_reason_and_is_not_told_to_submit(self):
		self.assertEqual(omission_reason(slip(status="Withheld")), WITHHELD)
		html = report_message([(WITHHELD, slip(status="Withheld"))])
		self.assertIn("withheld on purpose", html)
		self.assertNotIn("Submit the slip", html)

	def test_no_company_account_is_the_company_account_reason(self):
		self.assertEqual(omission_reason(slip(debit_acc_no=None)), NO_COMPANY_ACCOUNT)

	def test_the_company_account_outranks_the_others(self):
		"""Nothing in the run can be paid, so that is the reason worth showing."""
		both = slip(debit_acc_no=None, bank_account_no="", status="Draft")
		self.assertEqual(omission_reason(both), NO_COMPANY_ACCOUNT)

	def test_not_submitted_outranks_missing_bank_details(self):
		self.assertEqual(omission_reason(slip(status="Draft", bank_name="")), NOT_SUBMITTED)


class TestReportMessage(unittest.TestCase):
	"""What the payroll person is told."""

	def test_nothing_left_out_says_nothing(self):
		self.assertIsNone(report_message([]))

	def test_the_headline_counts_everybody_left_out(self):
		omissions = [
			(NO_BANK_DETAILS, slip("HR-0001", "Ramesh Kumar", bank_account_no="")),
			(NO_BANK_DETAILS, slip("HR-0002", "Sunita Devi", bank_account_no="")),
			(NOT_SUBMITTED, slip("HR-0003", "Anil Sharma", status="Draft")),
		]
		html = report_message(omissions)
		self.assertIn("3 people are not in this file.", html)

	def test_one_person_is_not_called_people(self):
		html = report_message([(NO_BANK_DETAILS, slip(bank_account_no=""))])
		self.assertIn("1 person is not in this file.", html)
		self.assertNotIn("1 people", html)

	def test_every_person_is_named_with_their_id(self):
		omissions = [
			(NO_BANK_DETAILS, slip("HR-0231", "Ramesh Kumar", bank_account_no="")),
			(NO_BANK_DETAILS, slip("HR-0244", "Sunita Devi", bank_account_no="")),
		]
		html = report_message(omissions)
		self.assertIn("HR-0231 Ramesh Kumar", html)
		self.assertIn("HR-0244 Sunita Devi", html)

	def test_nobody_is_trimmed_out_of_a_long_list(self):
		"""Showing 20 of 146 and hiding the rest is the same fault, smaller."""
		omissions = [
			(NO_BANK_DETAILS, slip("HR-%04d" % i, "Person %d" % i, bank_account_no="")) for i in range(1, 147)
		]
		html = report_message(omissions)
		self.assertIn("146 people are not in this file.", html)
		for i in (1, 73, 146):
			self.assertIn("HR-%04d Person %d" % (i, i), html)

	def test_each_reason_carries_its_own_count_and_its_own_fix(self):
		omissions = [
			(NO_BANK_DETAILS, slip("HR-0001", "Ramesh Kumar", bank_account_no="")),
			(NO_BANK_DETAILS, slip("HR-0002", "Sunita Devi", bank_account_no="")),
			(NOT_SUBMITTED, slip("HR-0003", "Anil Sharma", status="Draft")),
		]
		html = report_message(omissions)
		self.assertIn("(2)", html)
		self.assertIn("(1)", html)
		self.assertIn("Add the account number", html)
		self.assertIn("Submit the slip", html)

	def test_a_reason_nobody_hit_is_not_mentioned(self):
		html = report_message([(NO_BANK_DETAILS, slip(bank_account_no=""))])
		self.assertNotIn("Payment Account", html)
		self.assertNotIn("Submit the slip", html)

	def test_a_person_with_slips_in_several_runs_is_counted_and_named_once(self):
		omissions = [
			(
				NO_BANK_DETAILS,
				slip(
					"HR-0001",
					"Ramesh Kumar",
					bank_account_no="",
					payroll_entry="PE-%d" % i,
				),
			)
			for i in range(12)
		]
		html = report_message(omissions)
		self.assertIn("1 person is not in this file.", html)
		self.assertIn("(1)", html)
		self.assertEqual(html.count("HR-0001 Ramesh Kumar"), 1)

	def test_the_bank_details_advice_does_not_promise_a_re_run_will_fix_it(self):
		"""A slip keeps the bank details it was made with (salary_slip.py
		pull_emp_details), so fixing the Employee and re-running changes nothing."""
		html = report_message([(NO_BANK_DETAILS, slip(bank_account_no=""))])
		self.assertIn("create the slip again", html)
		self.assertNotIn("then run this report again", html)

	def test_people_held_back_by_user_permissions_are_counted_not_silent(self):
		html = report_message([], [], 23)
		self.assertIn("23 more people are affected", html)

	def test_a_name_with_markup_in_it_cannot_inject_html(self):
		evil = slip("HR-0009", "<img src=x onerror=alert(1)>", bank_account_no="")
		html = report_message([(NO_BANK_DETAILS, evil)])
		self.assertNotIn("<img", html)
		self.assertIn("&lt;img", html)


class TestTheIfscWarning(unittest.TestCase):
	"""These people ARE in the file. Being in it is not the same as being paid.

	A person with an account number but no IFSC is exported with an empty IFSC
	column. Most Indian bank uploads need one, so the bank may refuse that row -
	and the file still looked complete. That is the ALV-676 fault wearing a
	different hat, so the report says so too.
	"""

	def test_a_person_with_no_ifsc_is_warned_about_but_still_in_the_file(self):
		html = report_message([], [slip("HR-0007", "Meena Rani", ifsc_code="")])
		self.assertIn("1 person is in this file but the bank may refuse them.", html)
		self.assertIn("HR-0007 Meena Rani", html)
		self.assertNotIn("not in this file", html)

	def test_several_are_counted(self):
		html = report_message([], [slip("HR-0007", "A", ifsc_code=""), slip("HR-0008", "B", ifsc_code="")])
		self.assertIn("2 people are in this file but the bank may refuse them.", html)

	def test_the_warning_says_what_to_fix(self):
		html = report_message([], [slip(ifsc_code="")])
		self.assertIn("Add the IFSC", html)

	def test_both_problems_are_reported_together_and_kept_apart(self):
		html = report_message(
			[(NO_BANK_DETAILS, slip("HR-0001", "Ramesh Kumar", bank_account_no=""))],
			[slip("HR-0007", "Meena Rani", ifsc_code="")],
		)
		self.assertIn("1 person is not in this file.", html)
		self.assertIn("1 person is in this file but the bank may refuse them.", html)
		self.assertIn("HR-0001 Ramesh Kumar", html)
		self.assertIn("HR-0007 Meena Rani", html)

	def test_nobody_is_trimmed_out_of_a_long_ifsc_list(self):
		slips = [slip("HR-%04d" % i, "Person %d" % i, ifsc_code="") for i in range(1, 147)]
		html = report_message([], slips)
		self.assertIn("146 people are in this file", html)
		for i in (1, 73, 146):
			self.assertIn("HR-%04d Person %d" % (i, i), html)

	def test_nothing_to_warn_about_says_nothing(self):
		"""Who has no IFSC is decided by the loop, not here - see TestExecuteWiring.
		This function is given the list and does not second-guess it."""
		self.assertIsNone(report_message([], []))

	def test_a_name_with_markup_in_it_cannot_inject_html(self):
		evil = slip("HR-0009", "<b>boom</b>", ifsc_code="")
		html = report_message([], [evil])
		self.assertNotIn("<b>boom", html)
		self.assertIn("&lt;b&gt;boom", html)


class TestTheMessageCannotBeTimedOut(unittest.TestCase):
	"""Frappe must not be allowed to switch the message off behind our backs.

	Frappe starts a 15-second timer on every script report run and, if one run
	crosses it, sets prepared_report = 1 on the Report for ever. The report page
	then refuses to draw a message at all (query_report.js:841 guards on
	`!data.prepared_report`). On DTC's 494-person run that is one slow afternoon
	away, and it would put the report back to saying nothing.

	This is not a tautology test. It is a guard: the day somebody re-syncs this
	report from upstream Frappe HR, which does not carry the flag, this fails.
	"""

	def test_the_report_disables_prepared_report_automation(self):
		import json
		import os

		path = os.path.join(
			frappe.get_app_path("hrms"),
			"payroll",
			"report",
			"bank_remittance",
			"bank_remittance.json",
		)
		with open(path, encoding="utf-8") as f:
			report = json.load(f)
		self.assertEqual(
			report.get("disable_prepared_report_automation"),
			1,
			"Without this, a run over 15 seconds silently stops the report showing "
			"who was left out of the bank file - ALV-676 all over again.",
		)


class TestTheFlagReachesAnExistingSite(unittest.TestCase):
	"""The flag in the JSON file is worthless if an existing site never imports it.

	Frappe skips a Report whose file "modified" is not newer than the database row
	(frappe/modules/import_file.py: no hash is kept for a Report). Every real site
	holds this Report with modified = 2020-05-28 00:08:08.097494 and no flag. This
	test puts the row back into that state and runs the same import `bench migrate`
	runs. A fresh CI site never needs the bump, which is why it is tested this way.
	"""

	def setUp(self):
		self.original = frappe.db.get_value(
			"Report",
			"Bank Remittance",
			["modified", "disable_prepared_report_automation"],
			as_dict=True,
		)
		if not self.original:
			self.skipTest("Report 'Bank Remittance' is not installed on this site")

	def tearDown(self):
		frappe.db.rollback()

	def test_migrate_switches_the_flag_on_for_a_site_that_has_the_old_row(self):
		from frappe.modules.import_file import import_file_by_path

		frappe.db.set_value(
			"Report",
			"Bank Remittance",
			{
				"modified": "2020-05-28 00:08:08.097494",
				"disable_prepared_report_automation": 0,
			},
			update_modified=False,
		)
		path = frappe.get_app_path("hrms", "payroll", "report", "bank_remittance", "bank_remittance.json")

		import_file_by_path(path, force=False)

		self.assertEqual(
			frappe.db.get_value("Report", "Bank Remittance", "disable_prepared_report_automation"),
			1,
			"The report file was skipped on import, so an existing site never gets the "
			'flag. Bump "modified" in bank_remittance.json.',
		)


class TestExecuteWiring(unittest.TestCase):
	"""The real loop, over known slips, with only the database reads stood in for."""

	def run_report(self, slips):
		with (
			mock.patch(MODULE + ".get_bank_accounts", return_value=["Bank - X"]),
			mock.patch(MODULE + ".get_payroll_entries", return_value=[frappe._dict(name="PE-0001")]),
			mock.patch(MODULE + ".get_salary_slips", return_value=slips),
			mock.patch(MODULE + ".get_emp_bank_ifsc_code"),
			mock.patch("frappe.get_cached_value", return_value="INR"),
		):
			return execute(frappe._dict(company="Durga Trading Company"))

	def test_the_report_returns_a_message_as_its_third_value(self):
		columns, data, message = self.run_report(
			[
				slip("HR-0001", "Ramesh Kumar"),
				slip("HR-0002", "Sunita Devi", bank_account_no=""),
			]
		)
		self.assertEqual(len(data), 1)
		self.assertEqual(data[0]["employee_name"], "HR-0001: Ramesh Kumar")
		self.assertIn("1 person is not in this file.", message)
		self.assertIn("HR-0002 Sunita Devi", message)

	def test_the_person_left_out_is_not_in_the_file(self):
		_columns, data, _message = self.run_report([slip("HR-0002", "Sunita Devi", bank_account_no="")])
		self.assertEqual(data, [])

	def test_a_missing_ifsc_is_warned_about_by_the_real_loop(self):
		"""The loop, not just the message builder, must notice it."""
		with mock.patch("frappe.db.has_column", return_value=True):
			_columns, data, message = self.run_report([slip("HR-0007", "Meena Rani", ifsc_code="")])
		self.assertEqual(len(data), 1, "this person is in the file")
		self.assertIn("the bank may refuse them", message)
		self.assertIn("HR-0007 Meena Rani", message)

	def test_no_ifsc_column_on_the_site_means_no_ifsc_warning(self):
		"""Without the Custom Field there is no IFSC column at all - ALV-678's problem."""
		with mock.patch("frappe.db.has_column", return_value=False):
			_columns, data, message = self.run_report([slip("HR-0007", "Meena Rani", ifsc_code="")])
		self.assertEqual(len(data), 1)
		self.assertIsNone(message)

	def test_a_cancelled_slip_is_not_a_missed_person_and_its_replacement_is_in_the_file(
		self,
	):
		_columns, data, message = self.run_report(
			[
				slip("HR-0001", "Ramesh Kumar", status="Cancelled"),
				slip("HR-0001", "Ramesh Kumar"),
			]
		)
		self.assertEqual(len(data), 1)
		self.assertIsNone(message)

	def test_no_salary_slips_at_all_says_why_instead_of_nothing(self):
		columns, data, message = self.run_report([])
		self.assertEqual(data, [])
		self.assertIn("No salary slips were found", message)
		self.assertIn("Payment Account is an Account of type Bank", message)

	def test_a_user_limited_by_permissions_is_not_named_people_the_table_hides(self):
		"""Same test as the table rows get; here it lets only HR-0001 through."""

		def only_hr_0001(_doctype, _columns, rows, _user):
			return [r for r in rows if r["employee_name"].startswith("HR-0001")]

		with mock.patch("frappe.desk.query_report.get_filtered_data", side_effect=only_hr_0001):
			_columns, _data, message = self.run_report(
				[
					slip("HR-0001", "Ramesh Kumar", bank_account_no=""),
					slip("HR-0002", "Sunita Devi", bank_account_no=""),
					slip("HR-0003", "Anil Sharma", status="Draft"),
				]
			)
		self.assertIn("HR-0001 Ramesh Kumar", message)
		self.assertNotIn("Sunita", message)
		self.assertNotIn("Anil", message)
		self.assertIn("1 person is not in this file.", message)
		self.assertIn("2 more people are affected", message)

	def test_a_clean_run_looks_exactly_as_it_did_before(self):
		columns, data, message = self.run_report([slip(), slip("HR-0002", "Sunita Devi")])
		self.assertEqual(len(data), 2)
		self.assertIsNone(message)
