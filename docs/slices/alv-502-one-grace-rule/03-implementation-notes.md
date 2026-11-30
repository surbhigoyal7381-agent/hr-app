# ALV-502: one grace rule. Implementation notes

Worktree `.claude/worktrees/alv-502-grace`, branch `slice/alv-502-grace`, rebased on `origin/dev` 0efd95b6. Local only. Not pushed. Risk tier 1 (pay in reach). Approved by Surbhi, 30 Nov 2026: "go ahead using the engine's order".

**What came in on rebase:** only CI files (ALV-484 apt retry, ALV-501 docs-only pushes skip heavy CI, `scripts/ci_test_part.py`, timings). No application code. The impact-analysis commit was already on dev and dropped as a duplicate.

## What was built (rung: new code, no new DocType, field, flag or hrms edit)

| File | Change |
|---|---|
| `payroll_rules_apply.py` | New `shift_grace_of(row)` (ticked shift -> its number, else None), `_pick_grace(category, shift, default)` (THE rule, returns minutes and source), `grace_for(employee, shift_grace, rule_set, ctx)`, `grace_resolver(employees)` (one rule set and `prepare` per company, one answer per employee and shift). The engine's three grace lines in `_employee_flags` now call `_pick_grace`, and the shift table uses `shift_grace_of`. Same answers as before (see parity). |
| `attendance_correction.py` | Month page `grace_mins`, `grace_source`, `is_late` use `grace_resolver`. `_shift_grace` and `_grace_source` deleted. `team_days` `late` uses `late_on`. Sources "category" and "rule set" are worded as the organisation's (the sheet only has "shift" or "organisation"). |
| `attendance_analytics.py` | New `late_on(row, ...)`: late if the real in-time is past shift start plus grace, anchored to the attendance date (night shifts right); Frappe's `late_entry` only where the row cannot be judged (no in-time or no shift start). Used by trends and the person view. `_shift_grace` deleted; `_shift_row` also reads `enable_late_entry_marking`. |
| `day_marks.py` | No-rule-set banner path uses `grace_for` (shift if ticked, else organisation default). `_grace_minutes` deleted. |
| `org_figures.py` | HR home "late" reads the pay engine's stored `alvoraa_late_arrival` where the engine judged the day (`alvoraa_evaluated_on` set), else `late_entry`. Same SQL query. |
| tests | `test_grace_one_rule_alv502.py` (14), three grace tests in `test_late_minutes_017.py` rewritten, one DOM case in `next_time_pay_test.js`. |

Kept as is: Frappe's `late_entry` is still written (shift_type, punch_fix, held_day). The dead `late_grace_mins` payload (org default only, no JS reads it) is left alone.

## Acceptance

- One function, engine order, pay unchanged: `_pick_grace`; `PayDoesNotMove` compares it with the old three lines for 60 combinations, and `grace_for` with `day_rules_on` for ticked and unticked shifts and category.
- Month page agrees with the pay engine's stored verdict on 15 arrivals across three shift settings.
- DTC-like case (rule set 6, shift unticked, 4 minutes late): not late on the month page, not counted in the month total.

## Tests run (own stack `alv502-*`, site test_site, one module at a time)

- `test_grace_one_rule_alv502`: 14 OK (49 s).
- **Fails today, for the right reason:** old `attendance_correction`, `attendance_analytics`, `org_figures` under the new tests: ticket test "0 != 6", trends "2 != 1", screen vs pay disagree. Other failures there were missing-name errors, expected.
- **Break tests** (each broken, failed, restored; tree clean afterwards): shift before category (parity and precedence fail); no organisation default without a rule set (2 fail); `late_on` ignoring grace (trends and team fail); home figure back on Frappe's flag (trends/home fail); month page grace forced to 0 (ticket and screen-vs-pay fail). DOM: org-name branch broken, "grace row names the company" fails (68/1), restored 69/0.
- DOM runner, all 33 files: 0 failed.
- Neighbours: see the end of this file.

## Seven dimensions, against the code written

| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral to slightly worse | Month page: one `prepare` (about 4 queries) plus one category read per shift. Trends: one `prepare` per company and one category read per employee and shift (about 450 simple key reads at DTC size, not measured). Home figure: same SQL. |
| Security | neutral | No endpoint, field or visibility added. Same permission paths. |
| Reliability | improves | One decision point for pay and screens. Fallback to Frappe's flag where a row cannot be judged. |
| Scalability | neutral | Bounded by existing windows; memoised per employee and shift. |
| Maintainability | improves | Three copies of the grace rule deleted. |
| Data integrity | improves, one limit | No writes. Home figure uses the stored verdict, which keeps the grace it was judged with until the day is re-evaluated. Month page and trends use the live grace. After a grace edit they can differ on old days until re-evaluation. |
| Compliance / privacy | neutral | No new personal data. |

## DTC's data change on 30 Nov (read this)

Surbhi set a grace on DTC's production Shift Types herself. Not known: whether "Enable Late Entry Marking" is ticked, or the number. The code is correct in both cases (tested: ticked and unticked, equal and different from the rule set).

What it means under the engine's order, which **already applied before this change**:
- Box unticked: the shift number is ignored by the engine and by the screens. Rule set 6 stands. No effect.
- Box ticked and number = 6: no pay change.
- **Box ticked and number differs from the rule set's 6: DTC's pay engine now uses that number for new or re-judged days (red marks, late quarters). Pay moves, from the data change, before and independent of this code.** Past days keep their stored verdict until re-judged.
- Box ticked and number 0: no grace at all for that shift. A one-minute lateness becomes a red mark.

Needs a read on live data: each DTC Shift Type's `enable_late_entry_marking` and `late_entry_grace_period`.

## Behaviour changes to know about

1. **No-rule-set tenants:** a shift with a grace number but the box unticked used to count on the month page. It no longer does (the pay engine never did). Their late counts can rise. No pay effect (no engine). Three tests in `test_late_minutes_017` were rewritten to tick the box.
2. DTC (rule set on): days inside 6 minutes stop counting as late on the month page, trends, team lists and home figure, where the shift sets no grace.

## Follow-ups (out of scope, not changed)

- Weekly late deduction `hrms/.../late_rules.py`: its own `late_threshold_minutes`; moves pay.
- Appraisal attendance score `hrms/.../attendance_score.py` counts Frappe's `late_entry`.
- Frappe Desk reports and the "Late Entry (This Month)" card read `late_entry`.
- Old Attendance rows keep Frappe's `late_entry`; only a re-run changes it.
- Night-shift arithmetic on the month page (`_day`) still compares clock times; trends is date-anchored.
- `late_grace_mins` payload is dead and shows only the org default.
- `day_marks` finds the rule set without `enabled=1`; `rule_set_for` requires it. Not touched.

## Neighbour modules (own stack, one at a time, after the change)

OK: `test_payroll_rules` 87, `test_day_marks` 50+2, `test_payroll_flags` 16, `test_payroll_reprocess` 12, `test_late_minutes_017` 4+26, `test_attendance_analytics` 17, `test_org_figures_012` 18, `test_people_trends_090` 68+3, `test_one_rule_alv355` 9, `test_attendance_correction` 148+19. The first run of `test_attendance_correction` showed 17 "Throttled" errors: my site lacked `throttle_user_limit 1000` (CI sets it). Set it, re-ran: all green. `check_app_integrity.py` OK, `check_undefined_js.js` none. ruff is not installed on this Mac, so lint was not run (not checked). Full suite not run (Docker 7.75 GB limit; CI does it).
