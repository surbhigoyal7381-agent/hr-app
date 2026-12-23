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

## Round 4 (23 Dec 2026): the tester's FAIL, defects D1 to D7

Built on the branch `slice/alv-770-no-time-request`, rebased first on origin/dev. What came in: ALV-768, the false-break fix (99cfc7eb and about 18 commits: `payroll_rules.py`, `payroll_rules_apply.py`, `day_marks.py`, the Daily Attendance Workings report, the rule set DocType, `test_longest_break_alv768*.py`). None of those files is one I edit. The rebase was clean (14 of my commits replayed).

| Defect | Fix | Where |
|---|---|---|
| D1 night shift refused at approval | `held_day.extra_when` moves a time past midnight only when it is still on the shift's start day (`when.date() == getdate(date)`). The approval reads the time a second time, already moved, and moved it again. | `held_day.py` |
| D5 overnight screen back to front | on a no-scan day an overnight shift's time earlier than the shift start counts as after midnight | `portal.js` `pfxPicked` |
| D6 desk filing by HR | the filing refusal runs for every new draft, whoever files. The stamped manager door (`alvoraa_raised_by_manager`, set only by `raise_for_report`) is exempt at filing and approval. Non-employee filers get their own sentence ("Add the times the person came in and left...") | `punch_fix.py` `validate`, `refuse_no_time_on_no_punch_day` |
| D3 range and unmarked day | `_no_time_on_no_punch_day` looks at each day of the request. A day with no counted punch that is Absent or has no Attendance row refuses it. A range gets its own sentence ("Send each such day on its own") | `punch_fix.py`, about 12 lines of logic |
| D7 notice wording | `_clock` pads the hour, so "9:05:" is now "09:05". "Out time 18:30 added" is unchanged | `register_notice.py` |
| D4 (changed by the owner, 23 Dec: "yes let the employee give both corrected times") | see the section below. My first wording-only fix was taken out again. | `punch_fix.py` `confirm`, `_replacement`; `portal.js` |

Tests: the tester's four `expectedFailure` marks (QA11b, QA15, QA28, QA29) are removed, so they must pass. The tester's `desk_doc` got a `predate=True` switch (default off) that skips only the filing refusal, to stand for a request filed before this change and still waiting; QA5, QA6 and the like use it. Same switch in my `old_request`. New tests: HR, System Manager and Administrator refused at filing; a range with scans on day one and none on day two; the notice clock. The JS "KNOWN DEFECT" line is now a real order check.

Break tests (commit first, break, watch the exact test fail, restore): D1 (QA15 errors), D6 (round-4 desk test fails), D3 unmarked day (QA29 fails; my range test fails), D4 (QA11b fails), D7 (my clock test fails: '9:05:' != '09:05'), D5 (JS QA test 9 passed, 1 failed). **Two findings:** QA28 still passes with the day loop cut to one day, because day one is itself a no-scan day; my own range test is the one that pins the loop. QA30 only prints the notice row, so it cannot fail for D7; my clock test is the pin.

Note for anyone running tests on the Mac bench: after a host-side edit the container showed an old copy of one test file (17,893 bytes against 19,421). `docker restart a770-bench` fixed it. Check file sizes in the container if a new test is not collected.

### D4 as decided: the employee gives both corrected times

HR entered two times for a no-scan day. The employee presses Not right. Before this, one time was the only box, and one time was refused, so there was no way to correct it. Now:

- `punch_fix.confirm(name, ok, reason, time, time2)` takes a second time. When the filed request has two times (`alvoraa_missing_time_2` set), both corrected times are required. Neither: "Enter the time first." One: "HR sent two times, so your own change needs two times: when you came in and when you left. Enter both."
- `_replacement(filed, me, reason, given, sent)` builds the employee's own request with both times. It goes through the same `validate` as filing: the punch window, the repeat-within-2-minutes rule, the future-time rule. The same two times as were sent are refused ("Those are the times that were sent...").
- The raiser cannot approve it (the employee owns the replacement) and a different approver decides it. Tested.
- Before approval: HR's request is Declined, the replacement waits. After approval: the approved day stays as it is until HR decides the replacement (the existing rule for a one-time dispute).
- One line in `validate` changed: the "two times were already sent for this day" rule no longer counts the request being replaced (`alvoraa_replaces`). Without that, replacing an approved two-time request was refused. This is the only part of the "after approval" case I built; it was one line.
- `portal.js`: Not right on a request with two times draws two boxes ("When did you come in?", "When did you leave?"), refuses on the screen when one is empty or both equal what HR sent, and sends `time` and `time2`. A one-time request draws and sends exactly what it did.
- Not built: a way to dispute an approved two-time request WITHOUT giving times (a plain "this is wrong" message). The existing no-time dispute path in `confirm` only runs when the filed request has no time; for a two-time request the employee must give both times. If the owner wants a no-times dispute for two-time requests, the size is about 10 lines in `confirm` plus one test, but it is a decision about whether a bare complaint should be possible, so I did not build it.

