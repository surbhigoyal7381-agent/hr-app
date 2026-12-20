# Slice 190: the By KRA switch-on blockers (ALV-719, ALV-713) - impact analysis and strategy

**Status: analysis only. No code written. Waiting for approval (change-process step 3).**
**Risk tier: 1** (who can change a score, who can read what, company scope). Strong model to build, independent review, separate security review.
**Read:** worktree `/Users/mac/hr-app/.claude/worktrees/190-kra-switch-on-blockers`, branch `slice/190-kra-switch-on-blockers`, base `origin/dev` fec82d63. Not read: any live site, any container.
Labels: **[proven]** I read the line this session. **[inferred]** follows from code I read, not run. **[not checked]** said so.

## Rung of the cost ladder

Rung 4, **new code in existing files**: one condition, one skip, one query rule, one hook entry. No new DocType, no new field, no setting, no flag. Configuration cannot do it: the lock is code. Items 3 and 4 are rung 1/2 (already there / read-only check), no code.

## 1. What I read [proven]

`kra_scoring.py` 480-620 (`LOCKED`, `has_approved_reading`, `may_change_after_approval`, `_after_approval`, `refuse_changes_after_approval`, `refuse_delete_after_readings`, `refuse_membership_change`); `review_items.py` 221-430 (`ensure_review_items`, `_items_for_review`, `_held_by_other_open_reviews`); `hr_api.update_goal_status` 3881-3905; `hooks.py` 10-35 and 93-119; `permissions.py` (`employee_query_conditions`, `has_employee_permission`, `_history_query`, `has_review_history_permission`); `goal_progress_audit_log.json`; `api/goal_api.py` 125-141; `controllers/goal.py` 150; 178 docs 06 (Re-review 5) and 09. `05-review.md` is on dev; I did not re-read it beyond its headings.

## 2. Item by item

### ALV-719 item 1 - R5-2 (P1): the employee cancels a low objective and lifts her own score

**Her rule (17 Dec):** in a By KRA cycle, once the employee's review for the cycle exists, she cannot cancel, restore, delete, retype or move her own objectives or measures in that cycle. Manager and HR still can. This replaces slice 010d decision 20 for By KRA cycles only.

**Is `_after_approval` the right place? Yes [proven].** Every one of her five verbs already ends in that one function:

