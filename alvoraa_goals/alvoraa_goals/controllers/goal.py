import frappe
from frappe import _
from frappe.utils import now_datetime, date_diff, today


def validate_individual_goal(doc, method=None):
    from alvoraa_goals import kra_scoring

    if doc.target_value <= 0:
        frappe.throw(_("Target value must be greater than 0"))
    if doc.start_date and doc.end_date and doc.start_date > doc.end_date:
        frappe.throw(_("Start date must be before end date"))

    # Alignment is optional. An organisational objective — the company owner's,
    # typically — is where a cascade begins rather than a link within one, so it
    # has neither a parent nor a cascade to validate against.
    if doc.goal_cascade:
        cascade = frappe.get_doc("Goal Cascade", doc.goal_cascade)
        if cascade.status not in ("Active", "Draft"):
            frappe.throw(_("Cannot assign goal to a {0} cascade").format(cascade.status))

    if doc.parent_goal and doc.parent_goal == doc.name:
        frappe.throw(_("A goal cannot roll up into itself"))

    # `has_value_changed` returns True unconditionally for a new document - there is no
    # earlier version to compare against - so without the is_new() guard this rejects any
    # goal created with progress already on it (imports, seeds, carry-overs).
    if not doc.is_new() and doc.actual_progress > 0 and doc.has_value_changed("target_value"):
        # Slice 010 group D, decision 30: a target change agreed inside a review is
        # written back at completion even when progress exists. Only the review's
        # write-back sets this document flag (it cannot come from a request), and
        # it leaves an Info entry and a Version row. Every other change still meets
        # the rule.
        from alvoraa_goals.review_items import WRITE_BACK_FLAG

        if not doc.flags.get(WRITE_BACK_FLAG):
            frappe.throw(_("Cannot change target after progress has been recorded"))
    kra_scoring.refuse_weights(doc)
    _update_trajectory(doc)


def _update_trajectory(doc):
    if not doc.start_date or not doc.end_date or not doc.target_value:
        return
    days_total = date_diff(doc.end_date, doc.start_date)
    days_elapsed = date_diff(today(), doc.start_date)
    if days_elapsed <= 0:
        doc.trajectory = "Not Started"
        return
    expected_pct = min((days_elapsed / days_total) * 100, 100) if days_total > 0 else 0
    actual_pct = (doc.actual_progress / doc.target_value) * 100 if doc.target_value else 0
    from alvoraa_goals import kra_scoring

    if kra_scoring.is_measured(doc):
        # Slice 178: a measured objective's figure is its progress_pct; actual_progress stays 0.
        actual_pct = doc.progress_pct or 0
    if actual_pct >= expected_pct:
        doc.trajectory = "On Track"
    elif actual_pct >= expected_pct * 0.75:
        doc.trajectory = "At Risk"
    else:
        doc.trajectory = "Off Track"


def after_insert_goal(doc, method=None):
    _append_audit_log(doc.name, "Created", None, doc.target_value, frappe.session.user, "Goal created")


def before_submit_goal(doc, method=None):
    frappe.sendmail(
        recipients=[frappe.get_value("Employee", doc.employee, "company_email") or frappe.get_value("Employee", doc.employee, "prefered_email")],
        subject=f"Goal Submitted: {doc.goal_name}",
        message=f"Your goal '{doc.goal_name}' has been submitted. Target: {doc.target_value} {doc.unit or ''}",
    )


def on_submit_goal(doc, method=None):
    _append_audit_log(doc.name, "Status Changed", "Draft", "Submitted", frappe.session.user, "Goal submitted")


def recalculate_progress(goal_name):
    goal = frappe.get_doc("Individual Goal", goal_name)
    from alvoraa_goals import kra_scoring

    if kra_scoring.is_measured(goal):
        # Slice 178 (R6): a measured objective's figure comes from its measures only.
        return
    approved_evidence = frappe.get_all(
        "Goal Evidence",
        filters={"parent": goal_name, "validation_status": "Approved"},
        fields=["value", "evidence_type"]
    )
    # One generic `value` per evidence row, so no unit-based branching. Previously this
    # inspected goal.unit and summed either extracted_amount or extracted_order_count -
    # two sales-specific fields that no longer exist. The goal's unit is a label for
    # display; what evidence contributes is simply its value.
    total = sum(e.value or 0 for e in approved_evidence)
    old = goal.actual_progress
    goal.actual_progress = total
    goal.progress_pct = min((total / goal.target_value) * 100, 100) if goal.target_value else 0
    _update_trajectory(goal)
    if goal.progress_pct >= 100 and goal.status != "Cancelled":   # an approval never restores what HR cancelled
        goal.status = "Completed"
    goal.flags.ignore_validate = True
    goal.flags.ignore_validate_update_after_submit = True
    # Progress is worked out from approved evidence, never typed in, so it is
    # saved whoever triggered it. Every caller checks its own caller first:
    # approve_evidence (the manager or HR, who may not have write on the goal),
    # the whitelisted recalculate_progress (write), and the hourly job (slice 010).
    goal.flags.ignore_permissions = True
    goal.flags.alvoraa_approval_write = True   # ALV-692: the server's own write, from approved evidence
    goal.save()
    frappe.db.commit()
    _append_audit_log(goal_name, "Progress Updated", old, total, frappe.session.user, "Recalculated from approved evidence")
    _aggregate_cascade(goal.goal_cascade)


def _aggregate_cascade(cascade_name):
    """Roll up contributing goals' progress onto the Goal Cascade.

    Two things used to stop this working. It filtered on `docstatus: 1`, but
    nothing in the portal submits goals, so it always matched zero rows; goals
    are live from creation here, and only a cancelled one (docstatus 2) should
    be excluded. And it wrote to `__last_agg_pct`, which is not a field on the
    doctype — the value went nowhere.
    """
    if not cascade_name:
        # Organisational goals have no cascade; there is nothing to roll up to.
        return

    goals = frappe.get_all(
        "Individual Goal",
        filters={"goal_cascade": cascade_name, "docstatus": ["!=", 2]},
        fields=["actual_progress", "target_value"],
        ignore_permissions=True,
    )
    total_target = sum(g.target_value for g in goals if g.target_value)
    total_actual = sum(g.actual_progress for g in goals if g.actual_progress)
    agg_pct = (total_actual / total_target * 100) if total_target else 0

    frappe.db.set_value(
        "Goal Cascade", cascade_name,
        {"aggregate_progress_pct": agg_pct, "aggregate_updated_on": now_datetime()},
        update_modified=False,
    )


def _append_audit_log(goal_id, event_type, old_value, new_value, changed_by, reason=None, commit=True):
    try:
        log = frappe.new_doc("Goal Progress Audit Log")
        log.goal_id = goal_id
        log.event_type = event_type
        log.old_value = str(old_value) if old_value is not None else ""
        log.new_value = str(new_value) if new_value is not None else ""
        log.changed_by = changed_by or frappe.session.user
        log.change_date = now_datetime()
        log.reason = reason
        log.flags.ignore_permissions = True
        log.insert()
        if commit:
            frappe.db.commit()
    except Exception:
        frappe.log_error(frappe.get_traceback(), "Audit Log Write Failed")
