# Copyright (c) 2026, Alvoraa and contributors
# For license information, please see license.txt

"""Slice 095: advances and loans under each company's own policy.

An advance is one Employee Advance taken from one month's salary. A loan is the same
document with Kind = Loan, paid back by a recurring Additional Salary over a number of
months. There is no new DocType. What is added:

  - Custom Fields on Employee Advance and on Company (the policy is a company's own);
  - the role Loan Approver (read, write, submit on Employee Advance, nothing else);
  - two Salary Components, Advance Recovery and Loan EMI;
  - the rules, in the document (`validate_advance`, `decide_advance`,
    `guard_server_fields`, `refuse_delete`) so the portal, Desk, REST and Data Import all
    meet them. A rule that lives only in a portal call is a door that lets Desk skip it;
  - the employee's page and the HR steps (documents, Create deduction).

WHERE THE MONEY WORKINGS LIVE: `limit_for`, `emi_for`, `counted_advances`, `open_loans`.
One copy each. The browser's live line uses a copy of `emi_for` that a shared test feeds
the same cases (OPS-8); the server's answer is the one that counts.

NOTHING HERE RAISES `ignore_permissions` EXCEPT the two narrow writes the document
cannot allow its own roles (documents tick, deduction link): Frappe asks for the *submit*
right to change a submitted record, and HR does not hold it by design. Each is entered
in the `ignore_permissions` register in `03-implementation-notes.md`, after its own
who / state / company checks, and writes named fields only.

THE POLICY IS READ FROM THE DATABASE, NEVER FROM THE CACHE, when it decides money.
The limit and the salary base are never stored and never cached (SEC-7, OPS-34).
"""

import calendar
from datetime import date, timedelta
from urllib.parse import urlencode
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields, delete_custom_fields
from frappe.utils import add_months, cint, flt, get_first_day, get_last_day, getdate, nowdate

import hrms.alvoraa_hr_core.access as access
from alvoraa_portal import advance_access as aa

DT = "Employee Advance"
ROLE = aa.LOAN_APPROVER
ADVANCE_COMPONENT = "Advance Recovery"
LOAN_COMPONENT = "Loan EMI"
NOT_FOUND = aa.NOT_FOUND
NOTE_MAX = 140

# ── field names (each one read in 02-functional-spec.md section 6) ───────────
KIND = "alvoraa_kind"
ASKED = "alvoraa_amount_asked"
MONTHS_ASKED = "alvoraa_months_asked"
MONTHS = "alvoraa_months"
EMI = "alvoraa_emi"
RATE = "alvoraa_interest_rate"
METHOD = "alvoraa_interest_method"
DECLINED = "alvoraa_declined"
DECISION_NOTE = "alvoraa_decision_note"
DECIDED_BY = "alvoraa_decided_by"
DECIDED_ON = "alvoraa_decided_on"
NA = "alvoraa_not_accepted"
NA_BY = "alvoraa_not_accepted_by"
NA_ON = "alvoraa_not_accepted_on"
NA_NOTE = "alvoraa_not_accepted_note"
ACCEPTED = "alvoraa_accepted"
ACCEPTED_BY = "alvoraa_accepted_by"
ACCEPTED_ON = "alvoraa_accepted_on"
DOCS = "alvoraa_docs_received"
DOCS_ON = "alvoraa_docs_received_on"
RETURNED = "alvoraa_docs_returned"
RETURNED_ON = "alvoraa_docs_returned_on"
DEDUCTION = "alvoraa_deduction"
# Slice 175: when and how HR paid the employee. Written only by `record_payment`.
PAID_ON = "alvoraa_paid_on"
PAID_BY = "alvoraa_paid_by"
PAID_BY_CHOICES = ("Cash", "Bank transfer")
# Slice 176: the proof that a payment happened (a bank reference, or a signed cash receipt and its date), and the
# proof that an old loan's signed slip came back. All written only by `record_payment` and `release_hold`.
PAY_REF = "alvoraa_pay_ref"
RECEIPT_HELD = "alvoraa_receipt_held"
RECEIPT_ON = "alvoraa_receipt_on"
SLIP_ON = "alvoraa_slip_signed_on"
SLIP_HOW = "alvoraa_slip_how"
SLIP_WITNESS = "alvoraa_slip_witness"
SLIP_FILE = "alvoraa_slip_file"
SLIP_CONF_ON = "alvoraa_slip_confirmed_on"
SLIP_HOWS = ("Signature", "Thumbprint")
WITNESS_MAX = 140
#: PRIV-1: none of these ever leaves the server for the employee's card, Home, a notice or a log.
PROOF_FIELDS = (PAY_REF, RECEIPT_HELD, RECEIPT_ON, SLIP_ON, SLIP_HOW, SLIP_WITNESS, SLIP_FILE, SLIP_CONF_ON)

# Slice 174: an old loan or advance brought in from earlier records ("opening" rows).
OPENING = "alvoraa_opening"
O_BATCH = "alvoraa_open_batch"
O_STATE = aa.O_STATE
O_PAID = "alvoraa_open_paid"
O_LEFT = "alvoraa_open_left"
O_FIRST = "alvoraa_open_first"
O_SENT_ON = "alvoraa_open_sent_on"
O_CONF_BY = "alvoraa_open_confirmed_by"
O_CONF_ON = "alvoraa_open_confirmed_on"
O_REMOVED = "alvoraa_open_removed"
#: ALV-659: the last month's EMI, when a changed schedule does not divide evenly. 0 means it is the same as EMI.
FINAL = "alvoraa_final_emi"
#: ALV-659: the day HR last changed the monthly amount. Empty on every request that never was.
CHANGED_ON = "alvoraa_emi_changed_on"
O_SIGNED = "alvoraa_open_signed"
OPENING_FIELDS = (OPENING, O_BATCH, O_STATE, O_PAID, O_LEFT, O_FIRST, O_SENT_ON, O_CONF_BY, O_CONF_ON,
                  O_REMOVED, O_SIGNED)
DRAFT, SENT, LIVE = "Draft", "Sent", "Live"
# ALV-657: a loss recovery or an incentive brought in with the same batch is an Additional Salary kept as a Draft
# until the second person confirms. It carries the batch id, the state, the first month and a short note, with the
# same field names as above (they are on a different DocType).
O_NOTE = "alvoraa_open_note"

#: Written only by the system's own code (flag `alvoraa_server_write`), never by a plain
#: save from any door. B1/SEC-4: "read_only" protects nothing on save, so this does.
SERVER_FIELDS = (ASKED, MONTHS_ASKED, EMI, RATE, METHOD, DECLINED, DECISION_NOTE, DECIDED_BY,
                 DECIDED_ON, NA, NA_BY, NA_ON, NA_NOTE, ACCEPTED, ACCEPTED_BY, ACCEPTED_ON, DOCS, DOCS_ON,
                 RETURNED, RETURNED_ON, DEDUCTION, PAID_ON, PAID_BY, FINAL, CHANGED_ON) + PROOF_FIELDS + OPENING_FIELDS
#: Fixed from the day the request is sent, for everybody.
FACT_FIELDS = (KIND, "purpose", ASKED, MONTHS_ASKED)

# ── Company policy fields (spec 6.3) ─────────────────────────────────────────
P_REASONS = "alvoraa_adv_reasons"
P_DOCS = "alvoraa_loan_docs"
P_CAP = "alvoraa_adv_cap_pct"
P_PER_MONTH = "alvoraa_adv_per_month"
P_WHILE_LOAN = "alvoraa_adv_while_loan"
P_INTEREST = "alvoraa_loan_interest"
P_METHOD = "alvoraa_loan_method"
P_MAX_MONTHS = "alvoraa_loan_max_months"
#: The field "Open loans at one time" is gone (round 3): it could only ever be 1. Migrate removes it.
P_OPEN_MAX_REMOVED = "alvoraa_loan_open_max"
#: 9 Dec 2026: HR can no longer mark a request for the employee, so the tick is gone. Migrate removes it.
P_HR_MARK_REMOVED = "alvoraa_hr_may_mark_na"
#: Days the employee has to answer an approved request. Empty or 0 means the default below
#: (7 is the engineer's default, not a client figure).
P_ACCEPT_DAYS = "alvoraa_accept_days"
DEFAULT_ACCEPT_DAYS = 7
# Slice 175: how a loan payout is recorded. NOT in POLICY_FIELDS: that tuple decides which companies have a
# policy at all (`policy_set`), and a default here must not put every company in scope (SEC-9).
PAYOUT_MODE = "alvoraa_payout_mode"
HR_RECORDS = "HR records the paid date"
POLICY_FIELDS = (P_REASONS, P_DOCS, P_CAP, P_PER_MONTH, P_WHILE_LOAN, P_INTEREST, P_METHOD,
                 P_MAX_MONTHS, P_ACCEPT_DAYS)

FLAT = "Flat"
REDUCING = "Reducing balance"

# The eight fixed bell notices (01b section 10). English source text: the portal bell finds
# our rows by these exact words and the document type, so nothing else of Frappe's is shown.
N_SENT = "A request for an advance or a loan is waiting for your decision."
N_APPROVED = "Your advance or loan request was approved. Open it to accept it or choose Not accepting this within {0} days."
#: How the portal bell tells our approved notice from any other, whatever the number of days.
N_APPROVED_PREFIX = "Your advance or loan request was approved. Open it to accept it or choose Not accepting this within "
N_DECLINED = "Your advance or loan request was declined. Open it to read the note."
N_ACCEPTED = "An approved advance or loan was accepted. Please collect the documents and pay it."
N_NA_GROUP = "An approved advance or loan was marked not accepted. Nothing will be paid. Open it to read the note."
N_NA_SELF = "Your advance or loan request was marked not accepted. Nothing will be paid or taken from your salary."
N_LAPSED_SELF = "Your advance or loan request was not accepted in time. Nothing will be paid or taken from your salary."
N_LAPSED_GROUP = "An approved advance or loan was not accepted in time. Nothing will be paid."
#: The ones the borrower gets: the portal bell links these to the request's page.
EMPLOYEE_NOTICES = (N_DECLINED, N_NA_SELF, N_LAPSED_SELF)
NOTICES = EMPLOYEE_NOTICES + (N_SENT, N_ACCEPTED, N_NA_GROUP, N_LAPSED_GROUP)
#: ALV-659: "Your monthly amount is now ₹2,588, ending in Nov 2027." Carries the amount on purpose (HR's decision);
#: the bell finds it by this start, like the approved notice.
N_CHANGED_PREFIX = "Your monthly amount is now "


def is_notice_text(subject):
	return subject in NOTICES or str(subject or "").startswith((N_APPROVED_PREFIX, N_CHANGED_PREFIX))


def is_employee_notice(subject):
	return subject in EMPLOYEE_NOTICES or str(subject or "").startswith((N_APPROVED_PREFIX, N_CHANGED_PREFIX))


def _ro(fieldname, fieldtype, label, after, **kw):
	"""A server-owned Custom Field on Employee Advance. Read-only is for the Desk form only:
	what stops a REST write is `guard_server_fields`."""
	d = {"fieldname": fieldname, "fieldtype": fieldtype, "label": label, "insert_after": after,
	     "read_only": 1, "no_copy": 1}
	d.update(kw)
	return d


