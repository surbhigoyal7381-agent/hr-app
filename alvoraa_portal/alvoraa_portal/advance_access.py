# Copyright (c) 2026, Alvoraa and contributors
# For license information, please see license.txt

"""Slice 095, piece 0 (ALV-600): who can read and decide an Employee Advance.

A request for an advance or a loan says that somebody is short of money, and often
why (a health reason). Stock Employee Advance let **every employee** read every other
one, and let the Expense Approver role (a store manager) approve it. This module
closes that on every door:

1. The row filter and the one-record check (`advance_query_conditions`,
   `advance_has_permission`). Frappe lets a controller hook only DENY, so the
   permission rows (below) still decide who may do what, and these two decide
   whose records.
2. The permission rows, written by `after_migrate` and `after_install`
   (`apply_rows`). Re-applied every migrate, so a reset in Role Permission Manager
   is put right.
3. The two standard doors that ignore both of the above: `get_advances` (a raw
   query) and the Employee Advance Summary report (a raw query too).

WHO MAY READ A REQUEST (SEC-1). Three kinds of person, nobody else:
  - the employee it is about (their own login);
  - a Loan Approver, for the companies they are permitted;
  - an HR Manager, for `permitted_companies()`.
A line manager, a colleague, an HR User, a System Manager with no other role, an
Expense Approver and a Salary Approver read nothing.

THE SYSTEM MANAGER TRAP. `permitted_companies()` returns every company to a System
Manager. Using it for the HR check would hand a CXO every request, so the HR check
tests the HR Manager role FIRST and only then asks for companies.

THE ROWS ARE THE SECOND LOCK, NOT THE FIRST. Frappe's `Employee Self Service` User
Type rewrites its own rows (read, write, create, delete) every time it is saved,
and a plan change re-syncs rows. Whatever this module writes to a row can be undone
by either. So the hook pair above and the rules in the document
(`advance_loans.validate_advance`) must hold with the rows at their stock values,
and `test_advance_access_095` proves that.
"""

import json

import frappe
from frappe import _
from frappe.permissions import setup_custom_perms, update_permission_property

import hrms.alvoraa_hr_core.access as access

DOCTYPE = "Employee Advance"
LOAN_APPROVER = "Loan Approver"
SUMMARY_REPORT = "Employee Advance Summary"
NOT_FOUND = "This request was not found."

PTYPES = ("read", "write", "create", "delete", "submit", "cancel", "amend",
          "report", "export", "print", "email", "share")

#: The rights each role keeps on Employee Advance. Every right not listed is written as 0,
#: and `export` is always written explicitly because a Custom DocPerm row defaults it to 1
#: (memory dtc-own-roles-export-joiners). None means the row is removed: nothing else is a
#: reason to keep it. `report` is 0 for everybody (OPS-53): the Summary report is closed.
ROWS = {
	"Employee": {"read", "create"},
	"Employee Self Service": {"read", "create"},
	LOAN_APPROVER: {"read", "write", "submit"},
	"HR Manager": {"read", "write", "create"},
	"Expense Approver": None,
	"Salary Approver": set(),
}
#: Roles that get a row even when they have none today. The other roles are only
#: tightened where a row already exists: this never adds a right for a role a tenant made.
GRANTED = ("Employee", "Employee Self Service", LOAN_APPROVER, "HR Manager")


# ── who may read ─────────────────────────────────────────────────────────────

def _own_employees(user):
	return frappe.get_all("Employee", filters={"user_id": user}, pluck="name")


def _approver_companies(user):
	"""A Loan Approver's companies: their Company User Permissions, else their own
	Employee's company (OQ-E4, the same fallback `permitted_companies` uses for HR)."""
	if LOAN_APPROVER not in frappe.get_roles(user):
		return []
	from frappe.core.doctype.user_permission.user_permission import get_user_permissions

	companies = sorted({d.get("doc") for d in get_user_permissions(user).get("Company", []) if d.get("doc")})
	if companies:
		return companies
	own = frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "company")
	return [own] if own else []


