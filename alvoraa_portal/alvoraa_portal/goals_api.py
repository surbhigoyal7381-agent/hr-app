"""
Goals & Performance Management – Employee Portal API
Method path: alvoraa_portal.goals_api.*

Bridges alvoraa_goals (Individual Goal, Goal Cascade) and Frappe HRMS
(Appraisal, Appraisal Cycle, KRA) into a single API layer for the portal.
"""

import frappe
from frappe import _
from frappe.utils import today, flt, add_days
from alvoraa_goals.review_items import SELF_REVIEW_DRAFT


# ── Guards ────────────────────────────────────────────────────────────────

HR_ROLES = {"HR Manager", "HR User", "System Manager"}

def _is_hr(user=None):
    return bool(HR_ROLES.intersection(frappe.get_roles(user or frappe.session.user)))

def _employee_id(user=None):
    """Returns employee name or None — never throws."""
    if frappe.session.user == "Guest":
        return None
    return frappe.db.get_value("Employee", {"user_id": user or frappe.session.user}, "name")

def _require_employee():
    if frappe.session.user == "Guest":
        frappe.throw("Please log in.", frappe.PermissionError)
    emp = _employee_id()
    if not emp:
        frappe.throw("No Employee record found for your account.")
    return emp


def _goal_badges(goals):
    import alvoraa_goals.review_items as review_items

    return review_items.goal_badges(goals)


def _is_manager(employee_id):
    return frappe.db.count("Employee", {"reports_to": employee_id, "status": "Active"}) > 0


def _goals_installed():
    try:
        frappe.get_meta("Individual Goal")
        return True
    except Exception:
        return False


def _get_active_cycle(company=None):
    """The cycle the Goals page is about.

    Slice 035, takeover review: with a company this returns the SAME cycle the
    stat chips count and the goal list shows (current_cycle_name). Without one
    it keeps the old site-wide answer. The banner used to name a site-wide
    cycle while the numbers under it counted the employee's company cycle - on
    a tenant with more than one company those are different cycles, so the
    screen named one quarter and counted another.
    """
    if company:
        name = current_cycle_name(company)
        if not name:
            return None
        c = frappe.db.get_value(
            "Appraisal Cycle", name,
            ["name", "cycle_name", "start_date", "end_date",
             "kra_evaluation_method", "status"],
            as_dict=True,
        )
        if not c:
            return None
        c["start_date"] = str(c["start_date"]) if c["start_date"] else ""
        c["end_date"]   = str(c["end_date"])   if c["end_date"]   else ""
        return c

    cycles = frappe.get_all(
        "Appraisal Cycle",
        filters={"status": "In Progress"},
        fields=["name", "cycle_name", "start_date", "end_date",
                "kra_evaluation_method", "status"],
        order_by="start_date desc",
        limit=1,
    )
    if not cycles:
        cycles = frappe.get_all(
            "Appraisal Cycle",
            filters={"status": ["!=", "Completed"]},
            fields=["name", "cycle_name", "start_date", "end_date",
                    "kra_evaluation_method", "status"],
            order_by="start_date desc",
            limit=1,
        )
    if not cycles:
        return None
    c = cycles[0]
    c["start_date"] = str(c["start_date"]) if c["start_date"] else ""
    c["end_date"]   = str(c["end_date"])   if c["end_date"]   else ""
    return c


# ── Goal percentages: one cycle at a time (slice 035) ────────────────────────
#
# Goal averages used to take every goal an employee ever had. At PP Jewellers
# that blended a finished Q1 (goals averaging 97%) with the live Q2 (71%): 210
# of 213 people showed a figure 13 points high on average, up to 50 - on the
# chart managers look at while they rate. The appraisal's own goal score was
# always per cycle; now the screens are too.

def current_cycle_name(company):
    """The cycle a goal percentage is about, for one company (decision Q-G1).

    In Progress, else the newest not Completed - the rule get_performance_context
    uses, but per company, since every Appraisal Cycle belongs to one. Between
    cycles, when all are Completed, the newest one, so the figure still speaks
    about a single cycle rather than falling back to all of them. None when the
    company has no cycle at all: then there is nothing to separate.
    """
    if not company:
        return None
    for status in ("In Progress", ["!=", "Completed"], ["is", "set"]):
        name = frappe.db.get_value("Appraisal Cycle", {"company": company, "status": status},
                                   "name", order_by="start_date desc")
        if name:
            return name
    return None


def goal_average(goals):
    """Weighted by weightage when the goals carry weights, a plain average when none do (Q-G2).

    As in the appraisal's goal score, a goal with no weight counts for nothing
    once any goal in the set has one. Cancelled goals are the caller's to drop.
    """
    if not goals:
        return 0.0
    weights = [flt(g.get("weightage")) for g in goals]
    if sum(weights) > 0:
        return sum(flt(g.get("progress_pct")) * w for g, w in zip(goals, weights)) / sum(weights)
    return sum(flt(g.get("progress_pct")) for g in goals) / len(goals)


def cycle_by_employee(emp_ids):
    """{employee: the cycle their goals are counted in}, one lookup per company.

    Slice 035, takeover review. Every screen that counts, averages or lists
    goals must use THIS, so a chip's number always equals the list it links to.
    """
    emp_ids = [e for e in emp_ids if e]
    if not emp_ids:
        return {}
    companies = frappe.get_all("Employee", filters={"name": ["in", emp_ids]},
                               fields=["name", "company"])
    cycles = {c: current_cycle_name(c) for c in {e["company"] for e in companies}}
    return {e["name"]: cycles.get(e["company"]) for e in companies}


def in_cycle(goals, cycle_of):
    """Keep this quarter's goals, and goals that belong to no quarter at all.

    Three cases, and the middle one is the one that matters:

      * the company has no cycle      -> nothing to separate, keep everything
      * the goal has no cycle         -> KEEP IT. It has no quarter that ended,
                                         so it is still someone's live goal.
                                         Dropping it would take a real goal off
                                         the owner's own screen - PP Jewellers
                                         has one such goal today.
      * the goal names another cycle  -> drop it. This is the original defect:
                                         a finished Q1 left "Active" blending
                                         into Q2's figures.

    Every screen that counts, averages or lists goals uses THIS, so a chip's
    number always equals the list it links to.
    """
    out = []
    for g in goals:
        cycle = cycle_of.get(g.get("employee"))
        if not cycle or not g.get("appraisal_cycle") or g.get("appraisal_cycle") == cycle:
            out.append(g)
    return out


def _dashboard_stats(emp_id):
    if not _goals_installed():
        return {"total": 0, "active": 0, "completed": 0, "at_risk": 0,
                "avg_progress": 0, "upcoming_deadlines": 0, "cycle": None}

    cycle = current_cycle_name(frappe.db.get_value("Employee", emp_id, "company"))
    goals = in_cycle(
        frappe.get_all(
            "Individual Goal",
            filters={"employee": emp_id, "docstatus": ["!=", 2]},
            fields=["employee", "appraisal_cycle", "status", "progress_pct",
                    "trajectory", "end_date", "weightage"],
        ),
        {emp_id: cycle},
    )
    total     = len(goals)
    active    = sum(1 for g in goals if g["status"] == "Active")
    completed = sum(1 for g in goals if g["status"] == "Completed")
    at_risk   = sum(1 for g in goals if g.get("trajectory") in ("At Risk", "Off Track"))
    avg_pct   = round(goal_average([g for g in goals if g["status"] != "Cancelled"]), 1)
    # "Due in 30 Days" is the count of the list the chip opens. That list
    # (gpRenderDeadlines) takes Active goals ending between today and today+30.
    # This count had no lower bound, so a goal whose date had already gone by
    # was counted as "due" and then did not appear in the list beneath it.
    deadline30 = str(add_days(today(), 30))
    td = str(today())
    upcoming  = sum(
        1 for g in goals
        if g.get("end_date") and td <= str(g["end_date"]) <= deadline30
        and g["status"] == "Active"
    )
    return {
        "total": total, "active": active, "completed": completed,
        "at_risk": at_risk, "avg_progress": avg_pct,
        "upcoming_deadlines": upcoming,
        # Which cycle every number above is about, so the page can name it and
        # the goal list can show exactly the same goals.
        "cycle": cycle,
    }


