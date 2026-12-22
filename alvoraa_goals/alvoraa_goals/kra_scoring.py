"""KRA-anchored scoring (slice 178, ALV-669).

One place holds the rules of how a goal score is made (spec section 3, R1 to R14).
Everything that shows or stores a score calls `compute`, so the Goals page, the
review and the stored number cannot disagree (PRIV-3).

This part of the module holds:

  compute()             the pure maths. No database, no clock. Takes plain dicts.
  is_by_kra()           does this cycle score by Key Result Area (exact match)
  new_cycles_on()       the per-site switch Surbhi flips (OPS-23)
  stamp_new_cycle()     the one helper that decides a new cycle's mark (AC-16)
  guard_scoring_mark()  the cycle's mark can never change, nor be forged (AC-15, AC-17)

Part 2 adds the live adapter (`live_inputs`, `live_figures`), `is_measured`, the one
writer of a measured objective's stored figure (`recalculate_objective`), its KPI
hooks, and `refuse_weights`.

Logs and errors from here carry document names only. Never a figure (PRIV-2).
"""

import frappe
from frappe import _
from frappe.utils import cstr, flt, getdate, now_datetime

from alvoraa_goals.controllers.kpi import MAX_RATING

FIELD = "alvoraa_scoring_model"
ITEM_WEIGHTS = "Item weights"
BY_KRA = "By KRA"

# Set on the Appraisal Cycle document in memory by stamp_new_cycle() only. A Desk or
# REST save cannot set a document flag, so it cannot make a By KRA cycle.
CREATION_FLAG = "alvoraa_scoring_mark_from_server"

# The site switch. Unset, or anything but 1, means off. Not in ALLOWED_ORG_SETTINGS, so
# nobody in the app can flip it; only whoever edits site_config.json.
SWITCH_KEY = "kra_scoring_new_cycles"

CAP = 100


def _round(value):
    """Half-up to 2 decimals (R9), whatever rounding method the site is set to."""
    return flt(value, 2, rounding_method="Commercial Rounding")


# ── The pure maths ──────────────────────────────────────────────────────────

def compute(template, objectives):
    """The goal score, as the written sum (R2 to R9, R11, R13).

    template    [{"kra": id, "weightage": number}, ...]  the role's areas, in order.
    objectives  [{
                    "name": str,
                    "kra": id or None,
                    "goal_type": "Business" | "Development" | ...,
                    "cancelled": bool,
                    "measures": [{"pct": uncapped %, "has_reading": bool, "waiting": bool}],
                    "fallback_pct": % from the objective's own approved evidence and updates
                                    (R5), used only when it has no measures,
                    "waiting": bool  a reading waits below an objective that has no measures,
                }, ...]

    Returns {
        "areas": [{kra, weightage, pct, adds, objectives: [name, ...], state}],
        "objectives": {name: {pct, state, counts, why, measures_total, measures_updated}},
        "total_pct", "total_rating", "state"
    }

    `state` is "ok", or "waiting" when a reading waits below that level (R13). A waiting
    level has no `pct`, `adds`, `total_pct` or `total_rating` key at all: nothing leaks
    through a hidden level (AC-23).
    The review adapter passes `waiting` False everywhere, so the review never hides a
    figure; a missing reading just counts 0 (R13).

    Rounding (R9): objective %, area % and each "adds" are rounded half-up to 2
    decimals, then summed, so the written sum always adds up on paper.
    """
    on_role = {row["kra"] for row in template}

    scored = {}  # kra -> [objective names that count]
    detail = {}
    for obj in objectives:
        info = _objective(obj)
        why = _why_it_counts_nowhere(obj, on_role)
        info["counts"] = why is None
        info["why"] = why
        detail[obj["name"]] = info
        if why is None:
            scored.setdefault(obj["kra"], []).append(obj["name"])

    areas = []
    total = 0
    any_waiting = False
    for row in template:
        names = scored.get(row["kra"], [])
        weight = flt(row["weightage"])
        waiting = any(detail[n]["state"] == "waiting" for n in names)
        if waiting:
            any_waiting = True
            areas.append({
                "kra": row["kra"], "weightage": weight, "objectives": names, "state": "waiting",
            })
            continue
        # R11: an area with no live objective counts 0.
        pct = _round(sum(detail[n]["pct"] for n in names) / len(names)) if names else 0
        adds = _round(weight * pct / 100)
        total += adds
        areas.append({
            "kra": row["kra"], "weightage": weight, "pct": pct, "adds": adds,
            "objectives": names, "state": "ok" if names else "no_objectives",
        })

    if any_waiting:
        return {"areas": areas, "objectives": detail, "state": "waiting"}

    total = _round(total)
    return {
        "areas": areas, "objectives": detail, "total_pct": total,
        "total_rating": min(MAX_RATING, total / 100 * MAX_RATING), "state": "ok",
    }


def _objective(obj):
    """R4, R5, R6: the % of one objective, and whether it is waiting."""
    measures = obj.get("measures") or []
    if measures:
        # R6: measures win. The evidence stays listed as proof but never moves the %.
        waiting = any(m.get("waiting") for m in measures)
        out = {
            "measures_total": len(measures),
            "measures_updated": sum(1 for m in measures if m.get("has_reading")),
        }
        if waiting:
            return dict(out, state="waiting")
        capped = [_round(min(CAP, max(0, flt(m.get("pct"))))) for m in measures]
        return dict(out, state="ok", pct=_round(sum(capped) / len(capped)))

    out = {"measures_total": 0, "measures_updated": 0}
    if obj.get("waiting"):
        return dict(out, state="waiting")
    return dict(out, state="ok", pct=_round(min(CAP, max(0, flt(obj.get("fallback_pct"))))))


def _why_it_counts_nowhere(obj, on_role):
    """None when the objective counts in its area's average, else the plain reason (R7)."""
    if obj.get("cancelled"):
        return "cancelled"
    if obj.get("goal_type") != "Business":
        return "development"
    if not obj.get("kra"):
        return "no_area"
    if obj["kra"] not in on_role:
        return "not_on_role"
    return None


# ── The cycle's mark ────────────────────────────────────────────────────────

