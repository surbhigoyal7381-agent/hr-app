# Copyright (c) 2013, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt


import frappe
from frappe import _, get_all


def execute(filters=None):
	has_ifsc = frappe.db.has_column("Employee", "ifsc_code")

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

	if has_ifsc:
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

	if not salary_slips:
		return columns, data, nothing_matched_message()

	if has_ifsc:
		get_emp_bank_ifsc_code(salary_slips)

	omissions = []
	no_ifsc = []

	for salary in salary_slips:
		# A cancelled slip is not a person who was missed. Its replacement, if there
		# is one, is a separate slip under the same Payroll Entry, judged on its own.
		if salary.status == "Cancelled":
			continue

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

	return columns, data, report_message(*people_this_user_may_see(columns, omissions, no_ifsc))


# ALV-676. The four conditions below have always decided who goes into the bank
# file. They are unchanged. What changed is that the report used to drop a slip
# that failed any of them and say nothing at all - no count, no warning, no list -
# so a file missing 146 of 494 people looked exactly like a finished one, and the
# first anyone heard of it was the people who were not paid.
#
# A slip is reported under ONE reason, the most blocking first, because they have
# different fixes:
#
#   NO_COMPANY_ACCOUNT  the whole payroll run has no bank account to pay from
#   WITHHELD            this person's pay is held back on purpose
#   NOT_SUBMITTED       this slip is still a draft
#   NO_BANK_DETAILS     this person has no account number or bank name
#
# Cancelled slips are skipped (see execute): a cancelled slip is not a missed person.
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
# back to saying nothing. bank_remittance.json therefore carries
# disable_prepared_report_automation = 1, AND a current "modified" date: Frappe
# skips re-importing a Report whose file is not newer than the database row, so
# without the new date the flag would never reach an existing site. Whoever edits
# that JSON next must bump "modified" again for the same reason.

NO_COMPANY_ACCOUNT = "no_company_account"
NOT_SUBMITTED = "not_submitted"
WITHHELD = "withheld"
NO_BANK_DETAILS = "no_bank_details"


def omission_reason(salary):
	"""Why this salary slip is not in the bank file, or None when it is in it."""
	if not salary.debit_acc_no:
		return NO_COMPANY_ACCOUNT
	if salary.status == "Withheld":
		return WITHHELD
	if salary.status not in ["Submitted", "Paid"]:
		return NOT_SUBMITTED
	if not salary.bank_name or not salary.bank_account_no:
		return NO_BANK_DETAILS
	return None


def people_this_user_may_see(columns, omissions, no_ifsc):
	"""Apply the table's own User Permission test to the names in the message.

	Frappe filters the report rows by the user's User Permissions
	(frappe/desk/query_report.py get_filtered_data) but returns the message as it
	is. Without this, a user limited to some employees would read the name of every
	person left out. Same function, same columns, same row shape as the table.

	Returns (omissions, no_ifsc, hidden): the two lists cut down to what this user
	may see, and how many people were held back, so that is said and not silent.
	"""
	from frappe.desk.query_report import get_filtered_data

	def shown(slips):
		rows = {
			id(s): {"payroll_no": s.payroll_entry, "employee_name": s.employee + ": " + s.employee_name}
			for s in slips
		}
		if not rows:
			return set()
		kept = get_filtered_data("Payroll Entry", columns, list(rows.values()), frappe.session.user)
		kept_ids = {id(r) for r in kept}
		return {slip_id for slip_id, row in rows.items() if id(row) in kept_ids}

	omitted_slips = [s for _reason, s in omissions]
	shown_ids = shown(omitted_slips) | shown(no_ifsc)

	everyone = {s.employee for s in omitted_slips + no_ifsc}
	visible = {s.employee for s in omitted_slips + no_ifsc if id(s) in shown_ids}
	hidden = len(everyone - visible)

	return (
		[(reason, s) for reason, s in omissions if id(s) in shown_ids],
		[s for s in no_ifsc if id(s) in shown_ids],
		hidden,
	)


def named(slips):
	"""Each person once, as "id name", escaped, in one line. Never trimmed."""
	people = {}
	for s in slips:
		people.setdefault(s.employee, s)
	return people, ", ".join(
		frappe.utils.escape_html("{} {}".format(s.employee, s.employee_name or "")) for s in people.values()
	)