# ══════════════════════════════════════════════════════════════════════════
# Public endpoints
# ══════════════════════════════════════════════════════════════════════════

@frappe.whitelist()
def get_portal_context():
    """Boot call: employee info + goal dashboard + active appraisal cycle."""
    if frappe.session.user == "Guest":
        frappe.throw("Please log in.", frappe.PermissionError)

    emp_id = _employee_id()
    is_hr  = _is_hr()

    # HR users without an Employee record are allowed — they see the full HR Setup tab.
    if not emp_id and not is_hr:
        frappe.throw("No Employee record found for your account.")

    emp = {}
    if emp_id:
        emp = frappe.db.get_value(
            "Employee", emp_id,
            ["employee_name", "designation", "department", "image"],
            as_dict=True,
        ) or {}

    return {
        "employee_id":    emp_id or "",
        "employee_name":  emp.get("employee_name", ""),
        "designation":    emp.get("designation", ""),
        "department":     emp.get("department", ""),
        "avatar":         emp.get("image", ""),
        "is_hr":          is_hr,
        "is_manager":     _is_manager(emp_id) if emp_id else False,
        "goals_installed": _goals_installed(),
        "dashboard":      _dashboard_stats(emp_id) if emp_id else {},
        "cycle":          _get_active_cycle(
            frappe.db.get_value("Employee", emp_id, "company") if emp_id else None),
    }


@frappe.whitelist()
def get_my_goals(include_team=0):
    """Individual Goals for the current employee.

    With include_team, also returns goals raised for anyone in their subtree, so
    a manager sees what they set for their people alongside their own.
    """
    emp_id = _require_employee()
    if not _goals_installed():
        return []

    if int(include_team or 0):
        subjects = _manageable_employees()
    else:
        subjects = [emp_id]

    goals = frappe.get_all(
        "Individual Goal",
        filters={"employee": ["in", subjects or [""]], "docstatus": ["!=", 2]},
        fields=[
            "name", "goal_name", "goal_cascade", "parent_goal", "target_value", "unit",
            "actual_progress", "progress_pct", "trajectory", "status",
            "start_date", "end_date", "docstatus", "owner", "employee", "employee_name",
            "appraisal_cycle",
        ],
        order_by="trajectory asc, end_date asc",
    )
    # This cycle only (slice 035, takeover review). The stat chips above this
    # list already count one cycle; while the list showed every cycle, "Active
    # Goals 1" sat on top of two goals and "Due in 30 Days" opened a list with
    # a different number of rows in it. One cycle, named on the banner,
    # counted in the chips, shown in the list.
    goals = in_cycle(goals, cycle_by_employee(subjects))
    hr = _is_hr()
    # Slice 178: in a By KRA cycle each goal carries its own figure and its area's.
    from alvoraa_goals import kra_scoring

    kra_scoring.attach_figures(goals)
    for g in goals:
        # Editing follows the creator, not the subject — see alvoraa_goals.permissions.
        g["can_edit"] = int(hr or g["owner"] == frappe.session.user)
        g["is_own"] = int(g["employee"] == emp_id)
        # Nothing above it: an organisational objective rather than a link in
        # someone else's chain.
        g["is_organisational"] = int(not g["parent_goal"] and not g["goal_cascade"])
        # **Counted through the same query path as the contributor list.**
        #
        # `frappe.db.count` and `frappe.get_all` do not agree on a negation.
        # `get_all` wraps the column - `IFNULL(`status`,'') <> 'Cancelled'` -
        # and `db.count` does not. `NULL <> 'Cancelled'` is NULL in SQL, not
        # true, so the count dropped every KPI whose status is NULL while
        # `goal_detail` (which uses `get_all` with this exact filter) listed
        # them: the chip on the card came out short of the list on the
        # detail screen. `KPI.status` is nullable and not required.
        #
        # `frappe.get_all` reads past the permission layer by itself, which
        # is what `frappe.db.count` did here before, so the number this chip
        # shows has not changed for anybody. SEC-16's ceiling on this module
        # is a count of a STRING, so spelling the flag out again - even in a
        # comment - raises it for no behaviour at all.
        g["linked_kpi_count"] = len(frappe.get_all(
            "KPI",
            filters={"individual_goal": g["name"], "status": ["!=", "Cancelled"]},
            pluck="name", limit_page_length=0,
        ))
        g["evidence_count"]   = frappe.db.count("Goal Evidence", {"parent": g["name"]})
        g["pending_evidence"] = frappe.db.count(
            "Goal Evidence", {"parent": g["name"], "validation_status": "Pending"}
        )
        g["start_date"] = str(g["start_date"]) if g["start_date"] else ""
        g["end_date"]   = str(g["end_date"])   if g["end_date"]   else ""
        # Resolve cascade label
        g["cascade_name"] = frappe.db.get_value(
            "Goal Cascade", g["goal_cascade"], "cascade_name"
        ) or g["goal_cascade"] or ""
    return goals


@frappe.whitelist()
def get_goals_by_area():
    """The signed-in person's own Goals page in a cycle scored by KRA (slice 178). Own record only: there is no
    employee argument, so nobody can ask for someone else's figures through here."""
    emp_id = _require_employee()
    if not _goals_installed():
        return {"by_kra": 0}
    from alvoraa_goals import kra_scoring

    cycle = cycle_by_employee([emp_id]).get(emp_id)
    if not cycle or not kra_scoring.is_by_kra(cycle):
        return {"by_kra": 0}
    return dict(kra_scoring.area_page(emp_id, cycle), employee=emp_id, cycle=cycle)


@frappe.whitelist()
def get_active_cascades():
    """Active Goal Cascades available for employees to align to."""
    if not _goals_installed():
        return []
    cascades = frappe.get_all(
        "Goal Cascade",
        filters={"status": "Active"},
        fields=["name", "cascade_name", "unit", "period_start", "period_end",
                "company_target", "description"],
        order_by="period_end asc",
    )
    for c in cascades:
        c["period_start"] = str(c["period_start"]) if c["period_start"] else ""
        c["period_end"]   = str(c["period_end"])   if c["period_end"]   else ""
    return cascades


# ── Cascade alignment: the goals an employee may parent their own goal to ──

# Guards a reports_to cycle (A reports to B reports to A), which would otherwise
# spin forever, and keeps a pathological org chart from producing a huge list.
MAX_CHAIN_DEPTH = 10

# Org-tree walks live in alvoraa_goals so the permission hooks and the portal
# agree on what "subordinate" means.
from alvoraa_goals.permissions import (  # noqa: E402
    descendants as _descendants,
    manager_chain as _manager_chain,
    manageable_employees as _manageable_employees,
)


def _alignable_goal_ids(employee_id):
    """Set of Individual Goal ids this employee is allowed to align under."""
    return {g["name"] for g in _chain_goals(employee_id)}


def _permitted_companies():
    """The companies this caller may act for as HR.

    One definition, imported - not a third copy. `approve_goal_update` and
    `_pending_approvals_scope_query` already call this; everything else in this
    module used to hold an HR role and reach the whole tenant.
    """
    from hrms.alvoraa_hr_core.access import permitted_companies

    return permitted_companies()


