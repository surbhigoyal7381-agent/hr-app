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
	execute,
	omission_message,
	omission_reason,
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

	def test_a_cancelled_slip_is_the_not_submitted_reason(self):
		self.assertEqual(omission_reason(slip(status="Cancelled")), NOT_SUBMITTED)

	def test_no_company_account_is_the_company_account_reason(self):
		self.assertEqual(omission_reason(slip(debit_acc_no=None)), NO_COMPANY_ACCOUNT)

	def test_the_company_account_outranks_the_others(self):
		"""Nothing in the run can be paid, so that is the reason worth showing."""
		both = slip(debit_acc_no=None, bank_account_no="", status="Draft")
		self.assertEqual(omission_reason(both), NO_COMPANY_ACCOUNT)

	def test_not_submitted_outranks_missing_bank_details(self):
		self.assertEqual(omission_reason(slip(status="Draft", bank_name="")), NOT_SUBMITTED)


class TestOmissionMessage(unittest.TestCase):
	"""What the payroll person is told."""

	def test_nothing_left_out_says_nothing(self):
		self.assertIsNone(omission_message([]))

	def test_the_headline_counts_everybody_left_out(self):
		omissions = [
			(NO_BANK_DETAILS, slip("HR-0001", "Ramesh Kumar", bank_account_no="")),
			(NO_BANK_DETAILS, slip("HR-0002", "Sunita Devi", bank_account_no="")),
			(NOT_SUBMITTED, slip("HR-0003", "Anil Sharma", status="Draft")),
		]
		html = omission_message(omissions)
		self.assertIn("3 people are not in this file.", html)

	def test_one_person_is_not_called_people(self):
		html = omission_message([(NO_BANK_DETAILS, slip(bank_account_no=""))])
		self.assertIn("1 person is not in this file.", html)
		self.assertNotIn("1 people", html)

	def test_every_person_is_named_with_their_id(self):
		omissions = [
			(NO_BANK_DETAILS, slip("HR-0231", "Ramesh Kumar", bank_account_no="")),
			(NO_BANK_DETAILS, slip("HR-0244", "Sunita Devi", bank_account_no="")),
		]
		html = omission_message(omissions)
		self.assertIn("HR-0231 Ramesh Kumar", html)
		self.assertIn("HR-0244 Sunita Devi", html)

	def test_nobody_is_trimmed_out_of_a_long_list(self):
		"""Showing 20 of 146 and hiding the rest is the same fault, smaller."""
		omissions = [
			(NO_BANK_DETAILS, slip("HR-%04d" % i, "Person %d" % i, bank_account_no=""))
			for i in range(1, 147)
		]
		html = omission_message(omissions)
		self.assertIn("146 people are not in this file.", html)
		for i in (1, 73, 146):
			self.assertIn("HR-%04d Person %d" % (i, i), html)

	def test_each_reason_carries_its_own_count_and_its_own_fix(self):
		omissions = [
			(NO_BANK_DETAILS, slip("HR-0001", "Ramesh Kumar", bank_account_no="")),
			(NO_BANK_DETAILS, slip("HR-0002", "Sunita Devi", bank_account_no="")),
			(NOT_SUBMITTED, slip("HR-0003", "Anil Sharma", status="Draft")),
		]
		html = omission_message(omissions)
		self.assertIn("(2)", html)
		self.assertIn("(1)", html)
		self.assertIn("Add the account number", html)
		self.assertIn("Submit the slip", html)

	def test_a_reason_nobody_hit_is_not_mentioned(self):
		html = omission_message([(NO_BANK_DETAILS, slip(bank_account_no=""))])
		self.assertNotIn("Payment Account", html)
		self.assertNotIn("Submit the slip", html)

	def test_a_name_with_markup_in_it_cannot_inject_html(self):
		evil = slip("HR-0009", "<img src=x onerror=alert(1)>", bank_account_no="")
		html = omission_message([(NO_BANK_DETAILS, evil)])
		self.assertNotIn("<img", html)
		self.assertIn("&lt;img", html)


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


class TestExecuteWiring(unittest.TestCase):
	"""The real loop, over known slips, with only the database reads stood in for."""

	def run_report(self, slips):
		with mock.patch(MODULE + ".get_bank_accounts", return_value=["Bank - X"]), mock.patch(
			MODULE + ".get_payroll_entries", return_value=[frappe._dict(name="PE-0001")]
		), mock.patch(MODULE + ".get_salary_slips", return_value=slips), mock.patch(
			MODULE + ".get_emp_bank_ifsc_code"
		), mock.patch(
			"frappe.get_cached_value", return_value="INR"
		):
			return execute(frappe._dict(company="Durga Trading Company"))

	def test_the_report_returns_a_message_as_its_third_value(self):
		columns, data, message = self.run_report(
			[slip("HR-0001", "Ramesh Kumar"), slip("HR-0002", "Sunita Devi", bank_account_no="")]
		)
		self.assertEqual(len(data), 1)
		self.assertEqual(data[0]["employee_name"], "HR-0001: Ramesh Kumar")
		self.assertIn("1 person is not in this file.", message)
		self.assertIn("HR-0002 Sunita Devi", message)

	def test_the_person_left_out_is_not_in_the_file(self):
		_columns, data, _message = self.run_report(
			[slip("HR-0002", "Sunita Devi", bank_account_no="")]
		)
		self.assertEqual(data, [])

	def test_a_clean_run_looks_exactly_as_it_did_before(self):
		columns, data, message = self.run_report([slip(), slip("HR-0002", "Sunita Devi")])
		self.assertEqual(len(data), 2)
		self.assertIsNone(message)
