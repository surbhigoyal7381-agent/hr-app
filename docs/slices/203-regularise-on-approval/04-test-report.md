# Slice 203 (ALV-770) - Independent test report, round 4 re-test

Missed-punch request on a day with no scans. Tier 1 (pay, who can approve what).
Tested by the test engineer, who did not write the code. Worktree `/Users/mac/hr-app/.claude/worktrees/alv-770-no-time-request`, branch `slice/alv-770-no-time-request`, code under test = HEAD `49ce5402` (engineer's round 4, on origin/dev with ALV-768 `99cfc7eb` underneath). My commits sit on top, local only. Nothing pushed, no deploy command run.
The round 3 report (verdict Fail, D1 to D7 found) is in git: `git show 3378e343:docs/slices/203-regularise-on-approval/04-test-report.md`.
Stack: own containers `a770-bench`, `a770-db`, `a770-redis`. Sites: `test_site` and `ci_site` (fresh, CI-style, built last round). I ran `bench migrate` on both (allowed, this stack only, so the ALV-768 column `longest_break_minutes` exists); both exited 0. `throttle_user_limit` is the number 1000 on both. One test stream at a time. File sizes in the container matched the host for the files I checked (`test_no_time_request_alv770.py` 22169, `test_bulk_fix_096.py` 40422), so no stale copy.

## 1. Verdict: PASS WITH KNOWN DEFECTS (nothing blocks the push; two P3 items and one question for the owner)

All of D1, D3, D4, D5, D6, D7 are fixed through real documents, and each fix's test goes red for the right reason when the fix is taken out (section 4). No real guard was weakened in the older tests the engineer changed (section 6).

Open items, worst first:

| # | Level | What | Where / test |
|---|---|---|---|
| N1 | P3 | **False refusal for a range that crosses a weekly off or holiday with no Attendance row.** An employee sending one no-time request for several days (reason "Marked Absent by Mistake" or "Other") is refused if any day in it has no row, even a weekly off. The sentence tells them "Send each such day on its own with the times", but a day off has no shift, so they cannot. | `punch_fix.py` `_no_time_on_no_punch_day` (the `not row` branch); `test_R4_...` prints the sentence |
| N2 | P3 | A recent day the hourly job has not marked yet (no Attendance row) is refused for the employee with "This day has no punches and cannot be fixed from the day sheet, so HR needs to look at it. Ask HR." It is right that no time-less request is taken, but the person is told to ask HR when the day will simply appear within the hour. Owner to say if that wording is enough. | `test_R6_...` |
| N3 | P4 | `portal.js` now sends `time2: null` on a one-time Not right too. The engineer wrote "a one-time request sends exactly what it did"; it sends one extra key. Server accepts it, existing JS tests pass. | `portal.js:7439` |
| N4 | note | Environment, not code: `test_site` is bloated by leftovers. On it 087 showed 2 failures and 088 2 errors; both pass in full on fresh `ci_site` (section 3). | section 3 |

Defect status from round 3:

| Round 3 | Status | Proof I ran |
|---|---|---|
| D1 night shift refused at approval | **Fixed** | `test_QA15_...` now passes without its expected-failure mark: 22:05 IN and 05:55 next-day OUT, Present, 7.83 h. Break: `held_day.extra_when` without the `when.date() == getdate(date)` test: QA15 errors ("The day did not come out as the review card showed"). |
| D2 JS test not registered | Fixed in round 3 by me (80 DOM tests); still 80 run, 0 not run, 0 failed | `node scripts/run_dom_tests.js` |
| D3 range / unmarked day | **Fixed**, with a new pin | R1, R3. The engineer is right that QA28 alone cannot catch a loop cut to one day (with the loop cut to `range(1)`, QA28 still passed and my new R1 failed). R1 puts scans on day one and none on day two. |
| D4 approved HR two-time change cannot be disputed | **Fixed as the owner decided** (both corrected times) | R10 to R13; section 5 |
| D5 overnight screen back to front | **Fixed**; the printed KNOWN DEFECT line is now a real check | `portal_no_punch_alv770_qa_test.js`, whole runner 0 failed. **Not break-tested by me** (see section 7). |
| D6 HR / Desk filing of a no-time request | **Fixed** | R16: HR Manager, System Manager and Administrator are all refused at filing with "Add the times the person came in and left". Break: filing check back to employee-only: R16 fails. |
| D7 notice wording | **Fixed** | QA30 now asserts "In time 09:05" and no " 9:05" (it could not catch D7 before: it only printed the row). Break: `_clock` back to `text[:5]`: QA30 fails. |

## 2. What I added this round

- `tests/test_no_time_request_alv770_qa4.py`, 17 tests (R1 to R16, R6b): range loop, unmarked day, false-refusal hunt, Not right with both times before and after approval, D6 at filing.
- QA30 strengthened (D7). QA28 kept (it is still true, just weak); R1 is the pin for the range loop.

## 3. Counts (every number from a run I did today)

| Suite | `test_site` (migrated, bloated) | `ci_site` (fresh, migrated) |
|---|---|---|
| `test_no_time_request_alv770` (engineer's) | 27 OK | 27 OK |
| `test_no_time_request_alv770_qa` | 31 OK (no expected failures left) | 31 OK |
| `test_no_time_request_alv770_qa4` (new) | 17 OK | 17 OK |
| `test_longest_break_alv768` / `_qa` / `_qa_pay` | 17+6 OK / 23 OK / 4 OK (the ALV-768 column is there after migrate) | 17+6 OK (alv768 main file only) |
| `test_punch_fix_087` | **134 ran, 1 failure + 1 error** (before_payroll list, see N4) | 134 OK |
| `test_punch_fix_087_proof` | 11 OK | not run |
| `test_punch_fix_simplify` / `_qa` / `_r2` | 40 / 20 / 4 OK | not run |
| `test_bulk_fix_096` WHOLE module | 44 OK | 44 OK |
| `test_bulk_fix_096_edges` / `_qa` | 16 OK (1 expected failure) / 21 OK | not run |
| `test_held_team_086` / `_proof` | 34 / 11 OK | not run |
| `test_register_notice_088` | **82 ran, 2 errors** ("That photo was already used") | 82 OK |
| `test_acting_for_report_191` | 37 OK | not run |
| `test_attendance_correction` | 151 OK, and the second summary 19 OK (both read) | not run |
| `test_held_day_085` | 52 OK | 52 OK |
| `test_payroll_rules` | 87 OK | not run |
| `node scripts/run_dom_tests.js` (whole) | 80 run, 0 not run, 0 failed | n/a (host side) |

The whole alvoraa_portal suite was not run on either site.

**The two doubtful results were leftover data, proven by the fresh site.** On `ci_site`, `test_register_notice_088` passes 82/82 and `test_punch_fix_087` passes 134/134 (on `test_site`: 2 photo errors, and 1 failure + 1 error in the before-payroll list, which is capped at about 100 rows and `test_site` is full of committed leftovers). Ran it. This is the same behaviour as round 3. They are not caused by this slice. Not proven by a break-test, so label: inferred for the cause, ran it for the numbers.

## 4. Break-tests (commit first, switch the fix off in memory by a script on standard input, run the same test)

| Fix switched off | Tests that went red | Right reason? |
|---|---|---|
| D1: `when.date() == getdate(date)` removed in `held_day.extra_when` | QA15 (error: "day did not come out as the review card showed") | Yes |
| D3: day loop cut to `range(1)` | R1 | Yes. QA28 stayed green, which confirms the engineer's finding |
| D3: `not row or` removed (unmarked day not counted) | R3 and QA29 | Yes |
| D6: filing check back to "the employee's own login only" | R16 | Yes |
| D7: `_clock` back to `text[:5]` | QA30 | Yes |
| D4: second time dropped from the replacement | R10, R11 | Yes |
| D4: the "request being replaced does not count" line removed | R11 (after approval) | Yes: "A day is fixed once" |
| D4: the "both times needed" check removed | R13 | Yes |
| Round 3 breaks (wide exemption, filing, approval, window, HR two-time, stamp, `and logs`) | not repeated this round | the tests still pass today |

Not break-tested by me: D5 (screen order check), because the page is read from the repo and I do not edit repo files to break them. The engineer's own break (JS 9 passed, 1 failed) is theirs, not mine.

## 5. D4, the owner's decision: employee gives both corrected times on Not right

Asserted at the endpoint `punch_fix.confirm(name, 0, reason, time, time2)` and on the payload sent by `portal.js` (engineer's JS test: body keys are exactly `name, ok, reason, time, time2`; I re-ran it, passes).

**Before approval** (`test_R10_...`). HR types 09:05 and 18:00, employee says Not right with 09:30 and 17:30:
- HR's request becomes Declined. A new request owned by the employee waits with 09:30 and 17:30.
- While it waits: **no punch on the day** (counting list empty), day still Absent.
- The employee cannot approve it ("raiser cannot approve"), HR's declined request cannot be approved, a different HR approves the new one.
- After approval: two punches count, 09:30 IN and 17:30 OUT, both marked as added by the employee's request, none by HR's. Present, 8.0 hours, not held.

**After approval** (`test_R11_...`, `test_R12_...`). HR's request approved first:
- While the replacement waits: **HR's two punches (09:05, 18:00) are the only ones counting**, the day is Present, 8.917 hours, not held, linked to HR's request. Nothing from the employee's request is on the day. No double set.
- After the replacement is approved: **HR's two punches are set aside** (kept in the database, not deleted, `skip_auto_attendance = 1`, the aside link names HR's request, which is how the undo record is kept). The employee's two punches count: 09:30 IN, 17:30 OUT, added by the replacement. Exactly 2 counting punches. Present, 8.0 hours, not held, day linked to the replacement.
- If HR declines the replacement: nothing changes. HR's two punches still count, Present, not held.

**Refusals** (`test_R13_...`), before and after approval, nothing changes in either case: one time ("HR sent two times, so your own change needs two times: when you came in and when you left. Enter both."), no times ("Enter the time first."), the same two times as HR sent ("Those are the times that were sent. If they are right, go back and press Confirm."), a time outside the punch window, two times closer than 2 minutes. `test_R14` (control): a one-time HR request is still answered with one time. `test_R15`: after the one-line change to the "two times were already sent" rule, a second two-time request on a day that already has an approved one is still refused.

## 6. The tests the engineer changed in round 4: was a guard weakened?

- **`predated()` in `test_bulk_fix_096.py` (and `desk_doc(predate=True)` in my file).** It replaces `punch_fix.refuse_no_time_on_no_punch_day` with a copy that does nothing when `at == "filing"` and calls the real function at approval. It is used only in tests about something else (the Confirm mark, who may ask HR, the monthly figure). **It does not hide a break in the manager door or the slice 096 bulk send:** the manager door tests (all six reasons through the real `raise_for_report`, both single day and range) do not use it and passed in the whole module (44 OK, edges, qa); my R8 sends a range of two Absent days with one unmarked day through the real manager door and approves it; R9 shows the stamped door with a reason outside the six ("Other") is refused at filing with a true sentence. The only thing it hides is the filing refusal for the few requests those tests file by hand, and the filing refusal has its own tests (QA3, R3, R16, the 096 test below). Inference: acceptable.
- **The 096 test that now asserts a refusal for "one day, Other, no time"** (`test_bulk_fix_096.py`, the line near 152): it asserts the refusal wording contains "no punches" and that no request was created. This is the owner's rule, and R9 agrees. Good.
- **`test_punch_fix_simplify_qa.py` and `test_held_day_085.py` moved to "On Duty".** Both only need a request on another day to count toward a limit; the reason is not what they test. 085 passes (52 OK) and simplify_qa passes (20 OK). No guard involved.
- **Round 3 changes** (simplify, simplify_qa, r2 windows; 4+1 tests to On Duty): reviewed last round, unchanged.

## 7. New behaviour flagged by the engineer: a no-time missed-punch request is refused when any day it covers has no counted punch and is Absent or has no row

Run with the reason "Marked Absent by Mistake" or "Other", no time, by the employee unless said. Exact sentences read from the run.

| Case | Result | Right? |
|---|---|---|
| Range of 2 days, scans on day one, no scan on day two (Absent) | Refused: "This request has no times and a day in it has no punches, so it would leave that day held with no hours. Send each such day on its own with the times, or choose On Duty, Work From Home, Field Work or Training for work away from the office." | Right (this is D3) |
| Range where every day has scans | Filed | Right (no false refusal) |
| One day with no Attendance row | Refused: "This day has no punches and cannot be fixed from the day sheet, so HR needs to look at it. Ask HR. For work away from the office, choose On Duty, Work From Home, Field Work or Training." | Right, but see N2 for a day not marked yet |
| **Range crossing a weekly off / holiday with no row**, worked days either side with scans | Refused with the range sentence above | **False refusal (N1).** Nothing wrong with the days; the weekly off just has no row. The instruction cannot be followed. |
| Future day, employee | Refused by the older rule: "You cannot raise a correction for a day that has not happened yet." | Right, unchanged |
| Future day typed by HR on the Desk | Refused: "This day has no punches, so a request with no time would leave it held with no hours. Add the times the person came in and left, or choose On Duty, Work From Home, Field Work or Training for work away from the office." | Defensible; a future no-time "Other" request has no use. Not a regression for work-away reasons |
| Yesterday, not yet marked (no row) | Refused with the "cannot be fixed from the day sheet ... Ask HR" sentence | Arguably a false refusal for the person (N2) |
| Today before the job marks it | The rule itself says refuse (checked on an unsaved document). The fixture's "today" is a listed holiday, so Frappe's own holiday check speaks first (it prints a raw table, `[['Date','Reason','Action'],...]`, which is stock behaviour, not this slice). | Same as the line above |
| Day on approved leave (row "On Leave", no scans) | Filed, not refused | Right |
| Slice 096 manager send, reason in the six, range with Absent days and an unmarked day, real `raise_for_report` | Filed and approved | Right, not refused by mistake |
| Slice 191 manager acts for a report, reason "Other", no time, no-scan day | Refused with the "Add the times the person came in and left ..." sentence | Right by the owner's rule (not in the six reasons) |
| Slice 191, reason "On Duty" | Filed | Right |
| Slice 086 `send_held` | Files a time on a held day (a day with a scan), which is a punch fix, never touched by the no-time rule. The 086 suites (34 + 11) pass | Right (inferred from code and the passing suites; I did not add a new `send_held` test) |

## 8. Not automated, not checked

- **No browser run.** Every manual case below is written from the code and the jsdom tests. Results are "Not run". Dev data was not read.
- D5's fix is shown by the jsdom test and the whole runner only; I did not break it myself.
- The "Change notices" screen position in the menu was not located (case N1 says ask the System Manager).
- Not tested: half-day no-time requests on a no-scan day, the real Data Import tool UI, two approvers at the same instant, `send_held` with a new test of my own, 12-hour clock on the Not right boxes (they are `<input type="time">`, which sends 24-hour; checked only by reading the code at `portal.js:7364`).
- The whole alvoraa_portal suite was not run on either site; many modules were not run on `ci_site` (marked in section 3).

## 9. Manual test cases (for a person to run)

**Read this first.** Sample people only. ESS portal = `https://dev.alvoraa.co/hrms-employee`. Desk = `https://dev.alvoraa.co/app/...`. Words in quotes were read from the code on this branch. Every Result box starts "Not run". Dev data was not read this round, so each case begins with how to find its day.

**NOSCAN (used in the cases below).** Sign in on Desk as HR Manager at `https://dev.alvoraa.co/app/attendance`. Filter Status = Absent. Open rows until you find one with In Time and Out Time empty, the employee Active with a login, a date in the last 10 days, Shift filled in. Write down employee, date and shift times. Ask the System Manager if none fits; do not type a punch to make one.

**DAYPANEL.** ESS portal. Sign in as that employee. Left menu, under **Main**, click **Attendance**. Find the month, tap that day.

Order: E1, E2, E3, E4, E5, then H1, H2, then H3 (needs nothing from earlier), H4, H5, H6, H7, then M1, then N1, then E6.

**E1. Employee sends two times** (ESS portal, Attendance, day panel). Who: the employee. Path: DAYPANEL. Setup: NOSCAN, no request on the day.
1. Read: "There are no scans on this day." "Your shift is 09:00 to 18:00." (your shift) "Did you work? Add when you came in and when you left."
2. Press **Add missing time**. You should see "When did you come in?" and "When did you leave?" each with Hour and Minute.
3. Pick 09 / 05 and 18 / 00. Under "Why?" press **Forgot to scan**. Press **Send to HR**.
- You should see: "Sent to HR." then "Waiting for HR", "sent at ...", the line "Nothing changes until HR says yes.", the two times marked "you asked for this", and a link "Take it back".
- Fail if: Send worked with only one time, or the day already shows Present.
- Result: [ Not run ]

**E2. One time only is not possible** (ESS portal, day panel). Second NOSCAN day (or "Take it back" on E1's request first). Press **Add missing time**, pick only the first time and "Forgot to scan". You should see **Send to HR** greyed out. Fail if you can press it. (Server words if it were reached: "This day has no punches, so it needs two times: when you came in and when you left.")
- Result: [ Not run ]

**E3. A time outside the punch window is refused on screen** (ESS portal, day panel, same day as E2). Press **Add missing time**. Pick 04 / 30 first (more than 4 hours before a 09:00 shift) and 18 / 00 second. You should see red words "04:30 is outside the shift’s punch window, which runs 05:00 to 22:00." (your window differs for another shift) and Send greyed out. Then pick exactly 05:00 and 22:00: the words go and Send is on. Fail if the edges are refused or 04:30 is accepted.
- Result: [ Not run ]

**E4. "Tell HR" offers only work away** (ESS portal, day panel, same day). Press **Something wrong? Tell HR**, open the reason list. You should see only Work From Home, On Duty, Field Work, Training. Fail if "Forgot to Punch In", "Missed Punch Both Ways", "Marked Absent by Mistake" or "Other" is there. (The reason box's own label was not read; it is the one list on that form.)
- Result: [ Not run ]

**E5. A no-time missed-punch request is refused** (server). The portal no longer offers it, so ask the System Manager to post "Other" with no time as the employee. You should see: "This day has no punches, so HR needs the times. Open the day, press Add missing time and enter when you came in and when you left. For work away from the office, choose On Duty, Work From Home, Field Work or Training." Fail if a request is created.
- Why it matters: such a request would be approved into a day with no hours, held, and no pay.
- Result: [ Not run ]

**H1. HR approves the employee's two times** (ESS portal, Approvals). Needs E1. Who: an HR Manager who is not the employee. `https://dev.alvoraa.co/hrms-employee`, left menu under **Main** click **Approvals**, open the request. You should see "If approved:" with Present and both times. Press **Approve**. Then on Desk open the day: Status Present, In Time 09:05, Out Time 18:00, Working Hours 8.92. Fail if Held, Absent, 0 hours, or fewer than two punches in Desk > Employee Checkin for that employee and day.
- Result: [ Not run ]

**H2. The employee sees it** (ESS portal, day panel, needs H1). You should see "Paid · 8h 55m" (or your format) and "09:05 and 18:00 added by HR from your request." and no **Add missing time**.
- Result: [ Not run ]

**H3. Nobody can file a no-time missed punch on the Desk any more** (Desk, Attendance Request). Second NOSCAN day. Who: HR Manager. `https://dev.alvoraa.co/app/attendance-request/new`. Employee, From Date and To Date = the date, Reason = Other, "Missing Punch Time" empty. Save. You should see: "This day has no punches, so a request with no time would leave it held with no hours. Add the times the person came in and left, or choose On Duty, Work From Home, Field Work or Training for work away from the office." Fail if it saves. Repeat as System Manager. (Round 3 said the save succeeded; this is the fix for D6.)
- Result: [ Not run ]

**H4. A range with no times is refused** (Desk, Attendance Request, or employee Attendance screen). Employee, From Date = a day with scans, To Date = the next day with none (Absent), Reason "Marked Absent by Mistake". You should see: "This request has no times and a day in it has no punches, so it would leave that day held with no hours. Send each such day on its own with the times, or choose On Duty, Work From Home, Field Work or Training for work away from the office." Fail if it files. Known false refusal (N1): the same sentence appears if the range crosses a weekly off with no Attendance row.
- Result: [ Not run ]

**H5. HR types both times** (Desk, Attendance Request). Third NOSCAN day. `https://dev.alvoraa.co/app/attendance-request/new`: employee, dates = the date, Reason = Forgot to Punch In, "Missing Punch Time" = 09:05, "Second Missing Punch Time" = 18:00. Save. You should see it saved and waiting for the employee's Confirm (needs the company setting "Employees Confirm Changes Made For Them" on; ask the System Manager). With only one time: "This day has no punches, so it needs two times: when the person came in and when they left." Fail if one time saves.
- Result: [ Not run ]

**H6. Employee presses Not right on HR's two times, with both corrected times** (ESS portal, day panel). Needs H5, not yet approved. Path: DAYPANEL. Find the HR request, press **Not right**.
1. You should see two boxes: "When did you come in?" and "When did you leave?" (both marked Required) and a box for the reason.
2. Type a reason. Enter 09:30 and 17:30. Press the send button.
- You should see: HR's request now Declined, and your own request waiting for HR with 09:30 and 17:30. The day is still as it was (no scans).
3. Try again on another day: only one time. You should see: "HR sent two times, so your own change needs two times: when you came in and when you left. Enter both."
4. Enter exactly HR's two times: "Those are the times that were sent. If they are right, go back and press Confirm."
- Fail if a one-time request is created, or the day changes before HR approves.
- Then as HR: Approvals, open your request, Approve. You should see Present, 8.00 hours, and in Desk > Employee Checkin only 09:30 IN and 17:30 OUT counting.
- Result: [ Not run ]

**H7. Not right after HR approved the two times** (ESS portal, day panel). Needs H5 approved by a second HR in H1's way. Press **Not right**, enter both corrected times and a reason.
- While it waits you should see: the day Present with HR's two times (not yours), nothing doubled, not Held.
- After HR approves your request: Present with your two times; HR's two punches are no longer counted (still in Employee Checkin, shown as not counted). If HR declines it: the day stays as HR approved it.
- Fail if both sets count at once, the day is Held, or the hours are wrong (8.92 for HR's times, 8.00 for 09:30 to 17:30).
- Result: [ Not run ]

**M1. A manager's status fix for a report still goes through** (ESS portal, Team). A report with a no-scan Absent day. As the manager open the report's day, **Tell HR**, reason "Missed Punch Both Ways" (one of the six), no time, "Send to HR for <first name>". Then HR approves in **Approvals**. You should see: accepted, approved, as before this slice. Fail if the manager is refused, or HR's approval says "This request has no times...". With reason "Other" and no time the manager is refused with "Add the times the person came in and left ...".
- Result: [ Not run ]

**N1. Change notice for an HR-filed two-time change** (ESS portal). Needs H5 approved. Where "Change notices" sits in the menu was not located; ask the System Manager. You should see the change listed, and the page saying "In time 09:05" and "Out time 18:00 added", filed by "HR", day counts "8 h 55 m". Fail if the hour reads "9:05".
- Result: [ Not run ]

**E6. Night-shift employee, two times** (ESS portal). Needs an Active employee on an overnight shift (for example 22:00 to 06:00) with a no-scan Absent day. DAYPANEL, **Add missing time**, "When did you come in?" 22:05, "When did you leave?" 05:55, **Forgot to scan**, **Send to HR**. Under the pickers you should read "You came at 22:05" and "You left at 05:55" (round 3 had them reversed). HR approves in **Approvals**.
- You should see: Present, 7.83 hours, IN 22:05 on the day and OUT 05:55 the next morning (Desk > Employee Checkin). Round 3 failed here with "The day did not come out as the review card showed ...".
- Result: [ Not run ]

Older features touched, run after: a one-time missed punch on a day with one scan, approved (087); HR approves a Work From Home request on an Absent day; a short day with two times (simplify). They must work as before.

## 10. What I changed (local commits)

The QA test files (`test_no_time_request_alv770_qa.py` updated, `test_no_time_request_alv770_qa4.py` new), this report. No feature code touched. In the container: `scripts/alv392_held_backfill_grace.py` (from last round) is still present; both sites migrated. Containers stopped at the end.
