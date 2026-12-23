# ALV-768 - Longest Break setting: independent test report

**Verdict: PASS, with one low defect (D1) and three notes.** Local only. Nothing pushed, deployed or touched on dev or production.

Where: worktree `/Users/mac/hr-app/.claude/worktrees/alv-768-false-break`, branch `slice/alv-768-false-break`, product code at `4159412a` (base `e6b5af8e`). My test commits sit on top (last: `35eae1a7`). No product file was left changed: after every break-test and every switch to base I restored it with `git checkout` and checked `git status` was clean.
Stack: containers `a768-db`, `a768-redis`, `a768-bench` only, one test stream at a time. Sites: `test_site` (schema migrated from this branch's code) and `fresh768` (made new, see section 3). Docker memory stayed low (the database used 150-420 MiB of 7.7 GiB). Containers stopped at the end.

Labels: **Ran** = I ran it and read the output. **Proven** = I watched it fail without the fix and pass with it. **Inferred** / **Not run** as stated.

## 1. What I wrote (from the requirement, not from the engineer's tests)

| File | Tests | Through what |
|---|---|---|
| `tests/test_longest_break_alv768_qa.py` | 23 | real Employee, Shift Type, rule set, Employee Checkin, Attendance; `judge`, the stored verdict, `breaks_by_day`, `marks_today`, the Daily Attendance Workings report, the whitelisted `attendance_correction.month` as the employee, the System Manager / HR Manager / HR User / Employee logins |
| `tests/test_longest_break_alv768_qa_pay.py` | 4 | a real draft Salary Slip (slice 067 fixtures) and the Salary Components and Workings report, ALV-752 lines tick on and off, a clean-day control person, and one test that proves the others can reach the bug (limit 0 = person loses pay) |

Fixture shortcuts, said plainly: the half-day-leave day has its `leave_application` link set with `db.set_value` to a made-up name (`judge` only asks whether it is filled in); the night shift's punches get `shift_start` the way `test_midnight_punch_alv402` does. No Shift Assignment is created (DTC employees have none). Every person and time is made up.

Requirement to test (all **Ran, pass** on `test_site` and on the empty `fresh768`):
- DTC day 09:48:31 / 09:51:12 / 20:35:20 / 20:40 (shift 10:30-20:30): 100%, 0 quarters, not held, stored verdict the same.
- Machine+app morning and app+machine evening (4 punches, shape B); three taps at the end plus an added punch (6 punches); overnight shift 20:30-07:30 with a pair at the start; half-day leave day.
- Real 60-minute lunch still charged (580 of 600, reason "Breaks: 60 minutes"); gap of exactly 180 charged, 181 not.
- Two companies, limits 180 and 120, same 150-minute gap, judged A-B-A-B in one process: A charged (81.7%), B not (100%); portal break 150 vs 0. No leak.
- Change the setting through the real save, then: the stored day does not move; a live judgement does; `evaluate_attendance` stores the new figure.
- Rule set that reads 0 (not yet migrated): judged exactly as before (6.67%, 3 quarters). Company with no rule set: no break figure, nothing stored.
- Odd count still held, no gap cut on it. 2-minute fold unchanged (5 punches fold to 4, lunch charged, not held).
- Four surfaces for the same day: judge, stored fields, portal break, day-marks ladder `break_over`, report row and total row all say 0 break / 100% for the DTC day, and 60 break / 20 over for the lunch day. The reason line is in the report remarks and in the stored "Why".
- The portal's own screen call, `attendance_correction.month`, as the employee: break_state "measured", break_minutes 0, no break_over; and 60 / 20 for the lunch day.
- Salary slip and Salary Working report for a month holding the DTC-shaped day, ALV-752 lines tick on and off: same net pay, same report row as the clean-day control, no loss line.
- Refusals, exact words (0, -5, 40, 39; allowance raised to the limit; category row at or above the limit): see the test file; 41 over allowance 40 and limit 1 over allowance 0 are accepted.
- Who can change the field: System Manager only. HR Manager can read, not write; HR User and Employee cannot even read. Same answer for the neighbouring field `break_allowance_minutes`, called through `frappe.client.set_value` (the direct call, not the screen).

## 2. Break-tests: every new test must be able to fail (Proven)

Commit first, edit the product file, run, restore. "qa" = my 23, "pay" = my 4, "eng" = the engineer's 17+5.

| Break | Failed |
|---|---|
| B1 `split_breaks` keeps every gap | qa 10, pay 3, eng 12 |
| B2 report ignores the limit | qa 1 (the four-surfaces test), eng 1 |
| B3 range check off | qa 2 (refusal wording, allowance raised to limit), eng 1 |
| B3b category check off | qa 1, eng 1 |
| B4 day-marks ladder ignores the limit | qa 1, eng 1 |
| B5 portal `breaks_by_day` ignores the limit | qa 3 (incl. the whitelisted month call and the two-company test), eng 1 |
| B6 `judge` stops passing the limit | qa 9, pay 3, eng 2 |
| B7 `prepare` reads 0 | qa 10, pay 3, eng 5 |
| B8 default 180 -> 100 in DocField | qa 1, eng 1 |
| B9 `<=` becomes `<` | qa 1, eng 1 |
| B13 `rule_set_for` ignores the company | qa 2, pay 1, eng 2 |
| B14 saving a rule set re-judges stored days | qa 1 ("stored day does not move") |
| B15 HR Manager given write | qa 1 (permission test) |

Two honest notes. (1) My first break run left the site dirty: with the checks off, bad rule sets were saved and my tearDown committed them, so the next runs errored for a reason that was not the break. I fixed the test (the category test writes nothing; tearDown rolls back and deletes what a broken check let through), cleaned the site and re-ran B3, B3b, B9, B13, B14 in qa. The qa column is from clean runs of the final 23-test file (B1, B2, B3, B3b, B4, B5, B6, B7, B9, B13, B14 re-run after the cleanup; B8 and B15 ran clean); the pay and eng columns are from the first pass (those files were not affected by the dirty site). (2) My first B14 break did not change anything (the cached rule set was stale inside `on_update`); I corrected the break, not the test.
Not break-tested: the odd-count hold and the 2-minute fold tests. They guard unchanged behaviour; I proved that they pass on base code (below) instead.

Same tests on the BASE code (`e6b5af8e`, `test_site`): qa 22 of 22 (the 23rd was added later): 12 failed (every change test), 10 passed (lunch charged, odd count held, fold, no-rule-set, permissions...). pay: 3 of 4 failed, the "can reach the bug" test passed. So the unchanged-behaviour tests do pin what was there before.

## 3. Empty site and the migrate path (Ran)

- `fresh768`: new site the way CI makes one (`new-site --no-mariadb-socket`, then install erpnext, hrms, alvoraa_portal, alvoraa_goals, crm; `throttle_user_limit 1000`, `mute_emails 1`), **at base code**. Column `longest_break_minutes` absent. My QA file's setUp made two rule sets there (company A and B) with base code: the false-break day scored 6.67%, the bug.
- Engine before migrate, HEAD code, old schema (script run against `fresh768`): column absent, field absent, `prepare()["longest_break"]` = **0**, which means no limit, judged exactly as before. **Saving a rule set in that window crashes** with `'AlvoraaPayrollRuleSet' object has no attribute 'longest_break_minutes'` (D1 below).
- `bench --site fresh768 migrate` at HEAD: 69 s, no error. Column added, default **180**; both rows created at base now read **180**.
- After that, on the empty, migrated `fresh768`: engineer 17 + 5 OK; qa 23 OK; pay 4 OK.
- `test_site`: engineer 17 + 5 OK; qa 23 OK; pay 4 OK.

## 4. Regression (Ran, `test_site`, one after another, throttle 1000 and mute_emails 1 as CI)

| Module | Result |
|---|---|
| test_payroll_rules | 87 OK |
| test_break_and_reason_alv328 | 2 + 16 OK |
| test_shift_hours_alv326 | 29 OK |
| test_odd_punch_held_alv351 | 15 OK |
| test_midnight_punch_alv402 | 7 OK |
| test_night_shift_length_alv679 | 31 OK |
| test_day_marks | 50 + 2 OK |
| test_daily_workings_alv358 | 6 + 23 OK |
| test_punch_fix_087 | 134 OK (924 s) |
| test_punch_fix_simplify | 40 OK |
| test_punch_dedupe_alv337 | 26 OK |
| test_held_day_085 | 52 OK |
| test_held_gaps_085 | 6 + 1 OK |
| ALV-752: double_deduction 22, slip_attendance_lines 58, _qa 3+20, _qa_round2 7, _qa_round3 10 | all OK |
| test_recovery_limit_181 | 51 + 26 OK |
| test_attendance_correction | 151 + 19 OK (368 s), 0 "Throttled" |
| new: engineer 17+5, qa 22 (23 later), pay 4 | OK |

Not the whole suite: I ran this list, not the full `alvoraa_portal` run or the CI group cuts (Not run).

**The 14 "Throttled" errors (Ran on base).** Product files at `e6b5af8e`, site left at Frappe's default: `test_attendance_correction` gave 151 tests, **18 errors, all "Throttled"** (the engineer saw 14; the number depends on how many users were created in the last hour). Cause (read in `frappe/core/doctype/user/user.py:1339`): Frappe refuses to create a User when more than `throttle_user_limit` (default 60) users were created in the last 60 minutes. The test makes a user per person; on a site that has been used for an hour it runs out, and the later classes (the whole-team ones) fail. `a768-bench`'s `test_site` had no `throttle_user_limit` set (its config held only `allow_tests`). With the key at 1000 the same module at HEAD gave 0 errors. **CI would not hit it:** `.github/workflows/ci.yml` sets `throttle_user_limit 1000` on its site (the "Create test site" step, with a comment naming this exact error). It is a local-site setting, not this change. Set to 1000 again after the experiment; I did not run base with 1000 (Inference: also clean).

## 5. Query counts (Ran, same script on both, warm, 20-day employee month in company A)

| | Base | HEAD |
|---|---|---|
| judge and store one normal day (`evaluate_attendance`) | 8 | 8 |
| judge and store one false-break-shape day | 8 | 8 |
| Daily Attendance Workings, one employee-month | 89 | 89 |

No change. (Wall-clock budget not measured; no NFR number applies to this ticket that I found.)

## 6. Static checks and pinned lists

- `scripts/check_app_integrity.py` (no bench variant): 1361 checks, OK. The with-bench variant would not start in my container (path layout: "app package missing"); Not run.
- `check_api_paths.py`, `check_brand_spelling.py`, `check_design_system.py`, `check_tracked_keys.py`: OK. The other CI static steps (node checks, semgrep, gitleaks, email overrides) do not touch these files; Not run.
- `ruff 0.6.9` (CI's version, non-blocking in CI): same count on four of five product files; `payroll_rules.py` 47 against 45 on base. The two extra are style hits (UP030/UP032, `.format`) on the new reason line, the same style the file already uses. P4.
- **Pinned lists:** `ci.yml` runs `scripts/ci_test_part.py`, which says in its own header that a new test file needs no edit (an untimed file counts as the median). I grepped the repo for a list naming neighbouring test modules and found none that applies; no new DocType, no new static file, no new Inbox part, no new permission-bypassing read, so the lists in the "run every CI group" lesson are not tripped (Inferred). The engineer added nothing to any list, and nothing needs adding. I did not run `ci_test_part.py --list` (Not run).

## 7. Defects and notes

**D1 (P3) - Saving a rule set between deploy and migrate crashes with a raw Python message.**
Steps: HEAD code, schema not migrated (I did this on `fresh768`); open a rule set in Desk (or call `doc.save()`), change anything, Save.
Expected (by the review's reading): a clear refusal. Actual: `'AlvoraaPayrollRuleSet' object has no attribute 'longest_break_minutes'`. The review said "refused by `_normalise`"; that was an inference and it is not what happens. The engine itself is fine in that window (proven: 0 = judged as before). Only a System Manager can save a rule set, and a normal deploy migrates straight away. No fix required for release; the deploy note should say "do not edit a rule set between deploy and migrate". If the engineer wants it clean: read the value with `self.get(...)`.

**N1 (P4, not this ticket's) - the report's Break column and the portal clip a break differently.** The report measures first punch to last punch; the portal and the ladder clip to the shift hours (10:30-20:30). Proven: with the limit raised to 700, the DTC day shows 644 in the report and 600 on the portal. At the default 180 the two differ only when a gap of up to 180 minutes straddles the shift start or end. Older than this change; not checked at DTC volume.

**N2 - known, owner accepted:** a real out-and-back longer than the limit is paid in full (review M2); a mis-paired gap shorter than the limit is still charged (moved to ALV-772). I did not re-test those.

**N3 (P4)** two non-blocking ruff style hits (section 6).

Nothing found that is a leak across companies, a permission hole, or a change to the odd-count hold or the 2-minute fold.

## 8. Not checked

- The Desk screens in a browser (the field, the message, the Why line, the report) and the ESS portal screen. The cases below are for a person; the labels are read from the code, not seen on screen.
- Real DTC data: a read-only count of even-count days with a gap over 180 minutes (needs the owner's yes; Not run).
- The full suite and the CI group cuts; the with-bench integrity check; production-volume timing.
- Time zones and daylight saving (India has none; the night-shift case runs through midnight and passes).
- Whether the stored 06-Dec-style old days at DTC will change when Reprocess is pressed (by design they do, only when judged again).

## 9. Manual checks for the owner (people, not code)

Data first (dev, made-up person): choose or make an Employee on a shift 10:30-20:30 (or note their shift and shift the times). For a day in the past, on Desk open `https://dev.alvoraa.co/app/employee-checkin/new` and make four check-ins for that employee on that day: 09:48:31, 09:51:12, 20:35:20, 20:40:00. Then open `https://dev.alvoraa.co/app/attendance/new`, pick the employee and the same date, Status "Present", Save, Submit. (Label names read from the code; if a field name differs on your screen, ask the System Manager.)

| ID | Where | Who | Steps | You should see | Fail if | Result |
|---|---|---|---|---|---|---|
| M1 | Desk, screen "Alvoraa Payroll Rule Set" | System Manager | 1. Go to `https://dev.alvoraa.co/app/alvoraa-payroll-rule-set`. 2. Click the rule set of the company. 3. In the first section "Basics" find "Break Allowance (Minutes)"; the next field is "Longest Break (Minutes)". | A box "Longest Break (Minutes)" showing 180, help text under it: "A gap between two punches longer than this is not counted as a break. Other breaks are still counted. Standard is 180. Raise it if a real break can be longer. Must be more than the break allowance." | The box is missing, or shows 0 on a rule set that existed before. | Not run |
| M2 | same screen | System Manager | 1. In "Longest Break (Minutes)" type 40 (and keep Break Allowance at 40). 2. Click Save. 3. Repeat with 0. 4. Type 180 again and do not save. | A red message: "Longest break (40 minutes) must be more than the break allowance (40 minutes). A gap longer than it is not counted as a break, so a smaller number would stop real breaks being deducted. The standard value is 180." (with 0 the first number reads 0) | It saves. Put back: reload the page without saving. | Not run |
| M3 | same screen | HR Manager | Open the same page as M1. | The form opens but cannot be changed, no Save button; the box shows 180. Why it matters: only the System Manager may change pay settings. | HR Manager can change and save it. | Not run |
| M4 | Desk, screen "Attendance" | HR User or HR Manager | 1. Go to `https://dev.alvoraa.co/app/attendance`. 2. Open the day made above. 3. Find the field "Why". | "A gap of 644 minutes between punches (09:51 to 20:35) is longer than the 180 minute limit, so it is not counted as a break." and the day is 100%, no quarters off. | The Why line is missing, or quarters are off. | Not run |
| M5 | Desk, report "Daily Attendance Workings" (needs M4's day) | HR User or HR Manager | 1. Go to `https://dev.alvoraa.co/app/query-report/Daily%20Attendance%20Workings`. 2. Set Employee, Month and Year to the day's. | On that day's row the column "Break (min)" is 0, "Remarks" holds the same sentence as M4, and the bold total row's "Break (min)" does not include 644. | Break shows 644 or 600. | Not run |
| M6 | ESS portal | the Employee | 1. Go to `https://dev.alvoraa.co/hrms-employee` and sign in as that employee. 2. In the left menu click Attendance (confirm the menu name with the System Manager). 3. Open the month and click that day. | The day's Break reads 0 min and has no "over" figure. | A figure of hours (such as 10h) or "(... over)". | Not run |
| M7 | Desk, screens M1 then M5 then M4 | System Manager | 1. Make a second day with check-ins 10:25, 13:00, 15:30, 20:35 and submit its Attendance. 2. In M1 set Longest Break to 120 and Save. 3. Open M5 for that month, then M4 for that day. | M5 (live) shows the day with no break charged. M4's stored figures (percent, quarters) still show the old values until HR re-judges the day. Put back: set 180 and Save. | M4 changes by itself with no re-judge, or M5 still shows the 150-minute break. | Not run |