def _hr_may_act_for(employee_id):
    """Is this employee inside the companies the caller looks after?

    **Holding an HR role is not a company scope.** On a tenant with more than
    one company, HR at the Delhi store could set goals for, read and rewrite the
    goals of somebody at the Mumbai store, because every guard in this module
    but one returned early for any HR role with no company check at all. Its one
    scoped sibling, `approve_goal_update`, is where this rule comes from.

    Fails closed, on purpose (SEC-4): an employee with no company on their
    record, or an HR user with neither a Company user-permission nor an active
    Employee record of their own, gets nothing rather than everything.
    """
    if not employee_id:
        return False
    company = frappe.db.get_value("Employee", employee_id, "company")
    return bool(company) and company in _permitted_companies()


def _refuse_other_company(employee_id, endpoint):
    from hrms.alvoraa_hr_core.access import refuse

    refuse(
        "This employee belongs to a company you do not look after. "
        "Ask the HR person for their company to do this.",
        "SEC-26", endpoint, "Employee", employee_id,
    )


def _require_manages(employee_id):
    """Caller must be this employee, somewhere above them in the tree, or HR
    for their company.

    The reporting line is checked FIRST, so an HR person who happens to be this
    person's actual manager keeps working even when the two are in different
    companies - that reach comes from the org chart, not from the role.
    """
    me = _employee_id()
    if me and employee_id == me:
        return
    # In-company HR answers with one `get_value`, before the tree is walked -
    # `_descendants` on a 981-person tenant is not a price to pay for the
    # commonest caller.
    if _is_hr() and _hr_may_act_for(employee_id):
        return
    if me and employee_id in _descendants(me):
        return
    if _is_hr():
        _refuse_other_company(employee_id, "goals_api._require_manages")
    _require_employee()
    frappe.throw(
        "You can only do this for yourself or someone who reports to you.",
        frappe.PermissionError,
    )


def _is_hr(user=None):
    from alvoraa_goals.permissions import FULL_ACCESS_ROLES
    return bool(FULL_ACCESS_ROLES.intersection(frappe.get_roles(user or frappe.session.user)))


@frappe.whitelist()
def get_manageable_employees():
    """Employees the caller may raise goals and KPIs for: self plus subtree."""
    if _is_hr():
        # Scoped with the WRITE path it feeds, not left wide. A picker that
        # offers people `create_goal` will then refuse breaks this codebase's
        # rule that a row you can see is a row you can act on.
        #
        # Three ways in, as an OR: the companies this HR person looks after,
        # anyone who reports to them, and their own record - so an HR person
        # whose own Employee sits in a company they have no permission for can
        # still raise a goal for themselves.
        me = _employee_id()
        or_filters = {"company": ["in", _permitted_companies() or [""]]}
        if me:
            or_filters["reports_to"] = me
            or_filters["name"] = me
        rows = frappe.get_all(
            "Employee", filters={"status": "Active"}, or_filters=or_filters,
            fields=["name", "employee_name", "designation"], order_by="employee_name",
        )
    else:
        allowed = _manageable_employees()
        rows = frappe.get_all(
            "Employee", filters={"name": ["in", allowed or [""]]},
            fields=["name", "employee_name", "designation"], order_by="employee_name",
            ignore_permissions=True,
        )
    me = frappe.db.get_value("Employee", {"user_id": frappe.session.user}, "name")
    for r in rows:
        r["is_self"] = int(r["name"] == me)
    return rows


def _chain_goals(employee_id):
    """Active goals owned by everyone up the employee's reporting line.

    Deliberately read with ignore_permissions and a narrow field list. Row-level
    scoping (alvoraa_goals.permissions) restricts an employee to their own rows,
    which is right for browsing but would hide exactly the goals they must align
    to. Alignment needs the goal's *definition* — what it is and what it targets
    — so progress, evidence and ratings are not returned here.
    """
    chain = _manager_chain(employee_id)
    if not chain:
        return []

    goals = frappe.get_all(
        "Individual Goal",
        filters={
            "employee": ["in", chain],
            "status": ["in", ["Active", "Completed"]],
            "docstatus": ["!=", 2],
        },
        fields=["name", "goal_name", "employee", "employee_name", "goal_cascade",
                "target_value", "unit", "start_date", "end_date"],
        ignore_permissions=True,
    )

    depth_of = {emp: i + 1 for i, emp in enumerate(chain)}
    for g in goals:
        g["depth"] = depth_of.get(g["employee"], 99)
        g["start_date"] = str(g["start_date"]) if g["start_date"] else ""
        g["end_date"] = str(g["end_date"]) if g["end_date"] else ""
    goals.sort(key=lambda g: (-g["depth"], g["goal_name"] or ""))
    return goals


@frappe.whitelist()
def get_alignment_options():
    """What an employee can align a new goal to, ordered top of the org down.

    Two kinds of option:
      - the company's active Goal Cascades (the top of every tree), and
      - the active goals of each manager up this employee's reporting line,
        so an individual goal rolls up through its actual chain of command.
    """
    emp_id = _require_employee()
    if not _goals_installed():
        return {"options": [], "chain": []}

    options = []
    for c in get_active_cascades():
        options.append({
            "type":         "cascade",
            "value":        c["name"],
            "cascade":      c["name"],
            "parent_goal":  "",
            "label":        c["cascade_name"],
            "level":        "Company objective",
            "unit":         c["unit"] or "",
            "target":       flt(c["company_target"]),
            "period_start": c["period_start"],
            "period_end":   c["period_end"],
        })

    for g in _chain_goals(emp_id):
        relation = "Your manager" if g["depth"] == 1 else f"{g['depth']} levels up"
        options.append({
            "type":         "goal",
            "value":        g["name"],
            "cascade":      g["goal_cascade"] or "",
            "parent_goal":  g["name"],
            "label":        g["goal_name"],
            "level":        f"{relation} · {g['employee_name'] or g['employee']}",
            "unit":         g["unit"] or "",
            "target":       flt(g["target_value"]),
            "period_start": g["start_date"],
            "period_end":   g["end_date"],
        })

    # Not every goal is derived from one above it. The company owner's objective
    # is where a cascade starts, so "aligned to nothing" has to be a real,
    # selectable answer rather than something you work around.
    options.append({
        "type":         "none",
        "value":        "__none__",
        "cascade":      "",
        "parent_goal":  "",
        "label":        "Organisational objective — this one is the source",
        "level":        "Not cascaded",
        "unit":         "",
        "target":       0,
        "period_start": "",
        "period_end":   "",
    })

    chain = [
        frappe.db.get_value("Employee", e, "employee_name") or e
        for e in _manager_chain(emp_id)
    ]
    return {"options": options, "chain": chain}


