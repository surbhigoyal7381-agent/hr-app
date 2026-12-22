import frappe
from frappe import _
from frappe.utils import now_datetime
import json


@frappe.whitelist()
def get_goal_cascade(cascade_id):
    from alvoraa_goals.controllers.cascade import get_cascade_tree
    if not frappe.has_permission("Goal Cascade", "read", cascade_id):
        frappe.throw(_("Not permitted"), frappe.PermissionError)
    return get_cascade_tree(cascade_id)


@frappe.whitelist()
def get_employee_goals(employee_id=None):
    if not frappe.has_permission("Individual Goal", "read"):
        frappe.throw(_("Not permitted"), frappe.PermissionError)
    user_employee = frappe.db.get_value("Employee", {"user_id": frappe.session.user}, "name")
    if not employee_id:
        employee_id = user_employee
    if not employee_id:
        frappe.throw(_("No employee record found for your account."), frappe.DoesNotExistError)
    if user_employee != employee_id and not _may_see_goals_of(employee_id, user_employee):
        from hrms.alvoraa_hr_core.access import refuse
        refuse(_("Not permitted to view other employees' goals"), "SEC-14",
               "goal_api.get_employee_goals", "Employee", employee_id)
    goals = frappe.get_all(
        "Individual Goal",
        filters={"employee": employee_id, "status": ["!=", "Cancelled"], "docstatus": 1},
        fields=["name", "goal_name", "target_value", "unit", "actual_progress",
                "progress_pct", "status", "trajectory", "start_date", "end_date", "goal_cascade"]
    )
    for goal in goals:
        goal["evidence"] = frappe.get_all(
            "Goal Evidence",
            filters={"parent": goal["name"], "validation_status": "Approved"},
            fields=["evidence_type", "upload_date", "value", "extracted_date"]
        )
        goal["pending_evidence_count"] = frappe.db.count(
            "Goal Evidence", {"parent": goal["name"], "validation_status": "Pending"}
        )
    return goals


def _may_see_goals_of(employee_id, user_employee):
    """HR, or somebody above this employee in the reporting line (SEC-14).

    It used to ask for doctype-wide write on Individual Goal, which every
    Employee holds, so anybody could read anybody's goals and evidence values.
    """
    from alvoraa_goals.permissions import _has_full_access, descendants
    from hrms.alvoraa_hr_core.access import permitted_companies

    user = frappe.session.user
    if user == "Administrator":
        return True
    # ALV-748 (N1): an HR role is limited to the companies it looks after; the same rule
    # as goals_api._hr_may_act_for, which this app cannot import. Fails closed.
    if _has_full_access(user):
        company = frappe.db.get_value("Employee", employee_id, "company")
        if company and company in permitted_companies():
            return True
    # ALV-748 (N1): the reporting-line route is for an Active manager only.
    if not user_employee or frappe.db.get_value("Employee", user_employee, "status") != "Active":
        return False
    return employee_id in descendants(user_employee)


@frappe.whitelist()
def submit_goal_evidence(goal_id, evidence_type, value=None, extracted_date=None,
                         evidence_file=None, raw_extracted_data=None,
                         extracted_order_count=None, extracted_amount=None,
                         extracted_customer=None):
    """Record evidence against a goal.

    `value` is the single generic measure. The three trailing arguments are the
    sales-specific fields this replaced; they are accepted so that any caller not yet
    updated keeps working, and folded into `value`. They are deprecated - do not use
    them in new code. `extracted_customer` is accepted and ignored: the field no longer
    exists on Goal Evidence.
    """
    if value in (None, ""):
        value = extracted_amount if extracted_amount not in (None, "") else extracted_order_count
    goal = frappe.get_doc("Individual Goal", goal_id)
    user_employee = frappe.get_value("Employee", {"user_id": frappe.session.user}, "name")
    if goal.employee != user_employee and not frappe.has_permission("Individual Goal", "write", goal_id):
        frappe.throw(_("Not permitted to submit evidence for this goal"), frappe.PermissionError)
    # Private, uploaded by the caller, and attached to this goal - or refused (SEC-4).
    from alvoraa_goals.controllers.evidence import claim_evidence_file
    evidence_file = claim_evidence_file(evidence_file, "Individual Goal", goal_id, "goal_api.submit_goal_evidence")
    evidence = {
        "doctype": "Goal Evidence",
        "parenttype": "Individual Goal",
        "parentfield": "evidence_items",
        "parent": goal_id,
        "evidence_type": evidence_type,
        "uploaded_by": frappe.session.user,
        "upload_date": now_datetime(),
        # Waits for the manager or HR. Progress moves only when it is approved,
        # in controllers/evidence.approve_evidence (slice 010, SEC-3).
        "validation_status": "Pending",
        "value": value,
        "extracted_date": extracted_date,
        "evidence_file": evidence_file,
        "raw_extracted_data": raw_extracted_data,
    }
    row = goal.append("evidence_items", evidence)
    goal.flags.ignore_validate_update_after_submit = True
    goal.save()
    frappe.db.commit()

    return {
        "status": "Pending",
        "evidence_row": row.name,
        "progress": goal.actual_progress,
        "progress_pct": goal.progress_pct,
    }


@frappe.whitelist()
def get_cascade_alignment(cascade_id):
    # ALV-748 (R2-A, R3-1): the report holds the sum of goal targets, which the DocType gives to HR and System Manager.
    if not (frappe.has_permission("Goal Cascade", "read", cascade_id)
            and frappe.has_permission("Cascade Alignment Report", "read")):
        frappe.throw(_("Not permitted"), frappe.PermissionError)
    reports = frappe.get_all(
        "Cascade Alignment Report",
        filters={"goal_cascade": cascade_id},
        fields=["*"],
        order_by="report_date desc",
        limit=1
    )
    if reports:
        return reports[0]
    from alvoraa_goals.controllers.cascade import run_alignment_check
    return run_alignment_check(cascade_id).as_dict()


@frappe.whitelist()
def get_progress_audit_log(goal_id, start_date=None, end_date=None):
    if not frappe.has_permission("Individual Goal", "read", goal_id):
        frappe.throw(_("Not permitted"), frappe.PermissionError)
    filters = {"goal_id": goal_id}
    if start_date:
        filters["change_date"] = [">=", start_date]
    if end_date:
        filters["change_date"] = ["<=", end_date]
    return frappe.get_all(
        "Goal Progress Audit Log",
        filters=filters,
        fields=["event_type", "old_value", "new_value", "changed_by",
                "change_date", "reason"],
        order_by="change_date desc"
    )


@frappe.whitelist()
def recalculate_progress(goal_id):
    if not frappe.has_permission("Individual Goal", "write", goal_id):
        frappe.throw(_("Not permitted"), frappe.PermissionError)
    from alvoraa_goals.controllers.goal import recalculate_progress as _recalc
    _recalc(goal_id)
    goal = frappe.get_doc("Individual Goal", goal_id)
    return {"progress": goal.actual_progress, "progress_pct": goal.progress_pct, "trajectory": goal.trajectory}
