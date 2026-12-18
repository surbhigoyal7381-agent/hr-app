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

The footer is built once per form. Its `refresh()` (called on `render_complete`) un-hides it. `salary_slip_recovery.js` wraps that one method, once, from the `onload` and `refresh` events: no server flag means it adds `hide` and returns (the timeline is not even drawn); a flag means Frappe's own refresh runs, then one line, `text()` only, goes under `.comment-box`. Because the wrapper replaces the un-hide step itself, nothing needs to run "after" it. The file holds no wording and no role rule (tests). `onload` fires before the first `render_form` (`form.js` 440-460), so the wrapper exists before the first `render_complete`. **Not proven:** that no frame draws, and the visual check of the hint (grey, 12 px). Both need a browser.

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
