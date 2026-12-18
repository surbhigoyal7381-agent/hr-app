---
slice: 177-approval-levels
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-14
status: draft
tier: 1 (who may change attendance; attendance drives pay)
inputs: [00-assessment.md, 01-product-brief.md (brief gate), 01b-ux-design.md (design gate), prototype-v2.html, 07-devops-inputs.md §1-§2]
read_from: worktree 177-approval-levels, branch slice/177-approval-levels at ed3668870. origin/dev is 83be77b17, one commit ahead; that commit touches only payroll_rules.py and one test, so every file read here matches origin/dev.
---

# 177 · Approval levels: security and privacy requirements

**Bottom line.** The design is sound, but it adds a power that does not exist today: a line manager with only the Employee role acts on a report's request. Four things can make it unsafe. All four are fixed by the server, not by the screen:

1. **The existing scope check does not narrow a line manager at all.** For a caller with no HR role, `_scope_conditions` returns None ("no limit"). So the level-1 gate must be its own `reports_to` check (SEC-3).
2. **An employee or a manager can write any unguarded field on a draft request through REST.** The Employee role has `write` on Attendance Request. So every new field needs a server guard, as slice 103 did for proof (SEC-1, SEC-2, SEC-9).
3. **HR's bulk approve trusts any "verified" stamp, whoever wrote it.** So the manager's check must have its own fields (SEC-7, SEC-8).
4. **"Manager only" cannot work as drawn.** A manager's approval is a submit, and line managers cannot submit. Must-know question Q1. Until it is answered, the server refuses that setting (SEC-13).

Nothing here was run. No bench, no tenant, no production. Every "proven" below is a line I read in this worktree.

## 1 · Threat model in four lines

1. **Who wants it, and the cheapest route.** The employee wants a day paid. The cheapest attack is a REST `PUT` on their own draft, setting a "cleared by manager" field or editing the time after the manager cleared it. Next: a skip-level or former manager clearing; an HR person who is also the manager doing both steps; HR skipping managers from Desk.
2. **Blast radius of one mistake.** If level 1 is not gated: every employee-raised request in the tenant, because the non-HR scope is unlimited (proven, below). If the setting is misread: every new request in the tenant (the setting is site-wide). Not cross-tenant: the setting is a per-site Frappe default (inferred from `frappe.db.set_default`, `hr_api.py:3695`).
3. **What becomes possible that was not.** A user with only the Employee role changes the state of somebody else's request. A manager opens a report's proof file and marks it checked. HR can step in on a date that a setting moves.
4. **How we would find out.** Refusals go to `security.log` (`access.py:71-93`), but it rotates after about 2 MB (`access.py:45-50`). So the durable evidence must be the fields on the request itself. If it is only in a log, nobody finds out.

## 2 · What the code does today (the facts the requirements rest on)

