---
slice: 186-slip-notes-hidden
artifact: 03-implementation-notes
author: hrms-fullstack-engineer
date: 2026-12-18
status: built and tested on the local stack (a176, test_site). Not pushed. Not deployed.
---

# Slice 186 (ALV-708): implementation notes

**Risk tier 1.** Worktree `/Users/mac/hr-app/.claude/worktrees/186-slip-notes-hidden`, branch `slice/186-slip-notes-hidden`, built on `6bd290969` (contains `origin/dev` `201e7e7e3`). Frappe v16.35.0. Labels: **proven** = run or read this session; **not checked** = said plainly.

## 1. The answer first

Built as approved (Q-1 yes, Q-2 yes, Q-3 yes). **38 new tests pass; 7 neighbour test files pass.** Every guard was break-tested (section 5).

**Bad news first:**
- **AC-37 and AC-39 are NOT proven in a browser.** The a176 stack publishes no web port, has no running web server and I hold no login password for it. I did not start one or change the stack. So "no frame, even briefly" has **not** been captured. What is proven: the JS logic in Node, and by reading Frappe 16.35 that the hide happens in the same step as the footer's own un-hide (section 4). **Nothing here says a frame shows. Nothing proves it does not.** This needs the throttled capture on a stack with a web server before dev. I did not use the fallback.
- **I found a wrong claim in the strategy.** 00-impact-analysis section 7 said Frappe's `render_complete` fires after the script's `refresh`. It does not: `frappe.run_serially` runs the script `refresh` in a later promise step (`dom.js` 269-277, `form.js` 630 and 648), so `render_complete` fires first. So the hide cannot sit in `refresh`. I wrapped the footer's own `refresh` instead (section 4). This is better, not worse, but the earlier claim was wrong.
- **One side effect to know about (Follow).** Frappe auto-follows a document its creator saves when that user has "Auto follow documents that you create" on (default 0). For a user who fails the rule (a System Manager with no HR role, a tenant payroll role) creating a Salary Slip, the `validate` refusal would stop the slip save. Default is off. Not tested. Surbhi to decide if she wants the after-insert-delete variant instead.
- **Test-site fact:** a plain employee login on `test_site` has no "Employee = own record" permission until a sign-in writes it. My fixture writes it the way `own_record_permission.sync_user` does. Without it, an employee can open any slip on that site (stock Frappe behaviour, not caused by this slice).

## 2. What I built, file by file

| File | Mechanism | Why |
|---|---|---|
| NEW `alvoraa_portal/alvoraa_portal/slip_notes.py` (about 230 lines) | extend (new code on existing hooks) | the one rule `may_read_notes`; `_scope` shared by the Python and SQL forms; 10 wrappers; `slip_onload`; `clear_comments_copy`; `refuse_follow` |
| `advance_access.py` | extend: 4 existing functions get a Salary Slip branch (names, signatures, Employee Advance branch unchanged) | the Comment and Version hook functions already exist |
| `hooks.py` | 10 `override_whitelisted_methods` entries; `Salary Slip.onload` string becomes a 2-item list; new `on_update` on Comment and Communication; new `Document Follow.validate`. All in existing dicts, one entry per line, with a comment | hot file: edited at the end of each dict only |
| `public/js/salary_slip_recovery.js` | extend (about 25 lines) | hide Activity unless the server flag; draw the hint the server sent |
| NEW `tests/test_slip_notes_186.py` | 38 tests | |

**Ladder:** new code on existing hooks. No DocType, field, setting, patch, job, cache, migrate, fixture. No `bench build` needed (doctype JS is read from the app file; not run by me).

## 3. AC list

