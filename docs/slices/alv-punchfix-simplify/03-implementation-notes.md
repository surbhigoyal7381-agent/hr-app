# Missing-scan fix, simpler: implementation notes, RELEASE 1

Written 27 Nov 2026 by the full-stack engineer. Risk tier **1**. Built **locally only**: nothing pushed, no deploy command run on dev or production.
**Worktree** `/Users/mac/hr-app/.claude/worktrees/alv-punchfix-simplify`, branch `slice/alv-punchfix-simplify`, built on `origin/dev` `f771f2cb`. `origin/dev` had no new commits when I finished (checked with `git fetch` and `git log HEAD..origin/dev`: 0). Nobody else's work came in.
**Local commits:** `0a0b4d5e` (server), `4e85eb24` (employee panel and HR card), `2107adac` (old tests follow the new rules), `42df5549` and `c4f8035e` (notes), `74a77112` (layout redraw and switch deleted), plus a final commit for these notes.
**Test stack:** my own, `pfs-bench` / `pfs-db` / `pfs-redis` (image `alvoraa-app:dev-52f54cf`, site `test_site`, my worktree mounted). The shared `hrlocal-bench` was not used. To run on it I set `throttle_user_limit` to 100000 in the site config of `test_site` only (Frappe throttles User creation at 60 a minute; ALV-335).

## 00000 · Last small fixes, 29 Nov 2026 (after `05-review.md` and `06-security-review.md`, round 2)

**Incoming:** `275c7563` "ALV-487: a payslip keeps a record of changes made after it is paid" (`hooks.py`, a new `salary_slip_history.py`, its own test). None of my files; `hooks.py` is shared but the slice does not edit it. Rebased on it.
- **Security m4.** The D-B refusal now also runs on an edit: `len(types) == 2 and filer != login and (doc.is_new() or doc.has_value_changed(SECOND))`. HR and Administrator can no longer add a second time to a request they filed. Test `test_hr_and_administrator_cannot_add_a_second_time_by_editing_a_request_they_filed`; broken (back to `is_new()` only) it fails.
- **Review P3-A.** The lock applies to punch fixes only: `is_punch_fix(doc) or (is_punch_fix(before) and user != login)`. Work From Home and On Duty are back to the pre-slice behaviour. Test `test_hr_can_still_edit_an_employees_ordinary_request`; broken it errors with the refusal.
- **Review P3-B.** The panel keeps "Something wrong? Tell HR" on a day the list calls "Missing scan" but the panel cannot fix (an In, In day, even count): the link is hidden only when the panel shows the button (odd counted scans, `acOddScans`), a held day or a short day. JS test "an In, In day with an even count: no button, but the person can still Tell HR"; broken it fails.
- **P4.** `test_the_notice_names_a_second_added_time` now checks the exact sentences: "Back after break at 13:30 added" and "Out time 17:30 added". Broken (the kind logic forced to "in") it fails.
- **Results, one module at a time on the pfs stack (a guard waited while any other `bench_helper` run was going; none was):** `test_punch_fix_simplify` 41, `_qa` 20, `_r2` 4, `test_held_day_085` 45, `test_held_team_086` 33, `test_punch_fix_087` 134, `test_punch_change_088c` 40, `test_register_notice_088` 82 (photo Files cleared first), `test_payroll_rules` 87: all OK. JS 61, 39, 80, 27, 29 passed; `check_undefined_js.js` none; `check_app_integrity.py` OK.

## 0000 · Review fixes, 29 Nov 2026 (after `05-review.md` and `06-security-review.md`)

