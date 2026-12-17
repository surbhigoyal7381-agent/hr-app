"""AC-14 step 2: run the same old-cycle operations and write what they return, plus a DB snapshot, to a JSON file.

    python3 ac14_capture.py <site> <out.json>

Run it twice from the same restored database: once on origin/dev code, once on the branch. Then diff the two files.
Every call is wrapped, so an endpoint that does not exist on one side is recorded, not fatal.
"""
import json
import re
import sys

import frappe

site, out = sys.argv[1], sys.argv[2]
frappe.init(site=site, sites_path="/home/frappe/frappe-bench/sites")
frappe.connect()
frappe.set_user("Administrator")

CYCLE = "AC14 Old Cycle"
EMP_USER, MGR_USER, HR_USER = "s010.s178.emp@example.com", "s010.s178.mgr@example.com", "s010.s178.hr@example.com"
for u in (EMP_USER, MGR_USER, HR_USER):
    assert frappe.db.exists("User", u), u
emp = frappe.db.get_value("Employee", {"user_id": EMP_USER}, "name")

HEX = re.compile(r"(?=[0-9]*[a-f])[0-9a-f]{10}")   # the random names Frappe gives child rows
TS = re.compile(r"\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d(\.\d+)?")
DROP = {"creation", "modified", "modified_by", "owner", "name", "parent", "approved_on", "logged_on", "reading_time", "uploaded_on", "row_name"}
result = {}


def clean(v, top=False):
    if isinstance(v, dict):
        return {k: (sorted(json.loads(x).values()) if k == "overall_rating_basis" and isinstance(x, str) and x.startswith("{") else clean(x))
                for k, x in sorted(v.items()) if k not in DROP or top}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, str):
        return HEX.sub("<id>", TS.sub("<ts>", v))
    return v if isinstance(v, (int, float, bool)) or v is None else TS.sub("<ts>", str(v))


def call(label, user, fn_path, *args, **kwargs):
    mod, fn = fn_path.rsplit(".", 1)
    frappe.set_user(user)
    try:
        func = getattr(frappe.get_module(mod), fn)
        value = func(*args, **kwargs)
        result[label] = clean(json.loads(json.dumps(value, default=str)))
    except AttributeError:
        result[label] = "MISSING ENDPOINT"
    except Exception as e:   # a refusal is an answer too
        frappe.db.rollback()
        result[label] = "ERROR " + type(e).__name__ + ": " + TS.sub("<ts>", str(e))[:200]
    finally:
        frappe.set_user("Administrator")


def snapshot(label):
    out_ = {}
    for dt, fields in (("Appraisal Cycle", ["name", "cycle_name", "start_date", "end_date", "status", "kra_evaluation_method"]),
                       ("Individual Goal", None), ("KPI", None), ("Appraisal", None)):
        flt = {"appraisal_cycle": CYCLE} if dt != "Appraisal Cycle" else {"name": CYCLE}
        names = frappe.get_all(dt, filters=flt, pluck="name", order_by="name asc")
        rows = []
        for n in names:
            d = frappe.get_doc(dt, n).as_dict()
            d.pop("alvoraa_scoring_model", None)   # the new column is the one expected difference
            rows.append(clean(json.loads(json.dumps(d, default=str)), top=True))
        out_[dt] = rows
    ext = frappe.get_all("Alvoraa Appraisal Extension", filters={"appraisal": ["in", frappe.get_all("Appraisal", filters={"appraisal_cycle": CYCLE}, pluck="name") or [""]]}, pluck="name")
    out_["Alvoraa Appraisal Extension"] = [clean(json.loads(json.dumps(frappe.get_doc("Alvoraa Appraisal Extension", n).as_dict(), default=str)), top=True) for n in ext]
    result["SNAPSHOT " + label] = out_


