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

MEASURED_PRESS

## The seven dimensions against the code written

NFR_TABLE

## Security and privacy items to code

SEC_TABLE

## Company rule (her Q7)

Its own commit. Hooks: `permission_query_conditions` and `has_permission` on the joiner row, both in `joiner_joined.py` (`row_query_conditions`, `row_has_permission`). An HR Manager or HR User who is not a System Manager sees only the rows of the companies `permitted_companies` returns, plus the rows they made themselves (a row with no company stays with whoever made it until a System Manager sets one). Everyone else keeps what the role table gave them. Frappe reads a falsy answer from a `has_permission` hook as "refused", so the hook returns True for people it has no opinion on: found by the first run of the test.

Count script: `scripts/joiner_scope_count_189.py`, read-only, prints counts only. Run on `a189-bench` `test_site` only: COUNT_RESULT

**Before this is switched on for a real tenant, run the script there.** It will show how many HR logins have no company at all (nobody to fall back on) and would see no joiner rows. Two older tests (`test_joiner_098_roles.py`) had to give their HR User an employee record for exactly this reason.

## What else moved while I worked

Two commits from others came in at the last fetch (see top). I did not read them in depth: they touch `payroll_slip.py` and a test for it. No conflict is expected; I will rebase and re-run `test_install_hooks_parity` after it.

## Known gaps and shortcuts

GAPS

## Commands run

COMMANDS
