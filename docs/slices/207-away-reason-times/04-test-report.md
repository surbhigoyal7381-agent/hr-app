# Slice 207 (ALV-789): test report - times on On Duty, Work From Home, Field Work and Training


# ROUND 4 (25 Dec 2026) - test of the same-day rule, the small fixes and the whitespace fixes

Tested by the test engineer, not the author. Head tested: **316a2b48**; my round-4 test commits sit on top (final SHA at the end of this section). Local only. Nothing pushed, nothing deployed.
Stack: `a789-bench`, `a770-db`, `a770-redis`; site **`a789fresh`** (a fresh site, built the way `ci.yml` builds `test_site`). The app folders are bind-mounted from this worktree. **I used `docker restart a789-bench` three times (to clear a stale view of a changed file) and no `docker cp`.** `hrms` is mounted from another worktree (`.claude/worktrees/188-prove/hrms`); this slice changes no `hrms` file; not checked that the trees are equal. One test stream at a time; `hrlocal-*` and other sessions' containers not touched.

## Verdict (round 4): PASS

The same-day rule holds at every door I could reach (portal own, manager one day, manager range, several people, Desk, REST, two kinds of edit), the page leaves the four reasons out at once, and the whitespace and reason-change fixes work. Every new test fails when its fix is switched off. No defect above P4. Nothing was run in a real browser or on a phone.

## What the same-day rule does, as I proved it

On Duty, Work From Home, Field Work and Training cannot be sent for a day that includes today. The sentence is "These reasons can be sent from tomorrow, with both times."

| Door | Test (my file `test_away_today_alv789_qa4.py`) | Result |
|---|---|---|
| Portal, own, one day today, with and without times, 4 reasons | T1 | refused with the exact sentence; nothing created |
| Portal, own range ending today (and a range ending yesterday gets no such sentence) | T2 | pass |
| Desk and REST insert for today, as employee / HR / Administrator; a range on Desk | T3 | exact sentence |
| Manager, one day, and a range ending today | T13 | exact sentence |
| Several people (`send_bulk`) | T14 | row says "Not sent. These reasons can be sent from tomorrow, with both times."; 0 filed |
| Edit moves an HR-filed timed request onto today; reason changed to On Duty on a today request | T7 | exact sentence; an edit that moves nothing still saves |
| Page: today's row (own and manager), manager range ending today, and back to a normal day | section 12 of `portal_away_times_789_qa_test.js` | the four reasons are left out of the list at once; the line is shown; sends nothing |

Controls (what must NOT change): a missed-punch fix for today is filed, and "Other" for today never gets the sentence (T4, T15); a night shift that began yesterday still takes 22:05 and 05:55 and the same worker is refused for today (T5); an old waiting request dated today still saves on another edit and is approved (T6); a manager's range ending yesterday is not refused (T15); a half-day tick on an old no-time away request still saves (T7d, recorded, by design).

**Small fixes.** The reason of a request with times cannot be changed ("The reason cannot be changed on a request that has times. Take it back and send a new one."): T8, three targets.

**Security N3 (spaces round the reason).** Six spellings: "On Duty ", " On Duty", "On Duty\t", "On Duty" + no-break space, no-break space + "On Duty", tab + "On Duty" + newline.
- Desk and REST: the exact today sentence for every spelling (T9). On another day the spaced spelling behaves exactly like the clean one, and with times it is stored trimmed as "On Duty" with both times (T10). On an edit, trimmed too (T12).
- **Recorded, not a bug:** at the two portal endpoints (own and manager) a spaced reason does not match the list of four, so it does not get the today sentence. It gets an older refusal ("...is not one of the reasons on offer", or "Say whether the missing punch was in or out") and nothing is filed. The route is closed, only the words differ. The page never sends a spaced reason (a drop-down).
- A no-break space inside the word is not a reason at all (T11, control).

## Break tests, round 4 (in-process, no repo edit; each new test seen to fail)