def is_by_kra(cycle):
    """True only when the cycle's stored mark is exactly `By KRA`.

    Anything else is the old model: item weights. The migrate fills the column on
    cycles that existed before this release, and a test fails if one reads blank
    (OPS-26); this function is deliberately strict anyway.
    """
    if not cycle:
        return False
    return frappe.db.get_value("Appraisal Cycle", cycle, FIELD) == BY_KRA


def new_cycles_on():
    """The per-site switch. Off unless the site config says exactly 1 (OPS-23)."""
    return cstr(frappe.conf.get(SWITCH_KEY)) == "1"


def stamp_new_cycle(cycle_doc):
    """Decide a new cycle's mark, in one place (AC-16). Call before the first save.

    Sets the server flag the guard asks for, so only a cycle made by our own code
    can be By KRA.
    """
    cycle_doc.set(FIELD, BY_KRA if new_cycles_on() else ITEM_WEIGHTS)
    cycle_doc.flags[CREATION_FLAG] = True


def guard_scoring_mark(doc, method=None):
    """Appraisal Cycle `validate`. The mark is fixed for the life of the cycle.

    Refuses, for every role including Administrator and System Manager:
      - a save that changes the mark (AC-15);
      - a new cycle marked By KRA that our own code did not make (AC-17).
    """
    new = doc.get(FIELD) or ITEM_WEIGHTS
    if doc.is_new():
        if new == BY_KRA and not doc.flags.get(CREATION_FLAG):
            frappe.throw(
                _("A cycle cannot be marked 'By KRA' from here. Create it from the HR performance page, "
                  "once the site has been switched on for this model."),
                title=_("Scoring model not allowed"),
            )
        return

    old = frappe.db.get_value("Appraisal Cycle", doc.name, FIELD) or ITEM_WEIGHTS
    if new != old:
        frappe.throw(
            _("How a cycle is scored is fixed when the cycle is created, so it cannot be changed now. "
              "Create a new cycle if you want the other model."),
            title=_("Scoring model cannot change"),
        )


# ── Measures (R3) ───────────────────────────────────────────────────────────

def is_measured(goal):
    """True when this objective's figure comes from its measures: its cycle is By KRA
    and it has at least one measure that is not Cancelled (R3, R6).

    `goal` is an Individual Goal document or any object with name, employee and
    appraisal_cycle. A measure logged by someone else against the objective is not one
    of its measures (R3).
    """
    if not goal.get("name") or not goal.get("appraisal_cycle") or not is_by_kra(goal.get("appraisal_cycle")):
        return False
    return bool(frappe.db.exists("KPI", {
        "individual_goal": goal.get("name"), "employee": goal.get("employee"),
        "status": ["!=", "Cancelled"],
    }))


# ── The live adapter: facts as they stand now (Goals page, generation, card) ─

def template_rows(employee):
    """The role's areas, in order: [{"kra", "weightage"}]. Two reads."""
    from hrms.alvoraa_hr_core.role import template_for_employee

    template = template_for_employee(employee)
    if not template:
        return []
    rows = frappe.get_all(
        "Appraisal Template Goal",
        filters={"parent": template, "parenttype": "Appraisal Template"},
        fields=["key_result_area", "per_weightage"], order_by="idx asc",
    )
    return [{"kra": r.key_result_area, "weightage": flt(r.per_weightage)} for r in rows if r.key_result_area]


def live_inputs(employee, cycle, goal_names=None, hide_waiting=True):
    """The objectives of one person in one cycle, shaped for `compute` (R1 to R7, R13).

    Reads are grouped: one for goals, one for measures, three for readings and three for
    waiting rows, whatever the number of objectives. `goal_names` narrows to some
    objectives (the writer). `hide_waiting` False makes `compute` count approved
    readings only, which is what the stored figure holds.
    """
    return shape_live(load_live(employee, cycle, goal_names), hide_waiting=hide_waiting)


def load_live(employee, cycle, goal_names=None):
    """The reads behind `live_inputs`, kept so a caller can shape the same facts more than once (the card)."""
    from alvoraa_goals import review_items

    window = frappe.db.get_value("Appraisal Cycle", cycle, ["start_date", "end_date"], as_dict=True) or {}
    start = getdate(window.get("start_date")) if window.get("start_date") else None
    end = getdate(window.get("end_date")) if window.get("end_date") else None
    filters = {"employee": employee, "appraisal_cycle": cycle, "docstatus": ["!=", 2]}
    if goal_names:
        filters["name"] = ["in", list(goal_names)]
    else:
        # ALV-748 (M1): a future-plan objective is next period's, and the review copy skips it too. Not when the
        # caller names the objective (recalculate_objective), which indexes the result by that name.
        filters["is_future_plan"] = ["!=", 1]
    goals = frappe.get_all(
        "Individual Goal", filters=filters,
        fields=["name", "goal_type", "kra", "status", "target_value", "progress_mode", "start_date", "end_date"],
    )
    names = [g.name for g in goals]
    kpis = frappe.get_all(
        "KPI",
        filters={"individual_goal": ["in", names or [""]], "employee": employee, "status": ["!=", "Cancelled"]},
        fields=["name", "individual_goal", "kpi_name", "target_value", "direction", "progress_mode", "period_start", "period_end"],
    ) if names else []

    goal_rows = [frappe._dict(source_doctype="Individual Goal", source_name=g.name, progress_mode=g.progress_mode,
                              target_value=g.target_value, direction="", period_start=g.start_date,
                              period_end=g.end_date) for g in goals]
    kpi_rows = {k.name: frappe._dict(source_doctype="KPI", source_name=k.name, progress_mode=k.progress_mode,
                                     target_value=k.target_value, direction=k.direction,
                                     period_start=k.period_start, period_end=k.period_end) for k in kpis}
    readings, evidence, updates = review_items._load_facts(goal_rows + list(kpi_rows.values()), start, end)

    measured = {k.individual_goal for k in kpis}
    pending_kpis, pending_goals = set(), set()
    if kpis:
        pending_kpis = set(frappe.get_all(
            "KPI Progress Log", pluck="parent",
            filters={"parenttype": "KPI", "parent": ["in", [k.name for k in kpis]], "approval_status": "Pending"}))
    loose = [n for n in names if n not in measured]
    if loose:
        for table, field in (("Goal Progress Update", "approval_status"), ("Goal Evidence", "validation_status")):
            pending_goals |= set(frappe.get_all(
                table, pluck="parent",
                filters={"parenttype": "Individual Goal", "parent": ["in", loose], field: "Pending"}))
    return frappe._dict(start=start, end=end, goals=goals, goal_rows=goal_rows, kpis=kpis, kpi_rows=kpi_rows,
                        readings=readings, evidence=evidence, updates=updates, measured=measured,
                        pending_kpis=pending_kpis, pending_goals=pending_goals)


