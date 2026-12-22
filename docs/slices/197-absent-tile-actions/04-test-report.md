---
slice: 197-absent-tile-actions
ticket: ALV-756
artifact: 04-test-report
author: hrms-test-automation-engineer (independent round)
date: 2026-12-22
risk tier: 1
tested (round 1): worktree .claude/worktrees/197-absent-tile-actions, branch slice/197-absent-tile-actions, HEAD 545cf0a9 plus one test added by this round. origin/dev fetched at the start and at the end of the sitting: e6b5af8e, the commit the branch sits on. Dev did not move.
---

# 04 · Test report

## ROUND 2 (final code, d8cce3c2, 22 Dec 2026): FAIL on one screen defect. Server and tests are green.

**Bad news first.** From the **See all** sheet, **Mark left** (HR) and **Left?** (manager) open their form *behind* the See all sheet. On a phone it is fully hidden; on a laptop only the bottom edge peeks out. The tester sees nothing happen. See all is the only way to reach the 4th person onwards, so most of the list cannot be marked. **P1.** Cause: the form's backdrop `.pfx-scrim` is z-index 1170 (`css/ess/panels.css:3494`); the See all overlay `.hm-ov` is 1300 (`panels.css:704`). Proven in the browser (`elementFromPoint` on the form's button returns the See all sheet) at laptop size, 360 px and as the manager. Not fixed (my brief); needs the engineer.

### What ran (Ran it)
- **Stack:** my own `a197-bench` (image `dev-52f54cf`, this worktree mounted, schema from this branch), `a194-bench` stopped for the sitting and **started again at the end**. New site `ci197.localhost`, built the way CI builds one (erpnext, hrms, alvoraa_portal, alvoraa_goals, crm, `allow_tests`). origin/dev fetched first: e6b5af8e, the commit the branch sits on; it did not move; no rebase.
- **Empty site: yes at the start.** One note: the fixtures reuse any Company already on the site, and an earlier module (089) leaves one; so "no Company at all" held only for the first modules. Same as CI.
- **CI setting I missed first:** CI sets `throttle_user_limit 1000` (ci.yml:665). I forgot it, and `test_absent_197_call` (25 tests, 3+ users each, one class) hit Frappe's "Throttled" on 14 tests. After `set-config -p throttle_user_limit 1000` it passed. **Not a code defect, but the 197 call module only passes where that limit is raised** (CI does).
- Command, one module at a time: `bench --site ci197.localhost run-tests --app alvoraa_portal --module alvoraa_portal.tests.<module>`.

| Module | Tests | Result |
|---|---|---|
| test_absent_197_access / budget / call / footprint / note / report | 4 / 1 / 25 / 4 / 5 / 3 | all OK (42) |
| test_absent_194_access / own_line_and_budget / rules / setting | 14 / 7 / 19 / 6 | all OK (46) |
| test_leaver_report_089 / _qa | 47 / 10 | OK (57) |
| test_frame_endpoint_registry_034 | 9 | OK |
| test_approvals_099 | 26 | OK |
| **Total** | **180** | **180 OK, 0 failed, 0 skipped** |

