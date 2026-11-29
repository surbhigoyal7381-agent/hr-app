# Missing-scan fix, simpler: test report, RELEASE 1

# ROUND 2 (29 Nov 2026, test engineer, last automated round)

**Verdict: Pass with one known defect (P2).** All seven round 1 items are fixed or settled. I found one new gap in the same rule (section R2-3). It is a one-line fix, and it is Surbhi's call whether it must be fixed before release.
Code tested: branch `slice/alv-punchfix-simplify` at `535358e6` plus my test commits. Stack: `pfs-bench`, `pfs-db`, `pfs-redis`, site `test_site`, schema from this branch. `hrlocal-bench` not touched. The three containers are stopped again. Nothing pushed, no deploy command.

## R2-1 Round 1 defects, one by one (all labelled Ran it unless said)
| # | Item | Result |
|---|---|---|
| P1-1 | No edit of time, second time or set-aside once the employee's request exists | **Fixed.** Refused with "A request cannot be changed here once it is sent..." for the employee (QA test, 20 OK), HR and Administrator (QA tests), a manager (my new test) and HR adding a set-aside (my new test). The one exception (edit that makes it an ordinary request, 085 F4) passes in `test_held_day_085`, 45 OK. **Proven:** with `_refuse_a_changed_time` switched off in-process, 5 of 5 edit tests fail; with it on they pass. |
| P1-1 | Take back and resend | **Works.** After "Take it back", a resend with a time outside the shift is refused (SEC-7), one with a set-aside is refused (SEC-1), a valid one goes in, and a second one while it waits is refused. SEC-8 after approval is in the QA suite. **Not fine:** see R2-3 (monthly limit). |
| P1-2 | `test_register_notice_088` fixtures use a held day | **Fixed.** 82 OK, on a site with the old photo File rows cleared first. |
| P2-1 | Waiting screen uses the server's IN/OUT | **Fixed** (`pfxRows(..., [r.log_type, r.log_type_2])`, read in portal.js; the AC-19 JS test now passes: QA JS 39/0). |
| P3 | Panel width at 1100 px | **Fixed by reading the CSS**: 460 px above 1099, 400 px at 1099 and below, phone below 900. The prototype itself switches at 1100, so the built page is one pixel stricter. Not checked in a real browser at 1100. |
| P3 | HR adding a set-aside is refused | **Fixed.** My test `test_hr_cannot_add_a_set_aside_to_the_employees_waiting_request`, break-tested. |
| P3 | Stored kind of moved scans unchanged (decided) | **Confirmed.** Notes section 00 says it (P3-2). I grepped `punch_fix.py`: nothing rewrites `log_type` of an existing punch. |
| 7 | `test_attendance_correction` 3 failures pre-existing | **Confirmed by me.** Clean `f771f2cb` (own detached worktree, own throwaway container, removed after): 148 run, 1 failure + 2 errors. This branch: 148 run, the same three tests (`test_a_holiday_pushes_the_boundary_further_back`, `test_a_holiday_in_the_range_pushes_the_reach_further_back`, `test_a_weekly_off_counts_the_same_way`). |

**Photo File rows flaw (real).** On this branch the module is 82 OK after clearing the rows and **82 run, 2 errors on the very next run** (`test_a_photo_cannot_be_used_twice`, `test_one_photo_per_page_is_required_and_the_message_counts_both`: "That photo was already used"). I did not run clean dev for this. Inference: `register_notice.py` and the two photo tests are untouched by this branch (checked with `git diff f771f2cb..HEAD`), so the flaw is in dev too. P4 test debt: the tests commit their File rows and never remove them.

## R2-2 Surbhi's three layout fixes, against prototype-v4
- Phone, open day hides banner and tiles: class `aco-top.has-open` set, CSS rule is inside the `max-width:899px` block. JS test passes. jsdom has no media queries, so the rule firing on a real phone is **not checked**.
- Short-day panel: no "Half Day"; the words equal prototype lines 205-206 ("Your day is short: you worked 3h 1m. Your shift is 09:00 to 18:00." plus "Did you come back after a break and leave without scanning? Add both times."). The prototype's own `hm()` also writes "3h 1m". JS tests pass.
- Held day Worked column: `acOwnWorked` returns the dash for a held day; JS test passes (table). The phone list is covered by the engineer's note, not by a separate test I ran.