Incoming: nothing new on `origin/dev` (still `3ac90381` in the base). Decisions D-A, D-B, D-C are in the spec's decision list.
- **D-A (review P1-1).** The panel offers "Add missing time" when the counted scans are odd (`odd = pfxScans(d).length % 2`), held or not; the status line and the false "Nothing to do" are gone for those days; the month row says "Missing scan" and shows a dash for hours. Test: a non-held one-scan day shows the message and the button.
- **D-B (review P2-1 b).** Two times on a NEW request from anyone but the employee are refused in `validate` (`filer != login`), including Administrator. `_keep_to_what_can_be_added` lost its `own` argument. The SEC-10 test no longer files two times as Administrator: it patches `Document.insert` so the second check-in fails.
- **D-C (review P3-1).** One function `can_be_short(row)` (shift, not Held, no `leave_application`) is used by `validate` and `day_sheet`. The month list requires the day's own shift (not the default) and no leave type, so list and panel agree (P3-2 closed for these inputs; repeat-scan folding still differs in the list, the server stays the authority).
- **Security M1.** A save keeps the stored `alvoraa_review_status` (`validate`, top). On insert a client value of Declined, Withdrawn or Approved becomes Waiting. Every real writer uses `db_set`, so none is in the way; the 087, 085 and 088 suites are the proof.
- **Security M2.** The "turn it into an ordinary request" exception is now only for the employee saving their own request. For anyone else the change is refused.
- **Security m2.** The reason (`explanation`) is part of what `_refuse_a_changed_time` compares.
- **Security m1 / review P2-1 (a).** `SECOND` is in `CONFIRMED_CONTENT`. `register_notice` reads it (guarded by `second_ready`), names a second added time in a sentence, and leaves an EMPTY second time out of `_content_hash`, so old fingerprints do not change (test compares with the old formula). `_filed_item` returns `time_2` and `label_2`; the Confirm block shows both.
- **Small fixes.** "3h ." is "3h." (and "3h 1m"). Misleading test renamed (the old name promised an approval it never ran). New tests: SEC-1's refusal written to `security.log` (read from the file, no reason in it), HR's Approve sends `seen` (JS), "12:03 is accepted beside a 12:00 scan, 12:02 is not" (SEC-6).
- **Kept on purpose:** the savepoint in `apply` (SEC-10 names it), `PT_12H` and the 12-hour picker, `say_time` (release 2 needs them). Not deleted.
- **Final runs on the finished code (one module at a time, pfs stack):** `test_punch_fix_simplify` 39, `_qa` 20, `_r2` 4, `test_held_day_085` 45, `test_punch_fix_087` 134 OK. Run on the code one commit earlier (the only later change is that the employee may still correct their own reason, which the 087 test `test_b1...` needs; HR and others stay locked out): `test_held_team_086` 33, `test_punch_change_088c` 40, `test_day_change_088d` 72, `test_register_notice_088` 82 (photo Files and ALV085 employees cleared first), `test_payroll_rules` 87, `test_confirm_switch_alv430` 13. JS: 60, 39, 80, 27, 29, all passed. `check_undefined_js.js` none, `check_app_integrity.py` OK.
- **Two old tests changed because a decision changed them:** the QA control that let HR write the employee's reason (HR now writes `alvoraa_review_note`); the 087 `test_b1...` stays as it was, which is why the reason lock applies to everyone except the employee.
- **Break tests.** Every new test was broken once and failed: D-B, SEC-10 (rollback removed), R1 (odd day), D-C, the 3-minute window, M1, M2, m2, CONFIRMED_CONTENT, the fingerprint, the second notice sentence, the Confirm item, the security-log line. JS: odd-day button, Missing scan pill, "3h.", `seen`. One note: the security-log test fails when the refusal is removed (it asserts the refusal first), not on the log call alone.
- **Screenshots** refreshed in `/Users/mac/hrlocal-data/prototypes/alv-punchfix-simplify/built/`, plus `odd-desktop.png` and `odd-phone.png` (an odd-scan day that is not Held).

## 000 · Fix round 2, 29 Nov 2026 (Surbhi's two decisions)

**Incoming:** one commit came in on `origin/dev`, `3ac90381` "ALV-495: a second emergency contact on the joiner form" (joiner form, people fields, its own tests). None of my files. Rebased on it.
1. **ALV-496, lock the day.** `asks()` in `punch_fix._refuse_a_changed_time` now compares `from_date` and `to_date` as well, so an employee's sent request cannot be moved to another day (which skipped SEC-7, SEC-8 and R1 for that day). The test engineer's `expectedFailure` is now a normal test and passes; broken once (the day left out of `asks()`), it fails with "not raised"; restored.
2. **Taken back does not count toward the monthly limit.** `held_day.enforce_monthly_limit` leaves out `Withdrawn` as well as `Declined`. It applies to every request the limit counts; a held-day request was never counted, so the real effect is on ordinary-day and short-day requests. **The spec was silent** on this, now written into the decision list (`02-functional-spec.md`). New test: limit 1, send, take back, resend is accepted; broken once (Withdrawn counted again) it fails; restored.
3. **SEC-8 is not bypassed by a taken-back request:** the SEC-8 lookup already left Withdrawn out, and a taken-back request cannot be approved, so it never stands for a fix. New test: send, take back, resend, approve, a further two-time send is refused ("Two times were already sent for this day").

