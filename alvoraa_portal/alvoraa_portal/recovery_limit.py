"""Slice 181 (ALV-704): a warning when loan, advance and loss recovery take more than
the company's limit of a slip's gross pay. Warn only: nothing here stops a Salary Slip
save, a submit or a payroll run. Nothing is stored; the answer is worked out from the slip each
time a form loads.

The one rule is `result()`. The slip banner and the Payroll Entry line both read it."""
import re
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

import frappe
from frappe import _
from frappe.utils import flt
from pypika.functions import Sum

import hrms.alvoraa_hr_core.access as access
from alvoraa_portal.advance_loans import ADVANCE_COMPONENT, LOAN_COMPONENT
from alvoraa_portal.advance_opening import LOSS_COMPONENT

FIELD = "alvoraa_recovery_limit_pct"
DEFAULT_LIMIT = 50
NAMES = (LOAN_COMPONENT, ADVANCE_COMPONENT, LOSS_COMPONENT)
HR_ROLES = {"HR User", "HR Manager", "System Manager"}
MAX_NAMES = 10
NUMBER = re.compile(r"^\d+(\.\d+)?$")


def _text(value):
	return str(value if value is not None else "").strip()


def limit_of(company):
	"""Blank is 50. 0 is off. Stored as text so blank stays blank (a Float turns it into 0)."""
	text = _text(frappe.get_cached_value("Company", company, FIELD))
	return flt(text) if text else DEFAULT_LIMIT


def _trim(value):
	return format(value.normalize(), "f")


def result(gross, parts, limit):
	"""None when there is nothing to judge (gross 0 or less, limit 0). Else the state, the
	total and the percentage as text: rounded up when over, down when within, so a slip
	never shows 50% beside a limit of 50% while being over it."""
	gross, limit = flt(gross), flt(limit)
	if gross <= 0 or limit <= 0:
		return None
	total = sum(flt(v) for v in parts.values())
	over = flt(total, 2) > flt(gross * limit / 100, 2)
	tenths = Decimal(str(total)) * 1000 / Decimal(str(gross))
	tenths = tenths.to_integral_value(ROUND_CEILING if over else ROUND_FLOOR)
	return {
		"state": "over" if over else "within",
		"total": flt(total, 2),
		"gross": gross,
		"pct": _trim(tenths / 10),
		"limit": _trim(Decimal(str(limit))),
		"parts": {k: flt(v, 2) for k, v in parts.items()},
	}


def _log_failure(name):
	"""The slip or entry name only: no figure, person or company in the log. The row is written
	directly, not with frappe.log_error: that call also saves the whole request form (on a Desk
	Save, the full slip with pay and bank account) and sends it to Sentry when Sentry is on.
	This writes no metadata and calls no Sentry. The one ignore_permissions is deliberate:
	the caller may be an HR User, who cannot create an Error Log."""
	try:
		frappe.get_doc({"doctype": "Error Log", "method": "Recovery limit check failed", "error": name}).insert(
			ignore_permissions=True
		)
	except Exception:
		pass


def _lines_taken_off(doc):
	"""ALV-752: a slip that shows Basic for the whole month has the losses as deduction lines, so
	its gross is larger than the pay earned by exactly those lines. The limit is measured against
	pay earned, as it always was, so the engine's deduction lines are taken back out of gross
	here. Zero on a slip with no such lines."""
	from alvoraa_portal.payroll_slip import _engine_line_rows

	deductions = {id(r) for r in doc.get("deductions") or []}
	return sum(flt(r.amount) for r in _engine_line_rows(doc) if id(r) in deductions)


def slip_onload(doc, method=None):
	"""Salary Slip onload. HR roles only, decided here on the server. Never raises."""
	try:
		if doc.docstatus == 2 or not HR_ROLES & set(frappe.get_roles()):
			return
		parts = {n: 0 for n in NAMES}
		for row in doc.get("deductions") or []:
			if row.salary_component in parts:
				parts[row.salary_component] += flt(row.amount)
		found = result(flt(doc.gross_pay) - _lines_taken_off(doc), parts, limit_of(doc.company))
		if found:
			doc.set_onload("alvoraa_recovery", found)
	except Exception:
		_log_failure(doc.name)


