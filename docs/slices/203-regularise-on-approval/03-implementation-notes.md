# Slice 203 (ALV-770) - Implementation notes

Worktree `/Users/mac/hr-app/.claude/worktrees/alv-770-no-time-request`, branch `slice/alv-770-no-time-request`, on origin/dev e6b5af8e (fetched again before building: nothing new had come in, proven by `git log HEAD..origin/dev` empty). Local only. Not pushed. Tier 1. Own stack: containers `a770-bench`, `a770-db`, `a770-redis`, site `test_site` (empty site).

## What was built (rung: small customisation of existing code; no setting, no flag, no DocType)
All server code in `alvoraa_portal/alvoraa_portal/punch_fix.py`.
- (a) `_keep_to_what_can_be_added` (about :584-:597): a day with no counted scan (`empty`) takes two times and skips the short-day test. One time on such a day gets its own sentence: "This day has no punches, so it needs two times: when you came in and when you left." The shift-window, future-time and "already sent two" checks still run.
- (a) `day_sheet` (:894): new answer `no_punch` = day can be fixed and has no counted scan. Own record only, as before.
- (c) `AWAY_REASONS`, `_no_time_on_no_punch_day`, `refuse_no_time_on_no_punch_day` (:1116-:1145): a one-day, whole-day request with no time, no set-aside, a reason that is not Work From Home / On Duty / Field Work / Training, on a day marked Absent with no counted scan, is refused.
  - At filing: `validate` (:515), only when the filer is the employee's own login and the request is new. Covers the portal, REST and the Desk. Words: "This day has no punches, so HR needs the times. Open the day, press Add missing time and enter when you came in and when you left. For work away from the office, choose On Duty, Work From Home, Field Work or Training."
  - At approval: `before_submit` (:1149), the one place every approval passes. Words: "This request has no times and the day has no punches, so approving it would leave the day held with no hours. Decline it and ask the employee to open the day, press Add missing time and enter when they came in and left. Then approve that request."
  - Slice 096 exemption (plain): at approval, a request filed by somebody other than the employee, with one of the six slice 096 reasons (`held_day.RANGE_REASONS`), is NOT refused, so the manager bulk route behaves exactly as before. This also exempts an HR-filed Desk request with one of those six reasons. A manager's single-day "Other" is not in the six and is refused at approval.
- (b) `public/js/ess/portal.js`: `pfxNeeds` (:6934) asks two times when `no_punch`; `canAdd` (:7103) offers "Add missing time"; the status line (:7135), the intro (:7152) and the first question (:7178) have no-punch wording; "Nothing to do on this day" is not shown (:7206); same-time warning wording (:6997). The two-time form, pickers, send and review card are the existing slice 087 ones.

## Wording for the owner to agree (screen)
- Intro: "There are no scans on this day. Your shift is 09:00 to 18:00. Did you work? Add when you came in and when you left."
- Questions: "When did you come in?" and "When did you leave?" (existing wording on a short day: "When did you come back?" / "When did you leave?").
- `en.csv` (`translations/en.csv`) holds brand renames only; it carries none of the portal's or server's sentences (proven: it has no row for the existing "Say why, so HR can decide" or "Enter the time first"). These sentences are written in English in the code like all the neighbouring ones, wrapped in `_()` on the server. Nothing added to `en.csv`.

## Acceptance (the coordinator's list)
- Two times on a no-punch day accepted; approval adds two punches marked as added by the request; the day ends Present with those times and a fresh stored verdict: proven (test 1).
- One time on a no-punch day refused: proven. No-time missed punch refused at filing and at approval with the exact words: proven. On Duty / Work From Home no-time still file and approve: proven. Bulk (slice 096 shape) approves as before: proven. Raiser cannot approve: the test passes, but see not-checked.
- Greens / weekend doubling on a typed two-time day: both ends read as typed (`_punches` returns True, True), the stored verdict has greens 0 and no doubling. Proven by test 1, within its limit: the test rule set has no green rows, so "greens 0" alone could not fail; the typed flags are the real proof and ALV-492's own tests cover the green rule.

## NFR verdicts against the code written
- Performance: neutral. `no_punch` and the refusal reuse reads already made (`day_row` one query, `counted` one query). The refusal runs once at filing and once at approval, only for a no-time whole-day request.
- Security: neutral to better. Server-side at one hook each; no new endpoint, no `ignore_permissions`, no client-chosen code path. Two times stays the employee's own ask (`punch_fix.py:547` unchanged).
- Reliability: improves. An approved Held 0-hour day can no longer be made by this route.
- Scalability: neutral. Maintainability: neutral (reuses `can_be_short`, `counted`, the existing form; one small constant). Data integrity: improves (approval writes in/out, hours and the verdict through the existing `apply`).
- Compliance / privacy: neutral. A time the person typed; punches carry the existing "added by request" mark; refusals name no person.