| AC | Status |
|---|---|
| 1-10 (rule) | **Proven.** `TestTheRule.test_the_table` (19 rows incl. leaver with a Company permission, System Manager with and without HR, branch HR, no-branch slip), `..._ac10_...` (missing data and a fault answer no, fault logged by slip name) |
| 11-18 (doors, real HTTP, raw body search, positive control) | **Proven** in `TestDoors`. AC-16 uses an Employee record in place of a Leave Application (labelled in the test). AC-13: `doc` as a JSON object or string returns no timeline |
| 19-22 (`_comments`) | **Proven**: Comment and Communication leave the copy empty after the whole save (Frappe writes first, our hook after, proven by the test failing when the hook is off); control doctype keeps its copy; Deleted Document holds no note; employee reads no note via 5 other reads |
| 21 (query count) | **Proven**: `getdoc` runs 16 queries (employee) and 21 (HR) at 21 slips and at 201 slips |
| 23-29 (lists, one row, hooks) | **Proven.** Note: employees and HR Managers cannot read the Comment or Version lists at all on this site (403 before and after); the lists matter for System Manager and Website Manager |
| 30-32 (live room) | 30, 31 **proven**. 32 (Employee Advance room) **not tested**; the wrapper only acts on `Salary Slip`. Real socket **not run** (per spec) |
| 33-34 (follow) | **Proven** (button path and `ignore_permissions` save path). 35: **test_site count is 0** (query run); production is Surbhi's pre-release read |
| 36, 38, 40, 41 | **Proven** (server flag on draft, submitted, cancelled; absent for 4 other logins; JS holds no wording or role rule; no flag means hidden; 181 banner Node tests unchanged and pass) |
| 37, 39 | **Not proven in a browser** (section 1) |
| 42-44 | **Proven** (HR types a note; machine-account re-save posts the held-day note; a batch where one clear fails leaves an Error Log row naming the slip and the other slip finishes; branch HR reads in-branch) |
| 45 | **Proven** for gross and net through `getdoc`. 46 (`get_payslip`, PDF): **not run**; no function the payslip uses was changed (grep: `hr_api.py` has no `_comments` reader) |
| 47, 48 | **Proven** (another's slip returns 403 with no name or amount; line manager gets nothing from getdoc, timeline and the Comment list) |
| 49, 50 | **Proven**: a fault answers no and writes a log line. The "Error Log row" of AC-50 is replaced by the security log line (the change proposed in the strategy). Whether `access.log_refusal` really writes a file line (ALV-391) is **not checked**: my tests patch the call and read its arguments |
| 51 | **Proven**: AST test: no `content`, `data`, `employee_name` or `ignore_permissions` keyword in the new file; one `db.set_value` only |
| 52-55, 57 | Release steps for Surbhi. **Not run by me** |
| 56 | **Done**, table below |

**AC-56, `getdoc` as HR, in one process on `test_site`, 40 calls, 18 Dec 2026, bench a176:** stock `frappe.desk.form.load.getdoc` median 27.3 ms, p95 29.2 ms. Ours median 30.6 ms, p95 33.0 ms. About +3 ms. This is in-process, not over HTTP, and the "before" is Frappe's own function on the same slip, not the old deployed code. Budget (Desk HR p95 1.5 s) is met by a wide margin.

## 4. How "Activity absent" works, and what is not proven

The footer is built once per form. Its `refresh()` (called on `render_complete`) un-hides it. `salary_slip_recovery.js` wraps that one method, once, from the `onload` and `refresh` events: no server flag means it adds `hide` and returns (the timeline is not even drawn); a flag means Frappe's own refresh runs, then one line, `text()` only, goes under `.comment-box`. Because the wrapper replaces the un-hide step itself, nothing needs to run "after" it. The file holds no wording and no role rule (tests). [Corrected in fix round 1, section 11: this sentence was wrong. The script's `onload` is queued and runs AFTER the first `render_complete`, so the wrapper is now put on when the file loads.] **Not proven:** that no frame draws, and the visual check of the hint (grey, 12 px). Both need a browser.

## 5. Break-tests (committed first, one guard undone at a time)

| Guard undone | Tests that failed (that is what each test is for) |
|---|---|
| scrub of `docinfo` | getdoc, get_docinfo, savedocs, cancel/discard replies |
| rule always yes | 12 tests: doors, follow, flag, realtime, the table, SQL equality |
| timeline wrapper check | `ac14_the_activity_readers` |
| realtime wrapper | `ac30_ac31` |
| `_comments` clear | 6: communication, ac19, ac22, both ac43, the clear-fails test |
| follow `validate` | 2 follow tests |
| SQL list clause | `ac23_to_ac25`, SQL equals Python |
| JS hide | `ac40`, the reused-form test |
| onload flag | `ac36`, the 181-banner-beside-flag test |
| one-row Comment permission | **first run: no test failed.** The employee has no Comment read at all, so the hook was never reached. I added System Manager and Website Manager one-row cases; now `ac28` fails |
| one hook path removed | signature-and-path test, dispatcher test |
| own-employee rule | the table, SQL equality |
| leaver Active check | **first run: no test failed**, because `permitted_companies` also blocks a leaver. I gave the fixture leaver a Company permission; now `the_table` fails |

