# Slice 190 - security and privacy review (ALV-719 items 1-2, ALV-713)

**Reviewer:** `hrms-security-privacy-engineer`, 21 Dec 2026. Risk tier 1.
**What I read:** worktree `/Users/mac/hr-app/.claude/worktrees/190-kra-switch-on-blockers`, branch `slice/190-kra-switch-on-blockers` at c086410d, diff `origin/dev...HEAD` (base e68aa469, 4 source files, 3 test files). For production: `git show origin/main:` (61cca705) and the 20 Dec release commit 2012118b. Frappe source: **v16.35.0**, read from the image `alvoraa-app:dev-52f54cf` (the image the slice was tested on) with `docker run --rm`. I did **not** check that production runs the same Frappe version.
**What I did not do:** run any test, start any stack, touch any site. Every claim below is a code read unless it says otherwise.
**Independence:** I did not write the requirements (the engineer's `00-impact-analysis.md`) or the code. This is the slice review only. It is **not** ALV-719 item 5 (the fresh review of the whole By KRA design); that is still owed.
Labels: **proven** = I read the line this session · **inferred** = follows from lines I read, not run · **not checked**.

## Verdict, first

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