def _hr_companies(user):
	# The role first: permitted_companies() returns EVERY company to a System Manager.
	if "HR Manager" not in frappe.get_roles(user):
		return []
	return access.permitted_companies(user)


def readable_by(user):
	"""(employees, companies): the people and companies whose requests this user may read."""
	return _own_employees(user), sorted(set(_approver_companies(user)) | set(_hr_companies(user)))


def advance_query_conditions(user=None):
	"""Row filter for lists, counts, report view, export, link search. Never empty:
	a user with no entitlement gets a condition that matches nothing."""
	user = user or frappe.session.user
	if user == "Administrator":
		return ""
	employees, companies = readable_by(user)
	table = "`tabEmployee Advance`"
	bits = []
	if employees:
		bits.append(f"{table}.`employee` in ({', '.join(frappe.db.escape(e) for e in employees)})")
	if companies:
		bits.append(f"{table}.`company` in ({', '.join(frappe.db.escape(c) for c in companies)})")
	return "(" + " or ".join(bits) + ")" if bits else "1=0"


def advance_has_permission(doc, ptype=None, user=None, debug=False):
	"""The same rule for one record opened by name, over REST, by report or by link.
	Returns True only for an allowed person: Frappe v16 treats anything else as a denial."""
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	employee = doc.get("employee")
	if not employee:
		return False
	employees, companies = readable_by(user)
	if employee in employees:
		return True
	company = doc.get("company") or frappe.db.get_value("Employee", employee, "company")
	return bool(company and company in companies)


def version_query_conditions(user=None):
	"""D4 (SEC-1, OPS-43). The change-history rows of a request carry the same facts as the
	request (amounts now, decision notes later), so they are readable by the same three kinds of
	person and nobody else, a System Manager with no other role included. Rows of every other
	doctype are left exactly as they were: this returns an empty condition for them."""
	user = user or frappe.session.user
	if user == "Administrator":
		return ""
	version = "`tabVersion`"
	inner = advance_query_conditions(user)
	return (f"({version}.`ref_doctype` != {frappe.db.escape(DOCTYPE)} or {version}.`docname` in "
	        f"(select `name` from `tabEmployee Advance` where {inner}))")


def version_has_permission(doc, ptype=None, user=None, debug=False):
	"""The one-row check for a Version (opened by name, REST). Same rule as the request it
	belongs to; a row whose request is gone is nobody's but Administrator's."""
	user = user or frappe.session.user
	if user == "Administrator" or doc.get("ref_doctype") != DOCTYPE:
		return True
	row = frappe.db.get_value(DOCTYPE, doc.get("docname"), ["employee", "company"], as_dict=True)
	return bool(row) and advance_has_permission(row, user=user)


def may_read_advances_of(employee, user=None):
	"""Is this employee's money history the caller's to read? Own, or HR in scope."""
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	if not employee:
		return False
	employees, _companies = readable_by(user)
	if employee in employees:
		return True
	company = frappe.db.get_value("Employee", employee, "company")
	return bool(company and company in _hr_companies(user))


# ── the standard door that asks nobody ───────────────────────────────────────

@frappe.whitelist()
def get_advances(expense_claim, advance_id=None):
	"""Wraps hrms' `get_advances`, which runs a raw query for ANY employee id and
	checks nothing (G-3). Expense Claim's own use keeps working: the claim's employee
	and HR in scope still get the advances; anybody else gets one plain sentence."""
	claim = frappe._dict(json.loads(expense_claim)) if isinstance(expense_claim, str) else expense_claim
	if not may_read_advances_of(claim.get("employee")):
		frappe.throw(_(NOT_FOUND), frappe.PermissionError)
	from hrms.hr.doctype.expense_claim.expense_claim import get_advances as stock

	return stock(expense_claim, advance_id)


# ── the Connections count on the Employee form ─────────────────────────────

