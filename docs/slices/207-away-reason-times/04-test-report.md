# Slice 207 (ALV-789): test report - times on On Duty, Work From Home, Field Work and Training

Round 2 (re-test of the engineer's fix round 1), 24 Dec 2026. Head tested: **53a2d522** (engineer's 4952083f, 620db2d4, 53a2d522 on top of my 782321a8). Local only. Nothing pushed, nothing deployed.
Stack: containers `a789-bench`, `a770-db`, `a770-redis`. Site **`a789fresh`** (built the way `ci.yml` builds `test_site`). `hrms` is mounted from `.claude/worktrees/188-prove/hrms`, not this branch (this slice changes no `hrms` file; not checked that the trees are equal). One test stream at a time. `hrlocal-bench` and `a793-*` were not touched. **`docker cp`: used once, into `a789-bench` only, to put my renamed QA test file in place after the Q32 rename.** Round 1 wrote files into the container through standard input.

## Verdict (round 2): PASS WITH ONE KNOWN TEST-SITE FINDING (see F-A) and the owner's list of prototype differences

Every defect from round 1 is closed, each with a test I watched fail without the fix. One run of `test_punch_fix_087` showed 1 failure; it is caused by leftover draft requests on the test site, not by this slice (details in F-A). I did not run the whole app (`bench run-tests --app alvoraa_portal`).

## Defects, round 2 status

| ID | Round 1 | Round 2 status and proof |
|---|---|---|
| D1 shift_346 | P1 | **Closed.** `test_attendance_request_shift_346`: 5 of 5 pass. Break F2 (undo the `predated()` patch): 3 of 5 fail again, by name. |
| D1b five levels_177 files | P1 | **Closed.** `test_levels_177` 43, `_fixes` 36, `_http` 7, `_qa` 27, `_spike` 9, `_views` 24: all pass (152). Break F2 on `_spike`: 9 of 9 fail again. The engineer's claim that base e6f77bf1 passes 43/43 and 5/5 I did **not** re-run; not checked. |
| D2 markup in red lines | P3 | **Closed.** My DOM file 38 of 38 pass. Break JD2a (`acAtPick` not escaped): 2 checks fail. Break JD2b (`acAtRender` not escaped): 1 check fails (I added "when the boxes are redrawn with a red line", because the first version of the check never reached that path). |
| D3 reason box | P3 | **Decided by the owner, 24 Dec 2026: "yes, keep the reason required on every timed request".** The page now stops an own timed request with no words, and says "Say why, so HR can decide. A reason is needed on every request." beside the button, focus on it, button not greyed. Accepted difference from the prototype, **not open**. Both layers are tested: the page by the DOM file (own timed request with no words sends nothing; the sentence; the same form with words goes; a manager with no reason sends nothing) and the server by `test_Q32` (renamed `..._owner_decision_24_dec`, 1 of 1 pass). Break JD3 (page stop removed): 2 checks fail. Server layer break: B8, proven in round 1. |
| D4 no-shift sentence | P4 | **Closed.** `test_Q21` expects "No shift is set, so times cannot be added. Ask HR to set one." Break (block removed): Q21 fails with "Two times can be added only to a short day..." |
| D5 note | P4 | **Closed** by reading the corrected note against `test_Q34`. Not a code change. |

**F-A (test site, not a product defect).** `test_punch_fix_087` ran 134, 1 failure: `Screens.test_to_review_gives_the_card_and_no_photo_or_location_key` ("0 != 1"). It also failed alone. The site then held **99 leftover draft Attendance Requests** (78 Work From Home, 11 On Duty, 10 Forgot to Punch In); `to_review` shows the oldest 50, so a new request was pushed off the list. I deleted the drafts (`HR-ARQ-%`, my own site) and the same test passed. I ran my QA and the engineer's file again on the cleaned site: 0 drafts left after, so those two are not the source. **Which of the other 31 modules left them: not found** [ASSUMPTION: some older test commits a draft; the same test would fail after any such run]. P3, for the owner of the older tests. Not re-run in full after the clean-up (only that one test).

## Is the fixture change honest? (task 1)

The engineer's `predated()` patch turns off **only the filing refusal** (`at == "filing"`) for every test in `ProofCase` (so proof_103, `_b`, `_c`, the six levels_177 files) and for shift_346. What this means:

