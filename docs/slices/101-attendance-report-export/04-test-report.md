---
slice: 101-attendance-report-export
artifact: 04-test-report
author: hrms-test-automation-engineer (step 4 of /slice-build)
date: 2026-12-08
risk tier: 1
code under test: worktree /Users/mac/hr-app/.claude/worktrees/attendance-export, branch slice/attendance-export
commits: engineer f50cf1b3, baabdc74, 26c8956b, 2ae7bcec (built on origin/dev 55ed5ed7); mine 5f72df97, 030a6d86, bd2ef831
stack: own stack attx-bench / attx-db / attx-redis, site test_site, Frappe v16 image dev-52f54cf. The worktree is bind-mounted, so the site ran THIS branch's code. Its schema came from the engineer's migrate of this branch (the "Attendance export" option reads back, 12 options).
not touched: hrlocal-bench, ppj.localhost, dev, production. No docker cp, no migrate, no build, no clear-cache, no push, no PR.
---

Labels: **ran** (I ran it and read the output), **proven** (I watched it fail without the fix and pass with it), **inferred**, **not checked**.

## 0. Verdict and bad news first

**Verdict: Pass with known gaps. I found no defect that blocks the release and no P0 or P1.** Nothing leaked across a company, a branch or a role in any test I wrote or broke. The 96 test failures I saw in the wider run are all in nine modules this slice does not change; for six of them I proved the same result on the base code (section 3), for two I could not and say so, and the ninth is the one you told me to expect.

What is NOT proven (read this before the numbers):

1. **No browser was used by anyone.** Phone layout, 200% zoom, colour contrast (AC-46, AC-71, AC-72) and the Hindi wording are untested controls. They are in the human list in section 8.
2. **AC-73 (the customer paragraph) does not exist.** It is a document, owner is the security engineer. Untested control.
3. **`git fetch` worked for me** (it failed for the engineer). `origin/dev` is now `41b9d69b`, six commits ahead of `55ed5ed7` (ALV-610, ALV-601, ALV-574). They touch `portal.js` (one colour token) and `panels.css` (one radius token), both of which this slice also edits. `git merge-tree` reports no conflict. **I did not run any test on the merged result.** A rebase and a re-run are still needed before a push. I did not rebase.
4. **Volume:** the largest export I ran is 2,117 rows (0.2 s inside the server). DTC's estimate for 92 days is about 46,000 rows. I did not seed that. Not checked.
5. **The full `alvoraa_portal` app run:** see section 3. **I did not run the whole `alvoraa_portal` app to the end.** It is 318 test modules and 6,556 test methods. I started it twice and stopped it twice (after 25 minutes and after about 8): it was running at 12 to 35 tests a minute, so about six hours. I ran instead the **76 modules that call or read anything this slice changed** (the team page code, `portal.js`, the translations, the access-log DocType), 1,946 tests in about 3 hours. The other 242 modules were not run. CI runs the whole app on a fresh site and is the place for that sweep.

## 1. What I ran (all numbers are from runs I did today, 8 Dec 2026)

| Command (inside `attx-bench`, site `test_site`) | Printed |
|---|---|
| `bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_attendance_export` | two batch summaries, both read: **Ran 13 OK** (the real-HTTP class and the source-reading class) and **Ran 39 OK**. 53 tests, 0 failed. (52 `def test_` in the file.) |
| same, `--module alvoraa_portal.tests.test_attendance_export_verify` (my file) | **Ran 5 OK** and **Ran 14 OK**. 19 tests, 0 failed (final run on HEAD bd2ef831). |
| `node scripts/run_dom_tests.js` (all of it, on the final code) | **DOM tests: 51 run, 0 not run, 0 failed.** The engineer's file 56 checks, mine 46 checks. The engineer's clean run (50) predated AC-74 and the BOM case; this one is after both and after my file. |
| `python3 scripts/check_app_integrity.py` | OK, 1178 checks (the doctype-shadowing half is skipped: no bench path). |
| `python3 scripts/check_api_paths.py --max 0` | OK, 0 unresolved. |
| `git diff --stat 55ed5ed7 HEAD -- deploy .github Dockerfile` | prints nothing (OPS-17, AC-77). |

