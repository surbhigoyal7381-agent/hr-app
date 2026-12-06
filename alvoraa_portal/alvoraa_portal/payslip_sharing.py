"""Does this company show salary slips to its own employees? (ALV-592)

Surbhi, 6 Dec 2026: "Make the My Finance tab configurable to hide at the company
level, if the organisation doesn't want to share salary slips with their
employees. It is by default enabled. However an organisation can switch it off
per company."

Her two decisions the same day:

1. **Only the salary slips go, not the whole tab.** My Finances keeps Expenses
   and Leave Encashment, because an employee who cannot see a payslip still has
   money to claim back. So this switch means "share salary slips", and the tab
   itself is never hidden.
2. **An HR Manager of that company may change it**, and a System Manager any
   company - the same rule as the held-day settings (`held_day.guard_company_settings`).

WHY A FIELD ON COMPANY AND NOT AN ORGANISATION SETTING. The organisation
switches in `hrms.alvoraa_hr_core.features` live in Frappe's Default store,
which has one value for the whole site. This one is per company, which is the
held-day shape: a Custom Field on Company, a card in Organisation Settings with
a company picker, and a validate hook on Company so the Desk and REST doors
follow the same rule as the portal.

WHY THE FIELD STORES "DO NOT SHARE" AND THE SCREEN SAYS "SHARE". Sharing is on
by default, and a new Custom Field is blank on every Company row that already
exists - blank is 0, so the stored value has to be the one that means "leave
everything as it was". The screen flips it, because a tick box nobody can read
as a double negative is worth the one line it costs.

HIDING IS NOT THE GATE. `endpoint` below refuses the five payslip endpoints for
a company that has switched sharing off. Slice 043 AC-30 (ALV-114) is the reason
this is not optional: `get_payslips` was hidden from the menu on a tenant without
payroll while the endpoint still answered anybody who called it by hand, so the
claim was false for as long as it shipped. A company told "your staff cannot see
their payslips" must be told the truth.
"""

import functools

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import cint

COMPANY = "Company"

# Stored as the negative. See the module docstring: blank means share, which is
# what every company that already exists must keep doing.
KEY = "alvoraa_hide_salary_slips"

FIELDS = {
	COMPANY: [
		# Anchored on `default_holiday_list`, the same anchor the held-day
		# section uses. Which of the two sections lands first is left to
		# whichever ran its migrate first; that is cosmetic and neither reads
		# the other.
		{"fieldname": "alvoraa_payslip_sharing_section", "fieldtype": "Section Break",
		 "label": "Salary Slips In The Portal", "insert_after": "default_holiday_list",
		 "collapsible": 1},
		{"fieldname": KEY, "fieldtype": "Check", "default": "0",
		 "label": "Do Not Show Salary Slips To Employees",
		 "insert_after": "alvoraa_payslip_sharing_section",
		 "description": "When ticked, this company's employees do not see Salary Slips in "
		                "the portal and cannot fetch one. Expenses and Leave Encashment "
		                "are not affected. Leave it clear to share salary slips, which is "
		                "what every company does unless it is changed here."},
	],
}


def after_migrate():
	create_custom_fields(FIELDS)
	return True


# ── reading the switch ───────────────────────────────────────────────────────

def shared(company):
	"""Does this company show salary slips to its employees?

	Fails OPEN, on purpose, and only for one cause: the column is not there. A
	deploy that has not migrated yet has no field, so no company can have
	switched sharing off, so there is nothing to protect and the honest answer
	is today's behaviour. Failing closed would instead hide every payslip on
	every tenant the moment a migrate was late.
	"""
	if not company:
		return True
	try:
		return not cint(frappe.get_cached_value(COMPANY, company, KEY))
	except Exception:
		return True