## 00 · Fix round 1, 28 Nov 2026 (after the test report `04-test-report.md`, verdict FAIL)

**P1-1, edits get past the creation checks. Chosen: the smaller option, refuse the edit.** Once a request the employee sent exists, nobody changes its time, second time or set-aside list (`punch_fix._refuse_a_changed_time`). Running SEC-1, SEC-7, R1 to R5 and SEC-8 again on every save would have meant a second copy of rules that need the day's scans and a "who is saving" test. The way to change a request is "Take it back", then send a new one (which meets every check). Two exceptions on purpose: an edit that turns it into an ordinary request (no time, nothing set aside) is allowed (085 F4 needs it), and requests filed by a manager or HR are not covered (HR may still correct those, as before). This also closes P3-5: HR adding a set-aside to an employee's waiting request is refused like a changed time. The two QA tests that expected the creation sentence now expect the edit sentence ("cannot be changed here"); the third already did.
**P1-2:** the two `test_register_notice_088` fixtures now use a held day for the employee's one-time send. The rule is unchanged.
**P2-1:** the Waiting screen draws the added rows with the server's stored `log_type` / `log_type_2` (`pfxRows(..., kinds)`); the machine scans around them are still labelled by position (that is the display of the order rule).
**P3-1:** the panel breakpoints are now 1099 px (400 px panel) and 899 px (phone), so 460 px holds at 1100 and 400 only below.
**P3-2 (decided, not changed):** approval does not rewrite the stored `log_type` of machine scans that move (the morning-IN case). The flip is on screen only and the hours are right, because the engine and `outcome()` pair by position. Where punches carry a kind (some Grace machines) the stored word can disagree with the screen; at DTC machine punches have no `log_type` at all (memory `dtc-log-type-empty`). Left alone so approval writes only what the request adds.
**Three layout differences (Surbhi, 28 Nov):** (1) on a phone an open day hides the held banner and the six tiles until Back (`.aco-top.has-open`, under 899 px); (2) the short-day panel has no Frappe status, it reads "Your day is short: you worked 3h 1m. Your shift is 09:00 to 18:00." plus the "Add both times" hint; (3) a held day's Worked cell is a dash, in the table and on the phone list. One JS test each (the phone one checks the class on the wrapper and that the stylesheet rule is under 899 px, because jsdom has no media queries), each break-tested once.

