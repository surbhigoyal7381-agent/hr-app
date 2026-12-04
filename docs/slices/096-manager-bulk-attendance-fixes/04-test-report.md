# 096 test report (step 4). Verdict: FAIL, two acceptance criteria not met

Risk tier: 1. Local only. Nothing pushed, deployed, migrated or built on any shared bench. Feature code was not touched.

## Where and on what

- Worktree `.claude/worktrees/096-manager-bulk-attendance-fixes`, branch `slice/096-manager-bulk-attendance-fixes`. My commit: `82d28457` on top of `ba602263`.
- Stack: the builder's own containers `alv096-bench`, `alv096-db`, `alv096-redis` (restarted by me, stopped at the end). Site `test_site`, schema from this worktree's code. **I installed the `alvoraa_goals` app on that site and copied the repo `scripts/` folder into the container** (both inside my own throw-away stack) so the two neighbours the builder could not prove could run.
- One run at a time. `hrlocal-bench` was up (not mine) and was not used.

## Bad news first

| # | Finding | Severity | Where | Failing test |
|---|---|---|---|---|
| D1 | **AC-19 last sentence is not built.** A range whose days are all days off is refused at filing with Frappe's own table (`[['Date','Reason','Action'],['2026-11-25','Holiday','Skip'],...]`), not "Every day from 12 to 16 Nov is a day off or leave, so there is nothing to fix." The sentence is not in the code (grep found none). Thrown by stock `validate_no_attendance_to_create`, reached through `raise_for_report` -> `doc.insert()` (`attendance_correction.py` ~2740; override at `overrides/attendance_request.py:46`). | P1 (an AC fails) | filing path | `test_bulk_fix_096_qa.TestApprovingARange.test_a_range_where_every_day_is_a_day_off_is_refused_in_words` (red, on purpose) |
| D2 | **AC-48 "no answer in 10 seconds" is not true.** `bkSend` calls `gpFetch(...send_bulk...)` with no `{lostAnswerHandled: true}` (`portal.js:18353`), so for a write there is no timer. A send that hangs shows "Sending..." until the browser or nginx gives up (nginx 120 s, read from git). The lost-answer path only runs when the fetch fails. The 086 Held view does the same (`portal.js:18097`), so this copies 086. The button stays off, so no double send. Control in the test: the same hanging call with `lostAnswerHandled` IS cut at the shortened limit. | P2 (UX; an AC is literally not met) | `portal.js:18353` | last check in `portal_bulk_fix_096_qa_test.js` (red, on purpose) |
| D3 | **OPS-17 / AC-65 budget missed, re-measured by me:** 50 people x 7 days = **8,299 queries, 8.71 s** (budget under 300 queries and under 2 s). The read of the list for 50 people: 4 queries, 0.014 s. The builder had 7,952 and 9.8 s. Same order. Surbhi decides: keep 50 and about 9 s, or lower the cap. | P2, a decision | `send_bulk` | measured with a throw-away test, not committed |
| D4 | Inferred from reading, not run: (a) `held_team.py:414-417` marks a second row for the same person "Already waiting with HR" even when the first row was refused and nothing was filed, so the sentence can be false. (b) `portal.js:18328,18347` sends the first 50 in the order of ticking, not the order on the page (AC-39 assumed page order, marked ASSUMPTION in the spec). | P3 | | none |

I also found two **hollow assertions in the builder's file** (cannot fail, fixture shaped to pass): `test_bulk_fix_096.py:~253` `assertEqual(out["held_count"], held_team.held_days(...)["total"] if False else 1)` and `:~337` `assertIn(..., X if "already has" in ... else "already has a request waiting")`. P4, test debt. I did not edit the builder's file.

## What I ran (all on my own stack)