def shape_live(ctx, hide_waiting=True, also_count=None):
    """Shape loaded facts for `compute`. `also_count` is one pending reading (a dict with parent, value,
    log_date, approved_on, creation) counted as if approved: what the approval card shows as "after"."""
    from alvoraa_goals import review_items

    readings = ctx.readings
    if also_count:
        readings = {k: list(v) for k, v in readings.items()}
        if ctx.start and ctx.end and ctx.start <= getdate(also_count["log_date"]) <= ctx.end:
            # Counted as if approved now, so on the same log_date it is the latest reading (review_items._reading_order).
            readings.setdefault(also_count["parent"], []).append(frappe._dict(also_count, approved_on=now_datetime()))
    by_goal = {}
    for k in ctx.kpis:
        numbers = review_items._numbers_for(ctx.kpi_rows[k.name], ctx.start, ctx.end, readings, ctx.evidence, ctx.updates)
        by_goal.setdefault(k.individual_goal, []).append({
            "name": k.name, "pct": numbers["attainment_pct"], "has_reading": numbers["facts_count"] > 0,
            "waiting": hide_waiting and k.name in ctx.pending_kpis,
            "title": k.kpi_name, "actual": numbers["actual_value"], "target": flt(ctx.kpi_rows[k.name].target_value),
        })
    out = []
    for g, row in zip(ctx.goals, ctx.goal_rows):
        fallback = 0
        if g.name not in ctx.measured:
            fallback = review_items._numbers_for(row, ctx.start, ctx.end, readings, ctx.evidence, ctx.updates)["attainment_pct"]
        out.append({
            "name": g.name, "kra": g.kra, "goal_type": g.goal_type, "cancelled": g.status == "Cancelled",
            "measures": by_goal.get(g.name, []), "fallback_pct": fallback,
            "waiting": hide_waiting and g.name in ctx.pending_goals,
        })
    return out


def live_figures(employee, cycle):
    """compute() on the person's facts now. The Goals page and generation read this."""
    return compute(template_rows(employee), live_inputs(employee, cycle))


def attach_figures(goals):
    """Put `scored_by_kra`, `figure` and `area` on each goal row, reading once per person and cycle.

    No overall score and no "adds" figure ever leaves here (PRIV-1, AC-92).
    """
    figures = {}
    for emp, cycle in {(g["employee"], g["appraisal_cycle"]) for g in goals if g.get("appraisal_cycle")}:
        if is_by_kra(cycle):
            figures[(emp, cycle)] = live_figures(emp, cycle)
    managers = {}
    if figures:
        reports_to = dict(frappe.get_all("Employee", filters={"name": ["in", sorted({e for e, _ in figures})]},
                                         fields=["name", "reports_to"], as_list=True))
        names = dict(frappe.get_all("Employee", filters={"name": ["in", sorted({r for r in reports_to.values() if r}) or [""]]},
                                    fields=["name", "employee_name"], as_list=True))
        managers = {e: names.get(r) or "" for e, r in reports_to.items()}
    for g in goals:
        fig = figures.get((g["employee"], g.get("appraisal_cycle")))
        g["scored_by_kra"] = int(fig is not None)
        if fig:
            g["figure"] = dict(public_objective(fig["objectives"].get(g["name"], {})), manager_name=managers.get(g["employee"], ""))
            area = next((a for a in fig["areas"] if g["name"] in a["objectives"]), None)
            g["area"] = public_area(area) if area else None
    ids = {g["area"]["kra"] for g in goals if g.get("area")}
    if ids:
        titles = {k.name: k.title for k in frappe.get_all("KRA", filters={"name": ["in", sorted(ids)]}, fields=["name", "title"])}
        for g in goals:
            if g.get("area"):
                g["area"]["title"] = titles.get(g["area"]["kra"]) or g["area"]["kra"]


def area_page(employee, cycle):
    """Everything the employee's Goals page draws for one cycle, in a fixed number of reads (AC-1 to AC-12).

    Areas with their figure, the objectives under each (or under none), and each objective's measures with what
    was approved, what waits and what was rejected. Own figures only: no overall score, no "adds" (PRIV-1).
    """
    from alvoraa_goals import review_items

    template = template_rows(employee)
    ctx = load_live(employee, cycle)
    figures = compute(template, shape_live(ctx))
    titles = {k.name: k.title for k in frappe.get_all(
        "KRA", filters={"name": ["in", [r["kra"] for r in template] or [""]]}, fields=["name", "title"])}
    goal_info = {g.name: g for g in frappe.get_all(
        "Individual Goal", filters={"name": ["in", [g.name for g in ctx.goals] or [""]]}, fields=["name", "goal_name", "kra"])}
    kpi_names = [k.name for k in ctx.kpis]
    kpi_info = {k.name: k for k in frappe.get_all(
        "KPI", filters={"name": ["in", kpi_names or [""]]}, fields=["name", "kpi_name", "unit", "target_value"])}
    logs = frappe.get_all(
        "KPI Progress Log", filters={"parenttype": "KPI", "parent": ["in", kpi_names or [""]]},
        fields=["parent", "value", "approval_status", "approved_by", "approved_on"], order_by="approved_on desc, creation desc")
    waiting, rejected, approved_by = {}, set(), {}
    for l in logs:
        if l.approval_status == "Pending":
            waiting[l.parent] = waiting.get(l.parent, 0) + flt(l.value)
        elif l.approval_status == "Rejected":
            rejected.add(l.parent)
        elif l.approval_status == "Approved" and l.parent not in approved_by:
            approved_by[l.parent] = l
    users = {u.name: u.full_name for u in frappe.get_all(
        "User", filters={"name": ["in", sorted({l.approved_by for l in approved_by.values() if l.approved_by}) or [""]]},
        fields=["name", "full_name"])}
    manager = None
    reports_to = frappe.db.get_value("Employee", employee, "reports_to")
    if reports_to:
        manager = frappe.db.get_value("Employee", reports_to, "employee_name")

    measures = {}
    for k in ctx.kpis:
        n = review_items._numbers_for(ctx.kpi_rows[k.name], ctx.start, ctx.end, ctx.readings, ctx.evidence, ctx.updates)
        info = kpi_info.get(k.name)
        ap = approved_by.get(k.name)
        measures.setdefault(k.individual_goal, []).append({
            "name": k.name, "title": info.kpi_name if info else k.name, "unit": (info.unit if info else "") or "",
            "target": flt(info.target_value) if info else 0, "actual": n["actual_value"], "pct": n["attainment_pct"],
            "has_reading": n["facts_count"] > 0, "waiting": k.name in waiting, "waiting_value": waiting.get(k.name, 0),
            "rejected": k.name in rejected and k.name not in waiting and n["facts_count"] == 0,
            "approved_by": users.get(ap.approved_by) or "" if ap else "",
            "approved_on": str(getdate(ap.approved_on)) if ap and ap.approved_on else "",
        })
    objectives = []
    for g in ctx.goals:
        d = figures["objectives"][g.name]
        objectives.append(dict(public_objective(d), name=g.name, goal_name=goal_info[g.name].goal_name,
                               kra=g.kra or None, measures=measures.get(g.name, [])))
    return {
        "by_kra": 1, "manager_name": manager or "",
        "areas": [dict(public_area(a), title=titles.get(a["kra"]) or a["kra"], objectives=list(a["objectives"]))
                  for a in figures["areas"]],
        "objectives": objectives,
    }


