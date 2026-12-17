---
slice: 178-kra-anchored-scoring
ticket: ALV-669. Must land AFTER slice 179 (ALV-692)
artifact: 00-impact-analysis (impact analysis and strategy; NO code written)
author: hrms-fullstack-engineer
date: 2026-12-14
status: waiting for Surbhi's approval of the strategy (change-process step 3)
risk tier: 1 (set in the brief)
read from: `origin/dev` at `847ed447f` (fetched 14 Dec 2026), read with `git show` / `git grep`, never edited. Worktree: none created. Slice 179's work was read read-only from `/Users/mac/hr-app/.claude/worktrees/179-kpi-self-approval-block` (branch `slice/179-kpi-self-approval-block`, **uncommitted**, base `0476d26a1`).
---

# 178 KRA-anchored scoring: impact analysis and strategy

Labels on every claim: **proven** (I read the line or ran the grep named), **inferred** (from what I read), **not checked**. I ran no test, no bench, no dev site, no production. Line numbers are on `origin/dev` `847ed447f`. The two commits that arrived since the spec's SHA (`0476d26a1`) change one test file and two docs only (proven: `git diff --stat`), so the spec's line numbers still hold.

## 0. Bad news first

1. **The spec points the "0% to 40%" card at the wrong function.** G10 and AC-60 say extend `goals_api.get_pending_approvals` (line 1386) and "ESS > Approvals [P]". **Proven by `git grep`:** nothing in any `.js` file calls `goals_api.get_pending_approvals`; only tests do, and `inbox_api.py` line 744 says it "took 16.4 seconds for an HR caller". The `[P]` "Open Approvals" at `portal.js` line 8128 is the pointer for attendance fixes, not for readings. What Rohit actually sees is the inbox: rows come from `inbox_api._part_goal_updates` (`rows_fn`, line ~835-880; has `name` = the reading row, `document` = the KPI, `value`), drawn by the `goal_updates` branch in `portal.js` (line 9098), which today shows a name and "KPI update · <measure>" and links to `#growth`. The approve and reject buttons live on the per-measure history (`portal.js` `approveUpdate`, line 23913). So the card is **a new row design in the inbox**, with Approve and Reject on the row calling the existing `approve_kpi_update`. That is more screen work than the spec's "extend one function". The server part is still small (see 4.6). **Spec correction for the business analyst; no new decision needed from Surbhi** (she approved the design as drawn; this is how to build it as drawn).
2. **Two more ways around "no score moves without an approval", not in the spec** (same family as her Q-A):
   - `performance_api.set_cycle_membership` (line 1312) and `attach_ongoing_to_cycle` (line 1237, the write at line 1298) write `appraisal_cycle` with `frappe.db.set_value`, which runs no hook. So the SEC-5 lock (AC-57 lists `appraisal_cycle`) does not see them. `set_cycle_membership` is open to the owner ("deliberately does not require authorship") and only checks `review_items.holds`. **Proven (read).** Asha could take a badly scoring objective out of the cycle after Rohit approved readings on it.
   - An objective can be cancelled or deleted by its creator the same way a measure can: `update_goal(status="Cancelled")` (the portal has a Cancelled option, `portal.js` line 18220) and `delete_goal` (line 738). R7 leaves cancelled objectives out of the area average. Q-A covers only measures. **Proven (read); impact inferred.**
   - **New question Q-N1** in section 13.
3. **A third place formats percentages by rounding.** The spec names one `Math.round(g.progress_pct)` (`tvGoalRow`, line 24466). **Proven by grep: there are three**: lines 21287, 21711 and 24466 of `portal.js`. AC-33 needs all three.
4. **A test pins the count of the word `ignore_permissions`** (`test_portal_security_010.py` `TestSec16IgnorePermissionsCeiling`: `performance_api.py` 63, `goals_api.py` 11, "Never raised"). **Proven (read).** New 178 code must add none to those two files, and a new file starts at 0. This pushes the build into one new module (4.1). My score writer needs one bypass, registered as a new ceiling row with a reason, like `held_day.py: 1`.
5. **`hr_cancel_kpi` has no caller at all** (proven: no `.js`, `.py` or `.html` reference outside its own definition, demo excluded). So "ask your manager to cancel it" (AC-59) points at a path no screen has. The only portal delete is the button that calls `delete_kpi` (`portal.js` lines 24552, 25329, 25842), and `_require_can_edit_kpi` (line 224) lets only the **creator or HR** delete, not the manager. Q-A as decided says the in-line manager may. That needs a small server change (4.5).
6. **Slice 179 is not on dev yet, and the files overlap.** Section 5. One block, in `approve_goal_update`, is edited by both.
7. **Demand is still unproven and nothing live is in flight** (brief; 07 §1 results: 0 cycles, 0 goals, 0 KPIs on DTC and Grace; demo only; aahr, teemac, tft **not checked**). Not a build risk; it is a "should we" risk, already accepted by Surbhi.

## 1. What I read

Slice 178: `01-product-brief.md` (headings and her decisions), `01b-ux-design.md` (headings, sections 7.4 and 12, her decision), `01c-security-privacy-requirements.md` sections 5 and 8 in full, `07-devops-inputs.md` §1 red flags and decisions, §1 production results, §2, §3, `02-functional-spec.md` sections 0 to 10, 17 (as decided), the AC tables, and the closing "Surbhi's decisions on this spec, 14 Dec 2026". I did **not** open `prototype-v1/index.html` beyond three grep hits (the "Approvals" view names). Context files: `usage-discipline.md` and the memory note `kra-anchored-scoring-alv669.md` in full; the rules of `change-process.md`, `frappe-conventions.md`, `no-over-engineering.md`, `nfr-budget.md` and `verify-before-you-say-it.md` are applied as the brief names them (I did not re-quote them).

Slice 179: `00-STATUS.md`, `00-impact-analysis.md` sections 2 to 4 and 7, and its working-tree diff and `approval_lock.py` (read-only).