@frappe.whitelist()
def create_goal(goal_name, target_value, start_date, end_date, cascade_id=None,
                parent_goal=None, employee=None, unit=None,
                goal_type="Business", company_value=None, is_extra_initiative=0,
                appraisal_cycle=None, kra=None):
    """Create an Individual Goal for yourself or for one of your subordinates.

    Alignment is optional. Not every goal is derived from one above it — the
    company owner's objective is the source of the cascade, not a link in it, so
    a goal with neither a parent nor a cascade is a valid organisational goal.

    When `parent_goal` is given it must belong to someone on the *subject*
    employee's reporting line; the chain is re-derived server-side rather than
    trusted from the client, so a crafted request cannot attach a goal under an
    arbitrary colleague's.
    """
    me = _require_employee()
    if not _goals_installed():
        frappe.throw("Goals module is not installed on this site.")

    emp_id = employee or me
    if emp_id != me:
        _require_manages(emp_id)

    if parent_goal:
        if parent_goal not in _alignable_goal_ids(emp_id):
            frappe.throw(
                "You can only align a goal to one held by someone in your reporting line.",
                frappe.PermissionError,
            )
        # Inherit the cascade from the parent so the whole chain traces back to
        # the same company objective even if the client sent something else.
        parent_cascade = frappe.db.get_value("Individual Goal", parent_goal, "goal_cascade")
        if parent_cascade:
            cascade_id = parent_cascade

    if cascade_id:
        cascade = frappe.get_doc("Goal Cascade", cascade_id)
        if cascade.status != "Active":
            frappe.throw(f"Goal Cascade '{cascade.cascade_name}' is not active.")
        unit = unit or cascade.unit

    goal = frappe.new_doc("Individual Goal")
    goal.employee    = emp_id
    goal.goal_name   = goal_name
    goal.goal_cascade = cascade_id or None
    goal.parent_goal = parent_goal or None
    goal.unit        = unit or ""
    goal.target_value = flt(target_value)
    goal.start_date  = start_date
    goal.end_date    = end_date
    goal.status      = "Active"
    goal.goal_type   = goal_type or "Business"
    # Validated on the document, not here: the rule has to hold for the desk and
    # the API too, so kra_api.validate_goal_kra owns it. Passing None is fine -
    # a draft without a KRA is a legitimate state.
    if kra:
        goal.kra = kra
    goal.company_value = company_value or None
    goal.is_extra_initiative = int(is_extra_initiative or 0)
    if appraisal_cycle and frappe.db.exists("Appraisal Cycle", appraisal_cycle):
        goal.appraisal_cycle = appraisal_cycle
    goal.insert()
    frappe.db.commit()

    return {
        "name":            goal.name,
        "goal_name":       goal.goal_name,
        "employee":        goal.employee,
        "status":          goal.status,
        "parent_goal":     goal.parent_goal or "",
        "goal_cascade":    goal.goal_cascade or "",
        "is_organisational": int(not goal.parent_goal and not goal.goal_cascade),
        "message":         "Goal created successfully.",
    }


def _require_can_edit(doc, what):
    """Editing and deleting are the creator's right, plus HR's.

    Being someone's manager lets you raise a goal for them; it does not let you
    rewrite one they wrote for themselves.
    """
    if _is_hr():
        # HR's reach stops at the companies they look after (SEC-26).
        if _hr_may_act_for(doc.employee):
            return
        _refuse_other_company(doc.employee, "goals_api._require_can_edit")
    me = _require_employee()
    if doc.employee != me and doc.employee not in _descendants(me):
        frappe.throw(
            f"That {what} belongs to someone outside your team.", frappe.PermissionError
        )
    if doc.owner != frappe.session.user:
        frappe.throw(
            f"Only whoever created this {what} — or HR — can change it.",
            frappe.PermissionError,
        )


@frappe.whitelist()
def update_goal(goal_id, goal_name=None, target_value=None, start_date=None,
                end_date=None, status=None, parent_goal=None,
                goal_type=None, company_value=None, is_extra_initiative=None, kra=None):
    """Revise a goal you created, for yourself or a subordinate.

    `kra` (slice 178) sets or clears the Key Result Area later. Who may: the creator or HR in scope
    (_require_can_edit), and only while no reading under it is approved; after that, the person's line
    manager or HR (kra_scoring.refuse_changes_after_approval, on the save).
    """
    goal = frappe.get_doc("Individual Goal", goal_id)
    _require_can_edit(goal, "goal")

    if goal.docstatus == 1:
        frappe.throw("This goal is submitted and can no longer be edited.")

    if goal_name is not None:
        goal.goal_name = goal_name
    if target_value is not None:
        goal.target_value = flt(target_value)
    if start_date:
        goal.start_date = start_date
    if end_date:
        goal.end_date = end_date
    if status:
        goal.status = status
    if parent_goal is not None:
        if parent_goal and parent_goal not in _alignable_goal_ids(goal.employee):
            frappe.throw(
                "You can only align a goal to one held by someone in that employee's "
                "reporting line.",
                frappe.PermissionError,
            )
        if parent_goal == goal.name:
            frappe.throw("A goal cannot roll up into itself.")
        # Clearing the parent is legitimate: it turns the goal back into a
        # standalone organisational objective.
        goal.parent_goal = parent_goal or None
        if parent_goal:
            parent_cascade = frappe.db.get_value("Individual Goal", parent_goal, "goal_cascade")
            if parent_cascade:
                goal.goal_cascade = parent_cascade

    if goal_type is not None:
        goal.goal_type = goal_type
    if kra is not None:
        if kra and not frappe.db.exists("KRA", kra):
            frappe.throw(_("That Key Result Area does not exist."))
        goal.kra = kra or None
    if company_value is not None:
        goal.company_value = company_value or None
    if is_extra_initiative is not None:
        goal.is_extra_initiative = int(is_extra_initiative or 0)

    goal.save()
    frappe.db.commit()
    return {"name": goal.name, "message": "Goal updated."}


@frappe.whitelist()
def delete_goal(goal_id):
    """Delete a goal you created. Refuses while anything still rolls into it."""
    goal = frappe.get_doc("Individual Goal", goal_id)
    _require_can_edit(goal, "goal")

    children = frappe.get_all(
        "Individual Goal", filters={"parent_goal": goal_id}, pluck="goal_name",
        ignore_permissions=True,
    )
    if children:
        frappe.throw(
            "Other goals still roll up into this one: " + ", ".join(children[:5]) +
            (" …" if len(children) > 5 else "") +
            ". Re-align or remove them first."
        )

    linked_kpis = frappe.get_all(
        "KPI", filters={"individual_goal": goal_id}, pluck="kpi_name",
        ignore_permissions=True,
    )
    if linked_kpis:
        frappe.throw(
            "KPIs are still linked to this objective: " + ", ".join(linked_kpis[:5]) +
            (" …" if len(linked_kpis) > 5 else "") + ". Unlink them first."
        )

    name = goal.goal_name
    frappe.delete_doc("Individual Goal", goal_id)
    frappe.db.commit()
    return {"message": f"Goal '{name}' deleted."}


@frappe.whitelist()
def get_linkable_objectives(employee=None):
    """Objectives a KPI for `employee` may hang off.

    That is the employee's own goals plus every goal held above them, which is
    what lets one objective gather KPIs from several people down its branch.
    """
    me = _require_employee()
    emp_id = employee or me
    if emp_id != me:
        _require_manages(emp_id)

    own = frappe.get_all(
        "Individual Goal",
        filters={"employee": emp_id, "status": ["in", ["Active", "Completed"]],
                 "docstatus": ["!=", 2]},
        fields=["name", "goal_name", "employee", "employee_name", "target_value",
                "unit", "goal_cascade"],
        ignore_permissions=True,
    )
    for g in own:
        g["level"] = "Own objective"

    upward = _chain_goals(emp_id)
    for g in upward:
        relation = "Manager" if g["depth"] == 1 else f"{g['depth']} levels up"
        g["level"] = f"{relation} · {g['employee_name'] or g['employee']}"

    return own + upward