# ── The one writer of a measured objective's stored figure (R14) ────────────

def recalculate_objective(goal_name):
    """Store the objective's figure (approved readings only) and write one history line.

    Called by the KPI hooks and by `hr_cancel_kpi`. Runs inside someone else's save:
    never commits. The figure is saved through the document, with slice 179's flag, so
    179's guard sees a server write and the Version row is kept.
    """
    from alvoraa_goals.controllers import approval_lock
    from alvoraa_goals.controllers.goal import _append_audit_log, _update_trajectory

    # Two approvals of one objective at once queue here instead of one failing on a stale save.
    frappe.db.sql("select name from `tabIndividual Goal` where name = %s for update", goal_name)
    goal = frappe.get_doc("Individual Goal", goal_name)
    if not is_measured(goal):
        return
    objectives = live_inputs(goal.employee, goal.appraisal_cycle, [goal.name], hide_waiting=False)
    info = compute([], objectives)["objectives"][goal.name]
    old, old_trajectory = flt(goal.progress_pct), goal.trajectory
    goal.progress_pct = info["pct"]
    _update_trajectory(goal)
    if flt(old, 2) == flt(info["pct"], 2) and old_trajectory == goal.trajectory:
        return   # a reading that is only waiting changes nothing: no save, no history line
    goal.flags.ignore_validate = True
    goal.flags.ignore_validate_update_after_submit = True
    goal.flags.ignore_permissions = True
    goal.flags[approval_lock.APPROVAL_WRITE_FLAG] = True
    goal.save()
    _append_audit_log(
        goal.name, "Progress Updated", old, info["pct"], frappe.session.user,
        "Recalculated from {0} measures.".format(info["measures_total"]), commit=False,
    )


def on_kpi_change(doc, method=None):
    """KPI on_update and after_delete: the objective's stored figure follows its measures.

    Only for an objective in a By KRA cycle. A failure is logged with document names only
    and never stops the live save: the Goals page reads facts fresh, so a missed write
    shows no wrong figure.
    """
    goals = {doc.get("individual_goal")}
    before = doc.get_doc_before_save() if hasattr(doc, "get_doc_before_save") else None
    if before:
        goals.add(before.get("individual_goal"))
    for goal in sorted(g for g in goals if g):
        savepoint = f"kra_recalc_{frappe.generate_hash(length=8)}"
        frappe.db.savepoint(savepoint)
        try:
            recalculate_objective(goal)
        except Exception:
            frappe.db.rollback(save_point=savepoint)
            frappe.log_error(title="KRA figure not recalculated", message=f"{doc.doctype} {doc.name} {goal}")


# ── Weights (AC-35) ─────────────────────────────────────────────────────────

def refuse_weights(doc):
    """Called by validate_kpi and validate_individual_goal: a new KPI or goal in a By KRA cycle
    carries no weight. The Key Result Area % on the role is the only weight."""
    if flt(doc.get("weightage")) and doc.get("appraisal_cycle") and is_by_kra(doc.get("appraisal_cycle")):
        if doc.is_new() or doc.has_value_changed("weightage"):
            frappe.throw(_("Weights are not used in this cycle. The Key Result Area % on the role is the only weight."))


# ── The definition lock: no score moves without an approval (SEC-5, Q-A, Q-N1) ──
#
# Once a reading under an objective is approved, only the person's line manager or HR in scope may move the
# things the score stands on: the objective's area, cycle or owner; a measure's target, direction, mode, base,
# objective, owner or cycle; cancelling or deleting either. By KRA cycles only: old cycles are unchanged.
# Administrator is not held (bench repairs); every other role is, as the person's own login included.

LOCKED = {
    "Individual Goal": ("kra", "appraisal_cycle", "employee", "start_date", "end_date", "progress_mode", "target_value",
                        "goal_type", "is_future_plan"),
    "KPI": ("individual_goal", "target_value", "direction", "progress_mode", "baseline_value", "employee",
            "appraisal_cycle", "period_start", "period_end"),
}


def has_approved_reading(doctype, name):
    """Is any reading under this record approved? For an objective: any reading under its measures."""
    if doctype == "KPI":
        return bool(frappe.db.exists("KPI Progress Log", {"parenttype": "KPI", "parent": name,
                                                          "approval_status": "Approved"}))
    # An objective is scored from its measures' readings, or, with no measures, from its own approved
    # progress updates and evidence (review_items._load_facts), so all three count as approved.
    if frappe.db.exists("Goal Progress Update", {"parenttype": "Individual Goal", "parent": name,
                                                 "approval_status": "Approved"}):
        return True
    if frappe.db.exists("Goal Evidence", {"parenttype": "Individual Goal", "parent": name,
                                          "validation_status": "Approved"}):
        return True
    measures = frappe.get_all("KPI", filters={"individual_goal": name}, pluck="name")
    return bool(measures) and bool(frappe.db.exists("KPI Progress Log", {
        "parenttype": "KPI", "parent": ["in", measures], "approval_status": "Approved"}))


