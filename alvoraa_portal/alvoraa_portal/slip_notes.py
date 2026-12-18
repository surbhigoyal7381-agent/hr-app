# Copyright (c) 2026, Alvoraa and contributors
# For license information, please see license.txt

"""Slice 186 (ALV-708): the notes and change history on a Salary Slip are for HR only.

HR writes notes on a slip (the held-day note, a reason for a change). Frappe's Activity
area shows every note, every change and every e-mail to anybody who can open the slip,
and that includes the employee the slip is about. Frappe's timeline readers use
`frappe.get_all`, which no permission hook can narrow, so each door needs its own guard.

ONE RULE (`may_read_notes`). A person may read a slip's notes and history only if they
are Administrator, or hold HR Manager or HR User for the slip's company (and branch),
the slip is not their own, and their own Employee record, if they have one, is Active.
Anything missing or any fault answers no, and the fault is logged by name only.
It is NOT `recovery_limit.HR_ROLES` (that one includes System Manager) and NOT
`advance_access._hr_companies` (HR Manager only).

THE DOORS, and where each is guarded:
  * `getdoc`, `get_docinfo`, `savedocs`, `cancel`, `discard`: the stock call runs, then the
    timeline in `frappe.response["docinfo"]` is replaced by an allow-list copy. Frappe's own
    `getdoc` calls `get_docinfo` inside the module, so only the reply can be guarded.
  * `get_activity_timeline`, `get_more_email_activities`, `get_more_milestone_activities`,
    `get_communications`: the read right is checked as Frappe does, then the empty shape comes back.
  * `frappe.realtime.has_permission`: the live room of the slip is refused.
  * `/api/resource/Comment` and `/Version` lists and single rows: `comment_clause` and
    `version_clause`, called from the four hook functions in `advance_access`.
  * `_comments`, the copy of the notes on the slip row that every read of the slip carries:
    never kept for a Salary Slip (`clear_comments_copy`).
  * The Follow digest: a Document Follow row for a person who fails the rule is refused.

Every wrapper below has the SAME signature and type hints as the Frappe method it wraps
(Frappe checks argument types from them); `test_slip_notes_186` pins that, so a Frappe
upgrade that changes one fails in CI before it ships.
"""

import frappe
from frappe import _
from frappe.model.document import Document

import hrms.alvoraa_hr_core.access as access

DOCTYPE = "Salary Slip"
#: The only keys of the Desk form's `docinfo` a person outside the rule keeps.
KEEP = ("doctype", "name", "attachments", "permissions", "tags")
#: Every timeline list Frappe puts in `docinfo`. A key not named here or in KEEP is dropped.
TIMELINE_LISTS = ("comments", "communications", "automated_messages", "versions", "assignments", "shared", "views",
                  "additional_timeline_content", "milestones", "assignment_logs", "attachment_logs", "info_logs",
                  "like_logs", "workflow_logs")
NOT_ALLOWED = "You cannot do this for this salary slip."


# ── the one rule ─────────────────────────────────────────────────────────────

def _scope(user):
	"""(own employee ids, companies, branches or None) for a person who may read slip notes at all, else None.
	The Python rule and the SQL clauses both read this, so they cannot drift apart."""
	if not access.HR_ROLES & set(frappe.get_roles(user)):
		return None
	# get_all, not get_list: the answer is "may this login read", and the Employee record of the asker is the input.
	mine = frappe.get_all("Employee", filters={"user_id": user}, fields=["name", "status"], limit_page_length=0)
	if mine and not any(row.status == "Active" for row in mine):
		return None
	companies = access.permitted_companies(user)
	if not companies:
		return None
	return [row.name for row in mine], companies, access.permitted_branches(user)


def may_read_notes(slip, user=None):
	"""May this login read the notes and history of this slip? `slip` is a name, or anything with
	employee, company and branch. Fails closed: a fault answers False and writes one line, by name only."""
	user = user or frappe.session.user
	name = slip if isinstance(slip, (str, int)) else (slip.get("name") if slip else None)
	try:
		if user == "Administrator":
			return True
		scope = _scope(user)
		if scope is None:
			return False
		if isinstance(slip, (str, int)):
			slip = frappe.db.get_value(DOCTYPE, str(slip), ["employee", "company", "branch"], as_dict=True)
		if not slip or not slip.get("employee") or not slip.get("company"):
			return False
		own, companies, branches = scope
		if slip.get("employee") in own or slip.get("company") not in companies:
			return False
		return branches is None or slip.get("branch") in branches
	except Exception:
		access.log_refusal("slip_notes_rule_failed", "slip_notes.may_read_notes", DOCTYPE, name, user)
		return False


