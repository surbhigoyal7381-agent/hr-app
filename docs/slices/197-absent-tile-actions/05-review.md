---
slice: 197-absent-tile-actions
ticket: ALV-756
artifact: 05-review
author: hrms-technofunctional-reviewer
date: 2026-12-22
risk tier: 1
read at: worktree /Users/mac/hr-app/.claude/worktrees/197-absent-tile-actions, branch slice/197-absent-tile-actions, HEAD 599e7857. Base origin/dev e6b5af8e (fetched during this review; dev has not moved). Diff `git diff e6b5af8e..HEAD`, 24 commits, all by this slice, no merge commits. Frappe source read (read only) in container a194-bench.
---

# 05 · Senior architect review: "Left?" and "Mark left" on the absent tile

## 1. Verdict: SHIP WITH FIXES

**The server code is correct and safe. Two small things should be done before the push to dev.** No P0 or P1 found. One P2 (the browser checks the test report itself says must happen before dev) and five P3. The press-time limit (D3) stays open by her decision and does not hold this verdict. `SHIP WITH FIXES` means ready to present after the fixes. It is not permission to push.

**What I could not run, said first:**
- **Not run by me:** the Python tests. The tester reports 254 passed on an empty site. I did not start a bench. That figure is **theirs, not mine**.
- **Run by me:** the three DOM test files. 197 file: **71 passed, 0 failed**. 089 file: **39 passed**. 194 file: **70 passed**. These match the engineer's numbers.
- **Break test run by me:** in a scratch copy I made a lost answer say "Nothing was changed." The 197 DOM test went red, **4 failed** with the right messages. The scratch copy is deleted.
- **Counted by me:** `absent_without_leave.py` has 9 `frappe.get_all(`, 3 `frappe.db.sql(`, 1 `frappe.db.count(` and 0 `ignore_permissions`. This matches the registry pin.
- **Not checked:** anything on dev or a real phone. I could not open the prototype artifact (slug 9rez2MevPqcP9zqq6ZzrUv): I have no artifacts tool. I read the repo copy `prototype-v1/index.html` instead.

## 2. Blockers (P0, P1)

None.

## 3. Majors

### M1 · P2 · The checks the test report says must happen before dev have not been done
- **State:** `04-test-report.md` section 8 lists these as "Once, before dev": the See all sheet with the new buttons, the success sheet, dark theme, 200% text, and a screen-reader pass on both sheets. Section 6 says the browser went away before they were done. AC-7 (tile height at 1440 px) is also open.
- **What happens:** the success sheet, the last screen HR sees after ending someone's employment record, has never been looked at on a real screen. M-a below is a defect on that exact screen, found by reading the code. A short look would have found it.
- **Why it matters:** rung 3 of the priority list, "looks broken on first use", on the HR path of a tier 1 slice.
- **Smallest fix:** one browser pass on the local stack for the five items and the 1440 height, written into 04. Or she accepts the gap in writing.

## 4. Minors

### M-a · P3 · The success sheet still asks the question it has just answered
- `portal.js:13152`. The heading is always `Mark {name} as left?`, even when `m.done` is set. The prototype changes the heading to "{name} is marked as left" (`prototype-v1/index.html`, `sheetMark`, the `s.done` branch).
- **Scenario:** HR presses Mark left and it works → the sheet says "**Mark Anil Kumar as left?**" at the top, then "Anil Kumar is marked as left." below it → a screen reader reads the dialog's name (`aria-labelledby="awm-t"`) as a question after the action is done. It also differs from the approved prototype.
- **Fix:** one line. When `m.done` is set, the heading reads "{0} is marked as left". AC-26 fixes the body text only, so no spec change.

### M-b · P3 · Reporter's full name where the prototype says "Ritu": needs her yes
- `portal.js` `awRowHtml` (the `l3` line) and `awMarkPaint` use `r.reported_by`, the full name from `leaver_report.py:249`.
- **My judgement:** the full name is better. Two people named Ritu on one team is a real risk, and the spec says the key holds the full name. But it changes the approved screen, and a longer line can wrap on a phone. Her rule is build it as drawn, and any change needs her yes. **Recommend: ask her, and keep the full name.**

### M-c · P3 · An approved leave is refused with "Answer it first", but there is nothing to answer
- `absent_without_leave.py:591`, with the filter in `_worked_after` (Leave Application `status in (Open, Approved)`).
- **Scenario:** Anil's last day worked was 9 Dec. He has an approved leave for 24 to 26 Dec. HR presses Mark left with 9 Dec → "Anil has a leave or attendance request **waiting** for a day after 9 Dec. **Answer it first**…" → HR looks for something to approve and finds nothing, because it is already approved. The right action is to cancel the leave.
- Counting Approved leave is the spec's own choice (AC-40, assumption A4), so the rule is right. Only the words are wrong. **Owner:** `hrms-business-analyst`. Suggested words for the approved case: "…has a leave or attendance request for a day after 9 Dec. Cancel or answer it first…".

### M-d · P3 · AC-7 tile heights: the prototype figures cannot be compared
- The tester measured 505 and 517 px. The prototype's 580 and 643 px used nine sample people, and the test seed had five. 1440 was not measured. **My judgement:** not a defect, but AC-7 is **partial**. Fold it into M1's browser pass: measure once with the prototype's row mix, or record that she accepts "no sideways scroll, 44 px buttons" as enough.

### M-e · P3 · After the 10-second give-up, the list behind the sheet is stale
- Agree with tester finding 1 (`portal.js:13195-13198`). The person may already be Left while still listed. Pressing again gives the clean "already marked as left". This follows the spec (AC-25, AC-28). Keep it, and look again only if slow presses turn out to be common on dev.

