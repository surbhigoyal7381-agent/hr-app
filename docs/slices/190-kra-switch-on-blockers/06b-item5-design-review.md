# ALV-719 item 5: fresh security and privacy review of the whole By KRA design

**Reviewer:** `hrms-security-privacy-engineer`, 21 Dec 2026. Risk tier 1.
**Independence:** I did not write slice 178 or 190, their requirements or their code, and I did not review slice 190. I read the earlier reviews (178 `06`, 190 `06`, 190 `00`) only to avoid repeating known items. Every finding below comes from code I read this session, or from a probe I ran.
**Code:** worktree `.claude/worktrees/190-kra-switch-on-blockers`, branch `slice/190-kra-switch-on-blockers`, head **3800b2e6** (origin/dev 45d413dc plus slice 190; dev had not moved when I fetched). Where I say "on main", I read `git show origin/main:` at **d1f88de3**.
**Frappe:** v16.35.0, read from image `alvoraa-app:dev-52f54cf` with `docker run --rm` (`query_report.py`, `permissions.py`, `database/query.py`, `report.py`, `dashboard_chart.py`).
**Probes:** on the slice's own stack (`190-db`, `190-redis`, `190-bench`, site `test_site`, the worktree's code mounted). I started it, ran 6 read-and-roll-back scripts, and stopped it. Every probe ran in one transaction with `commit` and background jobs stubbed out, then rolled back. Afterwards I counted probe users and probe records at 0 each time. Production: **not touched.**
**Labels:** **proven (run)** = I ran it and read the output · **proven (code)** = I read the line · **inferred** = follows from lines I read, not run · **not checked**.

---

## Verdict

**ALV-719 cannot be closed. Do not switch By KRA on for DTC or Grace yet.**

The lock that 178 and 190 built is sound. I found no new way for an employee to raise her own score through the lock. But three doors sit **next to** the lock, and they let people see or change scores they should not:

1. **B1, an HRMS report shows every appraisal score in the tenant to any HR login.** That covers every company and branch, every stage, and the HR person's own score. Proven by running it.
2. **B2, HR in one company can create, change, move and delete another company's measures.** Measures are the inputs to the score. Proven by running it.
3. **B3, any manager with one report, and any HR login, can see every employee's objective % and measure % in the tenant.** In By KRA those numbers *are* the score. Proven by running it.

B1 and B2 are **live on main today** (proven in code at d1f88de3). On DTC and Grace there were 0 appraisals and 0 goals on 18 Dec, and every HR login covered every company. So it is likely that nothing has leaked there yet (inferred from 178 doc 09; I did not re-count). I did not check other tenants. **The first By KRA cycle on DTC or Grace is the moment these doors get data behind them.**

There is also one score-correctness fault (M1) that I would fix before switch-on: in some cases the review counts a different set of measures from the Goals page.