def has_any_reading(kpi):
    return bool(frappe.db.exists("KPI Progress Log", {"parenttype": "KPI", "parent": kpi}))


def may_change_after_approval(employee):
    """The person's line manager (any depth, Active) or HR in scope. Never the person themselves."""
    from alvoraa_goals.controllers.approval_lock import approver_kind
    from alvoraa_goals.permissions import descendants
    from hrms.alvoraa_hr_core.access import is_own_record

    user = frappe.session.user
    if user == "Administrator":
        return True
    if is_own_record(employee, user):
        return False
    if approver_kind(employee, user):
        return True
    me = frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "name")
    return bool(me) and employee in descendants(me)


def _refuse_locked(doc, what, endpoint):
    from hrms.alvoraa_hr_core.access import refuse

    refuse(what, "178-SEC-5", endpoint, doc.doctype, doc.name)


def review_started(employee, cycle):
    """ALV-719 R5-2: has HR generated this person's Appraisal for the cycle (and not cancelled it)?

    From that day the person cannot move their own objectives or measures in a By KRA cycle, even with no
    reading approved yet: cancelling a weak objective after the review exists would raise their own score.
    """
    return bool(employee and cycle and frappe.db.exists(
        "Appraisal", {"employee": employee, "appraisal_cycle": cycle, "docstatus": ["!=", 2]}))


def _reading_lock(doc, cancelling):
    """The slice 178 rule: a reading that counts (any reading, to cancel a measure)."""
    if cancelling and doc.doctype == "KPI":
        return has_any_reading(doc.name)
    return has_approved_reading(doc.doctype, doc.name)


def _by_kra_cycles(doctype, cycle, individual_goal=None):
    """The By KRA cycles this item's figure counts in: its own, and for a measure also its objective's.

    The score reads a measure through its objective whatever cycle the measure itself is filed under, so the
    lock must look at both (slice 190, architect F1).
    """
    cycles = {cycle}
    if doctype == "KPI" and individual_goal:
        cycles.add(frappe.db.get_value("Individual Goal", individual_goal, "appraisal_cycle"))
    return [c for c in sorted(cycles - {None, ""}) if is_by_kra(c)]


def _after_approval(doc, cycle, cancelling=False, employee=None, individual_goal=None):
    """Is the lock on for this record: By KRA cycle, and the review has started or a reading counts.

    `employee` is the saved owner. Pass it when the caller holds the edited copy, so changing the owner
    on the save cannot slip out of the lock. `individual_goal` is the measure's objective (saved or new).
    """
    cycles = _by_kra_cycles(doc.doctype, cycle, individual_goal)
    if not cycles:
        return False
    owner = employee or doc.get("employee")
    return any(review_started(owner, c) for c in cycles) or _reading_lock(doc, cancelling)


def refuse_changes_after_approval(doc, method=None):
    """before_validate (and before_update_after_submit) on Individual Goal and KPI."""
    from alvoraa_goals import review_items
    from alvoraa_goals.controllers.approval_lock import APPROVAL_WRITE_FLAG

    if doc.is_new() or doc.flags.get(APPROVAL_WRITE_FLAG) or doc.flags.get(review_items.WRITE_BACK_FLAG):
        return
    before = doc.get_doc_before_save() or frappe.get_doc(doc.doctype, doc.name)
    changed = [f for f in LOCKED[doc.doctype]
               if review_items._lock_value(doc.meta, f, before.get(f)) != review_items._lock_value(doc.meta, f, doc.get(f))]
    # a change into Cancelled and a change back out of it both move the score (security re-review N-3)
    cancelling = (doc.get("status") == "Cancelled") != (before.get("status") == "Cancelled")
    only_cancelling = cancelling and not changed
    # The saved place AND the new place both count: moving an item into a By KRA cycle, or a measure under a
    # By KRA objective, raises the owner's score as surely as cancelling one out (architect F1).
    if not (changed or cancelling) or not (
            _after_approval(doc, before.get("appraisal_cycle"), only_cancelling, before.get("employee"),
                            before.get("individual_goal"))
            or _after_approval(doc, doc.get("appraisal_cycle"), only_cancelling, before.get("employee"),
                               doc.get("individual_goal"))):
        return
    if may_change_after_approval(before.get("employee")):
        return
    reading = _reading_lock(doc, only_cancelling)
    if only_cancelling and doc.doctype == "KPI":
        if reading:
            _refuse_locked(doc, _("This measure has readings. Ask HR to cancel it.")
                           if doc.get("status") == "Cancelled"
                           else _("This measure was cancelled and has readings. Ask HR to restore it."),
                           f"{doc.doctype} save")
        _refuse_locked(doc, _("Your review for this cycle has started, so you cannot cancel or restore this measure. "
                              "Ask HR."), f"{doc.doctype} save")
    if only_cancelling:   # ALV-760: the direct manager has the status control on the objective
        _refuse_locked(doc, _("A reading under this has been approved, so you cannot cancel or restore it. "
                              "Ask your manager or HR.") if reading else
                       _("Your review for this cycle has started, so you cannot cancel or restore this objective. "
                         "Ask your manager or HR."), f"{doc.doctype} save")
    fields = ", ".join(doc.meta.get_label(f) for f in changed)
    if reading:
        _refuse_locked(
            doc, _("A reading under this has been approved, so its {0} cannot be changed here. "
                   "Ask HR to change it.").format(fields), f"{doc.doctype} save")
    _refuse_locked(
        doc, _("Your review for this cycle has started, so its {0} cannot be changed here. "
               "Ask HR to change it.").format(fields), f"{doc.doctype} save")


