# Slice 203 (ALV-770) - Independent test report

Missed-punch request on a day with no scans. Tier 1 (pay, who can approve what).
Tested by the test engineer, who did not write the code. Worktree `/Users/mac/hr-app/.claude/worktrees/alv-770-no-time-request`, branch `slice/alv-770-no-time-request`, code under test = HEAD `f944495e` (rebased on origin/dev `ba9ba4ad`). My commits sit on top of it, local only, nothing pushed, no deploy command run.
Stack: own containers `a770-bench`, `a770-db`, `a770-redis` (network a770net, volume a770-sites). Sites: `test_site` (schema built from this branch) and `ci_site` (fresh, CI-style, see section 4). `throttle_user_limit` set as the number 1000 on both. One test stream at a time. No other session's container touched.

## 1. Verdict: FAIL (not ready to push)

Two things block it. Everything else the owner asked for works, and I could break each key rule on purpose and watch the matching test go red.

**P1 - D1. A night-shift employee cannot get a no-scan day fixed.** The two-time request files fine, but approval is refused every time with "The day did not come out as the review card showed, so nothing was changed. Open the card again." The cause is the new overnight line in `held_day.py:469-472`. The out time after midnight is moved to the next day once when the request is read (`punch_fix.derive_many`) and a second time when the day is worked out (`held_day.worked_out`, `held_day.py:489`), so the card expects 11-17 05:55 and 31.8 hours. Nothing is written (safe), but the feature does not work for any overnight shift. The engineer only had a unit test with a made-up shift object, and wrote "not run end to end". Test: `test_QA15_an_overnight_shift_two_times_...`. **Proven**: with the one-line change `and when.date() == getdate(date)` added in memory only, the same test passes (it turns into an unexpected success).

**P1 (CI) - D2. The engineer's JavaScript test is not registered.** `scripts/run_dom_tests.js` stops at start with "The DOM test list here and the files on disk disagree" (79 files on disk, 78 expected). I ran it: exit 1 before any test. The CI browser-test group would be red. I added both new files to the list and raised the count to 80 in my commit (a test registry, not feature code). With that, the full runner gives 80 run, 0 not run, 0 failed.

Ranked defects (details in section 6): D1 P1, D2 P1, D3 P2 (a two-day no-time request still goes through to Present with 0 hours), D4 P2 (an approved HR two-time change cannot be disputed in the app), D5 P3 (the overnight screen says the times back to front), D6 P3 (the Desk filing of a no-time request by HR is only stopped at approval), D7 P4 (wording).

## 2. What I ran (every number from a run I did today)

| Suite | Command | Result |
|---|---|---|
| Engineer's file `test_no_time_request_alv770` | `bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_no_time_request_alv770` | Ran 21, OK |
| My file `test_no_time_request_alv770_qa` | same, `..._alv770_qa` | Ran 31, OK, expected failures = 4 (the four open defects D1, D3 x2, D4 wording; each is marked `@unittest.expectedFailure` so the day it is fixed the suite says "unexpected success" and the mark is removed) |
| 087 | `test_punch_fix_087` / `_087_proof` | 134 OK / 11 OK |
| simplify, qa, r2 | `test_punch_fix_simplify`, `_qa`, `_r2` | 40 OK / 20 OK / 4 OK |
| 096 | `test_bulk_fix_096`, `_edges`, `_qa` | 44 OK / 16 OK (1 expected failure, as before) / 21 OK |
| 086 | `test_held_team_086`, `_proof` | 34 OK / 11 OK |
| 490 | `test_punch_fix_release2_alv490`, `_release2_qa`, `test_punch_fix_location_alv475` | 8 / 9 / 5, all OK |
| 088 register notice | `test_register_notice_088` | 82 OK |
| 191 | `test_acting_for_report_191` | 37 OK |
| `test_attendance_correction` | `--module alvoraa_portal.tests.test_attendance_correction` | **two summaries read**: Ran 151 OK, then Ran 19 OK |
| `test_held_day_085` | same pattern | 52 OK (see item 4 below) |
| JS, one by one | `node alvoraa_portal/tests/<file>.js <page>` | simplify 70, simplify_qa 41, release2 60, release2_qa 9, correction 93, bulk_096 66, bulk_096_qa 24, register_notice 29, held_team_086 61, engineer's no_punch 10, my no_punch_qa 9 - all 0 failed |
| JS, whole runner | `node scripts/run_dom_tests.js` | before my registry edit: refused to start (D2). After: 80 run, 0 not run, **1 failed** = my overnight wording check, which I then changed to a printed "KNOWN DEFECT (not counted)" line; that file alone re-run: 9 passed, 0 failed. I did NOT re-run the whole 80 after that last edit (Inference: the other 79 are unaffected because only my file changed). |

