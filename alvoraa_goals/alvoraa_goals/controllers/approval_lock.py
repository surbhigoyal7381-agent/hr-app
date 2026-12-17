"""Nobody approves their own reading or sets their own score (ALV-692, SEC-3).

`read_only` on a field is only a hint to the form. A save through the REST API,
`frappe.client` or any code that passes ignore_permissions writes it anyway. So
the lock is a hook, `refuse_self_approval`, and it looks at what is being saved
against what is stored.

The only code that may move these fields is the server's own approve and
recalculate code. It says so by setting `doc.flags.alvoraa_approval_write`. A
document flag cannot be sent in a request: "flags" is a reserved key that
`BaseDocument.update` skips.

Also here is `approver_kind`: the one rule for who may approve a person's
reading or evidence. Copied from `goal_checkins.who_may_read` (slice 176),
which is not on main yet. Remove the copy when it is.
"""

import frappe
from frappe import _
from frappe.utils import cstr, flt, get_datetime, getdate

APPROVAL_WRITE_FLAG = "alvoraa_approval_write"

# (child table, fields that say who decided, fields frozen once the row is Approved)
_STATUS = {
    "progress_log": ("approval_status", ("approval_comment", "approved_by", "approved_on"), ("value", "log_date")),
    "progress_updates": ("approval_status", ("approval_comment", "approved_by", "approved_on"), ("value", "log_date")),
    "evidence_items": ("validation_status", ("approved_by", "approved_on"), ("value", "extracted_date", "upload_date")),
}

# Fields on the parent that only the server's own code may move.
_PARENT_FIELDS = {"KPI": ("actual_value",), "Individual Goal": ("actual_progress", "progress_pct")}


def _same_form(field, value):
    """A value in a form that compares the same however it arrived (string, date, float)."""
    if value in (None, ""):
        return ""
    if field in ("value", "actual_value", "actual_progress", "progress_pct"):
        return flt(value, 6)
    if field in ("log_date", "extracted_date", "upload_date"):
        return cstr(getdate(value))
    if field == "approved_on":
        return cstr(get_datetime(value).replace(microsecond=0))
    return cstr(value).strip()


def _status_form(value):
    return _same_form("status", value) or "Pending"


def refuse_self_approval(doc, method=None):
    """doc_events before_validate (and before_update_after_submit) on KPI and Individual Goal.

    before_validate, so a save with flags.ignore_validate meets it too. No role is
    exempt, Administrator included: a repair script sets the flag on purpose.
    """
    if doc.flags.get(APPROVAL_WRITE_FLAG):
        return
    before = None if doc.is_new() else (doc.get_doc_before_save() or frappe.get_doc(doc.doctype, doc.name))
    breach = []

    for field in _PARENT_FIELDS[doc.doctype]:
        now = _same_form(field, doc.get(field)) or 0.0
        was = (_same_form(field, before.get(field)) or 0.0) if before else 0.0
        if now != was:
            breach.append(field)

    for table, (status_field, decision_fields, frozen_fields) in _STATUS.items():
        if not doc.meta.get_field(table):
            continue
        stored = {r.name: r for r in (before.get(table) or [])} if before else {}
        seen = set()
        for row in doc.get(table) or []:
            old = stored.get(row.name)
            seen.add(row.name)
            if old is None:
                # A new row may only arrive waiting for a decision.
                if _status_form(row.get(status_field)) != "Pending" or any(_same_form(f, row.get(f)) for f in decision_fields):
                    breach.append(f"{table}.{status_field}")
                continue
            if _status_form(row.get(status_field)) != _status_form(old.get(status_field)) \
                    or any(_same_form(f, row.get(f)) != _same_form(f, old.get(f)) for f in decision_fields):
                breach.append(f"{table}.{status_field}")
            elif any(_same_form(f, row.get(f)) != _same_form(f, old.get(f)) for f in frozen_fields):
                # The value and date of any reading are fixed once it is logged, so the
                # number a manager approves is the number the manager saw. To correct one,
                # log a new reading.
                breach.append(f"{table}.row value or date")
        # An approved row cannot be taken out of the list either.
        if any(_status_form(r.get(status_field)) == "Approved" and name not in seen for name, r in stored.items()):
            breach.append(f"{table}.approved row removed")

    if not breach:
        return
    from hrms.alvoraa_hr_core.access import refuse

    refuse(
        _("A logged reading's value and date, and anything that approves a reading or sets a score, "
          "cannot be changed here. If a reading is wrong and still waiting, ask your manager to reject it, "
          "then log a new one. If an approved reading is wrong, tell HR so they can have it corrected."),
        "SEC-3", "approval lock", doc.doctype, doc.name,
    )


