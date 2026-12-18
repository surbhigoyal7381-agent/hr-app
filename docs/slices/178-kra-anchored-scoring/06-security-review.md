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

---

# Re-review 1 (16 Dec 2026): after fix round 1

**Read:** worktree `.claude/worktrees/178-kra-anchored-scoring`, branch `slice/178-kra-anchored-scoring`, tip **60f755050**. Diff `7731b8297..60f755050` (code: `kra_scoring.py`, `kra_api.py`, `performance_api.py`, `portal.js`, `growth-modals.html`; tests; 03 and 04). The `test_grooming_card_180.py` change is slice 180's, brought in by the rebase onto 123183205, and is not 178's.
**Method:** code read, plus the 04 test report for runs. **I ran nothing that finished.** I tried one probe for the two new findings below on `fresh178`. It stopped at `setUp` (the S178 cycle already existed), because another session was running `test_kra_scoring_178_review` on the same site at the same moment. I stopped there and did not retry. My probe wrote no deletes; its class setup re-saved the S178 users, employees and designation, which are get-or-create. If that review run shows an odd failure, this is the likely cause, and a re-run settles it.
**Same caveat as before:** I wrote 01c. N-1 and N-2 below are gaps in my own SEC-5 field list, missed again in my first review.

## Verdict

**No P0. No Blocker for landing on `dev` with the switch off.** All five items I was asked about are met in code, and each fix has a test that was broken once and seen failing (03, fix round 1 table).

