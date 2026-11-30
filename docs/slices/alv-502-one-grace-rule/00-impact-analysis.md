# ALV-502: one grace rule everywhere. Impact analysis and strategy

Built on: worktree `.claude/worktrees/alv-502-grace`, branch `slice/alv-502-grace`, from `origin/dev` 13b66788 (fetched 30 Nov 2026). No code changed. Risk tier: **1** (pay is in reach).
Labels: **proven** = read in this worktree's source; **inferred** = reasoning; **not checked** = needs live data or was not opened.

## 0. A correction to the ticket comment (read this first)

The ticket comment says the pay engine uses "rule set, overridden by category". **Proven wrong, it is incomplete.** `payroll_rules_apply.py` 325-344 (`_employee_flags`) uses:

1. category `grace_minutes`, if non-zero;
2. else the employee's **Shift Type** grace, but only if that shift has "Enable Late Entry Marking" ticked (`shifts[...][2]` is None otherwise, lines 220-238);
3. else the rule set `grace_minutes`.

The comment's proposed order (category, rule set, shift, org) is **not** today's pay order. Adopting it would change pay wherever a ticked shift's grace differs from the rule set's. The recommended order below is the engine's own, so pay cannot move.

## 1. Every place that decides or shows "late" (proven by grep of `alvoraa_portal`, `hrms`, JS)

| # | Where | Grace source today | Who sees it |
|---|---|---|---|
| 1 | `payroll_rules.py` 809-826 (`evaluate_day`: `late_arrival`, `late_charge`); stored on Attendance as `alvoraa_late_arrival` (`payroll_rules_apply.py` 682), run on submit (hooks.py 182) | category > shift (if marking ticked) > rule set | Pay: reds, quarters, slip. HR, CXO via slip and workings |
| 2 | `day_marks.py` 119-122, 380-393, `marks_today` (today banner, "on time until") | with a rule set: the engine's answer (`day_rules_on`). Without one: `_grace_minutes` = shift grace if ticked, else **0** (ignores org default) | Employee, manager |
| 3 | `attendance_correction.py` 900-905 (`is_late`, `grace_mins`), 983-996 (`_grace_source`), 1053 (`late_days` tile); JS `portal.js` 5939, 6022, 6301; `next-time.js` 302-324, 608-615 | shift grace if > 0, else org default (`attendance_analytics.py` 262-271). **Never reads rule set or category** | Employee (own month), manager and HR (team member's month) |
| 4 | `attendance_analytics.py` 333, 419, 466, 681 counts Frappe `late_entry`; JS `portal.js` 5435, 5504, 5530 | Frappe flag: shift grace, only if marking ticked, set when attendance is made | HR, CXO, owners (People trends, insights) |
| 5 | `attendance_correction.py` 2404 (`team_days`, `late: bool(r.late_entry)`); JS `portal.js` 17629 ("late in") | Frappe flag | Manager, HR (held and review lists) |
| 6 | `org_figures.py` 164-165 (SQL `sum(a.late_entry = 1 ...)`) | Frappe flag | HR home figures, `data_review.py` users |
| 7 | `punch_fix.py` 409-422, 1315-1553 and `held_day.py` 327-385 write `late_entry` via Shift Type `get_attendance` | Frappe flag (shift grace, marking ticked) | Writes the flag HR and managers later read |
| 8 | `hrms/.../attendance_score.py` 185, 189 (`late_days`, feeds the appraisal attendance score) | Frappe flag | Appraisal score (HR, manager, employee). Not pay |
| 9 | `hrms/.../alvoraa_late_rules/late_rules.py` 98-107 (weekly Attendance Deduction), words in `time_api.py` 307 | **Its own** `late_threshold_minutes` on the Attendance Deduction Rule. Not grace at all | **Pay** (leave first, then pay). Employee "Time" tab |
| 10 | Frappe HR standard: Monthly Attendance Sheet 724, "Late Entry (This Month)" number card, Shift Attendance report 236-346, `shift_type.py` 278-282 | Frappe flag / shift grace | HR in Desk |
| 11 | `time_api.py` 563 and `attendance_correction.py` 692 pass `late_grace_mins` (org default only). **No JS reads it** (grep of all JS: no hit) | org default | nobody (dead payload, proven) |

Searched and found **no lateness logic** in: Daily Attendance Workings, Salary Components and Workings (shows only the 11 AM late-window money), payslip remarks, the grooming reports (not checked line by line; grep for "late" gave nothing).

So there are **four** different answers today (rows 1, 2-without-rule-set, 3, and the Frappe flag), and a fifth rule (row 9) that is not grace.

## 2. Proposed rule

One function, for example `grace_for(employee, date, shift=None)`, returning minutes and where it came from (the month sheet already shows "set by shift / organisation"). Order, **same as the pay engine, so pay is unchanged**:

1. employee category `grace_minutes`, if non-zero;
2. the shift's `late_entry_grace_period`, if "Enable Late Entry Marking" is ticked on it;
3. the rule set `grace_minutes` (when the company has a rule set);
4. the organisation default (`alvoraa_attendance_late_grace_mins`); else 0.

Step 4 is new to the engine path, but only reached when there is no rule set, and the engine does not run for such a company (inferred; the hook checks the rule set, not read line by line). The function should **call** `_employee_flags` / `day_rules_on` for companies with a rule set, not copy it, so the two cannot drift again (that is how ALV-326 / review P2-1 was fixed for the banner).

**Pay flags.**
- Order above: **no pay change** (proven by construction, to be proven by a parity test).
- The ticket comment's order (rule set before shift): **changes pay** wherever a ticked shift grace differs from the rule set's. Needs Surbhi's explicit decision. Not recommended.
- Month page today uses shift grace even when marking is NOT ticked, the engine ignores it. Following the engine means a shift with grace set but marking off now gives the rule set's number on screen. That is display only.

## 3. Frappe's own `late_entry` flag

- **Do not stop writing it** (Frappe HR code, the `hrms` fork, and Desk reports 8 and 10 read it; touching the fork is an architecture call).
- **Stop reading it** for what our own screens show: rows 3, 4, 5, 6. Replace with the function (Python loops in rows 3-5 already carry a shift cache), and for the SQL sum in row 6 use the stored `alvoraa_late_arrival` where the rule set judged the day (`alvoraa_evaluated_on` set), else `late_entry`. The stored flag is exactly what pay used.
- **Is configuration enough? No, honestly.** Setting 6 minutes and ticking marking on DTC's Shift Types would fix new days for everyone **without** a category override, and it is pay-neutral only if each ticked shift already says 6 (else the engine's grace changes and so does pay: check first). It does **not**: fix old Attendance rows (the flag is written once, `shift_type.py` 278), cover category overrides (contract staff with longer grace), fix tenants that rely on the org default, or stop a new shift being created with grace 0. It is a sensible data step alongside the code, not instead of it.