Code on `origin/dev`: `controllers/goal.py`, `controllers/kpi.py`, `hooks.py`, `scheduled_jobs.py`, `review_items.py` (copies, facts, lock, refresh), `permissions.py` (lines 95-200), `performance_api.py` (reading, approving, scoring, cycles, generation, cycle board, delete and cancel KPI), `goals_api.py` (create, update, progress, approvals, `get_my_goals`), `kra_api.py`, `role.py`, `dotted_line.py`, `inbox_api.py` (goal-update part), `goal_checkins.py` (scope helpers), `access.py` function list, `portal.js` at the named lines.

## 2. Cross-module reach, with every caller counted

Counts are `git grep -w` on `origin/dev` over `*.py *.js *.html`, tests and `demo/` excluded unless stated. "def" lines excluded.

| What I change | Callers (non-test) | Test files | Change |
|---|---|---|---|
| `controllers.goal.recalculate_progress` | 6: `evidence.py:43`, `evidence.py:131`, `api/goal_api.py:148` (itself reached from `individual_goal.js:20`), `scheduled_jobs.py:13`, plus 2 in `demo/pp_jewellers/seed_performance.py` | 2 | add an early return for an objective measured in a by-KRA cycle. Signature unchanged |
| `controllers.goal._update_trajectory` | 3 inside `goal.py` (insert-time validate, `recalculate_progress`) and `goals_api.set_goal_progress` | via goal tests | one branch: measured objective uses `progress_pct` |
| `performance_api._apply_kpis_to_appraisal` | 3: `sync_appraisal_from_kpis` (:1210), `submit_appraisal` (:1574), `hr_generate_appraisals` (:2860); plus 1 in `demo/` | 2 (via `_scored_items`) | branch on the cycle's mark. Signature unchanged |
| `performance_api._scored_items` | 1 (`_apply_kpis_to_appraisal`) | 2 | by-KRA branch |
| `performance_api.hr_generate_appraisals` | 3: `hr_start_appraisal_process` (:931), `portal.js:25888` (`pfGenerateAppraisals`), one docstring | 0 | scope to the caller's HR scope (old cycles too, Q-3 decided), by-KRA holds, "generate anyway" |
| `performance_api.hr_create_cycle` | 2 (`hr_start_appraisal_process`, one other) | 0 | set the mark through one helper |
| `performance_api.save_cycle_wizard` | 3 (`portal.js` and 2 refs) | 1 | the same helper (it builds its own `Appraisal Cycle`, line ~1790) |
| `performance_api.hr_cycle_summary` | 0 non-test | 2 | `weightage_ok` from the frozen KRA rows in a by-KRA cycle |
| `performance_api.delete_kpi` | 1: `portal.js:25842` | 2 | refuse the owner when readings exist; allow the in-line manager |
| `performance_api.hr_cancel_kpi` | **0** | 0 | add the missing HR scope check and the same rule; recalc |
| `performance_api.save_review_item_rating` | portal JS (not counted) | via review tests | refuse `manager_rating` on item rows in a by-KRA cycle |
| `performance_api.suggest_ratings` | 4 | 5 | return nothing for a by-KRA cycle |
| `performance_api.submit_appraisal` | 4 | 2 | skip the "rate every KPI" check in a by-KRA cycle |
| `goals_api.get_my_goals` | 1 | 3 | **add** keys to each goal row (figure, state). Returns a list today, so I add keys, I do not change the shape |
| `goals_api.update_goal` | 1 | 2 | add an optional `kra` argument (default None, so no caller breaks) and the lock |
| `goals_api.set_goal_progress`, `submit_goal_update`, `approve_goal_update` | 3, 2, 8 | 2, 3, 4 | refuse typed progress on a measured objective; skip the progress write on approval for one |
| `goals_api.delete_goal` | portal JS | n/a | the objective-level rule (Q-N1) |
| `performance_api.set_cycle_membership` | portal JS | n/a | refuse the owner when a reading is approved (Q-N1) |
| `inbox_api._part_goal_updates` (`rows_fn`) | 1 (`get_inbox`, line 1283) | JS tests for the part | add `before_pct`, `after_pct` and a "why" sentence to KPI rows only |
| `review_items._goal_copy` | 3 internal (`:294`, `:1462`) + `review_backfill.py:172` | review tests | add `kra` |
| `review_items.enforce_definition_lock` / `LOCKED_FIELDS` | hooks (3 entries) + 4 test refs | 4 | widen the trigger; add `kra` |
| `review_items.refresh_review_items` | 3 (`:236`, `:1944`, one more) | 2 | for a by-KRA cycle, also refresh the Appraisal's frozen KRA rows (4.7) |
| `permissions.employee_query_conditions` / `has_employee_permission` | hooks `Individual Goal` and `KPI` (4 entries) | several | HR reads follow company (SEC-10) |
| `kra_api.get_my_kras` | 1 (`portal.js`) | 6 | **unchanged**. New sibling `get_kra_guide` |
| `dotted_line.request_dotted_line_feedback` | 1 (a hook) | 0 | one condition for by-KRA cycles |

**New:** `alvoraa_goals/alvoraa_goals/kra_scoring.py`; whitelisted `kra_api.get_kra_guide`, `performance_api.hr_ready_list`, `performance_api.get_goal_score`; one Custom Field; one DocType field.

