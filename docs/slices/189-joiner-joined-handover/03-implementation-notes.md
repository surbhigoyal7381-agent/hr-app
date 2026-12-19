# Slice 189 (ALV-733): implementation notes

Built in worktree `/Users/mac/hr-app/.claude/worktrees/189-joiner-joined-handover`, branch `slice/189-joiner-joined-handover`, on the local bench `a189-bench` (site `test_site`) only. Nothing was pushed, copied to a server or run on dev or production. Tier 1 (access, personal data, deletion, migrations).

Base: origin/dev `978e7358`. At the last fetch, two commits had come in that I did not touch: `79558560` and `5f8c9159` (both ALV-734, salary-slip paid days: `payroll_slip.py`, `hooks.py` +3 lines, one new test file). No file overlaps with mine except `hooks.py`, which they change in a different place. I have not rebased yet: that is the next step before any push.

## What was built, file by file

Rung of the ladder for each: configuration where it existed, otherwise new code. One new DocType: none. One new file of code: `joiner_joined.py`.

| File | Change | Why this rung |
|---|---|---|
| `alvoraa_joiner_submission.json` | Joining block (agreed date, reporting manager, designation, branch), HR's file and status HTML fields, eight system-owned stamp fields, `gender`, `date_of_birth` | Fields on the existing row. A new DocType would copy data the row already holds |
| `alvoraa_joiner_submission.py` | `JOINER_FIELDS` is 13 (gender, date of birth, not-here reason); date window 0 to 120 days; manager must be Active, of the company, with a working login; system-owned stamps cannot be written by an ordinary save; `onload` returns the Joining status | Controller validation, as the row already does |
| `alvoraa_photo_access_log.json` | Seven new `source` values | The existing append-only log, one row per step |
| `employee_document_type.json` + `employee_documents.py` | `hr_only` Check; HR-only types are not Pending checklist rows | Configuration on a standard-style type |
| `people_settings.py`, `employee_documents_read.py`, `hr_api.py` | HR-only types are not offered in the tick lists, not opened by the person, not in My documents | Same flag, read in the three places that list types |
| `hrms/.../org_structure/settings.py` | Site key `alvoraa_payroll_role` (Q6), access-granting, validated: a missing, broad or unknown role is ignored | Existing settings module, no new screen |
| `joiner_public.py`, `www/joining.html` | The joiner's form asks gender and date of birth; `store_a_file` split out of `upload_invite_file` so HR's upload uses the same checks | One function for both uploads |
| `joiner_login.py` | `make_the_login(press=True)`: fresh 7-day password at the press, account id in the message when the username switch is off (Q2), the HR inviter named as the help contact | Extends the slice 182 function |
| `joiner_to_employee.py` | HR cannot make the Employee by hand while the manager can; HR's three files are copied | Extends slice 082 |
| `joiner_housekeeping.py`, `joiner_invite.py` | A row with a joining date keeps its place when the form's 7-day sign-in ends; the 45/90/75-day clocks count from the joining date; `make_sign_in` refuses until the joining block and CV and offer letter are there | Existing nightly job |
| **`joiner_joined.py` (new)** | The press, Not here yet, Pressed by mistake, Hide, HR's file upload, new date, did not join, retry copy, payroll Done, the Home rows, the HR-only types at migrate, the company rule | The one file where every counted skip of the normal permission check lives |
| `inbox_api.py` | New part `joiners` (Home, bell, nav counts) | Existing part mechanism; `loan_reminders` is the precedent |
| `portal.js`, `home.html`, `panels.css` | The New joiners card, sheets, welcome card | Built as prototype v3, deviations below |
| `alvoraa_joiner_submission.js` | Joining section on the Desk form | HR keeps its form |
| `hooks.py` | `after_migrate` and `after_install` for the HR-only types; company rule hooks (own commit) | Both lists: a new tenant never runs migrate |
| `scripts/joiner_scope_count_189.py` | Read-only count for Q7 | |