Fixture shape: the engineer's fixture is built through `frappe.get_doc(...).insert()` and `.submit()` for Employee and Attendance, the way the app's own data is made. I found no fixture that differs from the real tenant in a way that matters. One note: my 2,116-day fixture takes about 90 s to seed because it goes through the same submit path; I kept it that way on purpose.

## 2. What I added (tests are in the branch, commits 5f72df97, 030a6d86, bd2ef831)

The engineer's own tests proved the module's rules well. They left four things unproved, and I wrote tests for those:

| New test | Proves | Gap it closes |
|---|---|---|
| `test_attendance_export_verify.TestTheWholeFilteredSet` (4 tests) | A set larger than one page (50) and larger than `team_days`' safety net (2,000) comes out whole: 2,117 rows in the file (2,147 on the final run: the site holds about 30 other rows in that window; see section 10), the reply's `rows`, the screen's `total` and the data lines all equal; every one of 23 people x 92 days is present once; CRLF count is rows + 1; 0.2 s, then 0.3 s on the final run. Then **ten filter states x both Group-by values** (no filter, a branch, the other branch, a department, one person, chip Absent, chip Short hours, one month, department + chip, four filters at once): the number of our days in the file is the number worked out from the seeding (2,116, 2,116, 0, 920, 92, 276, 92, 713, 276, 31), the (person, day) pairs equal what `team_days` returns for the same login and filters, and Group by only changes the order. | AC-2, AC-3, AC-5, AC-61, SEC-1 test 2. The engineer's file only checked which numbers are passed to `team_days`. |
| `TestScopeEdges` (9 tests) | A Branch name shared by two companies does not cross the company fence; a branch the caller does not hold gives a file with nobody in it; a named person with no branch is refused to a branch login and allowed to company HR; a role revoked between two calls ends the download on the next call; a manager sees only their own line and cannot download it; an employee with nobody reporting to them gets nothing; a crash inside `team_days` leaves no "made" row; **each of the two role gates refuses on its own** (a login with the review right but no HR role; an HR role without the review right). | AC-16, AC-23, SEC-2, SEC-3, SEC-4 edges |
| `TestTheFileBytes` (2 tests) | Every one of the 11 text columns is guarded when its source starts with `=`, `+`, `-`, `@` or a tab; the file's bytes start with EF BB BF once, never again, and hold only CRLF (no bare LF or CR even when a name has a line break). | AC-38, AC-39, AC-41, SEC-11 on all text columns, not a sample |
| `TestHttpProof` (3 tests) | The limit is per user (a second person's first call works after the first person is refused), the refused call carries no file, a chip that is not a chip is refused over HTTP and builds nothing, a plain employee gets the standard sentence over HTTP and leaves one row. | AC-20, AC-22, AC-19 |
| `TestNothingIsKept` (1 test) | After an export, the site's `public/files` and `private/files` folders on disk are unchanged and no Redis string holds an attendance row. | AC-75, SEC-7 (the engineer checked the File table only) |
| `portal_attendance_export_verify_test.js` (46 checks, registered in `scripts/run_dom_tests.js`: two edits, list and `EXPECTED_BROWSER_TESTS` 50 to 51) | For 14 states of the page (every filter, every chip, pager on page 3, depth All, everything at once) the Download request carries the same `from_date`, `to_date`, `employee`, `only`, `department`, `branch` as the `team_days` request the screen just made, plus `group`; never `start`, `page_length`, `limit` or `depth`; always POST. The Held and Several-people views have no button, and calling `trDlGo()` from the console cannot send a chip the server refuses. | AC-4, AC-54 for every filter. The engineer's JS file checked the body for the default filters only. |

## 3. Results for the suites

| Suite | Result |
|---|---|
| `test_attendance_export` (engineer's) | 13 + 39 = 52 ran, OK |
| `test_attendance_export_verify` (mine) | **Ran 5 OK and Ran 14 OK, 19 tests, 0 failed** (final code, HEAD bd2ef831). |
| DOM suite, whole | 51 run, 0 failed |
| Neighbours the engineer named | see the table below. All OK except `test_portal_security_010` (known, same shape) |
| `--app alvoraa_portal`, whole | **Not run to the end** (section 0, item 5). 76 impacted modules ran: 1,946 tests, 9 modules with failures, all explained below |
| `--app hrms` | **Not run.** This slice changes no file in the hrms app (the diff stat has nine files, none under `hrms/`). I did temporarily edit `hrms/.../alvoraa_hr_core/access.py` for one break-test and restored it byte for byte. |

Neighbours, one at a time:

| Module (each run alone) | Printed |
|---|---|
| `test_team_scope_259` | Ran 12, OK |
| `test_attendance_correction` | Ran 148 OK, and Ran 19 OK |
| `test_grace_one_rule_alv502` | Ran 18, OK |
| `test_grace_independent_alv502` | Ran 10, OK |
| `test_endpoint_guards_045` | Ran 10, OK |
| `test_security_log_alv391` | Ran 6, OK |
| `test_break_and_reason_alv328` | Ran 2 OK and Ran 16 OK |
| `test_portal_security_010` | Ran 45 (errors=13) and Ran 5 (failures=1). **Same shape as the engineer's clean-checkout result**: 12 `individual_goal` and 1 `kpi` module errors in the first batch (I counted the text `No module named 'frappe.core.doctype.individual_goal'` 48 times in the traceback copies, which print each error more than once), and `test_sec16_ignore_permissions_does_not_grow`, which names `positions_profile.py`. It does not name `attendance_export.py`, so the new module's one `ignore_permissions` did not trip the ceiling. Not run by me on a clean checkout; I rely on the engineer's proof for the base. |

The 76 impacted modules (`grep` of the tests for `attendance_correction`, `team_days`, `portal.js`, `hi.csv`, `Alvoraa Photo Access Log`, `panels.css`, less the slice's own two files). 67 modules were OK. Nine had failures. **None of the nine is caused by this slice.** For each one I either ran it again with this slice's source switched off (the five changed source files put back to `55ed5ed7` and `attendance_export.py` plus the slice's test files moved aside, then restored, bytes compared) or say that I did not:

| Module | Failures on this branch | On `55ed5ed7` source | Cause, as the output says it |
|---|---|---|---|
| `test_browser_call_args_045` | 1 failure | **same** (ran 6, failures=1) | `portal.js` names `employee_documents_read.remove_employee_document` and no call site matches. That line is on base at the same place; my diff does not touch it |
| `test_count_matches_list_045` | 1 error | **same** (ran 2, errors=1) | `No module named 'frappe.core.doctype.individual_goal'` |
| `test_frame_endpoint_registry_034` | 2 failures | **same** (ran 9, failures=2) | `inbox_api.py` has 1 `ignore_permissions` and 0 declared, and a different list of `get_all` calls than declared. `inbox_api.py` is not in this slice's diff |
| `test_home_076` | 1 failure + 1 error | first batch **same** (1 failure: the part list now holds `documents`). The base run did not reach the second batch, so the Individual Goal error there is **not base-checked** | the part list is the employee-documents slice; the error is the `individual_goal` module |
| `test_held_day_085` | 6 failures | **same** (ran 45, failures=6) | `the backfill script is not at /home/frappe/frappe-bench/scripts/alv392_held_backfill_grace.py`: my stack does not mount the repo's `scripts/` folder |
| `test_slice_100_documents` | 2 failures | **same** (ran 52, failures=2) | an employee-documents test and a positions-warning test; neither names attendance |
| `test_joiner_079` | 53 errors of 92 | **not base-checked** | every error is `Choose the company this joiner is joining...`, a joiner rule; this slice touches no joiner file (inferred) |
| `test_joiner_098b` | 15 errors of 25 | **not base-checked** | the same joiner sentence (inferred) |
| `test_portal_security_010` | 13 errors + 1 failure | the engineer proved the same on a clean checkout; I did not repeat it | see above |

The count of 1,946 adds both batch summaries of each module. 96 of them failed or errored, all in the nine modules above. Three modules printed `OK (skipped=4)` or `OK (expected failures=1)`, which my summary script did not list as a plain OK: `test_preview_page_034`, `test_slice_100_round2`, `test_bulk_fix_096_edges`. I read their endings.

**These nine are a problem on their own** (a joiner rule the tests no longer meet, an inbox ceiling out of date, a part list out of date, a Frappe module missing). They are not mine, and they would turn CI red. They should be raised as separate tickets. I did not fix them.

## 4. Break-tests: which tests I watched fail for the right reason

Every row: I changed ONE thing in the code, ran the named test, read why it failed, restored the file from a backup copy and compared the bytes. All restores were identical. (Edits were made in this branch's worktree, never `docker cp`, never on another stack.) Commit first: my tests were committed before the first break.

| # | What I broke | Test that went red | Why it said it failed |
|---|---|---|---|
| V1 | the export asks `team_days` for 50 rows | big-set test | `ValidationError: The list changed while the file was being made` (the short-file guard caught it) |
| V1b | 50 rows AND the short-file guard switched off | big-set test | `50 != 2116 : reply says the screen's total` |
| V2 | the safety net left at 2,000 | big-set test | same refusal as V1 |
| V3 | the branch filter not passed on | every-filter test | `2116 != 0` (the other branch's file was not empty) |
| V4 | the chip not passed on | every-filter test | `2116 != 276` |
| V5 | the chosen person not passed on | every-filter test | `2116 != 92` |
| V6 | Group by ignored | every-filter test | rows out of date order |
| V7 | formula guard removed from the writer | my column test and the engineer's AC-39 test | `Record ID was '-E1'` and `('Employee number', '=2+2')` |
| V8 | BOM removed | my bytes test | `b'Rec' != b'\xef\xbb\xbf'` |
| V8b | LF instead of CRLF | my bytes test | `a bare LF` |
| V9 | the role gate always says yes | role-revoked test | `PermissionError not raised` |
| V10 | the company part of the HR scope switched off | shared-branch-name test | `in_b` (company B) appeared in company A's file |
| V11 | `can_export` always true | manager test and the engineer's gate test | `True is not false`, `True != False : central` |
| V12a | audit row written after the file is built | engineer's AC-28 test | `0 != 1` (no row when the file was built) |
| V12b | a failed audit write swallowed | engineer's AC-28 test | `ValidationError not raised` |
| V12c | limit 11 instead of 10 | engineer's two tests and mine | the limit tuple differs; `200 != 429` on the 11th call |
| V12d | payroll number and company sent to every caller | engineer's D4 test | `'employee_number' unexpectedly found` in a manager's reply |
| V12e | audit row keeps the default company | engineer's AC-27 test | `'ALV100 Export Co A' is not false` |
| V12f | the "central" branch switched off | engineer's two AC-78 tests | wrong sentence. **Note:** the caller is still refused, by the generic `standing != "yes"` line. Only the words change. |
| V12g | the Branch part of the HR scope removed (in `hrms/.../access.py`) | engineer's store test and my two | `in_theirs` and `no_branch` appeared in a store login's file; `PermissionError not raised` for a named person |
| V12j | audit row inserted but not committed | engineer's AC-27 test | `0 != 1` after a rollback |
| V13 | HR-role gate removed from `_export_standing` | my role-gate-alone test | the central sentence instead of the no-role sentence |
| V14 | review-right gate removed | my second-gate test | `ValidationError` (the call went down the manager path) |
| V15 | the file copied into Redis | my kept-nothing test | `[b'..|attx_break'] != []` |
| V16 | the file written to `private/files` | my kept-nothing test | files on disk differ |
| J1 | `department` dropped from the Download request | my JS test | 14 checks red |
| J2 | `group` fixed to person | my JS test | Group by date and everything-at-once red |
| J3 | `start` added to the request | my JS test | 14 checks red |
| J4 | the Held chip allowed through | my JS test | held and bulk console checks red |

**Not re-done by me** (the engineer's own break results, which I did not repeat): B1 (a table read in the module), B2 (a 17th column), B3 (swapped identifiers), B8 (92 changed to 93), B10 (POST only removed), B11 to B14 (client wait, BOM check, ALV-619, slot clear). Those tests pass; I have not watched them fail. Label: engineer's claim, not proven by me.

## 5. Acceptance criteria

T = engineer's Python, V = my Python, JE = engineer's JS, JV = my JS. "Proven" means watched failing in section 4.

| AC | Test | Result |
|---|---|---|
| 1, 25, 36, 75 | T structural tests; V `TestNothingIsKept` | pass; AC-75 disk and cache proven (V15, V16). AC-1 and AC-36 engineer-broken only |
| 2 | V every-filter (10 states x 2 orders); T `file_is_the_screens_set` | pass, proven (V3 to V6) |
| 3, 61 | V big-set | pass, proven (V1, V1b, V2) |
| 4 | JE (button reads `total`), V (rows equal `total`), JV (same filters) | pass in parts. **Not one test that drives the pager and the saved file together.** Inferred from both reading `total` |
| 5 | T group test; V (order checked on every combination) | pass, proven (V6) |
| 6 to 15 | T `TestWhoGetsWhat`, V scope edges | pass; scope proven (V12g, V10) |
| 16 | T (line manager, plain employee, central), V (each gate alone) | pass. The "custom role holding submit" caller is covered by stubbing `_may_review`, **not by a real custom role** |
| 17, 18, 76 | T HTTP | pass (engineer-broken B10) |
| 19 | T | pass |
| 20, 29 | T, V HTTP (per user) | pass, proven (V12c). 10 calls pass, the 11th is 429, writes no row |
| 21 | T | pass (engineer-broken B8) |
| 22 | T, V HTTP | pass |
| 23 | V second gate | pass, proven (V14). **The spec's parenthetical, "the endpoint also refuses when the reply's `everybody` is false", is not built** (no `everybody` in `attendance_export.py`). No exposure: both gates run first. P3 |
| 24, 81 | T | pass, proven (V11) |
| 26 | T | pass on this site. Migrate on a site that already has the DocType: **not run** |
| 27 to 34 | T `TestTheAuditRow` | pass, proven (V12a, b, e, j) |
| 35 to 44 | T `TestTheFile`, V bytes | pass, proven (V7, V8, V8b) |
| 45 to 56 | JE | pass in the DOM (56 checks) |
| 57 to 60, 62 | JE | pass (engineer-broken B11, B12) |
| 63 to 69 | JE | pass (engineer-broken B13). AC-69: the existing 096 tests are in the 51 |
| 70 | partly | every `drT` string in the block has a `hi.csv` row, no empty row, placeholders match (I checked all 19 by script). **The pin that the English and Hindi "downloads are logged" lines match the durable row is not written.** P3 |
| 71, 72, 46 | none | **untested control, needs a human** (section 8) |
| 73 | none | **gap: not written**, owner security engineer. P2 |
| 74 | JE (4 checks) | pass |
| 77 | diff stat | pass |
| 78 to 80, 82 | T, JE | pass, proven (V12f for the sentence) |
| 83 to 85 | T | pass |
| 86 | T drift test | pass |

## 6. SEC, PRIV and OPS items

| Item | Proved by | Status |
|---|---|---|
| SEC-1 one source | T ast tests, V every-filter | proven (V3 to V6); the ast tests are engineer-broken |
| SEC-2, SEC-3, SEC-4 scope, empty branch, named person | T, V | proven (V12g, V10) |
| SEC-5 role gate on the server, guest, wrong persona | T, V | proven (V9, V13, V14). The recommendation to add the module to `test_endpoint_guards_045` was not taken; that is a decision for the user |
| SEC-6 POST only | T HTTP | pass (engineer-broken) |
| SEC-7, SEC-8 nothing kept, no `ignore_permissions` on a read | T, V | proven for SEC-7 (V15, V16); SEC-8 by the engineer's line test |
| SEC-9 rate limit | T, V | proven (V12c) |
| SEC-10 date cap | T | pass (engineer-broken) |
| SEC-11 formula guard | T, V | proven (V7) on all 11 text columns |
| SEC-12 exactly the columns | T | pass (engineer-broken B2) |
| PRIV-1 row first, refuse if it cannot be written | T | proven (V12a, V12b, V12j) |
| PRIV-2 no names in the row | T | pass |
| PRIV-3 screen matches record | none | **untested control** (the AC-70 pin) |
| PRIV-4 file name names nobody | T | pass |
| PRIV-5 retention | T (no job named for it) plus my grep of non-test code | inferred: I found no `delete` over this log in app code; the default (no job) is the current decision |
| PRIV-6 customer paragraph | none | **gap** (AC-73) |
| OPS-1, 2, 3, 4, 5, 11, 12, 13, 14, 17, 24 | as above | proven or passing as listed |
| OPS-8 timing | V big-set: 2,117 rows, 0.2 s in-process | measured; DTC-scale 46,000 rows **not checked** |
| OPS-9, 10, 15 (client waits, cut replies) | JE | pass |
| OPS-16 rows and read time in the row | T | pass |
| OPS-18, 22, 23 (release, rollback, rehearsal) | none | not automatable. Human and release step |
| OPS-19 `escape_formula_injection` exists on dev and production images | **not checked**. It exists in the attx image (the test passes). Dev and production images were not touched |
| OPS-20, 21 | I ran the diff stat and both scripts | pass |

## 7. Defects and observations, worst first

No P0, no P1.

| # | Level | What | How to reproduce | Owner |
|---|---|---|---|---|
| 1 | P2 | AC-73 and PRIV-6: the customer paragraph does not exist | read the docs folder | security engineer |
| 2 | P2 | The branch of the code under test is behind `origin/dev` by six commits and no test ran on the merge. `git merge-tree` says clean | `git log 55ed5ed7..origin/dev` | engineer, at the push |
| 3 | P3 | AC-23's second sentence ("also refuses when the reply's `everybody` is false") is not built | search `everybody` in `attendance_export.py` | engineer, or the spec drops the sentence |
| 4 | P3 | AC-70 pin (English and Hindi "downloads are logged" against the row) not written | | engineer / tester |
| 5 | P3 | AC-4 not proven end to end: the pager number and the saved file are never in one test | | accepted by the engineer; inferred fine |
| 6 | P4 | A cell that starts with a line break and then `=` (for example `"\n=1+1"`) becomes ` =1+1` (a leading space), not `'=1+1`. Frappe's guard names six trigger characters and a line feed is not one. The spec (SEC-11) did not ask for this and I inferred Excel does not run a cell with a leading space. **Not tested in Excel.** | `_cell("\n=1+1")` by reading `escape_formula_injection` and `_cell` | engineer, if wanted |
| 7 | P4 | `test_the_flags_and_the_gate_agree...` tests the "custom role holding submit" caller only by stubbing `_may_review` | | accepted simplification |

Observation (not a defect): the "central" refusal is kept by two lines. Removing the first (`if standing == "central"`) still refuses the caller, with the no-role sentence. So that line only controls the words, and the AC-78 test pins the words.

## 8. What a human must still check (cases for a person who has never seen the screen)

How to reach the screen (used in every case): open `https://dev.alvoraa.co/hrms-employee`. Sign in as an **HR Manager** (portal). In the left menu, under **Main**, click **Attendance**. Click the box **Search by name or ID**, then click **Whole team**. The row of chips (Everything, No clock-out, Absent, Short hours...) has the **Download N days** button at its right end. Setup: ask the System Manager for an HR Manager login with a Company permission, and for a period that has attendance on dev (the team's notes say dev has no attendance after August 2026: **not checked**; pick a period in August 2026). Take the screenshot references from the build; none exists yet.

**H1. Phone layout (AC-46).** Who: HR Manager, portal, on a phone, or a desktop browser narrowed to 390 px wide. Steps: 1. Reach the screen. 2. Look under the chips. You should see: the Download button is on its own line, the full width of the screen, at least 44 px tall (about a thumb's height), with the small grey line about logging below it. It is a **Fail if** the button is cut off, narrower than the screen, or the grey line hides it. Why it matters: store HR people use phones. Result: Not run.

**H2. 200% zoom and contrast (AC-71, AC-72).** Who: same. Steps: 1. Press Ctrl and + until the browser says 200%. 2. Reach the screen. 3. Press the Tab key until the Download button has a visible outline. 4. Press Enter. You should see: the button shows "Preparing N days...", then the green "Downloaded: N days" line. The grey line under the chips is readable (not paler than the text next to it). **Fail if** the button is out of reach by keyboard or the grey text is too faint to read. Why: people with low vision, and a keyboard-only person, must be able to download. Result: Not run.

**H3. A real file in Excel (AC-39 to AC-41).** Who: HR Manager. Steps: 1. Reach the screen. 2. Click **Download N days**. 3. Open the saved .csv by double-clicking in Excel. You should see: 16 columns starting Record ID, Employee number; Hindi or Punjabi names readable; an employee number with a leading zero keeps it (for example 00123); no cell opens as a formula. **Fail if** names show as boxes or odd letters, or a cell shows a calculated value. Why: the tests prove the bytes, not what Excel does with them. Result: Not run.

**H4. Hindi wording (G-R4).** Who: System Manager sets the HR Manager's language to Hindi first (ask them how; "Hindi does nothing today" is in the team's notes, not checked here). Steps: reach the screen and read the button, the grey line, the working line and the done line. You should see Hindi that a Hindi reader finds correct. **Fail if** a reader says a line is wrong or cut off. Why: the Hindi is machine-drafted. Result: Not run.

**H5. Audit rows are private to System Manager, on DTC (AC-32).** Who: a DTC user whose role is one of DTC's own roles (DTC is the only tenant with its own permission rows on this log). Desk path: `https://dev.alvoraa.co/app/alvoraa-photo-access-log`. Steps: 1. Sign in as that user. 2. Open the address. You should see: no row whose "What was opened" is "Attendance export". **Fail if** any such row is listed. Why: those rows say who downloaded attendance and when. The test used the install-time permissions only. Result: Not run.

**H6. The "Left early" column on DTC's shifts (D-2).** Ask the System Manager whether DTC's shift types tick the option that marks early exit. If none do, the "Left early" column reads "No" for everyone, and the grey line says so. Result: Not run.

**H7. After the migrate on a site that already has the DocType (OPS-18).** Release step, not a test. After `bench migrate` on dev, open `https://dev.alvoraa.co/app/doctype/Alvoraa%20Photo%20Access%20Log`, field **What was opened**, and confirm **Attendance export** is the last option; then download once and confirm a row appears. **Fail if** the download says it "could not be recorded". Result: Not run.

## 9. Subtract pass

I deleted one weak assertion of my own (a "smaller than or equal" check that could not fail) and one clumsy conditional. I wrote no helper library; my Python file borrows the engineer's `build`, `clear` and `state` instead of making a second fixture. I wrote no test for framework behaviour.

## 10. Housekeeping

- The bench was my own stack. One full-app run was stopped by me after 25 minutes to run two tests; it was started again from the start. A run stopped in the middle can leave a test's committed fixture on the site; I did not check for leftovers. Evidence that something was left: my last big-set test counted 2,147 rows where the first counted 2,117, so about 30 extra Attendance rows exist in the 1 June to 31 August 2026 window on this site that my fixture did not create. I did not trace them. The site is my own throwaway one.
- A work-board row for the run: not added (the stack is mine alone, and the shared board is git-ignored in the shared checkout, which I did not touch).