| Fact | Label |
|---|---|
| A caller with no HR role gets **no narrowing** from `_scope_conditions`. `permitted_companies` returns `[]` for them, and the function ends `return None`. So `_refuse_outside_scope` lets a line manager through for anyone. | Proven: `access.py:251-252`, `attendance_correction.py:365-372, 375-404` |
| The `has_permission` hook passes every non-HR caller too. | Proven: `expense_evidence.py:727-730` |
| `review_queue_filters` does not narrow a non-HR reviewer (such as a Shift Supervisor) beyond "not their own". | Proven: `attendance_correction.py:1464-1472` |
| The Employee role has read, **write**, create and delete on Attendance Request. There is no `if_owner`. Managers reach their reports' requests through one User Permission per report. | Proven: `hrms/hr/doctype/attendance_request/attendance_request.json` permissions; `manager_scope.py:1-58` |
| `read_only` does not stop a REST save. Slice 103 guards its fields in `validate` for exactly that reason. | Proven: `attendance_proof.py:97-116` |
| `_manager_of` reads the `reports_to` Employee's login **without checking that the manager is Active**. A manager who has left, with a login still enabled, still counts as "the manager". | Proven: `attendance_correction.py:1910-1916`. ERPNext does not disable a leaver's login (role lesson 3; not re-checked here) |
| `_subject` lets a manager open everyone **beneath** them, not just direct reports (`deep=True`). | Proven: `attendance_correction.py:442` |
| `verify_proof` refuses anyone without submit permission, so a line manager cannot verify today. | Proven: `attendance_proof.py:217` |
| `approve_verified` checks only that a "verified by" value exists. It does not check who wrote it. | Proven: `attendance_proof.py:307` |
| A non-HR reviewer (capacity None) is never made to wait. | Proven: `attendance_correction.py:2049-2050` |
| A Desk submit only stamps the status; it knows nothing of levels. | Proven: `attendance_correction.py:257-266` |
| The attendance settings are saved by `set_org_setting`: HR Manager or System Manager, never a store's HR person, closed value list. **No record of who changed what.** The access settings next door do write a Version row per change. | Proven: `hr_api.py:3655-3697`; `settings.py:489-497, 712-722` |
| Neither module calls `ignore_permissions`, and a test enforces it for `attendance_correction`. | Proven: grep, 0 live calls in both; `attendance_correction.py:26`; `tests/test_held_team_086.py:417` |
| `reports_to` is an HR-only field. An employee or a manager cannot change it. | Proven: `employee_field_rights.py:12-14, 53` |
| `frappe.logger("alvoraa")` lines (for example "proof verified") write nowhere, because `log_level` is unset. | **Not checked by me.** Taken from the role brief. Treated as true: no requirement relies on that log |

## 3 · Data inventory

All new values sit on the existing Attendance Request. No new DocType. No copy elsewhere. Field names are for the engineer to choose; the words below describe what each must hold.

| New value | Personal? Class | Purpose | Retention | Who may see it |
|---|---|---|---|---|
| Rule in force when raised (one of: unchanged, HR only, manager then HR, manager only; empty for old rows) | No | Decide who may act; show the rule on the record | Life of the request | Anyone who can read the request |
| Manager step: who cleared or declined, when, in what outcome (cleared, declined, skipped from Desk, manager did not act in N working days, no manager, not needed) and N where it applies | Yes, about the manager's act. Internal | Audit: who vouched for the day | Life of the request | The employee, the employee's manager, HR in scope |
| Manager's proof check: who, when, which file | Yes. Internal | Prove the manager looked before clearing | Life of the request | The manager, HR in scope. **Not the employee on the portal** (as slice 103 PRIV-3, `attendance_correction.py:1218-1222`) |
| Decline reason (140 characters, required) | Yes. **Confidential**: free text about the employee's day. It can carry health or family facts | Tell the employee why; let HR see it | Life of the request | The employee, the manager who declined, the employee's current manager, HR in scope. Nobody else |
| Same-person note ("no other HR person, so one person did both steps") | Yes. Internal | Audit | Life of the request | As the manager step |

**Retention.** The request is an attendance record. Counsel, 21 Nov 2026 (relayed by the founder, unsigned): attendance and wage records "at least 5 years from the last entry (6 to 8 for tax/PF audits)". No purge job exists for Attendance Request today (grep, no retention module touches it), so nothing is deleted early. These fields need no retention rule of their own. The existing legal-hold field on Attendance Request (`hooks.py:940-945`) is not changed.

**This slice collects no new data about a new person**, makes no automated decision, adds no export, no report, no public page, no guest access and no model prompt.

## 4 · Access intent: who must NOT see what

| Thing | Must never reach |
|---|---|
| Decline reason | Colleagues; other managers; a skip-level manager; HR outside their companies or branches; a non-HR reviewer; any bell, email or toast that someone else can read; any log line |
| The proof file | Any list, row, bell or notice. No file name, no URL. Only through `open_evidence`, one tap, logged (`expense_evidence.py:635-706`) |
| Who verified the proof | The employee's own portal answers (103 PRIV-3 stays true) |
| Which managers are slow | Anyone. No count, ranking, grouping or sort by manager, on any screen, bell or report |
| A report's request | Any manager who is not that employee's live, active `reports_to` |

## 5 · Obligations engaged