def refuse_delete_after_readings(doc, method=None):
    """on_trash on Individual Goal and KPI: once the review has started, or a measure has readings, or an
    objective has an approved one, it is deleted by the person's line manager or HR only."""
    from alvoraa_goals.controllers.approval_lock import APPROVAL_WRITE_FLAG

    if doc.flags.get(APPROVAL_WRITE_FLAG) or not _after_approval(
            doc, doc.get("appraisal_cycle"), True, individual_goal=doc.get("individual_goal")):
        return
    if not may_change_after_approval(doc.get("employee")):
        what = _("measure") if doc.doctype == "KPI" else _("objective")
        if _reading_lock(doc, True):
            _refuse_locked(doc, _("This {0} has readings. Ask HR to remove it.").format(what),
                           f"{doc.doctype} delete")
        _refuse_locked(doc, _("Your review for this cycle has started, so you cannot remove this {0}. "
                              "Ask HR to remove it.").format(what), f"{doc.doctype} delete")


def refuse_membership_change(doctype, name, employee, cycle, endpoint, target_cycle=None):
    """set_cycle_membership writes with set_value, which runs no hook, so it asks here (Q-N1).

    Asks about the cycle the item is in now AND the cycle it is going into (architect F1a), and for a measure
    also its objective's cycle.
    """
    individual_goal = frappe.db.get_value(doctype, name, "individual_goal") if doctype == "KPI" else None
    cycles = _by_kra_cycles(doctype, cycle, individual_goal) + [
        c for c in (target_cycle,) if c and c != cycle and is_by_kra(c)]
    if not cycles:
        return
    reading = has_approved_reading(doctype, name)
    if (reading or any(review_started(employee, c) for c in cycles)) and not may_change_after_approval(employee):
        from hrms.alvoraa_hr_core.access import refuse

        refuse(_("A reading under this has been approved, so it cannot be moved into or out of the cycle here. "
                 "Ask HR.") if reading else
               _("Your review for this cycle has started, so this cannot be moved into or out of the cycle here. "
                 "Ask HR."), "178-SEC-5", endpoint, doctype, name)


# ── What the Goals page may carry (PRIV-1, AC-92): never the overall score, never an "adds" figure ──

def public_objective(info):
    return {k: info[k] for k in ("state", "pct", "counts", "why", "measures_total", "measures_updated") if k in info}


def public_area(area):
    return {k: area[k] for k in ("kra", "weightage", "pct", "state") if k in area}


# ── Generation: who is ready, and why not (R12, AC-66, AC-68) ───────────────

def templates_for(employees):
    """{employee: [{"kra", "weightage"}]} for many people, in a fixed number of reads (OPS-18).

    The role's own template first, as `role.template_for_employee` does. A person whose Designation has no
    template falls back to the one-by-one rule, counted separately; most people never do.
    """
    from hrms.alvoraa_hr_core.role import _template_for_same_role

    employees = sorted(set(employees))
    people = frappe.get_all("Employee", filters={"name": ["in", employees or [""]]}, fields=["name", "designation"])
    designations = {p.designation for p in people if p.designation}
    by_designation = {d.name: d.appraisal_template for d in frappe.get_all(
        "Designation", filters={"name": ["in", sorted(designations) or [""]]}, fields=["name", "appraisal_template"])}
    chosen = {}
    for p in people:
        if not p.designation:
            chosen[p.name] = None   # no role means no template: never guess one
        else:
            chosen[p.name] = by_designation.get(p.designation) or _template_for_same_role(p.name, p.designation)
    names = sorted({t for t in chosen.values() if t})
    rows = {}
    for r in frappe.get_all(
            "Appraisal Template Goal", filters={"parent": ["in", names or [""]], "parenttype": "Appraisal Template"},
            fields=["parent", "key_result_area", "per_weightage"], order_by="idx asc"):
        if r.key_result_area:
            rows.setdefault(r.parent, []).append({"kra": r.key_result_area, "weightage": flt(r.per_weightage)})
    return {e: (rows.get(chosen.get(e)) or []) for e in employees}, chosen


def generation_report(cycle, employees, also_goals=(), also_kpis=()):
    """Why each person is or is not ready to be generated, from grouped reads (no read inside a per-person loop).

    Returns {employee: {"template", "rows", "causes": {...}}} where causes may hold:
      no_template True; template_total <number>; empty_areas [kra]; off_role [goal names];
      waiting <number of waiting readings>.
    Fix-first causes: no_template, template_total, empty_areas. Decision causes: off_role, waiting.
    `also_goals` and `also_kpis` have no cycle yet, but Generate would pull them in (ALV-759).
    """
    employees = sorted(set(employees))
    templates, chosen = templates_for(employees)
    goals = frappe.get_all(
        "Individual Goal",
        filters={"employee": ["in", employees or [""]], "docstatus": ["!=", 2], "status": ["!=", "Cancelled"],
                 "is_future_plan": ["!=", 1]},   # ALV-748: as load_live
        or_filters={"appraisal_cycle": cycle, "name": ["in", list(also_goals) or [""]]},
        fields=["name", "employee", "kra", "goal_type", "goal_name"])
    # ALV-748: measures are reached through their objective, whatever cycle they are filed in, as load_live does;
    # `also_kpis` (ALV-759) are the late measures Generate would pull in.
    kpis = frappe.get_all("KPI", filters={"employee": ["in", employees or [""]], "status": ["!=", "Cancelled"]},
                          or_filters={"individual_goal": ["in", [g.name for g in goals] or [""]],
                                      "name": ["in", list(also_kpis) or [""]]},
                          fields=["name", "employee", "individual_goal"])
    pending_kpis = {}
    if kpis:
        owner = {k.name: k.employee for k in kpis}
        for parent in frappe.get_all("KPI Progress Log", pluck="parent", filters={
                "parenttype": "KPI", "parent": ["in", sorted(owner)], "approval_status": "Pending"}):
            pending_kpis[owner[parent]] = pending_kpis.get(owner[parent], 0) + 1
    measured = {k.individual_goal for k in kpis if k.individual_goal}
    loose = {g.name: g.employee for g in goals if g.name not in measured}
    pending_goals = {}
    if loose:
        for table, field in (("Goal Progress Update", "approval_status"), ("Goal Evidence", "validation_status")):
            for parent in frappe.get_all(table, pluck="parent", filters={
                    "parenttype": "Individual Goal", "parent": ["in", sorted(loose)], field: "Pending"}):
                pending_goals[loose[parent]] = pending_goals.get(loose[parent], 0) + 1

    by_person = {}
    for g in goals:
        by_person.setdefault(g.employee, []).append(g)
    out = {}
    for e in employees:
        rows = templates.get(e) or []
        on_role = {r["kra"] for r in rows}
        mine = by_person.get(e, [])
        business = [g for g in mine if g.goal_type == "Business"]
        causes = {}
        if not rows:
            causes["no_template"] = True
        else:
            total = flt(sum(r["weightage"] for r in rows), 2)
            if total != 100:
                causes["template_total"] = total
            empty = [r["kra"] for r in rows if not any(g.kra == r["kra"] for g in business)]
            if empty:
                causes["empty_areas"] = empty
            off = [g.name for g in business if g.kra and g.kra not in on_role]
            if off:
                causes["off_role"] = off
        waiting = pending_kpis.get(e, 0) + pending_goals.get(e, 0)
        if waiting:
            causes["waiting"] = waiting
        out[e] = {"template": chosen.get(e), "rows": rows, "causes": causes}
    for e, move in role_moves(cycle, [e for e, r in out.items() if r["causes"].get("off_role")]).items():
        out[e]["moved"] = move
    return out


