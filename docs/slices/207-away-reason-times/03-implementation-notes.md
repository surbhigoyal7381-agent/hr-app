# ALV-789 (slice 207): On Duty, Work From Home, Field Work and Training take in and out times

Worktree `/Users/mac/hr-app/.claude/worktrees/alv-789-away-reason-times`, branch `slice/alv-789-away-reason-times`, rebased on origin/dev e272696d (ALV-790 came in: `portal.js`, `panels.css`, a test; nothing of mine touched). Local only. Nothing pushed, nothing deployed.

## What was built (file by file)

| File | What | Rung |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/attendance_correction.py` | `_away_time_fields`: for the four reasons, with a time, keeps the reason, turns the two times into `alvoraa_missing_time` + second time, refuses a range ("Times can be added to one day at a time..."), refuses two times if the site cannot take a second. `raise_correction` and `raise_for_report` take `missing_time_2` and use it. The client never sends In/Out | new code, ~40 lines |
| `alvoraa_portal/alvoraa_portal/punch_fix.py` | (1) times are a must on a one-day request on a no-scan Absent day that can take times (`_no_time_on_no_punch_day`, filing only); (2) a half day with times is refused; (3) the stamped manager door may put two times on a report's day (`_hr_on_a_no_scan_day`); (4) `apply` keeps "Work From Home" as the status; (5) an away request whose second time is before the first is refused in words instead of swapped | extend |
| `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js` | the two time boxes inside the Tell HR form (employee) and the manager's "Raise for a report" form: `acAtMode`, `acAtVerdict`, `acAtRender`, hooks in `acForm`, `acReasonHelp`, `bkLast`, `acPfPaint`, and `acSubmit` | extend |
| `scripts/run_dom_tests.js` | registers the new DOM test, expected count 81 to 82 | config |
| Tests | see below | |
| `.claude/context/ux-learnings.md`, `01b-ux-design.md`, `prototype-v1/` | the designer's files, committed with this work | |

No new DocType, field, patch or hook. No migrate needed.

## The 14 decisions (approved 24 Dec) and where each lives

1 times a must on a one-day no-scan Absent day: `_no_time_on_no_punch_day`. 2 no times on a day with scans: unchanged. 3 no pre-fill: the boxes start empty. 4 range: no times, the note in the form, server refuses times on a range. 5 slice-096 bulk: untouched (stamped door, no time, still "may"). 6 night shift: reused ALV-770 code (`extra_when`), tested by a new jsdom check (22:05 / 05:55 sent as typed). 7 half day with times refused: "A half day cannot have times. Remove one of them." 8 no shift: no boxes, as today. 9 cancel after approval refused: existing `refuse_cancel`, tested. 10 Work From Home keeps its status: `apply`. 11 late marks: same as a missed-punch fix (answer below). 12 old waiting no-time requests still approvable: refusal at filing only, tested. 13 existing held On Duty days: separate step, not done. 14 boxes inside the Tell HR form: built.

The three points she added on 24 Dec: (1) several days: "No times for several days. They may stay held." and "For hours, send one day at a time."; (2) "Left before came in" refused in words on screen AND on the server (employee: "You left before you came in. Check the two times."; HR / manager: "{first name} left before coming in. Check the two times."); a night shift is not affected; (3) Work From Home keeps "Work From Home" on the "day would be marked" line.

## Differences from the prototype (for the owner to accept or send back)

1. The manager's reason list is NOT cut to the four on a one-day request. It stays as today. Cutting it would take away reasons the slice-096 stamped door still allows.
2. The manager's "Last day" control is the existing date input, not the prototype's drop-down.
3. The time pickers start at AM / AM, as the prototype draws. The older ALV-770 pickers start at PM. Not unified.
4. Each picker has a hidden group name (`role="group"` with `aria-labelledby`) so a screen reader says "When did you come in". Not drawn, added for accessibility.
5. The manager form checks the order of the two times on screen, but not the shift window (the page has no window for a report's day, the prototype also has none). On a manager's night shift the order check is left to the server.
6. When the boxes show, the page's own proof check is skipped. The server's rule for typed requests decides and its sentence shows beside the button.
7. The manager form decides "this day has no scans" from the month list's day fields (status Absent, no scans, a shift, no leave). There is no server flag for it. The server still decides in the end.

## Payload

Own: `raise_correction(from_date, reason, explanation, missing_time="HH:MM", missing_time_2="HH:MM", file_id)` (no `to_date`). Manager: `raise_for_report(employee, from_date, to_date, reason, explanation, missing_time, missing_time_2)`. Never `missing_log`.

## Acceptance, honestly

All 14 decisions and the three points are met in code. Not met or not proven: a real phone (not checked); "existing held On Duty days" (decision 13, not built, separate step).

## The seven dimensions, against the code I wrote

| Dimension | Before | After | Why |
|---|---|---|---|
| Performance | n/a | neutral | A one-day filing of the four reasons adds two reads (`day_row`, `counted`). Ranges and approvals unchanged. Not measured. No new loop |
| Security | n/a | neutral, one widened door | A manager can add times to a direct report's day. Held by: direct reports only, the stamp set only by `raise_for_report` and cleared on every other door (`stamp_acting_fields`; a test breaks that and watches the forged-stamp test fail), HR-only decision, raiser cannot decide, window, no-future and "two times only from the employee, HR or the stamped door". The manager is held to the employee's limits (`_keep_to_what_can_be_added`) |
| Reliability | n/a | improves | Fewer approved days that stay Held. `apply` is the existing atomic one |
| Scalability | n/a | neutral | One day per request |
| Maintainability | n/a | neutral | The four names are in `punch_fix.AWAY_REASONS` and `portal.js` `AC_AWAY4`. Two copies, noted |
| Data integrity | n/a | improves | Approved days carry real punches (marked ADDED, shown as typed) and hours. The Work From Home status is kept, so org figures do not lose those days |
| Compliance / privacy | n/a | neutral | No new field. No log line carries a name, time or reason text. A self-typed time is a working-time record; counsel's view not asked (not checked) |

## Things the owner asked me to close

- **`next-time.js`**: it calls `raise_correction` with dates, reason and explanation only, no times, so it gets nothing new. On a one-day no-scan Absent day it now meets the refusal sentence, which its sheet shows as text. (Read, not run. I did not re-check whether that page is live.)
- **Slice-177 levels**: `attendance_levels.stamp_rule` stamps by company rule and who raised it, never by reason. Under rule `manager_only`, an employee's request WITH times is a punch fix, so it is stamped "Manager then HR"; without times it was manager-only. A request raised by a manager or HR is "hr_only". So an employee's away request with times needs HR's word too (read, not run).
- **Late marks**: a typed punch earns no green and no overtime (ALV-492, `payroll_rules.py` `typed_first_in` and `typed_last_out`, the refusal of the morning green at :1084). Late (red) marks and quarters come from the typed times, as for any missed-punch fix. An On Duty start typed 09:45 on a 09:00 shift is late. Not changed (read, not run).
- **Monthly limit**: counts these requests as before. **Proof** (corrected 24 Dec after the tester's D5): a timed request uses the **missing-time (held) proof switch**, `PROOF_HELD`, the same one Add missing time uses (`attendance_proof.py:52`). A no-time request uses the other one, `PROOF_FIX`. So a company with only the missing-time switch on is now asked for a file on a timed On Duty request, where a no-time one was not. The earlier wording here ("the typed-request setting", "the fix switch") was wrong.

## Tests

New: `test_away_reason_times_alv789.py` (18 Python tests, two classes) and `portal_away_times_789_test.js` (38 checks). Older tests that filed an away request with no time on a no-scan day now file it "as a request that predates the rule" (`predated()` / `desk_doc(predate=True)` / `old_request`), not by changing the reason again: `test_attendance_proof_103`, `_103_b`, `test_attendance_correction` (one place, `CorrectionCase.setUp`, which also covers `test_decide_refusals_alv434`), `test_bulk_fix_096` (one test), and the ALV-770 tests (the FILING sentence, one test replaced in two files).

Break tests (each seen to fail, then restored): Python, removal of the no-time away refusal (2 failed), manager door closed (3), `stamp_acting_fields` no longer clears the stamp (1), Work From Home status lost (1), half day allowed (1), range allowed (1), out-before-in swapped quietly (1), away times ignored (11). JS: the missing-time refusal removed (8), the several-days hook (1), toast suppression (1), manager payload (1), own payload (2), the several-days sentence (1). The Python break runs print counts only, so which tests failed is inferred from the counts and the one-to-one design of the tests, not read by name.

An honest finding: the first version had an extra "portal filing flag" test in `_hr_on_a_no_scan_day`. Breaking it changed nothing, because `stamp_acting_fields` already stops a forged stamp. I deleted it (subtract pass) and the forged-stamp test now guards the real mechanism.

## Shortcuts and debts

- **The two copies of the four reasons** (Python, JS): acceptable simplification.
- **A missed-punch request (not an away reason) with the second time before the first is still swapped quietly.** Unchanged from ALV-770. Intentional trade-off, said here so it is not a surprise.
- **Server rule and form ship together.** The server's "times are a must" sentence points to the new boxes. Shipping the server without the phone form would block On Duty on a one-day no-scan day. Dangerous if split: do not.
- **Test fixtures**: the "predates the rule" patch is a test-only patch. Temporary debt until the old tests are rewritten around a day with scans.

## What ran (all on `ci_site` in my own container, after the last code change unless marked)

Python, all OK: new module 18; ALV-770 trio 34 + 31 + 17; `test_attendance_correction` 151; `test_bulk_fix_096` 44; `test_attendance_proof_103` 27; `_103_b` 24; `test_decide_refusals_alv434` 4; `test_attendance_doors_085` 16; `test_company_scope_085` 20; `test_leave_063_rules` 43; `test_punch_fix_simplify_qa` 20; `test_decided_as_045` 20; `test_decline_scope` 11; `test_withdraw_after_decline` 6.
`test_held_day_085`: 52 ran, 6 failed. All 6 say "the backfill script is not at .../scripts/alv392_held_backfill_grace.py": my container does not mount `scripts/`. Not caused by this change (cause read in the output; not run against a container that has the folder).
DOM: the whole runner, 82 run, 0 failed (includes the new 38-check file). `node --check` on `portal.js` OK.
Not run: the ~36 other test files that mention the four reasons; a real phone.


## Fix round 1 (24 Dec, after the tester's report 04-test-report.md)

- **D1 / D1b were mine.** The slice-177 files (`LevelCase` is built on `p103.ProofCase`) and `test_attendance_request_shift_346` file a no-time Work From Home or On Duty request on an Absent day with no scan. Base (origin/dev e6f77bf1) passes them on the same fresh site `a789fresh`: `test_levels_177` 43 of 43, `shift_346` 5 of 5. CI part 4 runs the 177 files, part 1 runs shift_346, so CI would have gone red. The tester read the 109 sentences as the ALV-770 one; it is the reworded filing sentence of this slice. Fix: `ProofCase.setUp` now files as a request that predates the rule (so every file built on it is covered), and shift_346 does the same in its own setUp. I missed them because I only ran 13 files named in the ALV-770 notes plus what the first batch showed; I never searched for files that reach the rule through a base class.
- **D2** the manager's red lines are escaped when drawn (`gpEsc` at both places that write them: `acAtRender`, `acAtPick`). The two tester checks pass.
- **D3** an own timed request with an empty reason is stopped on the page, with the server's own sentence beside the button ("Say why, so HR can decide. A reason is needed on every request."), focus there, Send not greyed. **Difference from the prototype**, which draws "Anything HR should know" as optional: for the owner to accept, or to drop the server rule. The tester's check "FINDING-CHECK: the page lets an own request with times go with no written reason" asserts the old behaviour, so it now fails by design; I did not edit it. The manager's form already said "Write a reason so HR can decide." as a toast (existing).
- **D4** a person with no shift sent times is told "No shift is set, so times cannot be added. Ask HR to set one." (14 words) instead of the short-day advice.
- **D5** corrected above.
- **More differences the tester found** (for the owner; none changed): (8) with several days chosen the manager's form also shows the existing long line "Several days: only reasons that put a day right are offered..." and a count of Absent days; the prototype shows only its own two lines. (9) the manager's blue line and the button for several days ("Ask HR to fix 2 days") keep the product's existing words, not the prototype's. (10) On a night shift, before the person's day sheet has loaded, a time before the shift's start is read as the next day; the prototype uses the start of the punch window. The page has no window until the day sheet arrives; the server decides in the end. (11) "First day: Fri 11 Dec 2026" shows the year: it is the existing `bkDay` helper, shared with slice 096.

## Review fix round (24 Dec, after 05-review, 06-security-review, 07-devops-inputs)

Fixed (each with a test seen to fail first, by name):

| Finding | What changed | Test |
|---|---|---|
| R1 (P1) | `test_away_reason_times_alv789_qa.py` imports `get_holiday_list_for_employee` from `erpnext.setup.doctype.employee.employee`, where it is defined. `check_app_integrity.py`: 1375 checks, OK | the script itself |
| R2 (P1) | `acAtMode` shows no boxes when the day sheet says `blocked`, so a hand-marked or final-slip day still takes the no-time request | DOM "R2: a blocked day shows no time boxes", "R2: and the no-time request still goes, with no times". Server side: the existing `test_what_was_allowed_before_is_still_allowed` (hand-marked day, no-time On Duty files) |
| R3 | with times, the toast is skipped only when the sentence was written beside the button, so a lost connection says "We could not reach the office." | DOM "R3: a lost connection with times says so in a message" |
| R4 / F6 | `punch_fix.final_status` is the one place that says Work From Home; the review card and `apply` both use it, and the approval log line logs the stored status | `test_the_review_card_says_the_status_the_day_is_stored_with` |
| R5 | `acRoute` / `acRouteSync`: with the boxes showing, the grey line, the button and the sent toast use `route_punch` | DOM "R5: ..." (three checks) |
| F2 | `_keep_away_rules_on_every_door` in `punch_fix.validate`: a timed request with one of the four reasons needs words, on the Desk, REST and import too, and on an edit. A request that already exists with no words still saves and is approved | `test_a_timed_away_request_needs_words_on_the_desk_and_rest_and_an_old_one_without_words_still_saves_and_is_approved` |
| F3 | the same function: an edit cannot take the times off a request that had them (the no-time refusal is asked again) and cannot newly tick a half day over times. Old no-time requests still save | `test_an_edit_cannot_take_the_times_off_or_tick_a_half_day_and_an_old_no_time_request_still_saves` |
| R12 | one `predated()` in `tests/utils.py`, narrowed to the four away reasons (the ALV-770 filing refusal for missed-punch reasons is no longer hidden). Removed the six inner `with predated():` blocks, the copied patch in `test_attendance_correction.py`, the dead tag-stripping `replace` in `acSubmit`, and the literal list of four reasons in `acPfPaint` (now `AC_AWAY4`) | the files that use it, re-run (see the report) |

F2 and F3 are for the four away reasons only, as the portal rule was. A missed-punch request with a time and no words is not newly refused on the Desk.

### Decided by the owner on 24 Dec 2026 and built in this round

**F1 / R8, "yes, ask for proof if either switch is on".** A timed On Duty, Work From Home, Field Work or Training request asks for proof when the company's ordinary proof switch (`alvoraa_require_proof_fix`) OR its held-day switch (`alvoraa_require_proof_held`) is on. One rule, three places that now agree:
- the server's check in `raise_correction` and the document hook (`attendance_proof.proof_needed(..., away=True)`, `_needs_proof`);
- the form's own check, which now reads `proof_away` from the day's data when the time boxes show (it used to be skipped there);
- the file box is drawn for every own request already; only its "required" label still follows the ordinary switch (cosmetic, not changed).

Affected requests: only a timed request with one of the four away reasons, filed by the person. NOT affected: a missed-punch request (Forgot to Punch and the others, which keep the held-day switch alone), a no-time request of any reason (ordinary switch alone), and anything a manager or HR files. A manager's or HR's request has never asked for proof (it is stamped 0 for the person's own proof), so "the same rule for a manager" means the same as before: none asked. Test: `test_the_manager_door_never_asks_for_proof_whatever_the_switches_say`.
The tester's Q34 said the ordinary switch alone did NOT ask; that was the old rule. It is rewritten to the new rule.

**R6 / F5, "yes, tell the person at once with both times".** When a manager files a timed away request for a report, the person gets a notice at once. It is the same Notification Log row (type Alert, so it is never emailed) that a manager's held-day time already sends, and `notices.py` shows it in the portal by the fixed start "Your supervisor added". The sentence:
- title: "Your supervisor added On Duty 9:40 AM and 6:15 PM for 11 Dec. HR will decide. Tell HR if this is wrong."
- body: "Arjun Nair added On Duty 9:40 AM and 6:15 PM for 11 Dec. If this is not right, say so on the day and HR will see it."
One time only reads "On Duty 9:40 AM". The notice is written after the request is saved, inside a savepoint; if it fails it is logged and the filing stands. No notice when the person files for themselves. The morning job (`_repair_told`) already skips a request that has a row, so it does not tell twice; if the row is missing it makes it, now with both times (the job reads the reason and the second time too). HR filing in Desk has no notice, as for a held day (HR's own filings are skipped on purpose in `_repair_told`); the owner's words covered the manager. Tests in `AwayTimesManagerDoor`.

### Round 3 fixes (after test round 3, 25 Dec)

| Item | What changed | Test |
|---|---|---|
| N1 file box | While the time boxes show, the file box (Required mark and help line) follows `proof_away`, so it says what Send says | DOM "N1" (and its control) |
| N2 lost connection | The red line beside Send is cleared just before the call, so a lost connection after "Say why" shows its own message | DOM "N2" |
| N3 reason of a timed request | `validate` refuses a changed reason on a draft that has times, when either reason is one of the four. I found no code that edits the reason of a saved request: "Not right" and the replacement path build a NEW request (`punch_fix.py` ~890 sets the reason on a new document), and the Desk edit of an ordinary request is not affected, because that has no times | `test_the_reason_of_a_request_with_times_cannot_be_changed_in_two_edits` |
| N4 log | When the notice fails, the Error Log row holds our own line ("The notice could not be written (RuntimeError)") with the request name. Before, it kept the failing code's local values | `test_a_failed_notice_leaves_a_log_row_with_no_times_names_or_words` |
| N5 help text | See below | none (text only) |

Help text of the company setting "Require Proof On Held-Day Fixes" (`held_day.py`):
- Old: "Same, for the fix an employee sends for a held day (a missing punch). Pay stays held, not cut, while proof is missing."
- New: "Same, for the fix an employee sends for a held day (a missing punch), and for their own On Duty, Work From Home, Field Work or Training request that has times: those need proof when either this or the setting above is ticked. Pay stays held, not cut, while proof is missing."
It reaches a company only when the Custom Field description is re-applied (a migrate); I did not run one.

Cost: the notice adds 6 database calls on a manager's timed filing (the tester measured 47 against 41, warm). My earlier "about 4" was a reading of the code, not a count.

F3, where it stands: closed for one-step edits (taking times off, ticking a half day, changing the reason). What remains: HR can clear the times of a manager-filed request on the Desk, because the "who may change a request" refusal skips requests a manager filed (that is F4, owner's decision), and the employee may still turn their own timed request into an ordinary no-time one with the SAME reason (an old, deliberate allowance, 085 F4); on a no-scan day the no-time refusal then applies.

### Owner decision, 25 Dec 2026: no away request for today

Her words: "in that case don't allow for the same day, instead of showing the message after she filled everything."
- The four reasons (On Duty, Work From Home, Field Work, Training) cannot be started for today, on any door. Today is not marked yet and has no times to type; tomorrow it is.
- The sentence, on the page and from the server: "These reasons can be sent from tomorrow, with both times."
- Page: on today's row the four reasons are left out of the list (the same way the no-scan list already leaves out the others), and the line shows at once. The server tells the page which day is today (`today` on each day row, the site's clock, not the browser's). A manager's several-day range that ends today also leaves the four out and shows the line.
- Server: `punch_fix.refuse_away_today`, called first in `raise_correction` and `raise_for_report` (before the proof question, so nobody attaches a file for nothing) and again in `validate` for a NEW request, which covers the Desk, REST and import. A range that includes today is refused too. HR in the Desk follows the same rule. A request that already exists is never asked again, so an old waiting one for today still saves and is approved.
- What it takes away: before this, a no-time On Duty / Work From Home request for an unmarked today was accepted. It is now refused. A person who is working from home today has to tell HR tomorrow.
- Not changed: future dates. The portal refuses them already ("has not happened yet"). The Desk and REST do not refuse a future date, so HR can still file Work From Home for tomorrow or Training next week there. A range that STARTS in the past and ENDS in the future is refused by the new rule, because it includes today. The owner has not been asked about future dates.
- Existing tests that filed an away reason for today (found by the full run, not by guessing): `test_attendance_correction` (9: the manager's and the employee's filing-window tests and `recent()`), and `test_employee_window_084_independent` (3). They are about which days may be asked for, and the window's edge IS today, so they now file as a request that predates the today rule (`tests/utils.todayable()`, one patch, started in `CorrectionCase.setUp` and in the 084 `setUp`). Nothing else in them changed; the window checks still run. `test_attendance_proof_103_b` failed once in the long run (`test_ac57_hr_may_approve_a_row_a_manager_marked_verified`) and passed alone on the same head (24 OK), so that was leftovers on the site, not the rule.
- Tests: `test_the_four_reasons_cannot_be_started_for_today_on_the_portal_desk_and_rest_doors`, `test_a_manager_cannot_start_the_four_reasons_for_today_for_a_report_one_day_or_several`, `test_today_controls_other_reasons_are_untouched_and_yesterdays_night_shift_day_still_takes_times`, `test_a_request_dated_today_that_is_already_waiting_still_saves_and_is_approved`; DOM "TODAY" checks (employee, manager, range, and controls).

### Architect round 3 and security re-check (25 Dec 2026)

Built on head `cc75a566`, all inside the owner's 25 Dec decision.

**T1: the three places that refused only after everything was filled now leave the four reasons out at once.**
- The side-menu Attendance Request page (`requests.html`, `portal.js` `arTodayCheck`): dates that include today hide the four options, clear a chosen one, and show the line. It uses the browser's own date (`localToday`), because that page has no server date. Intended difference from the other forms, which read the site's today.
- The several-people form (`portal.js` `bkRender`): a range whose last day is today (the form's own `max` is the browser's today) drops the four and shows the line (`bk-today`).
- The new-look sheet (`next-time.js` `openFix`): reads the site's `today` flag on each day row (the rows come from `attendance_correction.month`, so they carry it) and drops the four when the run of days reaches today. Reachable only where `frappe.conf` has `portal_preview` and only by a System Manager (`www/hrms_employee_next.py`; `scripts/check_preview_flag.py` keeps the flag off production deploy files). Fixed because it was a few lines.
- Page checks: `portal_away_times_789_test.js` (8 new), `next_time_pay_test.js` (5 new). Each was seen failing with its filter removed.

**N3: a space round the reason.** Proven first: with `"On Duty "` the proof stamp was 0 where it must be 1, and a today request was refused by the wrong rule. Fix: trim `doc.reason` in the first `before_insert` hook (`attendance_proof.stamp_proof_required`) and at the top of `punch_fix.validate`. Frappe trims every Select field the same way (`base_document.py`, the Select check), so the checks now see what is saved. Tested with a leading space, a trailing space, a tab, newlines and a no-break space, on a new request and on an edit. Other fields the rules compare: dates are read with `getdate`, which gives the same day for seven spellings I tried (spaces either side, with a time, `25-12-2026`, `12/25/2026`, ISO with T); the half-day tick is read with `cint`; the written reason is already `.strip()`ed. The one string compare left (`str(from_date) != str(to_date)` for a punch fix) can only refuse, never allow.

**N4 / T6: an edit is asked the two filing rules again.** In `punch_fix.validate`, after the changed-reason lock: when a draft's from date, to date, reason or half-day tick changed, ask `refuse_away_today` and `refuse_no_time_on_no_punch_day` again. An edit that touches none of the four is not asked, so an old waiting request dated today still saves and is approved (that test stays green). Tested: a no-time request moved onto today; "Other" for today changed to On Duty; a no-time half day unticked on a no-scan Absent day; a timed request with its reason changed and times cleared (still the older "reason cannot be changed" sentence, because the lock runs first).

**N2 leftover.** `held_reminders._repair_told` now logs the same short message as the filing path ("The notice could not be written (<kind of error>)."). Test: the repair's log row holds no times, no name, no written words. Not changed, for a separate ticket: Frappe's `log_error` also stores the web request in the Error Log `metadata` field (`frappe/utils/error.py`), which holds the submitted form values; only a System Manager can read Error Log rows, and only when something failed.

**Filing limit of 0 (test added).** Settings: company-wide defaults `alvoraa_employee_filing_window_days` (employee's own day) and `alvoraa_manager_filing_window_days` (manager for a report), stored in `tabDefaultValue` with parent `__default`. Blank is no limit, 0 is today only. With 0, today is refused by the new rule and yesterday by the limit, so the employee can never send the four. Not changed; the test names the consequence.

Tests: my module 39 (was 34), all OK on this head. Break-tests seen failing: no trim in the first hook, no trim in validate (edit), no re-ask on edit, the repair log keeping its traceback, and the today rule off for the limit-0 test.

**A test-site trap found on the way:** `test_attendance_proof_103_b` read only the first 50 waiting requests (`to_review`, 50, oldest first). My fresh test site had collected 163 waiting requests from earlier runs, so two tests failed with a KeyError. They passed again after I deleted the waiting drafts on that test site (my own `a789fresh`). Not a code fault.

### Still open, waiting for the owner (not changed)

- F4: HR editing the times of a manager-filed request and then approving it.
- R11: "Not right" turns a Work From Home replacement into a missed-punch request, so the day ends Present.
- R9: the manager's own approval row shows only the first time.
- R10: night shift before the day sheet loads reads a 9:45 PM arrival as the next day.

### T5, the sentence (25 Dec 2026)

"Today is not marked yet. Send this tomorrow, with both times." was untrue when today was already marked Absent. Everywhere (the four forms, the new-look sheet, the server refusal, the tests) it now reads "These reasons can be sent from tomorrow, with both times." The earlier sections of these notes and the review files name the old sentence as it was at the time.