## R2-3 New defects
1. **P2. An employee can move a waiting request to another day by editing its date.** `_refuse_a_changed_time` compares only the two times and the set-aside list, not `from_date` / `to_date`. Same employee, same request: change the day to another marked day and save. It is not refused, so SEC-7 (time inside that day's shift), SEC-8 and R1 (even count) are never run for the new day. HR still sees the card and approval still checks the punch window, so the reach is limited. Reproduce: `test_the_employee_cannot_move_a_waiting_request_to_another_day` in `test_punch_fix_simplify_r2.py` (fails on this code; I recorded it as `expectedFailure`, so the suite stays green and shows "unexpected success" when it is fixed). Fix: put the day in the compared values in `asks()`. Owner: `hrms-fullstack-engineer`. **Proven** (failed for the right reason: no refusal raised, request kept on the new day; the same test also fails with the edit rule off).
2. **P2, a decision for Surbhi, not a code bug. "Take back and resend" uses up the monthly limit twice on a short day.** The limit counts every request except Declined, so a withdrawn short-day request still counts (`held_day.py` lines 233-246). With the limit at 1, the resend is refused with "You have used your 1 requests this month." Since P1-1, take back and resend is the only way to correct a time, so a typo costs one request of the allowance. Held days do not count, so only short days are affected. I saw it in a run, then removed that test from the suite (it pins a decision that is not mine). Options: do not count Withdrawn requests, or accept it.
3. **P4. `test_held_day_085` leaves 1,358 employees of "ALV085 Company" on `test_site`** after one run (I counted them). Every later module that loops over employees gets slower: `test_held_gaps_085` took 1,456 s; `test_punch_fix_087_proof` crawled until I killed it and cleared them. Not this branch's code (its test file is unchanged). Clear them after running 085.

## R2-4 Numbers (all Ran it, `pfs-bench`, one module at a time, both batch summaries read)
Python: `test_punch_fix_simplify` 26 OK · `_qa` 20 OK · my `_r2` 4 (3 OK + 1 expected failure) · `test_held_day_085` 45 OK · `test_held_gaps_085` 6 OK + 1 OK (1,456 s, polluted site) · `test_held_team_086` 33 OK · `test_punch_fix_087` 134 OK · `_proof` 11 OK · `test_punch_change_088c` 40 OK · `test_day_change_088d` 72 OK · `test_register_notice_088` 82 OK (clean) / 2 errors (second run) · `test_payroll_rules` 87 OK · `test_confirm_switch_alv430` 13 OK · `test_one_rule_alv355` 9 OK · `test_held_p1_machine_accounts_085` 3 OK · `test_odd_punch_held_alv351` 15 OK · `test_punch_fix_location_alv475` 5 OK · `test_attendance_correction` 148 run, 3 known failures (same on clean dev).
`test_held_team_086_proof`, `test_held_slip_085` and `test_confirm_switch` neighbours not named in the brief: **not run** in round 2.
JS (node): `portal_punchfix_simplify_test` 56/0 · QA JS 39/0 · `portal_correction_test` 80/0 · `portal_held_team_086_test` 27/0 · `portal_register_notice_088_test` 29/0. The line "SyntaxError ... {{ support_email }}" printed in each is the Jinja line in `hrms-employee.html` and is on `f771f2cb` too, not a failure. `check_undefined_js.js`: none. `check_app_integrity.py`: 1,079 checks OK (no bench, so the doctype-shadow check was skipped).
**Mid-run noise:** `test_punch_fix_087` showed 2 failures (`..._before_payroll...`) on the polluted site, then 134 OK after I cleared the leftover rows. Cause not proven (`before_payroll` reads at most 100 rows, so leftover unconfirmed rows are my guess).
The full suite was not run (7.75 GB VM).
Test code added: `alvoraa_portal/alvoraa_portal/tests/test_punch_fix_simplify_r2.py` (4 tests, commits `aa736bcb` to the last on this branch). Subtract pass: I deleted the monthly-limit test and the SEC-8 line from the resend test (already covered in QA).

---

Written 28 Nov 2026 by the test engineer (independent of the builder). Risk tier **1**. Local only: nothing pushed, no deploy command run.
**Verdict: FAIL.** Two P1 defects, one P2 and three P3. The details are in section 4.

**Read first (what I could not do or prove)**
- The whole suite was **not** run (the Docker VM is 7.75 GB; memory note). I ran every changed module and the neighbours listed in section 2.
- No live browser session on a real site. Screens were checked in jsdom, plus headless Chrome for one CSS measurement. I looked at two of the engineer's screenshots only.
- "REST" tests call `frappe.client.insert` / `frappe.client.set_value` and the Desk's `savedocs` in-process as the named user. That is the same validation path, but it is not an HTTP request.
- The 12/24 setting, the manager's rows and short days for managers are release 2. Not tested here.
- 3 failures in `test_attendance_correction` look date-related (today is a Saturday). Cause **not proven**: I did not run them on `origin/dev` code.

## 1 · Where, what and which schema

| | |
|---|---|
| Worktree / branch | `/Users/mac/hr-app/.claude/worktrees/alv-punchfix-simplify`, `slice/alv-punchfix-simplify`, on `origin/dev` `f771f2cb`; engineer's commits `0a0b4d5e..f0d698de`; my tests `db8c3822` |
| Incoming | `git fetch origin dev`: nothing new (`HEAD..origin/dev` is empty) |
| Stack | the engineer's own `pfs-bench`, `pfs-db`, `pfs-redis` (image `alvoraa-app:dev-52f54cf`), site `test_site`. `hrlocal-bench` was **not** used. No other session's run was seen (`pgrep run-tests` in `pfs-bench`; its own containers only) |
| Schema | this branch's: the Custom Field `alvoraa_missing_time_2` is created by `after_migrate`, which each module's `setUpModule` calls [inference: no migrate from another branch was run] |
| Known local-only | `throttle_user_limit` is 100000 on `test_site` (engineer's setting, ALV-335). Without it user creation hits 60 a minute |

## 2 · Commands I ran and what came back (all on `pfs-bench`)

Python: `docker exec -w /home/frappe/frappe-bench pfs-bench bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.<module>`. I read **both** batch summaries.

| Module | Result |
|---|---|
| `test_punch_fix_simplify` (engineer, 26) | **OK**, 26 in 138 s |
| `test_punch_fix_simplify_qa` (mine, 20) | **FAILED (failures=3)**, 17 pass. The 3 are defect reproductions, section 4 |
| `test_punch_fix_087` | OK, 134 in 671 s |
| `test_punch_fix_087_proof` | OK, 11 in 71 s |
| `test_held_team_086` / `_proof` | OK 33 / OK 11 |
| `test_held_day_085` | OK, 45 |
| `test_held_gaps_085` | OK, 6 + 1 (two batches) |
| `test_odd_punch_held_alv351` | OK, 15 (second batch of its run printed nothing) |
| `test_punch_fix_location_alv475` | OK, 5 |
| `test_punch_change_088c` | OK, 40 |
| `test_held_slip_085` | OK, 1 + 7 (two batches) |
| `test_held_p1_machine_accounts_085` | OK, 3 |
| `test_payroll_rules` | OK, 87 (+19 in the second batch) |
| `test_confirm_switch_alv430` / `test_day_change_088d` / `test_one_rule_alv355` | OK 13 / OK 72 / OK 9 |
| **`test_register_notice_088`** | **FAILED, 82 run, 2 errors.** `test_a_client_cannot_sign_its_own_change` and `test_a_new_request_never_arrives_already_signed`. Both send ONE time on a day with an even number of scans as the employee, and the new rule refuses it ("That would leave a scan missing on this day..."). Section 4, P2-2. The engineer did not run this module |
| `test_attendance_correction` | **FAILED, 148 run, 1 failure + 2 errors**: `test_a_holiday_in_the_range_pushes_the_reach_further_back`, `test_a_weekly_off_counts_the_same_way`, `test_a_holiday_pushes_the_boundary_further_back`. All about the filing window and the holiday list; this slice does not touch those. Date-dependent, **not proven** |
| `test_home_076` | **Did not run.** `setUpClass` error: the `Individual Goal` doctype module is missing in this stack. Not about this slice |

Node (no bench): `portal_punchfix_simplify_test.js` 50/0; `portal_correction_test.js` 80/0; `portal_held_team_086_test.js` 27/0; `portal_register_notice_088_test.js` 29/0; **`portal_punchfix_simplify_qa_test.js` (mine) 38 passed, 1 failed** (AC-19, P2-1). `node scripts/check_undefined_js.js`: `undefined identifiers: none`.
Chrome (headless, the real `panels.css`, a minimal `.aco.open` page): panel width 460 at 1280 and 1101 px, **400 at 1100 and 1099 px**.

## 3 · Proof that each new test can fail (break tests)

Done **in-process** with `qa_break.py` (a script piped to the container's python; no repo file edited, nothing copied in). I ran the named tests with one control switched off and read the failure.

| Control switched off | Tests that then failed (for the right reason) |
|---|---|
| SEC-1 `access.refuse` | 2 of 2 (`rest_insert...set_aside...refused`, `refusal_is_logged...`): "not raised" |
| SEC-8 duplicate-request lookup | 1 of 1: "not raised" |
| `_refuse_a_changed_time` (counsel D11.6) | 3 of 3 (REST set_value, Desk save, add-second-time/Administrator): "not raised" |
| the SEC-10 savepoint rollback | 1 of 1: `[{'time': 13:30, 'log_type': 'IN'}] != []` (the first check-in stayed) |
| monthly limit: short-day request marked as a held-day one | 1 of 1: "not raised" |
| IN/OUT labels swapped in `derive_many` | 3 of 3 (D11 a, mid-day, morning IN): wrong kind stored |
| JS 12-hour conversion wrong | 11 failures incl. 12:05 AM and 12:05 PM |
| JS 5-minute check off | the 3 AC-13 refusals |
| JS reason not trimmed | AC-16 blank text, AC-17 trimmed text |
| JS `acPfWithdraw` empty | AC-20 |

Control run with nothing broken: all pass except the 4 defect tests. Not break-tested, said plainly: `test_sec2_a_log_type_in_the_call_is_not_read` (it checks Frappe drops an unknown argument; the engineer's code has no `log_type` argument to remove), `test_a_refusal_sentence_does_not_quote_the_reason`, `test_hr_of_another_company_a_peer_and_the_raiser_cannot_decide...` (the guard is old code from 087; I did not find a one-line switch for it), and the AC-5, AC-6 and AC-38 JS checks.

## 4 · Defects, ranked

**P1-1 · SEC-1, SEC-7, R1 to R5 and SEC-8 are checked only when a request is created. The employee can edit their own waiting request and get past all of them.** (Tier 1 control; the spec says "on every door" and "portal, REST and Desk are all covered".)
- Reproduce (tests, red now): `test_sec1_the_employee_cannot_add_a_set_aside_to_their_own_waiting_request_by_editing_it`, `test_the_employee_cannot_widen_a_waiting_request_by_editing_it` (second time set to 21:30, shift ends 18:00), `test_the_employee_cannot_turn_a_one_time_request_into_two_by_editing_it`. Each: send a valid request as the employee, then `doc.save()` as the employee with the changed field. No error was raised.
- Cause (read in `punch_fix.validate`): `limited = doc.is_new() and ...`, and `_keep_to_what_can_be_added` runs only when `limited`.
- What it means: an employee can send an ordinary request, then add a set-aside, a time outside the shift, or a second time. HR must still approve, and the card should show what the request now says (SEC-5, SEC-9). That is the only thing left between this and the harm. I did not run the approval after such an edit. [Inference: the card shows the edited values.]
- Owner: `hrms-fullstack-engineer`. Fix is to apply the same checks when the employee edits their own draft. The three tests then go green.

**P1-2 · The old `test_register_notice_088` is red (2 errors)** because of the new odd-result rule. Not run by the engineer. A slice with a red neighbour module is not done. Owner: engineer (change the two fixtures the way the 087 ones were changed). Said as P1 because the rule of this repo is that a failing suite blocks; the code is not wrong.

**P2-1 · AC-19 / SEC-2 (screen side): the Waiting screen draws IN or OUT by position in the browser, not from the server's `request.log_type` / `log_type_2`.** The sheet returns them, and `pfxRows` ignores them. Reproduce: `node alvoraa_portal/tests/portal_punchfix_simplify_qa_test.js` (night shift 21:00 to 06:00, scan 23:00, asked 01:00 with server kind OUT: the screen draws IN). Night shifts only; the stored kind is right. Owner: engineer.

**P3-1 · AC-3 off by one.** At exactly 1100 px the panel is 400 px wide; the spec says 460 from 1100 px up and 400 at 1099. `panels.css` uses `max-width:1100px`; it should be 1099px. Measured in Chrome (section 2). The same for 900 (spec "under 900"). Owner: engineer.

**P3-2 · Approval does not rewrite the stored kind of the machine scans that move.** Spec wording "all three machine scans flip". After approval of the morning-IN case the day is right (Present, 9.60 h, `alvoraa_fix_after` lists the right order, the added punch is IN) but a scan the machine had stored as IN stays IN. Where punches carry no kind (DTC) nothing reads it [from memory note `dtc-log-type-empty`, not re-checked]. A tenant whose machines write a kind could see odd kinds in the Desk. Question for Surbhi/BA: does "flip" mean on screen only? Owner: BA to say.

**P3-3 · Not covered by the build, said by the engineer and confirmed by reading:** HR adding a set-aside to an employee's waiting request is not blocked (counsel's exception names the time only). Not tested.

**P4 · Test debt:** nothing exercises a site whose migrate has not run (`second_ready()` False). `test_home_076` cannot start in this stack.

**Noted, not defects:** SEC-7 bounds apply to two-time requests only (single time on a held day is unbounded, as before). Night shift SEC-7(f) is accepted in my fixture (21:00/23:00 scans, 00:30 and 05:30 typed), so the engineer's note that such a request is refused does not hold for this case; the single-time night-shift case I did not test.

## 5 · Traceability

"Eng" = engineer's test, "QA" = mine. Result is from a run in section 2.

| Requirement | Test | Result |
|---|---|---|
| AC-1, AC-2 month rows and table | Eng JS layout checks (one row per day, columns, no panel) | Pass. Partly: "IN 9:33 only" wording and table width not asserted |
| AC-3 panel width | Chrome measurement | **FAIL at 1100 px (P3-1)** |
| AC-4 phone day screen | Eng JS (Back, list); CSS read | Pass. Partly: no real phone |
| AC-5, AC-6 held panel, one button, removed things | QA JS | Pass |
| AC-7, AC-8 correct day | Eng JS text | Pass. Click on "Tell HR" not tested |
| AC-9, AC-10, AC-11 lists and payload, 5 edge times, both clocks | QA JS (exact keys, no `log_type`) | Pass; break-tested |
| AC-12, AC-14 words for 1 and 3 scans | Eng JS (3-scan and morning words) | Pass. The one-scan "You left at 8:30 PM" words not asserted separately |
| AC-13 5-minute rule, both edges | QA JS | Pass; break-tested |
| AC-15, AC-16, AC-17 reason | QA JS | Pass; break-tested |
| AC-18 Waiting | Eng JS | Pass |
| AC-19 server's IN/OUT on screen | QA JS | **FAIL (P2-1)**. Server side: `test_sec2_a_log_type...` pass |
| AC-20 Take it back | QA JS | Pass; break-tested. Server refusal sentence not tested |
| AC-21, AC-22 HR card | Eng JS + server card tests | Pass |
| AC-23 `seen` on the card's Approve | 087 server tests (refused without `seen`) | Pass. No payload test on the short card: **gap** |
| AC-24 Say no needs a reason | 087 suite | Pass (old test) |
| AC-25, AC-26 approved, declined words | Eng JS (approved). Declined: only "no notice line" (QA JS) | Partly: declined words **gap** |
| AC-34 SEC-1 `send` refused, no row, log line | Eng + QA `..._refusal_is_logged_without_the_time_or_the_reason` (reads the logger, no time, no reason) | Pass |
| AC-35 SEC-1 REST insert | QA `..._rest_insert_by_the_employee...` | Pass on insert; **FAIL on edit (P1-1)** |
| AC-36 waiting set-aside still decidable | 087 / 087_proof suites | Pass |
| AC-37 break check | section 3 | Done |
| AC-38 / PRIV-1 no notice line, 5 states | QA JS | Pass |
| AC-27 to AC-33, AC-39 to AC-49 | release 2 | Not tested, out of scope |
| AC-50 to AC-52 manager rules unchanged | `test_held_team_086` (33) + `_proof` (11) | Pass |
| AC-53, AC-54 release checks | none | **Not run** (human checklist) |
| D11 (a) exact numbers | QA `test_d11_a_...` (shift set to 10:00 to 20:30) + Eng | Pass; break-tested |
| D11 (b), (c), (d) | Eng | Pass |
| D11 (e) manager rows | not built, by decision | n/a |
| Morning IN missing (13:05, 14:00, 20:31 + 10:00) | QA (approved day 9.60 h, IN stored) + Eng + JS words | Pass (stored kinds of old scans: P3-2) |
| Mid-day (10:02, 13:05, 20:31 + 14:00) | QA + Eng JS | Pass |
| SEC-1 | above | **Partly fail (P1-1)** |
| SEC-2 | server pass; screen **FAIL** | see AC-19 |
| SEC-3 | QA JS payloads, 12:05 AM and 12:05 PM | Pass |
| SEC-4 | release 2 | n/a |
| SEC-5 | 087 suite + Eng card JS | Pass |
| SEC-6 | 087 repeat test, in the green 087 run | Pass. The specific "08:33 accepted" test not run separately |
| SEC-7 (a) to (e) | Eng `test_times_outside...`, `..._future`, `..._working_hours_is_zero` | Pass |
| SEC-7 (f) night shift | QA `test_sec7_f_...` | Pass |
| SEC-7 on an edit | QA `..._widen...`, `..._turn_a_one_time...` | **FAIL (P1-1)** |
| SEC-8 once approved, declined, REST | Eng + QA `..._rest_insert..._once_the_first_is_approved` | Pass; break-tested. Note: while the first one waits, an older 087 rule refuses with a different sentence |
| SEC-9 card shows now, if approved, both times marked | Eng `..._card_carries_both_times...` + JS | Pass |
| SEC-10 forced failure of the second insert | QA `test_sec10_...` (patched `Document.insert`, second raises) + Eng | Pass; break-tested; request stays Waiting, attendance unchanged |
| Monthly limit | QA `..._counts_toward_the_monthly_limit` (limit 1: refused) + control (held day does not count) | Pass; break-tested |
| One two-time request per day | Eng + QA | Pass |
| PRIV-1 | QA JS | Pass |
| PRIV-2 hint and note words | QA JS | Pass |
| PRIV no reason in a refusal | QA `test_a_refusal_sentence_does_not_quote_the_reason` | Pass (not break-tested) |
| D11.6 HR cannot change the time: Desk, REST, second time, Administrator | QA 4 tests; control: HR may change a note and approve unchanged | Pass; break-tested |
| Persona: other company's HR, a peer, the raiser cannot decide; nothing written | QA | Pass (not break-tested) |
| OPS-1 to OPS-3, OPS-7, OPS-8 | release 2 or deploy plan | Not tested |
| OPS-4 cache busting after deploy (AC-53) | none | **Untested control**: human, at deploy |
| OPS-6 page weight | none | **Not measured** |
| NFR: API call ≤ 500 ms, self-service ≤ 1.5 s | Eng test, re-run by me alone: `SEND-MEASURE queries=99 seconds=0.12` (the test asserts under 250 and 1.5 s) | Pass. One request, small data. The month page and a heavy HR queue not measured |

## 6 · Extra cases I added (beyond the ACs) and why
Edits of a waiting request (the door the builder did not close), the forced failure of the second check-in, the limit with a control, other-company HR, the log lines, the 5 edge payloads in both clocks, the notice line in all states.

## 7 · Subtract pass
I removed one test of mine that repeated the monthly-limit test, and one empty call. I removed nothing else. No new framework, helper library or fixture factory: the QA module reuses `PunchFixCase`. The break-test script lives in the scratchpad, not in the repo.

## 8 · Not automated, for a human (with a cadence)
1. After the deploy, on each tenant: the three asset checks (AC-53, OPS-4), and one migrate-created column check (once per tenant).
2. A real phone and a real desktop through the journeys: held day, mid-day, morning IN, short day with two times, a correct day, Take it back. (Once, on dev.)
3. A night-shift tenant: a short day with times after midnight (once).
4. Counsel's condition is covered only for the Desk, REST and the portal paths I tested. HR adding a set-aside is not (P3-3).
5. Rollback plan written and the tag confirmed (AC-54).
6. Security verification (`hrms-security-privacy-engineer`) of SEC-1, 7 to 10 is still to run; P1-1 is its subject.

## 9 · Files
- Mine, committed by path in `db8c3822`: `alvoraa_portal/alvoraa_portal/tests/test_punch_fix_simplify_qa.py`, `alvoraa_portal/tests/portal_punchfix_simplify_qa_test.js`. **Four of these tests are red on purpose** (3 Python, 1 JS); they go green when P1-1 and P2-1 are fixed.
- This report.
- Containers `pfs-bench`, `pfs-db`, `pfs-redis` stopped at the end of this run.