## Tests (own stack, empty `test_site`, one stream at a time)
- New `tests/test_no_time_request_alv770.py`: 10 tests, 10 passed. `tests/portal_no_punch_alv770_test.js`: 4 checks, 4 passed (asserts the payload `{date, time: '["09:05","18:00"]', set_aside: "[]", note}`).
- Break-tested (commit first, break, watch fail, restore): the six server tests for (a)(c) failed for the break aimed at them; the 096-exemption test and the On Duty test were proven separately (the first combined break hid them because it also removed the refusal); the JS test failed 2 of 4 when `pfxNeeds` lost `no_punch`.
- Existing suites: see the result block at the end of this file.

## Not checked / limits
- The "raiser cannot approve" test did not fail when both `refuse_raiser_submit` and `refuse_own_submit` were disabled (other refusals, such as HR-only approval, still stop an employee), so it is a smoke pin, not proof of that guard. The guard's own tests are in `test_punch_fix_087.py` (WhoMayDecide).
- No browser run. The portal logic is covered by jsdom only.
- Production data and the DTC verdict columns not read. Weekend doubling on a special-day weekend with a typed two-time day was reasoned from the engine (doubling applies to quarters lost), not run with a special-day row.
- Not widened: an approved On Duty / WFH day with no punches still shows Held in the report (the wider fault, left alone as instructed).
- Misleading overlap message ("You already have a request for this day that HR has not decided", `overrides/attendance_request.py:~92`) is shown when a punch fix is raised on a day that already has an APPROVED no-time request. Not on the path I touched, so not changed. The panel still offers Add missing time on such a day, then the send is refused with that sentence. Listed for a later fix.
- A manager's single-day no-time "Other" request is un-approvable now (not in the six reasons). HR must decline it and ask the employee for times.
- One time on a no-punch day for HR / manager filers is unchanged (odd count, held); only the employee's two-time send is the new path.

## Manual check (Desk / ESS)
1. Local ESS, sign in as an employee whose day has no scan and is marked Absent. Menu: Attendance, the month list, tap that day.
2. Panel says "There are no scans on this day. Your shift is ... Did you work? Add when you came in and when you left." Press "Add missing time".
3. Questions "When did you come in?" and "When did you leave?". Pick both, pick a reason ("Forgot to scan"), press Send to HR.
4. As HR: Inbox, open the request, check the review card shows both times, Approve. The day shows Present with hours, and the pay report no longer shows it Held.
5. Refusal: Attendance, tap the Absent day, "Something wrong? Tell HR", reason Other, text "Mispunch", Send. Expect the "This day has no punches, so HR needs the times..." sentence beside the button. Choose On Duty instead: it is sent.