- **Break F1** (switch the new no-time refusal off): shift_346 5/5, levels_177_spike 9/9, proof_103_c 11/11 still pass. So these files **never test the new rule**. Nothing was lost.
- **Break F2** (switch the patch off): 3 of 5, 9 of 9 and 6 of 11 fail. So the patch is the only thing keeping them green, and it is a real need, not decoration.
- What is **no longer proven in those files**: that a no-time request can be filed on a no-scan Absent day. That is the point of the rule. **Wider than the slice:** the patch replaces the whole filing refusal, which also covers the ALV-770 missed-punch filing refusal for those files. Those files never tested it; the refusals are tested by the ALV-770 trio (34/31/17, all pass) and by my Q file.
- Still unproven: approval of an already-waiting no-time request in these files goes through the real check (the patch passes every other `at` through), and my Q10 proves it. Fixture-shape: the files file a request the product now refuses; it matches requests that real tenants already hold. Honest, and labelled in the code.
- **My first break run was wrong.** My script passed the break text through two shells and the break did not apply (it said "failed []" for D4 and F2). I found it because D4 failed when I ran the same break directly. The numbers above are from the direct runs. Lesson: a break that "does nothing" proves nothing; check once that it fails somewhere.

## Counts, round 2, all from my own runs on `a789fresh` today (two batch summaries added where `bench` printed two)

| Run | Tests | Result |
|---|---|---|
| my QA file (Q01-Q34 incl. rewritten Q31, Q34, Q21) | 34 | OK |
| engineer's `test_away_reason_times_alv789` | 19 | OK |
| shift_346 | 5 | OK |
| levels_177 x6 files | 43+36+7+27+9+24 = 146 | OK |
| proof_103 / `_b` / `_c`, held_team_086_proof | 27 / 24 / 11 / 11 | OK |
| request_field_lock_185, proof_file_guards_alv636 | 7 / 15 | OK |
| ALV-770 trio | 34 / 31 / 17 | OK |
| attendance_correction | 151 + 19 = 170 | OK |
| bulk_096 / punch_fix_simplify_qa | 44 / 20 | OK |
| held_day_085 / doors_085 / company_scope_085 / leave_063_rules | 52 / 16 / 20 / 43 | OK |
| decide_refusals_alv434 / decided_as_045 / decline_scope / withdraw_after_decline | 4 / 20 / 11 / 6 | OK |
| punch_fix_simplify / held_team_086 | 40 / 34 | OK |
| punch_fix_087 | 134 | 1 failure = F-A (passes alone after the clean-up) |
| DOM: my file / whole runner | 38 / 83 files | 38 pass 0 fail / "83 run, 0 not run, 0 failed" (host jsdom) |

`test_held_day_085` ran with `GITHUB_WORKSPACE=/tmp/ws` so the backfill script is found.

## Prototype differences the owner must accept or reverse (full list)