@frappe.whitelist()
def get_goal_detail(goal_id):
    """Full goal record with evidence list. Employee can only see own goals."""
    from alvoraa_goals.controllers.approval_lock import approver_kind
    from alvoraa_portal import hr_api
    emp_id = _require_employee()
    goal = frappe.get_doc("Individual Goal", goal_id)

    # Viewable if it is yours, one of your subordinates', or one you may align
    # to (i.e. held above you) — the last case is why a plain "is it mine"
    # check is not enough now that goals cascade.
    # An HR role on its own is not a reason to read another company's goals
    # (SEC-26). Where the caller is genuinely in this person's reporting line,
    # the ordinary check below still lets them through.
    may_hr = _is_hr() and _hr_may_act_for(goal.employee)
    if not may_hr:
        viewable = set(_manageable_employees()) | set(_manager_chain(emp_id))
        if goal.employee not in viewable:
            frappe.throw(
                "That goal belongs to someone outside your reporting line.",
                frappe.PermissionError,
            )

    cascade_name = (
        frappe.db.get_value("Goal Cascade", goal.goal_cascade, "cascade_name")
        or goal.goal_cascade or ""
    )

    # Everything that rolls into this objective. One goal deliberately gathers
    # KPIs from several people down the owner's branch, so these are grouped by
    # employee rather than listed flat.
    linked = frappe.get_all(
        "KPI",
        filters={"individual_goal": goal.name, "status": ["!=", "Cancelled"]},
        fields=["name", "kpi_name", "employee", "employee_name", "unit",
                "target_value", "actual_value", "attainment_pct", "weightage",
                "appraisal_cycle", "status"],
        order_by="employee_name asc, kpi_name asc",
        ignore_permissions=True,
    )
    # ALV-748 (L1): the numbers of people outside the caller's line or HR scope arrive blank, as in the tree.
    from alvoraa_goals.permissions import (
        HIDDEN_GOAL_FIELDS, HIDDEN_KPI_FIELDS, employees_with_numbers, employees_with_target,
    )

    numbers_ok = employees_with_numbers()
    for k in linked:
        k["numbers_hidden"] = int(k["employee"] not in numbers_ok)
        if k["numbers_hidden"]:
            k.update({f: None for f in HIDDEN_KPI_FIELDS if f in k})
    contributors = {}
    for k in linked:
        contributors.setdefault(k["employee"], {
            "employee": k["employee"],
            "employee_name": k["employee_name"] or k["employee"],
            "kpis": [],
        })["kpis"].append(k)
    for c in contributors.values():
        c["avg_attainment"] = None if c["kpis"][0]["numbers_hidden"] else round(
            sum(flt(k["attainment_pct"]) for k in c["kpis"]) / len(c["kpis"]), 1
        )

    child_goals = frappe.get_all(
        "Individual Goal",
        filters={"parent_goal": goal.name, "docstatus": ["!=", 2]},
        fields=["name", "goal_name", "employee", "employee_name", "progress_pct", "status"],
        ignore_permissions=True,
    )
    for c in child_goals:
        c["numbers_hidden"] = int(c.pop("employee") not in numbers_ok)
        if c["numbers_hidden"]:
            c.update({"progress_pct": None, "status": None})

    created_by_name = (
        frappe.db.get_value("User", goal.owner, "full_name") or goal.owner or ""
    ) if goal.owner else ""

    detail = {
        "name":            goal.name,
        "goal_name":       goal.goal_name,
        "description":     getattr(goal, "description", "") or "",
        "employee":        goal.employee,
        "employee_name":   goal.employee_name or goal.employee,
        "owner":           goal.owner or "",
        "created_by_name": created_by_name,
        "goal_cascade":    goal.goal_cascade,
        "cascade_name":    cascade_name,
        "parent_goal":     goal.parent_goal or "",
        "target_value":    flt(goal.target_value),
        "unit":            goal.unit or "",
        "actual_progress": flt(goal.actual_progress),
        "progress_pct":    flt(goal.progress_pct),
        "trajectory":      goal.trajectory or "Not Started",
        "status":          goal.status,
        "start_date":      str(goal.start_date) if goal.start_date else "",
        "end_date":        str(goal.end_date)   if goal.end_date   else "",
        "docstatus":       goal.docstatus,
        "goal_type":       getattr(goal, "goal_type", "") or "",
        "company_value":   getattr(goal, "company_value", "") or "",
        # The flag and the gate say the same thing: `_require_can_edit` now
        # stops HR outside the company, so the pencil must not be drawn either.
        "can_edit":        int(may_hr or goal.owner == frappe.session.user),
        "is_mine":         int(goal.employee == emp_id),
        # ALV-760: the status control, for the direct manager or HR; the same rule update_goal_status asks.
        "can_set_status":  int(goal.employee != emp_id and hr_api.may_set_goal_status(emp_id, goal.employee)),
        # The "Save progress" box: drawn only for someone set_goal_progress will accept (ALV-692).
        "can_set_progress": int(approver_kind(goal.employee) is not None),
        "is_organisational": int(not goal.parent_goal and not goal.goal_cascade),
        # Slice 010 group D (R5, PRIV-10): only "in a review" and the day after
        # which updates no longer change it.
        "review_badge":    _goal_badges([goal.as_dict()]).get(goal.name),
        "linked_kpis":     linked,
        "contributors":    sorted(contributors.values(), key=lambda c: c["employee_name"]),
        "child_goals":     child_goals,
        "evidence": [
            {
                "name":                  e.name,
                "evidence_type":         e.evidence_type or "",
                "upload_date":           str(e.upload_date)       if e.upload_date   else "",
                "validation_status":     e.validation_status      or "Pending",
                "value":                 flt(e.value),   # ALV-696: evidence carries one `value` now
                "extracted_date":        str(e.extracted_date)    if e.extracted_date else "",
                "rejection_reason":      e.rejection_reason       or "",
            }
            for e in (goal.evidence_items or [])
        ],
    }
    detail["numbers_hidden"] = int(goal.employee not in numbers_ok)
    if detail["numbers_hidden"]:
        target = detail["target_value"]
        detail.update({f: None for f in HIDDEN_GOAL_FIELDS})
        detail["evidence"] = []       # evidence values are the goal's numbers too
        if goal.employee in employees_with_target():
            detail["target_value"] = target       # a goal held above you shows what it aims at, nothing else
    return detail


def _refuse_typed_progress_on_measured(goal, endpoint):
    """Slice 178 (SEC-6, AC-38): no typed progress on an objective whose figure comes from its measures."""
    from alvoraa_goals import kra_scoring

    if kra_scoring.is_measured(goal):
        from hrms.alvoraa_hr_core.access import refuse

        refuse(_("This objective's progress comes from its measures. To change it, approve or reject a reading."),
               "178-SEC-6", endpoint, "Individual Goal", goal.name)


@frappe.whitelist()
def set_goal_progress(goal_id, actual_progress):
    """Allow HR/managers to manually override actual_progress on a goal."""
    emp_id = _require_employee()
    goal = frappe.get_doc("Individual Goal", goal_id)
    # Setting a goal's number is an approval-sized decision (ALV-692): the person's current manager,
    # or HR for their company, never the person themselves, never a leaver, never System Manager alone.
    from alvoraa_goals.controllers.approval_lock import refuse_unless_approver
    refuse_unless_approver(goal.employee, "Individual Goal", goal.name, "goals_api.set_goal_progress")
    # Progress set by hand has no dated fact behind it, so while a review holds
    # the goal it would change the review's number unseen (decision 21).
    _refuse_typed_progress_on_measured(goal, "goals_api.set_goal_progress")
    import alvoraa_goals.review_items as review_items
    if review_items.holds("Individual Goal", [goal.name]):
        from hrms.alvoraa_hr_core.access import refuse
        refuse("This Objective is in an open review. Log progress as an update instead, "
               "so it can be approved and dated.", "R2", "goals_api.set_goal_progress",
               "Individual Goal", goal.name)
    val = flt(actual_progress)
    goal.actual_progress = val
    goal.progress_pct = min((val / flt(goal.target_value)) * 100, 100) if goal.target_value else 0
    goal.flags.ignore_validate = True
    goal.flags.ignore_validate_update_after_submit = True
    goal.flags.alvoraa_approval_write = True   # ALV-692: only a manager or HR gets here
    # The approver rule above is the gate (as in approve_goal_update): a manager may set progress on a
    # goal the person created, which Frappe's own write rule would refuse.
    goal.flags.ignore_permissions = True
    goal.save()
    frappe.db.commit()
    from alvoraa_goals.controllers.goal import _update_trajectory, _aggregate_cascade
    _update_trajectory(goal)
    goal.flags.ignore_validate = True
    goal.flags.ignore_validate_update_after_submit = True
    goal.save()
    frappe.db.commit()
    _aggregate_cascade(goal.goal_cascade)
    return {"actual_progress": goal.actual_progress, "progress_pct": goal.progress_pct}