| Obligation | Source and date checked |
|---|---|
| Who asked, who approved, timestamps, the reason, before and after values must be logged | Counsel, 21 Nov 2026, relayed by the founder (memory `counsel-087-hr-punches-nov21`). Read today |
| A second approver "is not required, but helps where a change triggers overtime" | Same source, same date |
| An employee-requested punch that HR approves unchanged stays off the monthly notice; if HR changes the time, it goes on the notice with HR's reason | Counsel, 27 Nov 2026, relayed by the founder (memory `counsel-employee-requested-punches-nov27`). Read today |
| DPDP Rule 6(1)(b) access control, 6(1)(c) "visibility on the accessing of such personal data, through appropriate logs", 6(1)(e) logs kept "for a period of one year" | Baseline §2, re-read on dpdpa.com (a mirror) on 6 Dec 2026. Within 90 days |
| DPDP accuracy and correction ("an employee-initiated correction request with a routed workflow and an audit trail") | Baseline §2 table, **last verified 24 Aug 2026. Stale (112 days).** I was told to edit no other file, so I did not re-verify or update the baseline in this run. No requirement below depends on that row |

I am not a lawyer. The two counsel notes are relays, not signed letters.

## 6 · Abuse cases

| Actor | What they try | What stops it |
|---|---|---|
| The employee | REST `POST` a new request with "cleared by" already filled, or with rule "HR only" | SEC-1 |
| The employee | REST `PUT` their draft: set the cleared fields, or change "Out 18:05" to "Out 23:30" after the manager cleared it | SEC-2, SEC-9 |
| A curious colleague | Call the clear or decline endpoint, or open the proof, by guessing a request name | SEC-3, SEC-7 |
| A skip-level manager | Clear for someone two levels down (the month view lets them open that person) | SEC-3, SEC-11 |
| A former manager | Clear after `reports_to` moved to someone else | SEC-3 (read live) |
| A manager who has left, login still live | Clear for their old team | SEC-3 (manager must be Active, login enabled) |
| A manager | Clear their own request | SEC-3, SEC-12 (own record, raiser) |
| A manager who is also HR | Clear as manager, then approve as HR | SEC-6 |
| A Shift Supervisor given submit | Approve an uncleared request in the portal or from Desk | SEC-4, SEC-5 |
| HR | Skip the manager from Desk, REST or Data Import, leaving no trace | SEC-5 |
| HR | Bulk-approve rows only the manager checked | SEC-8 |
| HR | Lower the wait to 1 day to take over every waiting request, or switch the rule | SEC-10 (recorded); SEC-1 (rule fixed at raise) |
| HR | Set `reports_to` to themselves, then clear and approve | SEC-6 needs a second HR person; the Employee change history records the edit (Employee tracking: not checked) |
| A store's HR person | Read another store's decline reasons in "Declined by manager" | PRIV-2 |
| A guest | Any of the above while signed out | SEC-12 (no `allow_guest`) |

## 7 · Requirements

Each requirement says how it is tested. "As X" means signed in as that person on a test site; each test names the site it ran on. Every refusal test asserts both the refusal and that nothing was written.

### Security

