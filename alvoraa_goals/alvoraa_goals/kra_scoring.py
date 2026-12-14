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

Logs and errors from here carry document names only. Never a figure (PRIV-2).
"""

import frappe
from frappe import _
from frappe.utils import cstr, flt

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