## Acceptance criteria

All ACs 1 to 92 are built except those listed under "Gaps". The new ACs 86 to 92 (Pressed by mistake, waiting rows, 120 days, fresh password) are written into `02-functional-spec.md` with traceability rows, as agreed. Tests are in `test_joiner_joined_189.py` (named by AC in the docstrings) and `portal_joiners_189_test.js`.

## Prototype deviations, for her decision

1. **First day** is today only (her earlier decision). The prototype let the manager pick a first day; the sheet says "First day: today".
2. **WhatsApp**: the phone's own share sheet carries the message; without one, the message is copied and WhatsApp opens empty for a paste. No address ever holds the message (the prototype drew a single "Send on WhatsApp" button and did not say how).
3. **Welcome card** names the HR person who invited them and the HR phone, as decided; the prototype named only the manager.
4. **Joining soon** shows 14 days ahead (the prototype), not "no cap" as the spec's recommendation said.
5. **Pressed by mistake? Tell HR** is on both confirmation sheets (her answer on R2). HR's row for it has no dismiss button and goes after 7 days.
6. **Desk**: "Set a new date" and "Mark did not join" are under a "Joining" menu on the form, not loose buttons.

## Press timing (Q1)

Measured on `a189-bench`, `test_site`, with two private files on the row (script: a throwaway timing script, not committed). Seven presses: **median 1.06 s, min 1.05 s, max 1.21 s**. A second run of three presses: median 1.20 s, max 1.58 s. This is the server time of one press, a local machine, no network. I promise no number to her or the manager from this (her Q1): the sheet says "Saving..." and waits. Not measured: a 12-file case, a throttled phone connection.

Home cost of the New joiners part, counted with a spy on `frappe.db.sql`: a plain employee 5 queries and 8 ms, an HR Manager 7 queries and 11 ms, **on a warm cache with no joiner rows on the site**. The first call is cold (196 queries, 320 ms for an employee, 19 for HR), which is the framework filling its caches. The rows are built by one grouped read, not one per joiner, but I did not measure it with 20 or 1,000 rows. That is not checked.

## The seven dimensions against the code written

| Dimension | Verdict | Against the code as written |
|---|---|---|
| Performance | neutral | Press about 1.1 s locally with two files. Home part 5 to 7 queries warm. No new index; the rows read is filtered on status and joining date. 12-file press and 1,000 rows not measured |
| Security | improves | Server checks the caller is the row's current Active reporting manager of that company, under a row lock. Six counted skips of the normal permission check, each in `CEILINGS`. HR-only file types. Password: `no-store`, not in a URL, not logged |
| Reliability | improves | Press is one transaction; a failed copy shows HR a Try again row instead of failing the press. Second press answers "already marked" with no password. A row never sent still expires at day 7 |
| Scalability | neutral | One grouped read per Home build. Waiting rows are read once, then the sign-in date is emptied so tomorrow does not read them again |
| Maintainability | neutral | One new file (`joiner_joined.py`); the rest extends existing functions. Older tests had to change (listed below) because the rules changed on purpose |
| Data integrity | improves | One Employee per joiner, lock plus a re-read. **A bug in my own first draft was caught by an older test:** the joining-date clock used a plain "less than", which Frappe reads as year 1 for an empty date, so it matched every row with no joining date and the nightly job would have erased them. Fixed with `between`, with a test that fails without the fix |
| Compliance / privacy | improves, with gaps | Gender and date of birth are in the erase and retention paths. Reason text is HR-only, 100 letters, erased. The audit row for the press holds no secret. Gaps: counsel's answers C1 to C9 are planned, not built (see below) |

## Security and privacy items to code

