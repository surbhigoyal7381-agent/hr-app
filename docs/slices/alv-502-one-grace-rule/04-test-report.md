# ALV-502 one grace rule: test report

Tester: test automation engineer, independent of the author. 30 Nov 2026. Risk tier 1 (pay in reach).
Code under test: worktree `.claude/worktrees/alv-502-grace`, branch `slice/alv-502-grace`, commits c4bf05cd, 0599df2b, 81da8692, f64774ab (merge base a33888b9). Origin/dev is one commit ahead (bb9918dc ALV-498, unrelated, not merged in).
Site: own stack `alv502t-*` (db, redis, bench; own network and volume), fresh `test_site` built the CI way (erpnext, hrms, alvoraa_portal, alvoraa_goals, crm), schema from this branch's code, image `alvoraa-app:dev-52f54cf`. One module at a time. The stack and the scratch worktree are removed. No hrlocal-* or other session's container was touched. **No SQL delete was run anywhere.**

## Verdict: Pass with known defects

Pay did not move. The rule is applied as approved on five of six screens in every case tested. One screen (HR home "late" figure) does not follow the rule for a company with no rule set. No P0, no P1.

## Defects

| # | Severity | What | Where / how to see it |
|---|---|---|---|
| D1 | **P2** (display only, no pay, no-rule-set tenants only) | HR home "late" figure ignores the shift's grace when the shift is unticked and the company has no rule set. 7 minutes late, shift grace 6 unticked, no rule set: month page and People trends say late, home says 0. And 4 minutes late with Frappe's flag set says late on home, not late elsewhere. Cause: `org_figures.py` reads the engine's stored verdict only where `alvoraa_evaluated_on` is set, which never happens without a rule set, so it falls back to Frappe's flag, which knows only a ticked shift. The implementation notes say "else `late_entry`", so it is known, but it contradicts Surbhi's no-rule-set decision for "HR home figures". | `test_DEFECT_home_figure_follows_the_shifts_grace_without_a_rule_set` (marked expected failure; remove the marker when fixed). Owner: engineer. |
| D2 | P3 | `team_days` calls `late_on` without a default shift, so an Attendance row with no shift is judged by Frappe's flag, not the rule. Month page and trends do pass the employee's default shift. Read from code, not tested. | `attendance_correction.py` team_days, the `late_on(r, shift_cache, grace_of)` call |
| D3 | P4 | `day_marks.marks_today` finds the rule set without `enabled=1`; `rule_set_for` requires it. Already in the engineer's follow-ups. Not touched. | `day_marks.py` |

## Site-pollution flaw (not fixed, as asked)