@frappe.whitelist()
def get_open_count(doctype: str, name: str | int, items: str | list[str] | None = None):
	"""Wraps Frappe's `get_open_count` (the numbers on the Employee form's Connections). It counts with
	`frappe.get_all`, which no permission hook can narrow, so a line manager read "Employee Advance: 1"
	on a colleague's form (N1). Everything stays Frappe's own; the one figure for Employee Advance is
	set to 0 when the caller may not read this person's requests."""
	from frappe.desk.notifications import get_open_count as stock

	out = stock(doctype, name, items)
	if doctype == "Employee" and not may_read_advances_of(name):
		counts = out.get("count")
		for found in counts.get("external_links_found", []) if isinstance(counts, dict) else []:
			if found.get("doctype") == DOCTYPE:
				found["count"] = found["open_count"] = 0
	return out


# ── the permission rows (SEC-2, SEC-3, OPS-51, OPS-53, OPS-54) ───────────────

def _row(role):
	rows = frappe.get_all("Custom DocPerm", filters={"parent": DOCTYPE, "role": role, "permlevel": 0, "if_owner": 0},
	                      fields=["name", *PTYPES], limit=1)
	return rows[0] if rows else None


def apply_rows():
	"""Write the rows. Safe to run twice: writes only what differs, and read back after.

	Uses Frappe's own `add_permission` / `update_permission_property`, which copy the stock
	rows in before the first custom row (nobody loses a right by accident). Never touches a
	role this file does not name, and never creates a row for a role a tenant invented.
	"""
	if not frappe.db.exists("DocType", DOCTYPE):
		return
	from frappe.permissions import add_permission

	setup_custom_perms(DOCTYPE)
	for role, keep in ROWS.items():
		if not frappe.db.exists("Role", role):
			continue
		row = _row(role)
		if keep is None:
			if row:
				frappe.delete_doc("Custom DocPerm", row.name, ignore_permissions=True, force=True)
			continue
		if not row:
			if role not in GRANTED:
				continue
			add_permission(DOCTYPE, role, 0)
			row = _row(role)
		for ptype in PTYPES:
			want = 1 if ptype in keep else 0
			if int(row.get(ptype) or 0) != want:
				update_permission_property(DOCTYPE, role, 0, ptype, want, validate=False)
	frappe.clear_cache(doctype=DOCTYPE)
	close_summary_report()
	free_employee_link()


def free_employee_link():
	"""D1. Every staff login gets "Employee = my own record, all document types" at sign-in
	(own_record_permission.on_login, ALV-249). Frappe applies that row through the `employee`
	link of Employee Advance, so a Loan Approver saw only their own request. The Employee Advance
	row filter and one-record check above already decide whose requests anybody may read, so
	Frappe's own narrowing on this one field is switched off. Nothing else changes: ALV-249 keeps
	narrowing Employee and every other doctype for the same person. Safe to run twice."""
	if frappe.db.get_value("Property Setter", {"doc_type": DOCTYPE, "field_name": "employee",
	                                            "property": "ignore_user_permissions"}):
		return
	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	make_property_setter(DOCTYPE, "employee", "ignore_user_permissions", 1, "Check", validate_fields_for_doctype=False)


def close_summary_report():
	"""OPS-53: the Employee Advance Summary report reads with a raw query that no hook
	reaches, and returns every company's reasons. A report needs its roles AND the
	`report` right on the doctype (query_report.py), and no role holds that right now.
	The Custom Role names System Manager and is NEVER left empty: an empty role list
	lets everybody in (report.py `is_permitted`). Administrator holds every role."""
	if not frappe.db.exists("Report", SUMMARY_REPORT):
		return
	name = frappe.db.get_value("Custom Role", {"report": SUMMARY_REPORT})
	doc = frappe.get_doc("Custom Role", name) if name else frappe.new_doc("Custom Role")
	if [d.role for d in doc.get("roles", [])] == ["System Manager"]:
		return
	doc.report = SUMMARY_REPORT
	doc.ref_doctype = DOCTYPE
	doc.set("roles", [{"role": "System Manager"}])
	doc.save(ignore_permissions=True)
