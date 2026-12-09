---
slice: 103-attendance-fix-proof-setting
ticket: ALV-635
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-09
tier: 1
read_from: worktree .claude/worktrees/103-proof-setting, branch slice/103-proof-setting, SHA 5b5aa87a. Code read only. Frappe source read in container hrlocal-bench (frappe 988e54f), read only. No site, no data, nothing run against a tenant.
labels: proven = I read the line named. inferred = drawn from what I read, basis given. not checked = I did not look or could not.
---

# 103 · Security and privacy requirements

## Bad news first
1. **Default ON means the release is the switch-on.** Both switches default to 1 (Surbhi, 9 Dec). On migrate, every existing company on every tenant (DTC, Grace, PPJ) starts asking for proof at once (inferred: a Check column added with default 1 fills existing rows; not checked on a copy). The six-month day-fix clean-up is **off** (`expense_evidence.py:206, 906`, proven). So mandatory files pile up with no clock from release day. See ⚠ COMPLIANCE below.
2. **Possible cross-company read of day-fix files, already live since 081 (inferred, not run).** `open_evidence` asks only `frappe.has_permission(parent, "read")` (`expense_evidence.py:676`). Attendance Request has no row-level permission hook in `alvoraa_portal/hooks.py:697-760` or `hrms/hooks.py:139-175` (proven), and the code itself says HR logins hold no User Permissions, so Frappe "answers yes, anybody" (`attendance_correction.py:2203-2207`, proven comment). If that holds, an HR user of company A can open company B's day-fix file by naming the request. This slice makes those files mandatory and adds held-day files, so it widens the exposure. SEC-9 closes it; its first test must show the hole on today's code.
3. **A new company may become impossible to save for anyone but a System Manager (inferred).** `guard_company_settings` compares each setting with the value before save; on a new company "before" is None, and `_norm("1")` differs from `_norm(None)` (`held_day.py:113-133`, proven). With default 1 the guard sees a "change" on insert. HR Managers never have a new company in `permitted_companies`. Covered in SEC-1.
4. **Refusals here are "logged" only in code.** `refuse()` writes the security log, and ALV-391 says every security.log is 0 bytes (memory note, not re-checked). Do not claim "refusals are logged" to a customer until ALV-391 is fixed.

## Threat model (four lines)
1. **Who wants it, cheapest way:** an employee who wants a held day paid without real proof (photo of nothing, or swap the file after it was checked); an over-scoped HR user reading another company's files by request name; a manager who raised or verified a day and then approves it.
2. **Blast radius:** one person's pay day per row; up to 20 rows per bulk press; one tenant's companies if the scope check is missing (point 2 above). Not cross-tenant: each tenant is its own site.
3. **New:** a file collected on held days (new), mandatory where it was optional, a "verified" mark that lets 20 pay-moving approvals go in one press.
4. **How we would find out:** the view log (`Alvoraa Photo Access Log`) and the review stamps on the request. Not from logger lines (point 4).