**But By KRA still cannot be switched on for a tenant.** I found two more score inputs the owner can move after an approval: **N-1** (an objective's target, when it has no measures) and **N-2** (an objective's goal type, which drops it out of its area's average). Same class and same priority as M-1 and M-2: **P1, blocks switch-on.** The fix is two words in `LOCKED` and two tests.

## The items

| Item | Verdict | Evidence | Can its test fail? |
|---|---|---|---|
| **M-1** goals with no measures locked after an approved Goal Progress Update or Goal Evidence | **Met** | `kra_scoring.has_approved_reading` 519-532 now returns True for an `Approved` `Goal Progress Update` (`approval_status`) or `Goal Evidence` (`validation_status`) under the goal. Field names and options checked in both child JSONs; they match what `review_items._load_facts` 604-616 counts. The owner cannot take the approved row away to unlock it: 179's `refuse_self_approval` refuses "approved row removed" (`approval_lock.py` 91-92), and `refuse_row_save` refuses a row saved or deleted on its own. The wider check also now covers delete (`refuse_delete_after_readings`) and cycle opt-out (`refuse_membership_change`), which is what SEC-5 asked. | Yes. `test_m1_a_goal_with_no_measures_is_locked...` loops over both tables, so removing either check fails it; break result "PermissionError not raised". `test_m1_a_pending_update_does_not_lock` guards the other side. |
| **M-2** KPI period, goal start/end/progress_mode in LOCKED | **Met for those five fields** | `LOCKED` 510-514. `_lock_value` normalises dates (`review_items.py` 1840-1848), so an unchanged date sent as text is not a false refusal. No code path writes these five fields with `set_value` or SQL, which would skip the hook (grep of both apps, tests excluded). | Yes. `test_m2_the_reading_window_and_goal_dates_are_locked...` asserts each field in turn and that the value did not move, so dropping any one field fails it. |
| **M-3** generate's attach step uses `hr_scope_companies` plus branch | **Met** | `attach_ongoing_to_cycle` 1250-1252 now takes its people from `_hr_generate_scope` (2948-2962: `hr_scope_companies()`, plus `permitted_branches()`, refuses when empty). Same filter as the rest of generate, so the goal names it returns are in scope. | Yes. `test_m3_the_attach_step...` (System Manager + HR Manager with Company B only); break result "Company A goal found". One assertion line is repeated; harmless (P4). |
| Is narrowing the stand-alone `attach_ongoing_to_cycle` safe? | **Yes** | Its only caller in code is `hr_generate_appraisals` 2848, which already applies the same scope at 2843 (grep of .py, .js, .html, .json; only test files besides). No portal or Desk button calls it. It stays whitelisted, so it is still reachable by `/api/method`, now narrower. Who loses reach: a System Manager with no HR role, System Manager + HR with no Company permission, Administrator with no Company permission, and branch-limited HR (now held to the branch). That is the SEC-7 rule. It needs one line in the release notes with m-3 above. Not fixed and still minor: the attach step commits (1299) before `_by_kra_holds` can refuse. |
| **m-1** `get_goal_score` requires an Active manager | **Met** | `performance_api.py` 3123: the manager branch now needs `Employee(me).status == "Active"`; a Suspended manager falls through to the HR check (which refuses an HR leaver through `_is_leaver`) and then to the `178-SEC-9` refusal. | Yes. `test_m1_a_suspended_manager...` first proves the Active manager gets 77.5, then the refusal; break result "PermissionError not raised". |
| **SEC-2** guide answer has a third key `by_kra` | **Met. It leaks nothing** | `kra_api.get_kra_guide` 158-193. The SEC-1 refusal (163-165) still runs first, so only an entitled caller ever sees `by_kra`. `by_kra` is 0 or 1 and says how the person's current cycle is scored: a cycle setting, not a figure about the person. When 0, the answer is exactly `{designation, by_kra: 0, kras: []}` (no areas, no counts). When 1, the row keys are unchanged. | Yes. The exact-key test now pins three keys; `test_ac51_in_an_item_weights_cycle...` pins the whole old-cycle answer with `assertEqual`. |
| The refusal path still hides the select | **Met in code; not proven by a test** | `portal.js` `gpLoadKraGuide` catch branch: on a "not shown to you" refusal it calls `gpShowKraSelect(false)` (display none, `aria-hidden`, tabindex -1), clears the options, and shows the words. A late `get_my_kras` answer cannot refill it, because `gpFillKraSelect` returns early while the select is hidden. | **Partly.** The DOM test (`portal_kra_178_test.js` 139-142) checks only the refusal **words**. No assertion that the select is hidden or empty after a refusal, so removing `gpShowKraSelect(false)` from that branch would pass. Add one line: select `display === "none"` and no options with a value. |

## New findings

### N-1 · P1 (blocks switch-on) · an objective with no measures can have its target moved after approval

- **Who:** Asha, Active, in a By KRA cycle. **State:** her own objective under Sales has no measures, target 100, and an approved goal update of 50 (50%).
- **What she calls:** `goals_api.update_goal(goal_id, target_value=50)`. `_require_can_edit` lets the creator in; the goal is a draft (docstatus 0), so the docstatus check passes.
- **What happens:** `refuse_changes_after_approval` checks only the fields in `LOCKED["Individual Goal"]` (510-511), and `target_value` is not one of them. So the save goes through. The live figure reads the goal's current `target_value` (`load_live` 271, 279) and divides by it (`review_items._numbers_for`: `progress = min(actual / target * 100, 100)`). Her objective goes from 50% to 100% with no approval. M-1 locked this goal's **area**, not its **target**.
- **Window:** from the approval until generate. After that the review copy freezes `target_value` (`review_items.DEFINITION_FIELDS` 223-226; inferred from the field list, not traced end to end).
- **Evidence:** proven in code, not run (see Method).

### N-2 · P1 (blocks switch-on) · changing an objective's goal type drops it out of the area's average

- **Who:** Asha. **State:** two objectives under Sales: one at 100% and one at 10%, both with approved readings (either kind: measured or not). Sales reads 55%.
- **What she calls:** `goals_api.update_goal(<the 10% goal>, goal_type="Development")`.
- **What happens:** `goal_type` is not in `LOCKED`, so the save goes through. `compute` leaves any objective that is not `Business` out of its area (`_why_it_counts_nowhere` 150-151, "development"), and the area is a plain average of what is left (`compute`: `sum(pct) / len(names)`). Sales jumps to 100%. This is a "soft cancel": a real cancel is locked (`cancelling`, 581), this is not.
- **Evidence:** proven in code, not run.

**Fix for both (smallest):** add `"target_value"` and `"goal_type"` to `LOCKED["Individual Goal"]`, and one test each, shaped like `test_m2_the_reading_window...` (owner refused, value unchanged, manager allowed). Locking `target_value` on a **measured** objective too is the simpler rule. There the measures carry the score, so the lock costs the owner a little freedom and protects nothing. I recommend it anyway, because one rule is easier to test than two.

### Minor (P4)

- **n-3.** `get_goal_score`'s line check (`_is_manager_of` 5417-5428) still walks the chain without checking that the managers in the middle are Active, and looks the caller up by `user_id` with no status filter. A person with two Employee records (one Left, one Active) could match on either. This is no wider than `get_my_appraisals` today.
- **n-4.** In a By KRA cycle the old select now shows the caller's **own** areas while the guide call runs, and again if the call fails. A goal saved in that moment can carry an area that is not on the subject's role. It then counts nowhere and shows in HR's ready list as `off_role` (`_why_it_counts_nowhere` 154-155). No score moves and no other person's data is shown. The engineer flagged this cost in 03. It needs Surbhi's acceptance, not a fix.
- **m-2 from the first review** (the HR stand-in opens `get_goal_score`) is unchanged and still open.

## Nothing new found in

- `hr_ready_list`'s new `anyway_people` keys: employee ids that are already in `people`, for the same in-scope caller. No new data.
- `pfMoreLink`: the cycle is URL-encoded and the words are escaped; the Desk list it opens is held by SEC-10's company scope.
- `shape_live` stamping `approved_on=now` on the counted copy: only on the approver's card, and only the two figures already agreed.
- The new test `tearDown` with raw SQL clears `appraisal_cycle` on rows tagged to `S178 %` cycles. It is test code on the test site only.

## Residual risk (updated)

| # | Risk | Label | Owner | Accepted |
|---|---|---|---|---|
| R1 | M-1, M-2: score inputs move after approval | Closed by fix round 1 | — | — |
| R1b | **N-1, N-2: target (no measures) and goal type move after approval** | **Dangerous debt if By KRA is switched on before the fix. Escalate now** | Surbhi; fix by `hrms-fullstack-engineer` | **Not accepted. Open** |
| R2 | M-3: attach wider than SEC-7 | Closed. The commit-before-refusal minor stays: temporary debt | Surbhi | Open (minor) |
| R3 | M-4: HR reads every company's progress history | Temporary debt, now ticket **ALV-713** | Surbhi | Open |
| R4 | Administrator exempt from the lock | Intentional trade-off | Surbhi | 16 Dec 2026 |
| R5 | Lock covers By KRA cycles only | Intentional trade-off | Surbhi | 16 Dec 2026 |
| R6 | No purge of performance records | Temporary debt (feature map A6) | Surbhi | Open |
| R7 | n-4: the caller's own areas show briefly, so an off-role area can be saved | Acceptable simplification | Surbhi | **Not yet accepted** |
| R8 | The refusal path's "select hidden" has no test | Temporary debt (one DOM assertion removes it) | `hrms-test-automation-engineer` | Open |

## Not verified

- N-1 and N-2 were not run (probe collided with another session's run on `fresh178`; see Method). To show them: one in-process test each as above, on a site nobody else is using.
- Nothing over HTTP. The tests call the functions in the process.
- That the review copy freezes `target_value` and the goal type for the whole review (I read the field list only).

## Subtract pass

Removed from my draft: a note on the KPI string-date type error the engineer saw while breaking the M-2 test (not a security issue); a re-check of SEC-1 actors (no SEC-1 code changed apart from the new lines after the refusal). Nothing else can go without losing a verdict.

---

# Re-review 2 (17 Dec 2026): after fix round 2

**Read:** worktree `.claude/worktrees/178-kra-anchored-scoring`, branch `slice/178-kra-anchored-scoring`, tip **bd575cf94** (rebased onto origin/dev 193f1c26f). Fix code is **af2ddcd39**. Notes: 03 and 04, "Fix round 2".
**Method:** code read of the fix diff, plus a sweep of every Individual Goal, KPI and fact-row field that `load_live`, `shape_live`, `compute` and `review_items._load_facts` / `_numbers_for` read. **One probe run** on `fresh178` (container `a178-bench`), as Administrator, the HR user `s010.s178.hr@example.com` and the employee `s010.s178.emp@example.com` (S178Emp, HR-EMP-00002, Alvoraa Test Company), using my own records named `SR2 …` and my own cycle `SR2 probe cycle`. Results below.
**Probe hygiene, said plainly:** the probe was meant to roll back, but something on the `update_goal` path committed, so my two `SR2` goals, two evidence rows, two audit rows, two Version rows and the `SR2 probe cycle` stayed on the site for about 30 seconds (03:11:48 to about 03:12:15 UTC). I deleted all of them by name and re-counted: 0 left. A run of `TestGuide` and `TestTheLockAfterApproval` on `fresh178` started at 03:12:11 UTC, inside that window. While it existed, `SR2 probe cycle` was the company's current cycle for S178Emp. **If that run shows an odd failure, my probe is the likely cause, and a re-run settles it.** No shared S178 fixture was re-saved.
**Same caveat as before:** I wrote 01c, so the two new findings below are again gaps in my own SEC-5 field list.

## Verdict

**No P0. No Blocker for landing on `dev` with the switch off.** All five items I was asked about are met, and each fix has a test with a recorded break result.

**By KRA still cannot be switched on for a tenant.** The sweep found two more score inputs the owner can move after an approval, and I demonstrated both:

- **N-3** (P1, blocks switch-on): the owner can **un-cancel** an objective that HR or the manager cancelled.
- **N-4** (P1, blocks switch-on; also a gap in what is already live): the owner can **re-date an approved evidence row** that has no date of its own, by changing its `upload_date`.

Each fix is one line plus one test. After those two, I see no other owner-movable score input, and I would call By KRA safe to switch on from a security view (M-4 stays on ALV-713, and counsel's and DevOps's switch-on items are separate).

## The items

| Item | Verdict | Evidence | Can its test fail? |
|---|---|---|---|
| **N-1** `target_value` locked | **Met** | `kra_scoring.LOCKED["Individual Goal"]` 511-512. The old rule in `controllers/goal.py` 30-37 ("Cannot change target after progress has been recorded") only fires when `actual_progress > 0`; the new lock does not depend on that. | Yes. `test_n1_n2_target_and_goal_type_are_locked...`; 03 break result "PermissionError not raised : target_value". Not re-broken by me. |
| **N-2** `goal_type` locked | **Met** | Same tuple. A new goal is not affected (`is_new()` returns early, 579). | Yes. Same test; break result "PermissionError not raised : goal_type". Not re-broken by me. |
| **N1** guide answers old cycles before the reader check | **Met. Leaks no personal data** | `kra_api.get_kra_guide` 163-174. `cycle_by_employee` (`goals_api` 147-159) has a key for every Employee that exists, whatever their status, so the early answer is the constant `{"designation": "", "by_kra": 0, "kras": []}` for any signed-in caller with the goals feature. Nothing in it is about the person. A name that is not an Employee is not in the map and still reaches the refusal. Guest cannot call it (whitelist without `allow_guest`). See n-5 for the one small thing it does reveal. | Yes. `test_n1_in_an_item_weights_cycle...` first proves both actors are refused in a By KRA cycle (so the old-cycle answer is the early return), then checks the exact answer and no log line. Break result "test errors with PermissionError". |
| **`kra_on`** in `get_my_review` | **Leaks nothing** | `performance_api.py` 4547. It is 0 or 1 from the site switch (`kra_scoring.new_cycles_on`, exactly "1"), a setting of the tenant, not a fact about a person. It is added after the existing access checks (`get_my_review` 4463-4470: not-permitted throw, `_assert_hr_can_view`, refusal). | Yes. Server test pins six switch values; JS tests cover both labels. |
| **5a** refused call keeps the select hidden | **Met. Now proven** | `portal_kra_178_test.js` 143-144 assert `display === "none"` and no option with a value after a refusal. This closes R8. | Yes. Break result "got "" want "none"". |

## The sweep: every field the score reads

| Record | Field | Locked after an approval? |
|---|---|---|
| Individual Goal | employee, appraisal_cycle, kra, start_date, end_date, progress_mode, target_value, goal_type | Yes (`LOCKED`) |
| Individual Goal | status → Cancelled | Yes (`cancelling`, 581) |
| Individual Goal | status Cancelled → anything else | **No. N-3** |
| Individual Goal | docstatus 2 (cancel a submitted goal) | Not reachable by the owner: the Employee role has no `cancel` right on Individual Goal (DocType JSON). |
| Individual Goal | delete | Yes (`refuse_delete_after_readings`) |
| KPI | individual_goal, target_value, direction, progress_mode, baseline_value, employee, appraisal_cycle, period_start, period_end | Yes |
| KPI | status → Cancelled | Yes (any reading) |
| KPI | status Cancelled → anything else | **No. N-3 (inferred, same code path; not run)** |
| KPI Progress Log, Goal Progress Update | value, log_date | Yes (179, `approval_lock._STATUS`) |
| Goal Evidence | value, extracted_date | Yes (179) |
| Goal Evidence | upload_date (the date used when extracted_date is empty, `review_items._evidence_date` 712-713) | **No. N-4** |
| Goal Evidence | creation (last fallback) | Not writable by a save. |
| weightage (both), actual_value, actual_progress, progress_pct | Not read by `compute` in a By KRA cycle, or held by 179's `_PARENT_FIELDS`. |

## New findings

### N-3 · P1 (blocks switch-on) · the owner can un-cancel an objective HR or the manager cancelled

- **Who:** Asha (the probe used S178Emp), Active, in a By KRA cycle. **State:** two of her own objectives under Sales, one at 100% and one at 10%, both with approved evidence. Sales reads 55. HR cancels the 100% one (`goals_api.update_goal(g, status="Cancelled")` as HR, allowed). Sales reads 10.
- **What she calls:** `goals_api.update_goal(g, status="Active")`. `_require_can_edit` lets the creator in; the goal is a draft.
- **What happens:** `refuse_changes_after_approval` (572-593) treats only a change **to** Cancelled as cancelling, and `status` is not in `LOCKED`. So her save goes through and Sales goes back to 55. She reverses an approver's decision about her own score with no approval. The same function guards KPI, so a cancelled measure can be restored the same way through a REST save of a KPI she created (inferred from the same code; not run).
- **Evidence (run):** probe output `after HR cancel Cancelled [('S178 Sales', 10.0, …)]`, then `OWNER UN-CANCEL ALLOWED`, then `after owner Active [('S178 Sales', 55.0, …)]`.
- **Fix (smallest):** in `refuse_changes_after_approval`, count a change **out of** Cancelled the same as a change into it, for example `cancelling = (doc.get("status") == "Cancelled") != (before.get("status") == "Cancelled")`, with the refusal words covering both. One test: HR cancels, owner un-cancels and is refused, status unchanged, HR may.

### N-4 · P1 (blocks switch-on) · the owner can move an approved evidence row into the review window

- **Who:** Asha. **State:** an objective with no measures and one approved evidence row of 90 whose `extracted_date` is empty and whose `upload_date` is 200 days ago, outside the cycle. Sales reads 0.
- **What she calls:** a normal permission-checked save of her own Individual Goal (`frappe.get_doc`, change the row's `upload_date` to now, `save()`), which is what `PUT /api/resource/Individual Goal/<name>` does. The Employee role has write on Individual Goal and `has_employee_permission` lets the creator write.
- **What happens:** 179's lock (`approval_lock._STATUS`, line 28) freezes an approved evidence row's `value` and `extracted_date`, not its `upload_date`. The figure dates such a row by `upload_date` (`review_items._evidence_date` 712-713). So the row moves into the window and counts. In Absolute mode she can also make an older, higher reading the "latest" one.
- **Evidence (run):** probe output `g3 only, before [('S178 Sales', 0.0, …)]`, `OWNER UPLOAD_DATE MOVE ALLOWED (permission checked save)`, `g3 only, after [('S178 Sales', 90.0, …)]`.
- **Reach beyond this slice:** `_load_facts` also feeds review copies in item-weights cycles, and 179 is on `main`. So this hole is very likely in what is already live, not only behind the switch (inferred from the shared code; I did not check production, and must not).
- **Fix (smallest):** add `"upload_date"` to the `evidence_items` frozen fields in `approval_lock._STATUS`, plus one test. Needs a ticket of its own because it changes 179's live lock.

### Minor (P4)

- **n-5.** The N1 early return is a small yes/no oracle. A signed-in person with the goals feature can tell an Employee ID that exists in a company whose current cycle is not By KRA (empty answer) from one that does not exist (refusal), and no refusal line is written for the first kind. Employee IDs are sequential, and the cycle's scoring mode is a setting, not personal data. Same site only. I accept this as an acceptable simplification; no fix asked.
- **n-6.** The old-cycle answer now carries `designation: ""` even for an entitled caller, where before it carried the real one. Not a security point; for the code reviewer to confirm nothing on the form reads it in an old cycle.

## Residual risk (updated)

| # | Risk | Label | Owner | Accepted |
|---|---|---|---|---|
| R1b | N-1, N-2 | Closed by fix round 2 | — | — |
| R1c | **N-3: owner un-cancels; N-4: owner re-dates approved evidence** | **Dangerous debt if By KRA is switched on before the fix. Escalate now** | Surbhi; fix by `hrms-fullstack-engineer` | **Not accepted. Open** |
| R1d | **N-4 in the live item-weights model (179 on main)** | Dangerous debt: needs a ticket and Surbhi's call on timing | Surbhi | **Not accepted. Open** |
| R2 | M-3 commit-before-refusal minor | Temporary debt | Surbhi | Open (minor) |
| R3 | M-4: HR reads every company's progress history | Temporary debt, ALV-713 | Surbhi | Open |
| R4, R5 | Administrator exempt; lock covers By KRA cycles only | Intentional trade-offs | Surbhi | 16 Dec 2026 |
| R6 | No purge of performance records | Temporary debt (feature map A6) | Surbhi | Open |
| R7 | Brief flash of own areas | Acceptable simplification | Surbhi | 17 Dec 2026 (her answer to the coordinator) |
| R8 | Refusal path's hidden select had no test | Closed by fix round 2 | — | — |
| R9 | n-5 guide oracle | Acceptable simplification | Surbhi | Not yet accepted |

## Not verified

- I did not re-break the N-1, N-2, N1 or 5a tests myself; I rely on the break results in 03.
- N-3 for KPI (un-cancel a measure) is inferred from the shared function, not run.
- Nothing over HTTP; the probe called the functions in the process. The N-4 save was permission-checked (`save()` without `ignore_permissions`), which is the REST path's check.
- Whether production holds approved evidence rows with an empty `extracted_date` (which decides how much N-4 matters there today). That needs a read-only count on production by someone allowed to run one.

## Subtract pass

Removed from my draft: a full re-check of SEC-1 actors (only the new early return changed, and its answer is constant); a note on why the probe's rollback did not hold (a data-integrity question, not a security finding here). Nothing else can go without losing a verdict.

---

# Re-review 3 (17 Dec 2026): after fix round 3

**Correction first.** Re-review 2's sweep said "Individual Goal, status → Cancelled: locked". That is true only for a document save. `hr_api.update_goal_status` writes the status with `frappe.db.set_value`, which runs no hook, so the lock never sees it. I missed this sibling writer in rounds 1 and 2 (lesson 2: a scoped path has unscoped siblings).

**Read:** worktree `.claude/worktrees/178-kra-anchored-scoring`, branch `slice/178-kra-anchored-scoring`, tip **4c777f9b4**. Fix code **b3f6a5768**, test fix **645dc81dd**. Notes: 03 and 04, "Fix round 3".
**Method: code reading only.** No probe and no write on `fresh178`, because a code reviewer was running tests there. For test results and break results I rely on the engineer's 03 and 04 (all runs on `fresh178`). I re-broke nothing myself.
**Same caveat as before:** I wrote 01c, so findings R3-1 and R3-2 are gaps in my own SEC-5 list.

## Verdict

**No P0. Still no Blocker for landing on `dev` with the switch off.** N-4 and N6 are met. N-3 is met on the save path for both Individual Goal and KPI.

**By KRA still cannot be switched on for a tenant.** The sweep found two more ways the owner can change an approved objective's place in the score:

- **R3-1** (P1, blocks switch-on): `hr_api.update_goal_status` lets the owner cancel **or** un-cancel her own objective with no hook. This undoes N-3 for Individual Goal and also gets round the original cancel lock.
- **R3-2** (P1, blocks switch-on): `is_future_plan` is not locked, and the review copy leaves out any objective with that tick.

Each fix is small (below). After both, I see no other score input the owner can move after an approval.

## The items

| Item | Verdict | Evidence | Can its test fail? |
|---|---|---|---|
| **N-3** Individual Goal, save path | **Met** | `kra_scoring.refuse_changes_after_approval` 582-583: `cancelling` is now true for a change into **or** out of Cancelled. `_after_approval(..., True)` for an Individual Goal still asks `has_approved_reading` (563-569). Hooks: `alvoraa_goals/hooks.py` 18-28 (before_validate and before_update_after_submit). | Yes. `test_n3_...` (`_access` file) loops KPI then Individual Goal. 03 break: "PermissionError not raised : KPI" (the loop stops at the first doctype; both share one line of code). |
| **N-3** KPI | **Met** | Same function (hooks.py 64). A KPI un-cancel needs only **any** reading to be locked (stricter, fails closed), with its own message. I found no endpoint that sets a KPI's status without a hook apart from `performance_api.hr_cancel_kpi` 2676, which is HR-in-scope and only cancels. | Yes, same test. |
| **N-3** HR and the line can still restore | **Met** | `may_change_after_approval` (540-554) is unchanged: Administrator, the approver (`approver_kind`) or the line above. The test restores as HR and cancels as the manager for both doctypes. | Yes, the test asserts status after each actor. |
| **N-3** Individual Goal, other writer | **Not met. See R3-1** | `hr_api.update_goal_status` 3866-3885. | No test covers it. |
| **N-4** `upload_date` frozen (ALV-716) | **Met** | `approval_lock._STATUS` 28 lists `upload_date` with `value` and `extracted_date`. `_same_form` 41-42 compares it as `cstr(getdate(value))`, the same day-level form `review_items._evidence_date` 712-713 reads, so a move to another day is refused and a re-sent value in another format is not. An empty value compares as "" (line 37), so clearing it is also a change. A same-day time change passes, and the figure cannot see it. | Yes. `test_alv716_...` (179 QA file). 03 breaks: field removed gives "PermissionError not raised"; date branch removed makes the re-send refused. |
| **N6** `by_kra`, `kra_on` in `get_manager_review` | **Leak nothing** | `performance_api.py` 5394-5396. `by_kra` is the cycle's stored scoring mark and `kra_on` is the site switch. Neither is about a person. Both are added after the existing gates in the same function: `_require_review_view` (5316, never the subject, right for the view) and the PRIV-2 self-review refusal (5317-5321). | Yes. Server test pins switch "1", two views, then an item-weights cycle. 03 break: KeyError 'by_kra'. |
| **n-5 / N7** guide oracle | **Accepted** | Surbhi accepted it on 17 Dec 2026 (recorded in 03, fix round 3). | — |

## New findings

### R3-1 · P1 (blocks switch-on) · the owner can cancel or un-cancel her own objective through `update_goal_status`

- **Who:** Asha, Active, in a By KRA cycle, on a tenant with the goals feature. **State:** two of her objectives under Sales, one at 100% and one at 10%, each with an approved reading. Sales reads 55.
- **What she calls:** `POST /api/method/alvoraa_portal.hr_api.update_goal_status` with `goal_id` = the 10% objective and `new_status` = `Cancelled`. The portal goal drawer offers this as a status select when `canEdit` is true (`portal.js` 18430-18441, `updateGoalStatus` 18634-18638).
- **What happens:** the endpoint lets her in because `goal_employee == emp.name` (3876-3882), then runs `frappe.db.set_value("Individual Goal", goal_id, "status", new_status)` (3884). `set_value` runs no `before_validate`, so `refuse_changes_after_approval` never runs. The live score drops cancelled objectives (`kra_scoring._why_it_counts_nowhere` 148), and so does the review copy (`review_items._items_for_review` 349). Sales goes to 100. With `new_status` = `Active` she can also restore an objective that HR or the manager cancelled, which is N-3 again.
- **Evidence:** verified in code, the lines above. **Not run** (no probes this round). The endpoint has been on `main` since 24 Aug 2026 (`db11fbcbd`); it is the By KRA lock that it gets round, so the harm sits behind the switch.
- **Also seen, outside this slice:** the same endpoint treats anyone with HR Manager or HR User as allowed for any goal (`is_hr`, 3877-3878), with no company scope. That is an HR user changing the status of another company's goals, on `main` today. It needs its own ticket, like M-4.
- **Fix (smallest):** in `update_goal_status`, before the write, ask the same question as the save path. Either save through the document (`get_doc`, set status, `save`) so the hooks run, or call one shared guard taken from `refuse_changes_after_approval` (cycle is By KRA + approved reading + status crosses Cancelled + `not may_change_after_approval`). The engineer should pick the one that does not break a submitted goal's status change. One test: owner cancel and un-cancel through the endpoint are refused, HR in scope and the manager may.

### R3-2 · P1 (blocks switch-on) · the owner can tick "Future Planning Goal" on an approved objective, and the review leaves it out

- **Who:** Asha. **State:** a draft objective at 10% under Sales with an approved reading. Her review copies have not yet been taken (they are taken when the review is first opened, `review_items.open_review`). That is the normal state for the whole cycle.
- **What she calls:** a permission-checked save of her own Individual Goal with `is_future_plan = 1`, for example `PUT /api/resource/Individual Goal/<name>`. The Employee role has write on Individual Goal (DocType JSON, 284-286), the field has no permlevel (JSON 177-180), and the creator may write (as in N-4).
- **What happens:** `is_future_plan` is not in `kra_scoring.LOCKED["Individual Goal"]` (511-512), so the save goes through. When the review copies are taken, `review_items._items_for_review` filters `"is_future_plan": ["!=", 1]` (350, and 374 for held goals), so the objective is not copied. `review_figures` then scores from the copies (`_copy_inputs`), and Sales reads 100 in the review. The live Goals page still counts it (`load_live` does not filter on it), so the page and the review disagree.
- **Evidence:** verified in code, the lines above. **Inferred end to end, not run.** A submitted goal is not exposed: the field is not allow-on-submit.
- **Fix (smallest):** add `"is_future_plan"` to `LOCKED["Individual Goal"]`. Note that `review_items._lock_value` compares a Check field with `cstr`, so a REST `false` against a stored `0` would read as a change and refuse a harmless save. Compare Check fields as integers. One test: owner ticks it after an approval and is refused; HR may.

## The sweep, updated

The Re-review 2 table still stands, with these changes:

| Record | Field or path | Locked after an approval? |
|---|---|---|
| Individual Goal | status Cancelled ↔ anything, through a save | **Yes** (N-3, 582-583) |
| Individual Goal | status, through `hr_api.update_goal_status` | **No. R3-1** |
| Individual Goal | `is_future_plan` (decides whether the review copies it) | **No. R3-2** |
| KPI | status Cancelled ↔ anything | Yes (save path; no other owner writer found) |
| Goal Evidence | upload_date | **Yes** (N-4, ALV-716) |
| KPI, Individual Goal | `appraisal_cycle` through `performance_api` 1289/1295 (`set_value`) | Not an owner path: the claim step is reached only through the cycle tools, and `refuse_membership_change` covers `set_cycle_membership` (Q-N1). Read, not re-traced this round. |

The review copy reads `employee`, `appraisal_cycle`, `docstatus`, `status`, `is_future_plan`, `start_date`, `end_date` to choose objectives, and `employee`, `appraisal_cycle`, `status`, `period_start`, `period_end` to choose measures (`_items_for_review` 338-389). After R3-1 and R3-2, every one of those is locked or out of the owner's reach.

## Can By KRA be switched on, from a security view?

**Not yet. Yes after R3-1 and R3-2 are fixed and each has a test that has been seen to fail.** I see no other owner-movable score input. M-4 / ALV-713 stays separate, as do counsel's and DevOps's switch-on items.

## Residual risk (updated)

| # | Risk | Label | Owner | Accepted |
|---|---|---|---|---|
| R1c | N-3 (save path) and N-4 | Closed by fix round 3 | — | — |
| R1d | N-4 in the live item-weights model (179 on main) | Closed in code by ALV-716; reaches production only with the next release | Surbhi (release timing) | Open until released |
| R1e | **R3-1 and R3-2: two more owner paths round the lock** | **Dangerous debt if By KRA is switched on before the fix. Escalate now** | Surbhi; fix by `hrms-fullstack-engineer` | **Not accepted. Open** |
| R1f | `update_goal_status` lets HR change any company's goal status (on main) | Temporary debt; needs a ticket | Surbhi | **Open** |
| R2 | M-3 commit-before-refusal | Temporary debt | Surbhi | Open (minor) |
| R3 | M-4: HR reads every company's progress history | Temporary debt, ALV-713 | Surbhi | Open |
| R4, R5 | Administrator exempt; lock covers By KRA cycles only | Intentional trade-offs | Surbhi | 16 Dec 2026 |
| R6 | No purge of performance records | Temporary debt (feature map A6) | Surbhi | Open |
| R7 | Brief flash of own areas | Acceptable simplification | Surbhi | 17 Dec 2026 |
| R9 | n-5 / N7 guide oracle | Acceptable simplification | **Surbhi** | **17 Dec 2026** |

## Not verified

- Nothing was run by me this round. R3-1 and R3-2 are code reads. To show them: one in-process test each, on a site nobody else is using.
- Whether the portal goal drawer with the status select (`renderGoalDrawer`) is still reachable from today's Goals page. The endpoint is reachable either way.
- That production has no goals with `is_future_plan = 1` inside a cycle today. That needs a read-only count by someone allowed to run one.

## Subtract pass

Removed from my draft: a re-check of SEC-1 actors (no access code changed apart from N6's two keys); a note on the DOM test for N6 using a mocked answer (03 already says the server test is the proof). Nothing else can go without losing a verdict.

---

# Re-review 4 (17 Dec 2026): after fix round 4 (the writer sweep)

**Correction first.** Re-review 3 said: "After R3-1 and R3-2, every one of those [review-copy inputs] is locked or out of the owner's reach." That was true only for the copies taken when the review opens. I did not read what the **employee may do to her own copies afterwards**, inside the review. She can take an objective out, and add one from outside the cycle. That is R4-1 below. The engineer's inventory left Alvoraa Review Item out on purpose (03 says so); my sweep in rounds 2 and 3 should have covered it and did not.

**Read:** worktree `.claude/worktrees/178-kra-anchored-scoring`, branch `slice/178-kra-anchored-scoring`, tip **a3be2bfc8**, code **e254f0711** (diff against `7107c8d30`). Notes: 03 "Fix round 4". **Method: code reading and grep only.** No probe and no write on `fresh178` (a code reviewer was running tests there). Test and break results are the engineer's (03, 04), not re-run by me.
**Same caveat as before:** I wrote 01c. R4-1 is a gap in my own SEC-5 sweep.

## Verdict

**No P0. No Blocker for landing on `dev` with the switch off.** R3-1, ALV-717, R3-2 and ALV-718 are met in code, each with a test the engineer saw fail.

**By KRA still cannot be switched on for a tenant.** One more owner path moves the review score with no approver (R4-1, P1). It needs one decision from Surbhi and a small fix.

## The four items

| Item | Verdict | Evidence (verified in code) | Can its test fail? |
|---|---|---|---|
| **R3-1** `update_goal_status` runs the lock | **Met** | `hr_api.py` 3884-3889: builds the goal with the new status and calls `kra_scoring.refuse_changes_after_approval` before `set_value`. Inside, `get_doc_before_save()` is empty for this unsaved doc, so it falls back to a fresh read from the database (`kra_scoring.py` 579): the "before" is the stored status. Cancel and un-cancel both count (583). The owner is never allowed (`may_change_after_approval` 547-548). `new_status` is limited to Active, Completed, Cancelled (3870). | Yes. `test_r3_1_...`; 03 break: lock call removed, "PermissionError not raised". |
| **ALV-717** HR held to `hr_scope_companies`; caller Active | **Met** | `hr_api.py` 3876-3882: anyone not the owner and not the direct manager must have the goal person's company in `hr_scope_companies()`. That returns `[]` for no HR role and for a leaver (`approval_lock.py` 195), so a peer and a System Manager without HR are refused. A goal id that does not exist gives company `None` and is refused. The caller must be an Active employee: `_get_employee` filters `status = "Active"` (`hr_api.py` 309-311), so a leaver gets "No employee record". This matches its sibling `goals_api._require_can_edit` (company scope, `_hr_may_act_for` 412). | Yes for HR of Company B and the peer (`test_alv717_...`; break: role check back, "PermissionError not raised"). The leaver case has no test; it is old code (`_get_employee`), read only. |
| **R3-2** `is_future_plan` locked, compared as 0/1 | **Met** | `kra_scoring.LOCKED` 511-512 now lists it. `review_items._lock_value` 1848-1849 compares Check fields with `cint`. Frappe stores a Check field as `cint` too, so the lock and the stored value agree (a REST `"true"` stores 0 and compares as 0). | Yes. `test_r3_2_...`; breaks: field removed, "PermissionError not raised"; compare reverted, the 0/False re-send is refused. |
| **ALV-718** `recalculate_progress` keeps Cancelled | **Met** | `controllers/goal.py` 102: Completed only if status is not Cancelled. The hourly job only recalculates Active goals anyway (`scheduled_jobs.py` 6-9). The only other automatic status setter on these records is `kpi._set_status` 179-186, which never overwrites Draft or Cancelled. | Yes. `test_an_approval_does_not_restore_a_cancelled_objective`; break: "'Completed' != 'Cancelled'". |

## My own writer sweep, against the engineer's 19 rows

**How:** grep over every app folder in the worktree (`alvoraa_goals`, `alvoraa_portal`, `hrms`, plus `scripts`, `deploy`, `demo`), non-test `.py`, for files that name Individual Goal, KPI, KPI Progress Log, Goal Progress Update, Goal Evidence, Alvoraa Review Item or the table fields `progress_log`, `progress_updates`, `evidence_items`. 26 files. In each, every `set_value`, `db_set`, `db_update`, `db_insert`, `.save(`, `.insert(`, `delete_doc`, `frappe.db.delete`, `frappe.db.sql`, `qb.update`; then each hit read. `hrms` has **no** file naming these doctypes (checked by that grep), so no writer there.

**I agree with all 19 rows.** I also traced row 7 (the engineer had not): `attach_ongoing_to_cycle` (`performance_api.py` 1227-1298) is `_require_hr()` plus `_hr_generate_scope`. Only HR in scope moves a cycle there, which SEC-5 allows. Safe.

**What the 19 rows missed:**

| # | Where | Who | Writes | Verdict |
|---|---|---|---|---|
| 20 | `performance_api.set_review_selection` 4682-4735 → `review_items.add_items` 1453 / `remove_item` 1424 | **the employee, on her own review**, in Not Started or Employee Review | adds and removes Alvoraa Review Item copies | **Not safe. R4-1** |
| 21 | `performance_api.remove_review_item` 5068-5096 | the employee (same stages), the manager, HR | `removed = 1`, or deletes the copy | **Not safe for the employee. R4-1** |
| 22 | `performance_api.save_review_item_definition` 5139-5162 → `review_items.change_definition` 1518 | the employee in her stages, the manager in Manager Review | a copy's title, `target_value`, period; recounts `attainment_pct` | **P2, R4-2** |
| 23 | `performance_api.delete_review_item` 5100-5136 | same people | removes a copy and deletes the live record | Safe: only an item created during the review, with no progress, evidence or rating (5120-5126) |
| 24 | `review_items.follow_rename` 1945 (`qb.update`) | server, after a rename the R2 lock allowed | `source_name` pointer only | Safe |
| 25 | `kra_scoring` 830-831 `db_update` on Appraisal rows | server, from the review save | the score **output** | Safe (not an input) |
| 26 | `review_backfill` (`db_insert` 387, `frappe.db.delete` 495) and patch `take_review_copies` | `bench execute` / migrate only; no `@frappe.whitelist` in the file | review copies | Safe: admin only |
| 27 | patch `make_evidence_files_private` 67 | migrate | `evidence_file` URL | Safe: not a score input |
| 28 | `goals_api.create_goal` 669, `performance_api` 4957 `ig.insert` | creator / HR | new records | Safe: no approval can exist yet (`is_new()` exempt by design) |
| 29 | Desk or REST write on Alvoraa Appraisal Extension | anyone | review copies | Safe: write is refused below Administrator (`permissions.has_appraisal_extension_permission` 282-283), and `_refuse_direct_review_item_changes` runs in `before_validate` |
| 30 | `goal_checkins` 537, 724, 926 | owner / manager | Goal Check-In rows | Out of scope: the score does not read Goal Check-In (grep of `kra_scoring` and `review_items`: no hit) |
| 31 | `demo/seed_goals.py`, `demo/pp_jewellers/*` | admin, local | goals | Not a user path |

## New findings

### R4-1 · P1 (blocks switch-on) · the employee can choose which objectives her own By KRA review scores

- **Who:** Asha, Active, in a By KRA cycle, on a tenant with the goals feature. **State:** her review is in Not Started or Employee Review (the normal state until she sends it), copies taken. Under Sales she has two objectives: one at 100% and one at 10%, each with an approved reading. Sales reads 55.
- **Path A, take one out:** `POST /api/method/alvoraa_portal.performance_api.remove_review_item` with the 10% copy's row name and `acknowledge=1` (or `set_review_selection` with that objective unticked). `_review_actor` lets the subject in at her own stages (5003-5004, `_ITEM_STAGES["subject"]` 4987). No reason is needed for the subject (5081). `remove_item` (1424-1450) either marks the copy removed or, under the default setting "Discard the copy" (`REMOVAL_DISCARD`, default at 66 and 150) and with no rating on it, **deletes the copy**. The review score reads only copies with `removed = 0` (`kra_scoring._copy_inputs` 781). Sales reads 100. A low **measure** can be taken out the same way through `remove_review_item` (any live row, `_review_row` 5029).
- **Path B, bring one in:** `set_review_selection` with an objective of hers from **another cycle, or no cycle**, whose dates overlap the review period. `_selectable_items` (4633-4645) and `add_items` (1467-1473) filter on employee, dates, not cancelled, not future plan, but **not on `appraisal_cycle`**. A 100% objective from last cycle under Sales raises Sales. The live Goals page (`load_live`, by cycle) does not count it, so the page and the review disagree, as in R3-2.
- **Why the approver cannot catch it:** nobody adds items after the employee sends (decision 7, `_selection_record` docstring 4588-4590), so the manager cannot put a discarded objective back. A discarded copy leaves only an audit comment.
- **Nothing here checks By KRA:** grep of `is_by_kra` in `performance_api.py` and `review_items.py` finds no hit in these four functions.
- **Evidence:** verified in code, the lines above. **Not run** (no probes this round). The 02 spec rule R7 and E-7 say a removed copy is left out of the average; they do not say who may remove it. R7 says "in the cycle", which Path B breaks.
- **Decision needed (Surbhi; rule owner `hrms-business-analyst`):** in a By KRA cycle, may the employee leave an objective out of her own review, or bring in one from outside the cycle?
  - **Option 1 (recommended, fail-closed):** in a By KRA cycle, the employee cannot add or remove items in her review. The review covers the cycle's objectives, as R7 says. The manager (Manager Review, with a reason) and HR (HR Review) may still remove. Smallest fix: one refusal for the subject in `set_review_selection` and `remove_review_item` when `kra_scoring.is_by_kra(ap.appraisal_cycle)`, plus a cycle filter in `add_items` for By KRA. One test: the subject's remove and add are refused and the area figure does not move; the manager's remove still works.
  - Option 2: allow it only for items with no approved reading. More code, and Path B still needs the cycle filter.
  - **Until she answers, my default is Option 1.**

### R4-2 · P2 (fix before switch-on or accept in writing) · the employee can change an objective's target inside her review

- **Who/state:** Asha, as above. **Path:** `save_review_item_definition` with a lower `target_value` on the 10% objective's copy. The subject is allowed (5148). `change_definition` sets the copy's target and recounts `attainment_pct` (1569-1576). The review figure rises at once. On completion the change is written back to the live goal with `WRITE_BACK_FLAG`, which skips the SEC-5 lock (row 17).
- **Why P2, not P1:** this is the review's designed path (R2): the change is stamped (`definition_changed_by`), the manager can change it back in Manager Review, and "the manager's submit counts as agreeing". So an approver does stand in the way. **Not verified:** whether the By KRA manager screen shows per-item targets and the employee's change clearly enough to be a real agreement.
- **Fail-closed option:** fold into R4-1's refusal (no subject target change in a By KRA cycle; title may stay). Otherwise Surbhi accepts it in writing.

### Minor (P4)

- `update_goal_status` keeps `set_value`, so `refresh_copies_of` does not run after a manager or HR cancel there. An open review's copy shows the old `source_cancelled` until its next refresh (`open_review` on the next review call). Temporary staleness, not an owner path.
- `update_goal_status` and `goals_api.update_goal` both use company scope, not branch. A branch-limited HR person can change the status of another branch's goal in the same company. Consistent with the existing goal-edit rule; not new.

## The sweep, updated: every score input

| Record | Field or path | Owner can move it after an approval? |
|---|---|---|
| Individual Goal | `kra, goal_type, target_value, progress_mode, start_date, end_date, employee, appraisal_cycle, is_future_plan` | No (`LOCKED`) |
| Individual Goal | status across Cancelled, by save **or** `update_goal_status` | No (R3-1) |
| Individual Goal | status Active ↔ Completed | Yes, harmless: the score reads only "cancelled" (`_why_it_counts_nowhere` 148) |
| Individual Goal | status Completed by `recalculate_progress` on a cancelled goal | No (ALV-718) |
| KPI | definition fields and status | No |
| Fact rows | value, dates, approval | No (179 lock; row saves refused by `refuse_row_save`) |
| **Alvoraa Review Item** | which copies exist / `removed` | **Yes. R4-1** |
| Alvoraa Review Item | `target_value` → `attainment_pct` | Yes, through the review, with the manager as approver. R4-2 |
| Alvoraa Review Item | `kra`, `category`, `source_cancelled`, `facts_count`, `actual_value` | No: set by the server from the live record; no endpoint takes them from the caller, and direct Extension writes are refused |

## Can By KRA be switched on, from a security view?

**Not yet.** After R4-1 is fixed (or Surbhi chooses another rule and it is built), with a test seen to fail, and R4-2 is fixed or accepted in writing: **yes**, I see no other owner-movable score input. M-4 / ALV-713 stays separate, as do counsel's and DevOps's switch-on items.

## Residual risk (updated)

| # | Risk | Label | Owner | Accepted |
|---|---|---|---|---|
| R1e | R3-1, R3-2 | Closed by fix round 4 | — | — |
| R1f | `update_goal_status` let HR change any company's goal status (on main) | Closed in code by ALV-717; reaches production only with the release. **Changes live behaviour for multi-company HR** | Surbhi (release timing) | Open until released |
| R1g | **R4-1: the employee chooses which objectives her By KRA review scores** | **Dangerous debt if By KRA is switched on before the fix. Escalate now** | Surbhi (rule); fix by `hrms-fullstack-engineer` | **Not accepted. Open** |
| R1h | R4-2: employee target change inside the review | Temporary debt, or accept in writing | Surbhi | Open |
| R2 | M-3 commit-before-refusal | Temporary debt | Surbhi | Open (minor) |
| R3 | M-4: HR reads every company's progress history | Temporary debt, ALV-713 | Surbhi | Open |
| R4, R5 | Administrator exempt; lock covers By KRA cycles only | Intentional trade-offs | Surbhi | 16 Dec 2026 |
| R6 | No purge of performance records | Temporary debt (feature map A6) | Surbhi | Open |
| R7 | Brief flash of own areas | Acceptable simplification | Surbhi | 17 Dec 2026 |
| R9 | n-5 / N7 guide oracle | Acceptable simplification | Surbhi | 17 Dec 2026 |

## Not verified

- Nothing was run by me. R4-1 and R4-2 are code reads. To show them: one in-process test each on a site nobody else is using.
- Tenant Server Scripts. A Server Script on a tenant can write these doctypes and is not in the repo. That needs a read-only list of enabled Server Scripts per tenant, by someone allowed to run it.
- Custom DocPerm rows on tenants that could give the Employee role write on Alvoraa Appraisal Extension. Same read-only access needed.
- Whether the By KRA manager review screen shows the employee's in-review target change (R4-2).

## Subtract pass

Removed from my draft: a re-check of the 179 fact-row lock (unchanged this round); a row for `save_review_item_rating` (ratings are not a By KRA score input and the manager's rating is already refused, 5053); a note that `hr_scope_companies` ignores branches, folded into the Minor above. Nothing else can go without losing a verdict.

---

# Re-review 5 (17 Dec 2026): after fix round 5 (her rule for By KRA review items)

**Read:** worktree `.claude/worktrees/178-kra-anchored-scoring`, branch `slice/178-kra-anchored-scoring`, tip **38f309006**, code **216658d07** and **cd62e6903**. Notes: 03 and 04 "Fix round 5". **Method: code reading and grep only.** No probe and no write on `fresh178` (the code reviewer was running tests there). Test and break results are the engineer's (03, 04), not re-run by me.
**Same caveat as before:** I wrote 01c. R5-2 below is a gap in my own SEC-5 wording ("frozen after an approval"); please have a second reader check that finding.
**Her rule (17 Dec 2026):** in a By KRA cycle the employee may not add, remove or retarget her own review items. The manager (with a reason) and HR can still remove. Old cycles are unchanged.

## Verdict

**No P0. No Blocker for landing on `dev` with the switch off.** R4-1 and R4-2 are closed on every path that touches the review items directly, each with a test the engineer saw fail.

**By KRA still cannot be switched on for a tenant.** The employee can still take a low objective out of her own score by a side door: she cancels the live objective itself while it has no approved reading (R5-2, P1). A second, narrower door brings an objective from another cycle in (R5-1, P2).

## R4-1 and R4-2

| Item | Verdict | Evidence (verified in code) | Can its test fail? |
|---|---|---|---|
| **R4-1** remove (`remove_review_item`) | **Met** | `performance_api.py` 5091: subject refused when `is_by_kra`, before the row is read. Manager and HR paths unchanged (reason still required for them). | Yes. 03 break: guard removed, "PermissionError not raised". |
| **R4-1** untick / add (`set_review_selection`) | **Met** | 4704: refused at entry for any caller in a By KRA cycle, before `add_items` (4740) or `remove_item`. `_selection_record` (4585) only admits the subject anyway. | Yes. Same test, same break. |
| **R4-1** delete (`delete_review_item`) | **Met** | 5123. The test now checks the refusal reason (cd62e6903), so a refusal for another reason cannot hide a missing guard. | Yes. Break: "'scored by Key Result Area' not found in 'Only an item created during this review...'" |
| **R4-1** Desk / REST on Alvoraa Review Item and its parent | **Met (unchanged)** | Alvoraa Review Item is a child table with no permission rows of its own (`istable` 1, `permissions` []), so a REST write goes through the parent. On the parent, `permissions.has_appraisal_extension_permission` returns False for every ptype except read and select, below Administrator (282-283). A controller hook can only take rights away, so a custom DocPerm row cannot give write back **[inference from how Frappe combines the hook with role rows; not run]**. `_refuse_direct_review_item_changes` in `before_validate` refuses any change to the rows that did not come through the review code. | Round 4 row 29; not re-tested this round. |
| **R4-1** client-side guard | **Cosmetic only, and that is fine** | `portal.js` `riItemsLocked` / `riTargetLocked` hide the buttons and make target and dates read-only. Every server path above refuses on its own, so the screen is not the control. | DOM test, 114 assertions (04). |
| **R4-2** target and period (`save_review_item_definition`) | **Met** | 5170-5172: after the compare, a subject change to `target_value`, `period_start` or `period_end` is refused in By KRA. `change_definition` only changes the row in memory and reads facts (no write), and `refuse` raises a PermissionError, so the request is rolled back and nothing is kept. `log_refusal` writes a log line, not a database row. Title and weight stay editable. **Weight is not a By KRA score input:** `kra_scoring._copy_inputs` (774-790) does not read `weightage`. Title is display only. | Yes. Break: "PermissionError not raised". |
| **R4-2** write-back | **Met** | `review_items.write_back` 1693-1707: in a By KRA cycle a copy last changed by the employee's own login is not written to the live record. | Yes. Break: `50.0 != 100.0`. |
| **R4-2** the live-record period lock | **Unchanged and holding** | While an open review holds the objective, `enforce_definition_lock` refuses changes to `start_date`, `end_date`, `target_value` and the rest of `LOCKED_FIELDS` for everyone except the write-back. After an approved reading, `kra_scoring.LOCKED` (510-514) also holds them for the owner. A copy refresh (`refresh_review_items`) recounts facts only; it never copies a target or period from the live record. | Round 2-4 tests. |

**`add_items` with no cycle filter.** **Confirmed unreachable in a By KRA review.** It has one caller in non-test code across `alvoraa_goals`, `alvoraa_portal` and `hrms` (grep: `performance_api.py` 4740), and that caller refuses first in a By KRA cycle. **But the outcome it guarded against is still reachable by another route:** see R5-1. So the engineer is right about the function, and the R4-1 Path B outcome is not fully closed.

## New findings

### R5-2 · P1 (blocks switch-on) · the employee can cancel her own low objective while it has no approved reading, and it leaves her By KRA score

- **Who:** Asha, Active, in a By KRA cycle. **State:** under Sales she has objective A at 100% (approved readings) and objective B with no approved reading yet (nothing logged, or a reading still Pending). In the review a missing reading counts 0% (R13). Sales reads 50.
- **Path:** `POST /api/method/alvoraa_portal.hr_api.update_goal_status` with B and `Cancelled`. She is the owner, so she is let in (`hr_api.py` 3876). The lock is asked (3888) but `_after_approval` (`kra_scoring.py` 563-569) returns False because `has_approved_reading` finds nothing, so the cancel is written (3889). A save of the goal through the Goals page or REST meets the same check.
- **What it does to the score:** if her review has not been opened yet, `_items_for_review` skips cancelled objectives (349-357), so B is never copied. If it is open and not frozen, the next recount marks the copy `source_cancelled` (`review_items.py` 548-566) and `_copy_inputs` leaves it out. Sales reads 100. The same works for a measure (KPI) with no reading under an objective. Before the copies are taken she can also change B's `goal_type` to Development (not scored, `kra_scoring.py` 150) or move its `kra`, for the same reason: no approved reading, no lock.
- **Why it matters now:** this is her 17 Dec rule ("may not remove her own review items") broken through the live record instead of the review. If B was cancelled before the review opened, the manager sees nothing in the review; he would have to notice it on the Goals page.
- **Evidence:** verified in code, the lines above. **Not run.** To show it: one in-process test on a site nobody else is using.
- **Decision needed (Surbhi; rule owner `hrms-business-analyst`):** in a By KRA cycle, may the employee cancel, reclassify or move her own objective or measure that has no approved reading?
  - **Option 1 (recommended, fail-closed):** once her Appraisal for that cycle exists, she cannot cancel, un-cancel, delete, or change `goal_type` or `kra` of her own objective or measure in that cycle; the manager and HR still can. Smallest fix: in `kra_scoring._after_approval`, also return True when an Appraisal (not cancelled) exists for that employee and cycle. One test: owner cancel refused with no reading, manager cancel allowed, area figure unchanged.
  - Option 2: never let the owner cancel her own objective in a By KRA cycle. Simpler, but it also blocks honest clean-up during goal setting.
  - **Until she answers, my default is Option 1.**

### R5-1 · P2 (fix before switch-on or accept in writing) · an objective from another cycle can reach the By KRA review through the "held by another open review" rule

- **Who/state:** Asha has two open reviews: an old-model (Item weights) review still in her own stage, and a new By KRA review not yet opened by anyone.
- **Path:** in the old review she adds an objective of hers with `set_review_selection` (allowed there; `add_items` has no cycle filter). When the By KRA review is first opened, `_items_for_review` (364-392) copies every item held by her other open reviews whose dates overlap (R16), from **any** cycle. That objective now counts in her By KRA area score.
- **Why P2, not P1:** it needs two overlapping open reviews and an objective with approved readings dated inside the new window, and the manager sees the item in Manager Review and can remove it with a reason. The R16 pull also happens with no action from her, which conflicts with spec R7 ("in the cycle"). That conflict is a rule question for `hrms-business-analyst`.
- **Fail-closed fix (smallest):** in `_items_for_review`, skip the held-items pull when the review's cycle is By KRA. One test: an objective held by an old-cycle review is not copied into a By KRA review.
- **Evidence:** verified in code. **Not run.**

### Minor (P4)

- After a send-back, if the manager changed a target and the employee then renames the item, `definition_changed_by` becomes hers, so `write_back` skips the whole row, including the manager's target. This fails closed (no security effect), but the review and the live Goals page can then disagree. For the code reviewer.

## The sweep, updated: every score input, including the review copies

| Record | Field or path | Can the employee move it on her own? |
|---|---|---|
| Individual Goal, KPI | definition fields, status across Cancelled, **with** an approved reading | No (`LOCKED`, R3-1, N-3) |
| Individual Goal, KPI | status Cancelled, `goal_type`, `kra`, delete, **with no approved reading** | **Yes. R5-2** |
| Fact rows | value, dates, approval | No (179 lock; `refuse_row_save`) |
| Appraisal Goal | `per_weightage` (the KRA weights) | No (rounds 2-4) |
| Alvoraa Review Item | which copies exist: remove, untick, delete | No (R4-1 met) |
| Alvoraa Review Item | which copies exist: add | No directly (R4-1 met); **yes through R16. R5-1** |
| Alvoraa Review Item | `target_value`, `period_start`, `period_end` → `attainment_pct` | No (R4-2 met) |
| Alvoraa Review Item | `weightage`, `title` | Yes, harmless: not read by `_copy_inputs` |
| Alvoraa Review Item | `kra`, `category`, `parent_item`, `source_cancelled`, `facts_count`, `actual_value` | No: set by the server (`_goal_copy`, `_recount`); no endpoint takes them, and direct writes are refused. `source_cancelled` follows the live status, so it moves only through R5-2. |
| Alvoraa Review Item | ratings (`apply_self_review`) | Not a By KRA score input |

## Can By KRA be switched on, from a security view?

**Not yet.** When R5-2 is fixed (or Surbhi chooses another rule and it is built), with a test seen to fail, and R5-1 is fixed or accepted in writing: **yes**, I see no other score input the employee can move on her own. Separately, as before: M-4 / ALV-713, counsel's and DevOps's switch-on items, and the pre-switch-on read below.

**Pre-switch-on read (named person: Surbhi, or someone she names who has read access to each tenant):** per tenant that will switch on, (1) the list of enabled Server Scripts that touch Individual Goal, KPI, KPI Progress Log, Goal Progress Update, Goal Evidence, Appraisal or Alvoraa Appraisal Extension; (2) any Custom DocPerm rows on Individual Goal and KPI that give the Employee role more than the app ships. Read only. I could not check either; they are not in the repository.

## Residual risk (updated)

| # | Risk | Label | Owner | Accepted |
|---|---|---|---|---|
| R1g | R4-1 | Closed by fix round 5 | — | — |
| R1h | R4-2 | Closed by fix round 5 | — | — |
| R1i | **R5-2: owner cancels or reclassifies her own objective with no approved reading** | **Dangerous debt if By KRA is switched on before the fix. Escalate now** | Surbhi (rule); fix by `hrms-fullstack-engineer` | **Not accepted. Open** |
| R1j | R5-1: R16 pulls another cycle's objective into a By KRA review | Temporary debt, or accept in writing | Surbhi; rule question to `hrms-business-analyst` | Open |
| R1k | Tenant Server Scripts and custom DocPerm rows not read | Unknown | Surbhi or her named person, before switch-on | Open |
| R1f | ALV-717 changes live behaviour for multi-company HR | Release timing | Surbhi | Open until released |
| R2 | M-3 commit-before-refusal | Temporary debt | Surbhi | Open (minor) |
| R3 | M-4: HR reads every company's progress history | Temporary debt, ALV-713 | Surbhi | Open |
| R4, R5 | Administrator exempt; lock covers By KRA cycles only | Intentional trade-offs | Surbhi | 16 Dec 2026 |
| R6 | No purge of performance records | Temporary debt (feature map A6) | Surbhi | Open |
| R7, R9 | Brief flash of own areas; n-5 / N7 guide oracle | Acceptable simplifications | Surbhi | 17 Dec 2026 |

## Not verified

- Nothing was run by me. R5-1 and R5-2 are code reads.
- How Frappe combines a controller permission hook with a custom DocPerm row on Alvoraa Appraisal Extension: inferred, not read in the installed Frappe source this round.
- Whether the manager's review screen shows a cancelled objective clearly (bears on R5-2 after copies are taken).
- Tenant Server Scripts and custom DocPerm rows (see the pre-switch-on read).

## Subtract pass

Removed from my draft: a re-check of the 179 fact-row lock and the Appraisal Goal weights (unchanged this round, cited instead); a row on `apply_self_review` (ratings only, kept as one line in the sweep); a separate finding for deleting a no-reading objective before copies are taken, folded into R5-2 because it is the same gap and the same fix.