FIELDS = {
	DT: [
		{"fieldname": "alvoraa_loan_section", "fieldtype": "Section Break",
		 "label": "Advance or loan", "insert_after": "purpose"},
		{"fieldname": KIND, "fieldtype": "Select", "label": "Type", "options": "\nAdvance\nLoan",
		 "insert_after": "alvoraa_loan_section", "no_copy": 1, "in_list_view": 1},
		_ro(ASKED, "Currency", "Amount asked", KIND, options="currency"),
		_ro(MONTHS_ASKED, "Int", "Months asked", ASKED),
		{"fieldname": MONTHS, "fieldtype": "Int", "label": "Months", "insert_after": MONTHS_ASKED,
		 "no_copy": 1, "depends_on": "eval:doc.alvoraa_kind=='Loan'"},
		_ro(EMI, "Currency", "EMI (a month)", MONTHS, options="currency"),
		_ro(RATE, "Float", "Interest rate at approval (% a year)", EMI),
		_ro(METHOD, "Select", "Interest method at approval", RATE, options="\nFlat\nReducing balance"),
		_ro(DECLINED, "Check", "Declined", METHOD),
		_ro(DECISION_NOTE, "Small Text", "Decision note", DECLINED, length=NOTE_MAX),
		_ro(DECIDED_BY, "Link", "Decided by", DECISION_NOTE, options="User", allow_on_submit=1),
		_ro(DECIDED_ON, "Datetime", "Decided on", DECIDED_BY, allow_on_submit=1),
		_ro(NA, "Check", "Not accepted", DECIDED_ON, allow_on_submit=1),
		_ro(NA_BY, "Link", "Marked by", NA, options="User", allow_on_submit=1),
		_ro(NA_ON, "Datetime", "Marked on", NA_BY, allow_on_submit=1),
		_ro(NA_NOTE, "Small Text", "Note", NA_ON, allow_on_submit=1, length=NOTE_MAX),
		_ro(ACCEPTED, "Check", "Accepted by the employee", NA_NOTE, allow_on_submit=1),
		_ro(ACCEPTED_BY, "Link", "Accepted by", ACCEPTED, options="User", allow_on_submit=1),
		_ro(ACCEPTED_ON, "Datetime", "Accepted on", ACCEPTED_BY, allow_on_submit=1),
		_ro(DOCS, "Check", "Documents received", ACCEPTED_ON, allow_on_submit=1),
		_ro(DOCS_ON, "Date", "Received on", DOCS, allow_on_submit=1),
		_ro(RETURNED, "Check", "Documents returned", DOCS_ON, allow_on_submit=1),
		_ro(RETURNED_ON, "Date", "Returned on", RETURNED, allow_on_submit=1),
		_ro(DEDUCTION, "Link", "Deduction", RETURNED_ON, options="Additional Salary", allow_on_submit=1),
		# Slice 175: written only by Record payment. Kept out of lists, filters and reports on purpose (PRIV-4).
		_ro(PAID_ON, "Date", "Paid on", DEDUCTION, allow_on_submit=1),
		_ro(PAID_BY, "Select", "Paid by", PAID_ON, options="\nCash\nBank transfer", allow_on_submit=1),
		# Slice 176: the proof behind Paid on. Not in lists, filters or reports (PRIV-1); read by HR on the form only.
		_ro(PAY_REF, "Data", "Bank reference (UTR)", PAID_BY, length=30, allow_on_submit=1),
		_ro(RECEIPT_HELD, "Check", "Signed cash receipt held", PAY_REF, allow_on_submit=1),
		_ro(RECEIPT_ON, "Date", "Date on the cash receipt", RECEIPT_HELD, allow_on_submit=1),
		# Slice 174: old loans and advances brought in with a balance. All written by advance_opening.py only.
		{"fieldname": "alvoraa_opening_section", "fieldtype": "Section Break",
		 "label": "Brought in from earlier records", "insert_after": DEDUCTION, "collapsible": 1,
		 "depends_on": "eval:doc.alvoraa_opening"},
		_ro(OPENING, "Check", "Brought in from earlier records", "alvoraa_opening_section"),
		_ro(O_BATCH, "Data", "Batch", OPENING),
		_ro(O_STATE, "Select", "Batch state", O_BATCH, options="\nDraft\nSent\nLive"),
		_ro(O_PAID, "Int", "Months paid before Alvora", O_STATE),
		_ro(O_LEFT, "Int", "Months left when brought in", O_PAID),
		_ro(O_FIRST, "Date", "First deduction month", O_LEFT),
		_ro(O_SENT_ON, "Datetime", "Sent for confirmation on", O_FIRST),
		_ro(O_CONF_BY, "Link", "Confirmed by", O_SENT_ON, options="User"),
		_ro(O_CONF_ON, "Datetime", "Confirmed on", O_CONF_BY),
		_ro(O_REMOVED, "Small Text", "Plain deduction taken off", O_CONF_ON),
		_ro(O_SIGNED, "Check", "Signed balance sheet held (from the import file)", O_REMOVED),
		_ro(FINAL, "Currency", "Last month's EMI, when different (ALV-659)", O_SIGNED, options="currency"),
		_ro(CHANGED_ON, "Date", "Monthly amount last changed on (ALV-659)", FINAL),
		# Slice 176: the signed slip that lifts an old loan's hold. The scan is NOT attached to the request: SLIP_FILE holds
		# its File name, and only `open_slip_scan` reads it (SEC-6).
		_ro(SLIP_ON, "Date", "Slip signed on", CHANGED_ON, allow_on_submit=1),
		_ro(SLIP_HOW, "Select", "How signed", SLIP_ON, options="\nSignature\nThumbprint", allow_on_submit=1),
		_ro(SLIP_WITNESS, "Data", "Witness name", SLIP_HOW, length=WITNESS_MAX, allow_on_submit=1),
		_ro(SLIP_FILE, "Data", "Signed slip file", SLIP_WITNESS, allow_on_submit=1),
		_ro(SLIP_CONF_ON, "Date", "Slip confirmed on", SLIP_FILE, allow_on_submit=1),
	],
	"Additional Salary": [
		{"fieldname": "alvoraa_opening_section", "fieldtype": "Section Break",
		 "label": "Brought in from earlier records", "insert_after": "disabled", "collapsible": 1,
		 "depends_on": "eval:doc.alvoraa_open_batch"},
		_ro(O_BATCH, "Data", "Batch", "alvoraa_opening_section"),
		_ro(O_STATE, "Select", "Batch state", O_BATCH, options="\nDraft\nSent\nLive"),
		_ro(O_FIRST, "Date", "First deduction month", O_STATE),
		_ro(O_SENT_ON, "Datetime", "Sent for confirmation on", O_FIRST),
		_ro(O_NOTE, "Small Text", "What it is for", O_SENT_ON, length=NOTE_MAX),
	],
	"User Permission": [
		{"fieldname": aa.SYNC, "fieldtype": "Check", "label": "Made by the Loan Approver sync", "hidden": 1,
		 "read_only": 1, "insert_after": "applicable_for"},
	],
	"Company": [
		{"fieldname": "alvoraa_loans_section", "fieldtype": "Section Break",
		 "label": "Advances and loans", "insert_after": "default_employee_advance_account",
		 "collapsible": 1},
		{"fieldname": P_REASONS, "fieldtype": "Small Text", "label": "Allowed reasons (one on each line)",
		 "insert_after": "alvoraa_loans_section"},
		{"fieldname": P_DOCS, "fieldtype": "Data", "label": "Documents needed before a loan is paid",
		 "insert_after": P_REASONS},
		{"fieldname": P_CAP, "fieldtype": "Float", "label": "Advance limit (% of monthly pay)",
		 "description": "Caps the size of ONE advance request. It does not look at what is already being recovered.",
		 "insert_after": P_DOCS},
		# Slice 181 (ALV-704): a warning, not a policy, so not in POLICY_FIELDS. Data, not Float: a Float
		# cannot stay empty, and empty means 50 while 0 means off.
		{"fieldname": "alvoraa_recovery_limit_pct", "fieldtype": "Data", "label": "Recovery limit (% of gross pay)",
		 "placeholder": "50", "insert_after": P_CAP,
		 "description": "Caps the TOTAL taken back each month on one Salary Slip: Loan EMI + Advance Recovery + Loss Recovery. "
		                "HR is warned when it goes over; the slip is not stopped. Empty means 50. 0 turns the warning off."},
		{"fieldname": P_PER_MONTH, "fieldtype": "Int", "label": "Advances allowed in one month",
		 "insert_after": "alvoraa_recovery_limit_pct"},
		{"fieldname": P_WHILE_LOAN, "fieldtype": "Check", "label": "Allow an advance while a loan is open",
		 "insert_after": P_PER_MONTH},
		{"fieldname": P_INTEREST, "fieldtype": "Float", "label": "Loan interest (% a year)",
		 "insert_after": P_WHILE_LOAN},
		{"fieldname": P_METHOD, "fieldtype": "Select", "label": "Interest method",
		 "options": "\nFlat\nReducing balance", "insert_after": P_INTEREST},
		{"fieldname": P_MAX_MONTHS, "fieldtype": "Int", "label": "Loan maximum months",
		 "insert_after": P_METHOD},
		{"fieldname": P_ACCEPT_DAYS, "fieldtype": "Int", "label": "Days the employee has to accept an approved request",
		 "description": "Empty means 7. After this many days an unanswered request is closed as not accepted.",
		 "insert_after": P_MAX_MONTHS},
		{"fieldname": PAYOUT_MODE, "fieldtype": "Select", "label": "How a loan payout is recorded",
		 "options": HR_RECORDS, "default": HR_RECORDS, "insert_after": P_ACCEPT_DAYS,
		 "description": "Choose one. It applies to every loan and advance of this company. "
		                "HR records the paid date: you pay outside Alvora, then write down the date and Cash or "
		                "Bank transfer on the request. Nothing is added to your accounts."},
	],
}


# ── setup: role, fields, components (after_migrate and after_install) ─────────

def make_role():
	"""Loan Approver, WITH Desk access: the Desk form is the approver's backup place, and
	this is the one role in the app that must keep Desk on (every other role-maker here
	forces it off). Safe to run twice."""
	if frappe.db.exists("Role", ROLE):
		if not cint(frappe.db.get_value("Role", ROLE, "desk_access")):
			frappe.db.set_value("Role", ROLE, "desk_access", 1)
		return
	frappe.get_doc({"doctype": "Role", "role_name": ROLE, "desk_access": 1}).insert(ignore_permissions=True)


def component_problem(name, kind="Deduction"):
	"""A sentence when a Salary Component with this name exists but is the wrong kind
	(D-5, OPS-56), else None. A wrong flag would shrink an EMI by absence."""
	row = frappe.db.get_value("Salary Component", name, ["type", "depends_on_payment_days"], as_dict=True)
	if not row:
		return None
	if row.type != kind or cint(row.depends_on_payment_days):
		if kind != "Deduction":
			return _("The salary component {0} already exists but is not an Earning with 'Depends on Payment Days' off. "
			         "Ask payroll to fix it, then upload the file again.").format(name)
		return _("The salary component {0} already exists but is not a Deduction with 'Depends on Payment Days' off. "
		         "Fix it before advances and loans are used.").format(name)
	return None


def make_components():
	"""Create the two components if missing. Never overwrites one a tenant made: a wrong
	one is logged by name only and left alone, and the HR steps refuse until it is fixed
	(a throw here would stop every later site in a `migrate --site all`)."""
	if not frappe.db.exists("DocType", "Salary Component"):
		return
	for name, abbr in ((ADVANCE_COMPONENT, "ADVREC"), (LOAN_COMPONENT, "LNEMI")):
		if frappe.db.exists("Salary Component", name):
			if component_problem(name):
				frappe.log_error(title="Advances and loans: salary component clash", message=name)
			continue
		frappe.get_doc({"doctype": "Salary Component", "salary_component": name,
		                "salary_component_abbr": abbr, "type": "Deduction",
		                "depends_on_payment_days": 0}).insert(ignore_permissions=True)


def after_migrate():
	if not frappe.db.exists("DocType", DT):
		return
	make_role()
	create_custom_fields(FIELDS)
	delete_custom_fields({"Company": [P_OPEN_MAX_REMOVED, P_HR_MARK_REMOVED]})
	make_components()
	aa.apply_rows()
	aa.sync_all()


# ── small helpers ─────────────────────────────────────────────────────────────

def rupees(n):
	"""₹30,000 with Indian grouping, whole rupees."""
	n = int(Decimal(str(flt(n))).to_integral_value(rounding=ROUND_HALF_UP))
	s = str(abs(n))
	head, tail = s[:-3], s[-3:]
	groups = []
	while len(head) > 2:
		groups.insert(0, head[-2:])
		head = head[:-2]
	if head:
		groups.insert(0, head)
	body = ",".join(groups + [tail]) if groups else tail
	return ("-" if n < 0 else "") + "₹" + body


def _first_name(employee):
	name = frappe.db.get_value("Employee", employee, "first_name") or ""
	return name or _("The employee")


def _month_label(d):
	return getdate(d).strftime("%b %Y")


def _no_store():
	if getattr(frappe.local, "response_headers", None) is not None:
		frappe.local.response_headers.set("Cache-Control", "no-store")


def is_whole(x):
	return flt(x) == int(flt(x))


# ── the policy ───────────────────────────────────────────────────────────────

def policy(company):
	"""This company's numbers, read from the database every time (money rules never
	read the cache)."""
	row = frappe.db.get_value("Company", company, list(POLICY_FIELDS), as_dict=True) if company else None
	return frappe._dict(row or {k: None for k in POLICY_FIELDS})


def policy_set(pol):
	return any(pol.get(k) for k in POLICY_FIELDS if k != P_ACCEPT_DAYS)


def reasons_of(pol):
	return [r.strip() for r in (pol.get(P_REASONS) or "").splitlines() if r.strip()]


def loans_offered(pol):
	return cint(pol.get(P_MAX_MONTHS)) >= 2


def is_opening(row):
	"""True for a loan or advance brought in from earlier records (slice 174). One reader, many places."""
	return bool(cint(row.get(OPENING))) if row else False


def in_scope(doc, pol):
	"""The rules run for a request that carries a Kind, and for every request in a company
	whose policy is set. A travel advance in a company with no policy is left alone. A row brought in
	from earlier records (slice 174) is always in scope: else a plain insert that carries the marker,
	with no Kind, in a company with no policy, would skip every guard."""
	return bool(doc.get(KIND)) or is_opening(doc) or policy_set(pol)


# ── the working-out functions: one copy each ─────────────────────────────────