### Nits (P4, backlog)
- **D1's catch can still leak the names into the raw response, and in practice it should never run.** `absent_without_leave.py:614-618` calls `still_report()`, which raises our PermissionError *inside* the `except InactiveEmployeeStatusError` block. Python chains the two errors, so the full traceback includes ERPNext's HTML list of names. `report_error` sends that traceback to the browser in the JSON `exc` field (frappe `utils/response.py:43-53`) when `allow_error_traceback` is on and the caller is a System User. The setting is **on by default** (`system_settings.json:281`). It never shows on screen. Also, the race it guards should not happen: our count and ERPNext's check read the same database snapshot in one transaction (**inferred**: MariaDB's default isolation; Frappe sets none, `database/mariadb/database.py`). Keep the catch, because it costs 4 lines and guards against ERPNext changing its filter in an upgrade. Fix: set a flag in the `except`, then call `still_report()` after the `try`.
- The D2 log line (`:623`) is written for **every** failed save, including clean ERPNext validation refusals that rolled back fully. Its text says "*If* the person is Left…", so it is honest. But OPS-10 and OPS-11 must be read through the count, not the number of log rows.
- `_first` (`absent_without_leave.py:492`) and `_first_word` (`leaver_report.py:62`) were added in the same slice with the same one-line body. Delete one and import the other.
- The manager form: a date that is both more than 31 days back and before joining gets "Ask HR to mark X as left" (`leaver_report.py:149-155`). HR cannot use that date either. This is rare.
- The prototype marks the date box red on an error (`class="bad"`). The built sheets do not. The error sentence and focus move are there, so it is a looks-only gap.
- `01-product-brief.md` front matter says `slice: 194-absent-without-leave-tile`, `artifact: 01d-mark-left-addendum`. It is this slice's brief, carried over.
- Tester finding 2 (the email shows as the name when a user has no full name) is agreed as P4.

## 5. The four prototype differences the tester listed, judged

| # | Difference | Judgement |
|---|---|---|
| 1 | Reporter's full name, not "Ritu" | Better, but needs her yes (M-b). P3 |
| 2 | Manager form before a date says "You are reporting: X." with no date | Follows from **her own** design decision D3 (empty date). The prototype was drawn before D3, with today's date filled in. The new sentence is the only honest one. **Accept.** Tell her in one line. P4 |
| 3 | Sheets use the 089 dialog class | **Not a difference.** The prototype says it drew its sheets from the same `pfx-*` 089 classes (`prototype-v1/index.html:75`). The real difference on the sheets is the success heading (M-a), which the tester could not see |
| 4 | Tile heights not comparable | Partial AC-7 (M-d) |

## 6. Correctness, walked through the code

**`mark_left_from_absent_list` (`absent_without_leave.py:518-634`). Proven by reading:**
- **POST only, and only HR who confirm leavers.** `_who()` must return `"hr"` and `_is_confirmer()` is read on every call (AC-62, break-tested by the tester).
- **The tick is parsed strictly.** Only `1` or `true` passes.
- **The scope lookup uses `_who`'s conditions as a database filter, with no status filter.** Those conditions are User Permission scope + not the caller + company in the companies switched on (`:100`). So a made-up id, another company, another branch and a switched-off company all get one identical sentence.
- **The empty-date sentence comes after the scope check, on purpose.** It names the person, so it must not reach someone out of scope.
- **The order of checks is right.** Lock (`for_update=True`) → already Left → own report → future date / before joining → still on the list (`None` refuses) → punch, worked day or waiting request after the date → people still reporting → `has_permission(write)` → note → `doc.save()` → read the status and date back.
- **No hidden error, no commit of our own, no `db.set_value`, no `ignore_permissions`.**
- **The punch SQL is right.** It uses the shift day (`date(coalesce(shift_start, time)) > last_day`), so a night-shift punch after midnight on the last day does not block. That is the correct rule, and raw SQL is fair here because the ORM cannot write `date(coalesce())`.
- **There is no 31-day limit for HR**, which is correct (01c SEC-5). The worked-day check limits it naturally: an old date is refused if any day after it was worked.

**`leaver_report.py`. Proven by reading:**
- An empty date is now refused on the server (D4). `getdate("")` would have answered today.
- The 31-day and before-joining refusals are now separate sentences. The 089 test still finds "31 days ago".
- `open_reports_about` takes only the ids of the rows being returned, uses two queries for any page size, and goes on the indexed `alv_leaver_employee` field.
- `open_reports_by` and `open_report_about` are unchanged, so their two callers in `hr_api.py` are untouched.

**`portal.js`. Proven by reading, and by the DOM runs:**
- No button sits inside a button. The name control keeps `data-hm="aw-open"`, so slice 194's clicks still work (194 DOM file: 70 passed).
- Server sentences are drawn as text (`esc`).
- The browser's own "Nothing was changed" appears only for our own `PermissionError` refusals. Any other failure gets "It may already have been saved". Break-tested by me.
- `LV.home` is reset in `lvHeader`, so the Scorecard entry still writes into `#sc-body` (089 DOM file: 39 passed).
- Removing `min` and the empty start date apply to both entry points, as AC-10 says.

**`panels.css`.** The new rules are scoped to `.aw-*`, use tokens only, and leave `.hm-row` unchanged.

**Cross-company and persona check:**
- **Manager:** gets `reported: true` only, and only for their own reports.
- **HR who are not confirmers:** get no button and no reporter keys.
- **CXO / System Manager:** get no tile (`_who` refuses them).
- **The employee:** nothing new on screen.
- **Count of people still reporting:** a number only, which can include other companies. Accepted in 01c.