**SEC-1 · The rule is stamped by the server when a request is created, from every door.**
- In `before_insert`, the server writes the rule. Whatever the caller sent is ignored, and every manager-step and manager-check field is emptied. This is the same shape as `stamp_proof_required` (`attendance_proof.py:66-79`).
- An employee-raised request (owner is the employee's own login) gets the tenant's rule.
- A request raised by the manager (portal, bulk, held-day send, Desk), raised by HR, or a punch fix, gets "HR only".
- No default and no backfill. Old rows stay empty, and empty means today's rule.
- A setting value outside the four is stamped "manager then HR" (the stricter one) and writes one security-log line.
- *Test:* as an employee, REST `POST` a request that sends rule "HR only" and a "cleared by" value: the stored rule is the tenant's and "cleared by" is empty. As a manager, `raise_for_report`: stored "HR only". After migrate on a copy with old rows, those rows are still empty.

**SEC-2 · Nobody writes the new fields by hand.**
- **Changed 17 Dec 2026 (ALV-699, her decision):** the `validate` guard no longer refuses. It puts the STORED value back and the save goes on; a non-empty value that differed leaves one SEC-2 line in the security log. This covers the rule, the manager-step fields and the manager-check fields, from any door. Only the server writes them.
- Only the new level-1 endpoints write them, with `db_set`.
- Slice 103's `guard_proof_fields` stays last in `validate` and is unchanged.
- *Test:* REST `PUT` changing each new field, as the employee, as the manager and as HR Manager: the stored values do not change, and one security-log line per attempt (assert the line is written, not just that `log_refusal` was called; see ALV-391).

**SEC-3 · Only the live, active, direct manager may clear or decline at level 1.**
- The caller must be the login of the employee's `reports_to`, read at the moment of the action, from the database.
- That manager's Employee record must be Active and their User enabled. If not, the employee has "no manager" for this rule, and the request goes to HR.
- The caller is not the employee and not the raiser.
- The request must be: a draft; Waiting; stamped "manager then HR" or "manager only"; raised by the employee; not a punch fix; not already cleared or declined. It is locked for update.
- **This is the scope check.** `_refuse_outside_scope` must not be relied on for managers, because it narrows nothing for them (§2).
- A request name that does not exist gets the same sentence as one outside scope, so names cannot be walked (as `decide`, `attendance_correction.py:2293-2300`).
- POST only. No `ignore_permissions`.
- A decline needs a reason of 1 to 140 characters, checked on the server.
- *Test matrix* (one test each, each must first fail with the gate removed): direct manager clears (ok); skip-level manager refused; a colleague refused; the former manager after `reports_to` changed refused, and the new one allowed; a manager with status Left and an enabled login refused, and the request reads "no manager"; the employee refused; an HR person who is not the manager refused at level 1; an unknown name gets the out-of-scope sentence; an empty or 141-character decline refused.

**SEC-4 · The HR step on a levelled request is HR's, and only once its turn has come.**
- On a request stamped "manager then HR", the portal's `decide` and `approve_verified` let a caller approve only when one of these is true: the clear is still valid; there is no eligible manager (SEC-3); or the wait has passed.
- The caller must hold HR Manager, HR User or System Manager. A non-HR reviewer (for example a Shift Supervisor with submit) is refused on these requests. This is a fail-closed default; see Q2.
- `decide_gates` keeps its existing checks unchanged.
- *Test:* as HR in scope, approve before the clear: refused; after the clear: approved. As a Shift Supervisor with submit, approve a cleared request: refused. Bulk with one uncleared row: that row left out as "not yours yet".

**SEC-5 · Desk, REST and import cannot skip the manager quietly.**
- A `before_submit` rule (all doors, not just the portal) does this. A request stamped with a manager rule, not yet cleared and not past the wait, may be submitted only by a caller holding an HR role. The server then writes the manager step as "skipped, approved from the Desk before the manager acted".
- Anyone else is refused and logged.
- The same hook also runs SEC-6 and SEC-8, so the Desk meets the same rules as the portal.
- *Test:* as a Shift Supervisor with submit, `/api/method/frappe.client.submit` on an uncleared request: refused. As HR Manager, the same call: submitted, and the record says "skipped". Data Import with submit as HR: same "skipped" record.

**SEC-6 · One person never does both steps, unless the server finds nobody else.**
- Whoever cleared a request may not do its HR step, in the portal, in bulk or from Desk.
- The only exception: the server finds no other enabled user who holds HR Manager or HR User and whose scope includes this employee. This is worked out at the moment of the decision, never taken from the request. The record then says so.
- *Test:* a manager who is also HR clears, then approves. With a second HR person in scope: refused. With a second HR person only in another company: allowed, and the record carries the same-person line. With none at all: allowed, same line.

**SEC-7 · The manager's proof check: its own fields, its own gate, the same file route.**
- The manager's check is stored in its own fields (who, when, which file). It is never stored in slice 103's three verified fields.
- The manager marks the check through a level-1 path that runs SEC-3's gates, not `_may_review`.
- The server's view log must show that the manager opened the one private file, through `open_evidence`, after the file was added. This is the same rule as `_opened` (`attendance_proof.py:171-175`).
- "Clear" is refused on the server when the request has a file and no valid manager check; when it is stamped as needing proof and has no file; or when it has more than one file.
- The manager opens the file only through `open_evidence`. No new route, no URL sent to the browser.
- *Test:* as the manager, clear without opening: refused. Open, then verify, then clear: ok. Verify without opening: refused. As a colleague, `open_evidence` on that request: refused and logged. As the manager, opening it writes one view-log row.

**SEC-8 · HR's own check is required on a manager-cleared row. The manager's check never counts as HR's.**
- On a manager-cleared request that has a file, approval needs slice 103's verified fields to be set by an HR user who is not the clearer. Fail-closed default: by the approving user (Q3). They must still be valid (`_still_verified`). This holds in single approve, `approve_verified` and Desk submit.
- *Test:* the manager verifies and clears; HR runs `approve_verified` on that row without verifying: left out as "not marked verified". HR verifies, then approves: ok. Desk submit by HR without HR's check: refused.

**SEC-9 · A clear goes stale when the request changes.**
- Any save of the request after the clear, or any change to its private files, voids the clear and the manager's check. The request goes back to "with your manager". This is derived on the server, in the same way as 103's `_still_verified`, so nobody has to remember to reset anything.
- *Test:* the manager clears. As the employee, REST `PUT` a changed missing time. The row is no longer decidable by HR, and the employee reads "with your manager". Repeat with a second file attached in Desk.

**SEC-10 · The two settings are guarded, range-checked and recorded.**
- The rule and the wait are saved through `set_org_setting` with its existing guard: HR Manager or System Manager, never a store's HR person (`hr_api.py:3655-3660`).
- The rule must be one of four values. The wait must be a whole number from 1 to 10.
- The design-gate rule 6 cross-check (the wait against "how far back an employee can ask", and a window of 0 refused while a manager rule is on) runs on the server on both saves.
- Every real change writes one Version row (who, when, key, old value, new value), as `_set_access_setting` already does (`settings.py:712-722`). The wait is read live (design gate 5), so this row is the only record of when it moved.
- On release the rule is unset, which reads as "unchanged".
- *Test:* as HR User, as a store's HR Manager, and with values 0, 11, "2.5" and an unknown rule: each refused and logged, nothing saved. A real change as HR Manager: one Version row with old and new. Fresh site: the reader returns "unchanged".

**SEC-11 · The manager's list and its count are one scoped reader.**
- A new reader lists only requests that meet all of these: the employee's live, Active `reports_to` is the caller; stamped with a manager rule; raised by the employee; still waiting.
- It never reuses `review_queue_filters`' non-HR branch, which is unscoped (§2).
- The bell count and the Approvals list use this same function (role lesson 2: grep for sibling readers before review).
- The query count is the same for 1 row as for 400.
- *Test:* as a manager with one direct report and one skip-level person: only the direct report's request appears, and the count equals the list. As a manager after `reports_to` moved away: the row is gone.

**SEC-12 · These existing controls carry over unchanged.** Each must still pass its current tests, untouched.
- The raiser cannot decide (`not_yours_yet`, `attendance_correction.py:2023`; `refuse_raiser_submit`, `attendance_doors.py:42`). This now covers clearing too.
- Nobody decides their own record (`refuse_own_submit`, `refuse_own_decision`, `access.py:109-120, 229-235`).
- A punch fix is HR only and has no manager step (`attendance_correction.py:2026-2029`).
- A tenant Workflow on Attendance Request blocks every portal approval (ALV-434, `_refuse_if_workflow_governs`, line 2174). New: it blocks the clear too, with the same sentence, so a clear never leads into a dead end.
- HR scope for deciding (`decide_gates`, `_refuse_outside_scope`); the company check on every door (R5, `attendance_doors.py:47-71`).
- Every write is POST only (ALV-411). No endpoint has `allow_guest`. No `ignore_permissions` in either module (`test_this_module_never_ignores_permissions` stays and is extended to `attendance_proof.py`).
- With the rule "unchanged", behaviour is identical to today.
- *Test:* the existing suites for these modules pass with no test edited. A Workflow-on site refuses a clear.

**SEC-13 · "Manager only" does not ship by widening managers' rights.**
- A manager's approval in "manager only" mode is a submit, and line managers cannot submit (`_may_review`, `attendance_correction.py:303-311`). It must not use `ignore_permissions`. It must not give line managers the submit permission on Attendance Request in general: that would also let them submit from Desk, and open `to_review` and the team page to them.
- Until Q1 is answered, the server refuses saving "manager only", with a plain sentence.
- *Test:* as HR Manager, save "manager only": refused, nothing saved. After Q1 is answered, this test is replaced by the agreed one.

### Privacy

**PRIV-1 · Nothing new is collected or copied.**
- All new values sit on Attendance Request (§3). No new DocType, cache, export, report, public route or model prompt.
- *Test:* the reviewer checks the diff (no new DocType JSON, no new whitelisted export, no `allow_guest`). The fields are created by `install_review_fields` (or its neighbour) with no default.

**PRIV-2 · The decline reason reaches only the people in §4.**
- The employee; the manager who declined; the employee's current manager (they already read their reports' requests through their User Permission); and HR in scope through `review_queue_filters`' HR branch.
- A non-HR reviewer gets no "Declined by manager" group.
- Any bell for a decline goes to the employee only and says the state ("Your manager did not clear your request for Mon 30 Nov"), not the reason. The reason is read on the record.
- *Test over real HTTP* (email is muted, so assert the Notification Log and the response bodies): as a colleague, another manager, a skip-level manager, another store's HR person and a Shift Supervisor, every endpoint the slice touches returns no reason text. As the employee and as in-scope HR, it is there.