## 6. Neighbour suites (own site, one at a time, real runs)

`test_advance_access_095` 27 OK; `test_advance_qa_095` 49 OK (1 expected failure, as before) + 2 OK; `test_recovery_limit_181` 26 OK (unchanged, includes its Node tests); `test_salary_slip_history_487` 9 OK; `test_portal_security_010` 5 OK; `test_held_slip_085` 1 OK. `scripts/check_app_integrity.py`: 1289 checks OK. `test_held_day_085`: 52 run, 46 pass, 6 fail. All 6 say "the backfill script is not at /home/frappe/frappe-bench/scripts/alv392_held_backfill_grace.py": the a176 stack does not mount `scripts/`. A stack fact, not this slice (the failing tests are the backfill-script tests; none touches notes or comments).

## 7. Seven dimensions, against the code written

| Dimension | Verdict | Evidence |
|---|---|---|
| Performance | Neutral | employee: no extra query (role test fails first). HR `getdoc` +3 ms. Query count identical at 21 and 201 slips |
| Security | Improves | 10 doors + lists + `_comments` + follow; fails closed; no `ignore_permissions` in the new file; 13 break-tests |
| Reliability | Neutral to slightly worse | wrappers sit on every Desk form load; they compare `doctype` first; tests on other doctypes. Follow side effect above |
| Scalability | Neutral | per request, no loop, no job |
| Maintainability | Mixed | one rule, one file; 10 wrappers pinned by signature, HTTP-method, guest flag and "path is ours alone" tests |
| Data integrity | Improves | no stored change except no `_comments` copy; the clear is in the same transaction |
| Compliance / privacy | Improves | employee loses the notes; logs carry user id and slip name only |

## 8. NFR notes

