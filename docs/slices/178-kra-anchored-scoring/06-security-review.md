---
slice: 178-kra-anchored-scoring
ticket: ALV-669
artifact: 06-security-review
author: hrms-security-privacy-engineer
date: 2026-12-16
risk tier: 1
reviewed: branch slice/178-kra-anchored-scoring at 82fc260af (code). Base origin/dev 9c0a5db27. Diff `git diff origin/dev..82fc260af`. The branch tip moved to 6a5b6eaee during the review; that commit adds only 07-devops-inputs.md, so the code reviewed is the same.
method: static review only. No container, no site, no test run, no HTTP call (the a178-* stack belonged to the code reviewer).
status: I recommend; Surbhi decides.
---

# 178 KRA-anchored scoring: security and privacy review

**Please note: I wrote 01c for this slice** (the same agent role, 14 Dec). So I am reviewing code against my own requirements. Finding M-2 below is a gap in **my own** SEC-5 field list, not something the engineer missed. Please ask a second person to read SEC-5 and section 3 of this file.

Labels: **proven in code** (I read the file and line), **proven by the test report** (04 ran it; I did not), **inferred**, **not checked**.

## 0. Verdict

**No P0. No Blocker for landing on `dev` with the switch off.** All the new scoring code runs only when a cycle is marked `By KRA`. No such cycle can exist until the site setting `kra_scoring_new_cycles` is 1 (`kra_scoring.py` 38, 173-185). The parts that run today are the HR company scope (SEC-10, SEC-7). Both narrow access. They do not widen it.