## Data inventory
| Item | Class | Purpose | Retention | Who may see it |
|---|---|---|---|---|
| Proof file (photo or PDF of gate slip, register, supervisor note) | sensitive (may hold health data or other workers' names by accident) | let the approver check a day that moves pay | day-fix rule: deleted 6 months after leaving, **pass is off**; legal hold spares it (`expense_evidence.py:895-925`, proven) | the employee; whoever may decide it; HR in scope. Nobody else |
| `alvoraa_proof_required` on the request (Check, server-written) | internal | which rule applied at raise time | lives with the request (attendance record) | anyone who may read the request |
| Verified by / on / file id on the request | internal | who checked which file, when; defends a bulk approve in a grievance | lives with the request | approvers and HR in scope. Not shown to the employee when the verifier is HR (PRIV-3) |
| Company switches (2 Check fields) | internal | the company's choice | config | anyone who reads Company |

## Who must NOT see what
- An employee must not see another employee's file, ever (portal or Desk or `/private/files/` URL).
- An HR user must not open, verify or approve a request of a company or branch outside their scope.
- A line manager must not verify or approve a held-day fix (HR only, `attendance_correction.py:1981-1984`, proven).
- The person who raised a request, or whose request it is, must not verify or approve it.
- No file name, URL or file content in any log line, error message, list response or bulk result.

## Abuse cases
| # | Actor and act | Control |
|---|---|---|
| A1 | HR presses "Approve 20 verified" with rows they may not decide (own, raised by them, not yours yet, other company) | SEC-8: every row goes through `decide()` |
| A2 | Approver marks verified without opening the file (direct POST) | SEC-5: server checks the view log, not the browser |
| A3 | Employee (or anyone with write) attaches a second file or swaps it after verify | SEC-7 |
| A4 | Employee sets the verified fields or the proof stamp themselves through `/api/resource` | SEC-2, SEC-6 (read_only protects nothing on save) |
| A5 | Unrelated employee opens another's held-day file | SEC-9 + Frappe's own private-file gate |
| A6 | Employee approves or verifies their own request | SEC-5, SEC-8 (`refuse_own_decision`, raiser rule) |
| A7 | HR of company A opens, verifies or approves company B's request | SEC-5, SEC-8, SEC-9 |
| A8 | Employee raises with someone else's uploaded file id | SEC-4 (`reserve` refuses: not owner, not private, already bound; `expense_evidence.py:515-527`, proven) |

## Requirements
Every test below must be seen failing once for the right reason (break the guard, watch it fail, restore).

**SEC-1 · Who changes the switches.** Add both new fields to `COMPANY_SETTINGS` so `guard_company_settings` covers them on every door. Creating a new company must not count the defaults as a change. *Test:* REST PUT of either switch by an HR Manager of another company is refused; by the company's HR Manager it saves; a user allowed to create a Company can still insert one.

**SEC-2 · The proof stamp is the server's, at raise time.** A `before_insert` hook sets `alvoraa_proof_required` = 1 when the owner is the employee's own user (Frappe forces `owner` = session user on insert, `frappe/model/document.py:804-808`, proven) and that company's switch for the kind (held = `punch_fix.is_punch_fix`) is on. Any value sent by the caller is ignored. A later save may not change it (restore or refuse in `validate`). If the switch cannot be read, stamp 1 (fail closed). There is already a `before_insert` on this DocType (`hooks.py:296-298`); add to the list. *Test:* employee REST insert with the field 0 stores 1; PUT to 0 is refused or reverted; a manager's `raise_for_report` stores 0.

**SEC-3 · No approval without a private file, from any door.** `before_submit` refuses approval when the stamp is 1 and the request has no attached `File` with `is_private = 1`. Decline stays open (it is a `db_set`, not a submit, `attendance_correction.py:2275-2276`, proven). *Test:* Desk/REST submit with no file refused with the S4 sentence; with only a public file refused; decline works; a request with stamp 0 approves with no file.

**SEC-4 · Filing with a file, the held-day path included.** `punch_fix.send` takes `file_id` and uses `reserve` before insert and `attach` after, in the same call, exactly as `raise_correction` does (`attendance_correction.py:1295, 1314`). Both refuse at filing when the stamp would be 1 and no file came. *Test:* another user's file id, a public file and an already-bound file are each refused; after a held-day send the File row has `is_private = 1` and `attached_to_name` = the request (OPS-11).

**SEC-5 · Verify only after looking, only by someone who may decide it today.** New POST endpoint. Before writing, it applies the same gates as `decide()`: submit permission on this document, `_refuse_outside_scope`, `refuse_own_decision`, `not_yours_yet`, still Waiting. Then: exactly one private file is attached (the server reads its id; no file id from the client), and the caller has a view-log row for this request with `viewed_at` on or after that file's `creation`. *Test:* verify with no view row refused; employee on own refused; HR of another company refused; manager on a held day refused; two files attached refused.
*Note for the engineer (inferred):* `log_view` keeps one row per viewer per request per day (`expense_evidence.py:745-751`), so a file replaced later the same day cannot be verified until the next day. That is a safe false denial; changing it is a choice, not a fix.

**SEC-6 · Verified fields are written only by SEC-5's endpoint.** Any other save that changes them is refused. *Test:* employee REST PUT of verified-by = an HR user is refused; HR Desk save of verified-on is refused.

**SEC-7 · A changed file voids the mark, and the history stays.** "Verified" counts only while the request has exactly one private file and its id equals the stored file id. Do not clear the fields when it is void; compare at read and at approval. *Test:* attach a second file in Desk after verify: no tick offered, bulk leaves the row out with the S5 sentence, the three fields still hold the original values.

**SEC-8 · Bulk approve is many single approvals, nothing more.** POST; refuses the whole call above 20 names (server side, not only the screen); each row calls the existing `decide()` in its own savepoint with its own `seen` token for a punch fix; only rows whose mark is valid under SEC-7 (and, until Q3 is answered, verified by the caller). Result per row: request name and one sentence. *Test:* 21 names refused; a batch mixing own, raised-by-me, not-yours-yet, other-company and token-changed rows approves only the clean ones and names each other with its sentence; nothing in the response contains `/private/files`, a file name or the explanation text.

**SEC-9 · Opening a day-fix file asks the company and branch scope too.** In `open_evidence`, for Attendance Request, apply `_refuse_outside_scope` (the rule `decide` uses) after the read check. *Test:* HR Manager of company A calls `open_evidence(kind="dayfix", parent=<company B request>)`: run first on today's code to show what it does (expected: file streamed), then refused after the change. Same user on their own company's request still opens it.

**PRIV-1 · Notice before collection.** Both forms (day-fix, held-day panel) show, above the file buttons, in required and optional mode: who sees it and "Do not attach medical papers here" (agreed 9 Dec). *Test:* the rendered hint precedes the file control in both modes, exact words.

**PRIV-2 · No file details leave the file.** Log lines, `frappe.log_error`, refusal messages, verify and bulk responses carry the request name, rule and actor only. No URL, device file name, content or hash. No thumbnail or preload on the Approvals list. *Test:* capture logs and response bodies across raise, verify, bulk and refusals; assert no `/private/files`, no uploaded file name.

**PRIV-3 · The employee does not see which HR person verified.** Same rule as the filer name (employee sees a manager's name, not HR's, `punch_fix.py:_filer`). `my_requests` and the day sheet do not return verified-by. *Test:* employee's `my_requests` payload has no verified-by key.

**PRIV-4 · The proof file follows the day-fix retention, with legal hold, and no copies.** A held-day proof is a day-fix file (`kind="dayfix"`), so `erase_due_dayfix_files` reaches it when switched on, and `alvoraa_legal_hold` spares it. Verify and bulk store only the file id. *Test:* with the pass switched on in the test, a leaver's held-day proof older than six months is deleted and one under legal hold survives.

## Obligations engaged (from the baseline)
- DPDP Act 2023 s.8(5) security safeguards; Rules 2025 Rule 6(1)(b) access control, (c) logs and review: re-read 6 Dec 2026 (mirror, not gazette). Most duties in force 13 May 2027 (re-checked 23 Nov 2026).
- DPDP minimisation and storage limitation: baseline row last verified 24 Aug 2026, **over 90 days, stale**. Not re-verified in this run. Must be re-checked before anyone quotes it.
- These are the employer's duties (brief §13); we provide the control.

## ⚠ COMPLIANCE (Surbhi with counsel; I am not a lawyer)
- **Default ON with the clean-up OFF.** The release collects mandatory files at every company with no deletion clock, because `alvoraa_dayfix_erase_enabled` is unset. Brief Q9 said "decide first"; with default ON, deciding first means before the release, not before a later switch-on.
- **Two retention statements may disagree for this file.** The code cites counsel, 18 Sep 2026: a day-fix file is deleted six months after the person leaves (`expense_evidence.py:898`). A memory note records counsel on 21 Nov 2026: "attendance and wage records must be kept at least 5 years from the last entry" (note's words, not counsel's document). A held-day proof that released pay may be an attendance record. Which applies?

## Questions
| # | Must / should | Question | Owner | Blocks | Default meanwhile |
|---|---|---|---|---|---|
| Q1 | must | Six months after leaving, or five years from last entry, for a proof that moved pay? | counsel + Surbhi | PRIV-4's period; switch-on | keep files (erase stays off); say so in the Company help line |
| Q2 | must | Ship with both switches ON while Q1 is open, or ship them OFF and switch on per tenant after Q1? | Surbhi | release | **I recommend OFF until Q1 is answered**; her 9 Dec choice stands unless she changes it |
| Q3 | should | May HR bulk-approve a row a manager verified, or only rows HR verified themselves? The prototype shows a manager-verified row in the list | Surbhi | SEC-8 | caller-verified only (fail closed); a change from the prototype needs her yes |
| Q4 | should | "Attach a photo of … the register" invites other workers' names and times. Say "your own line of the register"? | Surbhi | PRIV-1 wording | keep agreed words; flag only |

## Worries (not findings yet)
- **The employee may be able to delete their own proof file** after approval (they own the File row; memory note of 24 Nov says Frappe lets a File's owner delete it). That would destroy the evidence behind a pay decision and get round legal hold. Not checked: File delete rights on this site. Same gap for bills. Check before review.
- `open_evidence` picks one file with `get_value` when several are attached (`expense_evidence.py:680-683`): the approver may view a different file from the one verified. SEC-5 and SEC-7 (exactly one file) contain it.

## What must exist for the controls to be observable
A company with a switch on, an own-raised request made **after** release (older ones carry stamp 0), an attached file, a view-log row, and an HR user of a second company. On DTC today there are none of the first two, so "0 refusals" after release means nothing until real requests arrive.

## Grounding
Real `ignore_permissions=True` calls in the four modules read: 3 (`expense_evidence.py:762, 798`; `held_day.py:492`). None is on a path this slice changes. Not checked: the site-wide count, whitelisted endpoints outside these files, string-built SQL.

## Residual risk
| Risk | Owner | Accepted on |
|---|---|---|
| A photo of nothing passes (no image check, by design) | Surbhi | 9 Dec 2026 (brief §10) |
| Manager-verified rows bulk-approved by HR (if Q3 = yes) | Surbhi | open |
| Files kept with no clock until Q1 | Surbhi + counsel | open |

Subtract pass: removed a File-delete guard requirement (moved to worries until the right is checked), a separate audit table for verify (the three fields and the view log already do it), and a rate limit on bulk (20-row cap and `decide()` gates suffice).