**Regressions to 089 and 194.** None found. Both DOM files pass (run by me). The 089 Python (47 + 10) and 194 Python (14 / 7 / 19 / 6) passed in the tester's run (theirs, not mine). The tile now adds one call to `_add_actions` after `_page`. On a failure there (for example `eligible_confirmers` raising), the whole tile shows its error card. That fails closed and never reads as "No one" (**inferred**).

**Every caller checked.** `send_leaver_report` has 1 production caller (`portal.js`). `awRowHtml` has 3 call sites; the sheet passes `inSheet` and the tile does not. `lvOpen` is now reached from 2 places. I grepped these myself in this worktree.

## 7. AC verification (grouped; full per-AC trace is in 04 section 4, which I checked against the code)

| AC | Status | Evidence |
|---|---|---|
| 1-3, 5, 8-10, 15, 19-25, 27-29 | met | DOM 71 checks (run by me); code read |
| 4, 16, 17, 20 | met | `test_absent_197_access` (tester's run); `_add_actions` read |
| 6 | met | covered by AC-30 |
| 7 | **partial** | 1440 not measured; heights not comparable (M-d) |
| 11-14 | met | `leaver_report.py:143-158` read; 089 tests (tester's run) |
| 18 | met | `test_absent_197_budget`: compares 2 vs 6 people. On Home that is 2 vs 3 rows, which still shows any per-row query |
| 26 | met for the body text; **heading differs from the prototype** | M-a |
| 30-41, 43, 45, 46, 54, 55, 59, 62, 63 | met | `test_absent_197_call` (tester's run); code read |
| 34 | met | `test_lone_hr_marks_directly`, break-tested by the tester |
| 42 | met | DOM check; the catch-all path |
| 44, 47 | met, by a script only | tester's two-connection race; not a repo test |
| 48-50, 52, 53, 56 | met | `test_absent_197_note`, `test_absent_197_footprint` (read by me) |
| 51 | **partial (proxy)** | at `update_user_status` the note and Left are already written. A real hook failure after the mid-save commit was not forced |
| 57, 58, 60, 61, 64, 66 | met | existing 089 / ALV-266 tests; footprint test read |
| 65 | **open, by her decision** | re-time on dev; above 2.5 s it does not go to main |
| 67, 68 | after release / done | 00 section 3 |

## 8. NFRs and the seven dimensions

| Budget | Measured or reasoned | Result |
|---|---|---|
| Press ≤ 2.5 s (D3) | engineer: 2.75-4.66 s with a live session, 1.50 s without, Mac load 10-16 | **open**, re-timed on dev (her decision) |
| Next Home load ≤ 2.5 s | engineer: 0.09-0.77 s | pass (theirs) |
| Tile reads stay the same as headcount grows | budget test, same count for 2 and 6 people | pass (theirs; test read by me and it can fail) |
| Tile p95 within 500 ms at 600 people (194 AC-56) | not re-measured. The slice adds a fixed +5 reads for HR who confirm and +1 for a manager | **inferred pass, not measured** |

**Can our own code be trimmed for the press time? No, not usefully.** The engineer timed our part with the save skipped: 31 statements and 0.06 s (**theirs, not re-run by me**). About 1,000 to 1,300 statements and almost all the time are ERPNext's stock Employee save: two User saves, `update_user_status` and the sign-out. The profile put 2.7 s of 4.5 s in `update_user_status`. Skipping `save()` would skip the Left hooks, which is not allowed. Nothing in the diff is worth cutting for speed.

| Dimension | Impact analysis said | What I found in the code | Agree? |
|---|---|---|---|
| Performance | tile neutral; press slower | Tile: a fixed number of extra reads, no N+1. Press: ours is small, the stock save is slow | yes |
| Security | new write path, controlled | POST, confirmer gate, scope as a database condition, raiser block, no bypass, read-back. One nit: D1's chained traceback | yes |
| Reliability | slight degrade (mid-save commit, D2) | Order is correct; D2 log line is deferred and survives the rollback. The log also fires on clean refusals (nit) | yes |
| Scalability | neutral | One person per press; page ≤ 25 ids; indexed field | yes |
| Maintainability | neutral, one coupling (`LV.home`) | As said. Two duplicate first-name helpers (nit) | yes |
| Data integrity | improves for this door | Note and Left are saved together; read-back; lock. Desk still has no tick (her Q3) | yes |
| Compliance / privacy | improves; reporter shown to confirmers | As said. No name in any log line I read | yes |

No dimension marked `neutral` in 00 is worse in the code.

## 9. Compliance (SEC, PRIV, OPS)

| Item | Mechanism | Test | Status |
|---|---|---|---|
| SEC-1 | `_who()=="hr"` and `_is_confirmer()` on every call | `test_who_may_not`, `test_confirm_role_is_read_each_time` | discharged |
| SEC-2 | `_who` conditions as a database filter | `test_scope_matrix`, `test_box_off_refused` | discharged |
| SEC-3 | `_who` excludes the caller; `open_reports_by([employee])` | `test_nobody_marks_themselves`, `test_raiser_cannot_confirm` | discharged |
| SEC-4 | `lists_for` for the one person; `None` refuses | `test_on_list_recheck_and_a_failed_list` | discharged |
| SEC-5 | strict tick, date rules, `_worked_after` | five tests | discharged (wording, M-c) |
| SEC-6 | note → save, no hidden error, no commit | `test_note_and_left_are_written_before_the_login_step`, footprint order test | **partial**: (c) as a real web request with a forced hook failure was not done (proxy) |
| SEC-7 | `for_update=True` | tester's two-connection script | discharged, by a script only |
| SEC-8 | `doc.save()` and read-back | `test_silent_revert_is_caught` (mocked read) | discharged; the real level-2 revert was not forced |
| PRIV-1 | exact note text, comment owner and time | `test_exact_text_and_who` | discharged |
| PRIV-2 | reporter keys only when `can_mark_left` | access tests | discharged |
| PRIV-3 | `refuse` logs ids only; count, not names | `test_nothing_personal_in_logs`, race test | discharged on screen and in logs; raw `exc` nit (section 4) |
| PRIV-4 | JS sentence rule | DOM checks, break-tested by me | discharged |
| OPS-1 | timing | measured, missed | **open**, her decision |
| OPS-3, 4, 7, 8, 13 | tests / pins | read | discharged |
| OPS-5, 10 | id + company only, `defer_insert` | `test_nothing_personal_in_logs` | discharged in code; the row reaching the Error Log list is **not checked** (dev) |
| OPS-9, 11, 12, 16 | release steps | — | after release |

## 10. What to delete

- One of `_first` / `_first_word` (they are the same).
- Nothing else. I checked each new piece by asking what breaks if it is deleted:
  - `has_permission` pre-check: without it, HR gets a bad sentence after the note is written.
  - Read-back: without it, Frappe's silent revert goes unseen.
  - Count check: without it, ERPNext shows names in HTML.
  - D1 catch: her decision, and a guard against an ERPNext upgrade.
  - `AW.after`: without it, focus is lost after the reload.
  - `open_reports_about`: `open_reports_by` is limited to the caller's own reports.
- No new DocType, field, setting, hook, job or dependency. The diff stays on rung 4, as approved. I found no scope beyond the spec. The `ux-learnings.md` lines are the designer's normal write-back.

## 11. What was done well

- **Writing the note before the save, and explaining why in a comment.** The mid-save commit was found by reading Frappe source (00 section 3), not by guessing. A test fails if the order is reversed (break-tested by the engineer).
- **Putting the empty-date sentence after the scope check** so it never names someone out of scope. This was a deliberate change from the spec, and the engineer wrote down why.
- **Using `_who`'s conditions as a database filter with no status filter**, so a second press reaches "already marked as left" instead of a misleading "not yours".
- **Fixing the server, not only the screen, when `getdate("")` turned out to answer today.**
- **The tester's lock break test** showed what the lock really buys: a clean sentence, not data safety. That is the kind of evidence that stops future over-engineering.

## 12. Confidence

- **Proven (read or run by me):** every changed source file in full for the new functions and their callers; the three DOM runs; one JS break test; the read counts in the file; the Frappe facts (`log_error` keyword `defer_insert`, `report_error`, the `allow_error_traceback` default).
- **Theirs, not re-run:** 254 Python tests; all timings; the 15 engineer break tests; the tester's race script.
- **Inferred:** D1's race cannot happen in one MariaDB snapshot; a failure in `_add_actions` shows the error card.
- **Not checked:** dev, a real phone, the artifact-hosted prototype, a screen reader, the Error Log flush, customer tenants' `track_changes` and `allow_error_traceback` settings.

### Questions

- **Must know:** none.
- **Should know (her):** keep the reporter's full name (M-b)? Accept the M1 gaps in writing, or do the browser pass?
- **Nice to know (BA):** the words for an approved leave (M-c).

## 13. Subtract pass on this review

I removed three draft findings after checking them:
1. A role mismatch between `window._roles.is_hr` and the server's `"hr"`. `permitted_companies` falls back to the HR person's own company, so the two agree.
2. A worry that the Comment insert would cause a timestamp clash on save. The happy-path tests pass the save, so it does not.
3. A worry about a missing upper limit on the punch query. No punch can be in the future.

I also folded the tester's lock note into section 11 rather than repeating it as a finding.

---

# Re-review of the fix round (22 Dec 2026)

**Read at:** worktree `/Users/mac/hr-app/.claude/worktrees/197-absent-tile-actions`, branch `slice/197-absent-tile-actions`, HEAD `d8cce3c2`. Diff `99433842..d8cce3c2`: `684d4f82`, `8f160f19` (code and tests), `d8cce3c2` (only `00-impact-analysis.md`). All by this slice, no merge commits. `origin/dev` fetched: still `e6b5af8e`, already in the branch. Frappe and ERPNext source read (read only) in container `a197-bench`, which mounts this worktree.

## Verdict: SHIP WITH FIXES

**Five of the six fixes are right. One makes things worse: the new rule for the error-log line skips the one case the line exists for (R1).** It is a one-line fix. The browser pass (finding M1) is still open: the tester is running it now, and I did not wait for it.

**What I ran myself:**
- **Python:** `test_absent_197_call` **25 tests OK**, `test_absent_197_note` **5 tests OK** (`a197-bench`, `test_site`, one module at a time). These match the engineer's numbers. The other modules in their list I did **not** re-run.
- **DOM:** `portal_absent_197_test.js` **72 passed, 0 failed**.
- **Break test:** in a scratch copy I put the old heading back. The DOM file went red: **71 passed, 1 failed**, "the heading no longer asks the question it has answered: got "Mark Anil Kumar as left?"". The scratch copy is deleted.

## R1 · Major · P2 · The "Left but login still on" log line is not written in the real D2 case

`absent_without_leave.py`, the `except Exception` branch after `doc.save()`. The line is written only when the Employee reads `Left` **and** `User.enabled` reads 1, both read **before** Frappe rolls the request back.

**Traced through the source (proven by reading; not run, because it needs a live session):**
1. ERPNext `Employee.on_update` calls `update_user_status()` (`erpnext/setup/doctype/employee/employee.py:172-178`). That sets `user.enabled = 0` and saves the User (`:300-309`).
2. `User.validate` → `check_enable_disable` → `login_manager.logout` (`frappe/core/doctype/user/user.py:379-380`) → `delete_session` → **`frappe.db.commit(chain=True)`** (`frappe/sessions.py:98`). The Employee row (Left) and our note are now saved for good.
3. The User row's `enabled = 0` is written **after** that, in the new transaction. Our own `doc_events` hooks run after it too (`frappe/model/document.py:1633-1647`).
4. One of our hooks raises. Our `except` reads Employee status → **Left**. It reads `User.enabled` → **0**, because the same connection sees its own unsaved write.
5. So no log line. Then Frappe rolls back, and `enabled` goes back to 1.

**Result:** the person is Left, can still sign in, and nothing is logged. That is exactly decision D2, the risk she accepted on the condition that it gets this log line (01c, 06 "Her decisions" D2, OPS-10). Before this round the line was written on every failed save. That was noisy, but it did catch this case.

**Why the tests are green:** `test_left_but_login_still_on_is_logged_once_without_a_name` swaps out the whole controller `on_update`, so `update_user_status` never runs and the login is never switched off in the transaction. The test runs with no live session, so there is no mid-save commit. **The fixture cannot produce the D2 state.** Its result is real, but it is about a different case (a failure before the switch-off), and in a real request the rollback would undo that case completely.

**Smallest fix:** remove the `User.enabled` read. Keep the in-transaction `status == "Left"` check: it still drops the noise from refusals in `validate`, because nothing has been written at that point. Put the hedge back in the text, because the code cannot know whether the save will survive: for example the title "absent_without_leave: Mark left did not finish", and the message "...If the person is Left but can still sign in, open the employee in Desk and save it again." The result: a few rows for failures with no session that roll back fully, and none missed. The read-only count after each release (OPS-11) still backs this up. **Owner:** `hrms-fullstack-engineer`. **Priority rung:** 5 (reliability), protecting rung 1 (a Left person who can still sign in).

## Each item from the first review and from security M2

| Item | What changed | My check | Status |
|---|---|---|---|
| **M1** browser pass | Being run by the tester now | Not seen by me | **Open.** Not closed by this review |
| **M-a** success heading | `portal.js` `awMarkPaint`: "{0} is marked as left" once `m.done` is set | Matches `prototype-v1` `sheetMark` `s.done`. DOM check added; my break test turned it red for the right reason | **Closed** (proven) |
| **M-b** reporter full name | Her decision 22 Dec: keep the full name | Recorded in `00-impact-analysis.md` (`d8cce3c2`) | **Closed by her decision.** No longer a difference |
| **M-c** approved-leave words | New result `"leave"` from `_worked_after`, with its own sentence | See "The approved-leave sentence" below | **Closed.** AC-40 wording now behind the code (R2) |
| **M-d** tile heights | Folded into M1 | — | Open with M1 |
| **M-e** stale list after the give-up | Unchanged, by design | — | Kept, as agreed |
| Nit: duplicate helper | `_first` deleted; `_first_word` imported from `leaver_report` | `grep "_first("` in the file: 0 left. Same one-line body (`leaver_report.py:62-63`) | **Closed** (proven) |
| Nit: D1 chained traceback | `except InactiveEmployeeStatusError` only sets `moved_under`; `still_report()` runs after the `try` | Outside an `except`, Python adds no chained error. `test_erpnext_html_with_names_never_reaches_the_response` formats the whole traceback and finds no `R3` and no `<`. The engineer reports it red before the change | **Closed** (proven by reading and by my run) |
| Nit: D2 log noise | Log only when "Left + login on" | **Too narrow: R1** | **Re-opened as R1** |
| **Security M2** late PermissionError | Re-raised as `ValidationError(str(e)) from e`, so the sheet adds "It may already have been saved" | See below | **Closed** (proven by reading and by my run) |

## Is turning a PermissionError into a ValidationError safe?

**Yes. It changes only what HR is told, and only towards caution.** Checked:
- **Logs:** Frappe writes its own crash record only for status 500 or above, or in developer mode (`frappe/app.py`, `handle_exception`: `if http_status_code >= 500 or frappe.conf.developer_mode`). PermissionError (403) and ValidationError (417) are both below 500, so nothing is logged for either, before or after the change. Our security lines come from `_no()` → `refuse()`, which all run before the save and are untouched. **Proven (read).**
- **Our own refusals:** every one is raised before `doc.save()`, and the read-back refusal (SEC-8) is raised after the `try`. None goes through this branch, so they all stay PermissionError, with "Nothing was changed". The existing `assertRaises(frappe.PermissionError)` tests in `test_absent_197_call` (lines 55, 116, 257, 352, 369, 373) passed in my run. **Proven.**
- **What could be relabelled:** a PermissionError raised inside the save. (a) Frappe's own `check_permission("write", "save")` (`model/document.py:584`): our `has_permission` check one line earlier makes this reachable only if a role changes within milliseconds. (b) `employee_field_rights.refuse_own_locked_change` (a `validate` hook): this only fires for the caller's own record, which `_who` excludes (SEC-3). (c) A late hook. In (a) and (b) nothing was written, and HR would see the hook's own sentence plus "It may already have been saved". That is too cautious, but never falsely reassuring. **Inferred from reading.**
- **The hook's sentence still shows:** `frappe.throw` puts it in the message log before the error type changes. `from e` keeps the original in the chain, so the raw `exc` field carries the same text as before. Nothing new is exposed. **Proven (read).**
- **The test can fail:** `test_late_permission_error_is_not_one_of_our_refusals` checks both "is ValidationError" and "is not PermissionError". The engineer reports it red with the change taken out (their break test, not mine).

## The approved-leave sentence

- **Words:** "{first} has leave approved for a day after {day}, so {first} is not absent without leave for those days. Cancel that leave first, or check the last day {first} worked. Nothing was changed."
- **Tone:** it matches the other refusals. It is plain, says what to do next, and ends with "Nothing was changed". **Proven (read).**
- **Names:** only the person's first word, and only after the scope check. **Proven (read).**
- **Approved leave and an open request together:**
  - An approved leave plus an open leave still says "waiting". The single read is sorted `status desc`, and "Open" sorts after "Approved", so the open one comes back. The test checks exactly this and would fail if the sort were reversed. **Proven (read, and my run).**
  - An approved leave plus an open attendance fix request also says "waiting", because the fix-request read is in the same `or`. **Proven by reading. No test.**

## Did merging the two leave reads change anything else?

**No.** **Proven (read).**
- An open leave still returns `"request"`, as before.
- Only an approved leave with no open request now returns `"leave"` instead of `"request"`. That is the intended change.
- The filter is unchanged: `Open`/`Approved`, `docstatus < 2`, `to_date > last_day`.
- One extra read happens only when an approved leave is found, because the fix-request read no longer short-circuits. The registry pin is unchanged (034: 9 OK, the engineer's run, not mine).

## Does `test_nothing_personal_in_logs` still test what it should?

**Yes, for what it claims.** The crash now writes `Left` with `set_value` before it raises, so the narrowed log rule still fires. The test then checks that neither the title nor the message holds the name "Zorbaz", which is in the exception text. It still catches a name leaking into the log line. **Proven (read, and my run).** Like R1's test, it cannot show the real D2 state.

## Minors (P4, backlog)

- **R2 · spec behind the code.** AC-40 in `02-functional-spec.md` still says an approved leave gets the "waiting… Answer it first" sentence. The engineer noted it in 03 §11. **Owner:** `hrms-business-analyst`, to add the approved-leave sentence to AC-40.
- **R3 · fallback wording.** In the `moved_under` path, if our count and ERPNext disagree, the name-free fallback sentence has no "Nothing was changed". So the sheet adds "It may already have been saved", even though ERPNext refused in `validate` before writing anything. This is too cautious, not wrong, and in practice it should never run. **Acceptable simplification.** No fix needed.

## Over-engineering check

**Nothing added beyond the fixes.** No new field, setting, hook or dependency. The diff deletes one helper and adds one result value. Nothing to delete.

## Confidence

- **Proven:** the code diff, read in full. The Frappe and ERPNext paths listed above. My runs: 25 + 5 Python tests OK, 72 DOM checks passed, and the heading break test.
- **Theirs, not re-run:** the other Python modules (034, 194, 089, access, report, footprint, budget) and the engineer's break tests.
- **Inferred:** R1 needs a live session plus a failing hook after the commit. I traced it in the source but did not force it; the code cannot be run that way without a real web request.
- **Not checked:** the browser pass (M1, running now), dev, and a real phone.

## Subtract pass on this section

I removed a draft point that the extra fix-request read after an approved leave is a cost: the pin is unchanged and it happens only on a refusal. I also removed a repeat of the first review's AC table, because the fixes change no AC status except AC-26, whose heading is now met.

---

# Re-review of fix round 3 (23 Dec 2026)

**Read at:** worktree `/Users/mac/hr-app/.claude/worktrees/197-absent-tile-actions`, branch `slice/197-absent-tile-actions`, HEAD `da16e520`. Diff `63f95816..da16e520`: `28e2c4b8`, `85ba75cc` (code, tests, AC-40) and `da16e520` (03 notes only). All three by this slice, no merge commits. `origin/dev` fetched: **`76290e84`** (slice 199), not yet in the branch. ERPNext source read (read only) in container `a197-bench`, which mounts this worktree.

## Verdict: SHIP WITH FIXES

**R1 and R2 are closed, and the four screen defects from the test report are fixed in the code.** One small new difference from the prototype came in with the button change: the **Done** button on the success sheet is now small and on the right, but the prototype draws it full width (F1, P3). The branch also needs a rebase onto `origin/dev`, which will hit one conflict in `scripts/run_dom_tests.js` (section "Rebase"). The browser re-check is being run by the tester now. I did not wait for it, so **nothing in this section proves how the screens look**.

**What I ran myself:**
- **DOM:** `portal_absent_197_test.js` **84 passed, 0 failed**. The neighbours that share the changed code also pass: `portal_leaver_report_089_test.js` 39/0, `portal_visibility_100_test.js` 89/0, `portal_absent_194_test.js` 70/0 (run in a scratch copy of this worktree).
- **Break tests, in the scratch copy (deleted afterwards):**
  - `stopPropagation` taken out of `lvKeys` → **82 passed, 2 failed**: "Escape in the form closes the form only, not See all" and "focus returns to the button that opened it". Right reason.
  - `#lv-host .pfx-scrim{z-index:1310}` taken out → **83 passed, 1 failed**: "the leaver form's backdrop sits above the See all sheet". Right reason.
- **Python: not re-run by me.** The only site on `a197-bench` is `ci197.localhost`, it has `allow_tests` off, and the tester may be using it for the browser pass. I did not change its config. The engineer's numbers and their red-first run of the new test are **their claim, not mine**.

## R1 · the log line: closed. Her D2 condition is kept

**What the code does now** (`absent_without_leave.py`, the `except Exception` branch after `doc.save()`): the line is written when the Employee has a login (`doc.user_id`) **and** reads `Left` at the moment of the catch. The `User.enabled` read is gone. The title and message now say "if", as asked.

**Does keeping `user_id` break D2?** **No. Proven by reading ERPNext** (`erpnext/setup/doctype/employee/employee.py:175-178` and `:300-302`):
- ERPNext switches the login off only `if self.user_id`. With no login there is no User save, so there is no sign-out, no mid-save commit, and no login to come back on.
- D2 is "Left, but the login is back on". That needs a login. So "no login, no line" drops only rows that could never describe D2.

**Does the new test show the real case?** **Yes, at the point that matters.** `test_the_line_is_written_even_when_the_login_already_reads_off` switches the login off inside the same transaction and then fails. That is exactly what the `except` sees in the real D2 case. With the old `enabled` read put back, the login reads 0 and no line is written, so the test goes red (0 != 1). **Inferred by reading**; the red run is the engineer's. The mid-save commit itself is still not simulated, but this read does not depend on it.

**Still true:** a failure with no live session that rolls back fully also writes a row (the person is not Left afterwards). The message says "if", so the row is honest. OPS-11's count after each release stays the backstop. **Acceptable simplification.**

## R2 · AC-40 wording: closed

The AC-40 approved-leave sentence in `02-functional-spec.md` now matches the code word for word (`absent_without_leave.py`, the `later == "leave"` refusal). The test named in AC-40, `test_approved_leave_after_date_has_its_own_words`, exists (`test_absent_197_call.py:198`). **Proven (read).**

## The form above See all (`#lv-host .pfx-scrim{z-index:1310}`)

**Where `#lv-host` opens.** `lvHost` is called by two forms only (proven, grep):
1. 197's Mark left form (`awMarkPaint`).
2. 089's Left? form (`lvPaint`), opened from the tile and the See all sheet, and from the **scorecard page** icon (`sc-left-btn`).

**What sits above and below it now** (every `z-index` of 1100 or more in `ess/*.css` read):
- Still above it: the document viewer `.mpf-dv` 1400, and both toast stacks at 3000 (`.toast-wrap`, `.gp-toast-wrap`). So an error toast raised while the form is open is still seen.
- Now below it: `.hm-ov` 1300 (the point of the fix); `.tv-toast` 1300, the team tree's own message line; and the 1200 backdrops (`.gp-backdrop`, `.ocs-back`).
- Neither form opens a dialog, viewer or team-tree message on top of itself. I read both forms' code for `Modal`, `gpConfirm`, `mpf` and `showLoad`, and found none. **So I found no screen where the new level hides something. Inferred from reading. Not seen in a browser.**
- The other two `.pfx` sheets (held days "Send N days to HR?" through `#pfx-host`, and the bulk confirm `#bk-confirm`) are not inside `#lv-host`. They keep 1170. **Proven (read).**

## Escape now stops at the form (`lvKeys` `stopPropagation`)

**`lvKeys` has three callers** (proven, grep): 197's form, 089's form, and 089's "Managers can see" dialog (`lvSeeDialog`).

**Does it break 089's form when opened outside See all?** **No.** `stopPropagation` on the form keeps the key from reaching `document`. I read every `document` keydown listener (14). With only 089's form open, none of them has anything to do:
- the See all handler returns at once when `#hm-ov` is absent;
- the viewer handler has no viewer open;
- the others belong to other screens' own dialogs.

089's own Escape test (`portal_leaver_report_089_test.js` step 7: the sheet closes and focus goes back to the icon) passed in my run. **Proven (read, and my run).** "Managers can see" is opened from a page card, not from a dialog, and the confirm that can open over it (`visReview`) is added to the page separately, with its own Escape handler. So it is not affected either. **Proven (read).**

**The Tab trap with both open.** The See all handler also traps Tab. It acts only when focus is on its own first or last button. While the form has focus it does nothing, so the form's own trap wins. **Proven (read).**

## Shared `.pfx-sheet` and `.pfx-sheet h2` colour

`body` already uses `color:var(--text)` (`frame.css:13`), so the sheet colour only re-states it. The `h2` rule is the part that changes something: it overrides a heading colour from outside our CSS. No `h2` rule in `ess/*.css` sets one [ASSUMPTION: it comes from the framework stylesheet; I did not trace it]. The same `color:var(--text)` pattern is already used on `.gm-sheet h2` and `.nf-gh h2`.
- **Who else gets it:** the held-days send sheet and the bulk-fix confirm. In dark mode their title had the same 1.08:1 fault, so this fixes them too. In light mode the title moves to the body text colour, which is close to what it was. `color-scheme:dark` also gives their time boxes the dark native picker.
- **This is an improvement for both. Inferred from the CSS. Not seen in a browser.**

## Focus (`awSheetDraw`, `awMarkDone`)

- **`awSheetDraw`:** if the redraw removes the focused element, focus goes to the header Close (`#hm-sheet .hm-sh-h button`, which `hmOpenSheet` always draws). The header is outside the redrawn body, so focus there survives the next redraw. **Proven (read).** One cost: after "Show 25 more", focus jumps to Close at the top, not to the new rows. Acceptable.
- **`awMarkDone` with See all open:** focus goes to Close, then the list reloads. **Proven (read).**

## The new buttons compared with prototype-v1

| Part | prototype-v1 | Built now | Same? |
|---|---|---|---|
| Tile and See all row button | bordered 1.5 px `--border2`, `--surface`, 34 px, padding 0 16px (`index.html:46`) | same border and colours; 34 px on a laptop; 44 px at 768 px and under, where `frame.css:353` already sets 44 px for every `.btn` | Yes. 44 px on a phone is the portal-wide touch size, as before |
| Mark left form, Cancel + Mark left | right-aligned and compact, 48 px (`:88`, `:209`) | `.aw-form .pfx-acts` right-aligned, `flex:none`, 48 px | Yes |
| Success sheet, Done | **full width**: `pacts full`, `.pacts.full .btn{flex:1}` (`:89`, `:202`) | **compact and on the right**: `.aw-form .pfx-acts .btn{flex:none}` also catches this row | **No (F1)** |
| Success body | "✓ Done" label, the day line, then a second paragraph (`:202`) | the same, word for word | Yes |
| 089's Left? form | "drawn as built" (`:143`) | no `aw-form` class, so it keeps its two equal buttons | Yes |

## F1 · Minor · P3 · The success sheet's Done button lost its full width

**What happens:** HR presses Mark left and the save works. The success sheet draws `<div class="pfx-acts"><button class="btn btn-primary" id="awm-first">Done</button></div>` inside `.aw-form`. The new rule `.aw-form .pfx-acts .btn{flex:none;...}` (`panels.css:3963`) beats `.pfx-acts .btn{flex:1}` (`:3509`). So Done is now a small button on the right.

**Why it matters:** the prototype draws Done full width (`prototype-v1/index.html:89`, `:202`), and before this round the build matched it. It is a difference she has not agreed to (prototype parity rule). It is small, and the button still works.

**Smallest fix:** one rule, for example `.aw-form .pfx-acts .btn:only-child{flex:1}`. The CSS pin "Cancel and Mark left are two compact right-aligned buttons" would not catch this either way. **Owner:** `hrms-fullstack-engineer`. **Proven (read the CSS and the prototype); not seen in a browser.**

## Are the tests that read `panels.css` as text real tests?

**They are pins on the stylesheet's wording, not checks of the screen.** jsdom works out no layout, so this is the best a DOM file can do. Each one:
- **z-index pair:** a real pin of the relationship. It reads both numbers from the file and compares them, and it went red when I took the rule out. It cannot see a stacking problem from nesting, but both hosts are added straight to `body`, so there is none today.
- **sheet and title colour, date box:** these confirm the declarations exist. They cannot measure contrast.
- **compact buttons:** this confirms the two declarations exist. It cannot see which rows they hit, which is how F1 got through.

**Verdict:** worth keeping as cheap guards against a declaration being deleted. **They are not evidence that the screens look right.** That needs the tester's browser pass with measured contrast and button sizes, which is running now and **not checked by me**.

## Nit (P4)

- If focus falls to the page body while the form is open (for example, a click on plain text inside the form), Escape skips `lvKeys` and reaches the See all handler. See all then closes under the form, and the form stays open on the Home page. It still works, and Done or Cancel clean up. Low value; backlog. **Inferred from reading** (browser focus rules), not tried.

## Rebase onto `origin/dev` (`76290e84`, slice 199, ALV-754)

**What came in, by someone else:** one commit, `76290e84` "Slice 199 (ALV-754): HR sees only the companies they look after". It touches `performance_api.py`, `portal.js` (+45 lines, four places from line 26364 on), `templates/includes/ess/parts/growth.html`, two new tests (`test_company_checks_199.py`, `portal_company_checks_199_test.js`) and `scripts/run_dom_tests.js`.

**A dry-run merge (`git merge-tree`) says:**
- **`portal.js` merges by itself.** 199's changes sit far from 197's (13 000s and 17 800s).
- **`scripts/run_dom_tests.js` conflicts** on one line. Both sides raised `EXPECTED_BROWSER_TESTS` from 76 to 77. The right result is **78**, with both comments (199 and 197) at the front of the list. Both `RUN` entries (`portal_company_checks_199_test.js` and `portal_absent_197_test.js`) merge by themselves.

**After the rebase:** run the full `node scripts/run_dom_tests.js` (the count check must say 78), and the Python CI groups that hold `test_company_checks_199` and the 197 modules. 199 changes `performance_api.py`, which 197 does not touch. Read the incoming diff before building it (CLAUDE.md §1).

## Over-engineering check

**Nothing to delete.** One scoped `z-index` rule, one `stopPropagation`, three colour declarations, a few button rules, two focus lines, and one condition removed. There is no new setting, field, hook or file. The `aw-form` class is the smallest way to change 197's form without changing 089's.

## Confidence

- **Proven:** the diff, read in full; ERPNext's `user_id` guard; every `lvHost` and `lvKeys` caller; every `document` keydown listener; every `z-index` of 1100 or more in `ess/*.css`; my DOM runs, the two break tests, and the dry-run merge.
- **Theirs, not re-run:** the Python suite and the red-first run of the new R1 test.
- **Inferred:** no hidden overlay at 1310; the light-mode title change being slight.
- **Not checked:** the browser re-check (the tester is doing it now), dark theme contrast numbers after the fix, a real phone, dev.

## Subtract pass on this section

I removed a draft concern about `.tv-toast` (1300) being hidden. Neither form is opened from the team tree, so it cannot happen. I also removed a repeat of the round-2 AC table, because no AC status changes except AC-40's wording, which is covered above.