**Two P1 items. They block turning By KRA on for any tenant** (Release B's switch-on), not the code landing. Both let an employee move their own score after their manager approved, with nobody approving the change:

- **M-1.** The lock that freezes a goal once a reading is approved looks only at measure (KPI) readings. A goal with no measures, whose progress updates were approved, is not locked. Its owner can move it to a heavier area.
- **M-2.** A measure's `period_start` and `period_end` are not locked. Changing them changes which approved readings count. My own 01c left them off the list.

Each fix is a few lines in `kra_scoring.py`. **I recommend fixing both before Release B**, because code that lands switched off does not get read again.

**One P2:** the generate call still pulls in other companies' goals and returns their names (M-3). **One P2 that was already there:** HR reads every company's goal-progress history in Desk (M-4). The rest are minor.

## 1. Every SEC and PRIV item from 01c

| Item | Verdict | Mechanism in the diff | Test that proves it |
|---|---|---|---|
| **SEC-1** the guide answers only for self, the Active line, HR in scope | **Met in code; test partly covers it** | `kra_api._may_read_guide` (proven in code): subject must be Active; self by `user_id`; line by `permissions.descendants(me)` with `me` Active and every level Active (`permissions.py` descendants filters `status: Active`); HR by `HR_ROLES`, `not _is_leaver`, `_in_hr_scope` (company and branch; a System Manager is held to their Company User Permissions). A refusal calls `access.refuse(..., "178-SEC-1")`. The missing-subject case returns the same words. `get_my_kras` is unchanged. | `test_kra_scoring_178_access` `test_ac48_the_guide_matrix_over_every_actor` and the leaver, Suspended and HR-leaver test, which reads `security.log` (proven by the test report). **Gaps:** the tests run in the process (`frappe.set_user`), not over HTTP. Two actors from AC-48 are not in the matrix: HR limited to another **branch**, and System Manager + HR User with only Company B asking about Company A. The code handles both (`_in_hr_scope`); no test proves it. |
| **SEC-2** guide keys only | **Met** | `get_kra_guide` returns `{designation, kras}`; each row is `{kra, title, weightage, objectives}`. Cancelled and docstatus-2 goals are left out (proven in code). | `test_ac49_ac41_keys_are_exact...` (proven by the test report) |
| **SEC-3** nobody marks a reading approved except the server | **Met by slice 179; 178 keeps it** | 178 adds one writer of a protected field: `kra_scoring.recalculate_objective` (proven in code, 438-468). It sets `progress_pct` from approved readings only (`hide_waiting=False` counts Approved rows only, through `review_items._load_facts`), then sets 179's `APPROVAL_WRITE_FLAG`. No other new line sets that flag (grep of the diff: one hit). Slice 179's change to `approve_goal_update` is wrapped (`if approved and not is_measured(goal)`), and its flag line is unchanged. | `test_interlock_with_179_the_writer_sets_the_approval_flag`. Its break-test (flag removed, so 179 refuses) is reported in 03 §part 2. The test report did not repeat it. 179's 42+16 tests ran OK. |
| **SEC-4** only the current manager or HR in scope approves, never self | **Met by slice 179** | `approval_lock.approver_kind` (read: Active `me`, `reports_to` direct only, HR not a leaver, `_in_hr_scope`) | 179's tests. I did not re-review 179. |
| **SEC-5** the definition is frozen after an approval | **Partial: M-1 and M-2** | `kra_scoring.refuse_changes_after_approval` on `before_validate` and `before_update_after_submit`; `refuse_delete_after_readings` on `on_trash`; `refuse_membership_change` in `set_cycle_membership`; `hr_cancel_kpi` scoped. `kra` added to the review copy. Who may still change: the line at any depth (Active), or HR in scope; Administrator is exempt (section 3). | `TestTheLockAfterApproval` (7 tests; break-tests reported in 03). Every test uses a **measured** objective. None changes a period. |
| **SEC-6** no typed % on a measured objective | **Met** | `goals_api._refuse_typed_progress_on_measured` in `set_goal_progress` and `submit_goal_update` (rule `178-SEC-6`). The manager's per-measure rating is also refused in By KRA reviews (`save_review_item_rating`). | `ac38`, `ac80` (proven by the test report) |
| **SEC-7** ready list and generate only for people in scope | **Partial: M-3** | `_hr_generate_scope` = `hr_scope_companies()` plus `permitted_branches()`, as one Employee filter. It refuses a System Manager with no HR role, an HR leaver, and Administrator without a Company permission (rule `178-SEC-7`). `hr_ready_list` answers carry names, counts, area ids, template % and goal ids. They carry no key ending `_pct`, `score` or `rating` (proven in code). **But** `hr_generate_appraisals` first calls `attach_ongoing_to_cycle`, which is scoped by `permitted_companies` (M-3). | R TestReadyList, TestGenerate, `ac73` (old cycle scoped) |
| **SEC-8** generate anyway | **Met** | `_by_kra_holds`. The server works out every cause again; the browser only names people. A fix-first person is never forced in. Refuses your own review (`refuse_own_rating`) and HR in the person's line (`refuse_hr_step_in_line`). An id outside the caller's scope is refused (`178-SEC-8`). One Comment per Appraisal: user, time, how many waiting readings or off-role objectives. **No figure** (proven in code). | `ac70_ac71`, `fix_first_cannot_be_forced` |
| **SEC-9** the card's before/after is worked out on the server, for rows the caller may approve | **Met** | `inbox_api._part_goal_updates` calls `kra_scoring.card_figures` only on rows the existing scope already returned. It adds `before_pct`, `after_pct`, `objective`, `measure` and `why`, and never the area figure or the score. `test_home_076` pins the new keys. | R TestTheCard (4) |
| **SEC-10** HR's Desk and REST read follows the company | **Met for Individual Goal and KPI; one older sibling left open (M-4)** | `permissions.employee_query_conditions` and `has_employee_permission`. HR Manager or HR User is held to `hr_scope_companies` (a subquery on Employee.company) OR their own subtree. A System Manager with no HR role, and Administrator, keep today's reach. A System Manager with HR is held to Company User Permissions. Values are passed through `frappe.db.escape`. | `TestHrReadsFollowTheCompany` (4): in-process `get_list` and `has_permission`, not REST over HTTP |
| **PRIV-1** the overall score only in the review, opened on purpose | **Met** | New separate call `performance_api.get_goal_score`. The subject gets the score only at `RATING_RELEASED`. `get_my_goals`, `get_goals_by_area`, `attach_figures`, the tree and `get_my_review` add no score key (`public_objective` / `public_area` whitelist the keys). The existing readers of `Appraisal.total_score` follow the release rule: `get_my_appraisals` 818-825, `get_appraisal_data` `total()`, `hr_api` 1340 and 1522 (all proven in code). Employee has no DocPerm on `Appraisal` in `appraisal.json` (proven), so Desk and REST do not reach it, unless a tenant added a Custom DocPerm (not checked). | `ac76_to_ac79`, `score_is_in_no_other_answer`, `who_may_open` |
| **PRIV-2** no figure in logs, errors, bells, exports | **Met** | Two new `frappe.log_error` calls carry document names only (`kra_scoring.py` 489, `review_items._keep_frozen_rows_equal`). Refusals use `access.refuse`. No new Notification Log, Report, Dashboard Chart, export, print format or `sendmail` (grep of the diff). Throw texts name a cause; the only number is a template total, which is setup data. | `test_ac94_no_figure_reaches_the_security_log_or_the_error_log` and OPS-36. Both break-tested by the test engineer. |
| **PRIV-3** the written sum is the score | **Met** | `kra_scoring.review_figures` is the one function. The Appraisal rows (`appraisal_rows`, `resync_frozen_rows`) and `get_goal_score` (`explain`) both call it. | `ac76_to_ac79` (stored = sum), `ac82_ac87` (a check-in moves nothing) |
| **PRIV-4** no new store of personal data | **Met** | Exactly two fields: Custom Field `Appraisal Cycle.alvoraa_scoring_model` (`review_items.after_migrate`) and `Alvoraa Review Item.kra` (JSON). No new DocType, no `frappe.cache`. The two other JSON changes are field descriptions only. The ready list and the guide are worked out per request. | Diff read (no automated test) |

## 2. Findings

### M-1 · P1 (blocks switch-on) · SEC-5 not met for goals without measures

- **Who:** Asha, an Active employee in a By KRA cycle.
- **State:** she created her own objective "Run the Diwali display" under Sales (10% of her role). It has **no measures**. She logged goal updates, and Rohit approved them. Her objective is at 100%.
- **What she calls:** `goals_api.update_goal(goal_id, kra=<Customer care, 60%>)`, or a REST `PUT /api/resource/Individual Goal/<name>` with `kra`.
- **What happens:** the save goes through. `_require_can_edit` lets her in because she is the creator. `refuse_changes_after_approval` asks `_after_approval`, which calls `has_approved_reading("Individual Goal", name)`. For a goal, that looks **only** at `KPI Progress Log` rows under the goal's measures (`kra_scoring.py` 516-523, proven in code). It finds none, so there is no refusal. But a goal with no measures is scored from its approved Goal Progress Updates and Goal Evidence (`shape_live` `fallback_pct` through `review_items._numbers_for`, proven in code). So her 100% now sits in a 60% area. Her goal score rises with no approval.
- **Why it matters:** this is abuse case A3 in 01c. Its accuracy (DPDP s.8(3) evidence) is what SEC-5 exists for.
- **Fix:** in `has_approved_reading`, for an Individual Goal, also count approved rows in `Goal Progress Update` (`approval_status`) and `Goal Evidence` (`validation_status`) under the goal itself. Then add a test: approve a goal update on a goal with no measures, then the owner moves its `kra` and is refused.
- **Evidence:** a careful read of the code. **I did not run it.** To show it running, I need a bench site with the switch on.

### M-2 · P1 (blocks switch-on) · SEC-5 field list leaves out the reading window. My own omission in 01c

- **Who:** Asha, who created a KPI "New accounts" (Absolute mode, target 10) under a By KRA objective.
- **State:** two approved readings: 10 on 1 Nov, then 6 on 1 Dec. The latest counts, so 60%.
- **What she calls:** REST `PUT /api/resource/KPI/<name>` with `period_end` = 15 Nov.
- **What happens:** the save goes through. `period_end` is not in `kra_scoring.LOCKED["KPI"]` (509-513, proven in code). `review_items.enforce_definition_lock` locks it only while a review holds the measure. Slice 179's lock does not trip, because the stored `actual_value` does not change (`controllers/kpi.py` does not recompute it from the readings). Then `on_kpi_change` recalculates. The reading window is cut to the measure's own period (`review_items._row_window` 624-630). The latest approved reading in the window is now 10, so 100%. The server writes this with its own flag. For Cumulative mode, she can drop readings she does not want in the same way.
- **The same gap for goals without measures:** `Individual Goal.start_date`, `end_date` and `progress_mode` are not locked either.
- **Fix:** add `period_start` and `period_end` to `LOCKED["KPI"]`. Add `start_date`, `end_date` and `progress_mode` to `LOCKED["Individual Goal"]`. Add one test per field.
- **Evidence:** code read, not run (same access needed as M-1). **This is my own requirement gap.** 01c SEC-5 listed target, direction, mode, base, objective, owner and cycle, but not the period.

### M-3 · P2 (fix before release or accept in writing) · generate's first step is still wider than SEC-7

- **Who:** Meena, a System Manager who also holds HR Manager, with a Company permission for Company B only. Or Ravi, an HR User limited to the Delhi branch.
- **What they call:** `performance_api.hr_generate_appraisals(cycle)`. The default is `attach_ongoing=1`.
- **What happens:** the new scope check passes, and it creates reviews only for people in scope. But before that, `attach_ongoing_to_cycle(cycle)` runs (`performance_api.py` 1228-1300, not changed by 178, proven in code). It picks people with `permitted_companies()`. That gives a System Manager **every** company (`access.py` 238-250). It also ignores branch limits. It writes `appraisal_cycle` on their goals and KPIs with `frappe.db.set_value`, which runs no hook, so the new lock is skipped too. Then it **returns their goal and KPI names** in `attached`. So Meena sees Company A's goal names and moves Company A's work into the cycle. In a By KRA cycle, that changes those people's live figures.
- **Why P2, not P1:** it is an older line, the names are goal titles and not scores, and reviews are not created for those people. But SEC-7 says "generate", and this is part of generate.
- **Fix (smallest):** pass the same Employee filter (`_hr_generate_scope`) into the attach step when generate calls it. Better still, have `attach_ongoing_to_cycle` use `hr_scope_companies` and `permitted_branches` itself.
- **Also:** attach commits (`frappe.db.commit()`, line 1299) before `_by_kra_holds` can refuse. So a refused "generate anyway" still leaves the work pulled in. This is minor.

### M-4 · P2, already there before this slice · HR reads every company's goal-progress history

- **Who:** an HR User in Company A.
- **What they call:** `GET /api/resource/Goal Progress Audit Log?fields=["goal_id","old_value","new_value","changed_by"]`.
- **What happens:** they get rows for every company. The DocType gives read to HR Manager and HR User (`goal_progress_audit_log.json`, proven in code). No `permission_query_conditions` or `has_permission` covers it (`alvoraa_goals/hooks.py` 93-119; repo grep, proven in code). These rows hold each objective's old and new %.
- **178's part:** SEC-10 now scopes Individual Goal and KPI by company, so this table is the sibling that was not scoped (lesson 2). 178 adds a new writer of it (`recalculate_objective`, one row per figure change).
- **Fix:** add this DocType to `permission_query_conditions` through `goal_id` → Individual Goal → Employee.company, using the same `hr_scope_companies`. Or accept it in writing.
- **Not checked:** whether `Version` rows on Individual Goal and KPI are readable across companies. `version_query` covers only review records (hooks comment, line 101-104).

### Minor (P3 / P4)

- **m-1 (P3).** `get_goal_score`'s manager branch uses `_require_employee` and `_is_manager_of` (performance_api 62-66, 5411-5422). Neither checks `status = Active` (lesson 3). Scenario: Rohit is Suspended, his login is still on, and Asha still reports to him. He calls `get_goal_score(<Asha's appraisal>)` and gets the full written sum. This is the same reach as the existing `get_my_appraisals` ("your line's always"), so it is not wider than today. But it is a new endpoint built on the old helper. Fix: use the Active lookup that `_may_read_guide` already uses.
- **m-2 (P3).** In `get_goal_score`, the `_is_line_manager` branch also admits the **HR Manager stand-in** for a person with no manager, at every stage. `_is_line_manager`'s own docstring says the stand-in "does not open the review anywhere else". The fix is to pass `direct_only` or leave the stand-in out here.
- **m-3 (P3, operational, not a hole).** Fail-closed side effects that people will notice. (a) An HR login with **no Company permission and no Active Employee record** used to see every goal and KPI in Desk. It now sees none (`employee_query_conditions` returns `1=0`). (b) **Administrator** can no longer open the ready list or generate, unless it holds a Company permission (`hr_scope_companies` reads Administrator's User Permissions; `_hr_generate_scope` refuses). (c) A System Manager + HR with no Company permission loses Desk reach. This is slice 176's rule, and correct, but it needs a line in the release notes. **Not checked:** how many such logins exist on DTC, Grace or PPJ.
- **m-4 (P3).** In Desk, SEC-10 holds HR to the **company**, not the branch (`hr_scope_companies` docstring says so). That matches SEC-10's text. But my 01c §4 said "company and branch". So a Delhi-branch HR still reads Mumbai goals in Desk. The portal paths (guide, ready list, generate) do apply the branch. This is my own inconsistency. Surbhi should say whether Desk must follow the branch.
- **m-5 (P4).** `hrms/.../dotted_line.py` 200 still computes `manager_has_prepared = bool(total_score)`. In a By KRA cycle that reads True from generation onwards. 178 fixed the request at line 121 but not this list. It is a wrong flag, not a leak.
- **m-7 (P3).** `hr_cancel_kpi` now checks `_in_hr_scope`, where before it had no scope at all. But it does not check `_is_leaver`. Scenario: an HR Manager has left, their login is still on, and a Company permission is still present (01c A5). They call `hr_cancel_kpi(<a KPI in that company>)` and the measure is cancelled. Fix: use `approver_kind(...) == "hr"`, or add the `_is_leaver` check.
- **m-6 (P4).** When the line manager or HR deletes a measure with approved readings (Q-A / Q-N1, allowed by her decision), the approvals are deleted with it. Frappe's own Deleted Document record should keep the JSON (inferred; not checked on this Frappe version). That is the only evidence left for a later grievance.

## 3. The focus questions

| Question | Answer |
|---|---|
| Who may call the new endpoints | Four new whitelisted calls, none `allow_guest` (proven in code). `get_kra_guide`: SEC-1 above. `get_goals_by_area`: own record only, with no employee argument. `hr_ready_list`: `_require_hr` (which includes System Manager), then `_hr_generate_scope`, which refuses anyone with no HR company. `get_goal_score`: the subject after release, the line, or HR in a company in scope at HR Review / Completed (`_assert_hr_rule`, company only, the existing review rule). Everyone else is refused with `178-SEC-9`. Role-change detection is not an endpoint. It runs inside the ready list (`kra_scoring.role_moves`), shows only to HR in scope, and the browser never sends a role. |
| `hr_scope_companies` appended to 179's file | Proven in code. It appends only, and does not edit 179's functions. HR Manager or HR User only. A leaver gets nothing. A System Manager with HR gets their Company User Permissions only. Any other HR person gets `permitted_companies` (their Company permissions, else their own Active company). Empty means nothing (fails closed). The branch is left to callers, which `_hr_generate_scope` applies. |
| Leavers | The guide refuses a leaver subject, a Suspended or Left caller (Active `me`, Active descendants) and an HR leaver (`_is_leaver`); tested. Ready list and generate: an HR leaver gets `[]` and is refused. Desk: an HR leaver falls back to their own subtree. `get_goal_score`: not Active-checked (m-1). |
| 179's lock with 178's writer | **Holds.** One flag setter, in the server's recalculation, and the value comes from Approved rows only. A KPI save by anyone triggers `on_kpi_change`, but the stored figure is always the server's own sum. M-1 and M-2 are not 179 gaps. They move **inputs** to that sum. |
| The lock after an approval: By KRA only, Administrator exempt | Accepted by Surbhi (03 line 125, 16 Dec 2026). **My view of the risk.** *By KRA only* is low risk: an Item-weights score is the manager's typed rating, so a target change after rating does not move it. *Administrator exempt* is low to medium. Anyone who knows a tenant's Administrator password can move a score input with no refusal. The Version row then says only "Administrator", so it does not name the person. 179's approval lock still holds Administrator. **Mitigation, not a requirement:** nobody uses the Administrator login for daily work on a tenant. Not checked whether that is true today. |
| No figures in logs | Met (PRIV-2). Detection depends on `security.log`. ALV-391 (memory) found every `security.log` at 0 bytes on the servers. I did not check whether dev or production write it today. |
| No new `ignore_permissions` beyond the strategy | Met. One new use: `kra_scoring.py` 462, `recalculate_objective`, as strategy 4.3 says. The ceiling test row `("alvoraa_goals", "kra_scoring.py"): 1` was added in `test_portal_security_010.py`. The ceiling counts listed files only. No other changed file gains a use (diff grep: one hit). |
| Payload keys | Guide: exact keys, tested. Card: five agreed keys, pinned by `test_home_076`. Ready list: names, counts, area ids, template %, goal ids, and from/to designations; no figure, score or rating. Goals page: `public_objective` / `public_area` whitelists, no `adds` and no total. The goal score goes only through `get_goal_score`. The new portal HTML escapes server text (`gpEsc`/`esc` on titles, names, `why`). |

## 4. What must exist before any of this can be seen working (lesson 1)

On every tenant today there are **zero By KRA cycles**, and the switch is off (the test report says the release check is manual). So in production, SEC-1, SEC-5, SEC-6, SEC-8, SEC-9 and PRIV-1/3 will show **nothing**. A "0 refusals" count would mean nothing. To observe them you need: `kra_scoring_new_cycles = 1` in the site config; a cycle created by `hr_create_cycle` or the wizard; a Designation with an Appraisal Template whose KRAs total 100; goals with a `kra`; and at least one approved reading. SEC-10 and SEC-7 (scope) work from the day it lands.

## 5. Compliance check

| Obligation | Source and date | Verdict for this diff |
|---|---|---|
| DPDP Act s.8(3), accuracy of data used for a decision | Wording read 14 Dec 2026 (01c §7), within 90 days. Not re-read today | PRIV-3 is met. **M-1 and M-2 undermine it**: an input can move without approval |
| DPDP s.8(5), reasonable safeguards | Same | SEC-10 improves this; M-3 and M-4 remain |
| Counsel 18 Sep 2026 (memory note, not the letter): performance records kept for employment + 6 months, then erased | Memory `legal-retention-rules-2026-09` | PRIV-4 met (no new store). **No purge exists** for these records (01c R2, unchanged) |
| GDPR Art 22, EU AI Act | Baseline §4, 24 Aug 2026: **stale (114 days)**, not re-verified | Not relied on. No AI in this slice |
| ⚠ Compliance C (is the score tied to pay?) | 01c §9 | **Still open.** It blocks main per the brief, not this review |

## 6. Not verified, and what I would need

- Nothing was run by me. M-1 and M-2 rest on reading the code. To show them, I need a bench site with the switch on and the two REST calls above, made as the employee.
- HTTP behaviour of every new endpoint and of SEC-10. The tests call the functions in the process.
- Slice 179's own code beyond `approver_kind` and `refuse_self_approval`.
- Whether `ignore_validate` skips `before_validate` on this Frappe version (988e54f). Not needed for the interlock, because both hooks also return on the flag.
- Custom DocPerm rows on Appraisal, KPI, Individual Goal or Goal Progress Audit Log on any tenant (DTC has hand-made rows elsewhere).
- Whether `security.log` is written on dev or production today (ALV-391).
- Version-row read scope for Individual Goal and KPI.

## 7. Worries (I cannot yet write actor, path, data)

- **W1.** `attach_figures` in `get_my_goals` runs a full `live_figures` per team member. That is a performance issue for DevOps. It is mentioned here only because a timeout there could push someone to add a cache, and a cache would be a new store (PRIV-4).
- **W2.** `get_kra_guide` writes the caller-supplied `employee` string into `security.log`. The log line is JSON (the tests parse it), so it is probably safe (inferred). I did not read the formatter.

## 8. Residual risk

| # | Risk | Label | Owner | Accepted |
|---|---|---|---|---|
| R1 | M-1, M-2: score inputs move after approval | **Dangerous debt if By KRA is switched on before the fix. Escalate now** | Surbhi; fix by `hrms-fullstack-engineer` | Not accepted. Open |
| R2 | M-3: generate's attach step is wider than SEC-7 | Temporary debt (the fix above removes it) | Surbhi | Open |
| R3 | M-4: HR reads every company's progress history | Temporary debt, already there | Surbhi | Open |
| R4 | Administrator is exempt from the lock | Intentional trade-off | Surbhi | 16 Dec 2026 (03 line 125) |
| R5 | The lock covers By KRA cycles only | Intentional trade-off | Surbhi | 16 Dec 2026 (03 line 125) |
| R6 | No purge of performance records (from 01c R2) | Temporary debt (feature map A6) | Surbhi | Open |

## 9. Subtract pass

I removed from my draft: a finding on performance of `hr_scope_companies` per document (DevOps owns it); a note on XSS in the ready list (I checked, and `cost` and names are escaped). I first dropped the `hr_cancel_kpi` leaver gap, then put it back as m-7, because a leaver's Company permission is a known shape (01c A5). Nothing in the tables above can go without losing a requirement verdict.