- **Permission points:** `may_read_notes` (Python), `comment_clause`/`version_clause` (SQL), the 4 hook functions, 10 wrappers, `refuse_follow`.
- **Bypass inventory:** 0 `ignore_permissions` in `slip_notes.py`; 1 `frappe.get_all("Employee", ...)` in `_scope` (the asker's own records, never returned); 1 `frappe.db.set_value(..., "_comments", ...)` (no ORM path; Frappe writes this column with raw SQL).
- **Sensitive data:** the notes themselves (held days, reasons). The employee no longer receives them.
- **Not covered (R1 family, unchanged from the strategy):** `assign_to.get`, `share.get_users`, `get_follow_users`, Communication and View Log list reads, @mention, employee comment by API.
- **Old `_comments` values:** `test_site` count 0 (query run). OPS-27 stays a release read.

## 9. What else moved

`git fetch origin dev` shows one new commit, `b11d421a5`, slice 184 documents only (no code, none of my files). I rebase before the final commit; see the report.

## 10. Gaps and shortcuts

| Item | Label |
|---|---|
| AC-37/39 browser capture not done | **Dangerous debt until captured** (it is the one open gate for the employee view) |
| Auto-follow side effect | **Intentional trade-off**, default setting is off |
| AC-32, AC-46 not tested; 181 and others fine | Temporary debt, test engineer |
| Test fixture writes Custom DocPerm copies of Salary Slip on `test_site` (`add_permission`); my role row is removed at the end, the copies of the stock rows stay | Acceptable simplification (test site only) |
| `_clause` for a person who passes at the door but whose slip is unmatched returns rows only for matching slips; a System Manager without HR keeps Comment and Version list access for every other doctype | Intentional (D-3) |


## 11. Fix round 1 (18 Dec 2026): the two P1 defects from 04-test-report

Worktree `.claude/worktrees/186-slip-notes-hidden`, branch `slice/186-slip-notes-hidden`, built on cf6ff3ba8, committed as 440f9d3ae. `origin/dev` fetched first: two commits are ahead of this branch (`206331fbd` slice 098 pin test, `77cec2558` slice 178/180 documents). Neither touches a file of this slice. Not rebased (engineer rebases before push).

**My earlier claim and the correction.** I wrote that `onload` fires before the first `render_complete`. That is wrong in a browser. `ScriptManager.trigger` runs handlers through `frappe.run_serially` (queued), so `onload` and `refresh` run after `render_form` has already fired `render_complete` once. (Read in `script_manager.js` 89-141 and `form.js` 560-650 on Frappe 16.35.) The Node tests had stubs that called `onload` first, so they could not see it.

**D-1 fix (proven in a real browser).** `salary_slip_recovery.js` now wraps `frappe.ui.form.Footer.prototype.refresh` once, when the file loads. A form and its footer only exist after the doctype's script has run, so the wrapper is always there before the first `render_complete`. A footer of any other doctype passes straight through to Frappe's own refresh. The server flag, the wording and the "Activity area absent" design are unchanged; the file still has no role rule and no wording. I removed the per-form `onload` and the call from `refresh` (the 181 banner stays in `refresh`). Rung: configuration/customisation of the existing file, no new file. The Node tests were rebuilt so the footer is created AFTER the file loads and the very first refresh is called with nothing run before it. New tests: other doctypes untouched; loading the file twice wraps once.
Break-test: the old JS put back, 4 of the 11 Node tests fail (ac37, ac40, reused-form, twice). Restored.

**Browser gate re-run (a176 / test_site, headless Chrome over CDP, one sample per animation frame, fresh browser per load = first slip of a page session, made-up people).** 12 of 12 loads pass:

| Load (throttled = 600 ms latency, 120 KB/s, CPU x6) | form shown at | employee: frames with Activity footer / Comment box | HR: frames with footer / hint, hint elements in page |
|---|---|---|---|
| throttled, docstatus 0 | 50.2 s / 51.9 s | 0 of 412 / 0 | 422 / 422, 1 |
| throttled, docstatus 1 | 50.4 s / 50.7 s | 0 of 424 / 0 | 421 / 421, 1 |
| throttled, docstatus 2 | 50.4 s / 51.1 s | 0 of 401 / 0 | 425 / 425, 1 |
| not throttled, docstatus 0 | 1.4 s / 2.0 s | 0 of 266 / 0 | 256 / 256, 1 |
| not throttled, docstatus 1 | 1.4 s / 1.4 s | 0 of 270 / 0 | 270 / 270, 1 |
| not throttled, docstatus 2 | 1.2 s / 1.2 s | 0 of 279 / 0 | 278 / 278, 1 |

Frame by frame: for the employee, no frame from the first one to the last shows the footer, the comment box or an "Activity" heading, and the page has no hint element. For HR, the hint is visible in exactly the frames in which the footer is visible (no frame with the footer and no hint), it is one element, and its text is the server's words. The slow loads are slow because of the throttle (about 50 s to open the form), not because of this change. Not checked: grey and 12 px by eye (the screenshots are in `browser-gate/shots/fixed-*.png`), the 181 banner beside the hint, Hindi, dark theme, a phone-width Desk. The first attempt at the full run stalled after one page (Chrome driver, not the page); a run during which I also ran Python tests on the same site was discarded and the fixture rebuilt; the numbers above come from one clean run.

**D-2 fix (proven by the test going from red to green).** New file `overrides/salary_slip.py`: `AlvoraSalarySlip(SalarySlip).insert` catches one exception, `slip_notes.FollowRefused` (a subclass of `PermissionError`, raised only by `refuse_follow`), puts back the message the refusal added, and returns the slip. Registered in `override_doctype_class` (hooks.py), the same mechanism as the three existing overrides. Why this works: Frappe's `Document.insert` follows the new document as its very last step and returns right after, so the slip is already written and nothing is lost. Why not cheaper: the follow is a bare call inside `Document.insert` with no hook; a doc_event cannot skip it, and a Document Follow validate cannot save quietly. A manual follow (`update_follow`) and any direct save of a follow row still raise with the message (AC-33/34 and `test_a_follow_row_made_with_ignore_permissions_is_refused_too` are green and unchanged). Checked: no other app overrides the Salary Slip class (hrms and india_compliance hooks searched). Break-test: with the override line out of hooks.py, `TestQa186` auto-follow fails with 2 errors (the payroll role and HR's own slip, the same two as the test engineer saw), for `PermissionError: You cannot do this for this salary slip.`; with it back, green. Not checked: the same on a real payroll run (Process Payroll creating slips); the test inserts a slip with validation skipped, as in 04.

