# ALV-636 and ALV-641: implementation notes

Worktree `/Users/mac/hr-app/.claude/worktrees/alv-636-641`, branch `slice/alv-636-641`, built on `origin/dev` `c5c3eb8ba` (nothing came in from others when fetched; no other work-board row is in `expense_evidence.py`; attendance-export and punch-fix-simplify rows are in `attendance_correction.py`, in other areas). **Local only. Nothing pushed.** Surbhi's approval, in her own words as quoted by the coordinator, is in section 12 of 00.

## What was built (rung: customisation, no new DocType, no migration)

| File | Change | Why |
|---|---|---|
| `alvoraa_portal/attendance_correction.py` | `_scope_conditions(user=None)`; session user when omitted | A permission hook is asked about other users. The 4 existing callers pass nothing (grep count: 4). |
| `alvoraa_portal/expense_evidence.py` | `scope_has_permission`, `scope_query_conditions`; inline scope block in `open_evidence` deleted | One rule on the parent closes the record, the list, the File doors and the bill route. |
| `alvoraa_portal/hooks.py` | 2 `has_permission` and 2 `permission_query_conditions` entries | Registration. |
| `hrms/alvoraa_employee_documents/employee_documents.py` | File hook refuses `write` and `delete` for non-HR when the file's STORED parent is a submitted Attendance Request or Expense Claim | ALV-641, and the proven PUT move. Reads the stored row because a move arrives with the new parent already set. |
| `alvoraa_portal/tests/test_proof_file_guards_alv636.py` | 11 tests | Names both bugs. |

## Proof

- Over real HTTP on e2e603 (after the change): HR of A got 403 on B's request, file, claim, `frappe.client.get`, `/private/files`, `download_file`, both `open_evidence` kinds, and 0 rows in both lists. HR of B got 200 and 3 and 1 rows. Employee B: DELETE and PUT-move on a submitted proof 403, DELETE of the submitted bill 403, `hrms.api.delete_attachment` on a submitted proof 403; on a draft, PUT 200 and DELETE 202. Scripts: scratchpad `alv636/http_after.sh`, `setup2.py`.
- New module: 11 tests OK. Break-tests (committed first, broken, watched fail, restored): has_permission always True (fail), list filter off (fail, inferred to be the list line), proof guard off (2 tests fail), move reads incoming parent (fail), guard locks drafts (fail), HR not let through (fail). Administrator not let through: did NOT fail, because Frappe never asks hooks about Administrator; that assertion was removed and the job test relies on `_delete_files_of` really deleting.
- Neighbour suites (one at a time on e2e603, mounted on this worktree): see the table below, filled as they finish.

| Module | Result |
|---|---|
| test_proof_file_guards_alv636 | 11 OK |
| test_attendance_correction | 19 OK |
| test_punch_fix_087 | 134 OK |
| test_punch_fix_087_proof | 11 OK |
| test_bulk_fix_096 / _edges / _qa | 44 OK / 16 OK (1 expected failure) / 21 OK |
| test_approvals_099 / _http_099 / _personas_099 / test_shift_decide_099 | 26 / 16 / 2 / 22, all OK |
| test_attendance_proof_103 / _b / _c | 27 / 24 / 11, all OK |
| test_expense_evidence_081 | 51 run, **1 error**: "Your company needs proof for this fix", a proof-setting fixture problem. **Same error with my four source files put back to the merge-base**, so it is not from this change (proven on e2e603). |
| test_evidence_and_updates, test_expense_and_scoping | 8 OK, 8 OK |
| test_attendance_doors_085, test_picker_scope_349 | 16 OK, 5 OK |
| test_held_team_086 / _proof | 33 OK / 11 OK |
| test_portal_security_010 | 5 OK |
| hrms test_attendance_request_access_048, hrms test_employee_documents | **Could not run on e2e603**: setUp refuses an "Alvoraa Joiner" role. Same refusal with my files at the merge-base (checked for test_employee_documents; the 048 module shows the same message). So the old tests of the File hook's other rules were NOT exercised; my module covers the new rule only. Not checked: they on a clean site. |

- Static checks: api_paths, app_integrity (1195 checks), no_demo_passwords, brand_spelling, min_app_version, email_template_overrides, design_system, nginx_conf: pass. `check_scope_traps`: fails on host Python 3.9 (cannot parse an upstream file), passes under the container's Python 3.14. Not run: `run_dom_tests.js` (no JavaScript changed).

## Affected screens (grep, labelled)

