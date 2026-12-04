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

## Round 2 (after fix round 1, code at `d59c51d9`, my tests at the commit after it)

**Verdict: PASS** for D1, D2, D4 and the hollow assertions. **D3 (budget) is still open and is Surbhi's decision.** Two failures in 087 and two in 088 were old rows left on my own site, not code (proven below).

Same stack, one module at a time. Nothing of the builder's was running when I started.

| Check | Result |
|---|---|
| D1 AC-19 | Fixed. Two or more days all off: words. One day off: stock's own table. Proven by two new tests (`TestTheOverrideOnEveryOtherPath`), each break-tested (stock-only gives the table for two days; words-always breaks the one-day test). Covers manager, HR Desk and the employee's own filing. A run with a working day is still filed. |
| D2 AC-48 | Fixed. The builder's edit of my check is **not a weakening**: it now asserts one send, a re-read, and the line "Checked with the office. 0 of 2 are now waiting... 2 still ready", which only the lost-answer path writes. With `{lostAnswerHandled: true}` removed from `portal.js:18355` it fails; with the fix it passes (12 of 12). The shared page limit is **15 s**, not 10 (`portal.js:14`, `CALL_LIMIT_MS = 15000`). So AC-48 as written (10 s) is still not literally true; Surbhi's call. |
| Override on all paths | Reading: the new code refuses on the same test stock uses (warnings equal days, none Overwrite), so outcomes match stock; one day still calls stock. Proven by my new tests above plus the neighbours below. |
| Hollow assertions | Both now compare real values. Read, not break-tested by me (builder says it did). |
| P3 refused first row | Fixed. I moved `seen.add` back before the try: the builder's test failed `[False, False] != [False, True]`. Restored. |
| P3 list order | Fixed. Removing the sort fails the DOM check "ticked E2 then E1, sent in the order shown". Restored. |
| `test_bulk_fix_096` | 38 OK. `test_bulk_fix_096_qa`: 21 OK. |
| Neighbours | 045: 20 OK. 490: 8 OK. simplify: 40 OK. 430: 13 OK. 085: 45 OK. 010: 45 + 5 OK. 086: 33 OK. attendance_correction: 148 OK (1 skipped) + 19 OK. |
| 088 | First run 82 tests, **2 errors** ("That photo was already used"). Cause: 37 notice photos left on my site by earlier 088 runs (the check refuses a repeated photo). I deleted those rows and re-ran the 2 tests: both OK. Not run again as a whole module. |
| 087 | First run 134 tests, **1 failure and 1 error**, both in the before-payroll list. Cause: 171 unconfirmed requests left on my site by earlier runs, over the list's limit of 100. I deleted those leftovers and re-ran the 2 tests: both OK. Not run again as a whole module. CI builds a fresh site, so this should not occur there. Inference: the two tests do not touch the override, so I believe the pollution, but I did not run them on the old code to prove it. |
| DOM runner | 37 run, 0 not run, 0 failed. |
| D3 re-measure (my stack, 7 days each) | **20 people: 2,349 queries, 3.02 s. 50 people: 4,802 queries, 6.39 s.** The builder had 4,267 and 4.32 s for 50 on their count. Both far over the budget (under 300 queries, under 2 s). The list read is still 4 queries. |

### Where the cap of 50 is written (Surbhi: 096 send goes to 20; 086 stays at 50). Not changed by me.

- `held_team.py:33` `MAX_ROWS = 50` is **shared** with `send_held` (086) and with the list page size (`bulk_days`, line ~375). Lines 393-394 (`send_bulk`) use it. The 096 send needs its own number; the list page size and paging can stay 50.
- `portal.js`: lines ~18323-18324 (bar text "50 at most... first 50 go now", `Math.min(ready, 50)`), ~18330 (`bkAsk` slice), ~18349 (`bkSend` slice). `bkPage` (~18296) pages by 50: that is the page size, not the send cap.
- Tests: `test_bulk_fix_096.py:398` (51 rows, "50 at most"); `test_bulk_fix_096_qa.py` lines ~298-326 (50-row fault test, "One of 50", "50 rows, 4 sent, 46 not sent"); `portal_bulk_fix_096_qa_test.js` lines 79-91 (51 ready, 50 go) and its header; the stranger count of 45 in the 50-row test.
- Spec: AC-39, AC-43, AC-53, AC-62 (N), AC-63/64 (counts), OPS-15, OPS-16, OPS-17.

Not checked in round 2: concurrency of two sends; a real phone browser; 15 s versus 10 s on a slow link; the full suite.

## Round 3 (edge cases and a test-case document; code at `0ed4b19a`, my own stack `alv096-*`, schema from this branch)

**Asked by Surbhi:** a thorough test document and every edge case tested. **Feature code was not changed.** Document: `08-test-cases.md` (about 125 cases, groups A to L, a traceability table at the end).

### Defects found (each has a failing test, marked `expectedFailure` so the suite stays green and the failure is on record)