def _clause(table, doctype_column, name_column, user):
	"""The same rule as SQL, for lists. Rows of every other doctype pass untouched. For a person who
	fails the rule at the door (not HR, a leaver, no companies, or a fault) it is just 'not a slip row':
	no subquery."""
	other = f"ifnull({table}.`{doctype_column}`, '') != {frappe.db.escape(DOCTYPE)}"
	try:
		scope = _scope(user)
		if scope is None:
			return other
		own, companies, branches = scope
		where = [f"`company` in ({', '.join(frappe.db.escape(c) for c in companies)})", "ifnull(`employee`, '') != ''"]
		if own:
			where.append(f"`employee` not in ({', '.join(frappe.db.escape(e) for e in own)})")
		if branches is not None:
			where.append(f"`branch` in ({', '.join(frappe.db.escape(b) for b in branches)})")
		return f"({other} or {table}.`{name_column}` in (select `name` from `tabSalary Slip` where {' and '.join(where)}))"
	except Exception:
		access.log_refusal("slip_notes_clause_failed", "slip_notes._clause", DOCTYPE, None, user)
		return other


def comment_clause(user):
	return _clause("`tabComment`", "reference_doctype", "reference_name", user)


def version_clause(user):
	return _clause("`tabVersion`", "ref_doctype", "docname", user)


# ── the Desk form: figures stay, the timeline goes ──────────────────────────

def _scrub_docinfo():
	"""After Frappe has built `frappe.response["docinfo"]`: if it is a Salary Slip's and the caller fails
	the rule, keep an allow-list copy. Unknown keys Frappe adds later are dropped (fails closed)."""
	info = frappe.response.get("docinfo")
	if not info or info.get("doctype") != DOCTYPE or may_read_notes(info.get("name")):
		return
	clean = frappe._dict({k: info.get(k) for k in KEEP if k in info})
	clean.update({k: [] for k in TIMELINE_LISTS})
	clean.update({"user_info": {}, "document_email": None, "is_document_followed": False})
	frappe.response["docinfo"] = clean


def _restore_onload():
	"""Frappe's cancel and discard reply without running onload, and the browser then drops the `__onload` it
	had, so HR's notes area and hint would vanish until a reload. Run onload for the slip in the reply, as
	savedocs does. The onload handlers decide who gets what; a fault leaves no flag (fails closed, area hidden)."""
	from frappe.desk.form.load import run_onload

	for d in frappe.response.get("docs") or []:
		if d.get("doctype") != DOCTYPE or not d.get("name"):
			continue
		try:
			doc = frappe.get_doc(DOCTYPE, d.get("name"))
			run_onload(doc)
			d["__onload"] = doc.get("__onload")
		except Exception:
			access.log_refusal("slip_notes_onload_failed", "slip_notes._restore_onload", DOCTYPE, d.get("name"))


@frappe.whitelist()
def getdoc(doctype: str, name: str | int):
	from frappe.desk.form.load import getdoc as stock

	stock(doctype, name)
	_scrub_docinfo()


@frappe.whitelist()
def get_docinfo(
	doc: Document | dict | str | None = None,
	doctype: str | None = None,
	name: str | int | None = None,
):
	from frappe.desk.form.load import get_docinfo as stock

	stock(doc, doctype, name)
	_scrub_docinfo()


@frappe.whitelist(methods=["POST", "PUT"])
def savedocs(doc: str, action: str):
	from frappe.desk.form.save import savedocs as stock

	stock(doc, action)
	_scrub_docinfo()


@frappe.whitelist(methods=["POST", "PUT"])
def cancel(
	doctype: str | None = None,
	name: str | int | None = None,
	workflow_state_fieldname: str | None = None,
	workflow_state: str | None = None,
):
	from frappe.desk.form.save import cancel as stock

	stock(doctype, name, workflow_state_fieldname, workflow_state)
	_scrub_docinfo()
	_restore_onload()


@frappe.whitelist(methods=["POST", "PUT"])
def discard(doctype: str, name: str | int):
	from frappe.desk.form.save import discard as stock

	stock(doctype, name)
	_scrub_docinfo()
	_restore_onload()


# ── the timeline readers that return the rows themselves ─────────────────────