**Tests (a176, test_site, one at a time):** see section 12.

**Seven dimensions, after fix round 1.** Performance: neutral (one prototype wrapper, no query). Security: neutral to improves (the employee frame no longer shows; the server side is untouched; the refusal is still there for manual follows). Reliability: improves (a slip save no longer fails for a person who may not read notes). Scalability: neutral. Maintainability: slightly worse (a fourth class override, and a wrapper on a stock client class that must be re-read after a Frappe upgrade; the Node test pins that it wraps at load). Data integrity: neutral. Compliance / privacy: neutral (no new data, no log).

**Subtract pass.** Removed the per-form `onload` hook and its call, and the old per-instance flag. Nothing else could go.

**Open.** The tenant that has "Auto follow documents that you create" on for a payroll role: count on production not checked (AC-35 pre-release read). Prototype-wrapper upgrade risk: re-read `footer.js` on every Frappe upgrade (listed with R1).

## 12. Test runs after fix round 1 (a176, test_site, one at a time, today)

| Module | Result |
|---|---|
| `test_slip_notes_186` | Ran 11 OK (Node batch, 6 browser-file tests among them); Ran 42 OK. 53 in all, including the former red auto-follow test |
| `test_advance_access_095` | Ran 27 OK |
| `test_advance_qa_095` | Ran 49 OK (expected failures=1); Ran 2 OK |
| `test_recovery_limit_181` | Ran 26 OK (the other batch of this module scrolled out of my filter; the first run of the module printed OK as well; the 51-test batch of 04 is **not re-read**) |
| `test_salary_slip_history_487` | Ran 9 OK |
| `test_portal_security_010` | Ran 45 OK; Ran 5 OK |
| `test_held_slip_085` | Ran 1 OK; Ran 7 OK |
| `test_punch_fix_location_alv475` (the other class override of the same kind) | Ran 5 OK |
| `scripts/check_app_integrity.py` | OK - all consistent |
| **Not run** | `test_held_day_085` (needs `scripts/alv392_held_backfill_grace.py` copied in, as in 04); the full alvoraa_portal suite; a real payroll run; the PDF and ESS Pay screen |

Cleaned up: proxy container `t186-proxy` removed, `bench serve` stopped, `gate_fixture.py`, `/tmp/gate186.json` and the serve log removed from a176-bench (the two root-owned scratch files from 04 removed earlier). The a176 containers themselves are untouched. The gate fixture users keep a random password on test_site only.

## 13. Review fix round (18 Dec 2026): 06 blocker B-1 and 05 minors m-1 to m-3

Worktree `/Users/mac/hr-app/.claude/worktrees/186-slip-notes-hidden`, branch `slice/186-slip-notes-hidden`, rebased on `origin/dev` (see "What came in"). Stack a176, site `test_site`. The strategy did not change. Tier 1.

**What changed**

| Finding | Fix | File |
|---|---|---|
| 06 B-1: other names for a wrapped function skip the override | 11 new `override_whitelisted_methods` keys, all pointing at our wrapper: `crm.api.activities.get_docinfo`, `india_compliance.gst_india.utils.get_docinfo`, `india_compliance.gst_india.utils.e_waybill.get_docinfo`, plus 8 in the test modules of frappe and erpnext that import `getdoc`, `get_docinfo` or `savedocs` by name | `hooks.py` |
| 05 m-1 / 06 m-1: HR's slip list stopped updating | the room check refuses only when a name is given | `slip_notes.py` `has_permission` |
| 05 m-2: HR's notes area and hint vanish after Cancel | `cancel` and `discard` wrappers run onload for the slip in the reply (`_restore_onload`). A fault leaves no flag (area stays hidden) and writes one log line by name | `slip_notes.py` |
| 05 m-3 / 06 m-3: a refusal from inside the insert was swallowed | `AlvoraSalarySlip.insert` re-raises when the slip is still `__islocal` | `overrides/salary_slip.py` |
| Prototype parity | "ⓘ" (aria-hidden) before the hint | `salary_slip_recovery.js` |
| 05: timing test cannot fail | `test_ac56_getdoc_timing...` deleted (the number stays recorded in section 3) | tests |