Order and disturbance: the bench was mine alone for the whole run (no other `run-tests` process seen; a770 containers only). `test_attendance_correction` had 13-17 errors in the engineer's round 2 and has none now with the throttle set as a number, which matches the engineer's reading that it was the rate limit.

**Item 4, the 6 `test_held_day_085` failures.** I did not run origin/dev. I used the other route you offered: I wrote `scripts/alv392_held_backfill_grace.py` into the a770 container only (as root, outside the repo, to the path the test reads: `/home/frappe/frappe-bench/scripts/`). With it present all 52 pass on the unchanged feature code. **Proven**: those 6 were the missing script, not this slice. The file is still in the container; it is not in git.

## 3. Coverage: your list -> test -> result

All run through real documents and the real endpoints (`punch_fix.send`, `ac.decide`, `ac.raise_for_report`, `ac.raise_correction`, `punch_fix.confirm`, `punch_fix.withdraw_filed`, `punch_fix.undo_change`, `register_notice.open_notices`).

| What you asked | Test (all in `test_no_time_request_alv770_qa.py`) | Result |
|---|---|---|
| Employee two times -> approved -> two punches marked added, Present, real hours, fresh verdict | QA1: 09:05 IN + 18:00 OUT added by the request, linked to the day, Present, 8.917 h, in/out 09:05/18:00, not held, old "Marked absent with no punches" verdict replaced | Pass |
| Refused at filing, no time (every missed-punch reason, three filing shapes) | QA3: portal endpoint, plain document insert as the employee, Data Import flag | Pass |
| Work-away reasons still file and approve | QA4: On Duty, Work From Home, Field Work, Training | Pass |
| Refused at approval; Desk hole closed (HR, System Manager, Administrator, REST, import shapes, direct `doc.submit()`) | QA5 (4 reasons x 3 filers x 2 approval doors), QA6 (forged `alvoraa_raised_by_manager` on insert, later save, and `frappe.client.insert`) | Pass |
| Manager-raised door still open | QA7: real `raise_for_report` as the manager, each of the six slice 096 reasons, stamp stored, approved | Pass |
| HR two times, Confirm on / off, employee Confirm / Not right | QA8, QA9 (raiser cannot approve own), QA10 (Not right with one time or no time refused, request stays Waiting) | Pass |
| Window edges | QA12 (exact edges accepted at filing AND approval), QA13 (one minute outside either edge refused, words name the window), QA14 (follows the Shift Type's own minutes, not a fixed 05:00-22:00) | Pass |
| Real overnight shift end to end | QA15 | **FAIL (D1)**. QA16 (one time, out-of-window times refused on a night shift) passes |
| Weekend special day | QA17: special-day list holds the day, typed 10:00-18:00 -> Present, 8.0 h, not held, verdict fresh. Observation: the special-day doubling is applied to the one quarter lost for the 60 minutes late (verdict text "Special day: 1 qu..."), as it would for a scanned late day | Pass |
| Day already has an approved request / repeat / approved twice | QA19 (repeat, different times, a no-time request after approval all refused), QA18 (approve twice: second refused, still 2 punches), QA20 (two waiting refused; declined then redone works) | Pass |
| Locked day | QA21 (hand-marked day), QA22 (On Leave) | Pass |
| Withdraw / cancel of an approved two-time request | QA25: cancel refused with "Raise a new request to change this day."; withdraw refused; 2 punches stay. QA26: HR withdraws a pending HR two-time request, nothing lands. QA27: undo (after a dispute) sets both punches aside (nothing deleted) and the day is judged again: Absent, 0 h | Pass (see D4: the dispute is not reachable for a two-time change, QA27 simulates the dispute record) |
| Register notice and printed page for an HR-filed two-time change | QA30: the change is listed; sheet row says "In time 9:05: added" and "Out time 18:00 added", counts "8 h 55 m", filed by HR; `open_notices` as HR returns the sheet; the second time is in the content fingerprint | Pass |
| Payload sent by portal.js | `portal_no_punch_alv770_qa_test.js`: 12-hour picks sent as 24-hour `["09:05","18:00"]`; double press sends once; one time keeps Send off and sends nothing; overnight times sent as typed; server refusal shown beside the button and picks kept | 9 pass; the overnight wording is D5 |
| Query count, filing and approving, two-time vs one-time | QA2 (second run of each, so cache fills are not counted) | Filing 34 vs 32; approving 101 vs 85 (one more punch insert and its day work). First, cold call: 96 / 141. No N+1 shape. Pass |
| Extra cases I added | QA23 (same time twice, two times too close, future day), QA24 (three times, empty reason), QA11 (dispute of an approved HR two-time change refused, no replacement made) | Pass |

## 4. Fresh, empty, CI-style site

Built `ci_site` the way `.github/workflows/ci.yml` builds `test_site` (new-site, then install erpnext, hrms, alvoraa_portal, alvoraa_goals, crm, `allow_tests`, throttle 1000 as a number). I ran five modules on it (not the whole list; the rest ran on `test_site` only):

| Module on `ci_site` | Result |
|---|---|
| `test_no_time_request_alv770` | Ran 21, OK |
| `test_no_time_request_alv770_qa` | Ran 31, OK, expected failures = 4 |
| `test_punch_fix_simplify` | Ran 40, OK |
| `test_bulk_fix_096` | Ran 44, OK |
| `test_punch_fix_087` | Ran 134, OK |

No error in setUp, no "Ran 0". Not run on the fresh site: 087_proof, qa/r2, 096 edges/qa, 086, 088, 191, `test_attendance_correction`, 085. They are green on `test_site` only. The whole alvoraa_portal suite was not run on either site.

## 5. Break-tests (commit first, switch the fix off in memory by a script on standard input, run the same test, restore by ending the process)

| Fix switched off | Tests that went red | Right reason? |
|---|---|---|
| Exemption widened back to "any request with a slice 096 reason" (no stamp needed) | QA5, QA6 (QA7, the manager door, stayed green, correct) | Yes: HR/System Manager/Administrator no-time requests got through |
| Filing check removed from `validate` | QA3 | Yes |
| Approval check removed from `before_submit` | QA5 | Yes |
| `punch_window` replaced by the shift only | QA12, QA13, QA14 | Yes: edges refused |
| `_hr_on_a_no_scan_day` always False | QA8, QA9 | Yes |
| Stamp clearing (`stamp_acting_fields`) disabled | QA6 | Yes: forged stamp kept |
| `and logs` removed from the "Not right" guard | QA10 | Yes |
| (the other direction) one-line overnight fix applied | QA15 passes | Proves D1's cause |

Not break-tested: QA1 (covered by the HR/window breaks that make the approval fail, not by a break of its own), QA17, QA18-QA26, QA30. They pass and I watched none of them fail.

## 6. Defects, ranked

| # | Level | What | Where | Reproduce |
|---|---|---|---|---|
| D1 | P1 | Overnight shift: a two-time request on a no-scan day is refused at approval, always | `held_day.py:469-472` (new branch) with `held_day.py:489` (`worked_out` calls `extra_when` again on a time already moved) | `test_QA15_an_overnight_shift_two_times_with_the_out_time_after_midnight_end_present_with_real_hours` (marked expected failure). Fix proven in memory: add `and when.date() == getdate(date)` to the new condition. DTC has night-shift staff. |
| D2 | P1 (CI) | New JS test not registered; the runner refuses to start | `scripts/run_dom_tests.js` (RUN list and `EXPECTED_BROWSER_TESTS`) | `node scripts/run_dom_tests.js` on HEAD f944495e. Fixed in my commit. |
| D3 | P2 | A multi-day no-time request with a missed-punch reason still files, and approval gives Present, 0 hours, not held. A request on a day with no Attendance row gives Present, 0 hours, held flag 1. This is the exact result the owner wanted ended. The engineer listed it as F6 and did not close it | `punch_fix._no_time_on_no_punch_day` needs one day and an existing Absent row | `test_QA28_...` and `test_QA29_...` (expected failures) |
| D4 | P2 | After HR's two-time change is approved the employee cannot say "Not right" in the app: it takes one time, which is refused. HR's undo only works after a dispute, which a time request cannot produce. Also the refusal wrongly says "This day has no punches" when the day has two | `punch_fix.confirm` (one `time`), `_keep_to_what_can_be_added` (`aside` hides the added punches), `undo_change` needs `alvoraa_disputed_on` | `test_QA11_...` (pins the refusal), `test_QA11b_...` (expected failure for the wording) |
| D5 | P3 | Overnight screen reads the times in the order picked: "You came at 05:55 ... You left at 22:05". The server stores them correctly | `portal.js` `pfxVerdict` (about :6990-7010) | printed by `portal_no_punch_alv770_qa_test.js` as "KNOWN DEFECT" |
| D6 | P3 | The no-time refusal at filing only runs when the filer is the employee. HR or the Desk typing a no-time request is accepted into Waiting and refused only when somebody tries to approve it | `punch_fix.py:524` (`session.user == employee's user_id`) | `test_QA5_...` (files fine, approval refused). Owner's decision 1 says "refused at filing and at approval"; for HR it is approval only. Needs an owner word. |
| D7 | P4 | Notice sentences read "In time 9:05: added" and "Out time 18:00 added" (colon in one, none in the other). Inference: old wording, not new in this slice | `register_notice.py` WHAT templates | `test_QA30` prints the row |

Other things I read and did not rate as defects: the engineer's own "raiser cannot approve" test is a smoke pin (their notes say so); my QA9 shows the HR filer is refused and QA8/QA9 show a second HR can approve. I did not break-test that guard. A manager's single-day "Other" no-time request is now un-approvable (engineer's note, matches the owner's rule).

## 7. Item 5: the changed older tests

- `test_attendance_correction.py` (4 tests), `test_bulk_fix_096.py` (1): these filed a no-time "Forgot to Punch In" / "Marked Absent by Mistake" on an Absent day and expected it to go through. That is the behaviour the owner ended, so they now use "On Duty". Good reason. No guard weakened; the refusal itself is covered by QA3/QA5 and the engineer's tests. What is lost: nothing in those four now covers an Absent-day request with a missed-punch reason reaching approval, by design.
- `test_punch_fix_simplify.py`, `_simplify_qa.py` (2 places), `_simplify_r2.py`: the outside-the-shift times were moved to just outside 05:00-22:00. Good reason (owner decision 4, punch window). The refusal is still tested at both ends (22:10, 04:50, 22:30, 22:40). Real consequence: 18:01-22:00 and 05:00-08:59 are now accepted on a short day too. That widening is intended by the owner; I flag it so it is known it also applies to short days.
- The replaced 096 exemption test: now a stamped / unstamped pair in the engineer's file. My QA5-QA7 test the same rule through the real manager door and the real Desk shapes. Good.

## 8. Not automated, not checked

- **No browser run.** The portal was exercised in jsdom only. The manual cases below were written from the code and the engineer's tests; I did not run them on dev or locally in a browser. Every Result box says Not run.
- The register-notice "Change notices" screen: I could not find in the menu files where it sits, so its manual case says "ask the System Manager". `open_notices` and the sheet rows were run by code (QA30).
- Special-day doubling on a typed two-time day was run once (QA17); I did not compare it with an equal scanned day.
- Half-day no-time requests on a no-scan day: not tested (the engineer's rule skips half days on purpose).
- `Attendance Request` data import through the real Data Import tool UI: only the document-level `in_import` shape (QA3).
- Concurrency (two approvers at the same moment): only the sequential second approval (QA18).
- Production data and DTC columns: not read, and not to be.

## 9. Manual test cases (for a person to run)

**Read this first.** Sample people only. Dev data was not read this round, so every case begins with how to find or make its day. The portal is `https://dev.alvoraa.co/hrms-employee` (ESS portal). Desk is `https://dev.alvoraa.co/app/...`. Words in quotes were read from the portal code on this branch; anything not confirmed is said so.

**How to find a day with no scans (used in every case, "NOSCAN").** Sign in on Desk as HR Manager at `https://dev.alvoraa.co/app/attendance`. In the filter bar set Status = Absent. Open rows until you find one whose In Time and Out Time boxes are empty and whose employee is Active, with a date in the last 10 days and a Shift filled in. Write down the employee, the date and the shift times. Also check the employee has a login. If no row fits, ask the System Manager for one; do not make one by typing a punch.

**How to reach the day panel (used in cases E1 to E6, "DAYPANEL").** ESS portal. Sign in as that employee at `https://dev.alvoraa.co/hrms-employee`. Left menu, under **Main**, click **Attendance**. Find the month with your NOSCAN date. Tap that day.

### Order: E1 -> E2 -> E3 -> E4 -> E5 (employee), then H1 -> H2 (HR approves what E1 raised), then H3 -> H4 -> H5 -> H6, then M1, then E6.

**E1. Employee sends two times for a no-scan day** (ESS portal, screen: Attendance, day panel)
- Who: the employee of the NOSCAN day. Path: DAYPANEL.
- Setup: NOSCAN, no request already on the day.
1. In the panel read the text. You should see: "There are no scans on this day." then "Your shift is 09:00 to 18:00." (your shift times, in your clock setting) and "Did you work? Add when you came in and when you left."
2. Press **Add missing time**.
3. You should see two questions: "When did you come in?" and "When did you leave?", each with Hour and Minute boxes.
4. Pick 09 / 05 for the first and 18 / 00 for the second (use inside-your-shift times if the shift differs).
5. Under "Why?" press **Forgot to scan**.
6. Press **Send to HR**.
- You should see: a message "Sent to HR." and the panel line "Waiting for HR" with "sent at ..." and "Nothing changes until HR says yes." The two times shown as marked "you asked for this". A link "Take it back".
- It is a Fail if: Send was available with only one time picked, or the day already shows Present.
- Result: [ Not run ]

**E2. One time only is not allowed** (ESS portal, day panel). Needs a second NOSCAN day (or take back E1 first with "Take it back").
1. DAYPANEL on that day. Press **Add missing time**.
2. Pick only the first time (09 / 00). Pick "Forgot to scan".
- You should see: the **Send to HR** button greyed out.
- It is a Fail if: you can press Send. (If the server is ever reached it says "This day has no punches, so it needs two times: when you came in and when you left.")
- Result: [ Not run ]

**E3. A time outside the punch window is refused on screen** (ESS portal, day panel). Same day as E2.
1. Press **Add missing time**. Pick a first time that is more than 4 hours before the shift starts (for a 09:00 shift: 04:30) and 18:00 for the second.
- You should see, under the pickers, red words: "04:30 is outside the shift’s punch window, which runs 05:00 to 22:00." (the two times are the day's own window; for another shift they differ) and Send greyed out.
- Then pick exactly 05:00 and 22:00: the words go away and Send is on.
- It is a Fail if: the edge times 05:00 and 22:00 are refused, or 04:30 is accepted.
- Result: [ Not run ]

**E4. "Tell HR" with no times only offers work away from the office** (ESS portal, day panel). Same day as E2.
1. Under the panel press **Something wrong? Tell HR**.
2. Open the reason list.
- You should see only: Work From Home, On Duty, Field Work, Training. (The Tell HR reason box's own label was not read; it is the one list on that form.)
- It is a Fail if: "Forgot to Punch In", "Missed Punch Both Ways", "Marked Absent by Mistake" or "Other" is in the list. (A day HR marked by hand keeps the whole list on purpose.)
- Result: [ Not run ]

**E5. A no-time request for a missed punch is refused at the server** (ESS portal). Needs a developer tool or the System Manager to post it: the portal itself no longer offers it (E4). Ask the System Manager to call the same request as the employee with reason "Other" and no time. 
- You should see: "This day has no punches, so HR needs the times. Open the day, press Add missing time and enter when you came in and when you left. For work away from the office, choose On Duty, Work From Home, Field Work or Training."
- It is a Fail if: a request is created. Put-back: none (nothing is created).
- Why it matters: a request with no times would be approved into a day with no hours, held, and no pay.
- Result: [ Not run ]

**H1. HR approves the employee's two times** (ESS portal, Approvals). Needs the request from E1.
- Who: an HR Manager who is not the employee. Path: `https://dev.alvoraa.co/hrms-employee`, left menu, under **Main**, click **Approvals**. Open the request for the NOSCAN day.
1. Read the review card. You should see "If approved:" with Present and the two times.
2. Press **Approve**.
- You should see: the request leaves the list. On Desk, `https://dev.alvoraa.co/app/attendance`, open the day: Status Present, In Time 09:05, Out Time 18:00, Working Hours 8.92 (for 09:05-18:00).
- It is a Fail if: the day is Held, Absent, or shows 0 hours, or only one punch was added. Check Desk > Employee Checkin for that employee and day: two rows, one IN one OUT.
- Result: [ Not run ]

**H2. Employee sees the result** (ESS portal, day panel). After H1. Path: DAYPANEL for the day.
- You should see: a green status "Paid · 8h 55m" (or your format) and "09:05 and 18:00 added by HR from your request." (times in your clock setting). **Add missing time** is gone.
- Result: [ Not run ]

**H3. HR cannot approve a no-time request that was typed in on the Desk** (Desk, screen: Attendance Request). Needs a second NOSCAN day.
- Who: HR Manager. Path: `https://dev.alvoraa.co/app/attendance-request/new`.
1. Pick the employee, From Date and To Date = the NOSCAN date, Reason = Other. Leave "Missing Punch Time" empty. Save.
2. Have a second HR Manager (not the person who saved it) open the request and press Submit.
- You should see: "This request has no times and the day has no punches, so approving it would leave the day held with no hours. Decline it and ask the employee to open the day, press Add missing time and enter when they came in and left. Then approve that request."
- It is a Fail if: it submits, or the day turns Present with 0 hours. Put back: delete the saved request.
- Note: the first save is accepted (defect D6, owner to confirm).
- Result: [ Not run ]

**H4. HR types both times for a no-scan day** (Desk, Attendance Request). Needs a third NOSCAN day. Company setting "Employees Confirm Changes Made For Them" decides whether the employee must confirm; case below assumes it is on (ask the System Manager).
1. `https://dev.alvoraa.co/app/attendance-request/new`. Employee, dates = the NOSCAN date, Reason = Forgot to Punch In, "Missing Punch Time" = 09:05, "Second Missing Punch Time" = 18:00. Save.
- You should see: it saves, and the request shows it needs the employee's Confirm.
2. With "Second Missing Punch Time" empty and only one time: Save should refuse: "This day has no punches, so it needs two times: when the person came in and when they left."
- It is a Fail if: a one-time save is accepted.
- Result: [ Not run ]

**H5. Employee confirms HR's two times** (ESS portal, day panel). After H4. Path: DAYPANEL.
- You should see the request with a Confirm block ("Confirm" and "Not right" - exact button words not re-read this round; see `pfxConfirmBlock` in `portal.js`). Press Confirm. Then a second HR Manager approves it in Approvals as in H1 (the person who typed it cannot: "You raised this request, so someone else decides it.").
- You should see: day Present with both times.
- Result: [ Not run ]

**H6. Employee presses "Not right" on HR's two times** (ESS portal). New NOSCAN day with an HR request from H4 not yet approved.
1. Press Not right, type a reason, and a time.
- You should see: a refusal, "This day has no punches, so it needs two times: when you came in and when you left." The request stays "Waiting for HR".
- It is a Fail if: a one-scan request is created.
- Known gap D4: after the request is approved, "Not right" is refused with the same (wrong) words and nothing else in the app lets the employee dispute it.
- Result: [ Not run ]

**M1. Manager raises a status fix for a report, HR approves it** (ESS portal, Team). Needs a NOSCAN day of a direct report of a manager.
- Who: the manager. Portal path: `https://dev.alvoraa.co/hrms-employee`, left menu **Team** (menu name not re-read), open the report's attendance, press **Tell HR**, reason "Missed Punch Both Ways" (one of the six manager reasons), no time, send ("Send to HR for <first name>"). Then HR approves in Approvals.
- You should see: the request is accepted and approval goes through as before this slice.
- It is a Fail if: the manager is refused, or HR's approval is refused with the "This request has no times..." sentence.
- Result: [ Not run ]

**E6. Night-shift employee, two times** (ESS portal). Needs an Active employee on an overnight shift (22:00 to 06:00 or similar) with a no-scan Absent day. DAYPANEL, Add missing time, in 22:05, out 05:55, reason Forgot to scan, Send to HR; HR approves in Approvals.
- Expected after the fix: Present, 7.83 hours, IN 22:05 on the day and OUT 05:55 next morning.
- Today (defect D1): HR's Approve is refused with "The day did not come out as the review card showed, so nothing was changed. Open the card again." and the day stays Absent. On the employee's screen the line under the pickers also reads "You came at 05:55 ... You left at 22:05" (D5).
- It is a Fail if: the day changes in any way other than the two expected results.
- Result: [ Not run ]

**N1. Register notice for an HR-filed two-time change** (ESS portal, Change notices - HR). After H5 approved. Path not located in the menu files; ask the System Manager. You should see the change listed for the month; the printed page says "In time 9:05: added" and "Out time 18:00 added" (your clock format), filed by "HR", and the day counts "8 h 55 m".
- Result: [ Not run ]

Older features touched, run these after: raise a one-time missed punch on a day with one scan (087) and approve it; HR approves a Work From Home request on an Absent day; a short day with two times (simplify). Same steps as before this slice; they must work as they did.

## 10. What I changed

Commits on the branch (mine, local): the QA test file, the QA JS test, the run_dom_tests.js registry (2 entries and the count 78 to 80), this report. No feature code touched. Containers: a770-* started by me and stopped when finished; `ci_site` exists in the a770-sites volume; `scripts/alv392_held_backfill_grace.py` copied into the a770-bench container.