def _round_half_up(x):
	return int(Decimal(repr(float(x))).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def emi_for(amount, months, rate, method):
	"""EMI in whole rupees, rounded to nearest with halves up (spec 8.1).
	Flat: (P + P x rate/100 x months/12) / months. Reducing: P x r / (1 - (1+r)^-months)
	with r = rate/1200. Rate 0: P / months."""
	amount, months, rate = flt(amount), cint(months), flt(rate)
	if months < 1:
		return 0
	if not rate:
		return _round_half_up(amount / months)
	if method == REDUCING:
		r = rate / 1200.0
		return _round_half_up(amount * r / (1 - (1 + r) ** -months))
	return _round_half_up((amount + amount * rate / 100.0 * months / 12.0) / months)


def cost_of(amount, months, rate, method):
	emi = emi_for(amount, months, rate, method)
	return {"emi": emi, "total": emi * cint(months), "interest": emi * cint(months) - int(flt(amount))}


def monthly_base(employee, on_date):
	"""The base of the newest submitted Salary Structure Assignment dated on or before the
	request date, or None. Never stored, never cached, never sent to anybody but its owner
	as a limit (SEC-7)."""
	rows = frappe.get_all("Salary Structure Assignment",
	                      filters={"employee": employee, "docstatus": 1, "from_date": ["<=", getdate(on_date)]},
	                      fields=["base"], order_by="from_date desc, creation desc", limit=1)
	return flt(rows[0].base) if rows and flt(rows[0].base) else None


def limit_for(employee, cap_pct, on_date):
	"""The advance limit in whole rupees, rounded down. None = no salary on file.
	`float('inf')` = the company set no cap."""
	if not flt(cap_pct):
		return float("inf")
	base = monthly_base(employee, on_date)
	if base is None:
		return None
	return int((Decimal(str(base)) * Decimal(str(flt(cap_pct))) / 100).to_integral_value(rounding=ROUND_FLOOR))


def counted_advances(employee, on_date, exclude=None):
	"""This person's advances in the month of `on_date` that count toward the limit: not
	cancelled, not declined, not marked not accepted (a waiting one counts)."""
	d = getdate(on_date)
	rows = frappe.get_all(DT, filters={"employee": employee, "docstatus": ["!=", 2],
	                                   "posting_date": ["between", [get_first_day(d), get_last_day(d)]]},
	                      fields=["name", "advance_amount", "posting_date", KIND, DECLINED, NA, OPENING])
	# An old advance brought in from earlier records is not this month's request (slice 174, AC-41).
	return [r for r in rows if r.name != exclude and r.get(KIND) != "Loan" and not is_opening(r)
	        and not cint(r.get(DECLINED)) and not cint(r.get(NA))]


def _loan_row(r, deductions, today):
	"""One loan as the page and the rules read it: months, EMI, what is still owed, and
	when the last EMI is. A month counts as paid when it is OVER, not when a slip is
	submitted. ALV-659: a loan whose monthly amount HR changed carries the months paid before the change in
	`alvoraa_open_paid` (the slice 174 idea) and, when the total did not divide evenly, a different last month's
	EMI in `alvoraa_final_emi`; the linked deduction is then the NEW row, so it covers only the months after."""
	if is_opening(r):
		return _opening_row(r, deductions, today)
	months, emi, before, final = cint(r.get(MONTHS)), flt(r.get(EMI)), cint(r.get(O_PAID)), flt(r.get(FINAL))
	left = months - before
	out = {"name": r.name, "months": months, "emi": emi, "waiting": r.docstatus == 0,
	       "owed": None, "last_month": None, "paid": before, "closed": False}
	d = deductions.get(r.get(DEDUCTION))
	if d and d.docstatus == 1 and d.from_date and d.to_date:
		# A person who has left is not deducted after their relieving month (review M1), the same rule as an old loan.
		relieved = getdate(r["relieved"]) if r.get("relieved") else None
		over = sum(1 for i in range(left) if get_last_day(add_months(d.from_date, i)) < today
		           and (not relieved or get_first_day(add_months(d.from_date, i)) <= relieved))
		last = get_last_day(add_months(d.from_date, left - 1)) if final else d.to_date
		out.update(paid=before + over, owed=_still_owed(emi, final, left, over), last_month=last,
		           closed=getdate(last) < today)
	elif emi:
		out["owed"] = _still_owed(emi, final, left, 0)
	return out


def _still_owed(emi, final, left, over):
	"""EMI times the months not over, with the last month at its own amount when there is one (ALV-659)."""
	if final and over < left:
		return emi * (left - over - 1) + final
	return emi * (left - over)


def _opening_row(r, deductions, today):
	"""An old loan or advance (slice 174), both kinds. The months paid before Alvora are the file's;
	the deduction covers only the months left, so the months over are counted from its own dates. `r["relieved"]`, when
	set (the relieving date of a Left employee), stops the count after the relieving month. ALV-659: a changed
	monthly amount adds the months paid since to the file's, and may carry a last month of its own (`alvoraa_final_emi`)."""
	before, left, emi, final = cint(r.get(O_PAID)), cint(r.get(O_LEFT)), flt(r.get(EMI)), flt(r.get(FINAL))
	out = {"name": r.name, "months": before + left, "emi": emi, "waiting": False,
	       "owed": _still_owed(emi, final, left, 0), "last_month": None, "paid": before, "closed": False}
	d = deductions.get(r.get(DEDUCTION))
	if d and d.docstatus == 1 and d.from_date and d.to_date:
		# A person who has left is not deducted after their relieving month, so those months are not paid (review M1).
		relieved = getdate(r["relieved"]) if r.get("relieved") else None
		over = sum(1 for i in range(left) if get_last_day(add_months(d.from_date, i)) < today
		           and (not relieved or get_first_day(add_months(d.from_date, i)) <= relieved))
		last = get_last_day(add_months(d.from_date, left - 1)) if final else d.to_date
		out.update(paid=before + over, owed=_still_owed(emi, final, left, over), last_month=last,
		           closed=getdate(last) < today)
	return out


def open_loans(employee, exclude=None, today=None):
	"""Loans that block another one (or an advance, when the company says so): waiting, or
	approved and not declined / not accepted, until the last EMI month is over. A loan with
	no deduction yet is open."""
	today = getdate(today or nowdate())
	rows = frappe.get_all(DT, filters={"employee": employee, KIND: "Loan", "docstatus": ["!=", 2],
	                                   DECLINED: 0, NA: 0},
	                      fields=["name", "docstatus", MONTHS, EMI, DEDUCTION, OPENING, O_PAID, O_LEFT, O_STATE, FINAL])
	# A draft or sent old loan is not a loan yet (slice 174, AC-17): it must not block a real request.
	rows = [r for r in rows if r.name != exclude and not (is_opening(r) and r.get(O_STATE) != LIVE)]
	names = [r.get(DEDUCTION) for r in rows if r.get(DEDUCTION)]
	deductions = {d.name: d for d in frappe.get_all("Additional Salary", filters={"name": ["in", names]},
	                                                fields=["name", "docstatus", "from_date", "to_date"])} if names else {}
	loans = [_loan_row(r, deductions, today) for r in rows]
	return [x for x in loans if not x["closed"]]


def _owes_sentence(loan):
	if loan["owed"] is None:
		return ""
	tail = _(" The last EMI is in {0}.").format(_month_label(loan["last_month"])) if loan["last_month"] else ""
	return _(" You still owe {0}.").format(rupees(loan["owed"])) + tail


# One open loan at a time, fixed: two recurring Loan EMI rows of one person cannot overlap
# (Additional Salary refuses it), so no other number can work.
OPEN_LOANS_AT_ONCE = 1


# ── RULE-C: the asking checks, and RULE-D again at approval ─────────────────

def check_amount(amount):
	if flt(amount) <= 0 or not is_whole(amount):
		frappe.throw(_("Enter an amount above ₹0, in whole rupees."))


def _available_message(amount, limit, others):
	room = max(limit - others, 0)
	frappe.throw(_("{0} is over your limit of {1}. Ask for {2} or less.").format(
		rupees(amount), rupees(limit), rupees(room)))


def check_ask(doc, pol, exclude=None, at_approval=False):
	"""RULE-C. Raises one plain sentence. At approval the same counts are re-taken (D7) and
	the limit is tested against the amount ASKED, never the edited one (D8)."""
	kind = doc.get(KIND)
	employee = doc.employee
	on_date = getdate(doc.get("posting_date") or nowdate())
	if kind == "Loan":
		if not loans_offered(pol):
			frappe.throw(_("Loans are not offered by your company."))
		months = cint(doc.get(MONTHS))
		top = cint(pol.get(P_MAX_MONTHS))
		if months < 2 or months > top:
			frappe.throw(_("Loans run for 2 to {0} months. Choose a number from 2 to {0}.").format(top))
		others = open_loans(employee, exclude=exclude)
		if len(others) >= OPEN_LOANS_AT_ONCE:
			frappe.throw(_("Not available: you already have an open loan. The company allows {0} at a time.").format(
				OPEN_LOANS_AT_ONCE) + _owes_sentence(others[0]))
		return
	# advance
	others = counted_advances(employee, on_date, exclude=exclude)
	per_month = cint(pol.get(P_PER_MONTH))
	if per_month and len(others) >= per_month:
		first = getdate(others[0].posting_date)
		frappe.throw(_("Not available this month. You asked for an advance on {0}. The company allows {1} a month. "
		               "You can ask again from {2}.").format(
			first.strftime("%-d %b %Y"), per_month, add_months(get_first_day(on_date), 1).strftime("%-d %b %Y")))
	if not cint(pol.get(P_WHILE_LOAN)):
		loans = open_loans(employee, exclude=exclude)
		if loans:
			frappe.throw(_("Not available while you have an open loan.") + _owes_sentence(loans[0]))
	limit = limit_for(employee, pol.get(P_CAP), on_date)
	if limit is None:
		frappe.throw(_("We cannot work out your limit yet. Your salary details are not on file. "
		               "Nothing is wrong with your account. An HR Manager needs to add them first."))
	asked = flt(doc.get(ASKED)) if at_approval else flt(doc.advance_amount)
	total_others = sum(flt(r.advance_amount) for r in others)
	if asked + total_others > limit:
		if at_approval:
			frappe.throw(_("This can no longer be approved. The company limit changed after you opened this page. "
			               "You can still decline it."))
		_available_message(asked, limit, total_others)


def check_reason(doc, pol):
	reasons = reasons_of(pol)
	text = (doc.get("purpose") or "").strip()
	if reasons:
		if text not in reasons:
			frappe.throw(_("Choose a reason from the list."))
	elif not text or len(text) > NOTE_MAX:
		frappe.throw(_("Say in a few words why you need it."))


# ── the rules in the document ────────────────────────────────────────────────

def _is_hr_for(company, user=None):
	return company in aa._hr_companies(user or frappe.session.user)


def _before(doc):
	return doc.get_doc_before_save() if not doc.is_new() else None


OPENING_FLAGS = ("alvoraa_opening_import", "alvoraa_opening_confirm", "alvoraa_server_write")


def _guard_opening(doc):
	"""Slice 174 (SEC-2, SEC-3): a row brought in from earlier records is made, changed and submitted only by
	`advance_opening`, which sets an in-process flag after its own role checks. A flag is not a field: `flags` is
	a reserved key, so no browser, REST call or Data Import can send it. Everything else is refused and logged,
	which also covers a REST insert that carries the marker with no Kind and a company with no policy."""
	if any(doc.flags.get(f) for f in OPENING_FLAGS):
		return
	aa_refuse(_("This loan or advance was brought in from earlier records. It is made and changed only by the "
	            "import page, with a second person confirming it. Nothing was changed."), doc)


def validate_advance(doc, method=None):
	"""Employee Advance validate (a doc_events entry). RULE-A, RULE-B, RULE-C."""
	if is_opening(doc) or (not doc.is_new() and is_opening(_before(doc))):
		return _guard_opening(doc)
	pol = policy(doc.company)
	if not in_scope(doc, pol):
		return
	user = frappe.session.user
	if doc.is_new():
		_born_clean(doc, pol, user)
		return
	before = _before(doc)
	if before:
		_facts_do_not_move(doc, before, user)


def _born_clean(doc, pol, user):
	kind = doc.get(KIND)
	if kind not in ("Advance", "Loan"):
		frappe.throw(_("Choose whether this is an advance or a loan."))
	if user != "Administrator" and not _is_hr_for(doc.company, user):
		mine = frappe.db.exists("Employee", {"name": doc.employee, "user_id": user, "status": "Active"})
		if not mine:
			aa_refuse(_("You can only ask for yourself."), doc)
	for f in SERVER_FIELDS:
		if f in (ASKED, MONTHS_ASKED):
			continue
		if doc.get(f) not in (None, "", 0, 0.0):
			frappe.throw(_("The system fills in the decision and payment details. Leave them empty."))
	if user != "Administrator" and not _is_hr_for(doc.company, user):
		doc.posting_date = nowdate()
	doc.set(ASKED, flt(doc.advance_amount))
	if kind == "Loan":
		doc.set(MONTHS_ASKED, cint(doc.get(MONTHS)))
		doc.repay_unclaimed_amount_from_salary = 0
	else:
		doc.set(MONTHS_ASKED, 0)
		doc.set(MONTHS, 0)
		doc.repay_unclaimed_amount_from_salary = 1
	check_amount(doc.advance_amount)
	check_reason(doc, pol)
	frappe.db.get_value("Employee", doc.employee, "name", for_update=True)   # AC-140 for Desk, REST and import
	check_ask(doc, pol)


def aa_refuse(message, doc):
	access.refuse(message, "SEC-4", "Employee Advance save", DT, doc.name)


def _norm(v):
	"""One shape for 'nothing', numbers and dates, so a form that sends a value back
	unchanged is not read as a change."""
	if v in (None, "", 0):
		return ""
	if isinstance(v, (int, float)):
		return str(flt(v))
	return str(v)[:19]


def _facts_do_not_move(doc, before, user):
	"""B1 and SEC-4: the facts of a request are fixed after it is sent, and the
	server-owned fields change only through the system's own code."""
	for f in FACT_FIELDS:
		if _norm(doc.get(f)) != _norm(before.get(f)) and not doc.flags.get("alvoraa_server_write"):
			frappe.throw(_("A request cannot be changed after it is sent. Ask again instead."))
	guard_server_fields(doc, before)
	for f in ("advance_amount", MONTHS):
		if flt(doc.get(f)) != flt(before.get(f)) and not doc.flags.get("alvoraa_server_write"):
			if user != "Administrator" and (ROLE not in frappe.get_roles(user)
			                                or access.is_own_record(doc.employee, user)):
				frappe.throw(_("Only a Loan Approver can change the approved amount or months. "
				               "You cannot change your own request."))


def guard_after_submit(doc, method=None):
	"""before_update_after_submit: the same guard on the one door a submitted request has."""
	guard_server_fields(doc, _before(doc))


def guard_server_fields(doc, before):
	"""The fields only the system writes."""
	if not before or doc.flags.get("alvoraa_server_write") or any(
			doc.flags.get(f) for f in ("alvoraa_opening_import", "alvoraa_opening_confirm")):
		return
	if not (is_opening(before) or in_scope(doc, policy(doc.company))):
		return
	for f in SERVER_FIELDS:
		if _norm(doc.get(f)) != _norm(before.get(f)):
			frappe.throw(_("This part of the request is filled in by the system and cannot be changed by hand."))


def refuse_delete(doc, method=None):
	"""OPS-50: no role keeps delete, and the Employee Self Service User Type puts it back
	every time it is saved. Only Administrator (migrations, test clean-up) may."""
	if is_opening(doc):
		# Slice 174: only the importer's "Delete this draft" removes one, and only before it is live.
		if doc.flags.get("alvoraa_draft_delete") and doc.docstatus == 0 and doc.get(O_STATE) != LIVE:
			return
		if frappe.session.user != "Administrator":
			frappe.throw(_("A loan or advance brought in from earlier records cannot be deleted."), frappe.PermissionError)
		return
	if frappe.session.user == "Administrator":
		return
	if in_scope(doc, policy(doc.company)):
		frappe.throw(_("A request for an advance or a loan cannot be deleted."), frappe.PermissionError)


def _decided_sentence(stored):
	who = frappe.db.get_value("User", stored.get(DECIDED_BY), "full_name") if stored.get(DECIDED_BY) else None
	who = who or _("Someone")
	if cint(stored.get(NA)):
		return _("This has already been decided: {0} approved it and {1} then marked it not accepted. "
		         "Nothing was changed.").format(who, _first_name(stored.employee))
	if cint(stored.get(DECLINED)):
		return _("This has already been decided: {0} declined it.").format(who)
	return _("This has already been decided: {0} approved it.").format(who)


def check_borrower_active(employee, step="approve"):
	"""AC-133, PRIV-6: nobody approves, or does an HR step on, the request of somebody who has left.
	The refusal names the step it stopped (N2): approving can still be answered by declining; the HR steps are
	answered by the Full and Final settlement, where PRIV-6 says an amount owed is recovered by hand."""
	if frappe.db.get_value("Employee", employee, "status") == "Active":
		return
	if step == "approve":
		frappe.throw(_("This request cannot be approved because the employee is no longer active. "
		               "Nothing was changed. You can still decline it."), frappe.ValidationError)
	tail = _("Any amount still owed goes in their Full and Final settlement.")
	if step == "documents":
		frappe.throw(_("Documents cannot be marked as received because the employee is no longer active. Nothing was changed. ") + tail,
		             frappe.ValidationError)
	if step == "payment":
		frappe.throw(_("The payment cannot be recorded because the employee is no longer active. Nothing was saved. ") + tail,
		             frappe.ValidationError)
	if step == "slip":
		frappe.throw(_("The slip cannot be confirmed because the employee is no longer active. Nothing was saved. ") + tail,
		             frappe.ValidationError)
	frappe.throw(_("A deduction cannot be created because the employee is no longer active. Nothing was changed. ") + tail,
	             frappe.ValidationError)


def decide_advance(doc, method=None):
	"""Employee Advance before_submit. RULE-D, the same on the portal and in Desk. Takes the
	request row, then the employee's row, THEN counts: a count after a plain read can see an
	old snapshot (SEC-5)."""
	if is_opening(doc):
		# Slice 174: an old row is made live only by the second person's confirm. That path skips the interest
		# working (the file's monthly amount stands, Q3), the "your own request" rule, DECIDED_BY and the
		# approval notice (PRIV-3). Any other submit, a Loan Approver's in Desk included, is refused.
		if not doc.flags.get("alvoraa_opening_confirm"):
			aa_refuse(_("This loan or advance was brought in from earlier records. It goes live only when a second "
			            "person confirms the batch. Nothing was changed."), doc)
		return
	pol = policy(doc.company)
	if not in_scope(doc, pol):
		return
	user = frappe.session.user
	frappe.db.get_value(DT, doc.name, "name", for_update=True)
	frappe.db.get_value("Employee", doc.employee, "name", for_update=True)
	stored = frappe.db.get_value(DT, doc.name, ["docstatus", "employee", DECLINED, DECIDED_BY, NA], as_dict=True)
	if stored and (stored.docstatus != 0 or cint(stored.get(DECLINED))):
		frappe.throw(_decided_sentence(stored))
	if access.is_own_record(doc.employee, user):
		frappe.throw(_("You cannot approve your own request. This request is yours. "
		               "Another person with the Loan Approver role has to decide it."), frappe.PermissionError)
	mine = frappe.db.get_value("Employee", {"user_id": user}, "status")
	if mine and mine != "Active":
		frappe.throw(_(NOT_FOUND), frappe.PermissionError)
	check_borrower_active(doc.employee)
	if user != "Administrator" and doc.company not in aa._approver_companies(user):
		frappe.throw(_(NOT_FOUND), frappe.PermissionError)
	kind = doc.get(KIND)
	approved, asked = flt(doc.advance_amount), flt(doc.get(ASKED))
	if approved > asked:
		frappe.throw(_("You cannot approve more than was asked. {0} asked for {1}. Enter {1} or less.").format(
			_first_name(doc.employee), rupees(asked)))
	check_amount(approved)
	months = cint(doc.get(MONTHS))
	check_ask(doc, pol, exclude=doc.name, at_approval=True)
	doc.set(DECIDED_BY, user)
	doc.set(DECIDED_ON, frappe.utils.now_datetime())
	if kind == "Loan":
		rate, method = flt(pol.get(P_INTEREST)), pol.get(P_METHOD) or FLAT
		doc.set(EMI, emi_for(approved, months, rate, method))
		doc.set(RATE, rate)
		doc.set(METHOD, method)
	_notice(doc, N_APPROVED.format(accept_days(pol)), to_employee=True)


def decline_request(name, note):
	"""RULE-E: a Loan Approver declines a waiting request, with a note the employee reads.
	The same checks as `decide_advance`, in the same order, under the same row locks. The
	request stays a draft for good: `decide_advance` refuses a declined one. No ignore_permissions:
	the Loan Approver's own write right does the save."""
	_no_store()
	if not isinstance(name, str) or not frappe.db.exists(DT, name):
		frappe.throw(_(NOT_FOUND), frappe.PermissionError)
	frappe.db.get_value(DT, name, "name", for_update=True)
	doc = frappe.get_doc(DT, name)
	frappe.db.get_value("Employee", doc.employee, "name", for_update=True)
	# The state is read again AFTER both locks: the copy above may be an old snapshot (SEC-5).
	stored = frappe.db.get_value(DT, name, ["docstatus", "employee", DECLINED, DECIDED_BY, NA], as_dict=True)
	user = frappe.session.user
	if user != "Administrator" and doc.company not in aa._approver_companies(user):
		frappe.throw(_(NOT_FOUND), frappe.PermissionError)
	if not in_scope(doc, policy(doc.company)):
		frappe.throw(_(NOT_FOUND), frappe.PermissionError)
	if is_opening(doc):
		aa_refuse(_("This is a loan or advance brought in from earlier records, not a request. It cannot be declined. "
		            "Nothing was changed."), doc)
	if access.is_own_record(doc.employee, user):
		frappe.throw(_("You cannot approve your own request. This request is yours. "
		               "Another person with the Loan Approver role has to decide it."), frappe.PermissionError)
	if stored.docstatus != 0 or cint(stored.get(DECLINED)):
		frappe.throw(_decided_sentence(stored))
	doc.reload()
	note = (note or "").strip() if isinstance(note, str) else ""
	if not note:
		frappe.throw(_("Write a note. The employee will read it."))
	if len(note) > NOTE_MAX:
		frappe.throw(_("The note is too long. Use {0} characters or fewer.").format(NOTE_MAX))
	doc.flags.alvoraa_server_write = True
	doc.set(DECLINED, 1)
	doc.set(DECISION_NOTE, note)
	doc.set(DECIDED_BY, user)
	doc.set(DECIDED_ON, frappe.utils.now_datetime())
	doc.save()
	_notice(doc, N_DECLINED, to_employee=True)
	return {"name": doc.name, "status": "Declined"}


# ── The employee's answer: Accept or Not accepting this (9 Dec 2026), and the lapse ──────────────
# After EVERY approval the employee answers. Until they accept, HR can do nothing on the request.
# Only the employee answers: HR can neither accept nor decline for them.

def accept_days(pol):
	return cint(pol.get(P_ACCEPT_DAYS)) or DEFAULT_ACCEPT_DAYS


def answer_by(decided_on, pol):
	"""The last day the employee may answer: the approval date plus the company's days."""
	return getdate(decided_on) + timedelta(days=accept_days(pol))


def _locked(name):
	_no_store()
	if not isinstance(name, str) or not frappe.db.exists(DT, name):
		frappe.throw(_(NOT_FOUND), frappe.PermissionError)
	frappe.db.get_value(DT, name, "name", for_update=True)
	doc = frappe.get_doc(DT, name)
	if not in_scope(doc, policy(doc.company)) or is_opening(doc):
		frappe.throw(_(NOT_FOUND), frappe.PermissionError)
	if not access.is_own_record(doc.employee):
		frappe.throw(_(NOT_FOUND), frappe.PermissionError)
	return doc


def _open_for_answer(doc, accepting):
	"""The request, re-read under both locks, must be approved and still waiting for the employee's
	answer, in time. Else one plain sentence and nothing changes."""
	frappe.db.get_value("Employee", doc.employee, "name", for_update=True)
	st = frappe.db.get_value(DT, doc.name, ["docstatus", DECLINED, NA, NA_BY, ACCEPTED, DEDUCTION, "paid_amount", DECIDED_ON],
	                         as_dict=True)
	if cint(st.get(NA)):
		frappe.throw(_("This has already been marked not accepted. Nothing was changed.") if st.get(NA_BY)
		             else _("The time to answer ended and this request was not accepted. Nothing was changed."))
	if st.docstatus == 0 and not cint(st.get(DECLINED)):
		frappe.throw(_("This request has not been approved yet. Nothing was changed."))
	if st.docstatus == 2:
		frappe.throw(_("This request was cancelled, so there is nothing to answer. Nothing was changed."))
	if st.docstatus != 1 or cint(st.get(DECLINED)):
		frappe.throw(_("This request was declined, so there is nothing to answer. Nothing was changed."))
	if cint(st.get(ACCEPTED)):
		frappe.throw(_("You have already accepted this, so it can no longer be changed. Tell an HR Manager. Nothing was changed.")
		             if not accepting else _("You have already accepted this. Nothing was changed."))
	if flt(st.get("paid_amount")) or st.get(DEDUCTION):
		frappe.throw(_("This was already paid or set up for deduction. Tell an HR Manager. Nothing was changed."))
	last = answer_by(st.get(DECIDED_ON), policy(doc.company))
	if getdate(nowdate()) > last:
		frappe.throw(_("The time to answer ended on {0}, so this request will not be paid. Nothing was changed.").format(
			last.strftime("%-d %b %Y")))


def accept_request(name):
	"""The borrower, on their own request only: one tap, recorded with who and when. HR Managers are told.
	Slice 176: accepting starts NO deduction. It only tells HR the employee wants the money (counsel, 13 Dec 2026)."""
	doc = _locked(name)
	_open_for_answer(doc, accepting=True)
	doc.reload()
	doc.set(ACCEPTED, 1)
	doc.set(ACCEPTED_BY, frappe.session.user)
	doc.set(ACCEPTED_ON, frappe.utils.now_datetime())
	_write(doc)
	_notice(doc, N_ACCEPTED, to_hr=True)
	return {"name": doc.name, "status": "Accepted"}


def mark_not_accepted_by_employee(name, note):
	"""The borrower says no, with a note. Only while the request waits for their answer."""
	doc = _locked(name)
	_open_for_answer(doc, accepting=False)
	note = (note or "").strip() if isinstance(note, str) else ""
	if not note:
		frappe.throw(_("Write a note. Management and HR will read it."))
	if len(note) > NOTE_MAX:
		frappe.throw(_("The note is too long. Use {0} characters or fewer.").format(NOTE_MAX))
	doc.reload()
	doc.set(NA, 1)
	doc.set(NA_BY, frappe.session.user)
	doc.set(NA_ON, frappe.utils.now_datetime())
	doc.set(NA_NOTE, note)
	_write(doc)
	_notice(doc, N_NA_GROUP, to_approvers=True, to_hr=True)
	_notice(doc, N_NA_SELF, to_employee=True)
	return {"name": doc.name, "status": "Not accepted"}


def _lapse_one(name):
	"""Close one unanswered request as not accepted, recorded as the system's doing (no person, no note).
	Re-read under the locks: an answer that came in since the list was read wins."""
	frappe.db.get_value(DT, name, "name", for_update=True)
	doc = frappe.get_doc(DT, name)
	frappe.db.get_value("Employee", doc.employee, "name", for_update=True)
	st = frappe.db.get_value(DT, name, ["docstatus", DECLINED, NA, ACCEPTED, DEDUCTION, "paid_amount"], as_dict=True)
	if st.docstatus != 1 or any(cint(st.get(f)) for f in (DECLINED, NA, ACCEPTED)) or st.get(DEDUCTION) or flt(st.get("paid_amount")):
		return False
	doc.reload()
	doc.set(NA, 1)
	doc.set(NA_BY, None)
	doc.set(NA_ON, frappe.utils.now_datetime())
	doc.set(NA_NOTE, "")
	_write(doc)
	_notice(doc, N_LAPSED_SELF, to_employee=True)
	_notice(doc, N_LAPSED_GROUP, to_approvers=True, to_hr=True)
	return True


def lapse_unanswered():
	"""Daily job. For each company with a rule set: approved requests nobody answered by the last day
	(approval date plus the company's days) become Not accepted. Safe to run twice: an answered, paid or
	already closed request is skipped. One bad row is logged and does not stop the rest."""
	today = getdate(nowdate())
	done = 0
	for company in frappe.get_all("Company", pluck="name"):
		pol = policy(company)
		if not policy_set(pol):
			continue
		cutoff = today - timedelta(days=accept_days(pol))
		names = frappe.get_all(DT, filters={"company": company, "docstatus": 1, DECLINED: 0, NA: 0, ACCEPTED: 0,
		                                    OPENING: 0, DECIDED_ON: ["<", cutoff]}, pluck="name", limit_page_length=0)
		for name in names:
			try:
				done += 1 if _lapse_one(name) else 0
				frappe.db.commit()
			except Exception:
				frappe.db.rollback()
				frappe.log_error(f"could not close {DT} {name} as not accepted in time", "Advance lapse")
	return done


def _needs_acceptance(doc, what):
	"""RULE-F: HR can do nothing on a request until the employee has accepted it."""
	if cint(doc.get(NA)):
		frappe.throw(_("This request was not accepted, so {0} is not possible. Nothing was changed.").format(what))
	if not cint(doc.get(ACCEPTED)):
		frappe.throw(_("The employee has not accepted this request yet, so {0} is not possible. "
		               "Wait until the employee accepts it. Nothing was changed.").format(what))


def approvers_for(company):
	"""Enabled users holding Loan Approver whose companies include this one."""
	users = frappe.get_all("Has Role", filters={"role": ROLE, "parenttype": "User"}, pluck="parent")
	if not users:
		return []
	enabled = frappe.get_all("User", filters={"name": ["in", users], "enabled": 1}, pluck="name")
	return [u for u in enabled if company in aa._approver_companies(u)]


def hr_managers_for(company):
	"""Enabled users holding HR Manager whose companies include this one."""
	users = frappe.get_all("Has Role", filters={"role": "HR Manager", "parenttype": "User"}, pluck="parent")
	if not users:
		return []
	enabled = frappe.get_all("User", filters={"name": ["in", users], "enabled": 1}, pluck="name")
	return [u for u in enabled if company in aa._hr_companies(u)]


def _notice(doc, text, to_employee=False, to_approvers=False, to_hr=False, not_user=None, doctype=DT, skip=(), link=True):
	"""One of the eight fixed bell notices (01b section 10). The text is stored in English on purpose, not
	translated: the portal bell tells our rows apart by these exact words (is_notice_text), and the sender's
	language is not the reader's. Nobody has a language other than English today. The words never carry a
	reason, a name or the note, and none carries an amount except the monthly-amount-changed notice (ALV-659). Sent after the action commits (so a rolled-back action sends
	nothing) and never allowed to stop the action. The borrower is never in a group. `skip` leaves more users out;
	`link=False` sends a notice that points at no record, for readers who may not open the record (ALV-659)."""
	try:
		borrower = frappe.db.get_value("Employee", doc.employee, "user_id")
		users = set()
		if to_approvers:
			users |= set(approvers_for(doc.company))
		if to_hr:
			users |= set(hr_managers_for(doc.company))
		users -= {borrower, not_user, "Administrator", "Guest"} | set(skip)
		if to_employee and borrower:
			users.add(borrower)
		emails = frappe.get_all("User", filters={"name": ["in", sorted(users)]}, pluck="email") if users else []
		if emails:
			frappe.enqueue(
				"frappe.desk.doctype.notification_log.notification_log.make_notification_logs",
				queue="short",
				doc={"type": "Alert", "subject": text, "document_type": doctype if link else None,
				     "document_name": doc.name if link else None},
				users=emails, now=frappe.in_test, enqueue_after_commit=not frappe.in_test)
	except Exception:
		frappe.log_error(f"could not queue a notice for {DT} {doc.name}", "Advance notice")


def _employee_of(user):
	return frappe.db.get_value("Employee", {"user_id": user, "status": "Active"},
	                           ["name", "employee_name", "company", "user_id"], as_dict=True)


def send_request(kind, reason, amount, months=None):
	"""One request, from the caller's own Employee record. The insert is the caller's own
	permission (no ignore_permissions): every rule above runs inside it."""
	_no_store()
	# AC-140: the employee's row first, before anything is read. A second send at the same moment
	# waits here, then counts AFTER the first is saved. Locking later would count on an old snapshot.
	frappe.db.get_value("Employee", {"user_id": frappe.session.user, "status": "Active"}, "name", for_update=True)
	emp = _employee_of(frappe.session.user)
	if not emp:
		frappe.throw(_("No employee record found for this user."), frappe.PermissionError)
	if not approvers_for(emp.company):
		frappe.throw(_("You cannot send a request right now. The company has not named anyone to approve advances "
		               "and loans, so a request would wait with nobody to decide it. This is not about you. "
		               "Please ask an HR Manager."))
	doc = frappe.get_doc({"doctype": DT, "employee": emp.name, "employee_name": emp.employee_name,
	                      "company": emp.company, "purpose": (reason or "").strip(),
	                      "advance_amount": flt(amount), "posting_date": nowdate(), KIND: kind,
	                      MONTHS: cint(months)})
	doc.insert()
	_notice(doc, N_SENT, to_approvers=True)
	return {"name": doc.name}


def _status_word(r, loan):
	if r.docstatus == 2:
		return "Cancelled"
	if is_opening(r):
		if is_on_hold(r):
			return "On hold"
		return "Fully paid" if loan and loan["closed"] else "Repaying"
	if cint(r.get(NA)):
		return "Not accepted"
	if cint(r.get(DECLINED)):
		return "Declined"
	if r.docstatus == 0:
		return "Waiting for approval"
	if loan and loan["closed"]:
		return "Fully paid"
	if flt(r.get("paid_amount")) or r.get(DEDUCTION):
		return "Repaying" if r.get(KIND) == "Loan" else "Deducted"
	return "Approved" if cint(r.get(ACCEPTED)) else "Needs your answer"


def _payout(r, loan, payments, docs_named=False):
	"""What the employee's card says about the payment (slice 176 meaning):
	  - "paid": a submitted Payment Entry, or the date HR wrote down (R-4: the entry beats the date);
	  - "waiting_payment": accepted, no payment on record, NOTHING deducted ("Nothing is taken from your salary until HR
	    records that you were paid"). A loan that still waits for its documents is "none";
	  - "deducted_unpaid": a deduction exists and no payment is on record. Only a row made before slice 176 can be here, so
	    the card keeps its old words and does not promise that nothing is taken (AC-82);
	  - "none": everything else (not accepted, declined, closed, an old row).
	An old row says "on_hold" or the day its slip was confirmed instead. Only dates and the way go out, never a
	reference, a receipt, a witness or a file (PRIV-1)."""
	out = {"payout_state": "none", "paid_on": None, "paid_by": None, "on_hold": False, "slip_confirmed_on": None}
	if is_opening(r):
		out["on_hold"] = is_on_hold(r)
		out["slip_confirmed_on"] = str(r.get(SLIP_CONF_ON)) if r.get(SLIP_CONF_ON) else None
		return out
	submitted = [p for p in (payments or []) if p[1] == 1]
	if submitted:
		out.update(payout_state="paid", paid_on=str(submitted[0][2]), paid_by=submitted[0][3])
	elif r.get(PAID_ON):
		out.update(payout_state="paid", paid_on=str(r.get(PAID_ON)), paid_by=r.get(PAID_BY))
	elif loan and loan["closed"] or r.docstatus != 1 or not cint(r.get(ACCEPTED)) or cint(r.get(NA)) or cint(r.get(DECLINED)):
		pass
	elif r.get(DEDUCTION):
		out["payout_state"] = "deducted_unpaid"
	elif not (r.get(KIND) == "Loan" and docs_named and not cint(r.get(DOCS))):
		out["payout_state"] = "waiting_payment"
	return out


def page(employee=None):
	"""Everything the employee's request page needs, in one call: own limit, the company's
	numbers, why a choice is closed, and their own history. The limit is the caller's own
	and is sent to nobody else (SEC-7). Not cached anywhere."""
	_no_store()
	emp = _employee_of(frappe.session.user)
	if not emp:
		return {"employee": False}
	pol = policy(emp.company)
	today = getdate(nowdate())
	asks = frappe._dict(employee=emp.name, posting_date=today)
	out = {"employee": True, "loans_offered": loans_offered(pol),
	       "reasons": reasons_of(pol), "docs_line": pol.get(P_DOCS) or "",
	       "max_months": cint(pol.get(P_MAX_MONTHS)), "interest": flt(pol.get(P_INTEREST)),
	       "method": pol.get(P_METHOD) or FLAT, "cap_pct": flt(pol.get(P_CAP)),
	       "approvers": bool(approvers_for(emp.company))}
	limit = limit_for(emp.name, pol.get(P_CAP), today)
	out["limit"] = None if limit is None else (None if limit == float("inf") else limit)
	out["no_salary"] = limit is None
	out["advance_closed"] = _closed_reason(asks, pol, "Advance")
	out["loan_closed"] = _closed_reason(asks, pol, "Loan") if loans_offered(pol) else None
	# A draft or sent old loan is never the employee's to read (slice 174, SEC-3, PRIV-3).
	rows = frappe.get_all(DT, filters={"employee": emp.name, O_STATE: ["not in", [DRAFT, SENT]]},
	                      order_by="creation desc", limit=25,
	                      fields=["name", "docstatus", "posting_date", "purpose", "advance_amount", "paid_amount", OPENING,
	                              O_PAID, O_LEFT, O_CONF_ON, O_STATE, O_SIGNED, SLIP_ON, SLIP_CONF_ON, FINAL, CHANGED_ON,
	                              KIND, ASKED, MONTHS, MONTHS_ASKED, EMI, RATE, METHOD, DECLINED, DECISION_NOTE,
	                              DECIDED_BY, DECIDED_ON, NA, NA_BY, NA_ON, NA_NOTE, ACCEPTED, ACCEPTED_ON, DOCS, DOCS_ON, RETURNED, RETURNED_ON, DEDUCTION,
	                              PAID_ON, PAID_BY])
	pays = _payments_of([r.name for r in rows])
	names = [r.get(DEDUCTION) for r in rows if r.get(DEDUCTION)]
	deductions = {d.name: d for d in frappe.get_all("Additional Salary", filters={"name": ["in", names]},
	                                                fields=["name", "docstatus", "from_date", "to_date", "payroll_date"])} if names else {}
	users = {r.get(x) for r in rows for x in (DECIDED_BY, NA_BY) if r.get(x)}
	full = {u.name: u.full_name for u in frappe.get_all("User", filters={"name": ["in", list(users)]},
	                                                    fields=["name", "full_name"])} if users else {}
	history = []
	for r in rows:
		old = is_opening(r)
		loan = _loan_row(r, deductions, today) if r.get(KIND) == "Loan" or old or cint(r.get(MONTHS)) else None
		payout = _payout(r, loan, pays.get(r.name), bool((pol.get(P_DOCS) or "").strip()))
		history.append({
			"name": r.name, "kind": r.get(KIND) or "Advance", "reason": r.purpose,
			"date": str(r.posting_date), "asked": flt(r.get(ASKED)) or flt(r.advance_amount),
			"amount": flt(r.advance_amount), "months": loan["months"] if loan else 0,
			"months_asked": cint(r.get(MONTHS_ASKED)), "emi": flt(r.get(EMI)),
			"rate": flt(r.get(RATE)), "method": r.get(METHOD), "status": _status_word(r, loan),
			"decided_by": full.get(r.get(DECIDED_BY)), "decided_on": str(r.get(DECIDED_ON) or ""),
			"note": r.get(DECISION_NOTE) or r.get(NA_NOTE) or "",
			"na_by": full.get(r.get(NA_BY)) if cint(r.get(NA)) else None,
			"na_on": str(r.get(NA_ON) or ""), "lapsed": bool(cint(r.get(NA)) and not r.get(NA_BY)),
			"accepted_on": str(r.get(ACCEPTED_ON) or ""), "paid": flt(r.get("paid_amount")) > 0 or payout["payout_state"] == "paid",
			"payout_state": payout["payout_state"], "paid_on": payout["paid_on"], "paid_by": payout["paid_by"],
				"on_hold": payout["on_hold"], "slip_confirmed_on": payout["slip_confirmed_on"],
			"answer_by": str(answer_by(r.get(DECIDED_ON), pol)) if r.get(DECIDED_ON) else None,
			"can_answer": _status_word(r, loan) == "Needs your answer" and answer_by(r.get(DECIDED_ON), pol) >= today,
			"owed": loan["owed"] if loan else None, "paid_months": loan["paid"] if loan else 0,
			"last_month": str(loan["last_month"]) if loan and loan["last_month"] else None,
			"docs_held_since": str(r.get(DOCS_ON)) if cint(r.get(DOCS)) and not cint(r.get(RETURNED)) else None,
			"docs_returned_on": str(r.get(RETURNED_ON)) if cint(r.get(RETURNED)) else None,
			"deduct_from": _deduct_from(deductions.get(r.get(DEDUCTION))),
		})
		if old:
			# Slice 174: only what the employee may read. No batch, importer, confirmer, removed text or signed flag.
			history[-1].update(opening=True, started=str(r.posting_date), brought_on=str(r.get(O_CONF_ON) or "")[:10],
			                   paid_before=cint(r.get(O_PAID)))
		if r.get(CHANGED_ON):
			# ALV-659: HR changed the monthly amount. The card counts the months paid before the change as done, not listed.
			history[-1].update(changed=True, changed_on=str(r.get(CHANGED_ON)), paid_before=cint(r.get(O_PAID)),
			                   final_emi=flt(r.get(FINAL)))
	out["history"] = history
	out["as_on"] = str(today)
	# "Next month" is the site's, not the phone's clock (a deduction starts in the site's next month).
	out["next_month"] = add_months(get_first_day(today), 1).strftime("%B %Y")
	# Shown for the first-open-month figures only; no screen promises a salary month before payment is recorded (13 Dec 2026).
	out["this_month"] = get_first_day(today).strftime("%B %Y")
	# Slice 175: the card spells months short; the client works from these two dates, never from the phone's clock.
	out["next_month_on"] = str(add_months(get_first_day(today), 1))
	out["this_month_on"] = str(get_first_day(today))
	return out


def _deduct_from(d):
	"""The first salary month of a live deduction: a loan's From date, an advance's Payroll date."""
	day = d and d.docstatus == 1 and (d.from_date or d.payroll_date)
	return str(day) if day else None


def _closed_reason(asks, pol, kind):
	"""The sentence for a closed choice, or None. Same counts and same words as the
	insert's own check, so the card and the refusal cannot disagree."""
	if kind == "Loan":
		loans = open_loans(asks.employee)
		if len(loans) >= OPEN_LOANS_AT_ONCE:
			return _("Not available: you already have an open loan. The company allows {0} at a time.").format(
				OPEN_LOANS_AT_ONCE) + _owes_sentence(loans[0])
		return None
	others = counted_advances(asks.employee, asks.posting_date)
	per_month = cint(pol.get(P_PER_MONTH))
	if per_month and len(others) >= per_month:
		first = getdate(others[0].posting_date)
		return _("Not available this month. You asked for an advance on {0}. The company allows {1} a month. "
		         "You can ask again from {2}.").format(first.strftime("%-d %b %Y"), per_month,
		                                               add_months(get_first_day(asks.posting_date), 1).strftime("%-d %b %Y"))
	if not cint(pol.get(P_WHILE_LOAN)):
		loans = open_loans(asks.employee)
		if loans:
			return _("Not available while you have an open loan.") + _owes_sentence(loans[0])
	return None


# ── the Company guard (SEC-11) ───────────────────────────────────────────────

def guard_company_settings(doc, method=None):
	"""Company validate: only a System Manager or Administrator changes the policy, on every
	door. Compares stored values, not permlevels (a permlevel on a field our own code saves
	resets silently). Also refuses a policy that cannot work."""
	before = doc.get_doc_before_save()
	changed = before and any((doc.get(f) or 0) != (before.get(f) or 0) if not isinstance(doc.get(f), str)
	                         else (doc.get(f) or "") != (before.get(f) or "") for f in POLICY_FIELDS)
	if not before:
		changed = policy_set(doc)
	# Slice 175: a new company carries the default, so only a different value counts as a change (SEC-8).
	payout_changed = (doc.get(PAYOUT_MODE) or HR_RECORDS) != ((before.get(PAYOUT_MODE) if before else None) or HR_RECORDS)
	is_admin = frappe.session.user == "Administrator" or "System Manager" in frappe.get_roles()
	if payout_changed and not is_admin:
		access.refuse(_("Only a System Manager can change how a loan payout is recorded."),
		              "SEC-11", "Company save", "Company", doc.name)
	if changed and not is_admin:
		access.refuse(_("Only a System Manager can change the advance and loan policy of a company."),
		              "SEC-11", "Company save", "Company", doc.name)
	if not changed:
		return
	if cint(doc.get(P_MAX_MONTHS)) >= 2 and flt(doc.get(P_INTEREST)) > 0 and not doc.get(P_METHOD):
		frappe.throw(_("Choose an interest method."))
	if doc.get(P_ACCEPT_DAYS) and not 1 <= cint(doc.get(P_ACCEPT_DAYS)) <= 60:
		frappe.throw(_("Days to accept must be a number from 1 to 60, or empty for 7."))


# ── HR steps (piece 4) ───────────────────────────────────────────────────────

def _hr_checked(name, opening=False):
	"""The request, locked, for an HR Manager of its company who is not its borrower. `opening=True` is for the one HR
	step that belongs to an old loan (Confirm signed slip); every other step refuses an old row."""
	_no_store()
	if not frappe.db.exists(DT, name):
		frappe.throw(_(NOT_FOUND), frappe.PermissionError)
	frappe.db.get_value(DT, name, "name", for_update=True)
	doc = frappe.get_doc(DT, name)
	if not _is_hr_for(doc.company):
		access.refuse(_(NOT_FOUND), "SEC-12", "Employee Advance HR step", DT, doc.name)   # SEC-12: a refusal leaves a line
	if is_opening(doc) != opening:
		if opening:
			frappe.throw(_("This loan is not on hold."))
		aa_refuse(_("This loan or advance was brought in from earlier records, so this step does not apply to it. "
		            "Nothing was changed."), doc)
	if access.is_own_record(doc.employee):
		access.refuse(_("You cannot do this on your own request. Another HR Manager has to do it."), "SEC-12",
		              "Employee Advance HR step", DT, doc.name)
	return doc


def _write(doc):
	"""The narrow write after approval: named fields only, after the caller's own checks,
	through a document save so a Version row is made (SEC-10)."""
	doc.flags.alvoraa_server_write = True
	doc.flags.ignore_permissions = True
	doc.save()


def first_open_month(employee):
	"""Slice 176 (D1): the first salary month, counting from the month AFTER the one in which HR saves the record (the
	site's date, never the browser's), that no submitted Salary Slip of this employee covers. A closed month is never
	given a deduction and never stops one: the next month is tried, and so on. The loop is bounded by the slips read."""
	month = add_months(get_first_day(nowdate()), 1)
	slips = frappe.get_all("Salary Slip", filters={"employee": employee, "docstatus": 1, "end_date": [">=", month]},
	                       fields=["start_date", "end_date"])
	while any(getdate(s.start_date) <= get_last_day(month) and getdate(s.end_date) >= month for s in slips):
		month = add_months(month, 1)
	return month


def is_on_hold(row):
	"""Slice 176: an old loan or advance whose signed sheet was not held, not yet released by a confirmed slip. Worked out,
	never stored, and read in one place (the card, Home, the owed list, the release)."""
	return bool(is_opening(row) and cint(row.get("docstatus")) == 1 and row.get(O_STATE) == LIVE
	            and not cint(row.get(O_SIGNED)) and not row.get(SLIP_ON) and not row.get(DEDUCTION))


def _fresh(doc):
	"""The request's own state, re-read WITH the row lock. `_hr_checked` and `_locked` take the lock and then read
	the document with a plain read, which MariaDB serves from the snapshot the transaction took BEFORE it waited for
	another HR user to finish. A locking read always sees the latest saved state, so a second tick, record or release
	that waited here finds the first one's work instead of making a second deduction (W-3)."""
	doc.update(frappe.db.get_value(DT, doc.name, ["docstatus", DECLINED, NA, ACCEPTED, DOCS, DOCS_ON, RETURNED, DEDUCTION,
	                                              PAID_ON, PAID_BY] + list(PROOF_FIELDS), as_dict=True, for_update=True))
	return doc


def set_documents(name, received=None, returned=None):
	"""RULE-G. Received: loans only, request approved, not declined or not accepted, only when
	the company named documents. Returned: only after Received, and only when the last EMI
	month is over or the request was marked not accepted after the documents came.

	Slice 176: Received writes the tick and the date and NOTHING ELSE. No deduction starts until HR records the
	payment (counsel, 13 Dec 2026)."""
	doc = _fresh(_hr_checked(name))
	pol = policy(doc.company)
	if doc.get(KIND) != "Loan" or not (pol.get(P_DOCS) or "").strip():
		frappe.throw(_("This company does not ask for documents for this request."))
	if doc.docstatus != 1 or cint(doc.get(DECLINED)):
		frappe.throw(_("Documents can be received only after the request is approved."))
	_needs_acceptance(doc, _("collecting documents"))
	today = nowdate()
	if received:
		check_borrower_active(doc.employee, "documents")
		if cint(doc.get(NA)):
			frappe.throw(_("This request was marked not accepted."))
		if cint(doc.get(DOCS)):
			frappe.throw(_("The documents are already marked as received."))
		doc.set(DOCS, 1)
		doc.set(DOCS_ON, today)
	elif returned:
		if not cint(doc.get(DOCS)):
			frappe.throw(_("Tick Documents received first."))
		if cint(doc.get(RETURNED)):
			frappe.throw(_("The documents are already marked as returned."))
		loan = open_loans(doc.employee)
		still_open = any(x["name"] == doc.name for x in loan)
		if still_open and not cint(doc.get(NA)):
			frappe.throw(_("The documents can be returned after the last EMI month is over."))
		doc.set(RETURNED, 1)
		doc.set(RETURNED_ON, today)
	_write(doc)
	return {"name": doc.name, "received": cint(doc.get(DOCS)), "returned": cint(doc.get(RETURNED))}


def _payments_of(names):
	"""{request: [(Payment Entry, docstatus, posting_date, mode_of_payment), ...]} for the requests given,
	without the cancelled ones, newest first. One query (a join) however many requests."""
	if not names:
		return {}
	ref, pe = frappe.qb.DocType("Payment Entry Reference"), frappe.qb.DocType("Payment Entry")
	rows = (frappe.qb.from_(ref).join(pe).on(pe.name == ref.parent)
	        .select(ref.reference_name, pe.name, pe.docstatus, pe.posting_date, pe.mode_of_payment)
	        .where((ref.reference_doctype == DT) & (ref.reference_name.isin(list(names))) & (pe.docstatus < 2))
	        .run(as_dict=True))
	out = {}
	for e in rows:
		out.setdefault(e.reference_name, []).append((e.name, e.docstatus, e.posting_date, e.mode_of_payment))
	for rows in out.values():
		rows.sort(key=lambda x: (str(x[2]), x[0]), reverse=True)
	return out


def _proof_complete(have):
	"""Paid on and the way, and the proof for that way: a bank reference, or the tick for a signed cash receipt with
	its date. `have` is a function that answers a field from what is about to be saved, else from the request."""
	if not (have(PAID_ON) and have(PAID_BY)):
		return False
	if have(PAID_BY) == "Bank transfer":
		return bool(have(PAY_REF))
	return bool(cint(have(RECEIPT_HELD)) and have(RECEIPT_ON))


def _payment_proved(doc, also):
	"""SEC-1, the gate: a request's deduction starts only when its payment is on record. A submitted Payment Entry is a
	recorded payment, and so is Paid on with its proof. For an old loan it is the confirmed signed slip."""
	also = also or {}

	def have(f):
		return also[f] if f in also else doc.get(f)

	if is_opening(doc):
		return bool(have(SLIP_ON))
	return _proof_complete(have) or any(p[1] == 1 for p in _payments_of([doc.name]).get(doc.name, []))


def _start_deduction(doc, also=None):
	"""The one place a request's Additional Salary is made (slice 176: used by Record payment, by Confirm signed slip and
	by Create deduction). `doc` is the request, already locked by the caller. `also` holds the fields written in the
	same save as the deduction link (the payment proof, or the signed-slip facts).

	THE GATE (SEC-1): nothing is made until the payment is on record (or, for an old loan, the signed slip is
	confirmed). The month is the first one no submitted slip covers (`first_open_month`); nobody chooses it and there is
	no "go on anyway". Nothing is written until every check has passed, and there is no commit and no catch in here: a
	failure rolls the caller's whole request back (OPS-7)."""
	_fresh(doc)
	kind = doc.get(KIND)
	if kind not in ("Advance", "Loan"):
		frappe.throw(_("This request is not an advance or a loan."))
	opening = is_opening(doc)
	if doc.docstatus != 1 or cint(doc.get(DECLINED)):
		frappe.throw(_("This request is declined."))
	if cint(doc.get(NA)):
		frappe.throw(_("This request was marked not accepted. Nothing will be deducted."))
	if not opening:
		_needs_acceptance(doc, _("making a deduction"))
	if doc.get(DEDUCTION):
		frappe.throw(_("A deduction already exists for this request."))
	if doc.get(CHANGED_ON):
		frappe.throw(_("HR changed this request's monthly amount on {0}, and the deduction made for the change was "
		               "cancelled. A new one made here would use the old schedule. Nothing was changed. "
		               "Ask the Alvora team to put the schedule right.").format(getdate(doc.get(CHANGED_ON)).strftime("%d %b %Y")))
	stock_row = frappe.db.get_value("Additional Salary", {
		"ref_doctype": DT, "ref_docname": doc.name, "docstatus": ["<", 2], "disabled": 0}, "name")
	if stock_row:
		access.refuse(_("A deduction already exists for this request: {0}. A second one would take the money twice. "
		                "Leave it, or remove it first: cancel it if it is submitted, delete it if it is still "
		                "a draft.").format(stock_row),
		              "ALV-626", "create_advance_deduction", DT, doc.name)
	check_borrower_active(doc.employee, "deduction")
	if not _payment_proved(doc, also):
		frappe.throw(_("This loan is on hold. Confirm the signed slip first. Nothing was saved.") if opening
		             else _("Record the payment first. The deduction starts only after you do. Nothing was saved."))
	pol = policy(doc.company)
	if kind == "Loan" and not opening and (pol.get(P_DOCS) or "").strip() and not cint(doc.get(DOCS)):
		frappe.throw(_("Tick the {0} first.").format(pol.get(P_DOCS)))
	component = LOAN_COMPONENT if kind == "Loan" else ADVANCE_COMPONENT
	problem = component_problem(component)
	if problem or not frappe.db.exists("Salary Component", component):
		frappe.throw((problem or _("The salary component {0} is missing, so no deduction can be made. Ask your system "
		                           "administrator to add it, then try again.").format(component)) + " <b>" + _("Nothing was saved.") + "</b>",
		             title=_("Could not start the deduction"))
	month = first_open_month(doc.employee)
	if opening and _manual_overlap(doc.employee, month):
		# Q-G: a deduction HR made BY HAND for the same person and month is already taking this money. Alvora's own rows
		# (another request's deduction) are lawful and never block a release.
		frappe.throw(_("{0} already has a Loan EMI or Advance Recovery deduction for {1}. A second one would take the money "
		               "twice. Cancel or delete the other deduction, then confirm the slip. Nothing was saved. The loan is "
		               "still on hold.").format(doc.employee_name, _month_label(month)))
	# hrms refuses a date before the joining date, so a new joiner's first month starts on the joining day.
	joined = frappe.db.get_value("Employee", doc.employee, "date_of_joining")
	start = max(month, getdate(joined)) if joined else month
	row = frappe.new_doc("Additional Salary")
	row.employee, row.company, row.currency = doc.employee, doc.company, doc.currency
	row.salary_component = component
	row.overwrite_salary_structure_amount = 0
	last = start
	months = cint(doc.get(O_LEFT)) if opening else cint(doc.get(MONTHS))
	if kind == "Loan" or opening:
		row.amount = flt(doc.get(EMI))
		row.is_recurring = 1
		row.from_date = start
		last = row.to_date = get_last_day(add_months(month, months - 1))
	else:
		row.amount = flt(doc.advance_amount)
		row.payroll_date = start
		row.ref_doctype, row.ref_docname = DT, doc.name
	row.insert()
	row.submit()
	doc.reload()    # submitting the row touches this request (ref_docname), so its timestamp moved
	doc.set(DEDUCTION, row.name)
	for field, value in (also or {}).items():
		doc.set(field, value)
	_write(doc)
	return {"name": doc.name, "deduction": row.name, "amount": flt(row.amount),
	        "months": months if (kind == "Loan" or opening) else 1, "first_month": start, "last_month": last}


def create_deduction(name):
	"""RULE-H, the repair door. One Additional Salary, made with HR's OWN rights (HR Manager can create and
	submit it), never typed: the amount is the approved amount (advance, once) or the stored EMI (loan, every month).
	Slice 176: the same gate and the same month rule as Record payment. It needs a payment on record, so it serves
	the one case left: HR cancelled a wrong deduction and the payment record stands. No month box, no "go on anyway".
	ALV-626: a live Additional Salary that already points at this request (made by Frappe HR's own "Deduction from
	Salary" button) stops a second one, and the stop is written to the security log."""
	doc = _hr_checked(name)
	out = _start_deduction(doc)
	return {"name": doc.name, "deduction": out["deduction"], "first_month": str(out["first_month"])}


def _slip_took(deduction):
	"""SEC-8: has a submitted Salary Slip already taken this deduction? (a Salary Detail row names it)"""
	sd, ss = frappe.qb.DocType("Salary Detail"), frappe.qb.DocType("Salary Slip")
	return bool(frappe.qb.from_(sd).join(ss).on(ss.name == sd.parent).select(ss.name)
	            .where((sd.additional_salary == deduction) & (ss.docstatus == 1)).limit(1).run())


def _checked_date(value, first, what, earliest, because):
	"""A date for the payment record, checked: present, a date, not in the future, not before `earliest`."""
	if not value:
		frappe.throw(what.format(first))
	try:
		day = getdate(value)
	except Exception:
		day = None
	if not day:
		frappe.throw(_("\"{0}\" is not a date. Choose the date from the calendar.").format(str(value)[:20]))
	today = getdate(nowdate())
	if day > today:
		frappe.throw(_("The date cannot be in the future. Today is {0}. Choose today or an earlier day.").format(
			today.strftime("%-d %b %Y")))
	if day < earliest:
		frappe.throw(because.format(earliest.strftime("%-d %b %Y"), first))
	return day


def record_payment(name, paid_on=None, paid_by=None, bank_ref=None, receipt_held=0, receipt_on=None):
	"""Slice 175 and 176, HR: write down when and how the employee was paid, WITH its proof (a bank reference, or a signed
	cash receipt ticked and dated), and start the deduction in the same save. Alvora moves no money. The same call
	changes an existing record, until a salary slip has taken the deduction (SEC-8); a change never moves the deduction
	month (R-2) and never clears the record. Checks first, in the order of spec 7.2; one document save, so a Version row
	keeps who changed what (SEC-11)."""
	doc = _fresh(_hr_checked(name))
	first = _first_name(doc.employee)
	if doc.get(KIND) not in ("Advance", "Loan") or doc.docstatus != 1 or cint(doc.get(DECLINED)) or cint(doc.get(NA)):
		frappe.throw(_("A payment can be recorded only for an approved advance or loan that the employee accepted. "
		               "Nothing was changed."))
	_needs_acceptance(doc, _("recording a payment"))
	if (frappe.db.get_value("Company", doc.company, PAYOUT_MODE) or HR_RECORDS) != HR_RECORDS:
		frappe.throw(_("This company does not record payments by hand. Nothing was changed."))
	pol = policy(doc.company)
	needs_docs = doc.get(KIND) == "Loan" and (pol.get(P_DOCS) or "").strip()
	if needs_docs and not cint(doc.get(DOCS)) and not doc.get(DEDUCTION):
		frappe.throw(_("The documents for this loan have not been received yet, so no payment can be recorded. "
		               "Tick Documents received first. Nothing was changed."))
	check_borrower_active(doc.employee, "payment")
	live = _payments_of([doc.name]).get(doc.name)
	if live:
		frappe.throw(_("A payment already exists for this request: {0}. Nothing was changed. Open it, or delete it if "
		               "it is wrong, then try again.").format(live[0][0]))
	if doc.get(PAID_ON) and doc.get(DEDUCTION) and _slip_took(doc.get(DEDUCTION)):
		access.refuse(_("A salary slip has already taken this deduction, so the payment record can no longer be changed. "
		                "Nothing was changed."), "SEC-8", "record_advance_payment", DT, doc.name)
	if needs_docs and cint(doc.get(DOCS)):
		earliest = getdate(doc.get(DOCS_ON))
		because = _("The date cannot be before {0}, when the documents were received. Choose {0} or a later day.")
	else:
		earliest = getdate(doc.get(ACCEPTED_ON))
		because = _("The date cannot be before {0}, when {1} accepted. Choose {0} or a later day.")
	day = _checked_date(paid_on, first, _("Choose the date you paid {0}."), earliest, because)
	if paid_by not in PAID_BY_CHOICES:
		frappe.throw(_("Choose Cash or Bank transfer."))
	fields = {PAID_ON: day, PAID_BY: paid_by, PAY_REF: None, RECEIPT_HELD: 0, RECEIPT_ON: None}
	if paid_by == "Bank transfer":
		ref = bank_ref.strip().upper() if isinstance(bank_ref, str) else ""
		if not ref:
			frappe.throw(_("Enter the bank reference (UTR) for this transfer. A bank payment cannot be recorded without it."))
		if not 6 <= len(ref) <= 30 or not ref.isascii() or not ref.isalnum():
			frappe.throw(_("The bank reference can have only letters and digits, 6 to 30 of them. Nothing was saved."))
		if frappe.db.exists(DT, {PAY_REF: ref, "company": doc.company, "name": ["!=", doc.name], "docstatus": ["<", 2]}):
			frappe.throw(_("This bank reference is already recorded on another request of this company. Check the "
			               "reference. Nothing was saved."))
		fields[PAY_REF] = ref
	else:
		if not cint(receipt_held):
			frappe.throw(_("Tick that you hold the signed cash receipt. A cash payment cannot be recorded without it."))
		fields[RECEIPT_HELD] = 1
		fields[RECEIPT_ON] = _checked_date(receipt_on, first, _("Enter the date on the signed cash receipt."), earliest, because)
	if doc.get(DEDUCTION):
		for field, value in fields.items():
			doc.set(field, value)
		_write(doc)
		out = {"first_month": _deduct_from(frappe.db.get_value("Additional Salary", doc.get(DEDUCTION),
		                                                      ["docstatus", "from_date", "payroll_date"], as_dict=True))}
	else:
		out = _start_deduction(doc, also=fields)
	return {"name": doc.name, "paid_on": str(day), "paid_by": paid_by, "deduction": doc.get(DEDUCTION),
	        "first_month": str(out["first_month"]) if out.get("first_month") else None}


SCAN_MAX = 5 * 1024 * 1024
#: A scan is judged by its first bytes, never by its name: (signature, extension).
SCAN_TYPES = ((b"%PDF-", ".pdf"), (b"\xff\xd8\xff", ".jpg"), (b"\x89PNG\r\n\x1a\n", ".png"))


def _scan_cap():
	"""5 MB, or the site's own `max_file_size` when that is lower (OPS-11)."""
	from frappe.utils.file_manager import get_max_file_size

	return min(SCAN_MAX, get_max_file_size())


def _read_scan():
	"""The uploaded scan of the signed slip, read in this request: (bytes, extension). One plain sentence for each
	way it can be wrong, before anything is written. Never trusts the browser's name or type."""
	f = frappe.request.files.get("file") if getattr(frappe, "request", None) else None
	if not f:
		frappe.throw(_("Attach a scan or photo of the signed slip. Nothing was saved. The loan is still on hold."))
	cap = _scan_cap()
	content = f.stream.read(cap + 1)
	if len(content) > cap:
		frappe.throw(_("The file is larger than {0} MB. Choose a smaller photo or scan. Nothing was saved. "
		               "The loan is still on hold.").format("%.1f" % (cap / 1048576)))
	for signature, ext in SCAN_TYPES:
		if content.startswith(signature):
			return content, ext
	frappe.throw(_("The file must be a PDF, JPG or PNG. Nothing was saved. The loan is still on hold."))


def release_hold(name, signed_on=None, how=None, witness=None):
	"""Slice 176, HR: confirm the signed acknowledgment slip of an old loan that is on hold. In ONE save: the scan is
	stored, the slip facts are written, and the deduction starts (the same `_start_deduction` gate and month rule as
	every other deduction). Every input is checked BEFORE anything is written, the file included (SEC-5). The scan is a
	private File with no parent, owned by Administrator, so Frappe's own read rule shows it to nobody else; HR opens it
	only through `open_slip_scan` (SEC-6)."""
	doc = _fresh(_hr_checked(name, opening=True))
	if not is_on_hold(doc):
		frappe.throw(_("This loan is not on hold."))
	check_borrower_active(doc.employee, "slip")
	first = _first_name(doc.employee)
	today = getdate(nowdate())
	earliest = getdate(doc.get(O_CONF_ON))
	day = _checked_date(signed_on, first, _("Enter the date {0} signed the slip."), earliest,
	                    _("The date cannot be before {0}, when the balance was confirmed in Alvora."))
	if how not in SLIP_HOWS:
		frappe.throw(_("Choose how {0} signed: signature or thumbprint.").format(first))
	witness = (witness or "").strip() if isinstance(witness, str) else ""
	if how == "Thumbprint" and not witness:
		frappe.throw(_("A thumbprint needs a witness. Enter the witness's name."))
	if len(witness) > WITNESS_MAX:
		frappe.throw(_("The witness name can have at most {0} characters.").format(WITNESS_MAX))
	content, ext = _read_scan()
	savepoint = "alvoraa_release_hold"
	frappe.db.savepoint(savepoint)
	scan = None
	try:
		try:
			scan = frappe.get_doc({"doctype": "File", "file_name": frappe.generate_hash(length=20) + ext, "is_private": 1,
			                       "content": content}).insert()
		except (frappe.ValidationError, frappe.PermissionError):
			raise
		except Exception:
			# Frappe reads a PDF to look for scripts; a damaged one fails with the reader's own error, not a sentence.
			frappe.throw(_("The file could not be read as a PDF, JPG or PNG. Choose another scan. Nothing was saved. "
			               "The loan is still on hold."))
		frappe.db.set_value("File", scan.name, "owner", "Administrator", update_modified=False)
		out = _start_deduction(doc, also={SLIP_ON: day, SLIP_HOW: how, SLIP_WITNESS: witness or None, SLIP_FILE: scan.name,
		                                  SLIP_CONF_ON: today})
	except Exception:
		# The database side rolls back to the savepoint; the bytes on disk do not, so they go too, unless a File row of an
		# earlier release shares them (Frappe stores identical bytes once).
		frappe.db.rollback(save_point=savepoint)
		if scan and not frappe.db.exists("File", {"file_url": scan.file_url}):
			scan.delete_file_data_content()
		raise
	doc.add_comment("Info", _("HR confirmed the signed slip ({0}, signed on {1}). The hold was lifted and the deduction started.").format(
		_(how), day.strftime("%-d %b %Y")))
	return {"name": doc.name, "deduction": out["deduction"], "amount": out["amount"], "months": out["months"],
	        "first_month": str(out["first_month"]), "last_month": str(out["last_month"])}


def open_slip_scan(name):
	"""Slice 176, HR: open the scan of a signed slip. The ONLY way to read it: HR Manager of the request's company, who is
	not the borrower (or Administrator). Sent with no-store, and every open writes one Access Log row naming the File,
	never the person (PRIV-3)."""
	from frappe.core.doctype.access_log.access_log import make_access_log

	_no_store()
	if not isinstance(name, str) or not frappe.db.exists(DT, name):
		frappe.throw(_(NOT_FOUND), frappe.PermissionError)
	doc = frappe.get_doc(DT, name)
	if not _is_hr_for(doc.company):
		access.refuse(_(NOT_FOUND), "SEC-6", "open_slip_scan", DT, doc.name)
	if access.is_own_record(doc.employee):
		access.refuse(_("You cannot open the paper on your own request. Another HR Manager has to."), "SEC-6",
		              "open_slip_scan", DT, doc.name)
	file_name = doc.get(SLIP_FILE) if is_opening(doc) else None
	if not file_name or not frappe.db.exists("File", file_name):
		frappe.throw(_("There is no signed slip scan on this request."), frappe.DoesNotExistError)
	scan = frappe.get_doc("File", file_name)
	with open(scan.get_full_path(), "rb") as handle:
		content = handle.read()
	make_access_log(doctype="File", document=scan.name, file_type=scan.file_name.rsplit(".", 1)[-1].upper())
	frappe.response["type"] = "download"
	frappe.response["filename"] = scan.file_name
	frappe.response["filecontent"] = content


def hr_home_rows(user):
	"""The reminders HR sees under "Needs you" on Home. Nothing is stored and no job runs: the rows are worked out when
	Home loads, so they cannot go stale. Only for an HR Manager, only for their own companies, never for their own
	request, never about an old row except the one count below.

	  - accepted and payment NOT recorded (slice 176: nothing is deducted until HR records it; an old request that already
	    has a deduction says so),
	  - payment recorded but no deduction (for example HR cancelled it),
	  - a loan with documents, received and not returned, whose last EMI month is over: give the papers back, and
	  - ONE row for each batch of old loans on hold, with a count and the batch id only (PRIV-3).

	Bounded queries on open work, plus one for the payments, one for the deductions and one for the borrowers' status."""
	companies = aa._hr_companies(user)
	if not companies:
		return []
	own = set(frappe.get_all("Employee", filters={"user_id": user}, pluck="name"))
	base = {"company": ["in", companies], "docstatus": 1, ACCEPTED: 1, NA: 0, DECLINED: 0, OPENING: 0}
	fields = ["name", "employee", "employee_name", "company", KIND, "advance_amount", DOCS, DEDUCTION, "modified", FINAL,
	          ACCEPTED_ON, PAID_ON]
	no_deduction = frappe.get_all(DT, filters={**base, DEDUCTION: ["is", "not set"]}, fields=fields, order_by="modified")
	unpaid_deducted = frappe.get_all(DT, filters={**base, DEDUCTION: ["is", "set"], PAID_ON: ["is", "not set"]},
	                                 fields=fields, order_by="modified")
	repaid_loans = frappe.get_all(DT, filters={**base, DEDUCTION: ["is", "set"], KIND: "Loan", DOCS: 1, RETURNED: 0},
	                              fields=fields, order_by="modified")
	people = {r.employee for r in no_deduction + unpaid_deducted + repaid_loans} - own
	active = set(frappe.get_all("Employee", filters={"name": ["in", list(people)], "status": "Active"}, pluck="name")) if people else set()
	paid = _payments_of([r.name for r in no_deduction + unpaid_deducted if r.employee in active])
	today = getdate(nowdate())
	out = []
	docs_named = {}
	for r in no_deduction + unpaid_deducted:
		if r.employee not in active:
			continue
		if r.company not in docs_named:
			docs_named[r.company] = bool((policy(r.company).get(P_DOCS) or "").strip())
		recorded = bool(r.get(PAID_ON)) or any(p[1] == 1 for p in paid.get(r.name, []))
		route = {"route": "/app/employee-advance/" + r.name, "detail": {"name": r.name}, "waiting_since": str(r.modified),
		         "action": "open_request"}
		if r.get(DEDUCTION):
			if recorded:
				continue
			kind, text = "advance_unpaid_deducted", (
				_("{0} accepted a loan of {1} on {2}, but payment is not recorded. A deduction was already made. "
				  "Open the request and record the payment.") if r.get(KIND) == "Loan"
				else _("{0} accepted an advance of {1} on {2}, but payment is not recorded. A deduction was already made. "
				       "Open the request and record the payment."))
		elif recorded:
			kind, text = "advance_no_deduction", (
				_("{0} accepted a loan of {1}, but no deduction was made. Open the request to decide.") if r.get(KIND) == "Loan"
				else _("{0} accepted an advance of {1}, but no deduction was made. Open the request to decide."))
		else:
			if r.get(KIND) == "Loan" and docs_named[r.company] and not cint(r.get(DOCS)):
				continue     # waits for HR's tick, and only then for the payment
			kind, text = "advance_payment_not_recorded", (
				_("{0} accepted a loan of {1} on {2}, but payment is not recorded. Nothing is deducted until you record it.")
				if r.get(KIND) == "Loan" else
				_("{0} accepted an advance of {1} on {2}, but payment is not recorded. Nothing is deducted until you record it."))
		out.append({"id": kind + "_" + r.name, "kind": kind, **route,
		            "title": text.format(r.employee_name, rupees(r.advance_amount), getdate(r.get(ACCEPTED_ON)).strftime("%-d %b %Y")
		                                 if r.get(ACCEPTED_ON) else "")})
	if repaid_loans:
		ends = {d.name: d.to_date for d in frappe.get_all(
			"Additional Salary", filters={"name": ["in", [r.get(DEDUCTION) for r in repaid_loans]], "docstatus": 1},
			fields=["name", "to_date"])}
		for r in repaid_loans:
			last = ends.get(r.get(DEDUCTION))
			if last and flt(r.get(FINAL)):
				last = get_last_day(add_months(last, 1))      # ALV-659: the odd last month is one month after the recurring row ends
			if r.employee in active and last and getdate(last) < today:
				out.append({
					"id": "loan_repaid_" + r.name, "kind": "loan_repaid", "action": "open_request",
					"route": "/app/employee-advance/" + r.name, "detail": {"name": r.name}, "waiting_since": str(r.modified),
					"title": _("{0}'s loan of {1} is fully repaid (last EMI {2}). Give back the documents, then tick "
					           "Documents returned.").format(r.employee_name, rupees(r.advance_amount),
					                                         getdate(last).strftime("%b %Y"))})
	batches = {}
	for h in frappe.get_all(DT, filters={"company": ["in", companies], "docstatus": 1, OPENING: 1, O_STATE: LIVE, O_SIGNED: 0,
	                                     SLIP_ON: ["is", "not set"], DEDUCTION: ["is", "not set"]},
	                        fields=[O_BATCH, "modified"], order_by="modified"):
		batches.setdefault(h.get(O_BATCH), []).append(h.modified)
	for batch, stamps in batches.items():
		out.append({
			"id": "old_loans_on_hold_" + str(batch), "kind": "old_loans_on_hold", "action": "open_list",
			"route": "/app/employee-advance?" + urlencode({OPENING: 1, O_BATCH: batch, O_SIGNED: 0,
			                                               SLIP_ON: '["is","not set"]', DEDUCTION: '["is","not set"]'}),
			"detail": {"batch": batch, "count": len(stamps)}, "waiting_since": str(stamps[0]),
			"title": (_("{0} old loan is on hold until the signed slip is back. Nothing is being deducted from it.") if len(stamps) == 1
			          else _("{0} old loans are on hold until the signed slip is back. Nothing is being deducted from them.")).format(len(stamps))})
	out.sort(key=lambda row: row["waiting_since"])     # oldest first, whichever reminder it is
	return out


def refuse_amend_of_loan_deduction(doc, method=None):
	"""Additional Salary validate. Amending a cancelled loan deduction would put a row on the slip that the
	request does not know about (the page would still say the whole amount is owed). Create deduction is the
	one way to make it. The link to the request is already let go at cancel, so the component is the test."""
	if doc.is_new() and doc.get("amended_from") and doc.salary_component in COMPONENTS:
		frappe.throw(_("A loan or advance deduction cannot be amended. Cancel it, then use Create deduction on "
		               "the request."))


def release_deduction(doc, method=None):
	"""Additional Salary on_cancel. A request must not stay linked to a dead deduction: the page
	would show the whole loan owed for ever, and the borrower could never ask again. Clearing the
	link lets HR press Create deduction again. An amended row is handled the same way: cancel,
	then Create deduction (the amended copy is not linked on its own)."""
	for name in frappe.get_all(DT, filters={DEDUCTION: doc.name, "docstatus": 1}, pluck="name"):
		request = frappe.get_doc(DT, name)
		request.set(DEDUCTION, None)
		_write(request)


# ── payroll: the slip and the report agree (RULE-I, piece 5) ─────────────────

COMPONENTS = (ADVANCE_COMPONENT, LOAN_COMPONENT)


def loan_amounts(employees, start, end):
	"""{employee: rupees} of the live Additional Salary rows of the two loan components that
	fall in this pay period, for many people in ONE query (D6: one query a person made the pay
	report 3 s slower at 460 people). The slip check and the report both call this, so the two
	read the same rows by construction (R-SYNC). The conditions are the ones hrms'
	`get_additional_salaries` puts on the slip: submitted, a deduction, not disabled, and
	either recurring and still running at the period end, or not recurring and dated inside the
	period. Only the two components are counted, so the engine's red, green, grooming and
	overtime lines (components of their own) are never counted twice."""
	from frappe.query_builder import Criterion

	employees = list(dict.fromkeys(employees))
	out = dict.fromkeys(employees, 0)
	row = frappe.qb.DocType("Additional Salary")
	for i in range(0, len(employees), 500):
		rows = (frappe.qb.from_(row).select(row.employee, row.amount)
		        .where((row.employee.isin(employees[i:i + 500])) & (row.docstatus == 1) & (row.type == "Deduction")
		               & (row.disabled == 0) & (row.salary_component.isin(COMPONENTS)))
		        .where(Criterion.any([
			        Criterion.all([row.is_recurring == 1, row.from_date <= end, row.to_date >= end]),
			        Criterion.all([row.is_recurring == 0, row.payroll_date[start:end]])]))
		        .run(as_dict=True))
		for r in rows:
			out[r.employee] += flt(r.amount)
	return out


def loan_amount(employee, start, end):
	return loan_amounts([employee], start, end)[employee]


def _manual_overlap(employee, month):
	"""True when a live Loan EMI / Advance Recovery row that NO Employee Advance claims (made by hand or by Data Import)
	covers this person's `month`. Same definition of "plain" as the Old loans page uses (`advance_opening._plain_deductions`)."""
	from alvoraa_portal.advance_opening import _plain_deductions

	start, end = getdate(month), get_last_day(month)
	for r in _plain_deductions(lambda t: [t.employee == employee], start).get(employee, []):
		if r.docstatus != 1:
			continue
		if cint(r.is_recurring):
			if getdate(r.from_date) <= end and r.to_date and getdate(r.to_date) >= end:
				return True
		elif r.payroll_date and start <= getdate(r.payroll_date) <= end:
			return True
	return False


def check_slip_matches_report(doc, method=None):
	"""Salary Slip before_submit, DTC only (a company with a payroll rule set). The slip's
	advance and loan lines must equal what the report counts for the same month, in both
	directions. One indexed query beside the rule-set lookup; `month_summary` is not called.

	REFUSES only on a real mismatch. Returns at once when nothing is involved, and on an
	UNEXPECTED error lets the submit go and writes the slip's name (nothing else) to Error
	Log: an error in new code must not stop a month's pay (OPS-52). The message goes to the
	slip only, never to a log (OPS-47)."""
	from alvoraa_portal.payroll_rules_apply import rule_set_for

	if not rule_set_for(doc.company):
		return
	try:
		live = loan_amount(doc.employee, doc.start_date, doc.end_date)
		on_slip = sum(flt(r.amount) for r in doc.get("deductions") or [] if r.salary_component in COMPONENTS)
	except Exception:
		frappe.log_error(title="Advances and loans: slip check failed", message=doc.name)
		return
	if not live and not on_slip:
		return
	if flt(live) == flt(on_slip):
		return
	first = (doc.employee_name or "").split(" ")[0] or doc.employee
	cause = (_("The slip was probably saved before the deduction was created. Save this slip again, then submit it.")
	         if flt(on_slip) < flt(live)
	         else _("The deduction was changed or stopped after this slip was saved. Save this slip again, then submit it."))
	frappe.throw(_("This slip does not match the report. {0}, {1}. Advances and loans on this slip: {2}. "
	               "In the Salary Components and Workings report: {3}. Difference: {4}. {5} "
	               "If the two still differ after you save it again, do not submit. Tell your system administrator. "
	               "Code for HR: SLIP-REPORT-MISMATCH.").format(
		first, getdate(doc.end_date).strftime("%B %Y"), rupees(on_slip), rupees(live),
		rupees(abs(flt(live) - flt(on_slip))), cause), title=_("This slip does not match the report"))


def _refuse_if_closed(name, what, need_documents=False):
	"""RULE-F F4: a declined or not-accepted request is never paid or deducted, and a loan is not paid
	before the company's documents are received. Read under the request's row lock, the same lock the
	Not accepted step takes, so the two cannot cross. A stock advance outside this slice's rules
	(no Kind, company without a policy) is not ours to refuse."""
	if not isinstance(name, str) or not frappe.db.exists(DT, name):
		return
	st = frappe.db.get_value(DT, name, [NA, DECLINED, ACCEPTED, KIND, DOCS, "company", OPENING], as_dict=True,
	                         for_update=True)
	if is_opening(st):
		# Slice 174 (SEC-7): no money moves against an old loan or advance. The old books already paid it.
		access.refuse(_("This loan or advance was brought in from earlier records. No money is paid or deducted "
		                "through it. Nothing was changed."), "SEC-7", "opening_row_money", DT, name)
	pol = policy(st.get("company"))
	if not in_scope(st, pol):
		return
	if cint(st.get(NA)):
		frappe.throw(_("This request was marked not accepted, so it cannot be {0}. Nothing was changed.").format(what))
	if cint(st.get(DECLINED)):
		frappe.throw(_("This request was declined, so it cannot be {0}. Nothing was changed.").format(what))
	if not cint(st.get(ACCEPTED)):
		frappe.throw(_("The employee has not accepted this request yet, so it cannot be {0}. Nothing was changed.").format(what))
	if need_documents and st.get(KIND) == "Loan" and (pol.get(P_DOCS) or "").strip() and not cint(st.get(DOCS)):
		frappe.throw(_("The documents for this loan have not been received yet, so it cannot be {0}. "
		               "Tick Documents received first. Nothing was changed.").format(what))


@frappe.whitelist()
def get_payment_entry_for_employee(dt, dn, party_amount=None, bank_account=None, bank_amount=None):
	"""Wraps hrms' button "Payment" (the same method serves Expense Claim and Leave Encashment, which
	pass straight through). A Payment Entry made from the Payment Entry list is stopped by refuse_payment_before_accept."""
	if dt == DT:
		_refuse_if_closed(dn, _("paid"), need_documents=True)
	from hrms.overrides.employee_payment_entry import get_payment_entry_for_employee as stock

	return stock(dt, dn, party_amount=party_amount, bank_account=bank_account, bank_amount=bank_amount)


def refuse_payment_before_accept(doc, method=None):
	"""Payment Entry and Journal Entry `validate` (9 Dec 2026, Surbhi): money against one of our Employee
	Advances waits for the employee, whichever way HR starts it, not only from the Payment button.
	`validate` runs on every save AND again on submit, so a draft made earlier is checked once more at the
	moment it is submitted. The rows are read in memory first: an entry with no Employee Advance in it costs
	no query. Advances outside this slice's rules are left alone inside _refuse_if_closed."""
	rows, field = (doc.get("references"), "reference_doctype") if doc.doctype == "Payment Entry" \
		else (doc.get("accounts"), "reference_type")
	names = sorted({r.get("reference_name") for r in (rows or []) if r.get(field) == DT and r.get("reference_name")})
	# A payment received back from the employee is not money going out: the loan's documents are not asked for.
	out = doc.get("payment_type") != "Receive"
	for name in names:
		_refuse_if_closed(name, _("paid"), need_documents=out)


@frappe.whitelist()
def create_return_through_additional_salary(doc):
	"""Wraps hrms' button "Deduction from Salary", which would take a whole loan out of ONE
	month's pay (paid less claimed). A loan has its own, monthly, deduction: Create deduction
	(RULE-H, F-3). ALV-626: so does an advance now. A request with no kind (made on Desk) keeps
	the stock behaviour. A missing or unknown name reads as no kind (Frappe returns None for
	get_value with no filter on a non-single doctype), so it is not blocked here."""
	import json

	row = frappe._dict(json.loads(doc)) if isinstance(doc, str) else doc
	# The kind is read from the database: a browser can leave it out or change it.
	# Both guards stand, and in this order on purpose. "Is the request still open and accepted"
	# (ALV-574) is the more basic fact: if it is not, sending HR to Create deduction would only
	# earn them a second refusal there. Only then do we ask whose route this is (ALV-626).
	_refuse_if_closed(row.get("name"), _("deducted"))
	kind = frappe.db.get_value(DT, row.get("name"), KIND)
	if kind == "Loan":
		frappe.throw(_("A loan is taken from salary in monthly parts. Use Create deduction instead."))
	if kind:
		# ALV-626: one owner of the link between a request and its deduction, or the money comes off twice.
		access.refuse(_("An advance is deducted from salary only with Create deduction on the request "
		                "(HR menu). Use that."), "ALV-626", "create_return_through_additional_salary", DT, row.get("name"))
	from hrms.hr.doctype.employee_advance.employee_advance import create_return_through_additional_salary as stock

	return stock(doc)
