# Copyright (c) 2013, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt


import frappe
from frappe import _, get_all


def execute(filters=None):
	columns = [
		{
			"label": _("Payroll Number"),
			"fieldtype": "Link",
			"fieldname": "payroll_no",
			"options": "Payroll Entry",
			"width": 150,
		},
		{
			"label": _("Debit A/C Number"),
			"fieldtype": "Int",
			"fieldname": "debit_account",
			"hidden": 1,
			"width": 200,
		},
		{
			"label": _("Payment Date"),
			"fieldtype": "Data",
			"fieldname": "payment_date",
			"width": 100,
		},
		{
			"label": _("Employee Name"),
			"fieldtype": "Link",
			"fieldname": "employee_name",
			"options": "Employee",
			"width": 200,
		},
		{"label": _("Bank Name"), "fieldtype": "Data", "fieldname": "bank_name", "width": 50},
		{
			"label": _("Employee A/C Number"),
			"fieldtype": "Int",
			"fieldname": "employee_account_no",
			"width": 50,
		},
	]

	if frappe.db.has_column("Employee", "ifsc_code"):
		columns.append({"label": _("IFSC Code"), "fieldtype": "Data", "fieldname": "bank_code", "width": 100})

	columns += [
		{"label": _("Currency"), "fieldtype": "Data", "fieldname": "currency", "width": 50},
		{
			"label": _("Net Salary Amount"),
			"fieldtype": "Currency",
			"options": "currency",
			"fieldname": "amount",
			"width": 100,
		},
	]

	data = []

	accounts = get_bank_accounts()
	payroll_entries = get_payroll_entries(accounts, filters)
	salary_slips = get_salary_slips(payroll_entries)

	has_ifsc = frappe.db.has_column("Employee", "ifsc_code")
	if has_ifsc:
		get_emp_bank_ifsc_code(salary_slips)

	omissions = []
	no_ifsc = []

	for salary in salary_slips:
		reason = omission_reason(salary)
		if reason:
			omissions.append((reason, salary))
			continue

		# In the file, but the bank may refuse the row. See report_message().
		if has_ifsc and not salary.ifsc_code:
			no_ifsc.append(salary)

		row = {
			"payroll_no": salary.payroll_entry,
			"debit_account": salary.debit_acc_no,
			"payment_date": frappe.utils.formatdate(salary.modified.strftime("%Y-%m-%d")),
			"bank_name": salary.bank_name,
			"employee_account_no": salary.bank_account_no,
			"bank_code": salary.ifsc_code,
			"employee_name": salary.employee + ": " + salary.employee_name,
			"currency": frappe.get_cached_value("Company", filters.company, "default_currency"),
			"amount": salary.net_pay,
		}
		data.append(row)

	return columns, data, report_message(omissions, no_ifsc)


# ALV-676. The four conditions below have always decided who goes into the bank
# file. They are unchanged. What changed is that the report used to drop a slip
# that failed any of them and say nothing at all - no count, no warning, no list -
# so a file missing 146 of 494 people looked exactly like a finished one, and the
# first anyone heard of it was the people who were not paid.
#
# A slip is reported under ONE reason, the most blocking first, because the three
# have three different fixes:
#
#   NO_COMPANY_ACCOUNT  the whole payroll run has no bank account to pay from
#   NOT_SUBMITTED       this slip is still a draft, or was cancelled
#   NO_BANK_DETAILS     this person has no account number or bank name
#
# And one warning that is NOT an omission. A person with an account number but no
# IFSC goes INTO the file, with an empty IFSC column. Most Indian bank uploads need
# one, so the bank may refuse that row - the money does not move and the file still
# looked complete. Being in the file is not the same as being paid, so the report
# says so. (The column itself is only there at all when the Employee has an
# ifsc_code field: it is a Custom Field created by Frappe HR's India setup, not a
# standard one. ALV-678.)
#
# THE MESSAGE CAN BE SWITCHED OFF BY A TIMER, SO THE TIMER IS SWITCHED OFF.
# Frappe starts a 15-second timer on every script report run and, if one run
# crosses it, sets prepared_report = 1 on the Report for ever
# (frappe/core/doctype/report/report.py:186-197). From then on the report page
# refuses to draw a message at all:
#
#     if (data.message && !data.prepared_report) this.show_report_message(...)
#     frappe/public/js/frappe/views/reports/query_report.js:841
#
# So on a 494-person payroll run, one slow afternoon would have put this report
# back to saying nothing - the same silence, reintroduced by a timer, and nobody
# would have connected it to a run weeks earlier. bank_remittance.json therefore
# carries disable_prepared_report_automation = 1. The cost is that a slow run
# makes the user wait instead of going to a background job; a wait is worth more
# than a warning that disappears.

NO_COMPANY_ACCOUNT = "no_company_account"
NOT_SUBMITTED = "not_submitted"
NO_BANK_DETAILS = "no_bank_details"

# Not an omission. These people ARE in the file - see report_message().
NO_IFSC = "no_ifsc"


def omission_reason(salary):
	"""Why this salary slip is not in the bank file, or None when it is in it."""
	if not salary.debit_acc_no:
		return NO_COMPANY_ACCOUNT
	if salary.status not in ["Submitted", "Paid"]:
		return NOT_SUBMITTED
	if not salary.bank_name or not salary.bank_account_no:
		return NO_BANK_DETAILS
	return None


