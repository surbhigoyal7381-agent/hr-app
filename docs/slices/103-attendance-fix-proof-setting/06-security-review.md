---
slice: 103-attendance-fix-proof-setting
ticket: ALV-635
artifact: 06-security-review
author: hrms-security-privacy-engineer
date: 2026-12-09
tier: 1
read_from: worktree .claude/worktrees/103-proof-setting, branch slice/103-proof-setting, HEAD 19c489858; diff `git diff origin/dev...HEAD` (origin/dev fetched 9 Dec). Code read only. Nothing run, no container, no site, no tenant data.
frappe_source: I did not open the bench container (brief: no containers). Frappe behaviour below marked "Frappe 16.22 copy" was read in a local Frappe 16.22.0 checkout outside this repo. CI pins version-16, but that copy is not proven to be the bench's exact build. Treat those lines as inference.
labels: proven = I read the line named. inferred = drawn from what I read, basis given. not checked = I did not look or could not.
---

# 103 · Security review

## Conflict of interest
**I wrote 01c (SEC-1 to SEC-9, PRIV-1 to PRIV-4), so I am checking the code against my own requirements.** I did not write the code or the tests. Two of the findings below (M1, M2) are things my requirements did not ask for. Please have someone else check whether 01c itself missed anything else.

## Verdict
**No Blocker from this slice's code.** All 13 requirements are in the code. 10 are met, 3 are partial (the gaps are in the tests or a side door, not in the main control), 0 are not met.

**Two Major findings need Surbhi's decision before `main`.** Neither was introduced by this diff. Both are made worse by it, because proof is ON by default from release day:
- **M1.** An HR login can open another company's Attendance Request in Desk and download its proof file. SEC-9 closed the portal door only.
- **M2.** An employee can delete their own proof file after it was approved. That removes the evidence behind a pay decision, and it gets round legal hold.

**⚠ COMPLIANCE is still open.** Proof is ON for every company from release day, and the six-month clean-up is OFF. Counsel's two retention answers (six months after leaving, or five years from the last entry) still disagree for this file. Nothing in this diff changes that.

## Requirements