## 4. What changes per tenant (none of this read from live data, so **not checked**)

| Tenant | Pay / reds | Counts and screens |
|---|---|---|
| DTC (rule set ON, grace 6) | **Unchanged** under the recommended order | Month page and trends: days 1-6 min late stop counting as late, if DTC shifts have marking off or grace 0 (the likely cause). Count of "Late arrivals" falls. |
| Grace Drinks | Unchanged (late rules are Server Scripts per notes; not read here) | Same as any tenant, per its settings. Rule set present? **not checked** |
| No rule set | Unchanged (engine does not judge) | Org default now also applies on the today banner; trends follow shift/org grace instead of Frappe's flag. Counts can fall |
| Row 9 (Attendance Deduction) | Unchanged, **not touched** | Words still say "more than N minutes" using its own threshold |

## 5. Seven NFR dimensions

- **Performance**: neutral. Category and rule set are cached docs; shift cache already exists. SQL sum in row 6 swaps one column for another. No new query per row.
- **Security**: neutral. No new endpoint or field exposed (inferred).
- **Reliability**: improves. One answer; today's four can disagree. Risk: stored flag stale if grace edited later (same as pay; say so).
- **Scalability**: neutral. Month and analytics loops stay bounded by the existing windows.
- **Maintainability**: improves. Removes `_shift_grace`/`_grace_source`/`_grace_minutes` duplicates, and the dead `late_grace_mins` payload.
- **Data integrity**: improves for display; **risk** that history counts shift (old Attendance rows keep the Frappe flag; stored flag only where evaluated). No writes or migration.
- **Compliance / privacy**: neutral. No new personal data. A late count that stops overstating lateness is fairer to the employee.

## 6. Tests

Python, in the existing attendance test files, break-tested after commit:
1. **Fails today:** DTC-like (rule set grace 6, shift marking off, grace 0, org default 0, arrival start+4): month `is_late` False, `late_days` 0. Today `attendance_correction.py` 905 gives True.
2. Arrival start+7: late on month, trends, team_days, org_figures, and `alvoraa_late_arrival` = 1 (all agree).
3. Category grace 15 beats shift 6; shift ticked grace 3 beats rule set 6 (pins the pay order).
4. **Pay parity:** for a matrix of configs, function result == `day_rules_on(...)["grace_minutes"]`; and a slip run before/after gives equal reds and quarters.
5. No rule set: shift ticked > org default > 0.
6. JS: the day sheet says "within grace" for an arrival inside the category grace (DOM test list, as in 13b66788).

## 7. Options, smallest first (no-over-engineering ladder)

- **A. Configuration only** (rung 2): DTC Shift Types to 6, marking ticked. Cheapest, but incomplete (section 3) and could change pay if a ticked shift differs. Reject as the only fix.
- **B. One function, used by rows 3, 4, 5 and 2; SQL row 6 via stored flag. Recommended** (rung 3, customisation, about 5 files, no new DocType, field or flag). Leave rows 7-10 alone.
- **C. Also change `hrms` (late_entry writing, attendance score, late rules)**: rejected for now: touches the fork and pay (row 9). Only on Surbhi's word.

Parallel work: `attendance_correction.py` and `portal.js` are hot files; last touches were the punch-fix slices on this branch family. Fetch and read incoming diffs before building. Work board `.claude/work-in-progress.md` **not read**.

## 8. Needs Surbhi

1. **Live checks on DTC** (read only): each Shift Type (`enable_late_entry_marking`, `late_entry_grace_period`); the Rule Set `grace_minutes` and its enabled state; Employee Category `grace_minutes` rows; org default `alvoraa_attendance_late_grace_mins`; Attendance Deduction Rule enabled and `late_threshold_minutes`; count of last month's Attendance where `late_entry` differs from `alvoraa_late_arrival`.
2. Agree the order is the engine's current one (category, shift if ticked, rule set, org), not the ticket comment's. The comment's order moves pay.
3. Row 9 (weekly late deduction, its own threshold): leave alone, or bring under grace? Bringing it in moves pay.
4. Row 8 (appraisal attendance score uses the Frappe flag): follow the new rule, or leave?
5. Is DTC contract staff grace (category) in use? It decides whether configuration alone could ever be enough.
