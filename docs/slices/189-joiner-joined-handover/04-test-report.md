# Slice 189 (ALV-733): test report

Tester: test automation engineer, 20 Dec 2026. Tier 1 (access, personal data, deletion, retention).
Worktree `/Users/mac/hr-app/.claude/worktrees/189-joiner-joined-handover`, branch `slice/189-joiner-joined-handover`.
Code under test: the engineer's head `9fb45041` (59 commits on origin/dev `590d49fd`). I added 5 test-only commits on top (list at the end). **I changed no feature code.** Every break-test edit to feature code was reverted with `git checkout -- <path>`; `git status` is clean.
Bench: container `a189-bench`, site `test_site`. Its sites volume is `a176-sites` (the a176 database), so the schema is this branch's after the engineer's migrate. Nothing else was touched. Nothing was pushed, copied or deployed.

## Verdict: FAIL (3 defects to fix before this goes to dev)

Plain English: the slice does what its main journeys say, and the first suite is honest. But I found **one existing test that the slice now breaks** and **two real defects**, all with a failing test committed. None is a data leak.

| # | Severity | Defect | Test that shows it |
|---|---|---|---|
| D1 | **P1** | `get_inbox` now runs **26 queries; the pinned budget is 25.** The existing test `test_inbox_parts_042 ... test_get_inbox_stays_inside_its_budget` fails. With the joiners part stubbed out it passes, so the slice causes it. The engineer's list did not include this module. | existing test (`test_inbox_parts_042`), not mine |
| D2 | **P2** | **AC-104 is not met.** The daily document job ignores legal hold. A Left person's CV, 6 months after exit, is deleted even when their joiner row is on legal hold. The C9 audit job does honour the hold. The engineer's `test_legal_hold_keeps_them` covers only C9. | `test_joiner_joined_189_proof ... test_a_legal_hold_keeps_the_documents_ac_104` (fails). [ASSUMPTION] "the Employee is on hold" means the joiner row that made them is. The app has no other hold. Needs a definition from the product owner. |
| D3 | **P2** | **HR cannot undo a Joined press once anyone has looked at the new person's CV, photo or profile.** Those views write an `Alvoraa Photo Access Log` row that links the Employee; `delete_doc` then raises LinkExistsError, and the sheet says "This person already has attendance, leave or pay records", which is wrong. The 7-day window exists so HR can look and then undo. | `... TestUndoAfterSomeoneLooked ... test_an_access_log_row_about_the_person_does_not_stop_hr_undoing_a_mistaken_press` (errors with that message) |
| D4 | P3 | AC-71 / OPS-12: HR's Home part reads once more per row for "arrived", "cancelled" and "mistake" rows (`frappe.db.get_value("User", joined_by)` inside the loop). **27 reads for 1 row, 38 for 12.** The manager's part is flat (proven). | `... test_hrs_part_costs_the_same_for_one_arrival_and_for_twelve` (fails) |

