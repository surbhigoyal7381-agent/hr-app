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
from frappe.utils import cstr, flt, getdate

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
    from alvoraa_goals import review_items

    window = frappe.db.get_value("Appraisal Cycle", cycle, ["start_date", "end_date"], as_dict=True) or {}
    start, end = getdate(window.get("start_date")) if window.get("start_date") else None, \
        getdate(window.get("end_date")) if window.get("end_date") else None
    filters = {"employee": employee, "appraisal_cycle": cycle, "docstatus": ["!=", 2]}
    if goal_names:
        filters["name"] = ["in", list(goal_names)]
    goals = frappe.get_all(
        "Individual Goal", filters=filters,
        fields=["name", "goal_type", "kra", "status", "target_value", "progress_mode", "start_date", "end_date"],
    )
    names = [g.name for g in goals]
    kpis = frappe.get_all(
        "KPI",
        filters={"individual_goal": ["in", names or [""]], "employee": employee, "status": ["!=", "Cancelled"]},
        fields=["name", "individual_goal", "target_value", "direction", "progress_mode", "period_start", "period_end"],
    ) if names else []

    rows = [frappe._dict(source_doctype="Individual Goal", source_name=g.name, progress_mode=g.progress_mode,
                         target_value=g.target_value, direction="", period_start=g.start_date,
                         period_end=g.end_date) for g in goals]
    kpi_rows = {k.name: frappe._dict(source_doctype="KPI", source_name=k.name, progress_mode=k.progress_mode,
                                     target_value=k.target_value, direction=k.direction,
                                     period_start=k.period_start, period_end=k.period_end) for k in kpis}
    rows += list(kpi_rows.values())
    readings, evidence, updates = review_items._load_facts(rows, start, end)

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

    by_goal = {}
    for k in kpis:
        numbers = review_items._numbers_for(kpi_rows[k.name], start, end, readings, evidence, updates)
        by_goal.setdefault(k.individual_goal, []).append({
            "name": k.name, "pct": numbers["attainment_pct"], "has_reading": numbers["facts_count"] > 0,
            "waiting": hide_waiting and k.name in pending_kpis,
        })
    out = []
    for g, row in zip(goals, rows[:len(goals)]):
        fallback = 0
        if g.name not in measured:
            fallback = review_items._numbers_for(row, start, end, readings, evidence, updates)["attainment_pct"]
        out.append({
            "name": g.name, "kra": g.kra, "goal_type": g.goal_type, "cancelled": g.status == "Cancelled",
            "measures": by_goal.get(g.name, []), "fallback_pct": fallback,
            "waiting": hide_waiting and g.name in pending_goals,
        })
    return out


def live_figures(employee, cycle):
    """compute() on the person's facts now. The Goals page and generation read this."""
    return compute(template_rows(employee), live_inputs(employee, cycle))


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
    "Individual Goal": ("kra", "appraisal_cycle", "employee"),
    "KPI": ("individual_goal", "target_value", "direction", "progress_mode", "baseline_value", "employee",
            "appraisal_cycle"),
}


def has_approved_reading(doctype, name):
    """Is any reading under this record approved? For an objective: any reading under its measures."""
    if doctype == "KPI":
        return bool(frappe.db.exists("KPI Progress Log", {"parenttype": "KPI", "parent": name,
                                                          "approval_status": "Approved"}))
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


def _after_approval(doc, cycle, cancelling=False):
    """Is the lock on for this record: By KRA cycle, and a reading that counts (any reading, to cancel a measure)."""
    if not cycle or not is_by_kra(cycle):
        return False
    if cancelling and doc.doctype == "KPI":
        return has_any_reading(doc.name)
    return has_approved_reading(doc.doctype, doc.name)


def refuse_changes_after_approval(doc, method=None):
    """before_validate (and before_update_after_submit) on Individual Goal and KPI."""
    from alvoraa_goals import review_items
    from alvoraa_goals.controllers.approval_lock import APPROVAL_WRITE_FLAG

    if doc.is_new() or doc.flags.get(APPROVAL_WRITE_FLAG) or doc.flags.get(review_items.WRITE_BACK_FLAG):
        return
    before = doc.get_doc_before_save() or frappe.get_doc(doc.doctype, doc.name)
    changed = [f for f in LOCKED[doc.doctype]
               if review_items._lock_value(doc.meta, f, before.get(f)) != review_items._lock_value(doc.meta, f, doc.get(f))]
    cancelling = doc.get("status") == "Cancelled" and before.get("status") != "Cancelled"
    if not (changed or cancelling) or not _after_approval(doc, before.get("appraisal_cycle"), cancelling and not changed):
        return
    if may_change_after_approval(before.get("employee")):
        return
    if cancelling and not changed and doc.doctype == "KPI":
        _refuse_locked(doc, _("This measure has readings. Ask your manager or HR to cancel it."), f"{doc.doctype} save")
    _refuse_locked(
        doc, _("A reading under this has been approved, so its {0} cannot be changed here. "
               "Ask your manager or HR to change it.").format(
            ", ".join(doc.meta.get_label(f) for f in changed) or _("status")),
        f"{doc.doctype} save")


def refuse_delete_after_readings(doc, method=None):
    """on_trash on Individual Goal and KPI: a measure with readings, or an objective with an approved one,
    is deleted by the person's line manager or HR only."""
    from alvoraa_goals.controllers.approval_lock import APPROVAL_WRITE_FLAG

    if doc.flags.get(APPROVAL_WRITE_FLAG) or not _after_approval(doc, doc.get("appraisal_cycle"), True):
        return
    if not may_change_after_approval(doc.get("employee")):
        _refuse_locked(doc, _("This {0} has readings. Ask your manager or HR to remove it.").format(
            _("measure") if doc.doctype == "KPI" else _("objective")), f"{doc.doctype} delete")


def refuse_membership_change(doctype, name, employee, cycle, endpoint):
    """set_cycle_membership writes with set_value, which runs no hook, so it asks here (Q-N1)."""
    if cycle and is_by_kra(cycle) and has_approved_reading(doctype, name) and not may_change_after_approval(employee):
        from hrms.alvoraa_hr_core.access import refuse

        refuse(_("A reading under this has been approved, so it cannot be taken out of the cycle here. "
                 "Ask your manager or HR."), "178-SEC-5", endpoint, doctype, name)


# ── What the Goals page may carry (PRIV-1, AC-92): never the overall score, never an "adds" figure ──

def public_objective(info):
    return {k: info[k] for k in ("state", "pct", "counts", "why", "measures_total", "measures_updated") if k in info}


def public_area(area):
    return {k: area[k] for k in ("kra", "weightage", "pct", "state") if k in area}