- `alvoraa_goals`: no reference to either doctype (proven by grep).
- Permission-applied reads that change, only for an HR-role login out of scope or with no scope: Desk and REST lists; `hrms/api/__init__.py` lines 230 and 533 (mobile lists); `inbox_api.py` Expense Claim list and counts (an HR Manager who is also a claim's approver in another company loses it from the Inbox); `own_record_permission._counts_as` (a diagnostic).
- Unaffected: code using `get_all` or raw SQL (reports `punch_fixes_this_month`, `unpaid_expense_claim`, portal screens), and everything the schedulers run (Administrator is skipped by Frappe before hooks and returns early in both functions). Non-HR roles get no narrowing (inferred from the helper; the test checks an Accounts User at the function level).
- `hrms/api/__init__.py:782` `delete_attachment` could delete a proof by name; now refused on a submitted parent (proven over HTTP).
- **Sharing (corrected, architect F3 / security N5):** a share of the PARENT record (Attendance Request or Expense Claim) DOES override our scope rule, because Frappe re-grants a document that is shared with the user. Only a share of the File itself is refused for an out-of-scope HR login.
- HR User (not HR Manager) is not in the File hook's `HR_ROLES`, so an HR User who owns a proof is treated as non-HR for the delete/write rule. Existing behaviour of that hook.

## Open

- Run the two hrms modules on a clean site.
- e2e603 was recreated with this worktree mounted; the old container is stopped and renamed `e2e603-bench-103`.
- Decision 2: HR logins with no Company permission and no active Employee record read nothing. The read-only script `logins_losing_rows.py` is in the scratchpad; not run on dev or production. On e2e603 (a test site full of fixtures) it found 6 such logins and 463 narrowed to one company.
- Performance cost of the extra queries was not measured.


## Review round (10 Dec 2026): fixes after the architect (05) and security (06) reviews

Rebased onto `origin/dev`; 9 commits came in (ALV-625/626/627: advance-loans deduction, Positions field list; files `advance_loans.py`, `hr_api.py`, `employee_advance_loans.js`, `portal.js`, `hi.csv`, three new tests, docs). None of my four source files were touched by them; I read the `hr_api.py` diff only.

| Finding | Fix | Test |
|---|---|---|
| Architect F1: HR-role claim approver outside their scope loses the claim | `scope_has_permission` and `scope_query_conditions` let `Expense Claim.expense_approver == user` through | `test_alv636_the_claims_own_approver_outside_their_scope_still_reads_lists_and_decides_it` (reads, lists, `decide_expense` approves; a claim naming someone else stays refused) |
| Security N1: File list shows B's proof rows | `file_query_conditions` registered in `permission_query_conditions` for File, using the parents' scope as a sub-select; other Files unchanged | `test_alv636_n1_hr_of_another_company_does_not_list_the_proof_file_rows` (File list and `hrms.api.get_attachments`) |
| Security N2: employee adds a file to a submitted parent | File hook refuses `create` too, using the parent named on the new file | `test_alv641_n2_...` (draft, HR and parentless file still allowed) |
| Architect F3 / security N5: share note wrong | corrected above in the affected-screens list | n/a |

Break-tests (committed first; broken; watched fail; restored): approver pass-through off for the record (fail), for the list (fail), File list filter off (`Lists differ`), create not blocked (`True is not false`).

Re-run after the fixes, on e2e603 mounted on this worktree: my module 14 OK; test_attendance_correction 19 OK; test_evidence_and_updates 8 OK; test_expense_and_scoping 8 OK; test_approvals_099 26, _http 16, _personas 2, test_shift_decide_099 22, all OK; test_attendance_proof_103 27 OK, _b 24 OK; test_expense_evidence_081 51 run, 1 error.

**081, proven to be site state, not this change:** the failing test switches the proof rule off on the first company on the site ("ALV349 Other Company"), but its employee `e081.me` belongs to "G066 Plain Co", where both proof switches are 1. With that company's two switches set to 0 the test passes; they were put back to 1 afterwards. It also fails with my files at the merge-base.

Still not run: the two hrms modules (setup refuses an "Alvoraa Joiner" role on e2e603), 103_c and the rest of the earlier list (they passed before these fixes; not re-run). N3 (Unpaid Expense Claim report) and N4 (HR delete under legal hold) are out of scope and ticketed by the coordinator.

## Review round 2 (10 Dec 2026): the approver self-naming Blocker

**Fault (reviewer, proven by them):** `scope_has_permission` read `expense_approver` from the document passed in. A PUT arrives with the new value already set, so an HR login could name itself approver on another company's draft claim, pass its own write check, and then read the claim and its bill.

**Fix** (`86dcf0c52`): the pass-through reads the STORED approver with `frappe.db.get_value("Expense Claim", name, "expense_approver")`. A claim with no name yet gets no pass. The list filter already compares the stored column in SQL (read, unchanged).

**Test:** `test_alv636_round2_hr_cannot_name_itself_approver_to_get_past_the_scope` (write refused, stored approver unchanged, record read refused, `open_evidence` bill refused, new claim gets no pass). Break-test: reading the incoming value again made it fail (`True is not false`); restored. The round-1 real-approver test is unchanged and still passes.

**Over real HTTP on e2e603** (HR login of company A, a company-B draft claim with a bill): PUT itself as approver 403, stored approver still empty; GET 403; `open_evidence` bill 403.

**Re-run:** my module 15 OK; test_expense_and_scoping 8 OK; test_evidence_and_updates 8 OK; test_approvals_099 26, _http 16, _personas 2, test_shift_decide_099 22, all OK. ci.yml static checks pass (scope_traps under the container's Python 3.14; not run: run_dom_tests.js, no JavaScript changed).