@frappe.whitelist()
def get_appraisal_data():
    """Active appraisal cycle + the employee's appraisal record."""
    emp_id = _require_employee()
    cycle  = _get_active_cycle()
    if not cycle:
        return {"cycle": None, "appraisal": None}

    ap_list = frappe.get_all(
        "Appraisal",
        filters={"employee": emp_id, "appraisal_cycle": cycle["name"], "docstatus": ["!=", 2]},
        fields=["name"],
        limit=1,
    )
    if not ap_list:
        return {"cycle": cycle, "appraisal": None}

    ap = frappe.get_doc("Appraisal", ap_list[0]["name"])
    # Slice 010 group D: no item score here, ever (R14, decision 14): those are
    # KPI and Objective ratings, shown only inside the review. The totals follow
    # the overall rating's release rule for the employee (decision 3, PRIV-9).
    stage = frappe.db.get_value("Alvoraa Appraisal Extension", ap.name, "review_status") or "Not Started"
    released = stage in ("Employee Final Review", "HR Review", "Completed")

    def total(value):
        return flt(value) if released else None

    kras = [
        {
            "kra":             k.kra or "",
            "per_weightage":   flt(k.per_weightage),
            "goal_completion": flt(k.goal_completion),
        }
        for k in (ap.appraisal_kra or [])
    ]

    self_ratings = [
        {
            "criteria":      str(getattr(r, "criteria", getattr(r, "kra", ""))),
            "per_weightage": flt(getattr(r, "per_weightage", 0)),
            "rating":        flt(getattr(r, "rating", 0)),
        }
        for r in (ap.self_ratings or [])
    ]

    # Appraisals scored from KPIs use HRMS's manual path, which fills `goals`
    # rather than `appraisal_kra`. Return both so the portal can render whichever
    # this appraisal actually uses instead of showing an empty table.
    manual_goals = [
        {
            "kra":           g.kra or "",
            "per_weightage": flt(g.per_weightage),
        }
        for g in (ap.goals or [])
    ]

    return {
        "cycle": cycle,
        "appraisal": {
            "name":        ap.name,
            "docstatus":   ap.docstatus,
            "total_score": total(ap.total_score),
            "final_score": total(ap.final_score),
            "self_score":  flt(ap.self_score),
            "reflections": ap.reflections or "",
            "kras":        kras,
            "goals":       manual_goals,
            "rate_goals_manually": int(ap.rate_goals_manually or 0),
            "self_ratings": self_ratings,
        },
    }


@frappe.whitelist()
def save_self_assessment(appraisal_id, reflections):
    """Save employee self-reflection text to their appraisal."""
    emp_id = _require_employee()
    ap = frappe.get_doc("Appraisal", appraisal_id)
    if ap.employee != emp_id:
        frappe.throw("Not permitted.", frappe.PermissionError)
    if ap.docstatus == 1:
        frappe.throw("Appraisal is already submitted.")
    # ALV-610: the words lock once the self-review is sent, and open again on a send-back.
    stage = frappe.db.get_value("Alvoraa Appraisal Extension", ap.name, "review_status") or "Not Started"
    if stage not in SELF_REVIEW_DRAFT:
        frappe.throw("Your self-review has been sent to your manager, so you cannot change it now. If your manager sends it back to you, you can edit it again.")
    # The Employee role has no permission on HRMS Appraisal any more (slice 010
    # group D, decisions 22 and 26): reads and writes go through checked
    # endpoints like this one. The owner and draft checks above are the check,
    # and only this one text field is written.
    frappe.db.set_value("Appraisal", ap.name, "reflections", reflections)
    frappe.db.commit()
    return {"status": "ok", "message": "Self-assessment saved."}


@frappe.whitelist()
def get_team_goals():
    """Goals summary for all direct reports (managers only)."""
    emp_id = _require_employee()
    # ALV-748 (M-a): a manager who has left reads no team. _employee_id stays as it is, so the
    # leaver's own goals screens still open.
    if frappe.db.get_value("Employee", emp_id, "status") != "Active":
        frappe.throw("Your Employee record is no longer Active, so this is closed to you. "
                     "Ask HR if that is a mistake.", frappe.PermissionError)
    if not _is_manager(emp_id):
        frappe.throw("You have no direct reports.", frappe.PermissionError)

    reportees = frappe.get_all(
        "Employee",
        filters={"reports_to": emp_id, "status": "Active"},
        fields=["name", "employee_name", "designation", "image", "company"],
    )
    # Each report's goals for their company's current cycle (slice 035). A Q1
    # goal left "Active" after Q1 closed no longer counts in Q2. One goal query
    # for the whole team, one cycle lookup per company.
    # Every goal of this cycle, not only the ones still marked Active (slice
    # 035, takeover review). get_team_scorecard averages every non-cancelled
    # goal in the cycle; this list averaged Active ones only. So one manager
    # had two screens giving two different "average progress" figures for the
    # same person, and a report who had finished all their goals showed as
    # "0 goals, 0%" here and "100%" there.
    cycle_of = {e["name"]: None for e in reportees}
    if reportees:
        cycles = {c: current_cycle_name(c) for c in {e["company"] for e in reportees}}
        cycle_of = {e["name"]: cycles.get(e["company"]) for e in reportees}
    goals_by_emp = {}
    if reportees and _goals_installed():
        for g in in_cycle(frappe.get_all(
            "Individual Goal",
            filters={"employee": ["in", [e["name"] for e in reportees]],
                     "status": ["!=", "Cancelled"], "docstatus": ["!=", 2]},
            fields=["employee", "appraisal_cycle", "progress_pct", "trajectory",
                    "weightage", "status"],
        ), cycle_of):
            goals_by_emp.setdefault(g["employee"], []).append(g)

    result = []
    for emp in reportees:
        g_list = goals_by_emp.get(emp["name"], [])

        on_track = sum(1 for g in g_list if g.get("trajectory") == "On Track")
        at_risk  = sum(1 for g in g_list if g.get("trajectory") in ("At Risk", "Off Track"))
        avg_pct  = round(goal_average(g_list), 1)

        result.append({
            "employee_id":   emp["name"],
            "employee_name": emp["employee_name"],
            "designation":   emp.get("designation") or "",
            "avatar":        emp.get("image") or "",
            "total_goals":   len(g_list),
            "on_track":      on_track,
            "at_risk":       at_risk,
            "avg_progress":  avg_pct,
        })

    result.sort(key=lambda x: x["at_risk"], reverse=True)
    return result


# Check-ins live in goal_checkins.py. The old one-goal note and its history call were removed with the new form.

# ── Upward feedback ───────────────────────────────────────────────────────

@frappe.whitelist()
def submit_upward_feedback(about_employee, cycle, rating, comments=""):
    """Employee submits upward feedback about their manager."""
    emp_id = _require_employee()

    # Caller must report to the target employee (using effective manager so
    # employees without a reports_to still have HR as their effective manager)
    from alvoraa_goals.permissions import get_effective_manager
    my_manager = get_effective_manager(emp_id)
    if my_manager != about_employee:
        frappe.throw(
            "Upward feedback can only be submitted about your direct manager.",
            frappe.PermissionError,
        )

    rating = flt(rating)
    if rating < 0 or rating > 5:
        frappe.throw("Rating must be between 0 and 5.")

    if not frappe.db.exists("Appraisal Cycle", cycle):
        frappe.throw(f"Cycle '{cycle}' not found.")

    fb = frappe.new_doc("Upward Feedback")
    fb.from_employee = emp_id
    fb.about_employee = about_employee
    fb.appraisal_cycle = cycle
    fb.rating = rating
    fb.comments = comments
    fb.submitted_on = today()
    fb.insert(ignore_permissions=True)
    frappe.db.commit()
    return {"name": fb.name, "message": "Feedback submitted. Thank you."}