| Item | Where it is met |
|---|---|
| SEC-1 only the reporting manager, now | `joiner_joined._row_for_the_manager` |
| SEC-3 named, narrow bypass | six `ignore_permissions` uses, each commented in `joiner_joined.py` and counted in `test_portal_security_010` `CEILINGS` |
| SEC-4 one person, one Employee | `for_update` lock on the row; `joiner_to_employee._leave_it_to_the_manager` |
| SEC-5 second press shows who and when | `joined` returns "already marked", no password |
| SEC-6/7 password shown once, WhatsApp without a URL | `joiner_login.make_the_login(press=True)`; `portal.js` share sheet or copy, `wa.me/` with no `text=` |
| SEC-10 CV, offer letter, interview documents are HR-only | `hr_only` on `Employee Document Type`; HR-only types hidden in the three listing paths |
| SEC-11 HR uploads private and checked like the joiner's | `joiner_public.store_a_file` used by both |
| SEC-12 one company everywhere | `_row_for_the_manager`; the Q7 rule in `row_query_conditions` and `row_has_permission` (own commit) |
| PRIV-1/2 reason, gender, date of birth erased; reason HR-only, 100 letters | `erase` in the controller; `not_here_yet` refuses longer text |
| OPS-14 double press | lock; proven only by a spy on the locked read, not by two real connections (inferred) |
| OPS-15 files private | copies go through `store_a_copy` |
| OPS-37 no promised time | measured above; sheet says "Saving..." |