| Break | Failed, by name |
|---|---|
| B1 rule off everywhere | T13, T14, T1, T2, T3, T9 |
| B2 "today" not covered (`<` for `<=`) | T13, T1, T3 |
| B3 range end ignored | T13, T2, T3 |
| B4 Desk/REST new-document line removed | T3, T9 |
| B5 portal and manager doors off, document hook left | T13, T14, T1 (the exact sentence is not reached at the doors, so the door layer is covered) |
| B5b doors and hook off | T13, T14, T1, T2, T3 |
| B6 edit rule removed | T7 |
| B7 trim off in the hook only | T12 |
| B7b trim off in the hook and the first hook | T12, T9 |
| B8 reason-change refusal removed | T8 |
| J1 page: own-row filter off | 4 checks fail |
| J2 page: range ending today ignored | 1 check |
| J3 page: sentence not shown | 2 checks |

**Not proven by a break:** T10 (does not fail under B7b: another layer also answers for the clean spelling), and T11 (a control by design).

## Does `todayable()` hide anything? (task B)

`todayable()` (in `tests/utils.py`) switches the today rule off in `CorrectionCase.setUp` (170 tests in `test_attendance_correction`) and in `test_employee_window_084_independent` (18 tests). I ran both with it turned off: **12 tests fail** (9 of 170 and 3 of 18):

`test_a_range_that_starts_too_early_is_refused_whole`, `test_the_joining_day_is_allowed_on_its_own_and_only_that`, `test_a_manager_can_raise_one_for_a_report`, `test_it_records_who_vouched_for_the_day`, `test_a_future_end_is_not_limited`, `test_moving_a_draft_back_is_refused_and_the_old_dates_stay`, `test_zero_means_today_only` (two failures), `test_and_the_button_works`, and in the other class `test_AC15_to_17_joining_day_alone_is_allowed_however_old_and_nothing_else`, `test_a_zero_is_not_blank_today_only`, `test_joining_day_inside_the_window_needs_no_exception_and_a_range_is_fine`.

They use On Duty for a day or range that includes today. With the rule on they would be refused with the today sentence before the filing-window sentence is reached. So these 12 no longer prove "the filing-window and joining-day rules are applied to the four reasons for a range that includes today". Does another test prove it? **Partly.** My T1 to T14 and the engineer's own today tests prove the today rule itself. The window logic does not read the reason (inference from reading the code, not proven by a test). So this is a small gap in the combination, not in either rule. The engineer's test that a filing limit of 0 stops the four reasons for an employee was read; I did not run it separately outside the chain. Nothing is hidden about the rule itself. Severity P4.

## Static checks (ran them on the host)

`check_min_app_version.py --self-test` OK; `check_min_app_version.py` OK (floor 0.1.0, 0 store releases); `check_app_integrity.py` 1375 checks OK (the doctype-shadowing check skipped: no bench path); `check_api_paths.py --max 0` OK; `check_design_system.py` OK; `check_portal_handlers.js` OK; `check_portal_trays.js --static` 0 problems; `check_brand_spelling.py` OK.
**Ruff** (0.6.9, not blocking in CI): the whole repo already has 2,101 errors. On files this slice changed, the slice adds 1 in `attendance_correction.py` (UP031, percent-format in the new log message), 2 in `held_reminders.py` (UP031, and I001 import order in `tell_employee`), and a few in the engineer's new test file (3). Style only. P4.

## Neighbour runs on the final head (task C)

**Ran it**, on `a789fresh`, one stream, `bench --site a789fresh run-tests --module alvoraa_portal.tests.<module>` per module (45 modules; both batch summaries added up, `test_attendance_correction` printed two: 170 in all; `test_held_day_085` with `GITHUB_WORKSPACE=/tmp/ws`):

