---
slice: 197-absent-tile-actions
ticket: ALV-756
artifact: 03-implementation-notes
author: hrms-fullstack-engineer
date: 2026-12-22
risk tier: 1
built at: worktree /Users/mac/hr-app/.claude/worktrees/197-absent-tile-actions, branch slice/197-absent-tile-actions, built on origin/dev 5a37b189, then rebased at the end onto origin/dev e6b5af8e (22 Dec). Local only. Nothing pushed.
---

# 03 · Implementation notes: "Left?" and "Mark left" on the absent tile

## Bad news first

1. **The 2.5 s limit for the press (D3, AC-65) was NOT met on this bench.** HTTP presses of a person with a live login session took 4.54, 4.66, 2.75 and 3.46 s. A person with no live session took 1.50 s once. Details in section 5. Her rule is "slower does not ship", so this needs her decision. The cause is not my code (section 5), and this Mac was under heavy load (load average 10 to 16), so the real figure on dev is unknown. **Not checked: any timing on dev or production hardware.**
2. **The browser parts that need a real phone were not done.** No tile heights at 360, 390 and 1440 px (AC-7), no 200% text, no screen reader pass. The screen is proven in jsdom only (71 checks).
3. **Two things the spec asked for are only partly proven.** AC-47 (two presses at the same time) is tested as two presses one after the other, not on two real connections. AC-51 (hook fails after the sign-out) is tested as a proxy: at the moment ERPNext switches the login off, the note and the Left status are already written. I did run four real web presses for people with a live session (they all worked), but I did not read the note back afterwards, so that is not evidence for AC-51.
4. **D2's error-log line is written but I did not prove it shows up.** It is a deferred Error Log row (so it survives the rollback of a failed request). Whether the scheduler flushes it into the Error Log list was **not checked**.

Labels: **proven** = ran it or read it, named. **not checked** = did not.

## 1. What I built, file by file

Rung 4 (new code) as approved. No new DocType, field, setting, patch, hook line or job.