**PRIV-3 · Managers are never ranked.**
- No count, sort, group or total by manager on any screen, bell or report. "With managers" rows are ordered by request date and name one manager each, as drawn.
- *Test:* the "With managers" response has no field that groups or counts by manager, and its order follows the request date.

**PRIV-4 · No file names, URLs or verifiers where they do not belong.**
- No file name or URL in any list, row, bell, toast or log.
- The employee's portal answers carry no "verified by" value at either level. **This conflicts with the prototype's record "Proof" line, which shows the employee who verified. See Q4.**
- *Test:* the payloads of `to_review`, the manager list, `my_requests` and `month` contain no `file_name`, `file_url` or `/private/` string. As the employee, they contain no verifier field.

**PRIV-5 · Nothing about a person reaches a log.**
- Refusal lines keep `log_refusal`'s fixed keys (rule, endpoint, doctype, document name, user; `access.py:71-93`). No reason, no times, no employee name, no file name.
- *Test:* the PII-in-logs scanner covers the new code. A unit test captures the security logger during a refused decline and asserts the reason text is absent.

**PRIV-6 · The record answers "who did what, under which rule" a year later, from stored values only.**
- The record view (prototype S6: raised by, rule when raised, manager step, proof, HR step, result) is built only from stored fields. It is never rebuilt from today's `reports_to`, today's setting or today's roles (the same reasoning as `alvoraa_decided_as`, `attendance_correction.py:214-226`).
- "The manager did not act in N working days" stores N on the request when HR steps in.
- *Test:* decide a request. Then change the employee's `reports_to`, change the rule and the wait, and remove the clearer's role. The record lines are word for word the same.