| ID | Status | How the code does it (proven) | Test that proves it |
|---|---|---|---|
| SEC-1 · who changes the switches | **Met** | Both switches are in `COMPANY_SETTINGS` (`held_day.py:31`). On a new company the guard compares against `COMPANY_DEFAULTS`, not None (`held_day.py:156`), so creating a company with the defaults is not counted as a change. | `test_ac2_only_hr_manager_of_that_company_or_system_manager_changes_them` (an HR Manager of the other company is refused, this company's HR Manager may save). `test_ac9_the_default_is_the_baseline_for_a_new_company` (calls the guard as a non-System-Manager: defaults pass, 0 is refused; this break test was seen failing, 03 notes). Gap: no test inserts a whole Company as a non-System-Manager. The guard test covers the logic. |
| SEC-2 · the server writes the stamp when the request is raised | **Met** | `stamp_proof_required` (`attendance_proof.py:57-74`) is the first `before_insert` hook (`hooks.py:303`). It sets 0 first and ignores whatever the caller sent. It sets 1 only when the owner is the employee's own user and their company's switch is on. If anything fails, it sets 1. `guard_proof_fields` (`attendance_proof.py:86-98`, `hooks.py:286`, last in the validate list) refuses any save that changes the stamp. Owner is forced to the session user before `before_insert` runs (01c: `document.py:804-808` on the bench build; Frappe 16.22 copy `document.py:455` before `:460`), so a caller cannot send a fake owner to get 0. | `test_ac22` (a caller's 0 is stored as 1), `test_ac24` (all four switch combinations), `test_ac25` (company is read from the Employee), `test_ac26` (a failed read sets 1), `test_ac27` (a hand change is refused), `test_ac39_ac41` (a manager's raise gets 0; break test seen failing). |
| SEC-3 · no approval without a private file, from any door | **Met** | `require_proof_before_approval` (`attendance_proof.py:115-118`, `hooks.py:295`) runs before submit and counts only private files. Decline uses `db_set`, so it never reaches this check. | `test_ac28` (portal and Desk submit both refused; a public file alone is refused; one private file approves; break test seen failing), `test_ac29` (decline works), `test_ac30` (a request with stamp 0 approves with no file), `test_ac31` (unticking the switch later does not free an already-stamped request). |
| SEC-4 · a file is required when filing, held-day path included | **Met** | `raise_correction` refuses with no file before it claims or creates anything (`attendance_correction.py:1303`). `punch_fix.send` does the same, then `reserve`, then `attach` (`punch_fix.py:804-820`). | `test_ac11`, `test_ac12` (private, bound to the request), `test_ac18` (held-day: refused with no file, bound with one), `test_ac19` (another person's file and an already-bound file are refused; nothing created), `test_ac20`. The public-file refusal is `reserve`'s own rule and is tested in the 081 module, not here. |
| SEC-5 · verify only after looking, only by someone who may decide it today | **Met** | `verify_proof` (`attendance_proof.py:194-228`) runs `decide_gates`, the same function `decide` now calls (`attendance_correction.py:2184`, `:2271`). That covers: submit right (`:2218`), company and branch scope (`:2222`), own record (`:2226`), raiser (`:1993`), punch fix is HR only (`:1997`), still waiting. Then it requires exactly one private file. Then it requires a row in the server's view log for this caller, timed after that file was created (`:213-223`). The file id comes from the server, never the client. No role can create view-log rows (the DocType gives read only, `alvoraa_photo_access_log.json`). Only `log_view` writes them, after `open_evidence` streams the file (`expense_evidence.py:706`). | `test_ac49_refused_and_nothing_written` (no view, no file, two files, the employee's own request, another company's HR; break test seen failing), `test_ac49_a_manager_may_not_verify_a_held_day`, `test_ac53` (a file replaced after the view is refused). |
| SEC-6 · only `verify_proof` writes the verified fields | **Met** | `stamp_proof_required` clears the fields on insert (`:64-65`). `guard_proof_fields` refuses any save that changes them (`:94-98`). `verify_proof` writes them with `db_set`, which skips validate (`:224-226`). | `test_ac22` (sending the fields on insert does nothing), `test_ac27`, `test_ac67` (the employee and HR are both refused, even with `ignore_permissions`). |
| SEC-7 · a changed file voids the mark, and the history stays | **Met** | `_still_verified` (`:145-150`) is worked out each time it is read, in the row state and in bulk (`:302`). Nothing clears the fields. | `test_ac52` (row goes back to "attached"; the three fields keep their values), `test_ac56` (a changed row is left out with its sentence; break test seen failing, 04 round 2). |
| SEC-8 · bulk approve is many single approvals | **Partial** (tests) | POST only. The 21-row cap is checked before duplicate names are removed (`:268`). Each row is `decide_gates`, then the proof checks, then the punch-fix token, then `decide()` itself (`:286-333`), so the raiser rule runs again at submit (`attendance_doors.py:32-44`). Each row gets its own savepoint and commit. The answer has only names and sentences. Q3 was answered by Surbhi on 9 Dec (spec D-2): a row anyone entitled verified may be bulk-approved. So the "caller-verified only" default no longer applies. | `test_ac55` (21 refused), `test_ac56` (changed, decided, gone, unverified), `test_ac56_other_company_and_not_a_name_read_the_same`, `test_ac58` (token), `test_ac60` (`decide` is called for each row), `test_ac44`, `test_ac47`. **Not tested in bulk:** the caller's own request, a row the caller raised, a row still inside the 2-day wait, and AC-57 (HR approving a row a manager verified). In code they are refused by construction through `decide_gates` and `decide`, which have their own tests from earlier slices. |
| SEC-9 · opening a day-fix file also checks company and branch | **Met** for `open_evidence` (but see M1) | `expense_evidence.py:680-689`: for Attendance Request, `_scope_conditions` is asked after the read check and before any file is looked up. It is the same rule `_refuse_outside_scope` uses. | `test_ac42` (other company's HR refused, this company's HR opens), `test_ac43_ac45` (a colleague is refused; the employee opens their own). The 03 break table says that with the check removed, `test_ac42` failed. That is the "show the hole first" proof. |
| PRIV-1 · notice before the file is collected | **Partial** (no automated test) | `portal.js` `evPaint`: the required-mode notice and both optional-mode notices sit before the file controls. All of them say "Do not attach medical papers here." and who can see the file. | Shown by hand in a browser only (04 round 2 journeys 1-2, screenshots 1 and 2). No DOM test checks the position or the words (AC-10/14/15/16 gaps in 04). |
| PRIV-2 · no file details leave the file | **Met** | The new log lines carry the request name and the user (`:227`) or only counts (`:335-338`). Refusal sentences name no file. `to_review` takes the proof columns off each row (test asserts it). `proof_rows` sends a state, not a file id. The new code adds no `frappe.log_error` and no `ignore_permissions`. The portal stores nothing in the browser and builds no file URL (I searched the diff for both). | `test_ac47_ac44` (no `/private`, no file name, URL or hash in the verify or bulk answers; break test seen failing), `test_ac62` (bulk log line has counts only), `test_the_three_row_states_and_no_proof_keys_leak`. Note: `frappe.logger("alvoraa")` lines are written nowhere while `log_level` is unset, so "verify is logged" is true only in the database fields, not in a log. |
| PRIV-3 · the employee does not see which HR person verified | **Partial** | `_shape` removes the four proof keys from every answer the employee gets (`attendance_correction.py:1197-1201`). | `test_ac66` (`my_requests` does not include the verifier), `test_ac12` (the raise answer has no proof keys). **Gap (inferred, not run):** the Employee role has read on Attendance Request (`attendance_request.json`), and the fields have no permlevel. So `GET /api/resource/Attendance Request/<own>` returns `alvoraa_proof_verified_by`. See m1. |
| PRIV-4 · retention and legal hold, no copies | **Met** (but the clean-up is OFF) | A held-day proof is attached to the Attendance Request through the same `reserve`/`attach` path (`punch_fix.py:806, 820`), so `erase_due_dayfix_files` reaches it. Legal hold is filtered out of that pass. Verify keeps only the File id. | `test_ac46` (a leaver's file older than six months is erased; a file under legal hold survives). The test uses an ordinary fix, not a held-day one. Held-day is covered because the pass selects by request, not by kind (inferred from `erase_due_dayfix_files`). |

**Counts: 10 met, 3 partial, 0 not met.**

## Findings

### M1 · Major · P2 — HR of one company can open another company's proof in Desk (cross-company; existed before this slice; this slice adds more files behind it)
- **Who and how:** an HR Manager whose company is A, signed in to Desk. They open `/app/attendance-request/<company B request>` and download the proof file from the form's attachment list. Or they read the request through `/api/resource/Attendance Request/<name>`.
- **Why (proven):** Attendance Request has no `permission_query_conditions` and no `has_permission` hook in either `alvoraa_portal/hooks.py` or `hrms/hrms/hooks.py`. The code itself says HR logins hold no User Permissions, so Frappe answers "yes, anybody" (`attendance_correction.py` comment in `decide_gates`). Frappe's `/private/files/` route gives the file to anyone who can read the parent document. 081-SEC-6 recorded that in `open_evidence`'s docstring; the Frappe 16.22 copy shows it at `file.py:964-969`.
- **What I could not show:** I did not run it. I did not check whether any tenant gives its HR logins User Permissions; DTC has some User Permission rows (memory note), so the answer may differ by tenant. I did not check how many tenants have more than one company, or HR scoped by branch.
- **Lesson 2 applies.** SEC-9 scoped one reader. The Desk form and the REST read are older readers next to it that are not scoped. The rest of the request (explanation, times) is exposed the same way, not just the file.
- **Smallest fix (for a follow-up ticket, not this slice):** add the `_scope_conditions` check for files attached to Attendance Request to the existing `File` has_permission hook (`employee_documents.py:114`). That is one existing hook plus one condition. A full row filter on Attendance Request is a bigger change and needs its own slice.
- **To turn this into a Blocker I would need:** a bench run as HR of company B. Read the request, take the file URL from `docinfo.attachments`, fetch it, and see the bytes come back.

### M2 · Major · P2 — an employee can delete their own proof after approval (decision evidence; gets round legal hold)
- **Who and how:** an employee whose held day was approved and paid on their proof. They call `DELETE /api/resource/File/<file id>`. They have the id: `upload_evidence` returned it to their browser.
- **Why:** our `File` hook allows delete unless the file is an Employee Document copy (`employee_documents.py:124-137`, proven: a proof file reaches `return True`). Frappe's File DocPerm gives the "All" role delete, and the file controller lets the owner do anything (Frappe 16.22 copy `file.json`, `file.py:953`). Frappe's own guard `validate_protected_file` refuses only when the parent DocType has `protect_attached_files` set. Attendance Request does not set it in `attendance_request.json`, and nothing in this repo sets it (proven by grep; property setters on the tenants not checked). Legal hold is checked only by our erase pass, not by a delete.
- **Detection:** Frappe adds an "Attachment Removed" comment to the request (`file.py:247`, Frappe 16.22 copy). So there is a trace. Nobody watches for it.
- **Before approval it is safe:** deleting voids the verified mark and SEC-3 blocks approval (`test_ac56` "gone").
- **Smallest fix:** in the same hook, refuse delete for non-HR users when the file is attached to a submitted Attendance Request (or Expense Claim; bills have the same gap). Do not use `protect_attached_files`: it would also block our own erase pass on submitted requests.
- This answers spec OQ-5: **yes, the employee can delete it** (inferred from code, not run).

### m1 · Minor · P3 — the verifier is visible to the employee through REST
An employee calls `GET /api/resource/Attendance Request/<their request>` and sees `alvoraa_proof_verified_by` (an HR login). This is inferred from stock DocPerm (Employee has read, and the fields have no permlevel). Not run. The portal hides it (PRIV-3). The same door already shows `alvoraa_reviewed_by` after a decision, so the extra exposure is small. Fix if wanted: give the three fields a permlevel. But see the memory note "read_only protects nothing; permlevel resets silently". Low value.

### m2 · Minor · P3 — the file HR verifies may not be the file HR opened
A request holds one public and one private file. The public one is attached by the employee through Desk or `upload_file` with is_private 0 (inferred; Desk access for employees not checked). `open_evidence` picks a file with `get_value` and no `is_private` filter or order (`expense_evidence.py:691-694`), so it may stream the public one. `verify_proof` counts only private files, sees one, and records it as verified (`attendance_proof.py:213-226`). The record then names a file the approver never saw. Smallest fix: in `verify_proof`, require exactly one attachment of any kind, or give `open_evidence` an `is_private = 1` filter for Attendance Request.

### m3 · Minor · P3 — an employee can avoid the ordinary-fix proof rule when a company sets the two switches differently
This only applies when fix = 1 and held = 0 (on release day both are 1, so nobody can do it then). The employee sends a held-day fix (stamp 0). Then, through Desk or REST (Employee has write), they remove the time so it becomes an ordinary request. The stamp stays 0, and HR can approve it with no file. `punch_fix.validate` lets the employee make that change (`punch_fix.py:647-654`: turning a fix into an ordinary request "asks for nothing"). It refuses the other direction, ordinary to held, so the OQ-8 path the spec named is closed (proven at `:651`). Smallest fix: in `guard_proof_fields`, on an edit, raise the stamp when the request's kind now needs it, and never lower it.

### m4 · Minor · P2 (accept in writing) — the disputed-time replacement is never stamped, and no approval is written down
`stamp_proof_required` skips the stamp when `punch_fix_replaces` is set (`attendance_proof.py:66`). That flag is set only inside `_replacement` (`punch_fix.py:1651-1655`), so an employee who disputes a time a manager filed can send a different time with no proof. 03 says "exempt (approved)". 02 does not mention it, and I found no name or date for the approval. The risk is small (a manager already vouched for the day; HR still decides), but it is an exception to the rule. Surbhi should accept it in writing.

### Worries (not findings yet)
- Bulk commits inside `decide()`: the comment at `attendance_proof.py:288` says other code in the path commits. If a row fails after such a commit, `_undo_row` cannot undo the part that was committed. This is a data-integrity worry, not access. I have no concrete case.
- `open_evidence` now refuses a line manager whose report is in a different company. That is a false denial, which is safe. Not checked whether any tenant has such managers.
- Release-day data shape: no request has stamp 1 before release. A count of "0 refusals" after release means nothing until real requests come in (01c).

## Checks the brief asked for

| Check | Result |
|---|---|
| Bulk approve checks each row, raiser rule included | Yes. Each row runs `decide_gates` (raiser at `:1993`) and then `decide()`, which submits; the raiser hook runs again at `attendance_doors.py:42`. Not tested in bulk (SEC-8 partial). |
| Verify only after a view log written by the server | Yes. View rows cannot be created through REST (DocType gives read only); only `open_evidence` → `log_view` writes them, and only after the file has been read for streaming. Administrator is never logged, so Administrator can never verify (a safe refusal). |
| Verified fields cannot be written through REST | Yes, by the validate guard (`test_ac27`, `test_ac67`). |
| SEC-9 on `open_evidence` for Attendance Request | Met; the Desk door is still open (M1). |
| Bills still open under ALV-636 | **Confirmed:** the new scope check is inside `if parent_doctype == REQUEST` (`expense_evidence.py:680`). Expense Claim bills still get only the read check. Not fixed here, as agreed. |
| Creating a new Company is not blocked by the default-1 switches | Yes (`held_day.py:156`, `test_ac9`). A non-System-Manager who creates a company with a switch at 0 is refused; that is expected. |
| No file URL or name in logs or responses | Yes for the new code (PRIV-2). The only file name that leaves the server is the download name in `open_evidence` (`response.filename`), sent to an entitled viewer. That was already so before this slice. |
| Employee deleting own proof after approval | **Yes, they can** (M2). Inferred, not run. |
| New attack surface | Two new whitelisted POST endpoints, both needed. No guest access, no `ignore_permissions`, no raw SQL, no new cache, no copy of the file, no new export. |

## Compliance verification

| Obligation | Status | Source and date |
|---|---|---|
| DPDP Act s.8(5) safeguards; Rules 2025 Rule 6(1)(b) access control, (c) logs | Controls in place for the portal. M1 is a gap in access control. Logs: decisions are recorded in the database; the security log is empty everywhere (ALV-391, memory note, not re-checked) | from 01c; re-read 6 Dec 2026 (mirror, not the gazette); most duties in force 13 May 2027 |
| DPDP minimisation and storage limitation | **Still stale.** Baseline row last verified 24 Aug 2026, more than 90 days ago. I did not re-verify it here. Nobody should quote it until it is re-checked | baseline |
| Retention of a proof that moved pay | **Open (OQ-1).** The code follows counsel of 18 Sep 2026: delete six months after leaving (`expense_evidence.py` erase docstring). The memory note of counsel on 21 Nov 2026 says "attendance and wage records must be kept at least 5 years from the last entry" (the note's words, not counsel's document). I am not a lawyer; which one applies is counsel's call | — |

### ⚠ COMPLIANCE (Surbhi with counsel)
1. **Default ON from release day, with the day-fix erase OFF.** Surbhi chose ON on 9 Dec 2026 (spec D-3), against my 01c Q2 advice. On migrate every company on every tenant starts collecting mandatory proof files. They will be kept with no deletion clock, because `alvoraa_dayfix_erase_enabled` is not set. The amber line on the Company form says so (`held_day.py` field `alvoraa_proof_note`). This is now a known, chosen position. It needs a written acceptance with a date.
2. **Counsel's two retention answers disagree** for this file (above). Until counsel answers, the safe default is to keep the files (erase OFF). That is what ships. The spec's OQ-1 blocks the push to `main`; it does not block the build.
3. Spec OQ-2 (01c Q4): asking for "a photo of the register" invites other workers' names and times onto file. The agreed words were kept, so this is flagged only.

## Residual risk

| Risk | Kind | Owner | Accepted on |
|---|---|---|---|
| A photo of nothing passes (no image check) | intentional trade-off | Surbhi | 9 Dec 2026 (brief §10) |
| HR bulk-approves a row a manager verified, without looking themselves | intentional trade-off | Surbhi | 9 Dec 2026 (spec D-2) |
| Proof ON at every company from release day, files kept with no clock | intentional trade-off, **needs written acceptance** | Surbhi | D-3 9 Dec 2026 for ON; retention acceptance **open** |
| Six months or five years retention (OQ-1) | temporary debt, removed by counsel's answer | Surbhi + counsel | **open** |
| M1: HR can read another company's request and proof in Desk | **dangerous debt, escalate now** (cross-company; existed before this slice) | Surbhi | **open** |
| M2: employee can delete their own approved proof | temporary debt, removed by the File-hook fix | Surbhi | **open** |
| m4: disputed-time replacement needs no proof | acceptable simplification, needs her written yes | Surbhi | **open** (03 says approved; no name or date found) |
| Refusals not written to any log (ALV-391) | temporary debt, removed by ALV-391 | Surbhi | open (existing ticket) |
| A file replaced the same day cannot be verified until the next day | acceptable simplification (a safe refusal) | Surbhi | spec OQ-7, default "accept" |

## Escalation (M1)
- **Decision needed:** ship 103 with M1 open and track it as a ticket, or fix the File hook first.
- **Context:** this slice makes proof files mandatory and adds held-day files. The cross-company Desk read existed before, for the whole request.
- **Who is affected:** every employee at a tenant with more than one company or with branch-scoped HR. Count not checked.
- **Options:** (a) ship, open a ticket now, fix in the next slice. (b) Add the scope condition to the existing File hook before `main`: one hook, one test, plus a bench demonstration. **I recommend (b) for the file**, and a separate ticket for the request record itself.
- **Risk if it waits:** HR at one company can read another company's day-fix and held-day proofs in Desk. Nothing tells us when it happens: a Desk read writes no view row.
- **Owner:** Surbhi decides; `hrms-fullstack-engineer` for the fix.

## What I could not verify, and the access I would need
- M1, M2, m1, m2 and m3 were not run. To run them I would need a disposable bench site with two companies, an HR login for each, and an employee with REST access.
- The Frappe build on the bench (I used a Frappe 16.22 copy). To check it I need read access to the `hrlocal-bench` or the test stack's `apps/frappe`.
- Whether any tenant gives HR logins User Permissions, or sets `protect_attached_files` on Attendance Request. That needs a read-only query on each tenant's site.
- The migrate result (existing companies set to 1). The engineer reports 10 of 10 on e2e603; I did not re-check it, and it was not run on a copy of a real tenant (OPS-20).

## Subtract pass
I removed a proposed permlevel fix for m1 (low value, and the permlevel reset trap makes it risky). I also removed a rate-limit note on `verify_proof`: the 20-row cap and the per-row gates are enough. I kept M1 and M2 even though neither came from this diff, because both sit directly on the files this slice makes mandatory.

## Coordinator note (9 Dec 2026)
m4 (replacement request exempt from proof): Surbhi approved this on 9 Dec 2026 ("approve with all three recommendations, continue to build"), recorded in 00-impact-analysis.md "Strategy approved", item 1. M1 tracked in ALV-636 (comment of 9 Dec); M2 logged as ALV-641.