| File | What changed | Mechanism |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/absent_without_leave.py` | (a) `mark_left_from_absent_list(employee, last_working_day, confirmed)`: the one new call. POST only. Order: `_who` is HR, caller is a confirmer, tick, scope lookup (database condition, no status filter), date, lock the row, already Left, own report, date rules, still on the list (`lists_for` for that one person; a failed list refuses), punch / worked day / waiting request after the date, count of people who report to the person, `has_permission`, **note first** (`doc.add_comment`), then `doc.save()`, then a read-back. (b) `_add_actions`: `can_mark_left` for HR, `reported` for a manager's row, `reported_by/on/day` for confirmers only. (c) `_is_confirmer`. (d) the help-text sentence in `HELP`. | extend |
| `alvoraa_portal/alvoraa_portal/leaver_report.py` | An empty date is refused on the server (D4, `getdate("")` is today). The 31-day refusal is its own sentence ("Ask HR to mark Anil as left"); before-joining is another (AC-11, 12). New `open_reports_about(ids)`: two queries for any number of people. `open_reports_by` and `open_report_about` untouched. | extend |
| `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js` | `awRowHtml` is now a name control plus a button or chip (no button inside a button). New `aw` functions for the Mark left sheet. The 089 form (`lv*`) opens empty, has no `min`, refuses an empty date on the screen, and can be opened from the tile (`LV.home`). Only the `aw` and `lv` blocks. | extend |
| `alvoraa_portal/alvoraa_portal/public/css/ess/panels.css` | `.aw-row`, `.aw-act`, `.aw-btn`, `.aw-chip`, `.aw-st` (hidden under 1024 px on the tile only), `.aw-tick`. `.hm-row` not changed. | extend |
| tests | `fixtures_197.py`, `test_absent_197_{call,note,access,report,footprint,budget}.py`, `tests/portal_absent_197_test.js` | new |
| pinned lists | `test_frame_endpoint_registry_034.py` (new row and the counted reads: get_all 5 to 9, db.sql 2 to 3, db.count 0 to 1), `test_absent_194_access.py` (HR's top-level keys), `portal_leaver_report_089_test.js` (sets a date; checks the empty one), `scripts/run_dom_tests.js` (EXPECTED_BROWSER_TESTS 76 to 77, the file added to the list). | pin |

D1 (catch ERPNext's "still reporting to" HTML and throw our count sentence) is in. D4 is in. D2: one deferred Error Log line with the employee id, the company and the exception class, never a name.

**Subtract pass.** I removed from my own first draft: a separate helper for the note (inline), a rate limit on the HR call (the spec dropped it), a second reporter field, and a `try` around the note. I kept the `has_permission` pre-check, the read-back and the count check for the reasons in 00 section 10. Nothing else came out; the diff has no helper called once except `_first` (used four times) and `_no`.

## 2. Her decisions, and where each one is in the code

| Decision | Where |
|---|---|
| N1 remove the picker's `min` | `lvPaint`: no `min`. Server still refuses over 31 days, with "Ask HR". |
| N2 reporter line to confirmers only | `_add_actions`: reporter keys only when `can_mark_left` is true |
| N3 one merged phone sentence, no date echo | `awMarkPaint` |
| D1 | `except InactiveEmployeeStatusError` then `clear_messages()` then the count sentence |
| D2 | log line (see bad news 4); release note and OPS-10, OPS-11 are for the release |
| D3 | measured (section 5); not met |
| D4 | `send_leaver_report` |

## 3. The ACs (68), how each is met, and what is not

All 68 are covered except where stated. I name the test for the ones with a proposed test name that I merged or renamed.

- **AC-1 to 3, 5, 8 to 10, 15, 19 to 29**: `portal_absent_197_test.js` (71 checks). AC-1's "at least 44 px high" and AC-7 (live tile heights at 360, 390, 1440) and AC-29's 360 px no-sideways-scroll are **not checked** (jsdom has no layout). The CSS gives `min-height:44px` to the button and 56 px to the name control; unproven live.
- **AC-4, 16, 17, 20**: `test_absent_197_access.py` (4 tests).
- **AC-11, 12, D4**: `test_absent_197_report.py` (3). AC-13, 14: the existing 089 tests pass unchanged (the 089 date-window test still passes: its words "31 days ago" are still in the new sentence).
- **AC-18**: `test_absent_197_budget.py`: the tile call runs the same number of statements for 2 and for 6 people, for HR and for a manager. (The 194 test that counts `lists_for` is untouched, as 00 said.)
- **AC-30 to 47, 54, 55, 59, 62, 63**: `test_absent_197_call.py` (19). AC-34 (lone HR) has no test of its own: it is the same path as the happy path with one confirmer, and the refusal of a lone HR's report is 089's own code. AC-47 see bad news 3. AC-44 (lock) is in the code (`for_update=True`) and is not provable in a single connection.
- **AC-48 to 52, 56, 57**: `test_absent_197_note.py` (5). AC-57 is the existing 089 hook, unchanged.
- **AC-53, 58, 64, 66**: `test_absent_197_footprint.py` (4). AC-66: the test checks the words. That a migrate rewrites an existing field's description (assumption A3) I proved by running `after_migrate()` on test_site and reading the Custom Field back: the new sentence is there. The test itself does not run it, because `create_custom_fields` commits.
- **AC-60, 61**: existing tests; no new case added for AC-60 (the REST save by a manager). **Gap, small.**
- **AC-65**: measured, not met (section 5). **AC-67**: after release. **AC-68**: in 00 section 3.

**Seen to fail (break-tests).** I committed first, then broke the code one rule at a time, ran the named test, and restored with `git checkout`:

| Rule removed | Test that went red |
|---|---|
| box-off check (`companies` no longer cut to the ones switched on) | `test_box_off_refused` |
| confirmer check | `test_who_may_not` |
| scope condition in the lookup | `test_scope_matrix` |
| "still on the list" re-check | `test_on_list_recheck_and_a_failed_list` |
| punch / worked day / waiting request check | `test_punch_after_date` |
| note moved after the save | `test_note_and_left_are_written_before_the_login_step` |
| read-back after the save | `test_silent_revert_is_caught` ("PermissionError not raised") |
| D1 clear and count in the except | `test_still_reporting_count_and_the_race` (ERPNext's own error comes out) |
| own-report check | `test_raiser_cannot_confirm` |
| confirmer gate on the reporter keys | `test_hr_row_reporter_line_and_nobody_else_gets_it` |
| `defer_insert` on the log line | `test_nothing_personal_in_logs` |
| tick check | `test_tick_and_date_required` |
| (JS) a lost answer claims "Nothing was changed" | 4 DOM checks red |
| (JS) a reported row keeps its button | 2 DOM checks red |
| (JS) the 089 date starts as today again | 5 DOM checks red in the 197 file |

Two of these were red for the wrong reason the first time (the read-back one and the `defer` one): my own mock was too narrow and raised its own error. I fixed the mock, put the break back, and saw "PermissionError not raised". **Not break-tested:** the role-removed case (AC-62) and the `for_update` lock.

**Empty site.** Every new test builds its own company (`ensure_company`), people, users and holiday lists. They ran on `test_site` here, not on a truly empty site. **Not checked: an empty-site run** (CI's part 1). A pitfall I hit and fixed: `create_custom_fields` inside a test commits, so I took it out of the test.

## 4. Differences from prototype-v1 and from the spec

| What | Prototype or spec | Built | Why |
|---|---|---|---|
| Line under the manager's form title before a day is chosen | "You are reporting: Anil Kumar · last working day 21 Dec 2026." | "You are reporting: Anil Kumar." until a day is picked, then the old sentence | With an empty date the old sentence read "last working day ." (AC-8 says the words are unchanged; this is the one place that cannot be) |
| Reporter's name on HR rows and in the sheet | "Ritu" | the full name the server sends (for example "Ritu Sharma") | Two Ritus on a team; the spec says the key holds the full name |
| Second sentence after a server sentence | spec AC-42 | appended only when the server sentence is not one of our own refusals (`exc_type` is not PermissionError) | So an ERPNext sentence never claims "Nothing was changed" |
| Success and form sheets | their own sheet in the prototype | the portal's existing `pfx` dialog (the same one the 089 form uses) | one dialog style; **I did not compare it to the prototype by eye** |
| Order of two refusals | spec section 9: input before scope | the empty-date sentence comes after the scope lookup | that sentence names the person; before the scope check it would name someone out of scope |
| CSS class names | `.rw`, `.rw-main`, `.wait` | `.aw-row`, `.aw-main`, `.aw-chip` | the portal's own prefix |

## 5. Timing (AC-65, OPS-1, D3)

Stack: this Mac, Docker, `bench serve` (one process, not gunicorn), site `test_site`, made-up people with 9 Absent days each. Load average on the Mac 10 to 16 while I measured. Tokens: a made-up HR user. Times are `curl` totals.

| Press | Time |
|---|---|
| 1, person with a live session, first request after the server started | 4.54 s |
| 2, person with no session | 1.50 s |
| 3, live session | 4.66 s |
| 4, live session | 2.75 s |
| 5, live session | 3.46 s |
| Next tile load after a press | 0.77 s, 0.43 s, 0.09 s |
| Next Home dashboard load | 0.34 s, 0.18 s |

In-process presses (no sign-out), with `frappe.db.sql` counted: 2.82 s and 992 statements (first), then 3.21 s / 1,360, 3.68 s / 1,359, 5.20 s / 1,359.

**What is mine and what is not (proven by timing the call with the save skipped):** my checks and the note take **31 statements and 0.06 s** once warm. The other roughly 1,000 to 1,300 statements and almost all the time are the stock Employee save: two User saves, ERPNext's `update_user_status`, the sign-out and the 11 `on_update` hooks (the profile put 2.7 s of 4.5 s inside `update_user_status`). I cannot make that faster without touching ERPNext (not allowed) or skipping `save()` (which would skip the Left hooks, the one thing 00 section 9 says never to do).

**Verdict: AC-65 is not shown.** The live-session case is over 2.5 s on every measurement but one. The Home load after a press is well under 2.5 s. Because the machine was loaded, I cannot say what dev would give. The honest options for her: (a) measure the same four presses on the dev server after release and decide then (the slice is still local only); (b) accept a looser limit for a person with a live session; (c) hold the slice. I recommend (a).

Statements for the tile call as HR: 214 (two people on the list). It is the same for 2 and for 6 people (the budget test).

## 6. The seven non-functional dimensions, against the code I wrote

| Dimension | Before | After | Verdict, one line |
|---|---|---|---|
| Performance | Tile: 14 statements for a manager, the same plus a few for HR | Manager tile: +1 query (open reports). HR tile: +3 (confirmer) +2 (reporter and names). Flat in headcount (test). The press: 31 statements of mine, the rest stock | **neutral** for the tile; the press is **degrades vs the 2.5 s limit** (not mine, section 5) |
| Security | No way to set Left from the tile | One POST call, HR confirmers only, scope as a database condition, no `ignore_permissions`, read-back, nameless refusals, raiser cannot confirm, 12 break-tests | **improves** (guarded) / new write path, the reason for tier 1 |
| Reliability | n/a | Note first, normal save second; failure never says "Nothing was changed" unless true; D1 catch; D2 accepted with a log line | **neutral**; the D2 case (login stays on after a late hook failure) is still possible, accepted by her |
| Scalability | Bulk reads | No loop over people in the press; reporter read is two queries per page; page is 3 or 25 rows | **neutral** |
| Maintainability | 194 tile | One new call in an existing file (so the registry's whole-file checks cover it); 6 test files and 1 DOM file; pinned lists moved by the AST scan; the 089 form is shared by two entry points (`LV.home`) | **neutral** (one added coupling: `LV.home`) |
| Data integrity | n/a | Status and date read back; note and Left in one transaction except when Frappe commits mid-save (SEC-6 order covers it); Desk can still set Left with no note (accepted by her) | **improves** for this door; **unchanged** for Desk |
| Compliance / privacy | Tile names people to their manager and HR | A manager's row carries `reported: true` only; the reporter name goes only to confirmers; refusals name nobody out of scope; logs hold ids; the note holds the tick, the date, the user and time; no new email or bell | **improves**; the claim "notices were sent" is recorded, not checked (N6, hers) |

## 7. NFR notes

- **Queries:** section 5. No index added.
- **Permission enforcement points:** `_who` (HR scope), `_is_confirmer`, the scope lookup, `frappe.has_permission("Employee","write")`, the document's own `save()`. The one bypass is inside Frappe's `add_comment`.
- **Sensitive fields:** names on the tile (194's rules). The reason is never asked or stored. The note holds the date and the tick words.
- **Background jobs:** none added. Frappe's own User save queues `create_contact` once or twice per press (00 section 3).
- **Fallbacks:** the tile and the manager's report work without the new call. A failed press leaves the sheet open with the reason.

## 8. What else moved while I worked

- The rebase onto `origin/dev` at the start brought **two ALV-766 commits**: `0e94eca4` (the joiner hand-over gets its own three document types: `employee_document_retention.py`, two comment lines in `hooks.py`, `joiner_joined.py`, `joiner_public.py`, a joiner JS file, three joiner tests, one docs file, the Employee Document Type JSON) and `5a37b189` (one line of `test_joiner_078.py`). **None touch a file this slice touches.** I did not run the joiner tests.
- At the end `origin/dev` had moved again (ALV-752 payroll commits, up to `e6b5af8e`; the only shared file with this slice's area is `hooks.py`, which I did not touch). I rebased onto it (head e6b5af8e). After the rebase I re-ran the registry test (9), the footprint test (4) and the three DOM files (71, 70, 39): all green. I did not re-run the whole python list after the rebase.
- The work board row is in `.claude/work-in-progress.md` (git-ignored, main checkout).
- The coordinator asked me to keep off `ui194.localhost`: I did not touch it. All data work was on `test_site`, with made-up people tagged `T197`; I deleted them (0 employees and 0 users left with that tag). One thing stays on `test_site`: the Company's "Absence Follow-up" tick is on (the tests set it) and the Company field's help text was updated by running `after_migrate`.

## 9. Stack

I stopped `a194-bench`, started `a197-bench` (same image `dev-52f54cf`, network `a194net`, volume `a194-sites`, mounts of this worktree's `alvoraa_portal`, `alvoraa_goals`, `hrms`, port 8197). I did not start a database. I never touched `dtc194.localhost` or any other container. At the end: `a197-bench` stopped and removed, `a194-bench` started again (see the hand-back for the final state).

## 9b. Neighbours I ran, with the result

One module at a time, on `test_site`: registry 9 OK; call paths 7 OK; inbox 042 32 OK; 194 access 14, own line and budget 7, rules 19, setting 6, all OK; 089 47 OK and 089 QA 10 OK; 197: call 19, note 5, access 4, report 3, footprint 4, budget 1, all OK (36). DOM: the whole run_dom_tests.js ran 77 files, 0 failed, 0 not run (before the rebase). Static checks: 12 of 13 exit 0 on the Mac; `check_scope_traps.py` needs Python 3.12 or later and the Mac has 3.9, so I ran it in the bench (Python 3.14): OK.

**Not mine, but red: `test_approvals_099` has 2 failures** (`test_five_balances_cost_the_same_with_more_waiting` 66 > 65, `test_old_callers_are_still_inside_the_old_budget` 31 > 30). I put the four source files back to origin/dev as it was at the start (5a37b189) and ran it again: the same two fail, with the same numbers. So they are red on this `test_site` without my change. Why is **not checked**.

## 10. Known gaps

| Gap | Label |
|---|---|
| AC-65 not met on this bench | **dangerous debt**: her call, she must decide before dev |
| No live phone heights, 200% text, screen reader | temporary debt (browser pass before dev) |
| AC-47 two real connections; AC-51 real mid-save commit | acceptable simplification (proxy tests), plus the lock is in the code |
| D2 log row flush not seen | temporary debt (look at it on dev, OPS-10) |
| Only a short re-run after the last rebase | temporary debt (re-run every group before any push) |
| Empty-site run | temporary debt (CI part 1 will run it) |
| AC-60 no new REST case | acceptable simplification |
| A person whose last Desk save sets Left with no note | accepted by her (Q3) |

## 11. Review fix round (22 Dec 2026, on 99433842, base origin/dev e6b5af8e, not moved)

Local only. Reporter full name not changed (needs her yes). The 2.5 s limit not touched (re-time on dev after release).

| Review item | Change | Test (broken first, then restored) |
|---|---|---|
| Finding 2 (M-a) | Success sheet heading reads "{name} is marked as left" once `m.done` is set (`portal.js` `awMarkPaint`) | `portal_absent_197_test.js`: "the heading no longer asks the question it has answered" (red with the line reverted) |
| Finding 4 (M-c) | Approved leave after the date has its own refusal: "{first} has leave approved for a day after {day}, so {first} is not absent without leave for those days. Cancel that leave first, or check the last day {first} worked. Nothing was changed." The rule is unchanged. `_worked_after` returns `"leave"` for Approved and keeps `"request"` for Open leave and fix requests. No wording existed in 02 (AC-40 only has the "waiting" sentence) | `test_approved_leave_after_date_has_its_own_words` |
| Duplicate helper | `_first` deleted from `absent_without_leave.py`; it uses `leaver_report._first_word` (already imported from there) | none (a deletion; the existing refusal tests read the name) |
| P4 still-reporting | `except InactiveEmployeeStatusError` only sets a flag; `still_report()` runs after the `try`, so Python no longer chains ERPNext's HTML (names) into our error. If the count and ERPNext ever disagree, a name-free sentence is thrown instead of the original | `test_erpnext_html_with_names_never_reaches_the_response` (red before: the traceback held ERPNext's list and "R3") |
| P4 log | The error-log row is written only when the save failed, the employee is Left and the login is still enabled. Title now "absent_without_leave: Left but login still on". Id and company only | `test_failed_save_before_anything_is_written_logs_nothing` (red when always logging), `test_left_but_login_still_on_is_logged_once_without_a_name` |
| Security M2 | A PermissionError raised inside `doc.save()` (a later hook) is re-raised as ValidationError, so the sheet adds "It may already have been saved" (the sheet only skips that sentence for PermissionError). No JS change. The hook's own sentence still shows | `test_late_permission_error_is_not_one_of_our_refusals` (red when the conversion is off) |

Subtract pass: nothing else removed. D2 gap "log row flush not seen" is still open (looked at on dev).

Runs (own stack `a197-bench`, `test_site`, one module at a time; DOM on the Mac): registry 034 9 OK (the first try failed 9 to 10 `get_all` reads, so the two leave reads were merged into one, ordered so an open leave wins; the pin is unchanged); 197 call 25 OK, note 5 OK, access 4, report 3, footprint 4, budget 1 OK; 194 access 14, own line and budget 7, rules 19, setting 6 OK; 089 47 and 089 QA 10 OK; `run_dom_tests.js` "77 run, 0 not run, 0 failed" (the 197 file: 72 checks). The note test `test_nothing_personal_in_logs` was changed: its crash now writes Left first, because a crash that saved nothing is no longer logged.

## 12. Fix round 3 (23 Dec 2026, on 63f95816, code commits 28e2c4b8 and 85ba75cc; origin/dev not rebased)

Local only. origin/dev moved from e6b5af8e to 76290e84 (slice 199, ALV-754: `performance_api.py`, `portal.js` +45 lines, `run_dom_tests.js` count). Not rebased. A rebase will touch `portal.js` and the DOM count in `run_dom_tests.js`.

| Item | Change | Test (red first, then restored) |
|---|---|---|
| P1 form behind See all | `panels.css`: `#lv-host .pfx-scrim{z-index:1310}`. Only the leaver-form host moves (above `.hm-ov` 1300, below the document viewer 1400). Other `.pfx` sheets (`acPfHost`, bulk confirm) keep 1170. `lvKeys` now stops an Escape from reaching the See all sheet's own Escape handler, so Escape closes only the form | DOM: z-index pin (red at 1170), Escape closes only the form (red without `stopPropagation`) |
| P2 dark contrast | `.pfx-sheet` and `.pfx-sheet h2` take `color:var(--text)` (089 shares both); the date box joins the time/textarea rule; `color-scheme:dark` for the native date picker; `.btn.aw-btn` and the form's Cancel use `--surface`, `--text`, `--border2` | DOM: title and sheet colour pins (red when removed). Measured in Chrome |
| P3 as drawn | Tile buttons bordered, 34 px on a laptop and 44 px under 769 px; form buttons (`.aw-form`) compact and right-aligned; success body is "check Done" label, then the day line, then a second paragraph. `aw-form` is a class on 197's own sheet, so 089's Left? sheet keeps its two equal buttons | DOM: success text order, no repeated sentence, `aw-form` class, CSS pins (all red when reverted) |
| P4 focus | `awSheetDraw` moves focus to the sheet's Close when the redraw removed the focused button; after Done, focus goes to Close if See all is open | DOM: "focus is inside the sheet" (red without the fix) |
| R1 log line | Written whenever the person reads Left after a failed save and has a login. No `User.enabled` read. Title "absent_without_leave: Mark left did not finish", message carries "If the person is Left but can still sign in, open the employee in Desk and save it again." Id and company only. A person with no login is not logged (nothing to leave on) | `test_the_line_is_written_even_when_the_login_already_reads_off` (red 0 != 1 with the old read put back) |
| R2 | AC-40 in `02-functional-spec.md` has its own approved-leave sentence | none (docs) |

Subtract pass: removed the `User.enabled` read and the old title. Nothing else.
