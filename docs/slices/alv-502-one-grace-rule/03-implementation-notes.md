# ALV-502: one grace rule. Implementation notes

Worktree `.claude/worktrees/alv-502-grace`, branch `slice/alv-502-grace`, rebased on `origin/dev` 0efd95b6. Local only. Not pushed. Risk tier 1 (pay in reach). Approved by Surbhi, 30 Nov 2026: "go ahead using the engine's order".

**What came in on rebase:** only CI files (ALV-484 apt retry, ALV-501 docs-only pushes skip heavy CI, `scripts/ci_test_part.py`, timings). No application code. The impact-analysis commit was already on dev and dropped as a duplicate.

## What was built (rung: new code, no new DocType, field, flag or hrms edit)

| File | Change |
|---|---|
| `payroll_rules_apply.py` | New `shift_grace_of(row)` (ticked shift -> its number, else None), `_pick_grace(category, shift, default)` (THE rule, returns minutes and source), `grace_for(employee, shift_row, rule_set, ctx)` (no-rule-set branch: shift number counts even unticked, Surbhi 30 Nov), `grace_resolver(employees)` -> `resolve(employee, shift_row)` (one rule set and `prepare` per company, one answer per employee and shift). The engine's three grace lines in `_employee_flags` now call `_pick_grace`, and the shift table uses `shift_grace_of`. Same answers as before (see parity). |
| `attendance_correction.py` | Month page `grace_mins`, `grace_source`, `is_late` use `grace_resolver`. `_shift_grace` and `_grace_source` deleted. `team_days` `late` uses `late_on`. Sources "category" and "rule set" are worded as the organisation's (the sheet only has "shift" or "organisation"). |
| `attendance_analytics.py` | New `late_on(row, ...)`: late if the real in-time is past shift start plus grace, anchored to the attendance date (night shifts right); Frappe's `late_entry` only where the row cannot be judged (no in-time or no shift start). Used by trends and the person view. `_shift_grace` deleted; `_shift_row` also reads `enable_late_entry_marking`. |
| `day_marks.py` | No-rule-set banner path uses `grace_for` (the shift's number, else the organisation default). `_grace_minutes` deleted. |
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

**Surbhi's decision, 30 Nov 2026 (replaces my first version, which ignored an unticked shift on screens):** for a tenant with NO rule set, a shift's grace number counts on screens even when Enable Late Entry Marking is unticked. That is today's display, kept on purpose. Screens only. The pay engine (which runs only with a rule set) still ignores an unticked shift. With a rule set the order is exactly the engine's: category, shift if ticked, rule set.

- Code: `grace_for(employee, shift_row, rule_set, ctx)` has a separate no-rule-set branch (shift number if above 0, else the organisation default), with a one-line comment naming the decision. The rule-set branch is unchanged. `_pick_grace`, and so the pay engine, are untouched by this step.
- Tests: the three `test_late_minutes_017` grace tests are back to their original conditions (shift number set, box unticked) and call `grace_for`. New: no rule set, shift grace 6, box unticked, 4 minutes late: not late on the month page (`test_alv502_no_rule_set_shift_grace_six_box_unticked_four_minutes_is_not_late`). New: with a rule set an unticked shift still says nothing. Pay parity tests unchanged and green.
- **Break test:** the no-rule-set branch was made to use only a ticked shift: the new test failed ("0 != 6") and so did `test_the_shifts_own_grace_wins_when_it_is_set` ("30 != 15"). Restored; tree clean.
- Net effect for no-rule-set tenants: no change to what screens showed before for shift grace; the organisation default now also reaches People trends and team lists, which used Frappe's flag before. Their late counts there can differ from before.
- DTC (rule set on): days inside 6 minutes stop counting as late where the shift sets no ticked grace.

## Follow-ups (out of scope, not changed)

- Weekly late deduction `hrms/.../late_rules.py`: its own `late_threshold_minutes`; moves pay.
- Appraisal attendance score `hrms/.../attendance_score.py` counts Frappe's `late_entry`.
- Frappe Desk reports and the "Late Entry (This Month)" card read `late_entry`.
- Old Attendance rows keep Frappe's `late_entry`; only a re-run changes it.
- Night-shift arithmetic on the month page (`_day`) still compares clock times; trends is date-anchored.
- `late_grace_mins` payload is dead and shows only the org default.
- `day_marks` finds the rule set without `enabled=1`; `rule_set_for` requires it. Not touched.

## Final runs (own stack, new site, one module at a time, after Surbhi's 30 Nov decision)

OK: new module 15 tests; `test_late_minutes_017` 4+26; `test_payroll_rules` 87; `test_attendance_analytics` 17; `test_attendance_correction` 148+19; DOM runner 33 files, 0 failed; `check_app_integrity.py` 1083 checks OK; `check_undefined_js.js` none. ruff not installed on this Mac (lint not run). Full suite not run (CI).

`test_attendance_correction` first showed 148 setUp errors: `test_late_minutes_017` leaves a committed Holiday List Assignment ("LM Test Holidays 017") on the site, and the correction tests then hit `DuplicateAssignment`. Site pollution from module order on my own throwaway site, not this change: after deleting that row, 148 OK. (Earlier pass of the same module on the first stack, run in a different order, also green.) Earlier modules from the first round (payroll_flags, payroll_reprocess, day_marks, org_figures_012, people_trends_090, one_rule_alv355) were green before the no-rule-set edit; that edit touches only `grace_for`'s no-rule-set branch and its callers' arguments, and the day_marks and analytics modules above exercise those callers. Those six were not re-run after the edit.


## Fix round, 1 Dec 2026 (reviewer 05-review.md, tester 04-test-report.md)

Rebased on origin/dev bb9918dc (ALV-498, `employee_field_rights.py`, no shared file). Local only.

1. **Reviewer P2, one query per person for the category:** `grace_resolver` now reads every employee's category in ONE query per company (`_category_values`) and passes it to `grace_for`. Test: `test_trends_and_team_days_cost_the_same_for_three_people_and_thirty` (3 against 30 people, `_analyse` and `team_days`, equal counts after caches are warm). Break: category read per person again: "38 != 11", fails. No cache.
2. **Tester D1, HR home figure:** `attendance_figures` late is still ONE query. Where the engine judged the day its stored verdict stands; otherwise the in-time is compared with the shift's grace number (unticked too), then the organisation default, to the minute. `test_home_figure_follows_the_shifts_grace_without_a_rule_set` is now an ordinary passing test. Break (SQL branch off): "0 != 1", fails. **Known gap:** a company WITH a rule set, on a day the engine never judged, is read without the rule-set grace. I first built it as a second Python read through `late_on` (exact), but `test_counts_are_fixed` caps the figure at 8 queries, so it went back into the one query.
3. **Reviewer P3 / D2:** `team_days` passes the employee's default shift to `late_on`. Test `test_team_days_and_person_judge_a_row_with_no_shift_by_the_default_shift` calls `team_days` and `person()`. Break (default shift off): fails.
4. **Reviewer P3 / D3:** `day_marks` finds the rule set with `enabled: 1`. Test `test_a_disabled_rule_set_does_not_set_the_banners_grace`. Break: "'09:36' != '09:30'", fails. The old `test_day_marks` fixture made its rule set with `enabled: 0`; it is now `1` (the 12 tests that depended on a disabled rule set drawing the banner).
5. **Reviewer P4, org_figures late:** kept, because D1's fix needs it. It still has no production reader (both callers pass `detail=False`).

### Tests, own stack `alv502fix-*` (own site, one module at a time)

OK: new module 18; tester's module 10 (was 9 + 1 expected failure); `test_payroll_rules` 87; `test_day_marks` 50+2; `test_people_trends_090` 68+3; `test_org_figures_012` 18; `test_attendance_analytics` 17; pay parity (2 tests) green again after the changes; DOM runner 33 files, 0 failed; `check_app_integrity.py` OK; undefined-JS check none.

`test_attendance_correction`: 148+19, **one failure**, `test_a_blank_joining_date_gives_no_exception_and_does_not_crash`. It passed on 30 Nov and fails today (1 Dec) with the same code: it asserts an old day shows in the month's own days, but on the 1st the month is December and the oldest allowed day (28 Nov) is not in it. A month-start date dependence, not the grace code; not touched, should be a ticket. The same module was 148 OK on 30 Nov at the commit before this round (not re-run on that commit).

SQL deletes: none this round. (Earlier round, own throwaway site only: `frappe.db.delete("Holiday List Assignment")`, to clear the row `test_late_minutes_017` leaves behind.)
