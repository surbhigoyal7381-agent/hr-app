# ALV-768 - Longest Break setting: implementation notes

Worktree `/Users/mac/hr-app/.claude/worktrees/alv-768-false-break`, branch `slice/alv-768-false-break`, built on origin/dev e6b5af8e (nothing new came in when I fetched on 22 Dec 2026). Local only: nothing pushed or deployed. Owner decision (22 Dec): the ceiling is a setting, default 3 hours.

## What changed (all proven by reading the diff)
| File | What | Rung |
|---|---|---|
| alvoraa_payroll_rule_set.json | new Int field `longest_break_minutes` ("Longest Break (Minutes)"), default 180, right after `break_allowance_minutes`; `modified` bumped to 2026-12-22 16:00 so migrate syncs it | configuration |
| alvoraa_payroll_rule_set.py:76, :92-97, :435-438 | refuses 0, negative, or not above the break allowance; refuses a category allowance not below the limit | one check |
| payroll_rules.py:198 `break_gaps(times, longest=0)`, :215 `split_breaks` | a gap longer than `longest` is left out; 0 keeps every gap (old behaviour) | new code |
| payroll_rules.py:364 (`_worked_percent`), :798, :854, :970 | engine reads the limit (full day and half-day leave); one reason line per dropped gap naming the gap, its minutes and the limit | new code |
| payroll_rules_apply.py:309, :643, :817, :928 | the limit is read once in `prepare` with the rest of the rule set; `judge`, `breaks_by_day` and the day-marks rules take it from the context | wiring |
| day_marks.py:203 | the ladder cuts the same way | wiring |
| tests/test_longest_break_alv768.py | 18 tests | tests |

Not changed: the 2-minute fold, the odd-count hold, the punch-fix form, no flag, no patch, no UI beyond the Desk field. `en.csv` and registration lists: nothing needed (check_app_integrity.py: 1361 checks, OK; the field label and description are in the DocType JSON, and the repo has no label rows for the neighbouring break fields).

## Default on existing rule sets (proven on my own site)
I dropped the column, inserted an old-style rule set row, ran `bench migrate`. First attempt did NOT add the column, because the JSON `modified` was equal to what the site already had (ALV-752 round 3 had set 2026-12-22 12:00). After bumping `modified` to 16:00 the migrate added the column and the old row read **180**. No patch is needed. Trap for later: any next edit to this JSON must bump `modified` again.
Before migrate (new image, old schema) the code reads 0 = no limit = judged exactly as before.

## Query counts
Before and after: unchanged (proven by reading). `prepare` already loads the rule set document; the new value is one more attribute of it. `judge`, `breaks_by_day` and `day_rules_on` add no query. Not measured with a counter.

## Tests (own stack a768-*, site test_site, one stream at a time, `--test-category all`)
New file: 13 pure + 5 DB = 18, all pass. Break-tests (commit first, break, watch fail, restore):
- cut removed from `_worked_percent`: 7 of 13 failed (Shape A, Shape B, stray tap, exact-limit/one-over, limit 120 vs 180, reason text, half-day leave)
- the two validation checks disabled: 2 failed (refusals, category refusal)
- ctx value forced to 0: 1 failed (loaded rule set carries the value)
- `break_gaps` cut removed: 1 failed (screens cut the same way)
- "starts at 180" is proven by the migrate step above, not by a break-test.

Existing suites, after the change: alv328 2+16 OK; alv326 29 OK; alv351 15 OK; alv402 7 OK; alv679 31 OK; test_payroll_rules 87 OK; test_punch_fix_087 134 OK; test_punch_fix_simplify 40 OK; test_punch_dedupe_alv337 26 OK; ALV-752: double_deduction_column 22, slip_attendance_lines 58, _qa 3+20, _qa_round2 7, _qa_round3 ran (see below) OK.
**test_attendance_correction: 151 tests, 14 errors, all "Throttled" in class AManagersWholeTeamOnOnePage.** Same 14 errors with the pre-change code restored (151 tests, 376 s), so they are not caused by this change. Cause of the throttle not investigated.
Not checked: the exact count line for `_qa_round3` (the log shows it OK, I did not copy the number).