def _may_see_timeline(doctype, name):
	"""True when the stock reader should run. For a slip the caller fails the rule on, Frappe's own read check
	still runs (so a person who cannot open the slip gets the same refusal as before), then the answer is empty."""
	if doctype != DOCTYPE or may_read_notes(name):
		return True
	frappe.has_permission(DOCTYPE, "read", doc=str(name), throw=True)
	return False


@frappe.whitelist()
def get_activity_timeline(
	doctype: str,
	name: str | int,
	visible_types: list[str | dict[str, list[str]]] | str | None = None,
) -> dict:
	from frappe.desk.form.activity import get_activity_timeline as stock

	if _may_see_timeline(doctype, name):
		return stock(doctype, name, visible_types)
	return {"activities": [], "has_more_emails": False, "has_more_milestones": False, "next_milestone_start": 0}


@frappe.whitelist()
def get_more_email_activities(doctype: str, name: str | int, start: int) -> dict:
	from frappe.desk.form.activity import get_more_email_activities as stock

	if _may_see_timeline(doctype, name):
		return stock(doctype, name, start)
	return {"activities": [], "has_more_emails": False}


@frappe.whitelist()
def get_more_milestone_activities(doctype: str, name: str | int, start: int) -> dict:
	from frappe.desk.form.activity import get_more_milestone_activities as stock

	if _may_see_timeline(doctype, name):
		return stock(doctype, name, start)
	return {"activities": [], "has_more_milestones": False, "next_milestone_start": 0}


@frappe.whitelist()
def get_communications(doctype: str, name: str | int, start: str | int = 0, limit: str | int = 20):
	from frappe.desk.form.load import get_communications as stock

	if _may_see_timeline(doctype, name):
		return stock(doctype, name, start, limit)
	return []


# ── the live room ────────────────────────────────────────────────────────────

@frappe.whitelist(allow_guest=True)
def has_permission(doctype: str, name: str) -> bool:
	"""Frappe's check first (a bad read errors as before), then the slip's live room is refused
	to anybody who fails the rule, so the note pushed when HR writes it never reaches them. The list room has no
	name and carries no note text (only name and modified), so it is left alone: HR's slip list keeps updating."""
	from frappe.realtime import has_permission as stock

	stock(doctype, name)
	if doctype == DOCTYPE and name and not may_read_notes(name):
		frappe.throw(_(NOT_ALLOWED), frappe.PermissionError)
	return True


# ── doc events ───────────────────────────────────────────────────────────────

def slip_onload(doc, method=None):
	"""Salary Slip onload. The flag and the one line of wording go only to a person who passes the rule; the
	browser draws the Activity area only when it finds the flag (`salary_slip_recovery.js`). Never raises."""
	try:
		if may_read_notes(doc):
			doc.set_onload("alvoraa_slip_notes", {"hint": _("Notes here are visible to HR only. The employee cannot see them.")})
	except Exception:
		access.log_refusal("slip_notes_onload_failed", "slip_notes.slip_onload", DOCTYPE, doc.get("name"))


def clear_comments_copy(doc, method=None):
	"""Comment and Communication on_update. Frappe copies the first words of every note into the slip's own
	`_comments` column, and every read of the slip then carries it. Runs after Frappe's own write (controller
	method first, then doc_events), so the final value is empty. If it fails the whole save fails, the same
	transaction as Frappe's own write: nothing is kept that a person could read. The fault is logged first."""
	if doc.get("reference_doctype") != DOCTYPE or not doc.get("reference_name"):
		return
	try:
		frappe.db.set_value(DOCTYPE, doc.reference_name, "_comments", None, update_modified=False)
	except Exception:
		access.log_refusal("slip_notes_comments_not_cleared", "slip_notes.clear_comments_copy", DOCTYPE, doc.reference_name)
		raise


class FollowRefused(frappe.PermissionError):
	"""Raised only by `refuse_follow`. `overrides.salary_slip.AlvoraSalarySlip.insert` catches it so Frappe's
	automatic follow of a new slip never fails the slip's save; a manual follow still gets the message."""


def refuse_follow(doc, method=None):
	"""Document Follow validate. Follow e-mails carry a slip's notes and changes. `validate` runs even when
	Frappe saves with ignore_permissions. The message names nobody and no amount."""
	if doc.get("ref_doctype") == DOCTYPE and not may_read_notes(doc.get("ref_docname"), doc.get("user")):
		frappe.throw(_(NOT_ALLOWED), FollowRefused)