**Beyond the brief (decision for Surbhi):** the 8 test-module names. I proved by running it that `frappe.tests.test_form_load.get_docinfo` answers an employee's own slip with the full note (HTTP 200, canary in the body) on a176. Those modules ship in every bench, so it is a real door, the same as crm. The pin test found all 8 on its first run. The cost is 8 extra lines of hooks that name test files. The alternative would be one `after_request` scrub that covers every URL; that changes the strategy, so I did not do it.

**New and changed tests (53 became 57 test methods in the file)**
- `test_no_installed_app_re_exports_a_wrapped_function_under_a_name_we_do_not_override`: parses the source of every installed app (12 here) and finds every module-level `from <stock module> import <wrapped name>` and every `x = <stock module>.<name>`. Each must be an override key. Positive control: it must find the crm alias.
- `test_b1_the_other_names_of_get_docinfo_give_the_employee_no_timeline`: real HTTP as the employee on their own slip, v1 for every alias in hooks plus the crm path by name, v2 for crm; HR still gets the full timeline by the crm name.
- `test_m1_the_list_room_has_no_name_and_stays_open_to_hr`, `test_m2_cancel_and_discard_replies_carry_the_flag_for_hr_and_for_nobody_else`, `test_m3_a_follow_refusal_from_inside_the_insert_is_not_swallowed` (the other branch is the existing auto-follow test), and the Node hint test now checks the mark and its `aria-hidden`.

**Break-tests** (fix and tests committed first; each break undone with `git checkout -- <file>`)

| Break | Test that failed | Why it failed |
|---|---|---|
| remove all 11 alias keys | pin test | lists the 11 missing names |
| remove only the crm key | b1 HTTP test | the HR held-day note is in the employee's reply |
| (crm key pointed at the stock function, first try) | b1 | failed on the wrong line, so I changed the test to name the crm path itself and re-ran the case above |
| m-1: refuse on empty name again | m-1 test | ERROR, the list-room call is answered 403 so the test cannot read the answer |
| m-2: no `_restore_onload` | m-2 test | HR reply has no flag |
| m-3: always swallow | m-3 test | `FollowRefused not raised` |
| m-3: always re-raise | existing auto-follow test | two of its three subtests error |
| hint: text only, no mark | Node hint test | the stub finds no mark node (a JS error in the test, not a clean assertion; it still goes red) |

**m-2 and the slice 181 banner:** the same change runs the 181 onload too, so the banner data now comes back after Cancel. The 181 JS returns early for a cancelled slip, so nothing more shows on screen. No extra code.

**Seven dimensions, against the code written**
| Dimension | Verdict |
|---|---|
| Performance | neutral. Cancel and discard add one `get_doc` and one onload per call for a slip only; nothing else changes |
| Security | improves: the blocker door and 8 more are closed, and the pin test stops the next one. No wider read anywhere: the list room carries no note text (reviewer and security engineer both checked) |
| Reliability | improves: HR keeps the view after Cancel; no half-written insert on a refusal from inside the insert |
| Scalability | neutral |
| Maintainability | mixed: 11 more hook lines, but a pin test finds new ones instead of a person |
| Data integrity | improves: m-3's half-write path is closed |
| Compliance / privacy | improves: the employee can no longer read HR notes through the crm or india_compliance names |

**Runs on the rebased code** (a176, `test_site`, one module at a time, RQ queues emptied before each): `test_slip_notes_186` 12 + 45 tests OK; `test_recovery_limit_181` 51 + 26 OK; `test_advance_access_095` 27 OK; `test_portal_security_010` 45 + 5 OK; `test_salary_slip_history_487` 9 OK; `test_held_slip_085` 1 + 7 OK. The Node tests are part of the slice file. `scripts/check_app_integrity.py`: 1302 checks OK. `ci_test_part.py --list` (run inside a176; part count 6 as in `ci.yml`): the slice file is in part 6. `scripts/run_dom_tests.js` (needs `npm ci`): not run.

**Left open, for Surbhi:** 06 m-2 (a deleted note is kept in Deleted Document), 06 m-4 and m-5, 05 m-4 (digest not re-checked at send), 05 m-5 (log line unproven). Also the 8 test-module keys above, and the `getdoc` wrapper still drops Frappe's return value (05 nit; not in this round's list).
