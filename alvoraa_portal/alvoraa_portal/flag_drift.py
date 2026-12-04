"""ALV-573: find days whose stored Attendance no longer matches their punches.

THE FAULT. Frappe's own marking job ignores a punch that carries `skip_auto_attendance = 1`
and has no `attendance` link. Our day card and the pay engine ignore that flag on purpose
(ALV-355: `held_day._day_logs`, `payroll_rules_apply._punches`), so they COUNT those punches.
When a real punch is flagged and unlinked, the stored row and the punches disagree, and
nothing says so. A rebuild of the day can also undo a repair.

WHAT THIS DOES. It reads, writes NOTHING, and answers one question: for each day that has a
flagged, unlinked punch, does `punch_fix.outcome(row)` - the one function the review card and
the approval both use - give the same result as the stored row? It does not guess WHY a punch
is flagged. Seven places set the flag (a repeat scan, an out-of-range machine date, an HR
set-aside, Frappe's own handler, an import, ...), so the reason is no test of "wrong". The
outcome is. A repeat scan folds to the same count either way, so it is judged "same" and
drops out by itself, and ALV-337 is left alone.

REPAIR stays where it is: a person, through `punch_fix`, one day at a time.

Held is a review state, not a pay cut (Surbhi, 4 Dec 2026): a day that would newly be Held is
reported, counted and never hidden. It is HR's queue for the month.

Run it by hand, without waiting for 06:30:

    bench --site <site> execute alvoraa_portal.flag_drift.preview \
        --kwargs '{"company": "...", "from_date": "2026-10-31", "to_date": "2026-12-03"}'

The return value names employees, so it goes to the terminal only. The morning check
(`data_review`) keeps the counts and nothing else.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate

import alvoraa_portal.punch_fix as punch_fix
from alvoraa_portal.held_day import HELD
from alvoraa_portal.payroll_rules_apply import aside_filter, shift_day

# One run reads at most this many days, so a typo cannot sweep a year of punches.
MAX_DAYS = 62

CHECKIN = "Employee Checkin"


def preview(company, from_date, to_date):
	"""Days in the range whose stored row differs from what their punches come to. Writes nothing.

	Returns counts in both directions (`transitions`, `to_held`, `from_held`), how many differing
	days would change STATUS (`status_changes`; the rest differ in hours or marks only), the days
	it cannot judge (`cannot_judge`, by the word `punch_fix.day_state` uses: left, unmarked, slip,
	leave, hand, noshift; plus `request` for a day an Attendance Request set), and the differing
	days themselves (`differ`).

	Deliberately NOT whitelisted: `differ` names employees, so a web endpoint would need its own
	company-scoped HR permission check first. Run it from `bench execute`.
	"""
	from_date, to_date = getdate(from_date), getdate(to_date)
	if to_date < from_date or (to_date - from_date).days >= MAX_DAYS:
		frappe.throw(_("Choose a range that ends on or after it starts and is at most {0} days long.")
		             .format(MAX_DAYS))
	if not frappe.db.exists("Company", company):
		frappe.throw(_("There is no company called {0}.").format(company))

	out = {"company": company, "from": str(from_date), "to": str(to_date), "candidate_days": 0,
	       "same": 0, "cannot_judge": {}, "transitions": {}, "status_changes": 0, "to_held": 0,
	       "from_held": 0,
	       "people": 0, "differ": []}

	# The company is a join in the database (`employee.company`), not a list of every employee's
	# id read into Python and sent back as IN (...): that list grows with the headcount.
	# Two days wide, because a punch belongs to the day its shift STARTED (ALV-402): one read
	# just after midnight can be the last punch of the day before.
	punches = frappe.get_all(
		CHECKIN, filters={"employee.company": company, "skip_auto_attendance": 1,
		                  "attendance": ("is", "not set"), **aside_filter(),
		                  "time": ("between", [f"{from_date} 00:00:00", f"{add_days(to_date, 1)} 23:59:59"])},
		fields=["employee", "time", "shift_start"], limit_page_length=0)
	days = {(p.employee, shift_day(p)) for p in punches}
	days = sorted(d for d in days if str(from_date) <= d[1] <= str(to_date))
	out["candidate_days"] = len(days)
	if not days:
		return out

	people = list({emp for emp, _day in days})
	# From here the lists are the people who HAVE a flagged punch, never the whole company.
	status = {e.name: e.status for e in frappe.get_all(
		"Employee", filters={"name": ("in", people)}, fields=["name", "status"], limit_page_length=0)}
	rows = {(r.employee, str(r.attendance_date)): r for r in frappe.get_all(
		"Attendance", filters={"employee": ("in", people), "company": company, "docstatus": 1,
		                       "attendance_date": ("between", [from_date, to_date])},
		fields=punch_fix.DAY_FIELDS, limit_page_length=0)}
	ctx = {
		"leaves": frappe.get_all(
			"Leave Application", filters={"employee": ("in", people), "docstatus": 1, "status": "Approved",
			                              "from_date": ("<=", to_date), "to_date": (">=", from_date)},
			fields=["employee", "from_date", "to_date"], limit_page_length=0),
		"slips": frappe.get_all(
			"Salary Slip", filters={"employee": ("in", people), "docstatus": 1,
			                        "start_date": ("<=", to_date), "end_date": (">=", from_date)},
			fields=["employee", "start_date", "end_date"], limit_page_length=0),
	}

	differing = set()
	for employee, day in days:
		row = rows.get((employee, day))
		# A request set this status, so the punches can never agree with it, and a repair would
		# undo an approved request. Counted on its own, never reported as drift (m5).
		state = "request" if row and row.attendance_request else \
			punch_fix.day_state(employee, day, row, frappe._dict(status=status[employee]), ctx)
		# No row in THIS company: day_state looks the day up by employee alone and could find a
		# row of the company the person came from.
		state = state or (None if row else "unmarked")
		if state:
			out["cannot_judge"][state] = out["cannot_judge"].get(state, 0) + 1
			continue
		now = punch_fix.outcome(row)
		if (now["status"] == row.status and abs(flt(now["hours"]) - flt(row.working_hours)) < 0.01
		        and cint(now["late"]) == cint(row.late_entry) and cint(now["early"]) == cint(row.early_exit)):
			out["same"] += 1
			continue
		key = f"{row.status} -> {now['status']}" if now["status"] != row.status \
			else f"{row.status}, hours or marks only"
		out["transitions"][key] = out["transitions"].get(key, 0) + 1
		out["status_changes"] += cint(now["status"] != row.status)
		out["to_held"] += cint(now["status"] == HELD and row.status != HELD)
		out["from_held"] += cint(row.status == HELD and now["status"] != HELD)
		differing.add(employee)
		out["differ"].append({"employee": employee, "date": day, "stored": row.status,
		                      "would_be": now["status"], "stored_hours": flt(row.working_hours, 2),
		                      "hours": flt(now["hours"], 2), "punches": now["count"]})
	out["people"] = len(differing)
	return out