def shared_for_employee(employee=None):
	"""Does the caller's own company show salary slips?

	No employee record means nothing to show either way, so True: the portal
	already draws nothing, and a False here would read on screen as a company
	decision that was never made.
	"""
	if employee is None:
		employee = frappe.db.get_value(
			"Employee", {"user_id": frappe.session.user, "status": "Active"}, "name"
		)
	if not employee:
		return True
	# get_cached_value, not db.get_value: slice 044 R1 forbids asking the same
	# question twice in one call, and get_home already reads this employee's
	# company inside the holiday-list rule. A cached read costs no statement.
	return shared(frappe.get_cached_value("Employee", employee, "company"))


def endpoint(message):
	"""Refuse a payslip endpoint when the caller's company does not share slips.

	`message` is passed in rather than chosen here so the refusal is byte for
	byte the one `requires_feature("payroll")` already gives on these endpoints.
	043 AC-31: four causes, one sentence, which is only worth anything if it is
	the SAME sentence. A fifth cause with its own wording would let a caller tell
	a company that switched sharing off from a slip that belongs to somebody else.

	Applied BELOW `@frappe.whitelist()`, like `requires_feature`, and for the
	same reason: `frappe.whitelist()` registers the object it is handed, and
	`is_whitelisted` tests the object the module name resolves to. Outermost, the
	gate's wrapper is what the name resolves to and it was never registered, so
	every call is refused for everybody.
	"""
	def decorator(fn):
		@functools.wraps(fn)
		def wrapper(*args, **kwargs):
			if not shared_for_employee():
				frappe.throw(_(message), frappe.PermissionError)
			return fn(*args, **kwargs)
		return wrapper
	return decorator


# ── who may change it (SEC-6, the held-day rule) ─────────────────────────────

def _may_change(company):
	user = frappe.session.user
	roles = set(frappe.get_roles(user))
	if user == "Administrator" or "System Manager" in roles:
		return True
	if "HR Manager" not in roles:
		return False
	from hrms.alvoraa_hr_core.access import permitted_companies

	return company in permitted_companies(user)


def guard_company_settings(doc, method=None):
	"""Company validate. An HR Manager of this company, a System Manager or
	Administrator, on every door - Desk, REST and import alike. A hook and not a
	permlevel, because it reads company scope, and because a permlevel on a field
	our own code saves resets it silently (ALV-590)."""
	before = doc.get_doc_before_save()
	was = cint(before.get(KEY)) if before else 0
	now = cint(doc.get(KEY))
	if was == now:
		return
	if not _may_change(doc.name):
		from hrms.alvoraa_hr_core.access import refuse

		refuse(_("Only an HR Manager of this company or a System Manager can change "
		         "whether salary slips are shown to employees."),
		       "SEC-6", "Company save", COMPANY, doc.name)


# ── the Organisation Settings card ───────────────────────────────────────────

@frappe.whitelist()
def sharing_settings():
	"""One row per company this caller looks after. Empty for everybody else,
	which is what hides the card."""
	from hrms.alvoraa_hr_core.access import permitted_companies

	companies = permitted_companies()
	if not companies:
		return []
	rows = frappe.get_all(COMPANY, filters={"name": ("in", companies)},
	                      fields=["name", KEY], order_by="name asc")
	return [{"company": r.name, "share": 0 if cint(r.get(KEY)) else 1,
	         "can_edit": _may_change(r.name)} for r in rows]


@frappe.whitelist(methods=["POST"])  # a change is never a GET link (ALV-513)
def save_sharing(company, share):
	"""The card's Save. `guard_company_settings` above is the rule; this only
	turns the tick box into one save."""
	from hrms.alvoraa_hr_core.access import permitted_companies, refuse

	if company not in permitted_companies():
		refuse(_("That company is outside the companies you look after."), "SEC-4",
		       "payslip_sharing.save_sharing", COMPANY, company)
	doc = frappe.get_doc(COMPANY, company)
	doc.set(KEY, 0 if cint(share) else 1)
	doc.save()
	return {"company": company, "share": 0 if cint(doc.get(KEY)) else 1}