| Sev | What | Where | Test (round 3 file `test_bulk_fix_096_edges.py`) |
|---|---|---|---|
| P2 | Approving a range writes **Present on a weekly off** when only the shift's holiday list names it (stock `is_holiday` reads the employee's own Holiday List Assignment only). AC-19 says no weekly off becomes Present. | stock hrms Attendance Request approval; our override `overrides/attendance_request.py:65` reads the same test, so filing and approval agree and both miss it | `TestWhereTheWeeklyOffComesFrom.test_a_weekly_off_that_only_the_shifts_list_names_is_not_written_as_present` |
| P2 | The one-person filing takes **no lock**, so a one-person filing and a several-people send for the same person at once can file **two requests** (the send locks the Employee row, `held_team.py` `_file_bulk_row`; `raise_for_report`, `attendance_correction.py:2554`, does not). Two sent: `2 != 1`. | `attendance_correction.py:2554` | `TestTheOnePersonFormAgainstTheSend.test_a_one_person_filing_and_a_several_people_send_for_the_same_person_file_one_request` |
| P3 | The one-person (month page) filing of a range keeps blank lines in the words; the employee's card shows only the first paragraph. The several-people send collapses them. | `attendance_correction.py` `raise_for_report` explanation handling | `TestTheWordsAreKeptWhole.test_the_month_page_form_for_a_run_of_days_collapses_blank_lines_too` |
| P3 | Month page and Whole team forms give plainer words for offline and lost answer than AC-11 asks; success is a toast, not a banner (AC-8); overlap is told after the press, not on picking the last day (AC-10). | `portal.js` `acSubmit` (~7769 to 7831) | GAP lines in `portal_bulk_fix_096_qa_test.js` (print, do not fail) |

### New automated tests

- `test_bulk_fix_096_edges.py`: **16 tests, 13 pass, 3 expected failures (the three defects above)**. Run 2 (after fixing my own joiner and year-boundary fixtures): `Ran 16 tests ... OK (expected failures=3)`. Covers: paging (AC-31), blank lines and a reason of only blank lines (AC-24), month end, year end, a year-end slip, all-days-off words over two months, weekly off on the employee's list (page and approval), joiner mid-range, cancelled request, employee's question cannot be handed to the employee via a ToDo owner, security log line (AC-119, reads the real log file), no query counts anywhere (AC-120), day sheet is own record only (AC-90).
- `portal_bulk_fix_096_qa_test.js`: new "Round 3: the month-page form" section: **24 passed, 0 failed, 4 GAP lines** (AC-7, 8, 10, 11 on the month form). The file count stays 37 (`EXPECTED_BROWSER_TESTS` unchanged: no new file).

### Break-tests (in-process, nothing in the repo edited)

| Test | Switched off | Result |
|---|---|---|
| blank-line collapse (send) | the collapse in `_file_bulk_row` | fails |
| only-blank-lines refused | the "say why" check | fails |
| year-end slip | slip lookup | fails |
| month end counted | count filter moved from `from_date` to `to_date` | **errors** (`ValidationError ... used the 1 requests a month`): the test dies in the right place, but as an error, not an assertion |
| year-end words, weekly-off page flag, weekly-off approval skip | each one | fail |
| the three expected failures | `expectedFailure` removed | each fails for its own reason (shift list: Present written; race: `2 != 1`; blank lines: first paragraph only) |
| joiner | `validate_dates` off | fails (refusal not raised) |
| cancelled request blocks | `_range_rules` counts cancelled | **errors** (`HR already declined ...`) |
| ToDo owner | the owner check in `_query_todos` | fails |
| log line | words added to the `ask_hr` log line | fails |
| count key | a count added to `bulk_days` | fails |
| day sheet | `day_sheet` reads another's record | fails |
| DOM AC-7 | `if (acSending) return;` removed | 22 pass, **2 fail** |
| DOM AC-10 | "Nothing was sent." prefix removed | 23 pass, **1 fail** |

| paging (AC-31) | `listed[begin:...]` changed to `listed[0:...]` | fails |

**Not break-tested:** the DOM AC-8 and AC-11 checks, and the log-line test for a real file other than the one the logger writes to. **Honest limit:** the month-end and cancelled tests fail by error, not by assertion.

### Neighbours, one module at a time on my stack (all after the edge tests)

`test_bulk_fix_096`: 44 OK. `test_bulk_fix_096_qa`: 21 OK. `test_held_team_086`: 33 OK. `test_punch_fix_087`: 134 OK. `test_attendance_correction`: 148 OK (1 skipped) plus 19 OK. DOM runner: 37 run, 0 not run, 0 failed. **Not run:** the whole suite (7.75 GB Docker limit; CI does it).

### Not automated (human checklist = `08-test-cases.md`)

A real phone at 360 px, Hindi (not built), volume on a copy of real data, a live tenant with the weekly off only on the shift, two real browsers pressing at once (L8), HR's Desk views. Dev has no automated reach: **no case in `08-test-cases.md` has been run on dev or production.** Every sentence was copied from the code at `0ed4b19a`; those I could not read are marked "write what you saw".