def role_moves(cycle, employees):
    """{employee: {"from", "to", "on"}} for people whose Designation changed inside the cycle (Surbhi, 16 Dec 2026).

    Read from the Employee's own work history, which an Employee Promotion or Transfer writes. A hand edit of
    Employee.designation writes no history row, so that person is simply not named here. A move is reported only
    when its new designation is still the person's current one, because the review takes its areas from that.
    """
    if not employees:
        return {}
    start, end = frappe.db.get_value("Appraisal Cycle", cycle, ["start_date", "end_date"])
    current = dict(frappe.get_all("Employee", filters={"name": ["in", sorted(employees)]},
                                  fields=["name", "designation"], as_list=True))
    prev, out = {}, {}
    for h in frappe.get_all("Employee Internal Work History", filters={"parent": ["in", sorted(employees)], "parenttype": "Employee"},
                            fields=["parent", "designation", "from_date"], order_by="parent asc, from_date asc, idx asc"):
        if not h.designation:
            continue   # a branch or department move leaves the designation empty
        before = prev.get(h.parent)
        if before and before != h.designation and h.from_date and start <= h.from_date <= end:
            out[h.parent] = {"from": before, "to": h.designation, "on": str(h.from_date)}
        prev[h.parent] = h.designation
    return {e: m for e, m in out.items() if m["to"] == current.get(e)}


FIX_FIRST = ("no_template", "template_total", "empty_areas")
DECISION = ("off_role", "waiting")


# ── The Appraisal's frozen KRA rows (R10, AC-72, 4.7) ───────────────────────

def appraisal_rows(ap):
    """The `goals` rows a By KRA Appraisal carries: one per area, weight frozen, score 0 to 5.

    New appraisal: the template in force today, scored from live facts (approved readings only). Existing
    appraisal: the weights already on its rows (they never follow a template edit), scored from the review's
    copies when the review has them, else from live facts.
    """
    if ap.is_new():
        template = template_rows(ap.employee)
    else:
        template = [{"kra": r.kra, "weightage": flt(r.per_weightage)} for r in (ap.get("goals") or [])]
    objectives = _copy_inputs(ap.name) if not ap.is_new() else None
    if objectives is None:
        objectives = live_inputs(ap.employee, ap.appraisal_cycle, hide_waiting=False)
    out = compute(template, objectives)
    return [{"kra": a["kra"], "per_weightage": a["weightage"], "score": min(MAX_RATING, flt(a.get("pct")) / 100 * MAX_RATING)}
            for a in out["areas"]]


def _copy_inputs(appraisal):
    """The review's copies shaped for `compute` (R13: nothing waits in a review, a missing reading is 0). None if
    the review has no copies yet."""
    ext_name = frappe.db.get_value("Alvoraa Appraisal Extension", {"appraisal": appraisal}, "name")
    if not ext_name or not frappe.db.get_value("Alvoraa Appraisal Extension", ext_name, "items_taken_on"):
        return None
    rows = frappe.get_all(
        "Alvoraa Review Item", filters={"parent": ext_name, "parenttype": "Alvoraa Appraisal Extension", "removed": 0},
        fields=["name", "item_type", "title", "kra", "category", "parent_item", "attainment_pct", "facts_count",
                "source_cancelled", "actual_value", "target_value", "unit"])
    measures = {}
    for r in rows:
        if r.item_type == "KPI" and r.parent_item and not r.source_cancelled:
            measures.setdefault(r.parent_item, []).append(
                {"name": r.name, "title": r.title, "pct": flt(r.attainment_pct), "has_reading": (r.facts_count or 0) > 0,
                 "waiting": False, "actual": flt(r.actual_value), "target": flt(r.target_value), "unit": r.unit or ""})
    return [{"name": r.name, "title": r.title, "kra": r.kra, "goal_type": r.category, "cancelled": bool(r.source_cancelled),
             "measures": measures.get(r.name, []), "fallback_pct": flt(r.attainment_pct), "waiting": False}
            for r in rows if r.item_type == "Objective"]


def review_figures(appraisal):
    """compute() on a review: weights from the Appraisal's frozen rows, facts from the review's copies. This is
    the one place that answers 'what is the goal score of this review' (PRIV-3)."""
    weights = frappe.get_all("Appraisal Goal", filters={"parent": appraisal, "parenttype": "Appraisal"},
                             fields=["kra", "per_weightage"], order_by="idx asc")
    template = [{"kra": w.kra, "weightage": flt(w.per_weightage)} for w in weights]
    objectives = _copy_inputs(appraisal)
    if objectives is None:
        ap = frappe.db.get_value("Appraisal", appraisal, ["employee", "appraisal_cycle"], as_dict=True)
        objectives = live_inputs(ap.employee, ap.appraisal_cycle, hide_waiting=False)
    return compute(template, objectives), objectives