snapshot("before")
P, G = "alvoraa_portal.performance_api.", "alvoraa_portal.goals_api."
call("emp get_my_goals", EMP_USER, G + "get_my_goals")
call("emp get_my_kpis", EMP_USER, P + "get_my_kpis", CYCLE)
call("emp get_performance_tree", EMP_USER, P + "get_performance_tree", CYCLE)
call("emp get_cycle_items", EMP_USER, P + "get_cycle_items", CYCLE)
call("mgr get_team_kpis", MGR_USER, P + "get_team_kpis", CYCLE)
call("mgr get_pending_approvals", MGR_USER, G + "get_pending_approvals")
call("hr hr_list_kpis", HR_USER, P + "hr_list_kpis", CYCLE)
call("hr hr_cycle_summary", HR_USER, P + "hr_cycle_summary", CYCLE)
call("hr get_cycle_config", HR_USER, P + "get_cycle_config", CYCLE)
call("hr hr_ready_list (new on the branch)", HR_USER, P + "hr_ready_list", CYCLE)
call("hr hr_generate_appraisals", HR_USER, P + "hr_generate_appraisals", CYCLE, 0)
frappe.db.commit()
ap = frappe.db.get_value("Appraisal", {"employee": emp, "appraisal_cycle": CYCLE}, "name")
result["appraisal name"] = ap
if ap:
    call("emp get_my_appraisal", EMP_USER, P + "get_my_appraisal", CYCLE)
    call("hr get_appraisal", HR_USER, P + "get_appraisal", ap)
    call("emp get_my_review", EMP_USER, P + "get_my_review", ap)
    call("emp get_my_appraisals", EMP_USER, P + "get_my_appraisals")
    call("hr hr_list_appraisals", HR_USER, P + "hr_list_appraisals", CYCLE)
    call("mgr get_team_appraisal", MGR_USER, P + "get_team_appraisal", emp, CYCLE)
    call("emp get_goal_score", EMP_USER, P + "get_goal_score", ap)
    # run the review forward the old way, one stage at a time, whoever the stage belongs to
    call("emp save_self_review_narrative", EMP_USER, P + "save_self_review_narrative", ap, "Did well", "Hard", "")
    for step in range(1, 9):
        status = frappe.db.get_value("Alvoraa Appraisal Extension", {"appraisal": ap}, "review_status") or "Not Started"
        result[f"stage before step {step}"] = status
        user = {"Manager Review": MGR_USER, "HR Review": HR_USER}.get(status, EMP_USER)
        if status in ("Manager Review", "HR Review", "Employee Final Review"):
            view = "hr" if status == "HR Review" else "manager"
            call(f"{view} get_manager_review at {status}", user, P + "get_manager_review", ap, view)
            call(f"emp get_my_review at {status}", EMP_USER, P + "get_my_review", ap)
        if status == "Manager Review" and "prepared" not in result:
            result["prepared"] = 1
            from frappe.utils import add_days, nowdate
            call("mgr add_action_item", MGR_USER, P + "add_action_item", ap, "Follow up on demos", "", add_days(nowdate(), 7))
            frappe.set_user(MGR_USER)
            try:
                mr = P and frappe.get_module("alvoraa_portal.performance_api").get_manager_review(ap, "manager")
                items = [g for g in mr["goals"]] + [k for g in mr["goals"] for k in g.get("kpis", [])]
                for it in items:
                    call(f"mgr rate item {it['title']}", MGR_USER, P + "save_review_item_rating", ap, it["name"], 4, "Good")
            finally:
                frappe.set_user("Administrator")
            call("mgr save_overall_rating", MGR_USER, P + "save_overall_rating", ap, 4)
            call("mgr save manager feedback", MGR_USER, P + "save_calibration_note", ap, "ok", 4) if False else None
        call(f"advance step {step} as {user.split('.')[1]}", user, P + "advance_review_status", ap)
        frappe.db.commit()
    call("hr submit_appraisal", HR_USER, P + "submit_appraisal", ap)
    frappe.db.commit()
    call("emp get_my_appraisal at the end", EMP_USER, P + "get_my_appraisal", CYCLE)
    call("hr get_appraisal at the end", HR_USER, P + "get_appraisal", ap)
    call("hr hr_list_appraisals at the end", HR_USER, P + "hr_list_appraisals", CYCLE)
    call("emp get_my_review at the end", EMP_USER, P + "get_my_review", ap)
    result["Appraisal total_score at the end"] = clean(frappe.get_doc("Appraisal", ap).as_dict().get("total_score"))
snapshot("after")
frappe.db.rollback()
json.dump(result, open(out, "w"), indent=1, sort_keys=True, default=str)
print("wrote", out, len(result), "entries")