**Fix round 1, test results (my own stack, final code `1f21e230`, one module at a time; `pfs-bench`):**
- OK: `test_punch_fix_simplify` 26, `test_punch_fix_simplify_qa` 20 (the test engineer's four red tests are green), `test_register_notice_088` 82, `test_held_day_085` 45, `test_held_gaps_085` 6+1, `test_odd_punch_held_alv351` 15, `test_punch_fix_location_alv475` 5, `test_held_team_086` 33, `_proof` 11, `test_punch_fix_087_proof` 11, `test_punch_fix_087` 134, `test_punch_change_088c` 40, `test_held_slip_085` 1+7, `test_held_p1_machine_accounts_085` 3, `test_payroll_rules` 87, `test_confirm_switch_alv430` 13, `test_day_change_088d` 72, `test_one_rule_alv355` 9.
- JS: `portal_punchfix_simplify_test` 56/0, QA JS 39/0, `portal_correction_test` 80/0, `portal_held_team_086_test` 27/0, `portal_register_notice_088_test` 29/0. `check_undefined_js.js`: none. `check_app_integrity.py`: OK. ruff on my files: clean.
- **`test_attendance_correction`: the 3 failures are PRE-EXISTING.** Run on clean `origin/dev` `f771f2cb` (a detached worktree mounted in a second container on the same site): 148 run, 1 failure and 2 errors, the same three tests (`test_a_holiday_in_the_range_pushes_the_reach_further_back`, `test_a_weekly_off_counts_the_same_way`, `test_a_holiday_pushes_the_boundary_further_back`). They are about the filing window and the holiday list. Not touched, not fixed.
- **Site pollution I hit, so the reviewer does not lose time on it:** the test site keeps rows that tests commit. (a) 1,217 leftover employees of "ALV085 Company" made `test_held_gaps_085` run 25+ minutes (Frappe's absence job loops over every employee); I deleted them with SQL on `test_site`. (b) Leftover "Alvoraa Register Notice" File rows make `test_a_photo_cannot_be_used_twice` and `test_one_photo_per_page_is_required...` fail with "That photo was already used" when that module is run a second time, or after a killed run. This is an old isolation flaw, not this branch: on clean origin/dev the module is 82 OK, and on this branch after clearing those File rows it is 82 OK. Two of the 087 failures I saw mid-round (`..._before_payroll...`) were the same pollution and went away on a clean run.
- One change I made while fixing this: an edit that turns a request into an ordinary request (no time, nothing set aside) is allowed. `test_held_day_085` F4 needs it.

## 0 · Update, 28 Nov 2026 (Surbhi's two decisions)

**1. Layout redrawn to the prototype (was deviation 1, now resolved).** Own month only (`d.is_self`):
- No day open: one full-width table, Day, IN, OUT, Worked, Status. Held and short-day rows highlighted (amber). A held row shows what is missing ("13:05, 20:31 · 1 missing"). No empty half.
- A day open (desktop): panel on the right, 460 px (400 px under 1100 px), "Close ✕" returns the full table. Phone (under 900 px): the day list, and a day opens full width with "← Back".
- A correct day shows too: both scans, "Worked 9h 12m · shift 09:00 to 18:00", "Nothing to do on this day.", "Something wrong? Tell HR".
- Code: `acOwn`, `acOwnPanel`, `acOpenDay`, `acOwnStatus` in portal.js; `acDetail` split into `acDetailBody` (used by the old table for other people's months and by the panel for days with no fix button); CSS `.aco-*` in panels.css, design tokens only. Somebody else's month (HR, manager) and every other page are unchanged.
- Old test `portal_correction_test.js` read the old table for a person's own month; two selectors changed to the new table and one check now says "one status word per row" (Waiting for HR replaces Held, it is no longer added to it). New layout checks added to `portal_punchfix_simplify_test.js` (now 50). Break-tested: forcing the "open" class off failed "a day open: the panel is on the right beside the table...".
- Screenshots (desktop 1440 wide, phone 390 wide), in `/Users/mac/hrlocal-data/prototypes/alv-punchfix-simplify/built/`: `month-*`, `held-*`, `shortfix-*` (short day, two times picked, words shown), `ok-*` (correct day), also `short-*` (short day open before Add). Made by running the real portal.js in jsdom, then rendering the resulting HTML with the design tokens in headless Chrome. Not a live browser session on a real site.

**2. `HR_TIME_EDIT_REASKS_CONFIRM` deleted.** Callers grepped (`git grep`, whole worktree): `punch_fix.py` three lines only (the constant and its comment, `moves_time`, and its use in the `adds_cut or moves_time` test), plus one mention in the docstring of the test I rewrote. No JS, no other Python, no setting. Docs only: `docs/slices/087-.../02-functional-spec.md:862` and `03-implementation-notes.md:258` describe the old pending switch (history, left as written). The test that existed only for it was already rewritten to prove the refusal; renamed `test_hr_cannot_change_the_time_the_employee_sent`.

## 1 · What was built, by story

Rung on the ladder: new code, plus **one Custom Field** (as approved). No new DocType, no hrms edit, no cache, no job.

| Story / AC | What | Where |
|---|---|---|
| 1 or 2 times per request (D11) | `send` takes one `"HH:MM"`, or a list of one or two (real list or JSON text). More than 2 is refused. First time in `alvoraa_missing_time`, later one in the new `alvoraa_missing_time_2`. The server swaps them if they arrive in the wrong order (night shift) | `punch_fix.py` `send` (738-), `_in_order` (540-) |
| Custom Field `alvoraa_missing_time_2` | In `held_day.FIELDS[REQUEST]`, created by the existing `held_day.after_migrate`. A missing column is guarded by `second_ready()` (a site not yet migrated behaves as one-time only) | `held_day.py` 63-68; `punch_fix.second_ready` |
| IN or OUT by position, for many | `derive_many` (sorted by real time, each added time counts the ones before it); `derive` now calls it. `worked_out` and `outcome` take one tuple or a list | `punch_fix.py` 374-, `held_day.worked_out` |
| Short-day rule (120 min) | ONE pure function `short_day(offsets, shift_minutes)`: even count, 2 or more, shift minutes minus worked minutes (pairs 1st-2nd, 3rd-4th) at least `SHORT_DAY_MINUTES = 120`. Used by `validate` (from counted scans, never `working_hours`), `day_sheet`, and the month list `_day()` | `punch_fix.py` 258-; `attendance_correction._day` (`out["short_day"]`) |
| Odd-result refusal (R1) | Employee or manager: counted scans + added times must be even, else a plain sentence. Not applied to HR or Administrator, and not to the employee's own replacement of a request filed for them | `_keep_to_what_can_be_added` |
| Two times only on a short day, only from the employee (R2, R5) | Refused otherwise with a sentence that says what to do | same |
| Second time needs a first (R3), no repeat within the 2 min 59 s window of a scan or of each other (R4) | `validate`; `_check_not_a_repeat` now takes a list | `validate`, `_check_not_a_repeat` |
| SEC-1 employee cannot set a scan aside, every door | In `validate` for a new request: `access.refuse(...)`, logged as SEC-1. HR and Administrator can still | `punch_fix.validate` |
| SEC-7 typed times inside the shift and not in the future | On a two-time request from the employee: `start <= when <= end` (datetimes, night shifts after midnight) and `when <= now`. **Applied to two-time requests only**, as 01c says "short-day request" | `_keep_to_what_can_be_added`, `shift_window` |
| SEC-8 one two-time request per day | Refused when the day already has one waiting or approved (not declined, withdrawn or undone). It counts toward the monthly limit by construction: `alvoraa_for_held_day` is 0 on a short day (proven by a test) | same |
| SEC-10 both check-ins or neither, record shows both | `apply` loops over the added times inside one savepoint, rolled back if any insert is refused. `_snapshot` already lists every counted punch, so before/after show both | `punch_fix.apply` |
| SEC-9 HR's card | `card()` returns `asks` (each time, the server's IN/OUT) and puts both added punches in `after.punches`. The screen shows Machine scans, Asks to add (marked "typed by the employee, not scanned"), Day becomes (pairs), Now and If approved (status and hours), Shift, Reason, Approve, **Say no** | `punch_fix.card`; `portal.js` `acPfCard` |
| Day sheet | `short_day`, `request.time_2`, `request.log_type_2` (the server's own IN/OUT) | `punch_fix.day_sheet`, `_second_type` |
| Request payload | `missing_time_2` in `_shape`, the column in `request_fields` | `attendance_correction.py` |
| Employee flow | See section 2 | `portal.js` |
| 4 server sentences with a time follow one formatter | `punch_fix.say_time` (24-hour today; release 2 reads the setting here). Used in: repeat-scan sentence, outside-punch-window sentence, and in `held_team` "It is only {0} now" and "{0} fits as" | `punch_fix.py`, `held_team.py` |
| 12/24 in release 1 | **Every tenant stays 24-hour. No setting, no key, no flag.** The portal flow draws every time through `ptFmt`; one variable `PT_12H` (false) is the only thing release 2 changes. The 12-hour picker path exists and is tested by flipping the variable | `portal.js` `ptFmt`, `ptChosen` |

### Counsel's exception (D11.6): can HR change the employee's time on approval?

**Answer: the portal cannot. The Desk and REST could, and that is now closed.**
- `attendance_correction.decide` (read in full): on approve it writes only the note, the reviewer and the capacity (`stamp`), then submits. It has no time argument. `punch_fix.apply` uses the times as saved. So the card, the Inbox and the API `decide` cannot change a time.
- **Open path found:** an HR login could edit the draft's time on the Desk (or by `frappe.client.set_value`) and then approve. `_refuse_edit_by_others` did not catch it for a request the employee filed, and the old `HR_TIME_EDIT_REASKS_CONFIRM` switch (PENDING Surbhi) even described this edit.
- **Fix, no new HR feature:** `_refuse_a_changed_time` in `validate`: for a request filed by the employee, any other login (HR, Administrator, anyone) that changes `alvoraa_missing_time` or `alvoraa_missing_time_2` is refused with a plain sentence ("say no with a reason and ask them to send the right time"). The employee's own edit is allowed. Test proves the refusal and that saving the same time is not a change (`test_hr_cannot_change_the_time_an_employee_asked_for`, and break-tested).
- `register_notice.py:243-244` is **unchanged**.
- **The old PENDING switch `HR_TIME_EDIT_REASKS_CONFIRM` was deleted on Surbhi's word (28 Nov, section 0).**
- **Not covered:** HR adding a set-aside to an employee's draft (not a time). Not asked.

## 2 · The employee screen and HR's card (portal.js)

Built as drawn in prototype-v4 (version 14), words copied from it:
- Held day: "One scan is missing." plus, when the day has more than one scan, "It can be at the start of the day, or in the middle, for example when you came back from lunch." Short day: "Your day is short: you worked 3h 01m. Your shift is ... Did you come back after a break and leave without scanning? Add both times."
- One button **Add missing time**. Then hour and minute lists (minutes in 5-minute steps; 24-hour so no AM/PM today). Short day asks "When did you come back?" and "When did you leave?".
- Words under the lists: "You came back after a break at 14:00. It will be your IN. 20:31 becomes your OUT. Your day: 10:02 to 13:05, 14:00 to 20:31." The scan list is relabelled in order, the new rows marked "(you are adding this)", changed scans say "machine · was IN".
- Refusals in words: a time within 5 minutes of a scan ("... is your machine scan already. Pick the time that is missing."), two times within 5 minutes of each other.
- Why? Forgot to scan, Machine not working, Other (text box with the PRIV-2 line "Do not write health or family details. HR can ask you in person."). Send to HR is off until a valid time and a reason exist. "Nothing changes until HR says yes."
- Sent: "Waiting for HR", both asked times shown in place, marked "(you asked for this)", the reason, **Take it back** (calls the existing withdraw). Approved: "Paid" and "14:00 and 20:30 added by HR from your request."
- Correct day: "Nothing to do on this day." and "Something wrong? Tell HR" (opens the general request form, D9). The "Not about a punch?" link is gone from held and short days.
- **Notice line is not drawn** (PRIV-1). The Confirm block for a request somebody filed for the employee is unchanged.
- **Removed** (about 330 lines): the gap rows, the tap-a-punch-to-set-aside, the bottom-sheet dialog, the timeline strip block on the employee's own day, the sticky send bar, `acPfGap`, `acPfPunch`, `acPfToggleAside`, `acPfTime`, `acPfAdd`, `acPfClose`, `acPfSheet`, `acPfReasonInput`, `pfCounted`, and HR's card strips (`pfCardStrip`, `pfCardTimes`). **Kept** because the manager's rows (release 2) still use them: `acKind`, `pfFit`, `pfHH`, `pfStrip`, `acPfHost`.
- The month row gets a **Short day** tag (from the server's `short_day`).

## 3 · Acceptance, in short

| AC from the spec | Proof |
|---|---|
| (a) scans 10:00/13:01, times 14:00 + 20:30 -> request sends `["14:00","20:30"]`, approve stores IN, OUT, day becomes two pairs | Python `test_two_times_on_a_short_day_are_sent_stored_and_approved_together` (09:00/12:00 + 13:30/17:30 on the 09:00-18:00 fixture: Present, 7.0 h); JS "short day sends time as the list" |
| (b) 1 time on a short day refused by the server | `test_one_time_on_a_short_day_is_refused_and_the_control_two_works` |
| (c) 2 times on a held day refused | `test_two_times_on_a_held_day_are_refused_and_the_control_one_works` |
| (d) Say no leaves both times unsaved | `test_say_no_writes_nothing` |
| Mid-day: 10:02, 13:05, 20:31, pick 14:00 -> IN, 20:31 becomes OUT, two pairs | JS words test; server order rule `derive_many` (the servers's card test uses the morning case) |
| Morning IN missing: 13:05, 14:00, 20:31, pick 10:00 -> all three flip | JS (words, pairs); Python `test_a_held_day_missing_the_morning_in_flips_every_scan` (stored IN, card pairs) |
| SEC-1, SEC-7 (a, b, d, e), SEC-8, SEC-9, SEC-10 | Python tests named in section 5 |
| Time-bearing server sentences ready to follow a setting | `say_time` at 4 call sites |
| The manager's row (AC-42, short days for managers) | **Not built, by decision (cut).** Held rows unchanged (release 2) |
| Notice line hidden (PRIV-1) | JS test: the panel text has no "printed on" |

**Not satisfied / not built in release 1** (all on purpose, see section 6): the desktop table with a right-hand panel and the phone's own screen; the 12/24 setting and sweep (US-13, release 2); manager rows and manager short days.

## 4 · The seven non-functional dimensions, against the code written

| Dimension | Before -> after | Why |
|---|---|---|
| Performance | **Neutral** | Measured: one two-time `send` runs **98 SQL calls in 0.11 s** on the test site (`SEND-MEASURE`, one run, small data). The month list adds 0 queries (the rule runs on data already in memory). Card and day sheet add 0 queries (one more column in the request read). The unmeasured part: a real tenant's data volume |
| Security | **Improves** | SEC-1 closes the employee's set-aside power on every door. SEC-7, SEC-8, R1 to R5 bound what a short-day request can add. HR cannot change an employee's time. New exposure (an employee can ask for a whole pair) is bounded and HR decides each request |
| Reliability | **Neutral** | Two check-ins in one savepoint, proven by break test. A missing column before migrate degrades to one time. Risk: R1 now refuses a request the old server accepted (6 old tests needed changing, section 5) |
| Scalability | **Neutral** | Nothing grows with headcount on this path. Bounded reads only |
| Maintainability | **Improves** | About 330 lines of gap, sheet and timeline code removed; one `short_day` rule used in three places; one `derive_many`; one time formatter for the flow. Cost: two time fields instead of one |
| Data integrity | **Improves** | An odd result from the employee or manager door is refused. Both check-ins or neither. Times stored as 24-hour data, the format only changes how they are drawn |
| Compliance / privacy | **Neutral** | No new personal data. The PRIV-2 hint under Other. The notice line is not drawn. Counsel's exception handled (section 1). Logs: the new refusals log the document name only (via `access.refuse`), no times, no reasons |

## 5 · What I ran, and what came back (real runs only)

On `pfs-bench`, site `test_site`, commit `2107adac` plus the unused-import clean-up:

| Command | Result |
|---|---|
| `bench ... run-tests --module alvoraa_portal.tests.test_punch_fix_simplify` (my new module, 26 tests) | **OK**, 26 tests |
| **Final run on the finished code** (commit `42df5549`), in this order: `test_punch_fix_087` (134), `test_punch_fix_087_proof` (11), `test_punch_fix_simplify` (26), `test_held_team_086` (33), `test_held_team_086_proof` (11), `test_held_day_085` (45), `test_held_gaps_085` (6), `test_punch_fix_location_alv475` (5) | **all OK**, 271 tests. (`test_odd_punch_held_alv351` ran OK, 15, on the earlier code only) |
| Earlier run on the first version of my code | `test_punch_fix_087`: 1 failure and 5 errors. Each was a test that sent ONE time on a full day as the employee, or set a scan aside as the employee, plus the HR-time-edit test. I changed those tests (below). A second run had 1 error (the replacement test): fixed in code, because the employee's own replacement of a request filed for them must not be held to the even count |
| `node alvoraa_portal/tests/portal_punchfix_simplify_test.js` (new, 39 checks) | 39 passed, 0 failed |
| `portal_correction_test.js` 80, `portal_held_team_086_test.js` 27, `portal_register_notice_088_test.js` 29 | all passed (the JS tests that touch this area) |
| `node scripts/check_undefined_js.js` | `undefined identifiers: none` |
| `python3 scripts/check_app_integrity.py` | `OK - all consistent`, 1079 checks (no bench found, so its shadowing check was skipped) |
| `ruff check` on the files I changed | my new test file is clean. Two warnings remain in `attendance_correction.py` (an `l` variable name and a `lambda`), both already on `origin/dev` |

**Break tests** (commit first, break, watch that exact test fail, restore; `git status` clean after each):
- Python, each failed for its own reason: SEC-1 refusal off; the odd-result refusal off; shift bounds off; future-time check off; SEC-8 query broken; the savepoint rollback removed (the first check-in stayed: `[{'time': ...}] != []`); HR-changes-time guard off; threshold 119 instead of 120.
- JS, each failed for its own reason: 12-hour to 24-hour conversion wrong (12:05 AM and 12:05 PM tests); `set_aside` sent with a punch; the 5-minute check off; a short day sent as one time; "Asks to add" removed from the card.

**Old tests I changed** (the R1/SEC-1 behaviour change, as the analysis warned): in `test_punch_fix_087.py`, `Limits.own_fix` (short day, two times), the replacement-limit test (two short days), the two ReasonOnEveryRequest tests and `test_nothing_was_written_by_the_refused_attempt` (a one-scan day instead of a full day), the send test ("One punch per request" became the three-times sentence), the HR-time-edit test (now proves the refusal). In `test_punch_fix_087_proof.py`, the aside-only send now proves the SEC-1 refusal and the HR step files it as Administrator.

## 6 · Deviations from the prototype or spec, and what I did not do

1. (Resolved 28 Nov, see section 0: the layout is now redrawn.) New deviations from the layout work: on a phone the held-days banner and the six tiles stay above the open day screen (the prototype's day screen has neither); a day with Present or Work From Home shows "Paid" in the Status column as the prototype does, other statuses (Absent, Half Day) show their own word; the phone list shows every day, not only held and short days.
2. **Times are 24-hour** (release 1 decision), so no AM/PM list is shown today. The prototype's default is 12-hour.
3. **"Take it back"** in the prototype goes back to the picker. Built as the existing withdraw: the day returns to Held or Short day with its button.
4. **SEC-7 bounds and the future check apply to two-time requests only.** A held-day single time is not bounded to the shift (it never was).
5. **Night shift:** a typed time before the first scan on a night shift is treated by the old `extra_when` as after midnight and then refused by the shift bounds on a two-time request. Fail-closed. A held-day single time on a night shift behaves as before. Not changed.
6. **The month list's `short_day`** uses the page's own punch list (repeat scans collapsed by ALV-315's rule) and the expected minutes the page already has; the server uses the engine's `fold_repeat_scans` and the shift window. The two could disagree at an edge. The server is the authority: the screen can offer a button the server then refuses with a sentence. Not measured on real data.
7. **Hours "now" for a short day on HR's card** is the day's stored `working_hours`, as before.
8. The old `PENDING` switch is deleted (section 0).
9. The org-settings page, `set_org_setting`, `get_available_features`: **untouched** (release 2).
10. Performance: only one request measured (98 queries). Not measured: the whole month page, or a heavy HR queue.

## 7 · Unresolved, for Surbhi

- Deploy needs a **migrate** on every tenant (new Custom Field via `after_migrate`). Not run anywhere except my own test site.
- The security agent's verification of SEC-1, SEC-7 to SEC-10 and the counsel condition has not been done. This is a Tier 1 slice: independent review and security verification are still to run (`/slice-build` steps 5 and 6).
- Work board: I added a row for this slice in `/Users/mac/hr-app/.claude/work-in-progress.md` (the board is not tracked by git). Remove it when the work lands.
- Containers `pfs-bench`, `pfs-db`, `pfs-redis` are **stopped** (not removed; volume `pfs-sites` and network `pfsnet` kept) so a reviewer can `docker start` them. Remove with `docker rm -f pfs-bench pfs-db pfs-redis; docker volume rm pfs-sites; docker network rm pfsnet`.