- **45 modules, 1,387 tests, 0 failures, 0 errors, every module ended `OK`.** (Round 3 had 43 modules and 1,342; the difference is my new module of 16 and the new tests in the engineer's files, plus two modules I added to the list.) The first five: `test_away_today_alv789_qa4` 16, `test_away_reason_times_alv789_qa` 49, `test_away_reason_times_alv789` 39, `test_attendance_request_shift_346` 5, `test_attendance_correction` 170. The full per-module list is in `/tmp/chain5.log` inside `a789-bench` (not kept in the repo).
- **Whole DOM runner** (`node scripts/run_dom_tests.js`, host Node and jsdom): **84 run, 0 not run, 0 failed.** My own DOM file `portal_away_times_789_qa_test.js` alone: 58 checks, 0 failed.
- **Static checks and ruff:** see above. All the static checks pass.
- The 50-row draft trap (F-C): drafts were cleaned before the run (0 left); `test_attendance_proof_103_b` and `test_punch_fix_087` passed.
- The pinned test clock puts "today" on 20 Nov 2026 on this site, which is a holiday in the fixture; my Desk/REST helper sets Include Holidays so the test reaches the today rule instead of the holiday refusal.

## Defects and findings, ranked

No P0, P1, P2 or P3.

- **P4 (record): the words at the two portal endpoints for a spaced reason.** "On Duty " sent straight to `raise_correction` / `raise_for_report` is refused, but with an older sentence rather than the today sentence, because the endpoint compares the raw word. Nothing is filed. Desk and REST trim and give the exact sentence. The page never sends a spaced word. Owner: engineer, only if the words matter.
- **P4: `todayable()` hides a combination** (12 tests, above): the four reasons plus a range that includes today, against the filing-window and joining-day sentences. The today rule itself is proved separately.
- **P4: ruff** adds 1 + 2 style errors in the slice's source files (UP031, I001). CI step is not blocking.
- **P4 (inference, not tested): browser clock and site clock** near midnight on two forms.
- **Open items carried from rounds 1 to 3, unchanged:** F4, R9, R10, R11 (see Round 3 and earlier; none was touched this round and I did not re-test them beyond the neighbour runs above).

## Not checked in round 4

- **A real browser and a phone.** All page checks are in jsdom (host Node). The browser clock and the site clock are not the same clock: `arTodayCheck` and the several-people form use the browser's date, the server uses the site's date. Near midnight they can differ for a few hours; the server still refuses, so the person sees the server sentence. Inference from reading, not tested. P4.
- **The new-look sheet (`next-time.js`, preview only).** I did not write my own test; the engineer's `next_time_pay_test.js` runs inside the DOM runner (counted below if it ran).
- The nbsp and spaced-reason words at the two portal endpoints (above) are recorded, not changed.

## Manual test cases for a person (round 4: the same-day rule)

**Setup for every case.** Use made-up people only. You need: an employee who can sign in to the portal (call her Asha Test), her manager (Ravi Test), and an HR user. All dates below are "today" on the site, meaning the date the site shows on the portal Home page. Do each case in order. Cases M1 to M3 need nothing from earlier cases. M5 needs a request sent in M4's step 6.

**How to reach the portal Attendance day panel (used in M1, M2, M3).** Open `https://dev.alvoraa.co/hrms-employee` and sign in. In the left menu click **Attendance**. The month list shows each day as a row. Click today's row. A panel opens with **What went wrong?** and a drop-down.

**M1. Employee: the four reasons are not offered for today.** Portal (ESS), screen: Attendance, today's row.
1. Sign in as Asha Test (Employee). Reach the day panel above, on today's row.
2. Open the drop-down **What went wrong?** ("Choose a reason...").
You should see: **On Duty, Work From Home, Field Work and Training are not in the list.** The line "These reasons can be sent from tomorrow, with both times." is shown under the form. Other reasons (for example the missed-punch reasons that the row already offers) are still in the list.
It is a Fail if: any of the four is in the list for today, or the line is missing.
Why it matters: the owner decided on 25 Dec that nobody should fill in the whole form and be refused at the end.
Result: Not run / Pass / Fail / Blocked

**M2. Employee: an earlier day still offers the four reasons.** Portal (ESS), screen: Attendance, a row for a day in the past that is Absent.
1. Same sign-in. In the Attendance month list click an earlier Absent day.
2. Open **What went wrong?**.
You should see: the four reasons are in the list, and the line "These reasons can be sent from tomorrow, with both times." is NOT shown.
It is a Fail if: the line shows on a past day, or the four are missing.
Result: Not run / Pass / Fail / Blocked

**M3. Manager: the day panel for a report, for today.** Portal (ESS), screen: Attendance, "Whole team".
1. Sign in as Ravi Test (the manager). Left menu, **Attendance**. Click **Search by name or ID**, then **Whole team**. Pick Asha Test and open today's row.
2. Open the reason drop-down.
You should see: the four reasons are not offered and the line is shown.
3. If the form has a last-day box, set the last day to today and look again; then set it to yesterday-only ranges (first day two days ago, last day yesterday).
You should see: with last day = today the four are left out and the line shows; with last day = yesterday they are offered and the line is hidden.
It is a Fail if: a range that ends today still offers the four.
Result: Not run / Pass / Fail / Blocked

**M4. Side-menu Attendance Request page.** Portal (ESS), screen: Attendance Request.
1. Open `https://dev.alvoraa.co/hrms-employee`, sign in as Asha Test. Left menu, click **Attendance Request** (it is shown only when your company has it turned on; if you cannot find it, ask the System Manager).
2. In **From Date** and **To Date** pick today's date.
3. Open the **Reason \*** drop-down.
You should see: the line "These reasons can be sent from tomorrow, with both times." under the drop-down, and **On Duty, Work From Home, Field Work and Training are greyed out / missing from the list** (Outdoor Work, Other stay).
4. Change **To Date** to a date earlier than today (and From Date to the same) and look again.
You should see: the line is hidden.
5. Choose **Other**, with today's date, and click the send button.
You should see: it is accepted as before (other reasons for today still work).
6. Pick From Date = To Date = yesterday, **Reason** = **On Duty**, type an explanation, send.
You should see: it goes, or it asks for the times as your company's rules say. It does not give the today sentence.
It is a Fail if: any of the four is accepted for a range that includes today.
Result: Not run / Pass / Fail / Blocked

**M5. Several people: a manager sends the four reasons for a range ending today.** Portal (ESS), screen: Attendance, Whole team, "Ask HR to fix the same days for several people". Needs a manager with at least two reports.
1. Sign in as Ravi Test. Left menu, **Attendance**, **Whole team**, click **Fix for several people**.
2. Tick two people. Set the days so that the range includes today.
3. Open the reason drop-down.
You should see: the four reasons are left out and the line "These reasons can be sent from tomorrow, with both times." shows. The send button is the page's own ("Send to HR" or "Ask HR to fix N days").
4. Set the range to end yesterday.
You should see: the four are back; the line is hidden.
It is a Fail if: the four are still offered for a range that ends today.
Result: Not run / Pass / Fail / Blocked

**M6. Desk: HR files On Duty for today.** Desk, screen: Attendance Request (new).
1. Open `https://dev.alvoraa.co/app/attendance-request/new`, signed in as HR Manager.
2. Employee: pick Asha Test. From Date and To Date: today's date. Reason: **On Duty**. Tick **Include Holidays** only if today is a holiday for her. Click **Save**.
You should see: a red message "These reasons can be sent from tomorrow, with both times." and nothing is saved.
3. Change **Reason** to **Other** and Save. You should see: it saves.
4. Back in a new form, From Date and To Date = yesterday, **Reason** = "On Duty " typed with a space at the end. Save.
You should see: the reason is stored as **On Duty** (no space) after saving, and it follows the usual no-time rule for On Duty.
It is a Fail if: step 2 saves, or step 4 stores the space.
Why it matters: Desk has no drop-down, so the server must refuse it, not only the page.
Result: Not run / Pass / Fail / Blocked

**M7. Edit moves a request onto today (Desk).** Desk, screen: Attendance Request list. Needs an HR-filed timed request for a past day, still in Draft (make one first with HR: Reason **On Duty**, a past day, with both times).
1. `https://dev.alvoraa.co/app/attendance-request`, open that draft as HR Manager.
2. Change From Date and To Date to today. Save.
You should see: "These reasons can be sent from tomorrow, with both times." and the old dates stay.
3. Back at the past dates, change **Reason** to something else and Save.
You should see: "The reason cannot be changed on a request that has times. Take it back and send a new one."
It is a Fail if: either change saves.
Result: Not run / Pass / Fail / Blocked

**M8. New-look sheet (preview only).** ESS preview, screen: the new-look time sheet. Ask the System Manager how the preview is turned on; I did not check how to reach it. On today's day, the four reasons should be left out and the sheet should show "These reasons can be sent from tomorrow, with both times." Result: Not run / Pass / Fail / Blocked

**M9. Older features the change touches (quick pass).** Portal (ESS). (a) A missed-punch request for today on a one-scan day still goes (ordinary reasons). (b) A night-shift worker's On Duty for a day that began yesterday still takes both times. (c) A request already waiting that is dated today is still approved by HR. Result: Not run / Pass / Fail / Blocked each.

---

# ROUND 3 (25 Dec 2026) - test of the review fix round (two new owner decisions)

Tested by the test engineer, not the author. Head tested: **2505c2a2** (rebased on origin/dev f8ad2925); my earlier commits are rebased under it. Local only. Nothing pushed, nothing deployed.
Stack: `a789-bench`, `a770-db`, `a770-redis`; site **`a789fresh`** (built the way `ci.yml` builds `test_site`). The app folders are bind-mounted from this worktree, so **no `docker cp` was used this round**. `hrms` is mounted from `.claude/worktrees/188-prove/hrms` (not this branch; this slice changes no `hrms` file; not checked that the trees are equal; `a789fresh` was not migrated after the rebase, and nothing needed it). One test stream at a time; `a793-*`, `209-*`, `hrlocal-*` not touched.

## Verdict (round 3): PASS

Both owner decisions work on the server and on the page, and every new test fails when its fix is switched off (listed below). No new defect in the slice. Three smaller findings are listed (F-B, F-C, F-D); none blocks.

## What was tested, by owner decision

**1. "Ask for proof if either switch is on" (own timed On Duty / Work From Home / Field Work / Training request).**
- All four switch states, through the real endpoint (`raise_correction`): neither on -> files; ordinary only -> refused; held-day only -> refused; both -> refused. Refused before anything is created. `test_Q35`, `Q36`.
- What the page is told (`month()["proof_away"]`) is the same in all four states, and the older figure `proof_fix` is still the ordinary switch alone. `Q35`.
- The Desk / REST door: the request is stamped "proof required" in exactly the three asking states, approval then refuses it, the day stays Absent. HR filing for the person is never stamped. `Q38`.
- **Missing controls, added.** A no-time On Duty on a day with scans follows the ordinary switch alone (neither/held-day-only: files; ordinary: refused). An ordinary missed-punch request on a one-scan day follows the held-day switch alone (neither/ordinary only: files; held-day: refused). Both through the real endpoint. `Q37`. The engineer's version only called `proof_needed()` directly; this one files real requests.
- A manager's timed request is never asked and never stamped, in all four states. `Q40`.
- The switch is read fresh at each request (flipping it between two requests takes effect at once). `Q39`.
- Page: with times, the form follows `proof_away`; with no boxes (day with a scan) it follows `proof_fix`; a manager's form is not stopped. 6 checks in my DOM file.
- **The engineer's rewrite of Q34** (own, timed, ordinary only -> refused; held-day only -> refused with the proof sentence): read and run, passes; it fails under both break P1 and P1b below. It does not check the "neither on" state, which `Q35` does.

**2. "Tell the person at once, with both times" (manager files a timed request).**
- One Alert row, for the right person, in the exact words: "Your supervisor added On Duty 9:40 AM and 6:15 PM for 15 Nov. HR will decide. Tell HR if this is wrong." `Q41` (compares the whole sentence).
- None when the person files for themselves. `Q41`.
- Each of the four reasons names itself in the line. `Q44`.
- Filing survives a notice that cannot be written (the write is made to raise): the request is there, no row. The morning job then makes it, with both times, and a second morning run makes none. `Q43`.
- What the person sees in the portal (`notices.notices_feed`): one item with the same text, unread, kind `held`, link `/hrms-employee?grooming=<the day>`; a colleague sees nothing. `Q42`.
- One time only from a manager: refused (so no notice exists to word); several days with times: refused; HR filing a timed request in Desk: no notice. `Q44`. A manager's several days with **no** times: no notice (read from the code: the notice is written only when the request is timed or a held-day time; `Q30` files it and the old behaviour is unchanged) - inference, not asserted by a test.
- Night shift crossing midnight (22:05 to 05:55): "Your supervisor added On Duty 10:05 PM and 5:55 AM for 15 Nov." The day is the day the shift started. `Q45`.
- **Measured: database calls the notice adds to a manager's timed filing, `Q46`:** warm run 47 with the notice against 41 without = **+6** (first, cold run: 79 against 41, the extra being first-time cache reads). The engineer estimated about 4. Over the budget? No: the whole filing is 47 calls (an own timed filing is about 30; Q29 round 1).

**3. The other review fixes.**
- R2 (blocked day, no boxes, the no-time request still goes), R3 (lost connection says so), R5 (route words follow the boxes): the engineer's DOM checks, each broken and seen to fail (below).
- R4: the review card names the stored status (Work From Home stays Work From Home; the card's word equals the stored word). `Q49`.
- F2 (words needed on every door: employee REST, HR in Desk, Administrator): `Q47`. An old timed request with no words still saves and is approved, with its times: `Q48`. An old no-time request with no words still saves: `Q49`.
- F3 (an edit by the person cannot take the times off, cannot tick a half day over times): `Q48`, with the two sentences checked.

**4. `test_held_day_085`.** Run with `GITHUB_WORKSPACE=/tmp/ws` (the backfill script made available in the container through standard input in round 1): **52 run, 52 pass. Green.** Without that variable the file's own setup cannot find `scripts/alv392_held_backfill_grace.py` and six tests fail with "the backfill script is not at ..."; that is a path problem in the test, not in this slice. I did not run it without the variable this round [the 6 failures are the engineer's word; I saw them in round 1].

## Break tests, round 3 (each new test seen to fail without its fix; run in-process, no repo edit)

| Break | Failed, by name |
|---|---|
| P1 proof reads the held-day switch only | Q34, Q35, Q38 |
| P1b proof reads the ordinary switch only | Q34, Q35, Q38 |
| P2 document hook forgets the new rule (Desk / REST) | Q38 |
| P3 `raise_correction` forgets it | Q35 |
| P4 a missed punch also follows either switch (the control) | Q37 |
| P5 the page figure `proof_away` dropped | Q35 |
| N1 no notice on the manager door | Q41, Q42, Q44, Q45 |
| N2 a notice failure is allowed to kill the filing (the engineer did not break-test this) | Q43 |
| N3 second time left out of the line | Q41, Q43, Q44, Q45 |
| N4 reason word left out of the line | Q41, Q43, Q44 |
| N5 told twice (no already-told check) (the engineer did not break-test this) | Q43 |
| F2 words not needed | Q47 (Q32 does **not** fail: another layer refuses on the employee door; Q47 is the proof) |
| F2b old records without words made to fail | Q48 |
| F3a times can be taken off | Q48 (first version of my test did not fail; the "cannot be changed once sent" guard answered first for Administrator. I changed it to act as the person, then it fails) |
| F3b half day can be ticked | Q48 |
| R4 card says Present, not the stored word | Q49 |
| JS P1 timed form reads `proof_fix` | my DOM check "proof, timed, ordinary=false either=true" |
| JS P2 no-time form reads `proof_away` | my DOM check "proof, no times, ... held-day only" |
| JS R2 blocked day shows boxes | engineer's two R2 checks |
| JS R3 toast skipped | R3 check |
| JS R5 route ignores the boxes | R5 check |

Not breakable by a test (own request sends no notice): the own door never calls the notice; `Q41` asserts none, but I did not mutate the own door to call it [not proven by a break].

## Counts, round 3 (all my own runs today on `a789fresh`; two batch summaries added where `bench` printed two)

43 modules, **1,342 tests, 0 failed**. One module per line in `/tmp/chain4.log` in the container. Highlights:
- my QA file **49** (was 34; Q35-Q49 are new), engineer's file **28** (was 19), shift_346 **5**, levels_177 six files **43+36+7+27+9+24 = 146**, proof_103 / `_b` / `_c` **27 / 24 / 11**, held_team_086_proof 11, request_field_lock_185 7, proof_file_guards_alv636 15.
- ALV-770 trio **34 / 31 / 17**, attendance_correction **151 + 19 = 170**, bulk_096 **44** (+ `_qa` 21), punch_fix_087 **134**, punch_fix_simplify 40 (+ `_qa` 20), held_day_085 **52** (with `GITHUB_WORKSPACE`), doors_085 16, company_scope_085 20, held_team_086 34.
- held reminders and notices (found by searching for `held_reminders`, `tell_employee`, `_repair_told`, `is_told_text`, `proof_needed`, `notices_feed`): held_reminders_104 **39**, held_fixes_104 9, held_qa_104 15, held_statement_ceiling_104 2, notices_076 30, web_push_201 **92** (74 + 18), `_qa` 45, `_qa_held` 1, `_qa_r3` 19, portal_security_010 50.
- leave_063_rules 43, decide_refusals_alv434 4, decided_as_045 20, decline_scope 11, withdraw_after_decline 6.
- DOM: my file **44 passed, 0 failed** (was 38); whole runner **"DOM tests: 84 run, 0 not run, 0 failed"** (count is 84 as expected). Host jsdom, not the bench.
- I cleaned 33 leftover draft Attendance Requests off the site before the run (see F-C). `bench` was never run with `migrate`, `build` or `clear-cache`.

## Findings (none blocks)

| ID | Sev | What |
|---|---|---|
| F-B | P4 | The notice costs **+6** database calls on a manager's timed filing (the engineer's note says about 4). Small; the number should be corrected in the notes. |
| F-C | P3 | Old finding F-A is real and repeats: after this run the site again held **35 draft Attendance Requests**, left by some module of the 43 (not my file or the engineer's; both leave 0 when run alone). Because `to_review` lists only the oldest 50, a later `test_punch_fix_087` can fail with "0 != 1" on a site that has been used for many runs. A fresh CI site is not affected. Which module leaves them: not found. |
| F-D | P4, cosmetic | The page's file box is labelled "Required" by the ordinary switch only (the engineer says so). In a company with only the held-day switch on, the box does not say "Required", but the page does refuse an empty send with "Your company needs proof for this fix. ..." (checked, DOM). Wasted: none; the person is told before anything is sent. |
| note | | `git status` shows `05-review.md` and `06-security-review.md` modified in this worktree by someone else. I did not touch or stage them. |

## Prototype differences for the owner, full current list

From the engineer's first list: (1) the manager's reason list is the full list on a one-day request; (2) "Last day" is a date input and the helper line carries the year; (3) pickers start at AM / AM while ALV-770 pickers start at PM; (4) hidden group names for screen readers; (5) the manager form checks the order of the times but not the shift window; (6) the page's own proof check was skipped when the boxes show - **now changed: it applies proof when either switch is on (owner, 24 Dec)**; (7) the manager form decides "no scans" from the month list.
From my first round: (8) several days: the existing long line and a count of Absent days; (9) the manager's blue line uses the product's existing words; (10) night shift before the day sheet loads uses the shift start, not the punch-window start (the engineer's R10, still open); (11) the file box is drawn only when the company asks for proof.
Decided by the owner and built: (12) D3 the employee's reason is required on a timed request; (13) proof on either switch for the person's own timed request; (14) the person is told at once with both times when a manager files one; (15) a Work From Home request keeps that status; (16) on a day HR marked by hand or a final slip the form shows no time boxes and the no-time request still goes (R2); (17) with the boxes showing, the grey line, button and sent toast use the typed-time route words (R5); (18) a lost connection with times says so in a message (R3).
Still open, waiting for the owner (not changed, not tested as fixed): F4 HR editing the times of a manager-filed request and then approving it; R11 "Not right" turns a Work From Home replacement into a missed-punch request so the day ends Present; R9 the manager's approval row shows only the first time; R10 as (10).

## Not checked / not run (round 3)

- A real browser, a real phone, a screen reader, 200% text, Hindi. The bell and the notice sheet were checked through `notices_feed` and the DOM tests, not on a screen.
- `bench run-tests --app alvoraa_portal` (the whole app). The 43 modules above are the ones that reach the changed code.
- The engineer's claim that base code passes the old tests.
- The own door sending a notice by mutation (see above). A manager's several days with no times and the notice: read, not asserted.
- Open items F4, R11, R9, R10. Decisions 11 (late marks) and 13 (clearing existing held On Duty days): not built.
- Round-1 query numbers on `ci_site`: not re-measured; only the added notice cost (+6) was measured this round.

## Manual tests added for round 3 (for a person; same setup, same "How to reach" paragraphs as M1-M11 below; all are on the **ESS portal** unless it says Desk)

Setup for all: Meera Rao, Arjun Nair and Hema Joshi as in the setup paragraph below. Company switches are on **Desk**: `https://dev.alvoraa.co/app/company/<the company's name>`; find the two ticks by their labels (use Ctrl+F): **Require Proof On Attendance Fix Requests** and **Require Proof On Held-Day Fixes**. Ask the System Manager if you cannot see them. Put both ticks back as you found them after M12.

| ID | App / screen | Who | Steps | You should see | It is a Fail if | Why it matters | Result |
|---|---|---|---|---|---|---|---|
| M12 | ESS portal, Attendance, day panel, form "What went wrong?" (needs the Desk switches) | Meera | Run it four times, with these ticks in Desk: (a) both off; (b) only "Require Proof On Attendance Fix Requests"; (c) only "Require Proof On Held-Day Fixes"; (d) both. Each time: reach Meera's day A, choose **On Duty**, pick 9:40 AM and 6:15 PM, type "Client visit", click **Ask HR to fix this day** with no file attached. | (a) it is sent. (b), (c), (d) nothing is sent and a line beside the button says "Your company needs proof for this fix. Attach proof above, or ask your manager to raise it for you." | In (c) it is sent (that was the old behaviour). In (a) it asks for proof. | The owner decided proof is asked when either switch is on. | Not run |
| M13 | same form | Meera | With only "Require Proof On Held-Day Fixes" ticked, choose **Other** (no times), type a reason, send, on a day that has a scan. | It is sent without proof. | It asks for proof. | A no-time request still follows the ordinary switch alone. | Not run |
| M14 | ESS portal, as the manager | Arjun | Reach the manager's form (M6). Pick Meera, her day B (Absent, no scan), choose **On Duty**, 9:40 AM and 6:15 PM, type "Client visit", send. Do this once with both Desk ticks on. | It is sent, with no request for proof. | It asks Arjun for proof. | A manager's request never asks for proof. | Not run |
| M15 | ESS portal, Home, the bell or the Notices card (the label is not confirmed: ask the System Manager) | Meera | Right after M14, sign in as Meera. Open the bell / notices. | One new unread notice: "Your supervisor added On Duty 9:40 AM and 6:15 PM for <day>. HR will decide. Tell HR if this is wrong." Opening it goes to Meera's own day. | No notice; two notices; only one time in the words; the notice names the wrong day. | The person must be told, at once, what was entered for them. | Not run |
| M16 | ESS portal | Meera | File her own On Duty with times (M1). Then check her notices. | No new "Your supervisor added" notice. | A notice appears for her own request. | Only somebody else's entry is told. | Not run |
| M17 | ESS portal, then Desk | Arjun, then Hema | After M14, as Hema open Approvals, find Meera's card and click **Approve**. | Meera's day becomes Present with the hours (about 8 h 35 m). No second notice for Meera. | The day stays held; a second notice. | Approving a manager's timed request ends the day correctly. | Not run |
| M18 | ESS portal | Meera | On a day HR marked Absent **by hand** (ask HR to set one), open "What went wrong?" and choose **On Duty**. | No time boxes; a no-time request can still be sent. | Time boxes show and the send fails. | A day the server will not take times on must not offer them. | Not run |
| M19 | ESS portal | Meera | Disconnect the phone from the network, then choose On Duty, 9:40 AM, 6:15 PM, type a reason, click **Ask HR to fix this day**. | A message says the office could not be reached; nothing is lost. | Silence. | A lost connection must say so. | Not run |


---
# EARLIER ROUNDS (history; round 3 above supersedes them where they differ)
Round 2 (re-test of the engineer's fix round 1), 24 Dec 2026. Head tested: **53a2d522** (engineer's 4952083f, 620db2d4, 53a2d522 on top of my 782321a8). Local only. Nothing pushed, nothing deployed.
Stack: containers `a789-bench`, `a770-db`, `a770-redis`. Site **`a789fresh`** (built the way `ci.yml` builds `test_site`). `hrms` is mounted from `.claude/worktrees/188-prove/hrms`, not this branch (this slice changes no `hrms` file; not checked that the trees are equal). One test stream at a time. `hrlocal-bench` and `a793-*` were not touched. **`docker cp`: used once, into `a789-bench` only, to put my renamed QA test file in place after the Q32 rename.** Round 1 wrote files into the container through standard input.

## Round 2 verdict (history): PASS WITH ONE KNOWN TEST-SITE FINDING (see F-A) and the owner's list of prototype differences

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