**Other apps.**
- `alvoraa_goals`: most of the work (section 9).
- `alvoraa_portal`: APIs, screens (`portal.js`), `inbox_api.py`.
- `hrms` (the repo's own copy): one condition in `alvoraa_org_structure/dotted_line.py`. No upstream file edited. The Appraisal Cycle gets a **Custom Field** (not a JSON edit), which is the pattern `review_items.after_migrate` already uses for HR Settings. `Appraisal Goal.kra` is Small Text, `per_weightage` and `score` Float (proven from `appraisal_goal.json`), so the frozen KRA rows need no schema change.
- `erpnext`: read only (Employee, Designation).
- `alvox_compensation`: not touched. The 01c grep found no increment or promotion code here (carried; I did not re-run it).

**Personas.**
| | Employee (Asha) | Line manager (Rohit) | HR Manager (Meena) | CXO |
|---|---|---|---|---|
| Changes | sees area and objective figures, no weight box, opens her goal score on purpose in the review | sees "0% to 40%" before approving, guide for his reports, no typed per-measure rating | ready list, Generate, Generate anyway, scope on generate | nothing new may appear (AC-92) |
| Must not | see a colleague's areas or any overall score on Goals or Home | see his own KRAs under a report's name; approve his own | act outside her company or branch; step in on her own line | see any score or figure |

**HRMS domains.** Appraisals (core), goals, org structure (dotted line). Payroll not reached (compliance question C stays with counsel). Attendance: the final-score formula may include an attendance term, unchanged. Leaves, learning: not touched.

## 3. What the other slices and the design already decide (so I do not re-argue it)

All 25 OPS items, every Q-answer in the spec's closing section, and "the order is unchanged: 179 first, 178 rebases on 179". The scoring rules R1 to R14 are the spec's; I only decide **where the code lives**.

## 4. Proposed approach: the smallest build

**Ladder rung 4 (new code), plus rung 3 (two fields).** Rungs 1 and 2 rejected: Frappe HR's automatic KRA mode reads Frappe's own `Goal`, not our `Individual Goal`, so every KRA would score 0 (brief 3a, carried, **not re-read by me**); there is no setting that makes a plain-average, KRA-weighted score from approved readings. Rung 5 (new DocType) and 6 (new app) rejected: no new thing needs an owner or a list. No cache, queue, job, new worker, setting page, formula chooser or snapshot table (OPS-7, PRIV-4).

### 4.1 One new module holds the rules: `alvoraa_goals/alvoraa_goals/kra_scoring.py`
- `compute(...)`: the pure function for R1 to R14 (no database, takes dicts, returns the written sum). The only place the maths lives (PRIV-3).
- Two **adapters** that feed it: live facts (Goals page, generation, ready list, approval card) and review copies (review, `_scored_items`). Each adapter does its reads **once, grouped**, before it calls `compute`.
- `is_by_kra(cycle)`: true only when the stored value is exactly `By KRA`. A blank (a cycle made before this release) means the old model. **This is deliberate:** a Custom Field `default` applies to new documents; whether Frappe also fills existing rows on migrate **I did not check** (not checked on the bench's Frappe). If it does not, the column is NULL on old cycles and AC-14's wording "reads `Item weights`" must become "blank or `Item weights`", with no patch. Either way the old cycles do not change.
- `new_cycles_on()`: reads `frappe.conf` key `kra_scoring_new_cycles` (the site switch, Q-D decided yes). `frappe.conf` is Frappe's site-config reader (**inferred, standard; confirm at build**).
- `recalculate_objective(goal_name)`: the one writer of a measured objective's `progress_pct`, `trajectory` and its history line.
- `guard_scoring_mark(doc)`: the cycle guard (AC-15, AC-17).
- `refuse_weights(doc)`: the weight refusal for new KPIs and goals in a by-KRA cycle (AC-35). Called from inside the existing `validate_kpi` and `validate_individual_goal`, so no new hook line.

**Why a new module, not more lines in `performance_api.py` (5,678 lines) and `goals_api.py` (1,500):** the ignore-permissions ceiling (bad news 4), and so the existing hot files get only thin calls.

### 4.2 Where the figure is recalculated: one KPI hook, not four call sites
The spec's R14 says recalculate on approve, reject, add or cancel. Four endpoints write those. I propose **one** `on_update` entry on KPI (and on delete) that calls `recalculate_objective` for the KPI's objective (and its old objective if it moved), **only** when the objective's cycle is by-KRA:
- covers approve, reject, add, Desk edits and imports in one place;
- **leaves `approve_kpi_update` untouched**, so it does not touch 179's lines there;
- `hr_cancel_kpi` uses `frappe.db.set_value` (no hook runs), so it gets one explicit call. `delete_kpi` fires `on_trash`, so it gets one `after_delete`-time call from the same function.
- Like `review_items.refresh_copies_of` (the pattern I copy): wrapped in a savepoint, a failure is logged with **document names only** and never stops the live save. The Goals page figure is computed fresh on read, so a missed write does not show a wrong figure; only the stored number and trajectory are stale until the next event.
- Two approvals of one objective at once: I read the goal row `for_update` first so the writes queue, instead of one failing on "document modified". **Inferred; needs the double-call test (E-10).**
- It never calls `frappe.db.commit()` (the old `recalculate_progress` does, line 99; mine runs inside someone else's save).

### 4.3 The writer passes slice 179's guard with 179's flag
`recalculate_objective` saves the Individual Goal with `goal.flags.alvoraa_approval_write = True` (imported as `APPROVAL_WRITE_FLAG` from 179's `approval_lock.py`, not retyped), plus `ignore_validate` and `ignore_validate_update_after_submit` like `recalculate_progress`. It uses `.save()` and not `frappe.db.set_value` **on purpose**: `.save()` keeps the Version row and runs `refresh_copies_of`, and it goes **through** 179's guard with the flag instead of around it. This one `ignore_permissions` is the registered ceiling row.

### 4.4 The hourly job and evidence
`recalculate_progress` gets a three-line early return: a goal that is measured in a by-KRA cycle is left alone (AC-19, R6). `scheduled_jobs.py` is **not** edited. A goal with no measures, and any old-cycle goal, still goes the old way (the test proves the skip is not a dead job).

### 4.5 Locks: one widened function
- `enforce_definition_lock` (`review_items.py` line 1824) fires today only when an open review holds the record. I widen the trigger to "held by a review, **or** has an approved reading", exempting HR in scope, and add `kra` to `LOCKED_FIELDS["Individual Goal"]` (SEC-5, AC-55 to AC-58). HR's change stays in the Version row (`track_changes` is on, proven by 179's read).
- `set_cycle_membership` gets the same refusal explicitly, because it skips the hook (bad news 2).
- **If Surbhi says yes to Q-N1:** the same lock also refuses `status` to Cancelled and delete on an objective, and `delete_goal` / `delete_kpi` / `hr_cancel_kpi` share one check ("has a reading, and the caller is the person it helps"). The in-line manager gets the delete right that Q-A promised (today the manager cannot delete a report's KPI unless he created it, bad news 5).

### 4.6 The approval card
Server: in `inbox_api._part_goal_updates.rows_fn`, for the **KPI rows on the page only** (it already applies `limit`), one grouped read of that page's objectives, their measures and approved readings, then `compute` once with and once without the row. Adds `before_pct`, `after_pct` and one "why" sentence. ~4 added queries, not per row. The person is already scoped by the existing `_pending_approvals_scope_query`, so a row outside Rohit's line is absent (AC-62). Client: the `goal_updates` branch at `portal.js` line 9098 draws the card with Approve and Reject on the row calling the existing `approve_kpi_update` (`document` and `name` are already in the row). `goals_api.get_pending_approvals` is **not touched** (no UI caller).

### 4.7 Stored review score stays equal to the written sum
`Appraisal.total_score` is stored by HRMS from the `goals` rows (`calculate_total_score`, `appraisal.py` line 165, proven to exist). Between generation and submit, approvals change the copies (until "HR sent", Q-B decided) but nothing rewrites those `goals` rows; only `sync_appraisal_from_kpis` and `submit_appraisal` do. So **AC-79 (the sum equals the stored score) would fail mid-cycle.** I propose `refresh_review_items` (the one function that already refreshes copies) also re-writes the by-KRA `goals` rows for that review, in the same savepoint. Weights come from the **rows themselves** (frozen at generation, R10), never from the template again. Rejected cheaper rung: leave it stale until submit; the employee would then read a stored 0 beside a written 77.5.

### 4.8 What is not new code
- **US-2 (approvers, SEC-4):** slice 179 already builds the rule (`approver_kind`, `refuse_unless_approver`, Active-only, leaver refused, System Manager held to Company permissions; read in the working tree). **178 adds tests for AC-9 to AC-11 and no code.** Label: inferred until 179 is committed; if 179 changes the rule, this line is wrong.
- **Version rows for HR's later edits:** already on.
- **US-14 (check-in labels):** words only, plus extending one existing no-score-reads-check-ins test.
- **Goal figure endpoint:** none. Figures ride on `get_my_goals` (OPS-10, zero extra request).

### 4.9 Subtract pass (what I removed or would remove)
Removed from my first plan: a separate figures endpoint (→ keys on `get_my_goals`); four recalc call sites (→ one hook plus two explicit); a second copy of the HR-scope rule (→ reuse 179's, section 5); a refactor of the N+1 reads in `get_my_goals` (3 queries per goal, `goals_api.py` lines 312-326) and in `goals_api.get_pending_approvals`: **seen, not touched**; I only measure that I add nothing per row. Not removed, on purpose: the site switch (decided). **Cuttable if the build runs long, in this order:** AC-89 (cycle-board `weightage_ok`, a one-line read; the spec calls it the cheapest cut), US-14, "Add a measure" inside an objective (brief E4). Removed nothing else I could defend deleting.

## 5. The slice 179 overlap (OPS-7), exactly

**Order:** 179 must be committed, then pushed to `dev` (Surbhi's word), then I create `.claude/worktrees/178-kra-anchored-scoring` on `slice/178-kra-anchored-scoring` from that `origin/dev`. Nothing of 178 reaches `main` before 179 is on `main` (spec section 0, item 1), and 178's AC-82 extends a 176 test, so **176 must be on `main` before 178** too (inferred; `goal_checkins.py` is not on `origin/main`, proven by `git cat-file`; 126 commits separate `dev` and `main`). I can start the parts that touch none of the files below (the pure maths, `kra_scoring.py`, its unit tests, the Custom Field, the review-copy field, the guide endpoint, the ready list) on a branch from `origin/dev` now, but **I will not edit any shared file until 179 is on `dev` and I have rebased.** Slice 179's names (`APPROVAL_WRITE_FLAG`, `approver_kind`, `_in_hr_scope`, `_is_leaver`) I read in an uncommitted file; I will re-read them after the rebase and code against the committed text, not this reading.

| File | 179's lines (working tree) | 178's lines | Same lines? | How 178 keeps the flag |
|---|---|---|---|---|
| `alvoraa_goals/hooks.py` | `Individual Goal` `before_validate` and `before_update_after_submit` become lists; `KPI` `before_validate` list gets one more entry | `KPI` `on_update` string becomes a list (+1 entry); new `Appraisal Cycle` block | **No**, but the KPI block is where both sit, two lines apart. Expect a textual conflict; rule: keep every entry from both sides (`parallel-work.md` hot-file row) | none needed (no write here) |
| `controllers/goal.py` | one line, `goal.flags.alvoraa_approval_write = True`, in `recalculate_progress` just before `goal.save()` | an early return at the top of `recalculate_progress`; a branch in `_update_trajectory` (line 39) | **No** | 179's flag line is untouched. My own writer is in `kra_scoring.py` and sets the flag itself |
| `goals_api.py` `set_goal_progress` | 3 lines at the top (`refuse_own_decision`), 1 flag line before `save` | one refusal after the `review_items.holds` check (AC-38) | **No**, within 10 lines | 179's flag line stays; mine adds no write |
| `goals_api.py` `submit_goal_update` | deletes the 4 optimistic roll-up lines | one refusal at the top | **No** | n/a |
| `goals_api.py` `approve_goal_update` | replaces the gate; **adds an 8-line block that writes `progress_pct` from the latest approved update**; adds the flag line | skip that write when the objective is measured in a by-KRA cycle | **YES, the one real overlap.** I wrap 179's block in `if not kra_scoring.is_measured(goal):` and leave the flag line and its position unchanged. The approval itself still records. Edge only: a pending update logged before measures existed | the flag line is not moved, so 179's guard still passes; with no write there is nothing to guard |
| `goals_api.py` `get_goal_update_log`, `evidence.py`, `performance_api.py` `approve_kpi_update`, `get_kpi_update_log` | gate rewrite, `can_action`, flag | **none** (4.2 and 4.6 keep me out of them) | No | n/a |
| `controllers/approval_lock.py` (new, 179) | all of it | **calls** `approver_kind`, `_is_leaver`, `_in_hr_scope`, `APPROVAL_WRITE_FLAG`; **appends** one function, `hr_scope_companies(user)` (the list form HR scope, SEC-7 and SEC-10 need; `_in_hr_scope` is single-person only) | No (append only) | the two functions share the rule; I do not copy it a third time. Note: 176's `goal_checkins.hr_companies` is a third copy; unifying the three is a follow-up, not this slice |
| tests | 13 files plus 3 demo seeds get flags | only new test files | No | every 178 test that writes an approved value sets the flag the way 179 did |

**Proof that the two interlock (a test I will write and break):** approve a reading as the manager; the stored objective figure moves; remove the flag line from `recalculate_objective`; the same test must fail with 179's refusal; restore it. Committed first, per the rule.

## 6. How each SEC, PRIV and OPS item is met

| Item | How | Where | Test |
|---|---|---|---|
| **SEC-1** guide: self, Active line (any depth), HR in scope; refused otherwise, logged `178-SEC-1` | new `kra_api.get_kra_guide` using `access.refuse`; line walk by `alvoraa_goals.permissions.descendants` (existing, used by `_validate_linked_objective`); HR by 179's `approver_kind` pieces; refusal for a missing subject uses the same words as "not allowed" | `kra_api.py` | HTTP matrix, one test per actor (AC-48); read the line in `security.log` |
| **SEC-2** guide keys only `{designation, kras}` / `{kra,title,weightage,objectives}` | `role.template_for_employee` + `role._kras_of` + one grouped count | same | key-set equality; count excludes cancelled |
| **SEC-3** self-approval P0 | **slice 179**, not here | - | 178 AC-19, AC-32, AC-61 run on top of it |
| **SEC-4** approvers | **slice 179** (4.8) | - | AC-9 to AC-11 tests only |
| **SEC-5** definition lock | 4.5 | `review_items.py`, `set_cycle_membership` | AC-55 to AC-59; break-test: delete the new clause, AC-57 fails |
| **SEC-6** no typed % on a measured objective | refusal in `set_goal_progress` and `submit_goal_update` | `goals_api.py` | AC-38, for owner and HR |
| **SEC-7** ready list and generate scoped | `hr_scope_companies` + `permitted_employees` as **one** filter, not per person; leaver refused; System Manager with no HR role sees nothing | `performance_api.py` | AC-69; no key ending `_pct`, `score`, `rating` |
| **SEC-8** Generate anyway | server re-reads the cause; `refuse_hr_step_in_line`, `refuse_own_rating` (both exist in `access.py`, proven by grep); one `Comment` on the Appraisal with cause and count, no figure | `performance_api.py` | AC-70, AC-71 |
| **SEC-9** card figure on the server, only for rows the caller may approve | 4.6 | `inbox_api.py` | AC-60 to AC-62 |
| **SEC-10** HR reads follow company | `permissions.py`: for HR Manager/User who is not System Manager add `company in (...)` through Employee; System Manager held to Company permissions. **Note:** today's text builds an `IN (...)` list of every allowed id; I use a subquery so the statement does not grow with headcount | `permissions.py` | AC-12, AC-13 |
| **PRIV-1** overall score only in the review, opened on purpose | new `get_goal_score(appraisal)`, separate call; uses `review_items.overall_rating_visible` and `RATING_RELEASED` (both exist); `get_my_goals` and `review_payload` carry no score key | `performance_api.py`, `portal.js` | AC-76 to AC-78, AC-92; search every answer for the score keys |
| **PRIV-2** no figure in a log, error, bell, email, export, chart | new refusals log `who, endpoint, doctype, name, rule` via `access.refuse`; `frappe.throw` texts name a cause; no `log_error` with values; the recalc failure log carries names only | all | AC-94 with known figures 77.5 and 88.75 |
| **PRIV-3** the sum is the score | one `compute`; the review call and `_scored_items` both call it | `kra_scoring.py` | AC-79 (needs 4.7) |
| **PRIV-4** no new store | exactly two fields, no cache, no snapshot, no DocType | - | AC-95: migration diff, grep for `frappe.cache` |
| **OPS-15/23** default old; none on until Surbhi | `is_by_kra` is exact-match; mark set by one helper from `hr_create_cycle` and `save_cycle_wizard` (and `hr_start_appraisal_process` goes through `hr_create_cycle`); switch off means `Item weights` | `kra_scoring.py` | AC-14 (snapshot), AC-16, AC-18 |
| **OPS-16** hourly job skips | 4.4 | `goal.py` | AC-19 |
| **OPS-17/18** ready list ≤10 queries and equal at 20 and 200; generate reads once before the loop | grouped reads into dicts; `template_for_employee` never called per person | `performance_api.py` | query-count test |
| **OPS-19** late answer dropped | front-end only | `portal.js` | DOM test, both delivery orders |
| **OPS-20** guide ≤7 queries | `_kras_of` (2) + one grouped count + scope reads | `kra_api.py` | count test at 3 and 10 areas |
| **OPS-21** time a 363-person generate | on a throwaway demo copy with one template made first | test report | recorded; >120 s becomes a `long`-queue job and comes back to Surbhi first |
| **OPS-22** no cache, nothing in page or `/assets/` | no cache code; no score key in `portal.js` | - | AC-99 |
| **OPS-24/25** monitoring and rollback | read-only commands written in the test report for Surbhi to approve; rollback rehearsed on dev | release notes | AC-100 |

**AC groups.** A: retired (179). B: tests only (179). C: SEC-10. D: Custom Field, `guard_scoring_mark`, helper, hourly skip. E: `kra_scoring.compute` and the live adapter. F: forms plus `refuse_weights`. G: guide and the create-goal list. H: `update_goal(kra=)`. I: the lock. J: 4.6. K: ready list and generate. L: `get_goal_score`, review adapter, 4.7, rating refusal. M, N: words, dotted-line condition, cycle board, descriptions. O, P: privacy tests and measurements.

## 7. NFR verdicts (against the plan; I re-assess against the code I write)

| Dimension | Verdict | Why |
|---|---|---|
| Performance | **degrades slightly, bounded** | Goals page +≤6 fixed queries (grouped, none per goal). Inbox +≤4 per page. Generate: reads once before the loop. Guide ≤7, ready list ≤10 (equal at 20 and 200). I add nothing per row to the existing N+1s in `get_my_goals` and `goals_api.get_pending_approvals`, and I do not fix them. Numbers are **estimates** until measured (AC-68, AC-97, AC-98) |
| Security | **improves** | SEC-1, 5, 6, 7, 8, 9, 10 close real gaps (generate has no scope today, proven; HR reads every company's goals, proven in 01c). New surface: three whitelisted calls and one hook, each with its own server check |
| Reliability | **neutral** | Recalc runs inside a savepoint and never blocks the live save; every write is the same answer if run twice; generation keeps its per-person savepoint. Risk: a stale stored number until the next event (section 8, R-4) |
| Scalability | **neutral** | All new reads are grouped. Generation still runs in the web request (120 s limit); timed at 363 before anyone decides on a job |
| Maintainability | **degrades slightly (accepted)** | Two models live side by side for ever (old cycles keep item weights), so six existing functions gain an `is_by_kra` branch. Mitigation: one `compute`, one `is_by_kra`, one module |
| Data integrity | **improves** | Only approved readings score; weights frozen on the Appraisal rows; locks stop score moves outside an approval; stored score kept equal to the sum (4.7) |
| Compliance / privacy | **improves, with the gate Surbhi already set** | Score shut by default; no figure in logs; no new store; written sum is the DPDP accuracy evidence. Q-J stands: not acceptable for a client cycle with real data until the grievance route exists |

## 8. Risks nobody asked about

- **R-1 AC-57 and the portal.** `set_cycle_membership` bypasses the hook (bad news 2). Fixed in 4.5.
- **R-2 Widening the lock could break HR's generate.** `attach_ongoing_to_cycle` moves `appraisal_cycle` with `frappe.db.set_value` (no hook), so the widened lock does not stop HR re-claiming goals that have approved readings. That is allowed (HR in scope may change). **Proven by reading `:1298`.** I will not widen it.
- **R-3 The cycle mark.** The migrate may leave NULL on old rows. `is_by_kra` treats anything but `By KRA` as old (4.1). I will check on a demo copy and say which.
- **R-4 Stored `progress_pct` can be stale.** The Goals page computes its figure fresh from facts; the stored number is what trajectory, the cascade total and the old hourly job read. A cycle date edit or a missed recalc leaves it behind until the next event. Accepted; the page and the review never read it for a score.
- **R-5 The window.** R1 says use the cycle window, not `KPI.attainment_pct`. The live total on the KPI includes readings dated after the cycle end. Both numbers will exist; the Goals page must show only the windowed one. Tested by the late-dated reading (E-5).
- **R-6 `hr_start_appraisal_process` creates a cycle and generates at once (line 931).** With the switch on, that cycle is by-KRA and a brand-new cycle has no goals, so generate throws "Nothing is attached". Today that is the same for item weights. Needs one test, not code.
- **R-7 Rolling the switch back.** Once one by-KRA cycle exists, rollback cannot cleanly undo it (OPS-25 says so). The switch is the safeguard; nothing in code makes it safer.
- **R-8 `Alvoraa Review Item` JSON.** A DocType JSON edit is a hot-file action (`parallel-work.md` section 6). The field is added with a `modified` bump so migrate applies it. DocType JSON is not a place for a second edit by anyone else; I will check the board before touching it.
- **R-9 Same rule, three copies.** 176 (`goal_checkins`), 179 (`approval_lock`) and my `hr_scope_companies` hold the HR-scope rule. Follow-up ticket to unify after all three are on `main`. **Intentional trade-off, labelled.**
- **R-10 The ready list's "role changed in the cycle" test (E-4)** depends on ERPNext's work-history table, which I cannot read in this checkout (spec's own UNVERIFIED). Q-F decided: use the fallback if I cannot confirm it cheaply. I will try once, then fall back.
- **R-11 `save_review_page` (line 4468) and `save_manager_review` (5156)** may also write item ratings. I read only `save_review_item_rating` (line 4768) closely. **Not checked**; I read both before writing the rating refusal.
- **R-12 `hr_generate_appraisals` takes only `_require_hr`**, so SEC-7 changes who may run it even for **old** cycles (Q-3 decided yes). Every existing HR user with a single company is unaffected (inferred); an HR user whose company was a System Manager's "every company" is not. Release note needed.
- **R-13 Hindi** not delivered (decision D): a recorded gap against `nfr-budget.md` section 7.

## 9. Files expected to change (parallel-work check)

Work board `.claude/work-in-progress.md`: **no row** names goals, KPIs, `kra_api`, `review_items` or `portal.js` goals blocks (proven: read all rows; the last updated is 8 Dec). Slice 176 landed on `dev` (`ae10c46cf`, `95d4a8db3`, `847ed447f`) and holds no open code. Slice 179 is live in the worktree above. `docs/slices/097-role-jd-kras-appraisal/` is an untracked docs folder; **not checked** whether its "B" half (appraisal page) is being coded. I will ask Surbhi before editing `portal.js`, `hooks.py` and the DocType JSON (hot files).

| File | Change | Size |
|---|---|---|
| NEW `alvoraa_goals/alvoraa_goals/kra_scoring.py` | rules, adapters, writer, guards | main body |
| `alvoraa_goals/alvoraa_goals/hooks.py` (hot) | KPI `on_update` list entry; `Appraisal Cycle` block | 3-4 lines |
| `alvoraa_goals/alvoraa_goals/controllers/goal.py` | early return; trajectory branch | ~8 lines |
| `alvoraa_goals/alvoraa_goals/controllers/kpi.py` | `refuse_weights` call in `validate_kpi` | 1-2 lines |
| `alvoraa_goals/alvoraa_goals/review_items.py` | `kra` in `_goal_copy`; lock widened; `kra` in `LOCKED_FIELDS`; resync in `refresh_review_items` | ~40 lines |
| `alvoraa_goals/.../doctype/alvoraa_review_item/alvoraa_review_item.json` (hot) | one field `kra` | 1 field |
| `alvoraa_goals/.../doctype/individual_goal/individual_goal.json`, `kpi/kpi.json` | description text only (H4) | words |
| `alvoraa_goals/alvoraa_goals/permissions.py` | SEC-10 | ~15 lines |
| `alvoraa_goals/alvoraa_goals/controllers/approval_lock.py` (179's) | append `hr_scope_companies` | ~12 lines, append only |
| `alvoraa_portal/alvoraa_portal/kra_api.py` | `get_kra_guide` | new function |
| `alvoraa_portal/alvoraa_portal/performance_api.py` | cycle helper calls; scored items; generate; ready list; score call; delete/cancel; rating refusals; suggest/submit; cycle board | many small, no new `ignore_permissions` |
| `alvoraa_portal/alvoraa_portal/goals_api.py` | `get_my_goals` keys; refusals; `update_goal(kra)`; `approve_goal_update` wrap; `delete_goal` | many small |
| `alvoraa_portal/alvoraa_portal/inbox_api.py` | `before_pct`, `after_pct`, why | ~25 lines |
| `alvoraa_portal/.../public/js/ess/portal.js` (30,696 lines) + `panels.css` | goals page, create form, guide, card, review, ready list; 3 `Math.round` sites | ~15-25 KB raw (estimate, 07) |
| `hrms/hrms/alvoraa_org_structure/dotted_line.py` | one condition | 3 lines |
| `alvoraa_portal/.../tests/test_portal_security_010.py` | one new ceiling row (`kra_scoring.py`: 1, with a reason) | 1 row |
| NEW tests | maths (pure), permissions and abuse over HTTP, query counts, migration snapshot, DOM | the test engineer's slice |

I count 17 touched files plus tests. That is more than "fewest files", and every one is named by an AC. The two I would drop first if told to: `dotted_line.py` (spec W1; only matters if the org-structure feature is on) and the three description edits (AC-90).

## 10. Migration and patch needs

- **No patch, no data backfill.** Old cycles stay as they are; no number moves.
- **Migrate does two things:** `create_custom_fields` for `alvoraa_scoring_model` (in `review_items.after_migrate`, which already runs on migrate and on install, `hooks.py` lines 101-106), and the DocType sync of the one `Alvoraa Review Item.kra` field.
- **Check on a throwaway copy of the demo** (363 draft appraisals, 19 KPIs, 19 goals, 2 cycles; proven in 07 §1) before and after: every cycle, submitted appraisal, review copy, KPI and goal identical except the new column (AC-14); time the migrate (OPS-21).
- Rollback: redeploy the previous image tag with migrations off; the two fields stay as unused columns (OPS-25). Not rehearsed yet.
- I will run **no** `bench migrate`, `clear-cache`, `build`, `docker cp` or push without Surbhi's word.

## 11. Architecture: what is new, and where each server guard sits

```mermaid
flowchart TB
    subgraph CLIENT["Browser: portal.js, next-inbox"]
        G["Goals page, Create goal, Add a measure"]
        INB["Inbox: goal_updates row card"]
        REV["Review: Open my goal score"]
        HRP["HR page: ready list, Generate"]
    end

    subgraph API["Whitelisted calls (server checks every one)"]
        GMG["goals_api.get_my_goals (keys added)"]
        UG["goals_api.update_goal(kra) NEW arg"]
        SGP["set_goal_progress / submit_goal_update: refuse on measured"]
        AGU["approve_goal_update: skip write if measured (179 block wrapped)"]
        AKU["performance_api.approve_kpi_update (179 gate + flag, untouched by 178)"]
        KG["kra_api.get_kra_guide NEW"]
        IBX["inbox_api rows_fn: before_pct / after_pct NEW"]
        GS["performance_api.get_goal_score NEW"]
        RL["performance_api.hr_ready_list NEW"]
        GEN["performance_api.hr_generate_appraisals: scoped, by-KRA, generate anyway"]
        CYC["hr_create_cycle / save_cycle_wizard: one helper sets the mark"]
        DEL["delete_kpi / hr_cancel_kpi / delete_goal / set_cycle_membership: lock"]
    end

    subgraph GUARDS["Server guards"]
        G179["refuse_self_approval (slice 179, before_validate): flag alvoraa_approval_write"]
        LOCK["enforce_definition_lock widened (SEC-5)"]
        SC["permissions.py HR reads by company (SEC-10)"]
        CG["guard_scoring_mark on Appraisal Cycle (AC-15, AC-17)"]
        SCOPE["approval_lock: approver_kind, hr_scope_companies (179 + 1 appended fn)"]
        OWN["access.refuse_hr_step_in_line, refuse_own_rating"]
    end

    subgraph CORE["alvoraa_goals: kra_scoring.py NEW (the only place the maths lives)"]
        CMP["compute(): R1 to R14, pure, no database"]
        LIVE["live adapter: grouped reads"]
        COPY["copy adapter: review copies + frozen KRA rows"]
        WR["recalculate_objective(): writer, sets 179's flag"]
        ISK["is_by_kra / new_cycles_on (site switch)"]
    end

    subgraph HOOKS["Hooks"]
        KON["KPI on_update / delete NEW: savepoint, names-only log"]
        HJ["hourly recalculate_progress: early return on measured"]
        RFI["refresh_review_items: also resync frozen KRA rows"]
    end

    DB[("Individual Goal, KPI, Appraisal, Appraisal Goal rows, Alvoraa Review Item.kra NEW, Appraisal Cycle.alvoraa_scoring_model NEW")]

    G --> GMG
    G --> UG
    G --> KG
    G --> SGP
    INB --> IBX
    INB --> AKU
    REV --> GS
    HRP --> RL
    HRP --> GEN
    HRP --> CYC

    UG --> LOCK
    DEL --> LOCK
    KG --> SCOPE
    RL --> SCOPE
    GEN --> SCOPE
    GEN --> OWN
    AKU --> SCOPE
    AGU --> SCOPE
    AKU -->|"save"| G179
    AKU -->|"on_update"| KON
    KON --> WR
    WR -->|"save with flag"| G179
    G179 --> DB
    CYC --> CG
    CG --> DB
    GMG --> LIVE
    IBX --> LIVE
    GEN --> LIVE
    RL --> LIVE
    GS --> COPY
    RFI --> COPY
    LIVE --> CMP
    COPY --> CMP
    WR --> CMP
    CYC --> ISK
    GMG --> ISK
    HJ --> ISK
    SC --> DB

    classDef new fill:#e6f4ea,stroke:#2e7d32,color:#000
    classDef changed fill:#fff8e1,stroke:#f9a825,color:#000
    classDef other fill:#e3f2fd,stroke:#1565c0,color:#000
    class KG,IBX,GS,RL,CMP,LIVE,COPY,WR,ISK,KON,CG new
    class GMG,UG,SGP,AGU,GEN,CYC,DEL,LOCK,SC,HJ,RFI changed
    class G179,SCOPE,AKU other
```

Green: new in 178. Yellow: existing, changed by 178. Blue: slice 179's, used, not edited by 178 (except the one appended function in `approval_lock.py`). Every box in "Server guards" runs on the server whatever the browser sends. The browser never recomputes a figure.

## 12. Order of work, once Surbhi approves

1. (Now, no shared files) pure `compute`, `is_by_kra`, the cycle Custom Field and guard, the review-copy field, `get_kra_guide`, `hr_ready_list`: with their tests, each break-tested after a commit.
2. Wait for 179 on `dev`. Fetch, read every incoming diff aloud, rebase.
3. The shared-file edits in section 5 order: `goal.py`, `hooks.py`, `goals_api.py`, `performance_api.py`, `inbox_api.py`, `review_items.py`, `permissions.py`.
4. Screens, smallest first: Goals figures, create-goal guide, card, ready list, review.
5. Run only the modules I touched plus direct neighbours, one at a time, on my own container and site; write `03-implementation-notes.md`; stop for review and for each push.

## 13. Questions for Surbhi (only what is genuinely new)

**Q-N1. Should the "no score moves without an approval" rule also cover cancelling or deleting an objective, and taking it out of the cycle?** (She decided Q-A for measures only.) Today the creator can cancel or delete an objective, or move it out of a cycle with `set_cycle_membership`, after Rohit approved readings on it. In a plain average that lifts the area figure. **Recommendation: yes.** Same rule as Q-A: once any reading under it is approved, only the in-line manager or HR in scope can cancel, delete or move it. Cost: one shared check used in four places, about 20 lines, and one more refusal message. If she says no, I build only what the spec says, and the gap is written in the notes as accepted.

No other new question. Not hers to answer (carried): compliance question C and "tell employees before a cycle" stay with counsel. Q-J stands as a gate before any client cycle.

## 14. Not checked

Whether Frappe fills existing rows with a Custom Field default on migrate. `frappe.conf` reading of the switch on the bench's Frappe version. Whether `save_review_page` and `save_manager_review` write item ratings. ERPNext's work-history table (E-4). Role counts and any custom permission rows on a real tenant. Whether 097's "B" half is in flight. aahr, teemac, tft data. A measured page time, generate time, or response header. The Hindi gap. I opened no browser and no bench.

## 15. What I need from Surbhi

Approve (or change) the strategy in section 4, the order in section 5, and answer Q-N1. This approves the local build only, after 179 is on `dev`. No push, no deploy, no migrate.

## Strategy gate — Surbhi's decisions, 14 Dec 2026

"Yes, go ahead" to the plan and to every recommendation:

1. Q-N1 yes: once readings on an objective are approved, only the manager in line or HR in scope may cancel, delete or move it out of the cycle (same rule as Q-A, covers update_goal(status="Cancelled"), delete_goal, set_cycle_membership).
2. OPS-27 yes: two releases after the 179 hotfix — Release A (dev to main at a named SHA with 176 + 179 and no 178, production-copy dry run first), then Release B (178 alone, switch off). 178 lands on dev as one contiguous run of commits; never cherry-picked.
3. OPS-33 yes: read-only count of goals, KPIs and cycles on aahr, teemac, tft before Release B.
4. OPS-29 yes: run CI by hand (workflow_dispatch) on the candidate branch; no pull request against main.
5. OPS-26 to OPS-36 accepted. DevOps's view on 4.1 taken: a blank cycle mark is a test failure, not an allowed state.

Build order: the no-overlap parts start now on a branch off origin/dev; files shared with 179 are not edited until 179 is on dev, then 178 rebases onto it. Local build only — no push, no deploy.