# `get_upward_feedback` used to live here. Deleted for 045 AC-35 / PRIV-6.
#
# It was whitelisted, read with `ignore_permissions=True`, and returned the
# individual comment strings with NO minimum group - so a manager whose cycle
# drew one response got that one person's words back, and in a small team the
# author is recoverable by elimination. PRIV-12 sets a minimum group of five
# for exactly this shape.
#
# It had no caller: portal.js calls `submit_upward_feedback` (the write) and
# nothing calls the read. The manager's own aggregate is served by
# `performance_api.get_upward_feedback_received`, which does apply a minimum.
#
# Do not reinstate a read here without a minimum group. `home_api._suppress`
# with `home_api.MIN_GROUP` is the mechanism this product already uses.

# ── Progress update log (Individual Goal) ────────────────────────────────

@frappe.whitelist()
def submit_goal_update(goal_id, new_value, note="", evidence_url=None):
    """Log a progress update on an Individual Goal — creates an approval-pending entry."""
    emp_id = _require_employee()
    goal   = frappe.get_doc("Individual Goal", goal_id)

    if goal.employee != emp_id and not (_is_hr() and _hr_may_act_for(goal.employee)):
        # HR may log an update for somebody else, but only inside the companies
        # they look after (SEC-26).
        frappe.throw("You can only update your own goals.", frappe.PermissionError)
    if goal.docstatus == 2:
        frappe.throw("Goal is cancelled.")
    _refuse_typed_progress_on_measured(goal, "goals_api.submit_goal_update")

    # Private, uploaded by the caller, and attached to this goal - or refused (SEC-4).
    from alvoraa_goals.controllers.evidence import claim_evidence_file
    evidence_url = claim_evidence_file(evidence_url, "Individual Goal", goal.name, "goals_api.submit_goal_update")
    ev_missing = 1 if not evidence_url else 0
    val = flt(new_value)

    row = goal.append("progress_updates", {
        "log_date":         today(),
        "value":            val,
        "note":             note,
        "logged_by":        frappe.session.user,
        "evidence_file":    evidence_url or None,
        "evidence_missing": ev_missing,
        "approval_status":  "Pending",
    })

    # The goal's live number moves when a manager approves this update, not now (ALV-692).
    goal.flags.ignore_validate                  = True
    goal.flags.ignore_validate_update_after_submit = True
    goal.save(ignore_permissions=True)
    frappe.db.commit()

    _notify_manager_of_goal_update(goal.name, goal.goal_name, goal.employee, row.name)

    return {
        "name":            goal.name,
        "row_name":        row.name,
        "actual_progress": goal.actual_progress,
        "progress_pct":    goal.progress_pct,
        "evidence_missing": ev_missing,
        "message":         "Progress update submitted — awaiting manager approval.",
    }


def _notify_manager_of_goal_update(goal_id, goal_name, employee_id, row_name):
    try:
        reports_to   = frappe.db.get_value("Employee", employee_id, "reports_to")
        if not reports_to:
            return
        manager_user = frappe.db.get_value("Employee", reports_to, "user_id")
        if not manager_user:
            return
        emp_name = frappe.db.get_value("Employee", employee_id, "employee_name") or employee_id
        notif = frappe.new_doc("Notification Log")
        notif.for_user      = manager_user
        notif.type          = "Alert"
        notif.document_type = "Individual Goal"
        notif.document_name = goal_id
        notif.subject       = f"{emp_name} posted an update on goal \"{goal_name}\""
        notif.email_content = (
            f"<p>{emp_name} submitted a progress update requiring your approval.</p>"
        )
        notif.insert(ignore_permissions=True)
        frappe.db.commit()
    except Exception:
        pass


@frappe.whitelist()
def approve_goal_update(goal_id, row_name, action, comment=""):
    """Manager approves or rejects a specific Goal Progress Update row."""
    _require_employee()
    if action not in ("Approved", "Rejected"):
        frappe.throw("action must be 'Approved' or 'Rejected'.")

    goal = frappe.get_doc("Individual Goal", goal_id)
    # Nobody approves their own update (SEC-9); only the manager or HR for the
    # person's company can (SEC-4). One rule, in alvoraa_goals (ALV-692).
    from alvoraa_goals.controllers.approval_lock import refuse_unless_approver
    refuse_unless_approver(goal.employee, "Individual Goal", goal.name, "goals_api.approve_goal_update")

    for row in (goal.progress_updates or []):
        if row.name == row_name:
            row.approval_status  = action
            row.approval_comment = comment
            row.approved_by      = frappe.session.user
            row.approved_on      = frappe.utils.now()
            break
    else:
        frappe.throw(f"Progress update row '{row_name}' not found on goal {goal_id}.")

    # The live number is the latest approved update (ALV-692). With none approved it stays as it is.
    approved = [r for r in (goal.progress_updates or []) if (r.approval_status or "") == "Approved"]
    from alvoraa_goals import kra_scoring

    if approved and not kra_scoring.is_measured(goal):   # slice 178: a measured objective's figure comes from its measures
        latest = max(approved, key=lambda r: (str(r.log_date or ""), str(r.approved_on or ""), str(r.creation or "")))
        goal.actual_progress = flt(latest.value)
        if flt(goal.target_value):
            goal.progress_pct = min(flt(goal.actual_progress / flt(goal.target_value) * 100, 2), 100)
    goal.flags.ignore_validate                  = True
    goal.flags.ignore_validate_update_after_submit = True
    goal.flags.alvoraa_approval_write = True   # ALV-692: the approve path is the one door
    goal.save(ignore_permissions=True)
    frappe.db.commit()
    return {"message": f"Update {action.lower()}."}


@frappe.whitelist()
def get_goal_update_log(goal_id):
    """Return the progress_updates for a goal, newest first."""
    emp_id = _require_employee()
    goal   = frappe.get_doc("Individual Goal", goal_id)

    goal_mgr = frappe.db.get_value("Employee", goal.employee, "reports_to")
    if not (goal.employee == emp_id or emp_id == goal_mgr
            or (_is_hr() and _hr_may_act_for(goal.employee))):
        frappe.throw("Not permitted.", frappe.PermissionError)

    # Whether THIS user may action these updates - the same rule
    # approve_goal_update enforces. Sent per response rather than worked out in
    # the browser, which has no idea who the goal owner reports to.
    #
    # Seeing the log and being able to action it are different things: the
    # employee sees their own updates and cannot approve them. Drawing the
    # buttons for everyone who can READ was the bug.
    # Never on your own goal, even for HR - approve_goal_update refuses it.
    # Matches approve_goal_update exactly, company scope included - a button
    # drawn here is a button the server will honour.
    from alvoraa_goals.controllers.approval_lock import approver_kind
    can_action = approver_kind(goal.employee) is not None

    rows = sorted(
        goal.progress_updates or [],
        key=lambda r: (str(r.log_date or ""), str(r.creation or "")),
        reverse=True,
    )
    result = []
    for r in rows:
        by_name  = frappe.db.get_value("User", r.logged_by,  "full_name") or r.logged_by or ""
        apr_name = frappe.db.get_value("User", r.approved_by, "full_name") or r.approved_by or "" if r.approved_by else ""
        result.append({
            "name":             r.name,
            "log_date":         str(r.log_date)   if r.log_date   else "",
            # When it was typed, beside the day it is for (security review m2).
            "logged_on":        str(r.creation)   if r.creation   else "",
            "value":            flt(r.value),
            "note":             r.note             or "",
            "logged_by":        r.logged_by        or "",
            "logged_by_name":   by_name,
            "evidence_file":    r.evidence_file    or "",
            "evidence_missing": int(r.evidence_missing or 0),
            "approval_status":  r.approval_status  or "Pending",
            "approval_comment": r.approval_comment or "",
            "approved_by":      r.approved_by      or "",
            "approved_by_name": apr_name,
            "approved_on":      str(r.approved_on) if r.approved_on else "",
            "can_action":       can_action,
        })
    return result