def resync_frozen_rows(appraisal):
    """4.7: keep the stored score equal to the written sum while the review follows approvals.

    Rewrites only the `score` of the Appraisal's existing KRA rows (weights are never touched), then the
    totals, through the document's own methods. No new row, no permission bypass.
    """
    ap = frappe.get_doc("Appraisal", appraisal)
    if ap.docstatus != 0 or not is_by_kra(ap.appraisal_cycle) or not ap.get("goals"):
        return False
    figures, _objectives = review_figures(appraisal)
    by_kra = {a["kra"]: a for a in figures["areas"]}
    changed = False
    for row in ap.goals:
        new = min(MAX_RATING, flt((by_kra.get(row.kra) or {}).get("pct")) / 100 * MAX_RATING)
        if flt(row.score, 6) != flt(new, 6):
            row.score = new
            changed = True
    if not changed:
        return False
    ap.calculate_total_score()
    ap.calculate_final_score()
    for row in ap.goals:
        row.db_update()
    ap.db_update()
    return True


def fmt(value):
    """A percentage as people write it: up to 2 decimals, no trailing zeros (R9, AC-33)."""
    return ("%.2f" % _round(value)).rstrip("0").rstrip(".")


def measure_text(m):
    """One measure in words: what was counted, against what, and the percent it made."""
    if not m.get("has_reading"):
        return _("no approved reading, counts 0%")
    if m["pct"] > CAP:
        return _("{0} of {1} = {2}% (counted as 100%)").format(fmt(m.get("actual")), fmt(m.get("target")), fmt(m["pct"]))
    return _("{0} of {1} = {2}%").format(fmt(m.get("actual")), fmt(m.get("target")), fmt(m["pct"]))


def explain(figures, objectives):
    """The written sum of a review, in words, built on the server from the same figures (AC-77, AC-79).

    Returns {"areas": [{kra, weightage, pct, adds, line, objectives: [{title, pct, counts, why, measures: [...]}]}],
             "total_pct", "total_rating", "sentence"}.
    The browser prints this and adds nothing up.
    """
    by_name = {o["name"]: o for o in objectives}
    areas, terms, adds = [], [], []
    for a in figures["areas"]:
        n = len(a["objectives"])
        pcts = [figures["objectives"][o]["pct"] for o in a["objectives"]]
        if n >= 2:
            line = _("Every objective in an area counts the same. {0} objectives: ({1}) / {0} = {2}.").format(
                n, " + ".join(fmt(x) for x in pcts), fmt(a["pct"]))
        elif n == 1:
            line = _("One objective in this area: {0}.").format(fmt(a["pct"]))
        else:
            line = _("No objectives in this area, so it counts 0%.")
        objs = []
        for o in a["objectives"]:
            src = by_name[o]
            ms = []
            for m in src.get("measures") or []:
                ms.append({"title": m.get("title") or "", "text": measure_text(m)})
            objs.append({"title": src.get("title") or o, "pct": figures["objectives"][o]["pct"], "measures": ms})
        areas.append({"kra": a["kra"], "weightage": a["weightage"], "pct": a["pct"], "adds": a["adds"],
                      "line": line, "objectives": objs})
        terms.append("{0}% x {1}".format(fmt(a["weightage"]), fmt(a["pct"])))
        adds.append(fmt(a["adds"]))
    rating = _round(figures["total_rating"])
    sentence = _("{0} = {1} = {2}%. {2}% of 5 is {3}.").format(
        " + ".join(terms), " + ".join(adds), fmt(figures["total_pct"]), fmt(rating))
    return {"areas": areas, "total_pct": figures["total_pct"], "total_rating": rating, "sentence": sentence}


def card_figures(rows):
    """The approval card's "0% to 40%": for each pending KPI reading, its objective's figure before and after the
    reading is approved (AC-60, AC-61). `rows` are [{"name": reading row, "document": KPI}] already scoped to
    people the caller may approve for. Returns {reading: {before_pct, after_pct, objective}} for readings in a
    By KRA cycle only. Reads once per person and cycle; each reading is then shaped in memory.
    """
    if not rows:
        return {}
    kpis = {k.name: k for k in frappe.get_all(
        "KPI", filters={"name": ["in", sorted({r["document"] for r in rows})]},
        fields=["name", "employee", "individual_goal", "appraisal_cycle", "kpi_name"])}
    goals = {g.name: g for g in frappe.get_all(
        "Individual Goal", filters={"name": ["in", sorted({k.individual_goal for k in kpis.values() if k.individual_goal}) or [""]]},
        fields=["name", "employee", "appraisal_cycle", "goal_name"])}
    cycles = {c: is_by_kra(c) for c in {g.appraisal_cycle for g in goals.values() if g.appraisal_cycle}}
    log = {l.name: l for l in frappe.get_all(
        "KPI Progress Log", filters={"name": ["in", [r["name"] for r in rows]], "parenttype": "KPI"},
        fields=["name", "parent", "value", "log_date", "approved_on", "creation"])}
    ctx = {}
    out = {}
    for r in rows:
        kpi = kpis.get(r["document"])
        goal = goals.get(kpi.individual_goal) if kpi and kpi.individual_goal else None
        if not goal or goal.employee != kpi.employee or not cycles.get(goal.appraisal_cycle) or r["name"] not in log:
            continue
        key = (goal.employee, goal.appraisal_cycle)
        if key not in ctx:
            ctx[key] = load_live(goal.employee, goal.appraisal_cycle)
        before = compute([], shape_live(ctx[key], hide_waiting=False))["objectives"][goal.name]["pct"]
        reading = dict(log[r["name"]])
        shaped = shape_live(ctx[key], hide_waiting=False, also_count=reading)
        after = compute([], shaped)["objectives"][goal.name]["pct"]
        mine = next((o["measures"] for o in shaped if o["name"] == goal.name), [])
        capped = [_round(min(CAP, max(0, flt(m["pct"])))) if m["has_reading"] else 0 for m in mine]
        sentence = ". ".join("{0} {1}".format(m["title"], measure_text(m)) for m in mine)
        out[r["name"]] = {"objective": goal.goal_name, "measure": kpi.kpi_name, "before_pct": before, "after_pct": after,
                          "why": "{0}. ({1}) / {2} = {3}.".format(sentence, " + ".join(fmt(x) for x in capped), len(mine), fmt(after))}
    return out