QA tests I changed, and why: QA10, QA11 and QA11b assertions are NOT changed (one corrected time is still refused, and the sentence no longer says "no punches"). Only the QA11 docstring changed, because "no in-app way back" is no longer true. QA11b now passes because `confirm` refuses first with a sentence that is true, so my earlier wording branch in `_keep_to_what_can_be_added` was removed again.

New tests (`test_no_time_request_alv770.py`): both times accepted before approval and the day ends Present with the employee's two punches, HR's never added, raiser refused; the same after approval; one time, no time, times outside 05:00 to 22:00 and the same times as sent are all refused and nothing changes. JS: two boxes drawn, one time refused on the screen with nothing sent, the payload is exactly `name, ok, reason, time, time2`.

Break tests: second time dropped from the replacement (both acceptance tests fail with "needs two times"); the "needs both" check removed (the refusal test fails); the `alvoraa_replaces` exemption removed (the after-approval test fails with "A day is fixed once"); `time2` removed from the JS payload (JS test fails: 12 passed, 1 failed).

### Older tests changed because filing is now refused for every filer

`test_bulk_fix_096.py` got a `predated()` helper (same idea as the tester's `predate=True`): tests that are about something else (the Confirm mark, the monthly figure, "who may ask") file their request as one that predates the rule. One test that asserted "one day with Other from the single-day form is accepted exactly as today" now asserts the new refusal. `test_punch_fix_simplify_qa.py` and `test_held_day_085.py` use "On Duty" for the request that only has to count toward the monthly limit (the limit does not look at the reason; the tests pass).

### Round 4 test results (my a770 stack, `test_site`; ALV-768's migrate NOT run)

alv770 27 OK; alv770_qa 31 OK; 087 134 OK; 087_proof 11 OK; simplify 40 OK; simplify_qa 20 OK (after the helper change); simplify_r2 4 OK; 096 44 ran with 1 error, then the one test re-run alone after its fix: OK (the whole module not re-run), edges 16 OK (1 expected failure), qa 21 OK; held_team_086 34 OK; 086_proof 11 OK; 191 37 OK; test_attendance_correction 151 OK; held_day_085 52 OK (after the helper change). `test_register_notice_088`: 80 of 82 OK, 2 errors ("That photo was already used", `test_a_photo_cannot_be_used_twice` and the one-photo-per-page test): cause inferred as leftover photo records on my test site; not shown to be unrelated to my change. **The three ALV-768 test files (`test_longest_break_alv768*`) fail with "Unknown column 'longest_break_minutes'": the field came in with origin/dev and my test site has not been migrated. I did not run `bench migrate` (needs approval), so those tests did not run against my change.** DOM tests: 80 run, 0 failed. `check_app_integrity.py`: 1363 checks OK.

## Round 5 (23 Dec 2026): the tester's pass with known defects and the reviewer's SHIP WITH FIXES

Rebased on origin/dev (9c4ceb5b) first. What came in: slice 197 (Mark left speed fix: `advance_access.py`, `overrides/employee.py`, two new test files, notes), ALV-750 and ALV-756 test reports and security closures, and process docs (`explain-the-outcome.md`, agent files, CLAUDE.md). None of those touches `punch_fix.py`, `held_day.py`, `register_notice.py`, `portal.js` or the test files of this slice (proven: the file list of `git diff --stat HEAD...origin/dev`). The rebase was clean (22 commits replayed).

| Item | Fix | Where |
|---|---|---|
| R1 night shift, early arrival | On a day with no scan, a time is moved to the next day only when it is before the START OF THE PUNCH WINDOW (shift start minus "begin check-in before"), not before the shift start. A 22:00 to 06:00 shift with 120 minutes: 21:45 stays on the evening, 05:55 is the next morning. The day sheet now sends a window for a night shift too (`from` 20:00, `to` 08:00 the next day, counted past 1440) and the screen uses its `from`. | `held_day.py` `extra_when`; `punch_fix.py` `_window_minutes`; `portal.js` `pfxPicked`, the window message |
| R1 shift ending at 00:00 | The reviewer's guess was right. A zero end time reads as false, so a 16:00 to 00:00 shift was never treated as overnight. Now `is not None`. Proven by a test that fails with the old test. | `held_day.py` |
| R2 range over a day off | The day loop skips days the approval will not mark: `not doc.include_holidays and doc._is_day_off(day)`. I used the override class's own `_is_day_off` (the shift's holiday list, else the employee's), the same test its `should_mark_attendance` uses, and not the reviewer's plain `is_holiday`, because this app's rule also reads the shift's list. Proven by reading: `create_attendance_records` marks only days where `should_mark_attendance` is true, so a day off is never marked and cannot become a 0-hour day (my test approves such a range and checks no Attendance exists for the off day). With `include_holidays` ticked the day is still checked (tested). | `punch_fix.py` `_no_time_on_no_punch_day` |
| R3 day not marked yet | Uses the existing `blocked_sentence("unmarked", ...)` ("This day has not been marked yet. You can fix it once it has."), not retyped. | `punch_fix.py` |
| R5 wording | The approval sentence only says "press Add missing time" for a one-day request whose day has an Attendance row. For a range or a day not marked yet it says the day has no punches or has not been marked, to send the times one day at a time once marked, or choose an away reason. | `punch_fix.py` |
| R5 half day | Removed the `half_day` exemption from `_no_time_on_no_punch_day`. One token. A half-day no-time request on a no-scan day is now refused at filing and approval like a whole day. The portal never sends a half day, so this only closes Desk and REST. | `punch_fix.py` |

R4 (queries in a loop): `_no_time_on_no_punch_day` asks two things per day (`day_row`, `counted`) in a loop, and now also `_is_day_off` per day. It runs at filing and again at approval. It is bounded: it stops at the first offending day, a future day has no row, and the filing window limits how far back a request can start. It returns at once for a punch fix and for the four away reasons. The docstring says so. The tester's figures (filing 34 against 32 queries, approving 101 against 85) were measured somewhere I could not find: **not found** in `04-test-report.md` or the `qa`/`qa4` test files. If someone wants them tied to a request shape, the tester has to say which.

Tests changed that the tester wrote: `test_no_time_request_alv770_qa4.py` R4 pinned the false refusal. It now puts the Saturday on the employee's holiday list (a row added to the shared test list and removed again) and expects the request to be FILED; without the holiday it is still refused. R6 pinned "Ask HR" for yesterday with no row: it now expects the "has not been marked yet" sentence. The R3 qa4 test, which printed "Ask HR" for an unmarked day, expects the new sentence. My own half-day test, which said a half day is not refused, now says it is refused. All are on purpose, per this round.

New tests (`test_no_time_request_alv770.py`, class RoundFive, and one JS check): early arrival 21:45 on a night shift ends Present with the punch on the evening; a 16:00 to 00:00 shift moves 00:30 to the next day; the night-shift window runs past midnight; the range over a day off is not refused and is refused with `include_holidays`; approving it never marks the day off; the unmarked day sentence; the approval sentence has no button for a range; the half day is refused. JS: 21:45 is inside the window for a night shift, Send is on.

Break tests (committed first, broken, watched fail, restored): window start rule back to shift start and `is not None` back to truthiness (early-arrival and midnight tests fail); day-off skip removed (both range tests fail); "unmarked" branch removed (the sentence test fails); `half_day` exemption put back (the half-day test fails); button sentence for every case (the approval-wording test fails); `_window_minutes` back to None for a night shift (the window test fails); `portal.js` back to the shift start (JS: 13 passed, 1 failed).

## Round 6 (23 Dec 2026): the full CI failed on 12 older test files

CI run 51355311654 on tip ac922133: Python groups 1, 4 and 6 failed. All 12 files were outside the neighbour list used in rounds 4 and 5. I reproduced them on my own fresh `ci_site` (a770 stack) before changing anything. Every file failed the way CI said. The failing counts and the cause are below.

**None of the 12 is a real product flow our change broke. All are fixture-only: the test files a request with a missed-punch reason and no time, on a day with no punches, only so that a request exists. That is exactly what the owner decided to refuse (22 and 23 Dec). I changed the reason in the fixture to "On Duty", which needs no time and is not refused. No assertion was changed or weakened. `predated()` was not needed anywhere.**

| Test file | Failing on ci_site before | What the test is about | Fixture change |
|---|---|---|---|
| test_decided_as_045 | 15 | who decides (manager or HR), the two-day wait | `_request`: "Forgot to Punch In" to "On Duty". The same helper feeds 068 and 099. |
| test_decide_now_068 | 13 | who sees the buttons | the same helper (045) |
| test_decline_scope | 11 | HR may decline only inside their company | `_request`: reason to "On Duty" |
| test_approvals_personas_099 | 8 | attendance queue by persona | the same helper (045) |
| test_withdraw_after_decline | 6 | withdraw after a decline | `_request` and the "not mine" request: reason to "On Duty" |
| test_attendance_proof_103_b | 4 | bulk approve with proof | two fixtures: "Marked Absent by Mistake" to "On Duty". The proof rule never reads the reason (`attendance_proof.py` has no reason test, grep). |
| test_decide_refusals_alv434 | 4 | a workflow refuses an approval | `raise_correction(... reason=...)` to "On Duty" |
| test_attendance_doors_085 | 3 | the raiser door | `_raise`: reason to "On Duty" |
| test_attendance_proof_103 | 2 | proof on a request | `raise_as_employee`: reason to "On Duty" |
| test_company_scope_085 | 2 (from CI; not reproduced before the edit) | company scope | `_request`: reason to "On Duty" |
| test_leave_063_rules | 1, `TestHalfDayCorrection.test_a_full_day_correction_is_untouched` | the half-day hook leaves a full-day request alone | reason "Forgot to Punch Out" to "On Duty" |
| test_ai_leads_whatsapp_057 | 0 | not a failure | CI printed `=` for `setUpClass`, which is the runner's skip mark. Locally the run says "skipped=1". Inferred: the lead tests skip when their setup is missing. Nothing to change. |

The four files I re-ran with their old fixtures after I had already fixed them (434, doors, 103, 063) failed again as in CI (4, 3, 2 and 1 errors), which shows the change is what cures them.

Which door would a real person see? The employee who presses Tell HR with "Marked Absent by Mistake" on a no-scan day, and an HR person who files a no-time missed punch on the Desk. They see the sentences already agreed in rounds 4 and 5. No other door is touched.

The `PermissionError` traces in the CI log: they are printed by tests that send a request as a user who must be refused (`frappe.app.application` logs the trace of the 403 it returns). The test that follows each of them is a pass (checked: all 40 sampled traces are followed by a pass line, none by a failure). Comment, Version, Employee Advance and Alvoraa Photo Access Log are the tables that were refused. Noise, inferred.

Round 6 results (my a770 stack, `ci_site`): alv770 34, alv770_qa 31, alv770_qa4 17, and the 12 files above: all OK (045 20, 068 13, decline_scope 11, 099 8 plus 2, withdraw 6, 103_b 24, 434 4, doors 16, 103 27, company_scope 20, 063 43, whatsapp 057 skipped). Whole DOM suite 80 run, 0 failed. check_app_integrity 1363 OK. origin/dev had nothing new.

The whole alvoraa_portal suite was NOT run locally. I started CI parts 1, 4 and 6 on `ci_site` with a copy of `ci_test_part.py` pointed at `ci_site`, and stopped it after 162 tests passed and 0 failed. The three parts hold about 5,900 tests (2261 + 2296 + 1307 passes in the CI log, plus the failures), and my stack ran at about 15 tests a minute, so it would take about 6 hours. What proves nothing else is waiting: the CI run itself. At tip ac922133 groups 2, 3, 5 and payroll passed whole, and in groups 1, 4 and 6 every test passed except the 69 listed above (the CI log counts 62 + 1 + 6 failed lines). Everything after that tip is test fixtures. I did not grep every file for a no-time filing; the CI run is the better check. The honest next check is a new CI run on the test branch.