def refuse_row_save(doc, method=None):
    """before_validate and on_trash on the three row doctypes (KPI Progress Log, Goal Progress Update, Goal Evidence).

    Frappe lets a person who may write a KPI or goal save or delete one of its rows on its own (PUT on the row,
    frappe.client.save, bulk_update, savedocs, POST of a new row). Those never reach the parent's lock. Rows saved
    as part of their parent do not run these hooks, so the parent's lock still checks them. Only the server's own
    code, which sets the flag, saves a row on its own.
    """
    if doc.flags.get(APPROVAL_WRITE_FLAG):
        return
    from hrms.alvoraa_hr_core.access import refuse

    refuse(
        _("A reading or evidence row cannot be saved or deleted on its own. "
          "Log a new reading from the portal, and ask your manager to approve it."),
        "SEC-3", "approval lock (row)", doc.doctype, doc.name,
    )


def _is_leaver(user):
    """Has Employee records and none of them Active: a person who has left (their login is still on)."""
    statuses = frappe.get_all("Employee", filters={"user_id": user}, pluck="status")
    return bool(statuses) and "Active" not in statuses


def _in_hr_scope(subject, user):
    """Is this person inside the user's HR company and branch scope? Fails closed."""
    from hrms.alvoraa_hr_core import access

    cxo = user == "Administrator" or "System Manager" in frappe.get_roles(user)
    if not cxo:
        return access.employee_in_scope(subject, user)
    # A System Manager with an HR role is held to their own Company permissions, not "every company".
    from frappe.core.doctype.user_permission.user_permission import get_user_permissions

    companies = sorted({d.get("doc") for d in get_user_permissions(user).get("Company", []) if d.get("doc")})
    filters = {"name": subject, "company": ["in", companies or [""]]}
    branches = access.permitted_branches(user)
    if branches:
        filters["branch"] = ["in", branches]
    return bool(frappe.db.exists("Employee", filters))


def approver_kind(employee, user=None):
    """'manager', 'hr' or None: may this user approve this employee's readings and evidence?

    manager  the employee's CURRENT reports_to is the user's Active Employee record, and it is not the same person.
    hr       the user holds HR Manager or HR User (System Manager alone is not enough), is not a leaver,
             and the employee is in their company and branch scope.
    Nobody approves their own: not a manager, not HR, not a System Manager.
    """
    from hrms.alvoraa_hr_core.access import HR_ROLES, is_own_record

    user = user or frappe.session.user
    if not user or user == "Guest" or not employee or is_own_record(employee, user):
        return None
    reports_to = frappe.db.get_value("Employee", employee, "reports_to")
    me = frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "name")
    if me and reports_to == me:
        return "manager"
    if HR_ROLES & set(frappe.get_roles(user)) and not _is_leaver(user) and _in_hr_scope(employee, user):
        return "hr"
    return None


def refuse_unless_approver(employee, doctype, name, endpoint):
    """The gate for approve and reject: own record first (SEC-9), then the manager or HR rule (SEC-4)."""
    from hrms.alvoraa_hr_core.access import refuse, refuse_own_decision

    refuse_own_decision(employee, doctype, name, endpoint)
    if not approver_kind(employee):
        refuse(
            _("Only this person's manager, or HR for their company, can approve or reject this. "
              "Ask them, or ask HR to check who this person reports to."),
            "SEC-4", endpoint, doctype, name,
        )


def hr_scope_companies(user=None):
    """The companies this user looks after as HR, as a list. Empty means none: fails closed (slice 178, SEC-7, SEC-10).

    The list form of the rule `_in_hr_scope` answers for one person. HR Manager or HR User only (System Manager
    alone is not HR), not a leaver. A System Manager who also holds an HR role is held to their own Company
    permissions, not "every company". Branch limits are not applied here; callers that need them use
    `_in_hr_scope`.
    """
    from hrms.alvoraa_hr_core.access import HR_ROLES, permitted_companies

    user = user or frappe.session.user
    if not user or user == "Guest" or not (HR_ROLES & set(frappe.get_roles(user))) or _is_leaver(user):
        return []
    if user != "Administrator" and "System Manager" not in frappe.get_roles(user):
        return list(permitted_companies(user))
    from frappe.core.doctype.user_permission.user_permission import get_user_permissions

    return sorted({d.get("doc") for d in get_user_permissions(user).get("Company", []) if d.get("doc")})