## 8 · What must exist for these controls to be observable

On today's sites the rule is unset, so every new control reads "nothing to do". A test run that finds 0 problems there proves nothing. The test site needs at least:
- an employee whose manager holds only the Employee role and has a login;
- an employee with no `reports_to`;
- a manager whose status is Left but whose login is enabled;
- a manager who is also HR, with a second HR person in scope and one only in another company;
- a skip-level manager;
- a request with one private file, and one with two;
- a Shift Supervisor with submit;
- the rule set to "manager then HR".

On DTC, before switch-on (not reachable from here, so not checked):
- how many active employees have a Left or login-less `reports_to`;
- how many differ between `reports_to` and `leave_approver`;
- whether any HR login is also somebody's manager;
- that the 149 November requests raised as each person's manager (memory, 13 Dec) stamp empty and stay on today's rule.

## 9 · Questions

**Must know**
- **Q1 · How does a manager approve in "manager only" mode?** *My reading:* it must be a submit, and line managers have no submit right. *Options:* (a) give line managers' role submit on Attendance Request (this widens Desk and the HR screens to them; I advise against); (b) a narrow, tested exception in one place that submits as the system after SEC-3's gates (this needs the no-bypass test changed on purpose, and the founder's yes); (c) drop "manager only" for now (DTC needs only "manager then HR"). *Recommendation:* (c), then (b) if a tenant asks. *Blocks:* "manager only". *Owner:* the founder, with the engineer. *Meanwhile:* SEC-13 refuses saving it.
- **Q2 · May a non-HR reviewer (a Shift Supervisor given submit) do the final step on a levelled request?** *My reading:* the founder said "HR then makes the final decision". *Why it matters:* today they decide at once (`attendance_correction.py:2049-2050`). *Meanwhile:* refused on levelled requests only (SEC-4). *Owner:* the founder.

**Should know**
- **Q3 · Must HR's proof check be by the approving HR person, or by any HR person other than the clearer?** *Meanwhile:* the approving person (SEC-8). *Owner:* the founder.
- **Q4 · The prototype's record shows the employee who verified the proof.** Slice 103 PRIV-3 says the employee never receives that. *Meanwhile:* the employee's record shows no Proof line; HR's shows it. *Owner:* the founder.

**Nice to know**
- **Q5 · A manager whose report is in another company.** Today's product already lets a manager act across companies (`_subject`, `attendance_correction.py:442`, has no company check). I have kept that and added no company rule. Count such pairs on DTC before switch-on.

## 10 · ⚠ COMPLIANCE

- **⚠ COMPLIANCE 1 · The manager's clear on the monthly notice.** Already put to counsel (brief gate 6). Owner: the founder, with counsel. Blocks: notice wording only.
- **⚠ COMPLIANCE 2 · A manager's approval with no HR step ("manager only").** Counsel's 27 Nov rule covers a fix that "HR approves unchanged", and the 21 Nov advice was about HR-added punches. Neither says whether a line manager's approval alone is valid evidence for the register and keeps the fix off the notice. Owner: the founder, with counsel. Blocks: switching "manager only" on at any tenant. It does not block "manager then HR".
- **⚠ COMPLIANCE 3 · Baseline staleness (my own item).** The DPDP obligations table was last verified 24 Aug 2026. I could not refresh it in this run (no edits outside this file). Owner: this agent, next run. Blocks: any customer answer that quotes that table.

## 11 · Worries (not findings)

- A line manager can already edit a report's draft request through REST, because the Employee role has `write` and the manager holds a User Permission for the report. SEC-9 stops this from riding on a clear. Whether managers should hold `write` at all is older than this slice. Not tested.
- A store's HR person submitting from Desk is checked by company (R5), not by branch. With SEC-5 in place, Desk is the one way to skip a manager. I did not check whether Frappe's own Branch User Permission closes this on Attendance Request.
- Whether a line manager actually passes `frappe.has_permission(read)` on a report's request (needed by `open_evidence`) rests on `manager_scope` having run for that pair. Not run. If it fails, the manager is refused at "View", which is fail-closed but a dead screen (OPS-4).

## 12 · Residual risk

| Risk | Kind | Who accepts, when |
|---|---|---|
| HR can skip managers from Desk at will. It is recorded per request, but nothing alerts anyone | Intentional trade-off (brief gate 1) | The founder, 14 Dec 2026 |
| A manager's decline is final; the employee's only route is to raise again, inside their filing window | Intentional trade-off (brief decision 5) | The founder, 14 Dec 2026 |
| The wait moves on waiting requests when HR changes it; the Version row (SEC-10) is the only trace | Intentional trade-off (design gate 5) | The founder, 14 Dec 2026 |
| Security-log lines rotate after about 2 MB | Temporary debt; removed by a refusal DocType (as ALV-353 did for exports) | Not accepted yet. Owner: the founder |
| "Manager only" is held back (SEC-13) | Temporary debt; removed by the answer to Q1 | Needs the founder's yes |

## 13 · Subtract pass

I removed:
- a new audit DocType (the fields on the request are enough);
- a company check on the manager (it is not today's rule; moved to Q5);
- a content hash to detect edits (SEC-9 is derived from the save, as 103 does it);
- an alert on Desk skips;
- a separate requirement for notifications (folded into PRIV-2);
- a separate requirement for the Workflow refusal on clear (folded into SEC-12).

I kept 13 SEC and 6 PRIV. Each one answers a named abuse case in §6.

## Founder decisions on the open questions (14 Dec 2026)

- **Q1 "Manager only":** build it. The server approves on the manager's behalf, only for the manager's own direct reports (SEC-3 scope). The setting refuses "Manager only" until counsel confirms that a manager-only approval is valid (⚠ COMPLIANCE 2). "Manager, then HR" (DTC) is not affected.
- **Q2 non-HR final step (Shift Supervisor):** no. Already decided at the brief gate (OPS-19): only HR may give the final approval or skip the manager step.

## Founder answers on the ⚠ COMPLIANCE items (14 Dec 2026, recorded by the business analyst)

Relayed by the coordinator. The counsel confirmation is a relay, not a signed letter, and I am not a lawyer.

- **⚠ COMPLIANCE 1, the monthly notice: answered YES.** The monthly notice (slice 088) also names the manager who cleared the fix, and the date. Built as spec story US-19 (2 points, `02-functional-spec.md` §6.6). Touches `register_notice.sheet_rows`, `rnSheetHtml`, one Hindi string. No new data subject, no new field beyond the three the spec already adds, and the notice's content fingerprint is unchanged. **Catch:** the notice lists only changes somebody other than the employee filed, and a clear exists only on an employee-raised request, so the line has no row to print on today. Put to the founder as OQ-11 (widening it would reverse counsel's 27 Nov line).
- **⚠ COMPLIANCE 2, manager-only approval: answered, valid evidence (counsel confirmed).** **The SEC-13 hold is lifted.** "Manager only" can be saved and switched on after release. The "Founder decisions" line above ("the setting refuses Manager only until counsel confirms") and SEC-13's "until Q1 is answered, the server refuses saving it" and its test are **superseded**: AC-9 now tests that it saves. **Everything else in SEC-13 stays:** no `ignore_permissions` anywhere except one named function, only for the manager's own direct reports, after SEC-3's gates, and no submit right given to line managers. Open under it, not answered by this: whether such a fix stays off the notice (OQ-11).
- ⚠ COMPLIANCE 3 (stale baseline) is unchanged and still the security engineer's.

## Founder decisions on the functional spec's open questions (14 Dec 2026, recorded by the business analyst)

- **Routing (changes SEC-1 and SEC-3 wording):** in "Manager, then HR" every request the **employee** raises goes to the manager first, **punch fixes included**. SEC-1's "a punch fix gets HR only" and SEC-3's "not a punch fix" now apply only to punch fixes raised by a manager or HR. In "Manager only", an employee-raised punch fix (held-day requests included) is stamped "Manager then HR" (slice 087 lets only HR approve it). SEC-4's HR-final-step gate must run before the "Only HR decides a punch fix" clause in `not_yours_yet`.
- **PRIV-4 stands:** no verifier or Proof line for the employee. HR's proof check (SEC-8, Q3) is by the approving HR person. Neutral wording in trail lines.
- **Raise again:** the overlap rule is loosened only for manager-declined and withdrawn requests; an HR decline still blocks.
- **Monthly notice:** only the "Cleared by {manager} · {date}" line is added; the notice's rows stay as today (counsel's 27 Nov line). To revisit with counsel.
- Q5 (cross-company manager): keep today's rule. No new bell for a manager decline.