def block(heading, slips):
	"""One heading, how many people it applies to, and all of them in a scrolling box."""
	people, names = named(slips)
	return (
		f'<p style="margin-top:8px"><b>({len(people)})</b> {heading}</p>'
		f'<div style="max-height:120px;overflow-y:auto;font-size:12px">{names}</div>'
	)


def nothing_matched_message():
	"""No salary slip at all. An empty table with no reason is the same silence."""
	return "<p><b>{}</b></p><p>{}</p>".format(
		_("No salary slips were found, so this file is empty."),
		_(
			"Check the From and To dates (a payroll run posted on the From or To date itself "
			"is left out), that the Payroll Entry has employees in it, and that its Payment "
			"Account is an Account of type Bank. A Payroll Entry paid from any other kind of "
			"account is left out of this report altogether."
		),
	)


def report_message(omissions, no_ifsc=None, hidden=0):
	"""The report's message: what this file will not do, and what to do about it.

	Two different problems, and they are different on purpose:

	  * omissions - these people are NOT in the file. They will not be paid by it.
	  * no_ifsc   - these people ARE in the file, with an empty IFSC column. Most
	                Indian bank uploads need one, so the bank may refuse those rows.
	                Being in the file is not the same as being paid.

	People are counted once, however many salary slips they have in the date range.
	`hidden` is how many more people the user is not allowed to see by name.

	Returns None when there is nothing to say, so a clean run looks exactly as it
	did before.

	Nobody is trimmed out of either list. Showing 20 of 146 and hiding the rest is
	the same fault in a smaller size, so the lists are complete and the boxes
	scroll.
	"""
	no_ifsc = no_ifsc or []
	if not omissions and not no_ifsc and not hidden:
		return None

	headings = {
		NO_COMPANY_ACCOUNT: _(
			"This payroll run has no company bank account, so nobody in it can be paid "
			"by this file. Set the Payment Account on the Payroll Entry, then run this "
			"report again."
		),
		WITHHELD: _(
			"Salary withheld on purpose. These people are left out until the withholding "
			"is released. Do nothing here unless that was a mistake."
		),
		NOT_SUBMITTED: _("Salary slip not submitted yet. Submit the slip, then run this report again."),
		NO_BANK_DETAILS: _(
			"No bank details on the salary slip. A slip keeps the bank details it was "
			"created with, so fixing the Employee record does not change it. Add the "
			"account number and the bank name on the Employee record, then create the "
			"slip again from the Payroll Entry (delete it first if it is a draft, cancel "
			"it first if it is submitted)."
		),
	}

	parts = []

	if omissions:
		total = len({s.employee for _reason, s in omissions})
		parts.append(
			"<p><b>{}</b></p>".format(
				_("{0} people are not in this file.").format(total)
				if total > 1
				else _("1 person is not in this file.")
			)
		)

		grouped = {}
		for reason, salary in omissions:
			grouped.setdefault(reason, []).append(salary)

		for reason in (NO_COMPANY_ACCOUNT, WITHHELD, NOT_SUBMITTED, NO_BANK_DETAILS):
			slips = grouped.get(reason)
			if slips:
				parts.append(block(headings[reason], slips))

	if no_ifsc:
		total = len({s.employee for s in no_ifsc})
		parts.append(
			"<p{}><b>{}</b></p>".format(
				' style="margin-top:12px"' if omissions else "",
				_("{0} people are in this file but the bank may refuse them.").format(total)
				if total > 1
				else _("1 person is in this file but the bank may refuse them."),
			)
		)
		parts.append(
			block(
				_(
					"No IFSC on the employee record, so this row has an empty IFSC column. Most "
					"Indian bank uploads need one and the bank may refuse the row. Add the IFSC "
					"on the Employee, then run this report again."
				),
				no_ifsc,
			)
		)

	if hidden:
		parts.append(
			'<p style="margin-top:12px"><b>{}</b></p>'.format(
				_(
					"{0} more people are affected but are outside the employees you may see, "
					"so they are not named here. Ask someone with wider access to check them."
				).format(hidden)
			)
		)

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