def named(slips):
	"""The people, as "id name", escaped, in one line. Never trimmed."""
	return ", ".join(
		frappe.utils.escape_html("{0} {1}".format(s.employee, s.employee_name or ""))
		for s in slips
	)


def block(count, heading, slips):
	"""One heading, its count, and everybody it applies to in a scrolling box."""
	return (
		'<p style="margin-top:8px"><b>({0})</b> {1}</p>'
		'<div style="max-height:120px;overflow-y:auto;font-size:12px">{2}</div>'
	).format(count, heading, named(slips))


def report_message(omissions, no_ifsc=None):
	"""The report's message: what this file will not do, and what to do about it.

	Two different problems, and they are different on purpose:

	  * omissions - these people are NOT in the file. They will not be paid by it.
	  * no_ifsc   - these people ARE in the file, with an empty IFSC column. Most
	                Indian bank uploads need one, so the bank may refuse those rows.
	                Being in the file is not the same as being paid.

	Returns None when there is nothing to say, so a clean run looks exactly as it
	did before.

	Nobody is trimmed out of either list. Showing 20 of 146 and hiding the rest is
	the same fault in a smaller size, so the lists are complete and the boxes
	scroll.
	"""
	no_ifsc = no_ifsc or []
	if not omissions and not no_ifsc:
		return None

	headings = {
		NO_COMPANY_ACCOUNT: _(
			"This payroll run has no company bank account, so nobody in it can be paid "
			"by this file. Set the Payment Account on the Payroll Entry, then run this "
			"report again."
		),
		NOT_SUBMITTED: _(
			"Salary slip not submitted yet. Submit the slip, then run this report again."
		),
		NO_BANK_DETAILS: _(
			"No bank details on the employee record. Add the account number and the bank "
			"name on the Employee, then run this report again."
		),
		NO_IFSC: _(
			"No IFSC on the employee record, so this row has an empty IFSC column. Most "
			"Indian bank uploads need one and the bank may refuse the row. Add the IFSC "
			"on the Employee, then run this report again."
		),
	}

	parts = []

	if omissions:
		total = len(omissions)
		parts.append(
			"<p><b>{0}</b></p>".format(
				_("{0} people are not in this file.").format(total)
				if total > 1
				else _("1 person is not in this file.")
			)
		)

		grouped = {}
		for reason, salary in omissions:
			grouped.setdefault(reason, []).append(salary)

		for reason in (NO_COMPANY_ACCOUNT, NOT_SUBMITTED, NO_BANK_DETAILS):
			slips = grouped.get(reason)
			if slips:
				parts.append(block(len(slips), headings[reason], slips))

	if no_ifsc:
		parts.append(
			"<p{0}><b>{1}</b></p>".format(
				' style="margin-top:12px"' if omissions else "",
				_("{0} people are in this file but the bank may refuse them.").format(
					len(no_ifsc)
				)
				if len(no_ifsc) > 1
				else _("1 person is in this file but the bank may refuse them."),
			)
		)
		parts.append(block(len(no_ifsc), headings[NO_IFSC], no_ifsc))

	return "".join(parts)


def get_bank_accounts():
	accounts = [d.name for d in get_all("Account", filters={"account_type": "Bank"})]
	return accounts


def get_payroll_entries(accounts, filters):
	payroll_filter = [
		("payment_account", "IN", accounts),
		("number_of_employees", ">", 0),
		("Company", "=", filters.company),
	]
	if filters.to_date:
		payroll_filter.append(("posting_date", "<", filters.to_date))

	if filters.from_date:
		payroll_filter.append(("posting_date", ">", filters.from_date))

	entries = get_all("Payroll Entry", payroll_filter, ["name", "payment_account"])

	payment_accounts = [d.payment_account for d in entries]
	entries = set_company_account(payment_accounts, entries)
	return entries


def get_salary_slips(payroll_entries):
	payroll = [d.name for d in payroll_entries]
	salary_slips = get_all(
		"Salary Slip",
		filters=[("payroll_entry", "IN", payroll)],
		fields=[
			"modified",
			"net_pay",
			"bank_name",
			"bank_account_no",
			"payroll_entry",
			"employee",
			"employee_name",
			"status",
		],
	)

	payroll_entry_map = {}
	for entry in payroll_entries:
		payroll_entry_map[entry.name] = entry

	# appending company debit accounts
	for slip in salary_slips:
		if slip.payroll_entry:
			slip["debit_acc_no"] = payroll_entry_map[slip.payroll_entry]["company_account"]
		else:
			slip["debit_acc_no"] = None

	return salary_slips


def get_emp_bank_ifsc_code(salary_slips):
	emp_names = [d.employee for d in salary_slips]
	ifsc_codes = get_all("Employee", [("name", "IN", emp_names)], ["ifsc_code", "name"])

	ifsc_codes_map = {code.name: code.ifsc_code for code in ifsc_codes}

	for slip in salary_slips:
		slip["ifsc_code"] = ifsc_codes_map[slip.employee]

	return salary_slips


def set_company_account(payment_accounts, payroll_entries):
	company_accounts = get_all(
		"Bank Account", [("account", "in", payment_accounts)], ["account", "bank_account_no"]
	)
	company_accounts_map = {}
	for acc in company_accounts:
		company_accounts_map[acc.account] = acc

	for entry in payroll_entries:
		company_account = ""
		if entry.payment_account in company_accounts_map:
			company_account = company_accounts_map[entry.payment_account]["bank_account_no"]
		entry["company_account"] = company_account

	return payroll_entries