def entry_onload(doc, method=None):
	"""Payroll Entry onload: how many slips are over, with up to 10 names. Names and counts
	only, never an amount. Three queries however many slips (the third takes the ALV-752 lines back out). Never raises."""
	try:
		if doc.docstatus == 2 or not HR_ROLES & set(frappe.get_roles()):
			return
		limit = limit_of(doc.company)
		if limit <= 0:
			doc.set_onload("alvoraa_recovery_entry", {"limit_off": 1})
			return
		# Only the slips this reader may open (their branch or employee scope), then one grouped
		# sum. The same permission-aware query goes into the sum as a subquery, so the scope
		# stays in the database and no list of slip names is sent back.
		filters = {"payroll_entry": doc.name, "docstatus": ["<", 2]}
		slips = frappe.get_list(
			"Salary Slip",
			filters=filters,
			fields=["name", "employee_name", "gross_pay"],
			limit_page_length=0,
		)
		if not slips:
			return
		readable = frappe.qb.get_query(
			"Salary Slip", fields=["name"], filters=filters, ignore_permissions=False
		)
		row = frappe.qb.DocType("Salary Detail")
		sums = dict(
			frappe.qb.from_(row)
			.select(row.parent, Sum(row.amount))
			.where(
				(row.parent.isin(readable))
				& (row.parenttype == "Salary Slip")
				& (row.parentfield == "deductions")
				& (row.salary_component.isin(NAMES))
			)
			.groupby(row.parent)
			.run()
		)
		# ALV-752: the engine's deduction lines are not recovery and not pay earned (see
		# _lines_taken_off). One more grouped query, however many slips.
		from alvoraa_portal.payroll_slip import ENGINE_REF, LINE_NAMES

		line = frappe.qb.DocType("Additional Salary")
		lines = dict(
			frappe.qb.from_(row)
			.join(line)
			.on(row.additional_salary == line.name)
			.select(row.parent, Sum(row.amount))
			.where(
				(row.parent.isin(readable))
				& (row.parenttype == "Salary Slip")
				& (row.parentfield == "deductions")
				& (row.salary_component.isin(LINE_NAMES))
				& (line.ref_doctype == ENGINE_REF)
			)
			.groupby(row.parent)
			.run()
		)
		for s in slips:
			s.total = sums.get(s.name, 0)
			s.gross_pay = flt(s.gross_pay) - flt(lines.get(s.name, 0))
		over = sorted(
			(
				s
				for s in slips
				if (found := result(s.gross_pay, {"all": s.total}, limit)) and found["state"] == "over"
			),
			key=lambda s: _text(s.employee_name).lower(),
		)
		doc.set_onload(
			"alvoraa_recovery_entry",
			{
				"total": len(slips),
				"over": len(over),
				"names": [{"slip": s.name, "name": s.employee_name} for s in over[:MAX_NAMES]],
			},
		)
	except Exception:
		_log_failure(doc.name)


def guard_company_settings(doc, method=None):
	"""Company validate. Only an HR Manager of THIS company or a System Manager changes the
	limit, and only to blank or a number from 0 to 100. Nothing is clamped or rewritten. It
	covers every path that runs validate (Desk, REST, set_value, import); server code that
	calls frappe.db.set_value skips it. A new Company with the field blank passes (new
	tenants are created here)."""
	before = doc.get_doc_before_save()
	old = _text(before.get(FIELD) if before else None)
	new = _text(doc.get(FIELD))
	if old == new:
		return
	from alvoraa_portal.held_day import _may_change_settings

	if not _may_change_settings(doc.name):
		access.refuse(
			_("Only an HR Manager of this company or a System Manager can change the recovery limit."),
			"SEC-1",
			"Company save",
			"Company",
			doc.name,
		)
	if new and not (NUMBER.match(new) and flt(new) <= 100):
		frappe.throw(_("Enter a number from 0 to 100, or leave empty for 50."))