Not met: AC-67 (the Employee form's onload hiding of HR-only rows on Desk) is not built. OPS-38 (file bytes left after a rolled-back press) is not mitigated.

## Company rule (her Q7)

Its own commit. Hooks: `permission_query_conditions` and `has_permission` on the joiner row, both in `joiner_joined.py` (`row_query_conditions`, `row_has_permission`). An HR Manager or HR User who is not a System Manager sees only the rows of the companies `permitted_companies` returns, plus the rows they made themselves (a row with no company stays with whoever made it until a System Manager sets one). Everyone else keeps what the role table gave them. Frappe reads a falsy answer from a `has_permission` hook as "refused", so the hook returns True for people it has no opinion on: found by the first run of the test.

Count script: `scripts/joiner_scope_count_189.py`, read-only, prints counts only. Run on `a189-bench` `test_site` only: joiner rows 0 (0 with no company); 451 HR Manager or HR User logins (test leftovers); 9 with no company at all; 0 would see fewer rows; 0 would see none. The test site has no joiner rows, so this proves the script runs, not that a real tenant is safe.

**Before this is switched on for a real tenant, run the script there.** It will show how many HR logins have no company at all (nobody to fall back on) and would see no joiner rows. Two older tests (`test_joiner_098_roles.py`) had to give their HR User an employee record for exactly this reason.

## What else moved while I worked

Rebased on origin/dev at `5d22fb45`. Four commits came in: `79558560` and `5f8c9159` (ALV-734, `payroll_slip.py`, three lines in `hooks.py`, a new test file), `542eab26` (ALV-735, loans pay sweep, one existing test edited), `5d22fb45` (a Desk script for Daily Attendance Workings). The rebase had no conflict. `hooks.py` is the one shared file: their three lines and my nine are in different places and both survive (`test_install_hooks_parity` 4 OK, `test_alv734_slip_submit_paid_days` 10 OK after the rebase).

Other sessions committed to my branch: `722c02be` (a one-page counsel message), the privacy-notice draft, counsel answer notes, and `b2b0a094` (a line in `00-impact-analysis.md` saying she approved the counsel plan). I left all of them alone. Head of the branch after the rebase: `e16ba190`.

## Known gaps and shortcuts

- **Counsel's answers C1 to C9 are not built.** The plan is in `00-impact-analysis.md` ("Delta for counsel's answers"). The coordinator relayed that she approved it (also a commit on this branch, `b2b0a094`). I did not take that as her approval, because it came from another agent, and the plan includes deleting personal data. **Needs her own word before I build.** (acceptable: nothing is lost, work waits)
- AC-67 not built (see above). temporary debt.
- Two-connection race proven by a spy only. acceptable simplification, inferred not proven.
- OPS-38 orphan bytes after a rolled-back press. temporary debt.
- First day is today only; "Joining soon" 14 days; HR's "mistake" row has no dismiss. intentional trade-off (prototype deviations above).
- Q5 clashes on production tenants not checked (none on `test_site`). Before switch-on, run the check on each real tenant.
- `ruff format` not applied to hrms files. The repo-wide `ruff` run shows 1,609 errors that were there before; `--select F` is clean on my joiner files.
- Press time with 12 files and with 1,000 joiner rows on Home not measured.
- Privacy notice: a draft exists (`10-privacy-notice-draft.md`); it has not been given to anyone and is not code.

## Commands run

All on `a189-bench`, `test_site`, one run at a time. Counts are tests run and the result of the last run of each module after my fixes:

| Module | Result |
|---|---|
| `test_joiner_joined_189` (mine) | 33 OK |
| `test_joiner_078` | 55 OK |
| `test_joiner_079` | 92 run: all OK except one that I fixed afterwards; the `TestTwoClocks` class re-run 7 OK. I did not re-run the whole module after that last fix. One error in the earlier full run was a leftover user from a dead run, removed |
| `test_joiner_098_files` | 17 OK |
| `test_joiner_098_roles` | 30 OK |
| `test_joiner_098b` | 25 OK |
| `test_joiner_end_sign_in_alv590` | 4 OK |
| `test_joiner_guard_alv396_399` | 15 OK |
| `test_joiner_handover_182` | 70 OK |
| `test_joiner_message_alv428` | 11 OK |
| `test_joiner_sign_in_alv394` | 29 OK |
| `test_joiner_sign_out_alv422` | 13 OK |
| `test_joiner_to_employee_082` | 33 OK |
| `test_joiner_words_305` | 2 OK |
| `test_notices_076` | 30 OK |
| `test_home_076` | 6 and 18 OK |
| `test_loan_reminders_inbox_175` | 10 OK |
| `test_goal_checkins` | 49 and 6 OK |
| `test_portal_security_010` ceiling case | 1 OK |
| `test_install_hooks_parity` (after rebase) | 4 OK |
| `test_alv734_slip_submit_paid_days` (came in with the rebase) | 10 OK |
| DOM: `portal_joiners_189_test.js` | 23 pass; `portal_home_076_test.js` 91 pass; full runner 67 tests, all pass after one stub fix. Not re-run after the rebase (no JS file changed by the rebase) |

Break-tests (commit first, undo, watch that test fail, restore): manager check, row lock, server date, `make_sign_in` enforcement, company rule (list and open), DOM double press, DOM Pending chip, and the joining-date clock fix. Not break-tested: the new `TestGenderAndBirthDate` and `TestErase` tests, and the clock test `test_a_waiting_row_survives_the_backstop...`. Say so honestly: those three are green but not shown to fail.

Static: `check_app_integrity.py` OK (1320 checks), `check_api_paths.py --max 0`, `check_tracked_keys.py`, `check_portal_handlers.js`, `check_portal_trays.js --static`, `check_undefined_js.js`, `check_design_system.py` OK; `joining.html` 48,830 bytes (gate 49,152).

Older tests I changed on purpose (each has a comment saying why): `test_joiner_078` (key off the list, 13 fields, document clock count, HR files, hired-row erase), `test_joiner_079` (gender and date of birth asked, HR's two files, joining-date clock, expiry with a date), `test_joiner_098_files`, `test_joiner_098_roles`, `test_joiner_end_sign_in_alv590`, `test_joiner_handover_182`, `test_joiner_to_employee_082` (HR users need a company, rows need a company: her Q7), `test_notices_076`, `test_home_076`, `test_loan_reminders_inbox_175` (one more inbox part), `joiner_login_182_test.js` (stub). Two changes are product findings: HR's CV and offer letter must not count as the joiner's own files (`_all_files` and `_my_files`), and the joining-date clock bug above.