Smaller items, no failing test: D5 (P2) the 2-file press takes **1.08 s** against AC-38's "p95 under 500 ms" (OPS-37 says promise no number, so the spec and the target disagree: the BA should say which stands). D6 (P3) AC-66 says "zero extra queries" for an employee past day 7; the welcome card costs one read. I pinned it at one. D7 (P4) most AC numbers in the engineer's docstrings are from the earlier numbering (e.g. "AC-5 to AC-9" on the press, where the spec's press is AC-22; the retention docstrings are off by one to three). Anyone tracing a test to its AC will be misled. D8 (P3, ask the PM) the welcome card shows for **any** employee within 7 days of `date_of_joining`, including HR-made hires, not only people the manager marked Joined.

## 1. What I ran (all on `a189-bench`, `test_site`, one run at a time, bench claimed on the work board and released)

Command shape: `bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.<module>`. Module names are `alvoraa_portal.tests.*`, not `alvoraa_portal.alvoraa_portal.tests.*` (the second fails with "No module named"; my first attempt did that and ran nothing).

| Module | Ran | Result | Label |
|---|---|---|---|
| test_joiner_joined_189 (engineer's) | 50 | OK | Ran it |
| test_employee_document_retention_189 (engineer's) | 14 | OK | Ran it |
| test_joiner_joined_189_proof (mine, final run) | 22 | **19 OK, 3 fail** (D2, D3, D4, each on purpose) | Ran it |
| test_joiner_078 | 55 | OK | Ran it (after the 2nd rebase) |
| test_joiner_079 | 92 | OK | Ran it |
| test_joiner_098_files / _roles / 098b / _photo / _pins | 17 / 30 / 25 / 7 / 8 | OK | Ran it |
| test_joiner_end_sign_in_alv590 / guard_alv396_399 | 4 / 15 | OK | Ran it |
| test_joiner_handover_182 | 70 | OK | Ran it |
| test_joiner_message_alv428 / sign_in_alv394 / sign_out_alv422 | 11 / 29 / 13 | OK | Ran it |
| test_joiner_to_employee_082 | 33 | OK | Ran it |
| test_joiner_words_305 / invited_by / http_182_qa | 2 / 4 / 25 | OK | Ran it |
| test_notices_076 / test_home_076 / test_loan_reminders_inbox_175 | 30 / 6 + 18 / 10 | OK | Ran it |
| test_portal_security_010 (ceilings) | 45 + 5 | OK | Ran it |
| test_install_hooks_parity | 4 | OK | Ran it |
| test_employee_documents_078 / slice_100_documents / people_settings_078 | 21 / 52 + 1 / 22 | OK | Ran it |
| test_inbox_counts_034 / grooming_erase_066 / org_setting_scope_030 | 17 + 2 / 25 / 6 | OK | Ran it |
| **test_inbox_parts_042** | 32 | **1 fails (D1)** | Ran it. Not on the engineer's list. |
| **test_my_documents_only_collected_by_me** | 5 | **1 fails (known)** | Ran it |

`bench run-tests` prints two summaries for some modules (for example 098's "45 ... 5"); I read both. "Ran 0 tests" never appeared.

DOM: `NODE_PATH=/Users/mac/hr-app/node_modules node scripts/run_dom_tests.js` -> **69 run, 0 not run, 0 failed** (the main checkout's `node_modules` was only read). The 189 file went from 34 to **58 checks**, 0 failed (I added 24). Static: `check_app_integrity.py` 1328 checks OK; `check_tracked_keys.py` OK; `git diff origin/dev...HEAD -- deploy .github` is empty (AC-78 proven).

### The known failure `test_my_documents_only_collected_by_me`
Not caused by this slice. **Inference, not a pure-dev run:** I put the four files the slice changed that this test reaches (`hr_api.py`, `employee_documents_read.py`, `people_settings.py`, `employee_documents.py`) back to their `origin/dev` versions in this worktree, ran the module, and got the same failure ("0 != 2: every row left is hers"), then restored them. Cause: 6 rows of types `S078 Ticked Identity Paper` and `S078 Unticked Paper`, created on **15 Dec 23:18**, are still on employees `HR-EMP-00644` and `HR-EMP-00646` in this shared site; they are left over from an older run of `test_employee_documents_078`. I could not run a full `origin/dev` tree on this bench safely (the container mounts this worktree), so "also fails on dev `0b59cd900`" is **not checked**; the leftover rows are the evidence. I left the rows alone.

## 2. Coverage: every AC, SEC, PRIV, OPS

**ACs, 131 in total (my reading of the spec's numbering, not the docstrings'): 79 covered, 28 partly, 2 fail (AC-71, AC-104), 15 not covered, 7 are measured, human, dev-only or documents.** Details by group. "A" = test_joiner_joined_189, "R" = retention, "P" = my proof module, "D" = the DOM file.

| ACs | Proof | State |
|---|---|---|
| 1, 7, 8, 9 (Desk Joining section, help line, link search, old rows) | none; Desk form JS and JSON, not DOM- or unit-tested | **Not covered** |
| 2, 5, 6, 12 | A (the missing CV named; a manager with no login; the joiner's allow-list), P (HR upload) | Partly: only one missing item, not "Left" or other-company manager at save, not the 13th or 21 MB file on HR's door |
| 3, 4, 91 | A dates refused | Covered |
| 10, 11 | A gender and date of birth asked, erased | Covered |
| 13-17, 70 | A + D (soon, due, late, cap of five, no card, bell) | Covered |
| 18 | A + P (payload holds no mobile, gender, birth date, file name) | Covered |
| 19, 20, 21, 24, 25, 31, 33, 35 | A / D / P as noted | Partly (row move not asserted; HR row words; "Done." line; two-connection race is a spy only; limit of 10 and CSRF not tested; "Saving..." line; copy privacy relies on older store_a_copy tests) |
| 22, 23, 26-30, 32, 34 | A, P (press by others, other-company manager, duplicate mobile, HR waits, signature takes only the reference, not-due, rollback, did-not-join then press) | Covered |
| 36 | P retry copy (fails to copy, HR sees row, only HR retries, retry copies) | Covered |
| 37, 39, 42, 44, 49 | none (`:gone` row, second interview file replacing, HR linking later, help line names HR, manager calling issue_a_new_password) | **Not covered** |
| 38 | measured below | Measured, 2-file target missed (D5) |
| 40, 41, 43, 45, 46 | A + D (arrival only, missing gender, masked password, WhatsApp no `text=`, close guard) | Covered |
| 47, 48, 50 | A (password absent from 4 tables; message with account id; reopen) | Partly (Email Queue, Notification Log, Activity Log not read; "Sign-in not ready" HR row; 7-day expiry) |
| 51-53, 55, 56, 58, 59 | A, D, P | Covered |
| 54, 57, 61, 62, 63, 69 | D, P | Partly (Leadership line server side untested; branch scope untested; Org Setup refusal for an HR Manager untested) |
| 60 (slip warning), 74 (no personal data in logs), 76, 81, 82 | none | **Not covered** |
| 64, 65, 66 | P new (days 1, 7, 8, Hide, only the flag stored) + D | Covered; AC-66 pinned at one read (D6) |
| 67 | A + P (list, open, by name, for the manager, another company, a Positions reader with all three ticked) | Covered for the server paths. The Employee form's table is **not built** (the engineer says so) |
| 68 | A | Covered |
| 71 | P: manager flat, **HR grows by one per row** | **Fail (D4)** |
| 72 (3G), 77 (migrate rehearsal), 79 (headers on dev), 84 (phone a11y), 80, 85 (documents) | not automated | Human / dev |
| 73 | A (undo, cancel, payroll audit rows counted), P (did-not-join, new date, payroll) | Partly (press, retry, not-here, mistake rows not counted) |
| 75 | A, R | Covered |
| 78 | git diff | Proven |
| 83 | test_portal_security_010 | Covered (ran, OK) |
| 86-88, 89, 90, 92 | A | Covered |
| 93, 98, 109, 111 | D | Covered |
| 94-97 | A (cancel only by the presser, once, chosen password kept, HR row until a new password) | Covered |
| 99-101, 103, 106-108, 110, 114 | R, A | Covered |
| 102, 105, 112, 113 | R; scripts ran (counts all 0, "Prefer not to say" present) | Partly (summary refresh not asserted; scripts not asserted read-only by test; Desk wording) |
| **104** | P: a legal hold on the joiner row does not keep the CV | **Fail (D2)** |
| 115, 117, 118 | A + P (own CV and offer letter open, notes refused, another employee refused, manager sees none, ticked reader sees none) | Covered |
| 116 | none (Desk tick shows only on HR-only types) | **Not covered** |
| 119-121, 123-125 | A (HR Manager only, within 7 days, with a record refused, sign-in closed, lines for Payroll and Leadership, second undo) | Covered |
| 122 | A (Employee Checkin blocks the undo) | Partly: **an access-log row also blocks it (D3)** |
| 126-131 | R, A | Covered |

**SEC (15):** covered 9 (SEC-1, 2, 3, 4, 5, 7, 10, 12, 13); partly 6 (SEC-6 shown-once is a masked sheet and no stored copy, not a storage scan; SEC-8 reopen only; SEC-9 manager cannot re-issue is untested (AC-49); SEC-11 HR upload private proved, the 5 MB and 13-file limits on HR's door not; SEC-14 POST-only is now pinned for all 11 doors, the limit of 10 an hour and the CSRF token are not tested; SEC-15 not every transition has an audit row asserted). Missing: none.
**PRIV (6):** covered 2 (PRIV-1, PRIV-2); partly 3 (PRIV-3 clocks pass, legal hold on documents fails; PRIV-4 Leadership four facts is DOM only; PRIV-6 words are DOM only); **not covered 1 (PRIV-5: no stored notice text; nobody counted rows in Notification Log, Email Queue, ToDo before and after a press, AC-82).**
**OPS (44):** I can point to automated proof for: OPS-1 and 14 (the lock, **inferred**: a spy on the locked read, not two real connections), OPS-3 and 15 (private copies, partly), OPS-12 (**fails**), OPS-13, 30, 37 (measured, not asserted), OPS-38 (proven), OPS-39 (reopen). The other ~34 are release-stage items (nginx, backups, migrate rehearsal, CI pins, the 1,000-row Home, throttled phone). **Not checked here.**

## 3. Tests I added (and what each refuses or sends, not only what it draws)

`test_joiner_joined_189_proof.py`, 22 tests, each with a control (the same call by the right person works), so no refusal passes because the setup was wrong:
- A manager of **another company** named on a company A row cannot press (SEC-12). HR of another company cannot undo, mark did-not-join, set a date, retry a copy or tick payroll Done, by direct call.
- The reporting manager, HR of another company, another employee, and a **ticked** Positions reader (HR roles emptied, as the 078 tests do) get none of CV, Offer letter, Other interview documents, by `get_employee_documents` and `open_employee_document`, with all three ticked in the setting and the plan switched on. Control: HR opens the CV.
- Duplicate mobile stops the press; HR cannot make the record while the manager can press (SEC-4); the press function takes only `submission` and `frappe.get_newargs` drops date, company, reports_to, ctc (AC-23, 29).
- HR's did-not-join, new date (and "Not here yet" allowed again), upload (private, magic-byte check, three types only, a tenant's own HR-only type refused, a CV type not marked HR only refused), payroll Done (no role set: HR Manager once for everyone; a role set: only its holders; a broad or unknown role ignored), a file that fails to copy and HR's retry.
- The welcome card: days 1 and 7 shown, day 8 and later not, Hide stores only that user's flag.
- Manager's Home row carries no mobile, gender, birth date, file name; the manager's query count is flat for 1 and 12 rows; HR's is not (D4).
- Every door of `joiner_joined` is POST-only (11 of them).
- D2, D3, D4 as failing tests.

DOM, 24 more checks in `portal_joiners_189_test.js`: late row ("was due on", not drawn red), Joining soon in days, five of six with "See all 6", only Joined after Not here yet, arrival-only sheet and mistake link, second press names who and when with no password, payroll Done sends only the row reference, HR's mistake and not-here rows, Leadership line and sheet, welcome card text, Hide sends one request, no card with no row.

### Break-tests (commit first, break the line, watch the test fail, restore)
Proof module, 16 edits in one run: **17 failures** (3 are the defect tests; 14 are the break hits): press company check, HR company scope, welcome days and Hide, duplicate mobile, HR-waits-for-manager, did-not-join audit, new-date reset, payroll role gate, payroll second tick, payroll caller check, broad-role guard, press signature, extra reads in the welcome card.
Three needed a rewrite and then a second break: the ticked-HR-only-type test did **not** fail when I removed the filter in `ticked_types` (a plain manager is stopped earlier by the Positions page rule), so I added the ticked-Positions-reader case; it then failed for the right reason. The gender-in-payload test passed with one layer removed (the inbox part keeps only listed keys); it fails with both removed. The HR-upload allow-list test cannot fail by design: `_hr_type_is_safe` repeats the same check, so removing the first check changes nothing (an **equivalent mutant**); I added the CV-not-marked-HR-only case, which does fail when that guard goes. Also failed correctly: remove `methods=["POST"]` from `hide_welcome` (SEC-14); `can_retry` forced false; one extra read per manager row.
DOM: I broke `portal.js` four times (Hide request, payroll Done reference, the cap of five, then a batch of wording and logic edits). Every one of the 24 new checks failed under at least one break, except the "late row is not drawn red" class check, which I did not break.
**Not break-tested:** `test_a_person_with_no_employee_record_gets_no_card_and_hide_stores_only_their_own_flag`; the two "controls" in the HR-files test.
Subtract pass: I removed one pointless mock from my first draft and a leftover junk assertion; nothing else I wrote could go without losing a refusal.

### Fixture lessons from my own tests (so they are not repeated)
Opening a CV as HR writes an access-log row that links the Employee. My cleanup deleted the Employee with force and left the row; Frappe then **reused the Employee's name** for the next test and the orphan row blocked its undo (an error that looked like a product bug; it was my fixture, and led to D3). The test now deletes the row first. Also: rows made through `db.set_value` with a made-up `user` collided on the unique `user` column and left rows that broke every later `clear_the_rows`; I removed them and used unique dummy users.

## 4. Press time (OPS-30, AC-38), re-measured after the delta

Measured by a throwaway script (`scratchpad/press_time.py`, not committed), `joined()` called in-process as the manager on `test_site`, head `9fb45041` plus my tests, **7 presses per case**, each with a fresh row and the Employee removed after. No network and no phone, so this is server time only.

| Case | Median | Min | Max |
|---|---|---|---|
| 2 files, tiny | **1.08 s** | 1.06 | 1.27 |
| 2 files, 5 MB each | **1.09 s** | 1.08 | 1.34 |
| **12 files, 5 MB each** (HR's three + 9 invented types, all copied: "documents on the record: 12", "not copied: 0") | **1.44 s** | 1.41 | 1.63 |

Against the spec: 2 files do not reach "p95 under 500 ms" (D5). 12 files are under the 2 s allowed with "Saving..." shown. The sheet says "Saving..." and promises no time, as her Q1 decided. The engineer's own figure (median 1.06 s) matches mine. Not measured: a throttled phone (AC-72), 1,000 rows on Home, a real HTTP request through nginx.

## 5. Journeys against prototype v3 (the DOM can walk; Desk and phone sizes it cannot)

Walked in jsdom against the real page and `portal.js` with a stub server: manager sees Joining soon (grey, no button) and a due row (Not here yet + Joined, chip "1 to mark", bell +1, not in Pending); a late row; six rows ("Showing 5 of 6", See all 6); Joined sheet then one request on two taps; sign-in sheet (masked, Show, WhatsApp with no message in the address, close guard, Cancel password now with 72 h and 6 h); Not here yet (pick list of five, no text box); the mistake link (once); arrival-only; second press; HR rows (task with slip warning, Done, files, mistake, not here, cancelled, undone); payroll Done; Leadership line and sheet; the joiner's welcome card and Hide.
**Not walked:** the Desk form's Joining section and menu (Set a new date, Mark did not join, Undo), because the Desk JS has no DOM test; real phone widths and 200% text (human).

Deviations from the prototype. The six you named are all present: today-only first day (no date picker), the share sheet, the welcome card names HR, 14 days ahead, the mistake link on both sheets, the Desk "Joining" menu. **Other differences I found:** (a) "Not here yet" is a pick list of five, not the drawn free-text box (counsel C6, on purpose); (b) wording is "they / their" where the prototype says "he / his" (neutral, on purpose, but not in her list); (c) the payroll warning says "Salary slips for this period are already made" where the prototype names December; (d) "Joined" sheet has no editable first-day field (same as your first item); (e) the arrival-only sheet adds the mistake link, which the prototype only draws on the main one.

## 6. What is not automated, and who must check it

1. Desk form: Joining section (AC-1, 7, 8, 9, 116), the menu buttons, the HR Undo button and its refusal wording. **Human, on Desk, as HR Manager.**
2. Phone: 360 and 390 px, 200% text, 44 px buttons, keyboard order, the share sheet, WhatsApp opening empty after a copy (AC-84, SEC-7). **Human on a real phone.**
3. Migrate rehearsal on a copy (AC-77, OPS-10, OPS-39), the `curl -si` headers on dev (AC-79, OPS-16), tenant site config for `ignore_csrf` (AC-81), notification rules on Employee insert (AC-82). **DevOps, at dev.**
4. **Per tenant before switch-on (her decision 7):** run `scripts/employee_document_clock_count.py`, `scripts/joiner_scope_count_189.py`, `scripts/gender_list_check_189.py`. I ran all three on `test_site` (zeros; "Prefer not to say" present; 19 HR logins have no company); that proves they run, not that any real tenant is safe.
5. Two real database connections pressing at once (AC-25, OPS-14): proven by a spy only.
6. The first `retention.daily` run on a real tenant deletes for good and backups cannot be restored (ALV-720): human review of the count before it is switched on.
7. Counsel's wording on the 72 h and 6 h line (AC-98) is "to be confirmed".

## 7. Commits I added (tests only; stage by path; footer as briefed)

`c0027483` 24 DOM checks and the first proof file · `c4f9576f` 20 more tests · `64fb94a2` two tests made able to fail · `f732e868` HR upload CV guard · `32190a44` undo-after-look, POST-only pin, and the cleanup fix. Plus this report. Before: engineer's head `9fb45041`, 59 commits on origin/dev `590d49fd` (the fetch I did not redo; no rebase by me).
Untracked scratch (not committed): timing script, break scripts, run logs in the session scratchpad.

---

## Re-verdict after fix rounds 1-3 (20 Dec 2026)

**Verdict: PASS for slice 189's own code and tests. Two things are open and neither is a slice-189 defect: the full app suite did not finish (it cannot fit in 40 minutes), and one old test in another slice fails.**

Code under test: head `0b330034`, worktree `/Users/mac/hr-app/.claude/worktrees/189-joiner-joined-handover`. Bench `a189-bench`, site `test_site`, schema from this branch (a176 sites volume, as before). One run at a time (`pgrep run-tests` empty before each run). I changed no feature code and added no test files; the only commit is this report. A security reviewer may have shared the site; nothing I saw proves they did.

### 1. D1 to D8, re-checked against the code and the tests (Ran it)

| # | Now | Evidence |
|---|---|---|
| D1 inbox 26 queries | **Closed** | `test_inbox_parts_042`: 32 run, 32 OK. Budget not raised |
| D2 legal hold ignored (AC-104) | **Closed** | `_due_rows` skips Employees a held joiner row made. My own `test_a_legal_hold_keeps_the_documents_ac_104` was the failing test; it passes. Break-test below |
| D3 undo blocked by access-log rows | **Closed** | `TestUndoAfterSomeoneLooked` passes (proof module 22 of 22 OK) |
| D4 HR Home reads per row | **Closed** | `test_hrs_part_costs_the_same_for_one_arrival_and_for_twelve` passes |
| D5 AC-38 vs "p95 under 500 ms" | **Closed (spec fixed)** | AC-38 now follows her Q1: no number promised. Spec read, not re-timed |
| D6 AC-66 "zero extra reads" | **Closed** | Test is stricter ("none") and passes |
| D7 AC numbers in docstrings | **Closed, spot-checked** | Read 8 docstrings against the spec (AC-22, AC-104, AC-110, AC-115 to 118 and others): all match. Not all ~100 read |
| D8 welcome card for every new employee | **Closed by decision** | Her pick: every new employee. No code change expected. Read, not tested |

### 2. Runs (Ran it; command shape `bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.<m>`)

| Module | Result |
|---|---|
| test_joiner_joined_189 | **Rerun in a quiet window: 67 run, 67 OK** (1109 s). The first run: 67 run, **3 errors**, all `Lock wait timeout` / `Deadlock` inside `setUp` (`clear_the_rows`); each of the 3 passed alone, then the whole module passed. Label: a disturbed window, not a product fault; I could not see who held the lock (the database showed only my own connection afterwards) |
| test_employee_document_retention_189 | 24 run, 24 OK, **three times in a row** (22.6 s, 23.4 s, 23.7 s) |
| test_joiner_joined_189_proof | 22 run, 22 OK (D2, D3, D4 tests now green) |
| test_inbox_parts_042 | 32 run, 32 OK |
| test_notices_076 | 30 run, 30 OK. The engineer's 11 to 12 change holds |
| test_install_hooks_parity | 4 run, 4 OK |
| DOM runner (`NODE_PATH=/Users/mac/hr-app/node_modules node scripts/run_dom_tests.js`) | **71 run, 0 not run, 0 failed** (was 69) |

### 3. ACs 93 to 147 and break-tests (Proven)

I mapped every AC to a test by test name and by reading the DOM file. Six were broken in the code, the one named test run, and restored (`git status` clean afterwards):

| AC | What I broke | Test | Result |
|---|---|---|---|
| 142 | backstop no longer skips an arrived row | `test_the_backstop_erases_a_row_nobody_arrived_for_...` | Failed: "the arrived row was not erased" |
| 144 | the reminder no longer stamps `warned_on` | `test_hr_is_reminded_once_not_every_day` | Failed: `1 != 0`, "a second night sends nothing" |
| 146 | export door reads the row by name, not through the scope check | `TestBranchScope.test_export_refuses_...` | Failed: PermissionError not raised |
| 104 | legal-hold filter made impossible | `TestLegalHoldOnDocuments` | Failed: CV of a held person deleted |
| 133 | `hr_only` filter removed from the clock list | `test_one_of_the_three_that_is_not_hr_only_deletes_nothing` | Failed `1 != 0` |
| 135 | delete by name prefix removed | `TestOnlyThisPersonsOwnCopyIsDeleted` first test | Failed: "the rehire's File row survives" |

Each failed for the reason it names. Not break-tested: the other 49 ACs. They have a named test or a DOM check in the three test files; **I did not read every assertion line by line.**

**Gaps (untested controls, P3):** the count script (AC-105, AC-130) has no test that it changes nothing; the gender-list check (AC-113) has none; AC-116 (the "Person may see" tick shows only on HR-only types) has a data assertion but no test of the form rule; AC-112 (HR sees the chosen reason) I found no test for. AC-93 and AC-98 are DOM checks only.

### 4. The 1-in-24 retention failure (step 4)

**Not reproduced: 3 of 3 runs, 72 of 72 tests passed. Cause not found.** One fragility I can see (inference, not proven): the clock tests assert site-wide counts, for example `delete_the_documents()["deleted"] == 1`, and the batch-cap test needs exactly 3 due rows. Any other due CV on the site, for example a leftover from an aborted run right after a migrate, would flip one. Today `test_site` has no clock set and no such row (I read it: 6 attachment rows, all S078 types with no clock). Suggested fix, not done: count only this test's person. This is a P3.

### 5. Full alvoraa_portal app (step 5)

**It does not fit.** `bench run-tests --app alvoraa_portal` prints two batches. Batch 1: 126 tests, **125 pass, 1 error**. Batch 2: **6,470 tests**; at the 15 to 20 seconds per test I measured, that is a day. I stopped it with `pkill -f run-tests` inside `a189-bench` after batch 1 and about 25 minutes. **Batch 2 was not run.**

The one error: `test_employee_write_fields_alv266.test_alv266_only_hr_renames_an_employee`. A non-admin user's `frappe.rename_doc("Employee", ...)` raises `PermissionError` inside Frappe's `System Health Report.load_from_db` (`only_for("System Manager")`). Slice 189 does not touch rename. **Inference: not this slice's**; I did not run it on `origin/dev` to prove it. `test_my_documents_only_collected_by_me` was not in batch 1 and was not seen to fail.

### 6. Not checked

Real HTTP through nginx; a phone; 1,000 rows on Home; the 200-row retention batch at volume; the two rounds of break-tests I did not repeat from the first report; whether the security reviewer's probe caused the 3 first-run lock errors.

**Commits:** this report only (by path).