## The seven NFR verdicts (against the code as written)
Performance neutral (one comparison per break pair). Security neutral (no endpoint; field edited by the same role as the neighbouring fields; permission not touched). Reliability improves (an app tap near a machine scan no longer costs the day). Scalability neutral. Maintainability neutral (one function shared by all callers; three copies of the fold rule remain, untouched). Data integrity improves with one caution: stored Attendance verdicts do not move until judged again (submit, Reprocess with preview, or the live salary report), so a live report can differ from a stored figure for an un-repaired old day. Compliance/privacy neutral (the reason line carries clock times and minutes, no names).

## Known gaps
- Shape A's first-day hold (3 punches) is unchanged by design.
- A real out-and-back longer than the limit is not charged (owner's choice of 3 hours; Q2 about split shifts still unanswered).
- Read-only count on DTC production of even-count days with a gap over 180 minutes: not run (needs the owner's yes).
- Not browser-tested: the Desk field display.

## Round 2 (review SHIP WITH FIXES: M1, m1, m2, nit)
- **M1 proven fixed.** `daily_attendance_workings.py` (Break column, and so the total row) now cuts with `split_breaks(gaps, ctx["longest_break"])[0]`. Every reader of gaps / break minutes, found by grepping `break_gaps`, `minutes_on_break`, `_punches(`, `break_minutes`, `break_over`, `gaps` in py, js, html, json:
  | Reader | Status |
  |---|---|
  | engine, full and half day (`_worked_percent`) | cut |
  | `judge` | passes the limit |
  | `breaks_by_day` (portal break, analytics, correction screen) | cut |
  | day-marks ladder (`day_marks.py:203`) | cut |
  | Daily Attendance Workings report | cut now (was not) |
  | salary working report / slip / ALV-752 lines | read the verdict from `judge`, no gap logic of their own (inferred from reading) |
  | portal.js | only shows `break_minutes` / `break_over` it is sent |
  | other `_punches` callers (leave_rules, held_day, onload) | read the count only |
  No "monthly sheet" with its own break arithmetic found by grep (not checked beyond grep).
- **m1 wording.** Reason line now: "A gap of N minutes between punches (HH:MM to HH:MM) is longer than the M minute limit, so it is not counted as a break." Help text: "A gap between two punches longer than this is not counted as a break. Other breaks are still counted. Must be more than the break allowance." No en.csv rows exist for this DocType's field texts or the engine's reason lines (grep of translations/ found none), so nothing to update there. JSON `modified` bumped again (18:00) so migrate re-syncs the new description; a migrate on my site ran clean.
- **m2 wiring tests**, DB-backed, DTC-shaped day (shift 10:00-18:00, 09:48:31 / 09:51:12 / 18:05 / 18:10): `judge`, `breaks_by_day`, the day-marks ladder and the report each get one test. Break-test (commit first, remove the limit from all four callers at once): exactly those 4 tests failed, the other 18 passed; restored. The report test also asserts the report's Break and total agree with the verdict (100%) and with the portal figure.
- **Nit:** `if not longest or longest <= 0` is now `if not longest`. Agreed redundant: validation refuses negatives. Not done, as instructed: M2 (long real absence) and M3 (mis-paired lunch).
- **Runs (own stack, one stream), all OK, no failures:** new file 17 + 5; test_payroll_rules 87; test_daily_workings_alv358 6 + 23; ALV-752: double_deduction 22, slip_attendance_lines 58, _qa 3 + 20, _qa_round2 7, _qa_round3 10; alv328 2 + 16; alv326 29; test_day_marks 50 + 2. check_app_integrity: OK.

## Round 3 (QA D1 and ruff)
- **D1 fixed (proven).** `alvoraa_payroll_rule_set.py`: the new checks and the `cint` of the field run only where `frappe.db.has_column("Alvoraa Payroll Rule Set", "longest_break_minutes")` is true (helper `_has_longest_break`, three uses). A save after deploy and before migrate behaves as before. New test `test_alv768_a_save_before_migrate_behaves_as_before` (no attribute, column reported missing): break-tested by making the helper return True; it failed, then restored.
- **Ruff 0.6.9:** `payroll_rules.py` back to 45 hits, the same as base (the reason line is now an f-string; its wording is unchanged).
- **Runs** (own stack, one stream, `throttle_user_limit` 1000 written as a number; the CLI `set-config` wrote it as the string "1000", which crashes user creation with a TypeError, so set it in site_config.json): test_longest_break_alv768 17 + 6 OK; _qa 23 OK; _qa_pay 4 OK; test_payroll_rules 87 OK.
