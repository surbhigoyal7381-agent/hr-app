# Slice 190 - security and privacy review (ALV-719 items 1-2, ALV-713)

**Reviewer:** `hrms-security-privacy-engineer`, 21 Dec 2026. Risk tier 1.
**What I read:** worktree `/Users/mac/hr-app/.claude/worktrees/190-kra-switch-on-blockers`, branch `slice/190-kra-switch-on-blockers` at c086410d, diff `origin/dev...HEAD` (base e68aa469, 4 source files, 3 test files). For production: `git show origin/main:` (61cca705) and the 20 Dec release commit 2012118b. Frappe source: **v16.35.0**, read from the image `alvoraa-app:dev-52f54cf` (the image the slice was tested on) with `docker run --rm`. I did **not** check that production runs the same Frappe version.
**What I did not do:** run any test, start any stack, touch any site. Every claim below is a code read unless it says otherwise.
**Independence:** I did not write the requirements (the engineer's `00-impact-analysis.md`) or the code. This is the slice review only. It is **not** ALV-719 item 5 (the fresh review of the whole By KRA design); that is still owed.
Labels: **proven** = I read the line this session · **inferred** = follows from lines I read, not run · **not checked**.

## Re-review after round 2 (21 Dec 2026), read this first

**What I read:** diff `c086410d..803ccfc3` on `slice/190-kra-switch-on-blockers` (head 803ccfc3), the "Round 2" section of `03-implementation-notes.md`, `alvoraa_portal/advance_access.py` (Comment hooks), `alvoraa_portal/slip_notes.py` (`_clause`), `hrms/alvoraa_hr_core/access.py` (`employee_in_scope`, `permitted_employee_filters`), the new test file `test_kra_scoring_190_portal_scope.py` (test names and calls only). Frappe source as before (v16.35.0, image `dev-52f54cf`). I ran nothing. One file in the range came from someone else's work: `tests/test_attendance_waiver_188.py` (commit 1fe10e67, slice 188, brought in by the rebase). It does not touch this slice's code.

### Updated verdict

1. **Still no Blocker.** The round-2 lock changes add no bypass. They close three more ways to raise your own score (moving an item into a cycle, a measure with an empty cycle, moving a measure to a different objective).
2. **M1 and M2 are closed for plain HR (HR Manager or HR User without System Manager)**, the case I raised, on every route listed below.
3. **New, P2 (Minor): for an HR login that also holds System Manager, the three portal calls still cross companies.** Desk and REST now say no to that same person for the same comment. So two rules disagree. Details are in R2-1 below. This needs her decision. It does not block the slice.
4. **`advance_access` does not leak and does not lock anyone out** when combined with the new goal-comment scope (proven in code).

### M1 and M2, route by route

| Route | Plain HR of company A, company-B goal | HR + System Manager, Company permission for A only | Evidence |
|---|---|---|---|
| `hr_api.get_employee_goals_for_manager` | **Refused**: `_hr_target_employee` → `employee_in_scope` | **Allowed** (R2-1) | hr_api.py diff at 4093-4095; access.py 322-323 |
| `hr_api.get_goal_comments` | **Refused** | **Allowed** (R2-1) | hr_api.py 3952-3960 |
| `hr_api.add_goal_comment` | **Refused** | **Allowed** (R2-1) | hr_api.py 3920-3928 |
| `/api/resource/Comment`, `frappe.client.get_list("Comment")`, report view, count | No door: plain HR has no Comment role (Frappe gives Comment read to System Manager and Website Manager only) | **Closed**: `_history_query` now applies the goal clause to Comment (permissions.py 368) | proven in code; tested by `..._lists_company_a_goal_comments_only` |
| Opening one Comment (`frappe.client.get`, `get_doc().check_permission`) | No door (no role) | **Refused** for B: `has_review_history_permission` 415-421 now covers Comment on goals | proven; tested (single B comment refused) |
| Goal timeline in Desk (`getdoc` / `get_docinfo` → `add_comments`) | Reads comments with `frappe.get_all`, **after** a read check on the goal (load.py 38, 101). HR of A cannot open B's goal, so cannot see its comments | same | proven in code, not tested |

Tests: 7 in `test_kra_scoring_190_portal_scope.py`, all for plain HR plus one HR + System Manager **Desk/REST** case. **No test calls the portal endpoints as HR + System Manager.** That is why R2-1 was not caught.

### How `advance_access` combines with the goal-comment scope

What the code does (proven, `alvoraa_portal/advance_access.py` 188-211, hooks.py 815, 856):
- `comment_query_conditions` adds one SQL condition. Rows whose `reference_doctype` is not Employee Advance pass. Rows that are not Salary Slip notes pass `slip_notes.comment_clause`.
- `comment_has_permission` returns True for any Comment that is not about an Employee Advance or a Salary Slip.

How Frappe joins hooks from two apps (proven, Frappe source):
- List: every app's query condition is joined with `and` (db_query.py 1159-1182, query.py 1626-1655). So a goal comment must pass both. `advance_access` lets every goal comment through, so **the goal rule alone decides**.
- One row: every `has_permission` hook must say yes, and a hook can only deny (permissions.py 483-500). `advance_access` says yes to goal comments, so again **the goal rule alone decides**.
- The other way round: the goal rule only touches comments about Individual Goal and KPI. Advance and payslip comments pass it unchanged (`ifnull(reference_doctype, '') not in (...)`). So the goal change cannot open or close an advance or payslip comment.

Who can still read a goal's comments (the legitimate readers):

| Reader | Portal (`get_goal_comments`) | Desk / REST Comment | Goal timeline |
|---|---|---|---|
| Goal owner | yes (owner check first, 3952) | no Comment role, same as before | yes, if they can open the goal |
| Their direct manager | yes (`reports_to`, Active) | no Comment role, same as before | yes |
| A manager two or more levels up, not HR | **no**: same as before round 2. Not changed by this slice | no role | yes (subtree read) |
| HR for that company | yes | if they also hold System Manager: yes, their company only | yes |
| Administrator | no Employee record, so the portal call stops at "No employee record". Same as before | yes (`""` in both hooks) | yes |

**Result: no new leak and no new lock-out.** The one gap left (a manager two levels up cannot use the portal comment call) existed before and is not a security issue.

### R2-1 - Minor, P2: HR + System Manager still crosses companies through the three portal calls
**Scenario:** a login with HR Manager, System Manager and a Company User Permission for company A only calls `alvoraa_portal.hr_api.get_goal_comments` with a company-B goal id. `_hr_target_employee` (hr_api.py 2364-2381) calls `employee_in_scope`, then `permitted_employee_filters`. That function returns **every employee** for any System Manager (access.py 322-323: "System Manager (treated as CXO for now)"). So the call returns B's comments. The same is true for `add_goal_comment` and `get_employee_goals_for_manager`. The neighbour `get_goal_detail` behaves the same way already.
**Why it is a finding:** slice 178's goal rule (`hr_scope_companies`, `_hr_scoped`) holds an HR + System Manager login to its Company permissions. Desk and REST now follow that rule for this exact comment. The portal follows the older "System Manager sees all" rule. One person gets two answers for the same record.
**Who it affects:** only logins holding both HR and System Manager with fewer companies than the site has. The DTC and Grace admin logins got Company permissions on 18 Dec (memory, from 178 doc 09). Whether they also hold an HR role: **not checked**.
**Why Minor, not Major:** plain HR is closed. System Manager is already a full-trust role on every site (it can read Version and Comment rows of most DocTypes, and run Audit Trail, m2).
**Options:** (A) in these three calls, check the 178 rule (`approval_lock._in_hr_scope(employee, user)`) instead of `_hr_target_employee`. That is three lines, plus one test as HR + System Manager. (B) Accept in writing that System Manager means "every company" in the portal, and keep HR logins free of System Manager. **I recommend A**, because the slice's own rule is the 178 one. **Owner:** Surbhi decides.
**Evidence:** code read, not run.

### Round-2 lock changes: no bypass found

| Change | What I checked | Result |
|---|---|---|
| `_by_kra_cycles` (kra_scoring.py 580-589, used by `_after_approval` 592) adds the objective's cycle for a measure | a measure with an empty cycle under a By KRA objective is now locked (cancel, delete, change) | **closes** a bypass (proven in code; the engineer's break-tests fail for the right reason) |
| `refuse_changes_after_approval` asks about the saved place **and** the new place, both times with the **saved** owner | moving into a By KRA cycle; moving a measure to a By KRA objective; moving it away from one (the saved objective's cycle catches that) | **held** (proven in code) |
| `refuse_delete_after_readings` passes the objective | delete of a measure with an empty cycle | **held** |
| `refuse_membership_change` takes `target_cycle`; `performance_api.set_cycle_membership` passes it only when adding (`include`) | add into a By KRA cycle; take out of one; a measure whose objective is By KRA (cycle read from the database, not from the request) | **held**. One caller in non-test code (grep, per the notes; I saw the call at performance_api.py 1326-1328) |
| Not changed | manager and HR exemption (`may_change_after_approval`); `is_new()` early return; `flags` cannot come from a request body | a new objective or measure after generation is still allowed, pinned by a test. NOT yet decided by Surbhi (open decision D1 in 05p, corrected 21 Dec) |

No new `@frappe.whitelist`, no new field, no `ignore_permissions` added in round 2 (proven from the diff).

### Residual risk, changes since round 1

| Item | Now |
|---|---|
| M1, M2 (plain HR) | **closed in this slice** (ALV-746), fixed on her approval |
| R2-1 (HR + System Manager in the portal) | **open, P2**: her decision, A or B above |
| Comment `has_permission` for writes on goal comments now follows the goal rule | narrows only: a hook can only deny. Acceptable |
| Desk Comment list gets slower for scoped users (goal scope built for two DocTypes on each list) | not measured. Performance, not security |
| m1, m2, W1-W4, production log sink | unchanged from round 1 |

### Subtract pass (re-review)
I dropped a planned check of every Frappe Comment endpoint (`update_comment`, `add_comment`, likes). They write, and the hook can only narrow them. The read routes above answer the question.

---

## Verdict, round 1 (kept for the record)

1. **The diff is sound. No Blocker in it.** All six requirements below are met. The lock holds on every route I traced (REST, `frappe.client.set_value`, bulk edit, delete, rename and merge).
2. **ALV-713 is fixed for what it names, but goal data still crosses companies by three other doors.** They are not in this diff. They are on `origin/main` today. See M1 and M2. They are the same kind of leak this slice exists to close, so **I recommend fixing them before By KRA is switched on**, in this slice or a new ticket. Your call.
3. **The ALV-713 leak is very likely live on production today** (inferred, details in section 3). It is wider than the engineer's probe showed: for the audit log, **plain HR (no System Manager) is enough**.

## 1. Requirements: met / partial / not met

This slice has no `01c`. The requirements are the items in `00-impact-analysis.md` and her 20 Dec decisions.

| # | Requirement | Status | Mechanism (file:line on this branch) | Test that proves it |
|---|---|---|---|---|
| R1 | By KRA cycle: once the person's Appraisal exists (not cancelled), she cannot cancel, restore, retype, move or delete her own objective or measure | **Met** | `kra_scoring.review_started` 563-570 (`docstatus != 2`); `_after_approval` 580-588 ORs it with the 178 reading rule; called from `refuse_changes_after_approval` (before_validate + before_update_after_submit, hooks.py 18-27, 60-65) and `refuse_delete_after_readings` (on_trash, hooks.py 29-31, 66-69) | `test_kra_scoring_190_lock` `..._after_the_appraisal_exists_...`; break-test "lock ignores the Appraisal" made 3 tests fail (engineer and test engineer, both say proven) |
| R1a | "Move out of the cycle" held by the same rule | **Met** | `refuse_membership_change` 644-656 now asks `review_started` too; caller `performance_api.set_cycle_membership` 1326 | break-test "membership ignores the Appraisal" fails the big refusal test |
| R1b | Changing the owner on the same save does not escape | **Met** | `refuse_changes_after_approval` passes `before.get("employee")` (saved value) | owner-change test; break-test proven |
| R1c | Manager and HR in scope still can; HR of another company cannot; the person never can | **Met** | unchanged `may_change_after_approval` (`is_own_record` first, then `approver_kind`, then Active-manager subtree) | `..._manager_and_hr_still_can...` |
| R2 | By KRA review copies this cycle's items only (R16 skipped); old model unchanged | **Met** | `review_items._items_for_review` 363-368 (the skip at 365) | `r51_...` x2, break-test proven |
| R3 | ALV-713: Goal Progress Audit Log follows the goal's company rule; no scope = nothing | **Met** | `permissions.goal_progress_audit_log_query` 227-231 (reuses `employee_query_conditions`, `1=0` passes through); `has_goal_progress_audit_log_permission` 234-241; hooks.py 96, 113 | 8 audit tests incl. literal `1=0`; break-tests proven |
| R4 | Version rows of Individual Goal and KPI follow the goal's company rule | **Met** | `_history_query` 366-381 (goal clause, Version only); `has_review_history_permission` 415-421 | 7 version tests; break-test "clause off" made 2 fail |
| R5 | Refusals log names, never a figure | **Met in code** | every new refusal goes through `hrms.alvoraa_hr_core.access.refuse` 96 → `log_refusal` 71-93 (user, endpoint, doctype, name, rule) | **The log sink on production: not checked.** "It is logged" is a code claim only |
| R6 | No new surface (no field, DocType, route, cache, flag) | **Met** | diff stat: 4 `.py` source files, no JSON, no `patches.txt`, no new `@frappe.whitelist` | proven by `git diff --stat` |

### Is the ALV-713 fix complete? Route by route

All of these were checked against Frappe v16.35.0 source in the image.

| Route | Goes through | Result |
|---|---|---|
| Desk list, `/api/resource/<dt>`, `frappe.client.get_list` | `DatabaseQuery` / `frappe.database.query` → `get_permission_query_conditions` (db_query.py 1159-1182, query.py 1626-1655) → our hook | **Closed** (proven in code; tested by `get_list`) |
| Report view, export, sidebar counts, `frappe.client.get_count` | same query builders | **Closed** (inferred: same code path; **not tested** directly) |
| `frappe.client.get_value` | `get_list` (client.py 156) | **Closed** (proven in code) |
| `frappe.client.get`, form open, print | `check_permission` → `has_controller_permissions` (permissions.py 483-500; a hook can only deny) → our has_permission | **Closed** (proven; tested for read) |
| Desk "Version" list | Version is a normal list → `version_query` | **Closed** (tested) |
| Document timeline sidebar (`getdoc` / `get_docinfo` → `get_versions`, `add_comments`) | `frappe.get_all` with no row rule, **but only after** `doc.check_permission("read")` on the goal itself (load.py 38, 101) | **Closed by the goal's own rule** (proven in code). HR of company A cannot open B's goal, so cannot reach its timeline |
| `frappe.utils.diff.get_version_diff` | `frappe.get_list("Version")` | **Closed** (proven in code) |
| Portal `goal_api.get_progress_audit_log` | checks goal read first (goal_api.py 127) | was already closed |
| Frappe **Audit Trail** page (`compare_document`) | `frappe.get_doc` with **no permission check** on the target (audit_trail.py 51-58); System Manager only | **Open, minor:** see m2. Only shows a diff when a goal was cancelled and amended |

**Other goal-related DocTypes whose Version rows are not in the new guard** (DocTypes with `track_changes = 1`, proven from JSON):

| DocType | Personal data? | Leak through Version? |
|---|---|---|
| Appraisal, Alvoraa Appraisal Extension | yes | already guarded (`REVIEW_HISTORY_DOCTYPES`) |
| Goal Cascade | no, company targets | readable, but the cascade itself has no company rule, so Version adds nothing. P4 |
| KRA, Appraisal Cycle | no | no |
| HRMS `Goal` | yes | not used by the By KRA flow (inferred); record itself has no company rule here |
| Grace PMS: PMS Review Record, Business Goal, Development Goal, Self Review | yes (ratings) | Version is **no wider than the record**: `hrms.pms.permissions` gives every HR user every company (`review_record_query` 16-24 returns `""` for HR). So the gap is the PMS record rule, not Version. Worry W3 |
| Child tables (KPI Progress Log, Goal Progress Update, Goal Evidence) | yes | written into the **parent's** Version row, so covered by the parent's rule (inferred from how Frappe stores `row_changed`) |

### Can the lock be bypassed?

| Route | What runs | Result |
|---|---|---|
| REST `PUT /api/resource/KPI` or `Individual Goal`, `frappe.client.save`, Desk save | `doc.save` → `before_validate` (draft) or `before_update_after_submit` (submitted goal) | **Held** (proven: both hooks registered for Individual Goal; KPI is not submittable, so before_validate is enough) |
| `frappe.client.set_value` | `get_doc` → `update` → `doc.save()` (client.py 205-215) | **Held** (proven) |
| Bulk edit (`submit_cancel_or_update_docs`, "update") | `doc.update` → `doc.save()` (bulk_update.py 122-124) | **Held** (proven) |
| Setting `flags` in a REST body to skip the lock (`APPROVAL_WRITE_FLAG`, `WRITE_BACK_FLAG`) | `flags` is in `RESERVED_KEYWORDS`; `update` drops it (base_document.py 292, 1599-1601) | **Cannot be set from outside** (proven) |
| Delete: `frappe.client.delete`, Desk, bulk delete, `goals_api` 794, `performance_api.delete_kpi` 2643 (`ignore_permissions=True`) | `delete_doc` runs `on_trash` unless `ignore_on_trash` (delete_doc.py 175); no caller passes it | **Held** (proven) |
| Rename: Individual Goal | `allow_rename` not set → refused (rename_doc.py 385) | **Held** (proven) |
| Rename: KPI (`allow_rename = 1`) | a plain rename changes only the name, no score input | **No score effect** (inferred) |
| Rename **with merge**: KPI A into KPI B | Frappe ends with `frappe.delete_doc(KPI, A)` (rename_doc.py 206-207) → `on_trash` → refused → whole request rolled back | **Held** (inferred; not run) |
| Docstatus cancel of a submitted goal | Employee DocPerm has no `cancel` / `submit` (individual_goal.json) | **Refused by role** (proven) |
| Cancel the Appraisal to reopen the lock | Employee has no role on Appraisal; `has_appraisal_permission` refuses own | **Refused** (proven from JSON + permissions.py) |
| Portal `update_goal_status` (hr_api 3881-3905) | `set_value` runs no hook, so it calls `refuse_changes_after_approval` by hand with a fresh DB copy as "before" | **Held** (proven) |
| `hr_cancel_kpi`, `attach_ongoing_to_cycle` | HR-only, company-scoped | not the person's own route |

## 2. Findings

None of these is in the diff. All are on `origin/main`. Ranked by what they would cost.

### M1 - Major, P1 for By KRA switch-on (dangerous debt, escalate now): HR of company A reads company B's goals through the portal
**File:** `alvoraa_portal/alvoraa_portal/hr_api.py` 4073-4096, `get_employee_goals_for_manager`. Same code on origin/main (proven by diff).
**Scenario:** an HR Manager or HR User whose Company permission is company A only, with an Employee record, calls `/api/method/alvoraa_portal.hr_api.get_employee_goals_for_manager?employee_id=<a company-B employee>`. The check is `if not dr and not is_hr` (4084-4086). There is no company check. It returns that person's goals with `progress_pct`, `actual_progress`, `target_value`, `status`, read with `ignore_permissions=True`.
**Why it matters:** this is the exact data 178 SEC-10 and this slice keep inside the company. Its neighbour `get_goal_detail` (3783-3796) already calls `_hr_target_employee`; this one was missed (lesson 2: an unscoped sibling).
**Fix shape:** one line, the same as `get_goal_detail`: `_hr_target_employee(employee_id, "hr_api.get_employee_goals_for_manager")` when not a direct report.
**Evidence:** code read. **Not run.** To demonstrate I need a bench with two companies and an HR login scoped to one (the stopped `190-*` stack would do).

### M2 - Major, P1 for By KRA switch-on: goal comments cross companies, two ways
**(a) Portal, plain HR:** `hr_api.py` 3941-3974 `get_goal_comments` and 3910-3936 `add_goal_comment`. Same `is_hr` check with no company (3948-3954, 3919-3925). An HR user scoped to company A reads, and can **add**, comments on a company-B goal by its id. Goal ids are a naming series, so they can be guessed in order (autoname `naming_series:`, proven).
**(b) REST, HR + System Manager:** `permissions._history_query` scopes goal **Version** rows only (368: `if table == "Version"`). Comment rows on goals stay unguarded. Frappe gives Comment read to System Manager and Website Manager (comment.json, proven). So the same HR+SM person this slice fixes for Version can still list company B's goal comments at `/api/resource/Comment`.
The engineer left comments out because they are "not a score input". That is true, but ALV-713 is about personal data crossing companies, not about scores. A manager's comment on an objective is performance commentary about a named person.
**Fix shape:** (a) `_hr_target_employee` in both endpoints; (b) drop the `if table == "Version"` limit so the same goal clause applies to Comment. Both are small and use code that exists.
**Evidence:** code read. Not run.

### m1 - Minor, P3: audit-log rows can be created by a System Manager
`goal_progress_audit_log.json` gives System Manager `create`. `has_goal_progress_audit_log_permission` returns True for create on any goal in scope. So a System Manager can add a forged audit row. Old behaviour, not made worse. An audit table should take inserts only from our code (`ignore_permissions`). Fix later: refuse `ptype == "create"` below Administrator in the hook.

### m2 - Minor, P3: Frappe's Audit Trail page reads any document for any System Manager
`frappe/core/doctype/audit_trail/audit_trail.py` 51-58: `compare_document` checks only that the document exists, then `frappe.get_doc` with no permission check. A System Manager who is HR for company A can compare company B's goal versions, **only if that goal was cancelled and amended**. Frappe core; affects every DocType. Options: remove System Manager from HR logins (they should not need it), or a `has_permission` hook on Audit Trail. Inferred, not run.

### m3 - Minor, P4: orphan rows list but do not open for a non-HR System Manager
The list hook returns `""` (all rows) for them, but `has_goal_progress_audit_log_permission` refuses a row whose goal is gone. Fails closed on open, so harmless. Noted so nobody "fixes" it the wrong way.

## 3. Is the ALV-713 leak live on production today?

**Inferred: yes, the door is open on production code. Whether any data went through it, I could not check.**

What I read (proven):
- origin/main 61cca705 and the release commit 2012118b both have the 178 company rule for goals (`_hr_scoped` in `permissions.py`).
- Neither has a hook for Goal Progress Audit Log, and neither scopes Version rows of Individual Goal or KPI.
- On main, Goal Progress Audit Log gives **read to HR Manager and HR User** on the whole table.

What that means (inferred):
- **Audit log:** any HR Manager or HR User scoped to company A can list **every** company's rows in Desk or at `/api/resource/Goal Progress Audit Log`. A row holds the goal id, the old and new value, who changed it, an IP address and a reason. No System Manager role is needed. This is wider than the engineer's probe, which tested the HR + System Manager shape for Version.
- **Version:** an HR + System Manager login scoped to company A can list company B's goal and measure history.

What I could not check, and what decides the real exposure:
1. Whether any HR login on DTC, Grace or aahr is limited to **fewer** companies than its tenant has. If every HR login covers every company, nobody saw anything they could not already see. Needs: a read-only count of Company User Permissions per HR login, per site, on her yes.
2. Whether any goal or audit row exists. The 18 Dec count in 178 doc 09 said 0 goals on all three sites. I did not re-run it, and goals may have been made since.
3. Whether production runs 61cca705 or 2012118b. Both have the same shape, so the answer does not change.

How would we find out? **We would not.** A list read is filtered silently and leaves no log line. Only refusals of single records are logged. That is a gap in detection, not just prevention.

## 4. Threat model in four lines

1. **Who wants it:** an employee who wants a better score (cancels a weak objective after the review exists). HR in one company curious about another company's people.
2. **Blast radius:** one person's score (lock); one tenant's other companies (history). Not cross-tenant: each tenant is its own database.
3. **What is new:** nothing new is collected or shown. The slice only narrows.
4. **How we would find out:** refused saves are logged (`log_refusal`, sink not checked). Silent list filtering is not, and the M1/M2 doors leave no trace at all.

## 5. Data shape: what must exist for each control to show

- Lock: a By KRA cycle (`kra_scoring_new_cycles` on), an Appraisal for the person in that cycle, and the person's own login. On DTC and Grace today **none of these exist** (switch off; 0 goals on 18 Dec, not re-checked). So "0 refusals" after release means nothing until a By KRA cycle has generated appraisals.
- History scope: two companies, an HR login scoped to one, and goals with Version or audit rows in the other.

## 6. Worries (not findings: I cannot yet write the full scenario)

- **W1:** After the Appraisal exists, the person can still **create** a new objective in the cycle (`is_new()` returns early, 596). Whether it changes the score depends on whether the review already copied its items and on readings needing approval. The engineer called this an acceptable simplification. I would like her yes on it in writing.
- **W2:** Document Follow digests read Version rows with `frappe.get_all` (document_follow.py 207-216) for anyone who once followed a goal. An HR login that lost a company could still be emailed its changes. Email is muted on production today.
- **W3:** Grace PMS records have no company rule for HR at all (`hrms/pms/permissions.py` 16-24, 46-57). If Grace has HR scoped to one company, this is the same leak in another module. Out of scope here; worth a ticket.
- **W4:** `hrms/pms/permissions.py` builds SQL with `f"'{e}'"` from Employee names (23, 53). Employee names are system-made, so I see no way in. P4.

## 7. Residual risk

| Risk | Type | Owner | Accepted on |
|---|---|---|---|
| Person can tidy objectives before HR generates appraisals; a cancelled one is not copied | intentional trade-off | Surbhi | 20 Dec 2026 (decision 1) |
| Version rows of a deleted goal hidden from HR | acceptable simplification | engineer proposed | **not accepted by name yet** |
| M1, M2: goals and goal comments cross companies through the portal and Comment REST | **dangerous debt, escalate now** | Surbhi to decide: this slice or a new ticket | **open** |
| Audit log / Version leak live on production until this slice reaches main | temporary debt, removed by releasing this slice | Surbhi | open |
| m1, m2 | temporary debt | needs a ticket | open |
| Refusal log sink on production never seen | evidence gap | DevOps | open |

## 8. Escalation

**Decision needed:** fix M1 and M2 before By KRA switch-on, and where.
**Context:** this slice closes the audit-log and Version doors. Three portal endpoints and Comment REST still let HR of one company read another company's goals and goal comments.
**Who is affected:** any tenant where an HR login is scoped to fewer companies than the tenant has. How many people: not checked.
**Options:** (A, recommended) add them to slice 190 now: about six lines, same helper, three tests, one more short review. (B) New ticket, fixed before switch-on. (C) Accept in writing until later.
**Risk if it waits:** the same cross-company read stays live on production. No log would show it.
**Owner:** Surbhi decides. `hrms-fullstack-engineer` builds.

## 9. Not verified, and what I would need

- No test run by me. I relied on the engineer's and test engineer's runs and break-tests (`03`, `04`).
- Report view, export and `get_count` for the two scoped DocTypes: inferred from Frappe source, not tested.
- KPI merge-rename refusal: inferred, not run.
- Production Frappe version, HR Company permission counts per site, current goal counts, the security log sink: need read-only access to each site, on her yes.

## Subtract pass

I removed a planned table of every Frappe whitelisted method that touches Version. Two routes (timeline and diff) answer the question, and the rest use the same query builder. I also removed a proposal to scope Version for Goal Cascade and PMS: Version is no wider than the record there, so it would protect nothing.

---

## Round 3 re-check (21 Dec 2026): R2-1, option A

**What I read:** commit 1a9993ee (the only round-3 source change: `alvoraa_portal/hr_api.py`, plus its test file), `approval_lock._in_hr_scope` (approval_lock.py 131-146) and the "Round 3" section of `03-implementation-notes.md`. Branch `slice/190-kra-switch-on-blockers`, head 8c2995e4, rebased on origin/dev 45d413dc. I ran nothing; every claim is a code read.

**Verdict: R2-1 is closed. Still no Blocker. Nothing new found.**

| Check | Result | Why (proven in code) |
|---|---|---|
| R2-1 is closed in all three calls | **Yes** | `get_employee_goals_for_manager`, `get_goal_comments` and `add_goal_comment` now call `_hr_goal_target`. For a System Manager, `_in_hr_scope` uses only the login's Company User Permissions (and Branch limits), not "everyone". With no Company rows it checks `company in [""]`, so it refuses. It fails closed |
| Does skipping Administrator open a hole? | **No** | The skip checks `frappe.session.user == "Administrator"`, the user name, not a role. No other login can have that session user. A login that holds the Administrator *role* still passes through both checks and is held to them. The skip is also out of reach in practice: Administrator has no Employee record, so all three calls stop earlier at "No employee record" |
| Plain HR locked out? | **No** | For a login that is not a System Manager, `_in_hr_scope` runs the same `employee_in_scope` check as `_hr_target_employee`. Same answer twice |
| Goal owner and direct report locked out? | **No** | The owner check and the `reports_to` check come first. The new helper runs only for HR outside the direct line, so those paths do not change |

**One effect to know (not a finding):** an HR login that also holds System Manager **and has no Company User Permission** is now refused in these three calls for every company. Desk and REST already treat that login this way (178 rule). Before switch-on, check that the HR logins on DTC and Grace that hold System Manager have their Company rows. This is the same check as item 3 of the analysis.

**Tests:** the engineer added two (HR plus System Manager refused for company B and allowed for company A, in all three calls). Each break-test failed for the right reason (from `03`; I did not re-run them). The `test_sec16_ignore_permissions_does_not_grow` failure names `joiner_housekeeping.py`, which came in with slice 189's work, not this slice. It still needs an owner before release.

**Residual risk:** R2-1 is now closed (her approval of option A, 21 Dec 2026). The other open items have not changed: m1, m2, W1-W4, the production log sink, and ALV-719 item 5.