def _pending_approvals_scope_query(emp_id, is_hr):
    """Employees whose KPI/goal updates this caller may approve, as a SUBQUERY.

    **The definition lives here, and it lives as a query** (044 R4). It used to
    live as a list: every permitted employee id read into Python and shipped
    back to the database by each reader as an `IN (...)` of - measured - 981
    parameters. That was one statement, so the query count stayed flat and
    nothing looked wrong; but the statement's cost grew with the company, and
    it was the widest slope in the whole 044 measurement (the System Manager's
    bell went x5.1 between 20 people and 981). There was no cap on it either,
    so the list was as long as the tenant was large.

    As a subquery the scope never leaves the database. The reader writes
    `employee IN (SELECT name FROM tabEmployee WHERE ...)`, MariaDB uses the
    index on `company` or `reports_to`, and the statement is the same size for
    twenty people as for fifty thousand.

    The rule itself is unchanged:

    - HR: everyone in the companies you look after, plus your own direct
      reports wherever they sit (security review m8), never yourself.
    - Anyone else: your own active direct reports.

    One difference, deliberate and safe: `name != emp_id` now applies to the
    direct-reports half as well as the company half. Nobody reports to
    themselves, so it removes nobody it did not already remove - and it is the
    plainest way to say "your own updates are not yours to approve" once
    instead of twice. `test_the_subquery_scope_matches_the_list_scope_exactly`
    proves the two agree on the 981-person fixture rather than asserting it.
    """
    if not emp_id:
        # Fail closed. `name IN ()` matches nothing in every Frappe query
        # builder, and it is never an empty condition (SEC-4).
        return frappe.qb.get_query("Employee", fields=["name"],
                                   filters=[["name", "in", []]])
    if is_hr:
        return frappe.qb.get_query(
            "Employee", fields=["name"],
            filters={"status": "Active", "name": ["!=", emp_id]},
            or_filters={"company": ["in", _permitted_companies() or [""]],
                        "reports_to": emp_id},
        )
    return frappe.qb.get_query(
        "Employee", fields=["name"],
        filters={"reports_to": emp_id, "status": "Active"},
    )


def _pending_approvals_scope(emp_id, is_hr):
    """The same employees, as a list of names.

    One definition, two shapes - the pattern `permitted_employee_filters()` and
    `permitted_employees()` already use. This runs the subquery above rather
    than repeating its rule, so the two can never disagree about who a manager
    or an HR person may approve for.

    **Prefer the subquery.** This shape is still here for
    `get_pending_approvals`, which walks one employee at a time. Every reader
    that only needs the scope inside a `WHERE` should take the query.
    """
    return [row[0] for row in _pending_approvals_scope_query(emp_id, is_hr).run()]


@frappe.whitelist()
def get_pending_approvals():
    """Return all pending-approval updates across the manager's direct reports."""
    emp_id = _require_employee()
    is_mgr = _is_manager(emp_id)
    is_hr  = _is_hr()

    if not is_mgr and not is_hr:
        return {"kpi_updates": [], "goal_updates": [], "total": 0}

    all_employees = _pending_approvals_scope(emp_id, is_hr)

    kpi_updates  = []
    goal_updates = []

    for emp in all_employees:
        emp_name = frappe.db.get_value("Employee", emp, "employee_name") or emp

        # KPI progress-log rows pending approval
        for kpi in frappe.get_all(
            "KPI",
            filters={"employee": emp, "status": ["!=", "Cancelled"]},
            fields=["name", "kpi_name"],
        ):
            doc = frappe.get_doc("KPI", kpi["name"])
            for row in (doc.progress_log or []):
                if (row.approval_status or "Pending") == "Pending":
                    by_name = frappe.db.get_value("User", row.logged_by, "full_name") or row.logged_by or ""
                    kpi_updates.append({
                        "kpi":              kpi["name"],
                        "kpi_name":         kpi["kpi_name"],
                        "row_name":         row.name,
                        "employee":         emp,
                        "employee_name":    emp_name,
                        "log_date":         str(row.log_date)  if row.log_date else "",
                        "logged_on":        str(row.creation)  if row.creation else "",
                        "value":            flt(row.value),
                        "note":             row.note           or "",
                        "logged_by_name":   by_name,
                        "evidence_file":    row.evidence_file  or "",
                        "evidence_missing": int(row.evidence_missing or 0),
                    })

        # Goal progress-update rows pending approval
        for goal in frappe.get_all(
            "Individual Goal",
            filters={"employee": emp, "status": ["!=", "Cancelled"], "docstatus": ["!=", 2]},
            fields=["name", "goal_name"],
        ):
            gdoc = frappe.get_doc("Individual Goal", goal["name"])
            for row in (gdoc.progress_updates or []):
                if (row.approval_status or "Pending") == "Pending":
                    by_name = frappe.db.get_value("User", row.logged_by, "full_name") or row.logged_by or ""
                    goal_updates.append({
                        "goal":             goal["name"],
                        "goal_name":        goal["goal_name"],
                        "row_name":         row.name,
                        "employee":         emp,
                        "employee_name":    emp_name,
                        "log_date":         str(row.log_date)  if row.log_date else "",
                        "logged_on":        str(row.creation)  if row.creation else "",
                        "value":            flt(row.value),
                        "note":             row.note           or "",
                        "logged_by_name":   by_name,
                        "evidence_file":    row.evidence_file  or "",
                        "evidence_missing": int(row.evidence_missing or 0),
                    })

    return {
        "kpi_updates":  kpi_updates,
        "goal_updates": goal_updates,
        "total":        len(kpi_updates) + len(goal_updates),
    }


@frappe.whitelist()
def get_pending_approvals_count():
    """Cheap total for the bell badge — same scope as get_pending_approvals, without its
    per-employee frappe.get_doc loop (706 queries for a manager, ~15,000 projected for a
    403-employee HR tenant; P1 in the Wave 0 assessment). Two joined counts instead."""
    from frappe.query_builder.functions import Count

    emp_id = _require_employee()
    is_mgr = _is_manager(emp_id)
    is_hr  = _is_hr()

    if not is_mgr and not is_hr:
        return {"total": 0}

    # The scope as a subquery, never as a list of ids (044 R4).
    scope = _pending_approvals_scope_query(emp_id, is_hr)

    def _pending(field):
        return (field == "Pending") | (field == "") | field.isnull()

    KPI    = frappe.qb.DocType("KPI")
    KPILog = frappe.qb.DocType("KPI Progress Log")
    kpi_total = (
        frappe.qb.from_(KPILog)
        .join(KPI).on(KPILog.parent == KPI.name)
        .where(KPI.employee.isin(scope) & (KPI.status != "Cancelled"))
        .where(_pending(KPILog.approval_status))
        .select(Count("*"))
    ).run()[0][0]

    Goal    = frappe.qb.DocType("Individual Goal")
    GoalUpd = frappe.qb.DocType("Goal Progress Update")
    goal_total = (
        frappe.qb.from_(GoalUpd)
        .join(Goal).on(GoalUpd.parent == Goal.name)
        .where(Goal.employee.isin(scope) & (Goal.status != "Cancelled") & (Goal.docstatus != 2))
        .where(_pending(GoalUpd.approval_status))
        .select(Count("*"))
    ).run()[0][0]

    return {"total": int(kpi_total) + int(goal_total)}