| Verb | Route | Where it asks `_after_approval` |
|---|---|---|
| Cancel, restore | portal `hr_api.update_goal_status` (3902 calls `refuse_changes_after_approval` by hand, because `set_value` runs no hook); Desk and `/api/resource` save | `refuse_changes_after_approval` (`before_validate`, `before_update_after_submit`, hooks.py 20-27, 62-65) |
| Retype, move (`goal_type`, `kra`, a measure's `individual_goal`, cycle, owner, target) | Desk, REST, `goals_api` save | same function; `LOCKED` lists those fields (kra_scoring.py 510-514) |
| Delete | `goals_api` 794 `delete_doc`; `performance_api` 2643; Desk, REST | `refuse_delete_after_readings` (`on_trash`, hooks.py 29-31, 66-68) |
| Take out of cycle | `performance_api` 1326 | `refuse_membership_change` (uses `has_approved_reading` directly, **not** `_after_approval`) |

Grep of callers of what I will change [proven, repo grep of `.py`/`.js`, tests excluded]: `_after_approval` 3 callers, all inside `kra_scoring.py` (584, 605, plus its definition at 563). `has_approved_reading` 2 callers (569, 614). `may_change_after_approval` 4 (586, 607, 614 and `performance_api` 2640). `refuse_changes_after_approval` 2 hooks (hooks.py 22, 27, 64 for the two doctypes) and 1 direct call (`hr_api` 3902). No other writer of Individual Goal or KPI status, kra, goal_type touches the DB without one of these: the only `set_value`/`delete_doc` on those two doctypes in non-test code are `performance_api` 1289, 1295 (cycle membership, covered by the lock at 1326), 2643, 2676, `hr_api` 3903, `goals_api` 794 [proven by grep; 2643 and 2676 are the measure delete and cancel in `performance_api`, **I did not read their guards: to read at build**].

**Fix (smallest):**
1. In `_after_approval`, After the By KRA check, return True when the person's Appraisal for that cycle exists (not cancelled, `docstatus != 2`), as well as when an approved reading exists. One `frappe.db.exists("Appraisal", {employee, appraisal_cycle, docstatus: ["!=", 2]})`.
2. In `refuse_membership_change`, ask `_after_approval`-style condition too (today it asks only `has_approved_reading`), so "move" out of the cycle is held by the same rule. This is the one place the "one condition" suggestion is not enough.
3. `_after_approval` needs the employee: it already receives `doc`, which carries `employee` (a KPI and a goal both have it; the lock reads `before.get("employee")` in the caller). Use the saved value, not the edited one, so she cannot change the owner and slip out.

**Which record is "the review exists"? ⚠ DECISION 1 for Surbhi.** HR's generate step creates the HRMS **Appraisal** and its **Alvoraa Appraisal Extension** in the same call (`performance_api` ~1860-1870) [proven], so the two exist together; the Extension is only created later if HR did it another way (`_get_or_create_extension`, 3248) [proven]. I recommend the **Appraisal**: it is the earliest record and matches the security review's wording. Effect to tell her in plain words: *before HR generates appraisals for the cycle, the employee can still tidy her own objectives (cancel a duplicate, fix a wrong area). From the day appraisals are generated, she cannot. Her manager or HR can, always.* That "before" window was kept on purpose: it avoids blocking honest goal-setting (Option 1 in the security review, over Option 2 "never").
Residual, honest: an objective cancelled **before** generation is not copied into the review (`_items_for_review` skips cancelled) and the manager sees nothing. That is inside her rule's words. If she wants it closed too, the choice is Option 2 (no owner cancel at all in By KRA) - say so if she asks.

**Side effects to check, not assume [inferred]:** (a) an employee who is her own manager: `may_change_after_approval` returns False for own record, same as today. (b) A reading's approval does not need to exist any more for the lock; so the error text "A reading under this has been approved..." is wrong once the Appraisal is the reason. Add the second sentence ("Your review for this cycle has started...") with a next step: ask your manager or HR. (c) The existing tests that cancel with no reading in a By KRA cycle may now be refused if an Appraisal exists in their fixture: list them at build (`grep -rn "Cancelled" test_kra_scoring_178*.py`) - not yet done.

### ALV-719 item 2 - R5-1 (P2): R16 pulls another cycle's objective into a By KRA review

`_items_for_review` (review_items.py 339-393) takes the cycle's own objectives, then also objectives and measures held by the employee's other open reviews whose dates overlap (R16) [proven]. Spec R7 says "in the cycle".

**Fix:** in `_items_for_review`, after the first two queries and before `_held_by_other_open_reviews`, `if kra_scoring.is_by_kra(ap.appraisal_cycle): return goals, kpis`. Three lines, one test. Old cycles unchanged.

**Is it a rule question? Yes, partly. ⚠ DECISION 2 for Surbhi** (rule owner `hrms-business-analyst`): R16 exists so one objective is not double-counted into two overlapping old-model reviews (slice 010d). In a By KRA cycle the score is per area from objectives tagged to **that** cycle, so there is no double count to prevent. I recommend skipping R16 in By KRA, because her own rule says the objective belongs "in the cycle". The cost: an old-cycle objective that overlaps the By KRA period no longer shows up in the By KRA review. That is what R7 says. Caller count: `_items_for_review` has 1 caller (`ensure_review_items` 308); `ensure_review_items` is called from `open_review` and tests [proven by grep].
Cross-effect [inferred]: the opposite direction (a By KRA objective being pulled into an old-model review by R16) is unchanged, since `_held_by_other_open_reviews` still lists By KRA copies when the **old** review opens. **To decide at build:** also exclude By KRA copies from the held list when the opening review is old-model? Not in her rule, not in the ticket. I will not do it; I name it so it is not a surprise.

### ALV-719 item 3 - access loss on deploy (M3 + N7)

**Code change: none. This is a config and acceptance item** [proven from `09-access-loss-count.md`, which I read; the counts are from 18 Dec, I did not re-run]:
- All three sites had 0 goals, so nobody loses a record **then**. Goals may have been created since. **Pre-switch-on step: re-run the count on DTC and Grace** (script exists in the 09 doc's method; read-only, her yes).
- The DTC and Grace admin logins now hold Company User Permissions (added 18 Dec, five records). Watch: a company Grace adds later is hidden from that login until a permission is added. Put this in the switch-on checklist.
- Administrator has no Company permission, so under 178 it cannot open the ready list or generate appraisals. **⚠ DECISION (open):** her 20 Dec answers ("Administrator exist so that's fine", "every tenant has a System Administrator who can see") were about Grace's **Data to review** page, not about KRA or appraisals (corrected by the main session, 20 Dec). So this is **not accepted yet**; she decides. If she wants Administrator to generate appraisals, the cheapest fix is a Company permission per site on Administrator, a config step, not code in `hr_scope_companies`.
- ⚠ **DECISION 3 (confirm only):** who generates appraisals on DTC and Grace after switch-on? It must be an HR login that has Company permissions, not Administrator. If that is one of the logins I know has them, nothing to do.

### ALV-719 item 4 - tenant reads (not code)

Two read-only checks, DTC and Grace only, on her yes per site. **Not run by me.** Proposed script below (Appendix A). It prints counts and names only: no script body, no personal data, nothing written, rolled back. Field names (`reference_doctype`, `script_type`, `doctype_event`, `api_method`, `disabled`, `script`; Custom DocPerm `parent`, `role`, `permlevel`, `if_owner`, rights) come from a **Frappe checkout elsewhere on this Mac, not the version on the sites** [not checked against the production version]. The script fails loudly on a wrong field rather than returning empty; a failure is the answer "script needs a fix", not "nothing found".

### ALV-719 item 5 - fresh independent security review

A step, not my work. Plan: after items 1, 2 and ALV-713 are built and tested, `hrms-security-privacy-engineer` reviews the **whole By KRA design** from the code on the slice branch, not from the 178 review documents, with a brief that does not hand over the earlier verdicts. It also reads the Appendix A output for DTC and Grace. Its input list: the 06 sweep table (every score input), the new Appraisal-gate, the Version/audit-log scope, and the switch-on checklist. Output: Ship or not for By KRA on DTC and Grace.

### ALV-713 - Goal Progress Audit Log (and Version) across companies

**Proven now:** the DocType gives read to System Manager, HR Manager, HR User (json lines 25-29); hooks.py has no entry for it in `permission_query_conditions` or `has_permission` (hooks.py 93-119). `get_progress_audit_log` (goal_api 126) checks `has_permission("Individual Goal", "read", goal_id)` so **that endpoint is already scoped**; the leak is Desk and `/api/resource` on the DocType itself. Logs are written with `ignore_permissions` (controllers/goal.py 150-157) so the hook cannot block our own writes.

**Fix (rung 4, two small functions, two hook lines):**
- `permissions.goal_progress_audit_log_query(user)`: Administrator and non-HR System Manager see all (as for goals); otherwise `goal_id in (select name from tabIndividual Goal where <employee_query_conditions(user, "Individual Goal")>)`. This reuses the 178 rule and `hr_scope_companies`, so goals and their history can never disagree. A user with no scope gets `1=0`: fails closed.
- `permissions.has_goal_progress_audit_log_permission(doc, ptype, user)`: load the goal's employee, call `has_employee_permission` on that. A log whose goal is deleted: Administrator only. [inferred: an orphan log is then hidden from HR; acceptable, and says it in the notes.]

**Version rows on Individual Goal and KPI: not checked yet; I can say what the code allows [proven]:** `_history_query` and `has_review_history_permission` guard only `Alvoraa Appraisal Extension`, `Alvoraa Review Item`, `Appraisal`; for every other `ref_doctype` they return "allowed". Both goal doctypes have `track_changes: 1` [proven], so Version rows exist for them. Who can read Version: the Version DocType grants read to System Manager only [from a Frappe checkout elsewhere, **not the installed version, not checked**]. So the exposure is a **System Manager who is also HR in one company** reading Versions (old/new values of target, status) of goals in other companies, plus any tenant Custom DocPerm on Version. **Plan: probe first on a local site** (HR+SM user in company A, goal in company B), and **if the leak shows**, add the same subquery for `Individual Goal` and `KPI` inside `_history_query` (one clause, existing hook). If it does not show, write the test as a pin and change nothing. `Comment` rows on goals (goal comments) are a **third** path I noticed, `Comment` is not a score input; **not checked, not in scope** - listed for her.

**Persona effect (ALV-713):** HR Manager in company A loses sight of company B's audit rows (the point). CXO (sees all companies): depends on whether the CXO login holds HR roles with all Company permissions; if the CXO has no Company permission rows, **they lose it** [inferred] - check at build with the same count method as 09. Employee and manager: no role on this DocType, unchanged.

## 3. Cross-module reach

| Module | Touched? |
|---|---|
| `alvoraa_goals` | `kra_scoring.py` (2 functions), `review_items.py` (1 skip), `permissions.py` (2 new functions, 1 clause maybe), `hooks.py` (2 entries) |
| `alvoraa_portal` | tests only; `hr_api.update_goal_status` and `performance_api` 1326 behave differently through the shared function, **no edit** |
| `hrms` / `erpnext` | read of Appraisal existence only. No edit. No upstream source touched |
| Compensation app | no |

Hot files: `hooks.py` (hot per parallel-work.md). Plan: two added lines, rebase on `origin/dev` right before. `patches.txt`, DocType JSON, `hr_api.py`: **not touched**. The work board `.claude/work-in-progress.md`: **not checked**; I need to read it before build and ask her about other people in `kra_scoring.py` and `permissions.py`.

## 4. Persona impact

| Persona | Effect |
|---|---|
| Employee | In a By KRA cycle, after appraisals are generated: cannot cancel, restore, delete, retype or move her own objective or measure; gets a message that names the next step. Before generation: unchanged. Old-model cycles: unchanged. |
| Manager (line manager, any depth) | Can still do all of it, as today. Sees nothing new. |
| HR Manager | Can still do all of it inside their companies. Loses sight of other companies' goal audit history (713). |
| CXO | Reaches goals as today. Audit log: see the CXO note above (check). |
| HRMS domain | Appraisals and the review copy step only. Leaves, attendance, payroll: untouched. |

## 5. Seven NFR dimensions

| Dimension | Verdict | Why |
|---|---|---|
| Performance | **Degrades, tiny** | `_after_approval` gains one indexed `exists` on a lock-checked save only. Audit log list gets one subquery, same shape as the 178 Goal list rule. Budget check at build: query count on a goal save and on an audit-log list of 1,000 rows. |
| Security | **Improves** | Closes the one proven score-lowering door (59.17 to 88.75, proven locally by 178 review) and HR's cross-company read. |
| Reliability | **Neutral** | Fails closed: no appraisal query result means "locked" only where an Appraisal exists; no exception path added. The refusal keeps the existing logged-refusal path. |
| Scalability | **Neutral** | One bounded read per locked save. The audit-log subquery does not grow with headcount (same as the 178 form). |
| Maintainability | **Improves** | One more reason inside the one function; no second lock. R16 skip removes a rule clash. |
| Data integrity | **Improves** | No score input movable by the owner after the review exists. No cache added, so nothing to invalidate. No migration, no field. |
| Compliance / privacy | **Improves** | Audit rows hold old/new % of named people's objectives: now company-scoped (DPDP minimisation, SEC-10). Refusals log document names, never a figure (PRIV-2). |

No cache, no index, no job, no flag, no patch. Nothing in this slice changes the site switch.

## 6. Architecture: where each guard sits

```mermaid
flowchart TD
  E[Employee / manager / HR] --> P[Portal endpoints<br/>hr_api.update_goal_status<br/>goals_api delete / save<br/>performance_api membership]
  E --> D[Desk and /api/resource<br/>Individual Goal, KPI saves and deletes]
  P -->|calls by hand, set_value runs no hook| G1
  D -->|doc hooks: before_validate, on_trash| G1
  G1["GUARD 1 (item 1)<br/>kra_scoring._after_approval<br/>By KRA cycle AND (approved reading OR Appraisal exists)<br/>then may_change_after_approval:<br/>own record = no, line manager or HR in scope = yes"]
  G1 --> W[(Individual Goal / KPI)]

  R[Review opens first time<br/>review_items.ensure_review_items] --> G2["GUARD 2 (item 2)<br/>_items_for_review<br/>By KRA cycle: copy this cycle only,<br/>skip the 'held by another open review' step"]
  G2 --> RI[(Alvoraa Review Item copies)]

  HRU[HR user in company A] --> DK[Desk list / REST<br/>Goal Progress Audit Log, Version]
  DK --> G3["GUARD 3 (ALV-713)<br/>permission_query_conditions + has_permission<br/>goal_id to Individual Goal to Employee.company<br/>= hr_scope_companies, same as 178"]
  G3 --> AL[(Goal Progress Audit Log)]
  PA[Portal get_progress_audit_log] -->|already checks goal read| AL
  SW[Site config kra_scoring_new_cycles<br/>switch: DTC and Grace only, her word per site]:::sw
  classDef sw fill:#eee,stroke:#999
```

## 7. Test plan (CI parts, not module by module)

Lesson 19 Dec: a test that passes alone can fail inside a CI part, because earlier tests in the same part leave a By KRA cycle, an Appraisal or a user permission behind. So:
- New tests go in **`alvoraa_portal/alvoraa_portal/tests/`** where the 178 tests already live (`test_kra_scoring_178*.py`, `test_erpnext_integration_178.py`), so CI's six time-balanced parts pick them up. Names: `test_kra_scoring_190_lock.py`, `test_kra_scoring_190_audit_scope.py`. The ALV-713 tests too, though the code is in `alvoraa_goals` (its own "payroll" part would run them otherwise); to confirm at build.
- Every test creates its own employee, cycle, goal and Appraisal with unique names and removes them in `tearDown`; none relies on site-wide state or on `frappe.conf`; the switch is set per test with `frappe.local.conf` patched and restored.
- **Run the whole part, not the file:** for the part that holds the files, run `env/bin/python scripts/ci_test_part.py --app alvoraa_portal --part N --parts 6` on a bench of its own (find N with `--list`), plus the part that holds `test_kra_scoring_178*` and the `alvoraa_goals` run. Then **once more with the new file ordered first and last** (rename trick or `--list` reorder) to prove no order dependence. One run at a time. Not yet run.
- Cases (each seen **failing** with the fix removed, committed first, per verify-before-you-say-it):
  1. owner cancels, retypes `goal_type`, moves `kra`, deletes an objective and a measure with **no approved reading** after an Appraisal exists: all refused (portal, Desk save, REST); same call before the Appraisal exists: allowed; manager and HR in scope: allowed; HR in another company: refused.
  2. Same, Appraisal cancelled (docstatus 2): allowed again.
  3. Score of the area unchanged after a refused cancel: the 59.17 / 88.75 case from 178 as a numeric assertion.
  4. Owner change on save (changing `employee` to slip out): refused using the saved value.
  5. Old-model cycle: nothing changes (owner still can cancel).
  6. R16: an objective held by an old-cycle open review is not copied into a By KRA review; the same objective **is** still copied into an old-model review (pin).
  7. Audit log: HR in company A reads A's rows, not B's, in list, `get_list` and `frappe.get_doc`; Administrator reads all; user with no scope gets none; portal `get_progress_audit_log` still works; log writes still succeed (ignore_permissions).
  8. Version rows on Individual Goal and KPI: probe result becomes a test either way.
  9. Message text names the next step (ask your manager or HR).
- Pin test: one test per fix named after the ticket (`test_alv719_r52_...`), so a bad merge fails CI.
- Not tested by CI and so listed as a manual trace: the Goals page for a locked objective (button hidden or error shown) in ESS on a phone-width screen.

## 8. Order of work, approvals and risks

1. Fetch `origin/dev`, read incoming diffs, read the work board (not done yet).
2. Build 1, 2, 713 in that order, one small commit each; run the CI parts; self-review the seven dimensions against the code.
3. Her yes per site for Appendix A reads; engineer runs nothing on a site.
4. Independent security review (item 5). Review by the reviewer agent.
5. Stop. Push to dev only on her word. Switch-on is a separate, per-site act on her word (site config, never in code).

**Risks:** (R-a) an honest case: employee cancels a duplicate objective after generation and is blocked; mitigated by the message and HR/manager can do it. (R-b) existing 178 tests may need a changed fixture (list at build). (R-c) the Version probe may show a leak on the installed Frappe that my reading of another checkout did not predict. (R-d) CXO may lose audit-log sight (check). (R-e) the 17 Dec rule sets "review exists = Appraisal exists"; if she means the Extension or "first opened", the earliest lock moves (DECISION 1).

**Subtract pass:** removed from the plan a new helper for "Appraisal exists" (inline `exists`), a setting for the gate, a new role for the audit log, a patch to backfill, and a general "hold-by-other-review" rework. Nothing left to delete that still meets the rules.

## Appendix A - read-only tenant read (DTC and Grace only; run only on her yes; not run)

Run with the bench's own python on the backend container of each site (`env/bin/python`, not `bench console`, per the piping trap). It prints names and counts only and rolls back.

```python
import frappe
frappe.init(site="<the site>"); frappe.connect()
DT = ["Individual Goal", "KPI", "KPI Progress Log", "Goal Progress Update", "Goal Evidence",
      "Appraisal", "Alvoraa Appraisal Extension", "Alvoraa Review Item"]
print("== enabled Server Scripts touching these ==")
for s in frappe.get_all("Server Script", filters={"disabled": 0},
                        fields=["name", "script_type", "reference_doctype", "doctype_event", "api_method", "script"]):
    hit = s.reference_doctype in DT or any(d in (s.script or "") for d in DT)
    if hit:   # name and shape only; the body is NOT printed
        print(s.name, "|", s.script_type, "|", s.reference_doctype, "|", s.doctype_event or s.api_method, "| chars", len(s.script or ""))
print("== Custom DocPerm on these (and what the app ships) ==")
RIGHTS = ["read", "write", "create", "delete", "submit", "cancel", "amend", "if_owner"]
for dt in DT:
    custom = frappe.get_all("Custom DocPerm", filters={"parent": dt}, fields=["role", "permlevel"] + RIGHTS)
    shipped = frappe.get_all("DocPerm", filters={"parent": dt}, fields=["role", "permlevel"] + RIGHTS)
    if custom:
        print(dt, "CUSTOM (replaces shipped):", custom)
        print(dt, "shipped:", shipped)
    else:
        print(dt, "no custom rows")
frappe.db.rollback(); frappe.destroy()
```
Read the output as: any Server Script line is a script to read by a human (it can bypass or add to the lock); any Custom DocPerm row where Employee has write, create or delete beyond the shipped Employee row is a finding. Shipped Employee rights today [proven from the DocType JSON]: Individual Goal `rwcd`, KPI `rwcd`; the three reading/evidence tables are child tables with no rows of their own. The script's own Frappe field names are **not verified on the sites' version**.

## Open ⚠ decisions for Surbhi

1. **"Review exists" = the Appraisal exists** (recommended) or the review record is first opened? (item 1)
2. **R16 skipped in By KRA cycles** (recommended)? (item 2)
3. **Confirm** appraisals on DTC and Grace are generated by an HR login with Company permissions, not Administrator. (item 3)
4. Her yes, per site, for the Appendix A reads and for the re-run of the access count before switch-on.

## Surbhi's decisions, 20 Dec 2026 ("yes to all recommendations")
1. The lock starts when the employee's Appraisal for the cycle exists (HR generate). Before that she can still tidy up.
2. Skip the R16 copy step in By KRA cycles.
3. Appraisals on DTC and Grace are generated by an HR login with Company permissions. Administrator gets no Company permission; HR is enough.
4. Yes to the Appendix A read-only reads and the access-loss re-count on DTC and Grace, run just before each switch-on.
Approach approved for local build. Not approval to push or deploy.