- **DOM:** `node scripts/run_dom_tests.js` (jsdom via a temporary symlink to the main checkout's node_modules, removed): **"DOM tests: 77 run, 0 not run, 0 failed"**.
- **Not run this round:** the other six-part CI files; the break-tests (code unchanged since round 1 except the engineer's fix commits, whose own tests pass). Both marked **not checked**.

### Browser pass (Chrome on this Mac, one connected browser, macOS; local site only; made-up people UIAnil...UIIndu, HR "UIHr", manager "UIMgr")
Phone sizes drawn as same-origin iframes 390x844 and 360x780 (Chrome would not shrink the window). The window itself was 1792 px wide, so the laptop size is also an iframe at 1440. Date typing was done with script events (the real date box did not take keystrokes from the tool); every press, sheet and answer is the real page.

| Item | Seen? | What I saw |
|---|---|---|
| See all sheet | **Seen** | Heading "Absent without leave", Close, all 9 names, a Mark left button on every row, reporter line on the reported row. Role `dialog`, aria-modal, labelled by its heading. |
| Success sheet | **Seen** | Heading **"UIChetan Test is marked as left"**; body "UIChetan Test is marked as left. Last working day Fri 11 Dec. Final settlement is due within 2 working days. Marked by you on 22 Dec 2026. Wrong person? In Desk, ..."; focus on **Done**; Done returned focus to the card heading and the count fell 9 to 8 (people). |
| Approved-leave refusal | **Seen** | "UIAnil has leave approved for a day after 11 Dec, so UIAnil is not absent without leave for those days. Cancel that leave first, or check the last day UIAnil worked. Nothing was changed." Red, wraps cleanly, nothing clipped, in a `role=alert` line. Employee still Active. |
| Dark theme (`data-theme="dark"`) | **Seen, defects** | Measured contrast: sheet title **1.08:1** (dark text on dark), the date value **1.17:1** (light text on the browser's white date box), **Cancel 2.12:1**, tile **Mark left 2.12:1**. Mark left (green) 7.86:1 and the red sentence 6.82:1 are fine. |
| 200% text | **Seen (stand-in)** | Chrome's zoom keys are not available to the tool, and the portal sizes in px, so root font-size does nothing. I used a 720x450 iframe (what 200% of a 1440x900 window gives). No sideways scroll, nothing clipped, sheet scrolls and its Mark left button is reachable, buttons 44 px high. **Inferred**, not real browser zoom. |
| Keyboard walk | **Seen, one gap** | Escape closes the See all sheet and focus returns to **See all 9**. Focus is trapped (24 Tabs: never left the sheet, cycled row, Mark left, row ... footer Close, header Close, first row). Mark left form: focus lands on the date box; Cancel returns focus to the row's button; Done returns focus to the card heading. **Gap:** on opening See all, focus is on the page body, not in the sheet (below). |
| Screen reader | **Tree only** | No real reader. Names: tile "Mark left: UIAnil Test", manager "Left? Report that UIAnil Test left", chip "Waiting for HR" is plain text (not a button); both forms are `dialog` + `aria-modal` + labelled by the heading; errors in `role=alert`. No live region on the success sheet (focus moves to Done, which reads the heading). Not heard by a person. |
| Tile height, 1440 | **Seen** | HR with one reported row: **346 px** (prototype 326). Manager: **326 px** (prototype 303). Rows 60 px (prototype 57), reported row 81 (70). Seed has no store text, so rows are two lines. |
| 390x844, 360x780 | **Seen** | Tile 505 and 517 px (HR), no sideways scroll, store text hidden on the tile, buttons 76x44, name button 59 to 111 px. Not comparable with the prototype's 682/704 (its rows carry a store line). |

### Differences from the prototype (none fixed)
1. **Form opens behind See all** (P1, above). The prototype shows it on top.
2. **Mark left / Left? buttons** are plain borderless grey text; the prototype draws bordered buttons.
3. **Sheet buttons:** Cancel and Mark left are two equal wide buttons; the prototype right-aligns two compact ones. The real sheet is a bottom sheet 560 px wide at every size (prototype is full width only on phone).
4. **Mark left sheet words:** "UIAnil can no longer sign in, and phone check-in stops." The prototype says "Anil's phone check-in stops." (The sign-in clause is new.)
5. **Success sheet:** body begins with the bold sentence "X is marked as left." again, under a heading that says the same; the prototype has a "Done" tick label instead and then the last working day.
6. **Approved-leave sentence** is new; the prototype has none.
7. Tile and rows 3 to 11 px taller than the prototype at 1440 (see table).
8. Colour: "See all" and links are the portal's green; the prototype's are its purple theme (the prototype is not the live theme).
9. Name shown in full ("UIMgr Test"): the brief says that is not a difference.

### Defects, ranked
| # | Level | What | Where | Label |
|---|---|---|---|---|
| 1 | **P1** | Mark left / Left? form opens behind the See all sheet and cannot be used from it | `public/css/ess/panels.css:3494` (`.pfx-scrim` 1170) under `panels.css:704` (`.hm-ov` 1300); opened by `awMarkOpen` `public/js/ess/portal.js:13133` and the Left? path | **Proven** (elementFromPoint, 3 cases) |
| 2 | P2 | Dark theme: the date value is invisible (browser white box, light text), the title is dark on dark, Cancel and tile Mark left are 2.12:1 | date box: no `input[type=date]` rule in `panels.css:3500` (only time/textarea); title: `.pfx-sheet h2` no colour (`panels.css:3496`); buttons: `.aw-btn` `panels.css:3955` uses plain `.btn` | **Proven** (computed colours). The title is the shared 089 sheet and was already this way; the date box and the tile button are 197's. |
| 3 | P3 | Opening See all loses focus to the page body, because `awFetch` redraws the sheet body at once and removes the button that was just focused. Escape and the Tab trap still work | `portal.js:13045` and `awSheetDraw` `portal.js:13034`; same code on origin/dev (checked) | **Proven**; pre-existing (194), more visible now that rows hold buttons |
| 4 | P4 | `test_absent_197_call` needs `throttle_user_limit` raised; fine on CI (ci.yml:665), fails on a plain local site | n/a | **Proven** |

Not checked: a real screen reader, real browser zoom, the dark See all sheet, a real finger on a phone, Safari/Firefox.

### Cleaned and put back
`a197-bench`, `a197-web` removed; site `ci197.localhost` dropped (archived inside the removed container); the python server on 8766 stopped; the node_modules symlink removed; Chrome tabs closed; **`a194-bench` started again** (Up). Nothing pushed. `hrlocal-*`, `alv642-*`, `vid100-*`, `e2e603-*`, `a176-*`, `a177-a191*` and `dtc194.localhost` untouched. Seed script (made-up people, a test password) lived only in the session scratchpad.

---

## ROUND 1 (earlier, kept below)

## Verdict: PASS WITH KNOWN GAPS (no defect found in the code)

Nothing I ran found a bug in the slice code. Three things are open and none is a code fault: the 2.5 s press limit (hers, re-timed on dev), the full six-part CI run (not done, see 2), and a few browser checks I could not finish (see 6).

## Bad news first

1. **My first full run was spoiled by me.** A six-part CI run I had started kept running after I thought I had stopped it, and a second run on the same site deadlocked 18 tests of 089. I threw that whole window away and re-ran every module alone, in one chain, after killing the old one. The numbers below are from the clean run only. The 089 module is green in the clean run (47 OK).
2. **I did NOT run the six CI parts end to end.** Part 1 alone ran for 25 minutes and was at its 172nd test when I stopped it (Mac load average 30 to 36 from other sessions). I ran every module from parts 1 to 4 that touches the changed files, by name (list in 3). Parts 5 and 6 hold none of the touched modules. **Not run: the other ~400 test files.** CI's own run is still the proof for those.
3. **The browser went away mid-test.** Half way through, the Chrome connection changed to a remote Windows browser that cannot reach this Mac's localhost. I got the phone and the main HR and manager flows done first (section 6). The See all sheet, the success sheet, dark theme and the prototype side by side were **not checked**.
4. **The press time cannot be judged here.** One real press from the browser took longer than the sheet's own 10 s limit while the Mac load average was about 30. The server had finished the job (Left, one note, login off). Her decision stands: re-time on dev after release.

## 1 · What ran, where

- **Stack:** my own `a197-bench` (image `dev-52f54cf`, the worktree mounted, nothing copied into a shared stack, database `a194-db`, redis `a194-redis`). `a194-bench` was stopped for the sitting and is to be started again at the end. `a197-web` (a web server with the worktree's JS and CSS) was mine, now removed.
- **Empty site, built the way CI builds one:** `ci197.localhost`, new site, then `install-app` for erpnext, hrms, alvoraa_portal, alvoraa_goals, crm, `allow_tests`. **Yes, empty.** The 197 fixtures build their own Company (`ensure_company` through the 194 Kit). I grepped the 197 files and the 194 Kit for a "first Company" lookup: none. Schema came from this branch's code (installed fresh).
- **Run by me, clean, one at a time on `ci197.localhost`:** `bench --site ci197.localhost run-tests --app alvoraa_portal --module alvoraa_portal.tests.<module>`.

| Module | Tests | Result |
|---|---|---|
| test_absent_197_access | 4 | OK |
| test_absent_197_budget | 1 | OK |
| test_absent_197_call | 20 | OK (19 of the engineer's and 1 I added) |
| test_absent_197_footprint | 4 | OK |
| test_absent_197_note | 5 | OK |
| test_absent_197_report | 3 | OK |
| test_absent_194_access / own_line_and_budget / rules / setting | 14 / 7 / 19 / 6 | OK |
| test_frame_endpoint_registry_034 | 9 | OK |
| test_leaver_report_089 / _qa | 47 / 10 | OK |
| test_portal_call_paths | 7 | OK |
| test_inbox_parts_042 | 32 | OK |
| test_approvals_099 | 26 | OK |
| test_employee_write_fields_alv266 | 23 | OK |
| test_install_hooks_parity / test_admin_call_paths | 4 / 13 | OK |
| **Total** | **254** | **254 OK, 0 failed, 0 skipped** |

- **DOM:** `node scripts/run_dom_tests.js` (jsdom 27.1.0, borrowed through a symlink to the main checkout's node_modules, removed again): **"DOM tests: 77 run, 0 not run, 0 failed"**. The 197 file alone: 71 checks.
- **The "known red" `test_approvals_099` did NOT reproduce.** It passed 26/26 on the empty site at this HEAD, and 26/26 at the base (origin/dev e6b5af8e, run in a throwaway worktree on a second site, since removed). The two failures the engineer saw are therefore specific to the old `test_site`, not to this slice and not to a fresh site. Cause: **not checked**.

## 2 · What I changed in the tests

- **Added `test_lone_hr_marks_directly`** (AC-34, no test existed). A lone confirmer's own report is refused ("Nobody can confirm this yet"), so they hold no open report, and the direct mark then works. Needed one thing the engineer's fixtures do not do: earlier tests in the class leave the confirmer role on their own HR users, so a "lone" confirmer was not alone. The test takes the role from everyone else first (rolled back with the class). Break-test: with `_recipients` forced to find a recipient, the test fails "PermissionError not raised" (right reason). Passes without the break.
- **Tried and deleted `test_manager_cannot_save_left_himself` (AC-60).** I broke the ALV-266 hook in-process and the test stayed green, because stock Frappe permissions refuse a manager's save first. It asserts framework behaviour, so per the no-over-engineering rule it is gone. AC-60 stays covered by the existing ALV-266 tests (266: 23 OK, manager sets Status Inactive is refused).
- Subtract pass: nothing else removed. The engineer's 36 tests all name an AC.

## 3 · Break-tests (watched fail for the right reason, restored)

All done in-process (a script piped on standard input, no file edited). Both numbers each time.

| Rule | How broken | With fix | Without fix |
|---|---|---|---|
| **AC-62 role removed after the page loaded** | `_is_confirmer` made to remember its first answer per user | `test_confirm_role_is_read_each_time` OK | FAILED, "PermissionError not raised" at the press after the role was removed |
| **AC-34 lone HR** | `_recipients` forced to return a recipient | OK | FAILED, "PermissionError not raised" (the report was wrongly accepted) |
| **SEC-7 / AC-47 / AC-44 the lock: two presses at once** | two real database connections (two processes, started on a shared clock, each held 2.5 s inside the call to widen the race); then `for_update` dropped from the Employee load | **A: OK. B: "BREsha is already marked as left."** Final: Left, 1 note | **A: TimestampMismatchError** ("has been modified after you opened it"), B: OK. Final: still one Left, one note |
| AC-60 manager REST save | ALV-266 hook forced to allow | n/a | stayed green, test deleted (above) |

What the lock break shows, plainly: **the lock is not the only thing stopping a double Left.** Without it Frappe's own "modified since you opened it" check still keeps the data right (one Left, one note). What the lock buys is the clean sentence, "already marked as left", instead of a raw system error. So the lock is correct and worth keeping, but a double press could not have written two notes. This is a **scripted run, not a repo test** (it needs two real connections and committed data). Both people were without a login, so the mid-save sign-out commit was not part of it.

The engineer's 15 break-tests (notes, tick, scope, read-back and so on) I did **not** repeat. I read the code each one guards and the in-process breaks I did run work the same way, so I trust the method, but those 15 are **inferred, not re-proven by me**.

## 4 · Traceability

"Auto" = a test in the repo that ran green in 1. "Manual" = in section 6 or the human checklist.

| AC | Proof | Result |
|---|---|---|
| 1, 2, 3, 5, 8, 9, 10, 15 to 29 (screen) | `portal_absent_197_test.js` (71 checks) | pass |
| 1 (44 px), 10 (no `min`), 8, 9 | browser, phone 390 and 360: Mark left and Left? buttons 44 px high, date input `min` null, empty date, "Give the last working day as a date." | **seen live** |
| 4 | `test_manager_row_reported_flag_only`; browser: Bina shows "Waiting for HR", no button | pass, seen live |
| 6 | covered by AC-30 | pass |
| 7 (tile height at 360, 390, 1440) | measured 360: 517 px, 390: 505 px (HR, 3 rows, store hidden, with one reporter line). Prototype figures are for other data, **not comparable**; 1440 height **not measured**; no sideways scroll at 360 and 390 | partial |
| 11, 12, 13, 14 | `test_absent_197_report` (3) + 089 (47, 10) | pass; 11 seen live |
| 15 | `test_button_only_for_confirmers`; browser: HR User (not a confirmer) has no buttons and `can_mark_left` false | pass, seen live |
| 16, 17 | `test_hr_row_reporter_line_and_nobody_else_gets_it` (peer HR User, manager and other-company HR get no key); browser: reporter line on HR row only | pass, seen live |
| 18 | `test_flat` (same statements for 2 and 6 people, HR and manager) | pass |
| 19 | JS test; browser: store text hidden on the tile at 390 and 360, shown at 1512 | pass, seen live (See all sheet not checked) |
| 20 | `test_hr_view_wins` | pass |
| 21 | DOM test (no age, no count) | pass |
| 22 to 29 | DOM test; browser: title, empty date, tick, sentence, the three server refusals, "Marking left…" and disabled, 10 s give-up with the honest sentence | pass; success sheet (26) **not seen live** |
| 30 to 33, 35 to 40, 41, 43, 45, 46 | `test_absent_197_call` (20) | pass |
| 34 | `test_lone_hr_marks_directly` (new) | pass, break-tested |
| 42 | the generic crash path: `test_nothing_personal_in_logs` and the DOM "hostile sentence is text" | pass |
| 44, 47 | the race script (section 3) plus `test_second_press_says_already_left` | **pass, scripted (not a repo test)** |
| 48 to 52, 56 | `test_absent_197_note` (5) | pass. **51 is a proxy** (see below) |
| 53, 58, 64, 66 | `test_absent_197_footprint` (4); 66 also read back on a fresh install: the Company field's description ends with the new sentence | pass |
| 54 | `test_silent_revert_is_caught` | pass |
| 55 | `test_happy_path_and_what_a_left_save_does`; browser: a real press left the login disabled, status Left, one note, and the ui197 count of "Left with an enabled login" was 0 | pass, seen live |
| 57 | existing 089 | pass |
| 59, 63 | `test_who_may_not` (7 callers), `test_confirm_role_is_read_each_time` (broad role) | pass |
| 60 | existing ALV-266 tests | pass (no new test, see 2) |
| 61 | existing 089 | pass |
| 62 | `test_confirm_role_is_read_each_time` | pass, **break-tested now** |
| 65 | measured, **not met on this Mac, not judgeable** | open, hers |
| 67, 68 | release record; `00-impact-analysis.md` section 3 (not re-read by me) | after release / not re-checked |

**AC-51 is still a proxy** (the Left and the note are already written at the moment ERPNext switches the login off). A real mid-save hook failure after a sign-out was not forced. Untested control, labelled.

### SEC, PRIV, OPS

| Item | Proof |
|---|---|
| SEC-1 only confirmers | `test_who_may_not`, `test_button_only_for_confirmers`, `test_confirm_role_is_read_each_time` |
| SEC-2 server decides whose | `test_scope_matrix`, `test_box_off_refused` (company Y, company Z box off, other branch, made-up id: one same sentence) |
| SEC-3 not self, not own report | `test_nobody_marks_themselves`, `test_raiser_cannot_confirm`, `test_lone_hr_marks_directly` |
| SEC-4 still on the list; failed list refuses | `test_on_list_recheck_and_a_failed_list` |
| SEC-5 date and tick | `test_tick_and_date_required`, `test_date_rules`, `test_punch_after_date`, `test_worked_day_after_date`, `test_open_request_after_date` |
| SEC-6 note first | `test_note_*` (4), `test_no_bypass_and_the_order`. Real commit mid-save: proxy only |
| SEC-7 double press | race script (section 3) |
| SEC-8 normal save, read-back | `test_silent_revert_is_caught`, `test_no_bypass_and_the_order` |
| PRIV-1 exact note | `test_exact_text_and_who` |
| PRIV-2 reporter to HR only | the access tests; no key reaches a manager, a non-confirmer or another company |
| PRIV-3 no names in logs and messages | `test_nothing_personal_in_logs`, `test_still_reporting_count_and_the_race` (no HTML, no names) |
| PRIV-4 truth after a failure | DOM test (lost answer never says "Nothing was changed"); seen live at the 10 s give-up |
| OPS-1 timing | see 5 |
| OPS-2 ERPNext read | in `00-impact-analysis.md`; the live press confirms: login disabled, Left saved |
| OPS-3 nothing recalculated | `test_past_date_recalculates_nothing` |
| OPS-4 footprint | `test_adds_only_the_call` |
| OPS-5, OPS-10 no name in the log line | `test_nothing_personal_in_logs`. The row reaching the Error Log list after the scheduler flush: **not checked** (needs dev) |
| OPS-7 | race script |
| OPS-8 10 s limit and button back | DOM test, seen live |
| OPS-9, OPS-11, OPS-12 | after release on dev. OPS-12 partly done: on a fresh install the description already ends with the new sentence |
| OPS-13 | EXPECTED 77 and 77 ran |

## 5 · Timing (one local figure, as asked)

One real press from the browser, as HR on a person with a live login, on `ui197.localhost` through `bench serve` (one process): the browser gave up at its 10 s limit; **server-side the press finished** (status Left, relieving date set, one note, login disabled). Mac load average at the time: about 30. **That figure says nothing about dev.** Not 2.5 s, not comparable. Re-time on dev after release (her decision).

## 6 · Browser checks (Chrome, local, signed in with made-up users; phone sizes drawn as same-origin iframes 390x844 and 360x780 because Chrome would not shrink below 500 px)

Seed: a made-up company, HR (confirmer), an HR User (not a confirmer), a manager, five absent people, one already reported by the manager.

Seen, as HR: **Mark left** on every row, 44 px high; a reporter line only on the reported row; store and company text hidden on phone and present on a 1512 px screen; no sideways scroll at 390 or 360; sheet title "Mark BRAnil Test as left?", empty date, unticked tick, the settlement sentence; reported row says "Reported left by BRMgr Test on 22 Dec. The last working day BRMgr Test gave: Sun 13 Dec. It is a guide only." with the date still empty; empty press says "Choose the last day BRAnil actually worked."; date without tick says "Tick the box…"; a real press saved and the second press said "BRAnil is already marked as left."
Seen, as the manager: **Left?** (44 px) on unreported rows and the grey chip **Waiting for HR** (28 px, not a button) on the reported one; the form opened titled "BRDev Test left?" with the date empty and no `min`; empty send says "Give the last working day as a date."; a date 42 days back says "That day is more than 31 days ago, so it cannot be reported here. Ask HR to mark BRDev as left."; a good date sent and the row turned to the chip with no reload; focus went to the card heading.
Seen, as an HR User who is not a confirmer: rows with the arrow, no buttons, no reporter keys.

**Differences from the prototype that I can state** (none fixed; each needs her yes):
1. The reporter's full name ("BRMgr Test") where the prototype says "Ritu". Engineer already listed it; the spec says the key holds the full name.
2. Before a date is chosen the manager's form says "You are reporting: BRDev Test." (the prototype has the date sentence). Listed by the engineer; unavoidable with an empty date.
3. The sheets use the portal's own dialog class, so shape and button style follow the 089 form, not the prototype's drawing. I saw it is clean at 360 and 390 (title, date, tick, sentence, Cancel and Mark left, nothing cut off). **Not compared by eye against the prototype**, because the browser went away.
4. **Mark left** and **Left?** are the plain grey button (as the prototype's non-primary `.btn`) [inferred from the CSS and screenshots, not from a side-by-side].
5. The prototype heights (580 and 643 at 390 and 360) are not comparable with my 505 and 517 (different rows). The 1440 height was not measured.
**Not checked:** See all sheet, success sheet, dark theme, 200% text, screen reader, a laptop-width manager view, the prototype side by side.

## 7 · Findings

| # | Level | What | Where | Note |
|---|---|---|---|---|
| 1 | P3 | After the 10 s give-up the sheet stays open and the tile behind still lists a person who is already Left. The sentence "Check the list before trying again" is right, but nothing refreshes the list; pressing again gives the clean "already marked as left" | `portal.js` `awMarkSend` timeout branch | By design in the spec (AC-25, AC-28). Worth a look only if slow presses turn out common on dev |
| 2 | P4 | `open_reports_about` shows the reporter's user id (an email) when the user has no full name | `leaver_report.py` (`names.get(...) or r.assigned_by`), seen only by confirmers | Cannot happen for a normal user |
| 3 | P4 | The two tests that use the confirmer role in the engineer's files leave the role on earlier users inside one class, so any new test that needs "only one confirmer" must clear it (as mine does) | `test_absent_197_call.own_confirmers` | Test debt |
| 4 | P3 | The 15 engineer break-tests were not repeated by me | n/a | Inferred only |

No P0, no P1, no P2 code defect.

## 8 · Not automated, for a human (full steps are not written here: the slice's human checklist is `01b` and the spec's section 8; each case below must still be written to the testing team's rule when the release comes)

| Cadence | Check | Where |
|---|---|---|
| Once, on dev after release | AC-65 timing: four presses (two with a live login), then the next Home load, milliseconds written down | ESS portal, Home, Absent without leave tile |
| Once, on dev after release | OPS-9, OPS-11: Left count per company moves by exactly one; that person's phones blocked; open report closed; no Left person with an enabled login | Desk, Employee list; count only |
| Once, on dev after release | OPS-12: read the Company field's help text after migrate | Desk, Company |
| Once, before dev | See all sheet, success sheet, dark theme, 200% text, a screen reader pass on both sheets | ESS portal, phone |
| Once | AC-7 heights at 1440 as manager and HR | ESS portal |
| Once, on dev | OPS-5/10: the Error Log row for a failed save appears after the scheduler runs and has no name | Desk, Error Log |
| Every release | the whole six-part CI run | CI |

## 9 · Leftovers I cleaned

- Containers: `a197-bench`, `a197-web` removed; `a194-bench` started again (see hand-back). Throwaway sites `ci197.localhost` and `ui197.localhost` dropped. Base worktree removed. The `node_modules` symlink in the worktree removed. The `python http.server` on 8765 stopped.
- Nothing pushed, nothing on dev or production, `dtc194.localhost` and every other stack untouched.