## Existing suites, run on my own stack (empty `test_site`), one module at a time
| Module | Result |
|---|---|
| test_no_time_request_alv770 (new) | 10 of 10 pass |
| test_punch_fix_087 | 134 pass |
| test_punch_fix_simplify / _qa / _r2 | 40 / 20 / 4 pass |
| test_punch_fix_release2_alv490 / _release2_qa | 8 / 9 pass |
| test_bulk_fix_096 | 44 ran, 1 error before my edit (see below); that test passes after the edit |
| test_bulk_fix_096_edges / _qa | 16 (1 expected failure, as before) / 21 pass |
| test_held_team_086 | 34 pass |
| test_attendance_correction | 151 ran, 17 errors: 4 were mine (fixed below), 13 are the same 13 on the ORIGINAL punch_fix.py (re-run with origin/dev's file: errors=13), so not mine. They pass when run one by one, so they depend on the order within the module. |
| test_held_day_085 | 52 ran, 6 failures: its backfill script is not mounted in my stack (`scripts/alv392_held_backfill_grace.py` missing). Environment, not code. Not re-run on the original. |
| JS: portal_punchfix_simplify_test.js 70, release2_qa 9, my new test 4 | all pass |

Tests I changed because they pinned the behaviour the owner decided to end (an employee's no-time missed-punch reason on a no-punch Absent day going through):
- `test_attendance_correction.py`: 4 tests (forgetting to punch in, day shows the request, approving from the Desk, approving corrects the day) now raise "On Duty", which still needs no time and still ends Present.
- `test_bulk_fix_096.py::test_the_employees_own_request_and_an_hr_request_get_no_block`: the employee's own request now uses "On Duty" for the same reason.
Their purpose is unchanged. No other test was changed.

## Round 2 (review `05-review.md`, SHIP WITH FIXES)
Done locally in commit after 9fff04c6. Own stack `a770-*`, one stream at a time.
- F2: `punch_fix.py` `day_sheet` `no_punch` now needs `row.status == "Absent"` and no linked `attendance_request`. A day with an approved or waiting no-time request keeps its status line and shows no offer. Server test and jsdom test (Work From Home sheet) added.
- F3: `refuse_no_time_on_no_punch_day`, filing branch: when the day sheet is locked (`day_state` is not None, e.g. HR marked it by hand) the sentence says "This day has no punches and cannot be fixed from the day sheet, so HR needs to look at it. Ask HR. For work away from the office, choose On Duty, Work From Home, Field Work or Training." It never mentions Add missing time there.
- F5: `held_day.extra_when`: on an empty day (no first punch) of an overnight shift, a time earlier than the shift start is after midnight. 3 lines; day shifts and days with a first punch unchanged. Unit test with a 22:00-06:00 shift. Not run end to end through a real night-shift Employee Checkin insert (not checked): the shift-window check and punch insert use the same `extra_when`.
- F6 NOT done, reason: (1) a multi-day own request needs a per-day read of the range, and slice 096 may rely on employees' own ranges; closing it is not a small check. (2) A day with no Attendance row: stock creates Present with no times; refusing it would also refuse legitimate WFH/On Duty requests on unmarked days unless the reason is split. Both are on the review's backlog list.
- F7: test at `test_attendance_correction.py:686` renamed `test_a_request_with_a_reason_that_needs_no_time_goes_through` with a true docstring. The "not doubled" assertion was deleted (the rule set has no special days, so it could not fail); the typed-ends assertion stays as the proof.
- F8: wording "came in or left" in the future-time sentence. Reason list: I HID the always-refused reasons (Forgot to Punch In/Out, Missed Punch Both Ways, Marked Absent by Mistake, Other) from the "Tell HR" select on a no-scan Absent day, leaving Work From Home, On Duty, Field Work, Training (`portal.js` end of `acPfPaint`). Not hidden on a locked (hand-marked) day, because there the form is the only way to ask. Test in the jsdom file.
- F4 (not changed): the normal one-time missed-punch path returns before the shift-window check (`punch_fix.py:584-585`, `if len(types) == 1: return`). Its time only has to land inside the shift's 4-hour punch window, because the added punch needs a shift at insert (`apply`, "outside the shift's punch window"). So an early arrival at 08:50 is accepted as ONE time but refused as the two-time form (inside 09:00-18:00 only). Different rule: the two-time rule came from the short-day slice and is reused on the empty day. Owner question: widen the two-time check to the punch window on an empty day?

Tests this round: new module 13 of 13 pass; break-tested (F2, F3, F5 broken together: 3 failures, the right three; restored); JS reason-list break: 1 failure; JS 7 of 7 pass. Neighbouring modules after round 2: test_punch_fix_simplify 40 pass, test_punch_fix_087 134 pass, test_attendance_correction 151 ran with the same 13 errors as the original-code baseline (none new).

### HOLD items, sizes only (nothing changed)
- (i) Narrow the approval exemption to requests with `alvoraa_raised_by_manager` set (`ACTING_BY`, `attendance_correction.py:73`; stamped only in `raise_for_report`): one condition at `punch_fix.py` in `refuse_no_time_on_no_punch_day`, replacing `_filed_for_someone_else(...)` by `doc.get("alvoraa_raised_by_manager")`, plus the existing 096 exemption test must file through `ac.raise_for_report` as a manager instead of as Administrator (about 15 lines of test). Effect: HR / Desk / REST / Data Import requests of the six reasons with no time become un-approvable on a no-scan Absent day.
- (ii) HR filing two times on a no-scan day: the refusal at `punch_fix.py:549-550` ("Only the employee can ask to add two times") would allow it when the day has no counted scan, and the `limited` block already skips HR. About 3 lines plus 2 tests; risk: HR-filed two-time requests would need the employee Confirm flow (`alvoraa_needs_confirm`) like HR's one-time ones. Not checked in detail.

## Round 3 (owner said yes to both open questions, 23 Dec 2026)
Rebased on origin/dev ba9ba4ad (came in: slice 197 absent tile, slice 199 company checks, docs). Rebase clean. Incoming `portal.js` hunks are at lines about 12898-13200, 17714-18060, 26364 and 31983-32526 (absent tile, leave sheet, performance, frame list). Mine are at about 6934-7210. No overlap (proven by hunk ranges). Incoming did not touch `punch_fix.py`, `held_day.py` or `attendance_correction.py` (proven by `git diff --stat`).

What changed (all in `alvoraa_portal/alvoraa_portal/`):
1. Desk hole closed. `punch_fix.py:1179` (`refuse_no_time_on_no_punch_day`): the slice 096 exemption at approval now needs `doc.get(ac.ACTING_BY)`, which is `alvoraa_raised_by_manager` (`attendance_correction.py:73`, set only inside `raise_for_report` at :3110 under `portal_filing()`, cleared on every other door by `stamp_acting_fields`). HR / Desk / REST / Data Import requests with no times on a no-scan Absent day are refused like the employee's own. Before the first migrate that adds the column, the exemption is off (fails closed).
2. HR two times on a no-scan day. `punch_fix.py:574` `_hr_on_a_no_scan_day` (HR or Administrator, the filer is not the employee, a time is given, nothing set aside, the day can be fixed and has no counted scan). In `validate` it (a) lets HR past "Only the employee can send a punch fix for an ordinary day" (:533-535), (b) lets HR file two times (:564), (c) refuses ONE time from HR on such a day with "This day has no punches, so it needs two times: when the person came in and when they left." (:562). A manager who is not HR gets nothing new.
3. Punch window. `punch_fix.py:277` `punch_window` (shift start minus "begin check-in before", end plus "allow check-out after", from the Shift Type) replaces the shift-only range at the two-time check (about :613-:617). New refusal words: "{time} is outside the shift's punch window, which runs {a} to {b}. Enter the time you really came in or left. For a time outside it, ask HR." This also widens the short-day two-time rule (same function). `day_sheet` returns `window` in minutes (`_window_minutes`, :859; None for a shift that crosses midnight). `portal.js:7000` says the same refusal before the send and switches Send off (skipped on a manager's panel and on an overnight shift; the server judges those).
4. Confirm flow guard: `punch_fix.py:608` the employee's own "Not right" replacement of an HR request is only exempt from the even-count rule when the day has scans. On a no-scan day a one-time replacement is refused with the two-time sentence, so it cannot leave a one-scan Held day.

Window in this fixture: 05:00 to 22:00 (the shift standard, `shift_standard.py:101-102`, sets 240 minutes each side), not Frappe's 60.

HR-filed path end to end (tested): HR files both times as a real HR login with the Confirm setting on, `alvoraa_needs_confirm` is 1, the employee Confirms (`punch_fix.confirm`), a different approver approves, the day is Present with both punches marked added by the request. Also tested: approval without Confirm (V5). Not checked: the HR-side screen for filing a two-time request (no portal form exists for HR to file this; today it is the Desk / REST door, so HR has no portal button for it), the review card drawing two times for an HR-filed request, the register notice and printed-page flow for an HR-filed two-time change (`register_notice.py` reads `SECOND`, not run), and what the employee's Confirm card says for two times beyond the existing jsdom test of the card.

Tests: `test_no_time_request_alv770.py` now 21 (new: stamped manager door still goes through; HR/Desk 096-reason request refused (both reasons); HR two times -> Present with both punches; HR two times refused on a day with scans; Confirm then approve; Not right with one time refused and request left Waiting; HR one time refused; window just inside accepted / just outside refused; day sheet window). JS `portal_no_punch_alv770_test.js` 10 checks (new: 07:55 and 19:05 refused on the screen with the words, Send off; the two edges accepted).
Break-tested (commit, break, fail, restore): narrowing back to "filed by someone else" failed the HR/Desk test; `shift_window` back in place of `punch_window` failed the window test; removing `and logs` failed the Not-right test; removing the HR one-time refusal failed that test; `hr_empty = False` failed the HR two-time, Confirm, one-time and Not-right tests; JS window check turned off failed both window checks.
Existing tests I changed because they pinned the shift-only range (times just outside the 05:00-22:00 window now): `test_punch_fix_simplify.py` (times_outside_the_shift), `test_punch_fix_simplify_qa.py` (2 places), `test_punch_fix_simplify_r2.py` (take-back-then-resend). I replaced the old 096 exemption test, which filed as Administrator and so pinned the wide exemption, with the stamped / unstamped pair.

Neighbour runs on my own stack (throttle_user_limit 1000 as a number): alv770 21 OK; simplify 40 OK, qa 20 OK, r2 4 OK (after the three edits above); 087 134 OK; 087_proof 11 OK; 096 44 OK, edges 16 OK (1 expected failure), qa 21 OK; held_team_086 34 OK; test_attendance_correction 151 OK (the 13 team-page errors of rounds 1-2 are gone with the throttle setting, so they were the rate limit, inferred); JS punchfix simplify 70, simplify_qa 41, release2 60, release2_qa 9, correction 93, mine 10: all pass. test_held_day_085: 52 ran, the same 6 failures; they read `scripts/alv392_held_backfill_grace.py` from the repo `scripts/` folder (`test_held_day_085.py:36`), which my stack does not mount (inferred cause; not re-run on unchanged code, because the failing path does not touch punch_fix). `scripts/check_app_integrity.py`: "app integrity: 1363 checks, OK" (the bench-based shadowing check was skipped: no bench path).

Not done / chosen not to: HR portal form for two times (not asked); window widened for managers (no change for them); the overlap-message fix and F6 (unchanged from round 2).