**Must be fixed before switch-on:** B1, B2, B3 (or her decision on B3's within-company part), M1. **Fix or accept in writing:** M2, M3, M4. Everything else can follow.

---

## Threat model in four lines

1. **Who wants it, and what is the cheapest way in?** An employee who wants a better rating. A colleague or manager who is curious about other people's scores. HR in one company looking at another company. The cheapest ways in are standard Frappe and portal calls that were never given the company rule (B1, B2, B3). None of them needs a crafted request beyond a normal API call.
2. **Blast radius:** one person's score (M1, M3, M4); every appraisal in the tenant (B1); every measure in the tenant (B2, B3). It is never cross-tenant: each tenant has its own database.
3. **What By KRA makes possible that was impossible before:** the score becomes a sum the machine works out from approved readings. So a measure's target, its existence and its cycle, and an objective's %, all become **score inputs** or **the score itself**. Old doors that showed or changed "progress" now show or change ratings.
4. **How would we find out?** Mostly we would not. Reports, the tree and list reads leave no log line. Writes leave Version rows, and HR reads those under the same rule. Only refusals are logged, to a file that rotates at about 2 MB (`access.py` 29-68).

---

## Findings

### B1 · Blocker, P0 (permission bypass): the "Appraisal Overview" report shows every appraisal score to any HR login

- **Where:** `hrms/hrms/hr/report/appraisal_overview/appraisal_overview.py` 68-100, `get_data`. It reads `tabAppraisal` with `frappe.qb`, which applies no permission rule. It selects `goal_score` (total_score), `self_score`, `avg_feedback_score` and `final_score` (proven, code). The report's roles are Employee, Employee Self Service, HR User, HR Manager and System Manager (proven, code and site). Frappe checks only the report's roles and role-level `report` on Appraisal (`query_report.py` 43-53; `permissions.py` `has_permission` with no document = role rows only) (proven, code).
- **Scenario (proven, run):** an HR User whose only Company permission is "GCI Company A" ran `frappe.desk.query_report.run("Appraisal Overview")` on `test_site`. `frappe.get_list("Appraisal")` returned **nothing** for her. The report returned **both** test rows: a company-B employee's draft appraisal (4.4 final, self and goal score), and **her own** draft appraisal (3.3). A user with no HR role was refused.
- **Why it matters:** it skips every rule `appraisal_query` (`permissions.py` 447) enforces: company, the HR Review stage rule (SEC-27), and "never your own" (PRIV-1). It also skips the branch. In By KRA the goal score is written onto the Appraisal from generation day and kept up to date (`kra_scoring.resync_frozen_rows` 872). So HR sees everyone's live rating long before HR Review, including their own.
- **This stays true even where HR covers every company.** On DTC and Grace that means HR reads draft-stage scores and their own score.
- **Also reached by:** the "Appraisal Overview" dashboard chart on the Performance workspace (`hrms/hr/dashboard_chart/appraisal_overview`, a report chart; inferred: it runs the same report).
- **Smallest fix:** in `get_data`, read with `frappe.get_list("Appraisal", fields=..., filters=...)` instead of `frappe.qb`, so `appraisal_query` applies. That is one function and one test: HR of company A gets no company-B row, no own row and no row before HR Review. The cheaper option (taking the HR roles off the report with a Custom Role, per site) has to be repeated on every site and every new tenant, so I recommend the code fix.
- **Not checked:** whether any production tenant has appraisals today (teemac, tft, demo, alvoraa.co were not counted).

### B2 · Blocker, P0 (cross-company write): HR in one company can change another company's measures

- **Where:** `performance_api.py` on this branch and on main:
  - `hr_save_kpi` (2650) checks only `_require_hr()`, then creates **or updates** any KPI for any employee.
  - `_require_manages` (212) begins with `if _is_hr(): return`. It is used by `save_kpi` (create), `set_cycle_membership` and `get_cycle_items`.
  - `_require_can_edit_kpi` (224) begins with `if _is_hr(): return`. It is used by `save_kpi` (update), `relink_kpi` and `delete_kpi`.
  - Its sibling `goals_api._require_manages` (441) *is* company-scoped, through `_hr_may_act_for`. That function's docstring (412-424) describes this very bug as fixed. This is lesson 2: the scoped helper has unscoped siblings.
- **Scenario (proven, run):** an HR User scoped to "GCI Company A" (with an Employee record in A) worked on a company-B employee's measure. `_in_hr_scope` said that employee was **out** of her scope. Then:
  - `hr_save_kpi` **created** a measure for him;
  - `save_kpi` **retargeted** his measure from 100 to 1;
  - `set_cycle_membership` **took it out of the cycle**;
  - `delete_kpi` **deleted it**.

  Only `get_cycle_items` refused (it has its own company check). All of this was rolled back.
- **In a By KRA cycle (inferred from `kra_scoring.refuse_changes_after_approval` 605 and `may_change_after_approval` 540):**
  - Once B's review has started or a reading is approved, the lock refuses retarget, move and delete, because `approver_kind` holds HR to `_in_hr_scope`.
  - Before that, all four calls work.
  - **Creating a new measure always works,** because the lock skips new documents (`is_new()` at 610). D1 allows that for the person's own line. It was never meant for another company's HR.
  - **Example:** after generation, and before B's review is first opened, HR of A adds a 0% measure under one of B's objectives. That objective's % halves. The measure is copied into B's review when the review opens, so B's area score and rating fall.
- **Smallest fix:** in `_require_manages`, `_require_can_edit_kpi` and `hr_save_kpi`, replace "any HR role" with "HR in scope for this employee" (`approval_lock._in_hr_scope(employee, user)`, which `hr_cancel_kpi` 2666 already uses). Do it for the KPI's saved employee and for the new one. That is three places, plus one test per call as HR of another company.
- **Exposure today:** DTC and Grace HR logins covered every company on 18 Dec (178 doc 09), so there is no cross-company actor there yet (inferred). A new company or a new HR login with fewer companies opens it.

### B3 · Blocker for the cross-company part, decision for the rest: the goals tree shows everyone's objective % and measure %

- **Where:** `performance_api.get_performance_tree` (2434) with `_scope_employees` (2360):
  - `organisation`: every Active employee in the tenant, for **any user with one report** or any HR role;
  - `team` for HR: the same;
  - `department`: every Active colleague in the caller's department, for **any employee**, no role needed.

  It reads with `ignore_permissions=True`. It returns each objective's `target_value`, `actual_progress`, `progress_pct`, `trajectory` and `status`, and each measure's `target_value`, `actual_value` and `attainment_pct` (`GOAL_TREE_FIELDS` 2346, `KPI_FIELDS` 394) (proven, code). The same code is on main (proven, code).
- **Scenario (proven, run):** a manager with only the Employee and Desk User roles, one report, in "S042 Wave Two Company", called `get_performance_tree(scope="organisation")`. Scope size: 555 people. It returned objectives owned by people in **four companies** (Second Co 064: 32, S010 Second Company: 5, S042: 4, S045: 2), each with `progress_pct` and `target_value`.
- **Why By KRA changes this:**
  - A measured objective's `progress_pct` is the stored figure from approved readings (`recalculate_objective`).
  - An area's % is the plain average of its objectives' %.
  - So the tree shows the building blocks of every colleague's rating.
  - 178's PRIV-1 ("own figures only") is kept on the Goals page (`get_goals_by_area`, and `attach_figures` for the caller only, 2521), but not here.
  - The tree has no `kra` field, so a colleague's area % cannot be read off directly. The objective % can.
- **What I am sure of, and what is her call:**
  - **Cross-company (Grace has 4 companies): must be fixed.** It breaks priority 2 whatever the design intent.
  - **Within one company** ("Whole organisation" for every manager, "My department" for every employee): this is an older design choice (the code comment calls it "a supervisory view"). It was made before these numbers became ratings. **Surbhi decides.**
  - **Fail-closed default until she does:** show the structure, but blank the %, actual and target of anyone outside the caller's own line or HR scope.
- **Smallest fix:** in `_scope_employees`, limit `organisation` and HR's `team` to `hr_scope_companies()` for HR, and to the caller's own company for a manager. Then strip the five number fields for subjects outside line or scope. One function, plus one test per scope.
- **Question for counsel (I am not a lawyer):** does showing a colleague's objective progress to peers fall inside DPDP s.7(i), "for the purposes of employment" (text read 23 Nov 2026, baseline §2)? Or does it need its own notice?

### M1 · Major, P1 for switch-on: the review can count different measures from the Goals page, so the score jumps when the review opens

- **What I read (proven, code):**
  - **Live figure** (Goals page, approval card, the score written at generation): `kra_scoring.load_live` (260). It takes a person's objectives in the cycle, **including future-plan objectives**. It takes their measures **by objective**, whatever cycle each measure is filed under.
  - **Review figure** (used from the first open on, and written onto the Appraisal by `resync_frozen_rows`): `review_items._items_for_review` (339). It takes objectives **without** future plans, and measures **by the measure's own `appraisal_cycle`**.
  - A measure whose own cycle is empty or different is therefore counted live but not copied. Its objective then falls back to its own evidence (`_copy_inputs` 838).
  - Both states are reachable through normal calls. `save_kpi` accepts any `appraisal_cycle`, including blank. `relink_kpi` (2304) moves a measure under a new objective and leaves its cycle unchanged.
- **Scenario (inferred, not run):** objective "Store sales" (By KRA cycle Q1) has measure M1 (filed in Q1, 100%) and measure M2 (filed with no cycle, approved reading 0%). The Goals page and the manager's approval card show 50%. The Appraisal is generated at 50%. On first open the review copies only M1, and the stored score moves to 100%. A careful employee can file a weak measure outside the cycle at creation, before any lock applies.
  - The future-plan case goes the other way: an area that has only a future-plan objective passes the readiness check, then counts 0 in the review.
- **Why it matters:** 178's PRIV-3 says the Goals page, the review and the stored score cannot disagree. Here they do, and the rating can move either way with nobody acting.
- **Smallest fix:**
  - In `_items_for_review`, for By KRA only, copy the measures **of the copied objectives** (`individual_goal in goals`, same employee), whatever their own cycle.
  - In `load_live`, skip `is_future_plan` objectives, the same as the copy does.
  - Add one test for each, comparing `live_figures` with `review_figures` before and after open.

### M2 · Major, P2 (fix or accept in writing): one HR person, three different scopes

Three helpers answer "which people does this HR login look after?" (proven, code):

| Helper | System Manager + HR | Branch limit | Used by |
|---|---|---|---|
| `approval_lock._in_hr_scope` (131) | held to Company permissions | yes | approving readings, `hr_cancel_kpi`, the three goal-comment calls (190 round 3) |
| `approval_lock.hr_scope_companies` (184) | held to Company permissions | **no** | Desk goals, KPIs, audit log, goal Version and Comment, generate (branch added there) |
| `access.permitted_companies` (access.py 238) | **every company** | **no** | Desk **Appraisal** (`appraisal_query` 447, `has_appraisal_permission` 486), Desk **review record** (265, 300), Version and Comment on both, `_assert_hr_rule` (118, every HR review action and the calibration record) |

- **Scenario 1 (proven, code):** an HR Manager + System Manager login with a Company permission for A only opens a company-B Appraisal in Desk, at HR Review. `has_appraisal_permission` asks `permitted_companies`, which gives a System Manager every company. She sees B's KRA rows and final score, and she can edit them (see M4). The same login is refused B's goals in Desk and in the portal (D2).
- **Scenario 2 (proven, code):** an HR User limited to one branch acts as HR on another branch's review in the same company. `_assert_hr_rule` checks company only. She can remove items at HR Review, which in By KRA moves the score. 178's m-4 (branch not applied in Desk) is the same family and is still open.
- **Exposure on DTC and Grace:** the 18 Dec count found every HR login covering every company. **Branch-limited HR logins: not checked.**
- **Smallest step:** extend the switch-on re-count (07 OPS-6) to list HR logins that hold System Manager with fewer companies than the site has, and HR logins with a Branch permission. If both counts are 0, accept in writing until a fix. If either is above 0, route these four permission functions and `_assert_hr_rule` through `_in_hr_scope` first.

### M3 · Major, P2: a manager who has left keeps manager powers over the review

- **Where (proven, code):**
  - `performance_api._employee_id` (62) finds the caller's Employee with no `status = "Active"`.
  - `_is_manager_of` (5443) walks the reporting chain from it, also with no Active check.
  - `_review_actor` (5007) and `_manager_review_record` (3310) use them.
  - ERPNext does not disable a leaver's login, and this codebase has no hook that does (grep for a login or Left check: none found).
  - 178 m-1 fixed this for `get_goal_score` only.
- **Scenario (inferred, not run):** Rohit's status is Left. His login still works. His reports have not been moved to a new manager yet. Asha's By KRA review is in Manager Review. Rohit calls `remove_review_item(<Asha's appraisal>, <her weakest objective's copy>, reason="duplicate")`. `_review_actor` treats him as her manager, and the item comes out of her area average. The score rises, with a reason line that names a person who no longer works there.
- **Same gap in Desk (proven, code):** `permissions.manageable_employees` (113) uses `employee_for` (45) with no Active check, so the leaver still reads his old team's goals and KPIs. The lock itself is safe: `may_change_after_approval` and `approver_kind` both require an Active caller.
- **Smallest fix:** `status = "Active"` in `_is_manager_of`'s own lookup, and in `employee_for` when it is used for the line. Two lines, two tests.

### M4 · Major, P2 (fix or accept in writing): Desk writes on the Appraisal skip every By KRA rule

- **What is allowed (proven, code):**
  - HR User and HR Manager have write and submit on Appraisal (`appraisal.json`).
  - `has_appraisal_permission` allows a write from HR Review on, for HR outside the line.
  - `Appraisal Goal.score` and `per_weightage` are editable fields.
  - No hook checks a By KRA Appraisal on save (hrms `hooks.py` 282-297 has only the metrics, attendance and dotted-line hooks).
- **Scenarios:**
  - (a) HR at HR Review types a KRA score of 5, or changes a KRA weight, and submits. The stored score no longer matches the written sum the employee is shown (`explain` recomputes from the copies). The portal `submit_appraisal` re-applies scores but keeps the edited **weights** (`appraisal_rows` reads weights from the rows, 819).
  - (b) The Appraisal Cycle's own Desk button **Create Appraisals** (`appraisal_cycle.py` 131-222) creates By KRA appraisals from the template. It skips the readiness holds (R12) and the "generate anyway" Comment (SEC-8), and it applies no branch limit.
- **What is logged:** a Version row on the Appraisal (`track_changes` 1). That is all.
- **Smallest fix:** one `validate` hook on Appraisal, for By KRA cycles. Refuse a change to `goals` rows unless the server's own flag is set (the pattern `approval_lock` already uses). Then Create Appraisals and hand edits fail closed. Or accept in writing that HR may override, and say so in the employee's explanation.

### Minor

- **m1 · P3. Anyone with an HR role sets any cycle's status, with no company check and no log.** `hr_set_cycle_status` (2233) uses `frappe.db.set_value`, so no Version row is written. Cycles are shared across a tenant's companies (`hr_create_cycle` stamps the creator's default company). So HR of one company can mark a cycle Completed. That stops every Appraisal save in it (`validate_active_appraisal_cycle`) and lets `attach_ongoing_to_cycle` take its unheld goals. HR can also reopen it. (proven, code)
- **m2 · P3. Generated appraisals carry the generator's default company, not the employee's.** `ap.company = _default_company()` (2907). Our permission rules use the employee's company, so they are not fooled. But Frappe's own Company User Permission filter on `Appraisal.company` then hides a correctly scoped HR's appraisals (fail closed), and B1's report "company" filter is wrong. (proven, code; effect inferred)
- **m3 · P3. Cancel and amend of a By KRA Appraisal.** No code in our apps handles it (grep for `amended_from` and `on_cancel`: none).
  - While it is cancelled, `review_started` is False (`docstatus != 2`), so the person may tidy her own objectives again.
  - The amended Appraisal gets a **new** review record when it is next opened, copied fresh from the live goals. Earlier removals, their reasons and the audit notes stay on the old record. The score is rebuilt from what is live now.
  - Only HR User can cancel and amend (HR Manager has neither in `appraisal.json`). (proven, code; effect inferred)
- **m4 · P3, an evidence gap.**
  - Score reads (report, tree, review screens, Desk) are not logged anywhere.
  - `resync_frozen_rows` rewrites the stored score with `db_update`, so it leaves no Version row.
  - Refusals go to `security.log`, which rotates at about 2 MB.
  - DPDP Rule 6(1)(c) asks for "visibility on the accessing of such personal data, through appropriate logs", and 6(1)(e) asks for logs kept "for a period of one year". Both were read on dpdpa.com, a mirror, on 6 Dec 2026, and are in force from **13 May 2027** per the sources read on 23 Nov 2026 (baseline §2). **I am not a lawyer.** Whether a performance score read needs a log line is a question for counsel.
  - Not a switch-on blocker, but evidence is retrospective: if nobody starts collecting it now, the first year of logs will not exist when an auditor asks for it.
- **m5 · P2, a check, not code: the switch-on tenant read (00 Appendix A) misses three things that decide these findings.**
  - Custom DocPerm on **Employee**: whoever can write `reports_to` chooses who approves their readings. The shipped Employee role is read-only (proven, ERPNext JSON in the image).
  - Custom Role on the **Appraisal Overview** report.
  - Server Scripts of type **Permission Query**: Frappe adds them to every list (query.py 1650).

  Add all three to the read.
- **m6 · P4, operational. Turning the switch off does not stop a running By KRA cycle.** `is_by_kra` reads the cycle's stored mark, not the switch (kra_scoring 161). The mark cannot be changed by any role (`guard_scoring_mark`, AC-15). Switching off only changes new cycles and some labels (`kra_on`). **So there is no product rollback for a cycle already running.** The only ways out are a new cycle or a bench repair. Say this plainly in the switch-on note.

---

## Coverage: who can do what, with the switch on

Stages: setup → objectives and measures → readings → generation → review → final score. Everything here was read in code unless it says "run".

| Who | Create or change objectives and measures | Approve readings | Score | See | Export or print |
|---|---|---|---|---|---|
| Employee | Own, until her Appraisal exists or a reading is approved; after that new items only (D1). Never her own approvals (`approval_lock` 52-122), typed progress on a measured objective (SEC-6) or review items (`_refuse_subject_item_change_when_by_kra`) | Never her own | No manager rating in By KRA (5067); self-rating is not in a portal-built formula (`build_formula`: goal score, plus feedback only if weights are set) | Own Goals page and figures; **department colleagues' objective % through the tree (B3)** | Desk report view of own and subtree goals |
| Direct manager | Report's items, any time (any depth after lock, `may_change_after_approval`) | Yes (direct `reports_to`, Active) | Removes review items with a reason | Line; **whole tenant's objective % through the tree (B3)** | as Employee |
| Skip-level manager | As the manager, after the lock (descendants) | No (direct only) | Review actions via `_is_manager_of` (any depth) | As the manager | as Employee |
| Manager who has left | **Review actions still work (M3)**; lock refused | No (Active check) | **remove items (M3)** | Old team in Desk (M3) | — |
| HR, one company | Measures of **any company** (B2); goals in own company | Own company and branch | HR Review actions, own company, **any branch (M2)** | Desk goals own company; **every appraisal score (B1)**; whole tenant tree (B3) | KPI CSV (company + branch, logged to `security.log`) |
| HR + System Manager | As HR (B2) | Held to Company permissions | **Every company's reviews (M2)** | Desk Appraisal and review record **every company (M2)**; B1; B3 | same |
| CXO / multi-company HR | As HR across their companies | Their companies | Their companies | B1 is not wider than they already have; B3 is | same |
| Administrator | Everything; lock exempt (decision) | No (no Employee) | Cannot generate (D3) | Everything | Everything |

---

## Routes I checked for cross-company reads, and the result

| Route | Result |
|---|---|
| Desk list, `/api/resource`, `frappe.client.get_list` / `get_value` / `get_count`, report view, group-by counts on Individual Goal, KPI, Goal Progress Audit Log | **Closed** by `employee_query_conditions` + hooks (proven, code; 190 tests) |
| Child tables through `get_list(..., parent=...)` (KPI Progress Log, Goal Evidence, Goal Progress Update, Alvoraa Review Item, Appraisal Goal) | **Closed:** Frappe 16 joins the parent and applies the parent's rules (`database/query.py` 1536-1576) (proven, code) |
| `frappe.client.get`, form open, print of goals and KPIs | **Closed** by `has_employee_permission` (proven, code) |
| Version, Comment, timeline of goals and KPIs | **Closed** (190 round 2, re-read) |
| Version, Comment, Desk of Appraisal and review record | Company rule, but **System Manager = every company (M2)** |
| Script report **Appraisal Overview** and its dashboard chart | **Open (B1)**, proven by running |
| Script report Cumulative KPI Readings Check | Scoped (`permitted_employees`) (proven, code) |
| Grace "Performance Score Distribution" chart (group-by on Appraisal) | Uses `frappe.get_list` (dashboard_chart.py 271), so it follows `appraisal_query` (proven, code). This closes the 178 spec gap line 815 |
| Portal: `get_goals_by_area`, `get_goal_score`, HR cycle screens, KPI CSV, calibration | Scoped (by `hr_scope_companies` or `permitted_employees`; SM caveat M2) |
| Portal: `get_performance_tree` | **Open (B3)**, proven by running |
| Portal: `get_cycle_items` | Scoped (refused in the probe) |

## Self-scoring and score-inflation paths

| Path | Result |
|---|---|
| Approve own reading, type own score, edit an approved row, remove an approved row, save a reading row alone | **Refused** (`approval_lock` 52-122 and `refuse_row_save` 106-122, all routes) |
| Cancel, restore, retype, move or delete own objective or measure after generation | **Refused** (190) |
| Change the owner on the save to escape | **Refused** (saved owner used) |
| Move a measure under a By KRA objective, or into a By KRA cycle | **Refused** (190 round 2) |
| New objective after generation (D1) | Allowed, decided 21 Dec. It counts only if the review has not been opened yet, or the manager adds it (copies refresh existing rows only, `refresh_copies_of`) |
| Weak measure filed outside the cycle at creation | **Raises the review score (M1)** |
| Self-rating | Not in a portal-built cycle's formula. HR could edit the formula in Desk (HR's act) |
| Change own `reports_to` to pick an approver | Employee role is read-only on Employee (proven, ERPNext JSON). Tenant Custom DocPerm **not checked (m5)** |
| HR of another company adds a 0% measure | **Lowers someone else's score (B2)** |
| HR edits the Appraisal in Desk | **Overrides the written sum (M4)** |

## The R16 copy path and cycle moves

- By KRA reviews skip R16 (`_items_for_review` 365, proven). The other direction is still open: an old-model review opening while a By KRA review holds an item. That is P4. HRMS refuses overlapping appraisals, so it is rare (`hr_generate_appraisals` skips an overlap).
- `attach_ongoing_to_cycle` (HR, scoped) moves items with `db.set_value`. So no lock runs, and no Version or audit row is written. It moves only items no open review holds, and only from no cycle or a Completed cycle. Combined with m1, that is a way to take unheld goals out of a running cycle. Today only HR in scope can do it.
- `set_cycle_membership` is held by the lock for the owner, but **not company-scoped for HR (B2)**.

## Personal data in scores and comments (DPDP)

- **Purpose:** rating employees for their employment, which is the s.7(i) legitimate use (baseline, read 23 Nov 2026). **Counsel to confirm.**
- **Access the design intends:** the person, their line, and HR of their company and branch, by stage. B1, B2, B3 and M2 break that intent in code.
- **Comments:** goal comments follow the goal's company rule (190 round 3). Review notes (removal reasons) are Comment rows on the review record, under M2's rule.
- **Retention:** no new retention answer in 178 or 190 for scores, copies or Version rows. Same as before: **open.**

## What must exist for each control to be seen working

The lock needs a By KRA cycle, a generated Appraisal and the person's own login. B1 needs at least one Appraisal. B3 needs goals. On DTC and Grace none of these existed on 18 Dec. So "0 refusals" or "0 rows" after release means nothing until the first By KRA cycle has generated appraisals.

## Worries (not findings yet)

- **W-a.** The employee sets her own measure targets at creation. The only check is the manager approving readings, and the approval card shows "1 of 1 = 100%". Probably enough, but by design rather than by structure.
- **W-b.** Old-model objectives in Draft (`docstatus` 0) count in both figures. Whether an objective nobody approved should count is a rule question for the business analyst.

## Not verified, and what I would need

- Production tenants other than DTC, aahr and Grace (whether appraisals exist): a read-only count, on her yes.
- Branch-limited HR logins on DTC and Grace: the extended re-count (M2).
- The production `security.log` sink: needs a read of the live log file.
- M1, M3, M4 and m3 were not run; they are read in code. To run M1 I need a By KRA cycle with a template on the 190 stack, which is about an hour.
- The tree's `department` scope was read in code only: the test site has no goal owners with a department.

## Residual risk

| Risk | Type | Owner | Accepted on |
|---|---|---|---|
| B1, B2: live on main | **Dangerous debt, escalate now** | Surbhi; fix by `hrms-fullstack-engineer` | **Not accepted** |
| B3 cross-company | **Dangerous debt** | Surbhi | **Not accepted** |
| B3 within one company (peers and every manager see objective %) | Decision | Surbhi | **Open** |
| M1 | Temporary debt, fix before switch-on | engineer | **Not accepted** |
| M2, M3, M4 | Fix or accept in writing | Surbhi | **Open** |
| m1-m6 | Temporary debt / note | ticket each | Open |
| D1 new objectives after generation | Intentional trade-off | Surbhi | 21 Dec 2026 |
| Earlier: 190 m1 (System Manager can create audit rows), m2 (Audit Trail page), 178 m-4 (branch in Desk, now inside M2) | as before | as before | Open |

## Escalation

- **Decision needed:** fix B1, B2, B3 (cross-company part) and M1 before By KRA goes on, and decide B3's within-company visibility.
- **Context:** the lock holds. These are neighbouring doors: one HRMS report, three KPI helpers, one tree.
- **Conflict:** delivery speed (priority 8) against cross-company isolation (priority 2) and the person's right to a correct rating (priority 1).
- **Who is affected:** every appraised person on a tenant once appraisals exist: DTC about 503 and Grace about 103 Active people (18 Dec counts).
- **Options:**
  - **(A, recommended)** a small slice: the B1 report read, the B2 three-helper scope, the B3 scope plus number strip, and the M1 copy rule. About six small code changes, each with a test seen to fail first.
  - (B) Switch on, and accept B1 to B3 in writing. I do not recommend this: B1 shows HR their own and everyone's live score from day one.
- **Risk if it waits:** none while the switch stays off and there are no appraisals. Then it becomes real the day the first cycle is generated.
- **Owners:** Surbhi decides. `hrms-fullstack-engineer` builds. `hrms-business-analyst` writes the B3 rule if she wants one. Counsel answers s.7(i) for B3 and the logging question in m4.

## Subtract pass

Removed from my draft:
- a finding on HR seeing measure attainment in the cycle summary (HR already reads it in Desk, so it is no wider);
- a row on child-table reads (closed in Frappe 16, kept as one line in the routes table);
- a finding on peer HR approving each other's readings (normal four-eyes);
- a worry on `_is_manager_of` looping forever (the Employee tree prevents loops).

I kept B3's within-company part as a decision, not a finding, because it was an earlier design choice.
