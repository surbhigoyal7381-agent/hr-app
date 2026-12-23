import frappe
from frappe import _
from frappe.utils import now_datetime


def validate_goal_cascade(doc, method=None):
    if doc.period_start and doc.period_end and doc.period_start > doc.period_end:
        frappe.throw(_("Period start must be before period end"))
    if doc.company_target <= 0:
        frappe.throw(_("Company target must be greater than 0"))


def get_cascade_tree(cascade_name):
    cascade = frappe.get_doc("Goal Cascade", cascade_name)
    # ALV-748 (R2-A): the caller's own goal rules decide which goals come back, and the numbers of people outside
    # their line or HR scope are blanked, as in the performance tree. run_alignment_check reads its own totals.
    goals = frappe.get_list(
        "Individual Goal",
        filters={"goal_cascade": cascade_name, "docstatus": ["!=", 2]},
        fields=["name", "employee", "employee_name", "goal_name", "target_value",
                "actual_progress", "progress_pct", "status", "trajectory",
                "parent_goal", "unit", "start_date", "end_date"],
        limit=0,
    )
    from alvoraa_goals.permissions import HIDDEN_GOAL_FIELDS, employees_with_numbers, employees_with_target

    numbers_ok = employees_with_numbers()
    target_ok = employees_with_target()
    for g in goals:
        g["numbers_hidden"] = int(g.employee not in numbers_ok)
        if g["numbers_hidden"]:
            target = g.target_value
            g.update({f: None for f in HIDDEN_GOAL_FIELDS})
            if g.employee in target_ok:
                g["target_value"] = target
    listed = {g.name for g in goals}
    roots = [g for g in goals if not g.parent_goal or g.parent_goal not in listed]
    children_map = {}
    for g in goals:
        if g.parent_goal:
            children_map.setdefault(g.parent_goal, []).append(g)

    def build_tree(node):
        node["children"] = [build_tree(c) for c in children_map.get(node["name"], [])]
        return node

    return {
        "cascade": cascade.as_dict(),
        "goals": [build_tree(r) for r in roots],
        "flat_goals": goals,
    }


def run_alignment_check(cascade_name):
    cascade = frappe.get_doc("Goal Cascade", cascade_name)
    # Goals are live from creation in the portal — nothing submits them — so
    # anything not cancelled counts toward alignment. Only the top of each
    # tree counts: a child goal is a share of its parent's target, so adding
    # it in again would count the same number twice and every multi-level
    # cascade would read Misaligned.
    goals = frappe.get_all(
        "Individual Goal",
        filters={"goal_cascade": cascade_name, "docstatus": ["!=", 2], "parent_goal": ["is", "not set"]},
        fields=["target_value"],
        ignore_permissions=True,
    )
    sum_targets = sum(g.target_value for g in goals if g.target_value)
    variance_pct = abs(cascade.company_target - sum_targets) / cascade.company_target * 100 if cascade.company_target else 0
    status = "Aligned" if variance_pct < 5 else ("Misaligned" if goals else "Not Enough Data")
    report = frappe.new_doc("Cascade Alignment Report")
    report.goal_cascade = cascade_name
    report.report_date = now_datetime()
    report.company_target = cascade.company_target
    report.sum_division_targets = sum_targets
    report.variance_pct = variance_pct
    report.status = status
    report.details = f"Company target: {cascade.company_target}, Sum of individual goal targets: {sum_targets:.2f}, Variance: {variance_pct:.1f}%"
    report.generated_by = frappe.session.user or "System"
    report.flags.ignore_permissions = True
    report.insert()
    frappe.db.commit()
    return report