| Command | Result |
|---|---|
| `bench --site test_site run-tests --module alvoraa_portal.tests.test_bulk_fix_096_qa` (final) | **19 tests, 18 pass, 1 fail** (the 1 is D1, red on purpose) |
| `... --module alvoraa_portal.tests.test_bulk_fix_096` (builder's, with goals app installed) | **37 tests OK** (730 s) |
| `... --module alvoraa_portal.tests.test_held_day_085` (with `scripts/`) | **45 tests OK** (builder: 6 failures only for the missing folder; now proven) |
| `... --module alvoraa_portal.tests.test_portal_security_010` (with goals app) | **45 tests OK, second batch 5 tests OK** (builder: 13 errors only for the missing app; now proven) |
| `node scripts/run_dom_tests.js` (full, after the python runs) | **37 run, 0 not run, 1 failed** (only the D2 check) |
| `node alvoraa_portal/tests/portal_bulk_fix_096_qa_test.js <page>` | 11 passed, 1 failed (D2) |

I did NOT re-run 086, 087, simplify, 430, attendance_correction, 088, 045, 490 or the full suite: I changed no feature code since the builder's green runs, and the Docker VM is 7.75 GB. Their numbers are the builder's, not mine.

## Break-tests (each new test shown to fail for the right reason)

Done in-process with a script on stdin (`BREAK=... TEST=...`), no file touched. Same test, fix switched off:

| Test | What I switched off | Fails with |
|---|---|---|
| 50-row fault keeps good rows | per-row `frappe.db.commit` during `send_bulk` | `0 != 1` (rows lost after a rollback) |
| Approval writes no day off or leave day | stock `should_mark_attendance` forced True | "a holiday was written" |
| Each bad row refused alone | `_range_rules` | 8-day row filed: `(1, 7)` not met |
| Filing window | `_refuse_outside_filing_window` | "not raised" |
| Query stays with HR | `_hr_in_scope` leaks to the manager and a peer | marker found in the manager's ToDo list |
| No reports files nothing | `_team` returns everyone | the row is filed |
| Manager switch off | `manager_on_behalf_on` forced True | "not raised" |
| Leaver not filed | `_reports_to` adds Left people | leaver listed |
| HR role keeps the Confirm | `_filed_by_hr` forced False | `0 != 1 : HR User` |
| Manager cannot edit or delete | `_refuse_edit_by_others` and `refuse_delete_by_others` | "not raised : to_date" (my first break, `check_permission`, did NOT fail it: so that was not the control, and I changed the break, not the test) |
| Employee never sees the batch line | `_without_batch_line` | "One of 2" in the employee's data |
| 11th send refused over HTTP | `_limited` limit raised to 100000, module reloaded | `200 == 200` (the 11th was served) |
| DOM: 50 cap | `.slice(0, 50)` removed in `bkSend` | "POST holds 50 different people" fails |
| DOM: double press | `if (bk.sending) return` removed | "one POST (2)" fails |

Not break-tested: the guest, GET and no-token refusals in `test_a_guest_a_get...` (they pass with Frappe's own checks and I had no in-process way to remove those), the 500-character edge, the filing-manager `Left` test, the `test_the_send_is_post_only...` pins. Label: **passes, fail-for-the-right-reason not shown**.

## A leak I made and fixed

My first run left `alvoraa_manager_filing_window_days = 5` on the site: the send commits, and the build's own cleanup rolls back, so a plain restore was lost. It failed six later tests until I found it. Fixed with `keep_default()` (rollback, restore, commit). I also reset the value on the site by hand. Proven: the final run is green for those tests.

## Coverage: every AC to a test

B = builder's `test_bulk_fix_096.py`, Q = my `test_bulk_fix_096_qa.py`, D = builder's DOM file, D2 = my DOM file. "gap" = no automated proof.

| AC | Proof |
|---|---|
| 1-6, 9, 12 (Last day box, words, limits) | D |
| 7 (double press, one POST) | D2 for the several-people send; **gap** for the month-page form |
| 8, 10, 11 (banner after send, overlap before send, offline on the month form) | **gap** (D2 covers offline for the several-people view only) |
| 13, 14, 16, 17, 18, 20, 21 (Q3), 22 | B `TestRangeRules` |
| 15 filing window, run and row | Q `TestTheFilingWindow` |
| 19 approval day by day, nothing written to a holiday or leave day, nothing goes down | Q `TestApprovingARange` (one tenant shape: the employee's own list). **Gap:** the DTC shape where the shift's list gives the weekly off. **D1 fails** the all-days-off sentence |
| 23, 55 scope (deep, other boss, self, made-up id, leaver) | B + Q `TestWhoIsAskingAndWhere`. Not separately tested: same-name person in a second company |
| 24 reason (empty refused, 500 cut) | B + Q (500 goes with its batch line, 501 refused). **Gap:** blank-line collapse |
| 25-30 list rules and shape | B `TestTheList` |
| 31 (paging 400 people) | **gap** |
| 32, 66 never cached | B (source check) + Q (no public Cache-Control over HTTP) |
| 33-38, 41-46 several-people screen | D |
| 39 (50 at most) , 47 (offline), 48 (lost answer) , 49 | D2. **48 as written fails: D2/D2** |
| 40, 101 (nothing in storage) | D, D2 (storage checked after typing and after a send; logout-Back not checked) |
| 51 GET, guest, CSRF, over real HTTP | Q `TestTheDoorsOverHttp` |
| 52 (11th send refused) | Q over HTTP (this closes the builder's "pin only" gap) |
| 53 | B + Q (51 rows, bad shapes) |
| 54 | B |
| 56, 57, 59 | B |
| 58 (each row through the rules) | Q `TestEveryRowIsHeldToTheRules` (8 kinds in one send) |
| 60 (lock, order) | B. **Gap:** two real threads at once (cannot be done in-process) |
| 61 (replay) | B (sequential replay). Lost answer reload: D2 |
| 62 (N = rows sent) | B + Q (N=50) |
| 63, 64, 99 | B + Q (response keys; one Error Log, no marker; DB tables). **Gap:** `logs/*.log` files not scanned |
| 65 | measured: **D3** |
| 67 | Q measured once: 50-person send creates **0 Email Queue, 0 Notification Log, 0 ToDo** (throw-away test). Not committed |
| 68 | B pins both limits |
| 69-73 held | B + D |
| 74-77 D-2 | B + Q (HR User, HR Manager, System Manager kept the Confirm; Forgot In/Out/Other kept it) |
| 78, 88 | D |
| 79-87 employee view | B + D. `_slip_month` is unit-tested only |
| 80 batch line hidden | B + Q (50-row send) |
| 89 | residual risk, accepted (C1) |
| 90 (another employee asks for Ravi's day) | **gap** |
| 91-94 HR card | D |
| 95 filer cannot edit or delete | Q |
| 96, 97 | Q (no team, switch off, manager Left) |
| 98 no new field, DocType, patch | `git diff origin/dev --name-only` lists only the 9 code files plus tests and docs: **proven**; one-time check, not a standing test |
| 100 | D |
| 102 audit | B partly |
| 103 size | measured by me: `portal.js` +25,544 bytes raw, +6,359 gzipped (limit about 25 KB / 8 KB) |
| 104 release checks | not automated; for the release step |
| 105 cancel effect | Q records it: cancelling left the leave and holiday days alone and did not touch an unchanged Present day. **Surbhi (E11) still needs the "what a changed day becomes" answer** from the test output; I asserted only the no-harm parts |
| 106 phone, a11y | tray check by builder (35/35); **gap:** no phone browser run |
| 107 Hindi | not built (accepted) |
| 108 | D |
| 109-117 ask HR | B `TestAskHr`, D |
| 118 private to HR | B (manager) + Q (peer and out-of-scope HR read nothing; marker in none of Comment, Version, Error Log, Notification Log, Email Queue). **Gap:** 088 notice list and print not scanned |
| 119 `security.log` line | **gap** |
| 120 no counts | **gap** |
| 121 HR count, this month only | B `TestHrCount` |

SEC-1 to SEC-9, PRIV-1 to PRIV-4: covered by the rows above (names in the builder's table in `03-implementation-notes.md`). PRIV-5 (monthly notice) not built, waits for counsel. **Untested controls:** concurrency of two sends (SEC-7 under threads), `logs/*.log` scan, restore or release drills, a human read of the 11 new sentences.

OPS: 15, 16, 18, 20 B; 15 and 16 also Q; 17 **D3**; 19 measured (0/0/0); 22-24 diff check; 29 registered (count 37); 21, 31 release steps, not automated. OPS-19 is proven on my stack with no real mail setup, so "no email" means nothing was queued.

## Fixtures

Same as the build file (086 people made through Employee, User, Attendance). New ones: a Leave Application (leave type `ALV096 Test LWP`, submitted, which writes an On Leave row), an employee-level Holiday List Assignment (the v16 way). All cleaned by the case's `_wipe`. Nothing real: invented names and ids.

## DOM runner

`EXPECTED_BROWSER_TESTS` raised 36 to 37 and my file registered, in the same commit. Full runner, read to its last line: `DOM tests: 37 run, 0 not run, 1 failed`. The one failure is the D2 check, red on purpose. The runner will exit red until D2 is fixed or the check is moved.

## Subtract pass

Removed from my own work: a "no name in the URL" assertion that could not fail, and the throw-away measurement tests (not committed). Nothing else found to remove.

## Human checklist

Not automated: read the 11 new sentences; run the month page and Whole team on a phone at 360 px; send once from a real browser with a real hang (D2); decide D3; decide what a cancelled day should become (AC-105, E11).

## Verdict

**Fail.** D1 (AC-19) is a failed acceptance criterion with a red test. D2 is a failed AC-48 with a red check. D3 is a decision. Everything else I could test passed: 18 of 19 new Python tests, all 37 of the builder's, 45 + 45 on the two neighbours the builder could not prove, 11 of 12 new DOM checks.