- Confirmed the cause: after `test_late_minutes_017` finishes, a committed Holiday List Assignment (`LM Test Holidays 017`, for the site's company) is left on the site. Read from the database.
- **Not reproduced as a failure.** With that row on the site, I ran two `test_attendance_correction` tests that go through `CorrectionCase.setUp` (`test_a_clean_pair_is_not_called_out`, `test_it_is_your_own_month_and_nobody_elses`). Both passed. I did NOT run the whole module after 017 (about 14 minutes), so the engineer's "148 setUp errors" is neither confirmed nor ruled out. I ran the full module BEFORE 017: 148 OK.
- On clean origin/dev: **not checked.** 017's fixture code is not changed by this slice beyond three grace tests, so the leak is probably older; that is inference only.
- Leak is real either way (a committed row survives the module). Log as test debt, P3.

## Commands run (all `bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.<module>`, one at a time)

| Module | Result (my run) |
|---|---|
| test_grace_one_rule_alv502 (engineer's) | 15 tests, OK |
| test_grace_independent_alv502 (mine, new) | 10 tests, OK, 1 expected failure (D1) |
| test_payroll_flags | 16 OK |
| test_payroll_reprocess | 12 OK |
| test_day_marks | 50 OK + 2 OK (two batch summaries, both read) |
| test_org_figures_012 | 18 OK |
| test_people_trends_090 | 68 OK + 3 OK (two batches, both read) |
| test_one_rule_alv355 | 9 OK |
| test_attendance_analytics | 17 OK |
| test_attendance_correction | 148 OK + 19 OK (two batches), run before 017 |
| test_late_minutes_017 | 4 OK + 26 OK |
| DOM runner `node scripts/run_dom_tests.js` | 33 files run, 0 not run, 0 failed (includes the three ALV-502 lines in next_time_pay_test.js) |

Not run: the full suite (CI does that), `check_app_integrity.py`, lint, hrms app tests, any run on a real browser. The JS flow was checked by the DOM runner only, not walked in a browser.

## Coverage against the brief

| # | Requirement | Tests | Result |
|---|---|---|---|
| 1 | Rule set 6, shift unticked, 4 min late: not late on month page, month total, trends, team days, HR home, banner; agrees with `alvoraa_late_arrival`. 7 min late: late everywhere | `TheDtcCase` (2) in mine; engineer's `test_four_minutes_late_inside...`, `test_seven_minutes...`, `test_the_screen_and_the_pay_engine_agree_on_every_arrival` (15 arrivals) | Pass. Each case asks all six answers at once (`assertAll`). Banner answers "on time until 09:36". |
| 2 | Category 10, rule set 6, 8 min: not late everywhere | `test_category_10_over_rule_set_6...`, control `test_same_eight_minutes_for_a_permanent...` (late), and `test_category_10_beats_a_ticked_shift_of_3...` | Pass |
| 3 | Ticked shift 3, rule set 6, 4 min: late on screen and pay, agree | `ATickedShift` | Pass |
| 4 | No rule set, unticked shift 6, 4 min: not late; no shift grace: org default | `NoRuleSet` (2): month, trends, team, banner | Pass. **Home figure does not follow (D1).** |
| 5 | Pay parity before and after | Scratch test, not committed. Same fixture run on the merge-base tree and on this branch: 80 days (Permanent and Contract, 5 shift settings, 8 arrival times, rule set 6, category 10, late-quarter 30). Every stored pay field (held, percent, slab quarters, extra quarters, doubled, reds, greens, late, early, why) compared | **Identical, 80 of 80.** In the data: 41 late days, 31 with a red, 10 with slab quarters. Payslip itself not run; reds and quarters are what the slip reads (inference). |
| 6 | Permissions | `test_an_employee_sees_only_their_own_month_and_a_manager_only_reports`: manager's team list holds the report and not a peer; manager naming the peer is refused (PermissionError); employee with no reports gets nobody and cannot open a peer's month | Pass. Pins existing behaviour; the slice adds no endpoint, field or filter (read from the diff). CXO and cross-company not tested here: the slice changes no scope code. |
| 7 | JS "within grace" | DOM runner; ALV-502 lines pass | Pass |

## Break tests (each broken, run, restored; tree clean afterwards, checked with `git status`)

Committed first (cbc3931e, then the next commit). Each break was made by editing the file and restoring it with `git checkout -- <path>`.

| Break | My module | Result |
|---|---|---|
| B1 `late_on` ignores grace | 4 fail | caught |
| B2 month page grace forced to 0 | 4 fail | caught |
| B3 shift before category in `_pick_grace` | first time **0 fail (a gap in my tests)**; added the category-over-ticked-shift test; second time 1 fails | caught after the fix |
| B4 no-rule-set branch ignores an unticked shift's number | 1 fails | caught |
| B5 banner grace forced to 0 | 7 fail | caught |
| B6 home figure back on Frappe's flag | 5 fail | caught |
| JS: grace row names the shift, not the company | DOM: 1 fails (33 run, 1 failed) | caught |
| Parity harness itself: B3 applied, rerun, compared with before | differs in 14 of 80 days | harness can fail |

The permission test was not break-tested: breaking it means editing permission code that this slice does not touch.

## Extra cases beyond the brief

All six surfaces in one assertion per case, so a single screen cannot drift. The control (same 8 minutes, no category = late) proves the category test passes because of the category. Category over a ticked shift.

## Not automated (human checklist)

- DTC live data: each Shift Type's `enable_late_entry_marking` and `late_entry_grace_period`. If a ticked shift differs from 6 DTC's pay engine already uses that number, independent of this code (engineer's note). Needs a read-only look by Surbhi's team before release. Not checked by me.
- A look at the month page and HR home on a real browser for one DTC-like and one no-rule-set tenant.
- Re-run of old days: Frappe's stored flag and the engine's stored verdict keep the grace they were judged with until re-evaluated, so counts on old days can differ from the live month page.
- Performance at DTC volume (about 450 key reads in trends): not measured.

## Clean-up note

Committed by path in this worktree: `alvoraa_portal/alvoraa_portal/tests/test_grace_independent_alv502.py` (two commits) and this report. Nothing pushed.