Engineer's 7 (1 manager reason list is the full list on a one-day request; 2 "Last day" is a date input, helper line carries the year; 3 pickers start AM / AM while ALV-770 pickers start PM; 4 hidden group names for screen readers; 5 manager form checks order but not the shift window; 6 the page's own proof check is skipped when boxes show; 7 manager form decides "no scans" from the month list), plus my 4 (8 several-days long line and Absent count; 9 manager's blue line uses the existing product words; 10 night-shift before the sheet loads uses shift start, not punch-window start; 11 file box drawn only when the company asks for proof), plus **12 (D3): the employee's reason box is required on a timed request - decided by the owner, 24 Dec 2026**. The scene-by-scene table is further down.

## Not checked / not run (round 2)

- A real browser, a real phone, a screen reader, 200% text, Hindi.
- The whole app suite. The engineer's base-code claim (e6f77bf1 passes 43/43 and 5/5).
- `ci_site` was not used this round, so the round-1 query numbers stand from round 1 and were not re-measured.
- Two controls from round 1 that no break test could fail (Q08, Q09: held by several layers). They are controls, not proof.
- Decision 11 (late marks), decision 13 (clearing existing held On Duty days: not built).
- `hrlocal-bench`, dev, production: not touched.

---
## ROUND 1 TEXT (kept for history; superseded by round 2 above where they differ)

Tested by the test engineer (not the author), 24 Dec 2026. Tier 1 (it decides who writes a day's hours).
Branch `slice/alv-789-away-reason-times`, head tested in round 1: **b1760b77** (plus my new test files, committed after). Local only. Nothing pushed, nothing deployed.
Stack: container `a789-bench` with `a770-db` / `a770-redis`. Schema and code: the worktree's own `alvoraa_portal` and `alvoraa_goals`; `hrms` is mounted from `.claude/worktrees/188-prove/hrms` (the engineer's stack did the same - not this branch's `hrms`; this slice changes no `hrms` file, **not checked** that the two `hrms` trees are equal).
Sites: **`a789fresh`** = a new site I built the way `ci.yml` builds `test_site` (new-site, then erpnext, hrms, alvoraa_portal, alvoraa_goals, crm; `allow_tests`; `throttle_user_limit` 1000). `ci_site` = the engineer's used site (850 employees, 338 requests left in it, so NOT a fresh site). Everything counted below ran on `a789fresh` unless it says `ci_site`.
One test stream at a time. The other engineer's `a793-*` stack was running; `hrlocal-bench` and every other container were left alone. I stop `a789-bench`, `a770-db`, `a770-redis` when I finish.

### Round 1 verdict: FAIL (suite red: 6 test files the engineer did not run now fail; the feature itself behaved correctly in every test I wrote)

### Round 1 defects

| ID | Sev | What | How to see it |
|---|---|---|---|
| **D1** | **P1 - blocks release** | `test_attendance_request_shift_346.py` (a file the engineer did not run) now **fails, 3 of 5 tests**: `test_approving_corrects_the_day_instead_of_refusing`, `test_a_named_shift_still_matches_only_that_shift`, `test_a_named_shift_updates_its_own_row`. Its fixture files a no-time **On Duty** request on a no-scan Absent day, which decision 1 now refuses ("This day has no punches, so a request with no time would leave it held with no hours. Add the times the person came in and left."). CI would go red. The engineer's list of "13 files to repair" missed it, because the ~36 other files were "not checked". It needs the same one-line fix as the other 13 (file it as a request that predates the rule). | `bench --site a789fresh run-tests --module alvoraa_portal.tests.test_attendance_request_shift_346` -> `FAILED (errors=3)`. Proof it is this slice and nothing else: **not run** (I did not run the module with the new refusal switched off). Inference: the error text is the new sentence from this slice and the fixture files On Duty with no time on an Absent day, which decision 1 refuses. The same family: the five `test_levels_177*` files (see D1b). |
| **D1b** | **P1 - blocks release (cause partly unproven)** | Five slice-177 files fail on `a789fresh`: `test_levels_177` 30 errors of 43 tests, `_fixes` 33 of 36, `_qa` 20 of 27, `_spike` 9 of 9, `_views` 19 of 24 (111 errors; `_http` 7 of 7 pass). 109 of the 111 errors I grepped say "This day has no punches, so HR needs the times..." (the ALV-770 sentence for missed-punch reasons, already on `origin/dev`), one says the new slice-207 sentence. So most are probably failing on the base too; **not proven**, I did not run these files on `origin/dev` code. They are red now either way and the engineer never ran them. | `bench --site a789fresh run-tests --module alvoraa_portal.tests.test_levels_177` |
| **D2** | P3 | The manager form puts the person's name into the page as **markup**, not text, in three of its red lines ("{name} left before coming in...", "The two times are the same. Pick when {name} came in..."). `acAtVerdict` builds the text with `drT(...)` and hands it to `innerHTML`; only the green line escapes the name (`gpEsc`). A name such as `<img/src=x/onerror=...>` becomes a real element. Real risk is small: Frappe may strip markup when an Employee is saved (**not checked**), and a manager only sees their own reports. Fix: escape the name in those lines. | Two checks fail in the new DOM file: `node alvoraa_portal/tests/portal_away_times_789_qa_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html` -> "markup in the person's name does not become an element in the order-of-times line" and "nor in the same-times line". I left them red on purpose, so the DOM runner shows 1 failed file until D2 is fixed. |
| **D3** | P3 | The employee's own box "Anything HR should know" looks optional (the prototype draws it so, and the form says a person's own reason is "enough"), but the server refuses a timed request with no words: "Say why, so HR can decide. A reason is needed on every request." The person presses **Ask HR to fix this day**, the call goes out, and the refusal shows beside the button. Nothing is lost, but it is one wasted press and the screen did not warn. Either mark the box Required when the two boxes show, or drop the server rule for the employee's own request. Owner to choose. | Python `test_Q32...` (server refuses). DOM file: "FINDING-CHECK: the page lets an own request with times go with no written reason" passes = the page sends it. |
| **D4** | P4 | For a person with **no shift**, a call that does send times gets "Two times can be added only to a short day: one worked at least 2 hours under its shift. This day is not one. Add one time, or ask HR." That advice is wrong for a day with no shift. The phone form hides the boxes there, so only Desk or a direct call reaches it. | `test_Q21...` prints the sentence. |
| D5 | P4, note only | The engineer's note says the proof rule "uses the typed-request setting" (the *fix* switch). It uses the **missing-time (held) switch**, the same one Add missing time uses. So a company with only the missing-time proof switch on is now asked for a file on a timed On Duty request, where a no-time On Duty used the other switch. Not wrong, but the note is. | `test_Q34...` |

Not defects, but the owner must know (behaviour changes):

1. **Slice-177 levels - confirmed.** Under the company rule `manager_only`, an employee's own On Duty request **with times** is stamped **"Manager then HR"**; the same request with no times is stamped **"Manager only"**. A manager's or HR's request is "HR only" either way. Proven by `test_Q28...` (prints both stamps).
2. **A request with one time on a held day keeps the reason the person chose.** Before, any reason plus a time was rewritten to "Forgot to Punch Out" / "Forgot to Punch In". Now On Duty + one time on a one-scan Held day stays On Duty, and approval makes the day Present. `test_Q18...`
3. **A day off:** a timed request on a day off is accepted and approved with real hours (8.58 h, Present, not held). A no-time request on a day off is refused by Frappe HR itself ("Holiday ... Skip"), not by this slice. `test_Q20...`
4. **Old waiting no-time requests stay approvable** (decision 12) - and they still approve into **Present with 0.0 hours** (Work From Home keeps its label, also 0.0 h). That was true before. It is exactly what decision 13 (existing held On Duty days) is meant to clear; not built. `test_Q10...` prints it.
5. **Thirteen older test files were changed so their no-time On Duty fixtures "predate the rule"** (the filing refusal is switched off in the fixture). Those tests no longer prove that a no-time away request can be filed (correct now). They still prove what they were written for. This is a fixture that differs from what a user can do today; it matches data that real tenants already hold. Acceptable, and named here so nobody reads those tests as proof of filing.

### Round 1 counts, all from my own runs today (two batch summaries added together where `bench` prints two)

- New QA Python file `test_away_reason_times_alv789_qa.py`: last full run **34 tests, 33 pass, 1 fail** on `a789fresh`. The one failure was Q34 as I first wrote it (my wrong guess about which proof switch applies). I rewrote Q34 and removed one wrong line from Q31 afterwards. **Neither edit has been re-run in the file as it stands now.** Q34 as rewritten was never run. On `ci_site` the 30 tests then in the file all passed (the 3 that failed there were my day-off fixture leaking, fixed and re-run singly: Q20, Q21, Q28, Q29 pass).
- Engineer's `test_away_reason_times_alv789.py`: 18 run, 18 pass, on `a789fresh` (took 2,514 s that time because the machine was busy).
- ALV-770 trio on `a789fresh`: 34 + 31 + 17, all pass.
- `test_held_day_085` with `scripts/alv392_held_backfill_grace.py` made available (written into the container through standard input, no repo change): **52 run, 52 pass**. So the engineer's 6 failures were only the missing script; not real.
- DOM runner, whole: **83 files run, 0 not run, 1 failed** (my new file, 31 checks pass and 2 fail on D2). The engineer's DOM file: 38 pass, 0 fail.
- Not recorded: a clean full `bench run-tests --app alvoraa_portal`.


## What I ran, and what each result is

| Module (engineer's fixture files) | Tests | Result |
|---|---|---|
| test_attendance_correction | 151 + 19 = 170 | pass |
| test_bulk_fix_096 | 44 | pass |
| test_attendance_proof_103 | 27 | pass |
| test_attendance_proof_103_b | 24 | pass |
| test_decide_refusals_alv434 | 4 | pass |
| test_attendance_doors_085 | 16 | pass |
| test_company_scope_085 | 20 | pass |
| test_leave_063_rules | 43 | pass |
| test_punch_fix_simplify_qa | 20 | pass |
| test_decided_as_045 | 20 | pass |
| test_decline_scope | 11 | pass |
| test_withdraw_after_decline | 6 | pass |

Sample of the other files that mention the four reasons (not run by the engineer). 43 files mention them; 18 were the engineer's. Of the other 25 I ran 25:

| Module | Tests | Result |
|---|---|---|
| test_punch_fix_087 | 134 | pass |
| test_punch_fix_simplify | 40 | pass |
| test_bulk_fix_096_qa | 21 | pass |
| test_held_team_086 | 34 | pass |
| test_alv291_attendance_fix | 5 | pass |
| test_attendance_request_shift_346 | 5 | **FAIL, 3 errors (D1)** |
| test_unchanged_request_alv476 | 5 | pass |
| test_confirm_switch_alv430 | 13 | pass |
| test_acting_for_report_191 | 37 | pass |
| test_absent_194_rules | 19 | pass |
| test_absent_197_call | 26 | pass |
| test_held_reminders_104 | 39 | pass |
| test_employee_window_084_independent | 18 | pass |
| test_proof_file_guards_alv636 | 15 | pass |
| test_home_api_042 | 27 | pass |
| test_inbox_counts_034 | 19 | pass |
| test_inbox_parts_042 | 32 | pass |
| test_levels_177 | 43 | **FAIL, 30 errors (D1b)** |
| test_levels_177_fixes | 36 | **FAIL, 33 errors** |
| test_levels_177_http | 7 | pass |
| test_levels_177_qa | 27 | **FAIL, 20 errors** |
| test_levels_177_spike | 9 | **FAIL, 9 errors** |
| test_levels_177_views | 24 | **FAIL, 19 errors** |
| test_org_figures_012 | 18 | pass |
| test_portal_security_010 | 50 | pass |

The two files `test_acting_for_report_191` and `test_portal_security_010` are counted as both batches (37, 50). Remaining files that mention the reasons were the ones listed above plus the engineer's; none left unrun except those in the "Not run" section.


## Break tests (each test seen to fail, by name, for the right reason)

Method: the module's own source is re-run in the same process with ONE string changed (`scratchpad/breaker.py`, piped to the container on standard input; no repo file touched, no copy into the container), then the named tests are run and the names of the failures are printed. The DOM breaks do the same to `portal.js` in memory (`jsbreak.js`). Run on `ci_site`.

| # | What I switched off | Tests that failed (by name) | Reading |
|---|---|---|---|
| B1 | the no-time refusal for the four reasons | Q05, Q06 | proven |
| B2 | the half-day-with-times refusal | Q12 | proven |
| B3 | the out-before-in refusal (back to the quiet swap) | Q13, Q14 | proven |
| B4 | Work From Home keeping its status | Q01, Q02 | proven |
| B5 | the manager's door for times | Q14, Q27 (controls) | proven |
| B6 | the several-days-with-times refusal | Q03 | proven (a different sentence still stops it, so the server refuses a range with times even with this off) |
| B7 | clearing a client's manager stamp | Q26 | proven |
| B8 | "a reason is needed" with times | Q32 | proven |
| B9 | times ignored altogether | Q01, Q13, Q15, Q23, Q24, Q25, Q31 | proven |
| B10 | no-time refusal also at approval | Q10 | proven |
| B12 | the new rule also covering a range | Q11 | proven |
| B13 | no-time refusal also on an unmarked day | Q19, Q21 | proven |
| B16b | the raiser may decide their own request (both layers: `attendance_doors` and `not_yours_yet`) | Q07 | proven. One layer alone did NOT fail it (B16: 0 failures) - the refusal is held twice |
| B17b | a non-HR person may decide (three layers) | none | **NOT proven.** Q08 (employee cannot decide their own) still passes with three gates off, so a fourth gate (Frappe's own permission) holds it. Q08 is a control, not proof |
| B15/B18 | company scope off in two places | none | **NOT proven.** Q09 (HR of another company) passes with both scope checks off; another layer holds. Q09 is a control, not proof |
| JB1 | own payload without the times | 9 DOM checks incl. the four "own payload" ones and both 12-hour ones | proven |
| JB3 | boxes for every reason | "changing to Other removes the boxes", "stale pick is not sent with Other", "back to Choose a reason" | proven |
| JB4 | boxes on a Present / Held day | "no boxes: day already Present", "no boxes: day Held" | proven |
| JB6 | PM not added | the 12-hour checks | proven |
| JB7 | no double-press guard | "two quick presses make one call (2)" | proven |
| JB8 | several days still send times | the three "several days ... the old five keys" checks | proven |

Q18, Q19, Q20, Q21, Q22, Q28, Q29, Q30, Q31, Q33, Q34 are checks of behaviour and measurements. They were not break-tested one by one; Q19, Q21 were (B13), Q22 was not.

## Traceability: decision / design sentence -> test

| Source | Test | Result |
|---|---|---|
| 1 times a must, one-day no-scan Absent day, employee and HR | Q05 (REST employee and HR, all four), Q06 (Data Import style), engineer `test_no_time_away_request_is_refused...` x2 | pass, B1 |
| 2 day with scans unchanged | Q17 (two times refused with the short-day sentence, no-time files), Q18 | pass |
| 3 no pre-fill | DOM "decision 3: the four hour and minute lists start empty" | pass |
| 4 range: no times | Q03 (times refused), Q11 (no times, approved as before) | pass, B6, B12 |
| 5 slice-096 bulk unchanged | Q30 (five-day range and one day through `raise_for_report`) + engineer's | pass |
| 6 night shift | Q15 (22:05 to 05:55 next day: Present, 7.83 h), Q16 (out before in on a night shift still refused) | pass |
| 7 half day with times refused | Q12 (employee, HR, Administrator); a half day with no times still files | pass, B2 |
| 8 no shift | Q21 (no times files; times refused, sentence weak: D4); DOM engineer S16 | pass, D4 |
| 9 withdraw, cancel, undo | Q23 (withdraw: day stays Absent, nothing written), Q24 (undo after approval, On Duty and Work From Home: day back to Absent, two punches kept as set aside), Q25 (cancel refused) | pass |
| 10 Work From Home keeps its status | Q01, Q02 | pass, B4 |
| 11 late marks as a missed punch | **not tested** (read only by the engineer, and by me). Untested control | gap |
| 12 old waiting no-time approvable | Q10 (all four) | pass, B10 |
| 13 existing held On Duty days | not built | gap, by decision |
| 14 boxes in the Tell HR form | DOM, every check; payload for each reason, each door | pass |
| Owner point 1: several-days note | DOM exact text of both lines; payload has none of the times | pass, JB8 |
| Owner point 2: left before came in | Q13 (employee, four reasons, same minute too), Q14 (manager, first name only), DOM S7 | pass, B3 |
| Owner point 3: Work From Home label | engineer DOM "point 3"; Q02 after approval | pass |
| W1 to W7, W13, W14 (exact) | DOM `portal_away_times_789_qa_test.js` compares the full text | pass |
| W8 to W12, W15 to W18 | engineer's DOM file by pattern; W15 by Q12 | pass |
| Employee, manager for a report, HR on Desk, REST, Data Import | Q01 (employee), Q14/Q27 (manager), Q07 (Desk HR), Q04 / Q05 (REST), Q06 (import) | pass |
| Raiser cannot approve their own | Q07 (HR filer), engineer (manager) | pass, B16b |
| Manager cannot raise outside the team | Q27 (skip-level and direct control), engineer (stranger) | pass |
| Acting stamp cannot be forged | Q26 (employee, HR, manager, Administrator, REST) | pass, B7 |
| Company scope (HR of another company) | Q09 | pass, **not break-proven** |
| Slice-177 levels | Q28 | confirmed, behaviour change 1 |
| Day already has scans / unmarked day / day off / no shift | Q17 / Q19 / Q20 / Q21 | pass |
| Two requests on one day | Q22 | pass |
| Query count | Q29 | see below |
| Security and privacy items | This slice has no `01c` file. The impact analysis names: client never sends In/Out (DOM payload keys + `test_the_client_never_chooses...`), forged stamp (Q26), manager held to employee limits (Q27), raiser cannot decide (Q07). **Untested controls:** "no log line carries a name, time or reason" (not asserted by anyone), and counsel's view on a self-typed working-time record (not asked) | gaps |

## Measured numbers (test Q29, `ci_site`, second run of each, SQL calls counted)

| Act | Timed away (new) | Same two times, older Add missing time door (ALV-770) | No-time On Duty on a day with scans |
|---|---|---|---|
| Filing | **30** | 32 | 30 |
| Approving | **95** | 95 | 51 |

A timed away request costs the same as the ALV-770 two-time request it reuses. A no-time away request can no longer be filed on a no-scan Absent day, so the like-for-like no-time figure is the day-with-scans one; approval is dearer because it writes two punches and re-judges the day (same as ALV-770). Budget: the NFR file sets no figure for this path; I assert only that the new path is within +15 of the ALV-770 one. Wall-clock: **not measured** (the host was loaded by another stack; the engineer's 18-test file took 111 s on `ci_site` and 2,514 s on `a789fresh` once while the machine was busy, 185 s on a quiet run).

## Prototype against the build, scene by scene

Method: I rendered the prototype's form and the real `acForm` side by side in jsdom for the scenes: first screen, On Duty chosen, times filled, out before in, manager one day, manager several days (and read the code for the rest). Words matched on every one of those. Differences:

| # | Difference | Source |
|---|---|---|
| 1 | Manager's reason list is the full list on a one-day request; the prototype cuts it to the four | engineer's #1, confirmed |
| 2 | Manager's "Last day" is a date input, not the prototype's drop-down; the helper line reads "First day: Fri 11 Dec 2026." (year added) | engineer's #2, confirmed, plus the year |
| 3 | Pickers start at AM / AM (as the prototype), the older ALV-770 pickers start at PM | engineer's #3, confirmed |
| 4 | Hidden group names for screen readers | engineer's #4, confirmed |
| 5 | The manager's form checks the order of the times but not the shift window | engineer's #5, confirmed |
| 6 | When boxes show, the page's own proof check is skipped | engineer's #6, confirmed |
| 7 | The manager form decides "no scans" from the month list | engineer's #7, confirmed by reading |
| **8** | **New:** with several days chosen the built form also shows the long existing line "Several days: only reasons that put a day right are offered. A reason that lowers a day, or needs its own words, is for one day at a time." and a count of Absent days; the prototype shows only "Covers 2 days, ..." | seen in the render |
| **9** | **New:** the manager's blue line is the product's existing words ("You are asking HR to count Meera's 11 Dec. HR decides. Your name, Arjun Nair, is on this."; for several days "...HR decides once, for all 2 days...."), not the prototype's "HR decides this. Your name goes on the request, so they know you are standing behind it." The button for several days reads "Ask HR to fix 2 days", not "Ask HR to fix this day" | seen in the render |
| **10** | **New:** on a night shift, before the person's day sheet has loaded, the page treats any time before the shift's *start* as after midnight. The prototype uses the start of the *punch window* (20:00 for a 22:00 shift). So a 21:30 arrival picked in that moment is read as next-day 21:30. Once the day sheet loads the page uses the server's window. Brief and narrow; the server decides in the end | read in `acAtPicked` |
| 11 | In the prototype the "File block: unchanged, not drawn" is a placeholder; the build draws a file box only when the company asks for proof | by reading |

I did not compare the "After sending" and "HR decides" scenes by render. The waiting view is the existing ALV-770 view: `punch_fix.day_sheet` returns both typed times and the note for a waiting On Duty request (`test_Q31`), and the page draws them as the existing "you asked for this" rows (by reading `acPfPaint`). The HR card is the existing card (the engineer's DOM test draws it). **Not checked on a real phone or in a real browser.**

## Not run

- A real browser and a real phone. Screen reader, 200% text, Hindi.
- `bench run-tests --app alvoraa_portal` (the whole app). I ran the files listed above only.
- `hrlocal-bench`, dev, production: not touched.
- The two proof gaps in the break table (B17b, B15/B18), Q22 by break, and decision 11 (late marks).

## Manual tests for a person (needs this build on dev - it is **not on dev yet**)

Everything below is for a tester who has never seen the code. All names are made up. Where I could not read a label from the code I say "ask the System Manager".

**Setup (once, ask the System Manager).** Make these three people with logins, all on a 9:00 AM to 6:00 PM shift: **Meera Rao** (employee), **Arjun Nair** (Meera's manager, set in Meera's "Reports To"), **Hema Joshi** (HR Manager). Make two past days for Meera, each inside the last 7 days: day A and day B, both marked **Absent**, no scans at all (ask the System Manager to confirm on the Attendance list in Desk: `https://dev.alvoraa.co/app/attendance`, filter Employee = Meera Rao, Status = Absent). In these cases "day A" and "day B" mean those two days. Put the day in the text of your result.

**How to reach Meera's day (employee, used in M1 to M5).** ESS portal (not Desk). Open `https://dev.alvoraa.co/hrms-employee`, sign in as Meera. Left menu, click **Attendance**. Click day A in the month. The day panel opens. Click the link **Something wrong? Tell HR**. The form "What went wrong?" opens.

**How to reach the manager's form (used in M6, M7).** ESS portal. `https://dev.alvoraa.co/hrms-employee`, sign in as Arjun. Left menu, click **Attendance**. Click **Search by name or ID**, type Meera, pick Meera Rao. Click day B. The form "What went wrong?" opens.

**How HR decides (used in M3, M5, M8).** ESS portal. Sign in as Hema. Left menu, click **Approvals**. Find Meera Rao's card (it names the reason in the first line). Buttons on the card: **Approve** and **Decline**.

| ID | App / screen | Who | Steps | You should see | It is a Fail if | Why it matters | Result |
|---|---|---|---|---|---|---|---|
| M1 | ESS portal, Attendance, day panel, form "What went wrong?" | Meera | Reach Meera's day (day A). In "What went wrong?" choose **On Duty**. | Two question blocks appear: "When did you come in?" and "When did you leave?", each tagged "Required", all lists empty. A line: "HR sees these as times you typed, not scans." Under the reason: "The day would be marked Present." | The boxes are missing, or already filled | The owner asked that times are entered, not guessed | Not run |
| M2 | same form | Meera | Same form. Choose **Work From Home**. | "The day would be marked Work From Home." and the two boxes | It says Present | Work From Home must keep its name in the figures | Not run |
| M3 | same form, then Approvals | Meera, then Hema | (1) Choose **Field Work**. (2) In "When did you come in?" pick 9, 40, AM. In "When did you leave?" pick 6, 15, PM. (3) You should see: "You came at 9:40 AM. It will be your IN. You left at 6:15 PM. It will be your OUT." (4) In "Anything HR should know" type "Client visit, Noida". (5) Click **Ask HR to fix this day**. (6) Sign out. Sign in as Hema, **Approvals**, find the card, read it, click **Approve**. (7) Sign in as Meera, Attendance, day A. | After (5): "Sent to HR." and the day shows "Waiting for HR" with 9:40 AM IN and 6:15 PM OUT marked as asked. The card (6): "Meera Rao - Field Work", "Asks to add 9:40 AM as IN, 6:15 PM as OUT - typed by the employee, not scanned". After approve: day A is Present with 8h 35m (6:15 PM minus 9:40 AM), both times shown, **not Held** | The day is Held or has 0 hours; the times are shown as scans | This is the whole feature | Not run |
| M4 | same form | Meera | Reach day A or B (a different Absent day). Choose **On Duty**. Pick only the first time (9, 40, AM). Leave the second empty. In "Anything HR should know" type "x". Click **Ask HR to fix this day**. | A red line beside the button: "Add when you came in and when you left." Nothing sent; no pop-up message at the bottom | A pop-up carries it, or the request is sent | A half-filled request must never leave | Not run |
| M5 | same form | Meera | Choose **On Duty**. Come in 6, 15, PM; leave 9, 40, AM. | Red line: "You left before you came in. Check the two times." Press **Ask HR to fix this day**: the same line beside the button, nothing sent | The request is sent, or the times are swapped quietly | A forgotten PM would record the opposite of what was typed | Not run |
| M6 | ESS portal, Attendance, manager's form | Arjun | Reach the manager's form (day B). Choose **On Duty**. | Questions read "When did Meera come in?" and "When did Meera leave?"; line "HR sees these as times you typed for Meera, not scans." | It says "you" | The manager acts for Meera | Not run |
| M7 | same | Arjun | Same form. Pick 9:40 AM and 6:15 PM. Type a reason in the "Reason" box. Click **Ask HR to fix this day**. Then change **Last day** to the next day and look at the form again. | "Sent to HR." After changing Last day: the boxes go and a note reads "No times for several days. They may stay held." and "For hours, send one day at a time." | The boxes stay for several days | Several days cannot carry one pair of times | Not run |
| M8 | Desk, Attendance Request, new form | Hema | Open `https://dev.alvoraa.co/app/attendance-request/new`. Employee = Meera Rao, From Date and To Date = day A (use a day with no request on it), Reason = **On Duty**, Explanation = "Desk entry". Leave **Missing Punch Time** empty. Click **Save**. | A red message: "This day has no punches, so a request with no time would leave it held with no hours. Add the times the person came in and left." | The request saves | HR on Desk must follow the same rule | Not run |
| M9 | Desk, same form | Hema | Same, but tick **Half Day**, set Half Day Date to the same day, type 9:40 in **Missing Punch Time** and 13:00 in **Second Missing Punch Time**. **Save**. | "A half day cannot have times. Remove one of them." | It saves | A half day is not judged from typed times | Not run |
| M10 | ESS portal, Attendance, day panel | Meera | Open a day that already has two scans (a normal Present day). Click **Something wrong? Tell HR**, choose **On Duty**. | No time boxes. The full list of reasons | Boxes show on a day with scans | Days with scans keep the old way | Not run |
| M11 | Old waiting request (needs a no-time On Duty request filed **before** this build and still waiting; ask the System Manager; if there is none, skip and write "Blocked") | Hema | Approvals, find it, click **Approve**. | It approves (no error). Day becomes Present with 0 hours (known, decision 13) | "This request has no times..." refusal | Old requests must not get stuck | Not run |

Screenshots: none taken (the build is not on dev). The prototype `docs/slices/207-away-reason-times/prototype-v1/index.html` shows each screen with made-up people.
