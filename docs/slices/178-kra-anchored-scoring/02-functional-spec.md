---
slice: 178-kra-anchored-scoring
ticket: ALV-669. Dependency: slice 179-kpi-self-approval-block (ALV-692, SEC-3)
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-14
status: draft. I recommend; Surbhi decides.
risk tier: 1 (set in the brief: it changes the number a review is built from, and that number may later touch pay)
inputs: [01-product-brief.md (with Surbhi's decisions, 14 Dec), 01a-ux-opportunities.md (headings only), 01b-ux-design.md (with her decision "go with the design"), prototype-v1/index.html (not opened; I worked from 01b section 13, PT-1 to PT-26), 01c-security-privacy-requirements.md, 07-devops-inputs.md sections 1 to 3, docs/product/stories/ALV-669-kra-weights-and-kpi-rollup-story.md, definition-of-ready-done.md, handoff-contract.md, usage-discipline.md]
---

# 178 KRA-anchored scoring: functional spec

Labels used on every claim: **proven** (I read the line, file and function named), **inferred** (from what I read, source named), **not checked**. Code was read with `git show` on `origin/dev` at `0476d26a1` (fetched 14 Dec 2026), never the shared checkout. I ran nothing. I did not open `prototype-v1/index.html`; I built the screen list from the agreed `01b` section 13 (PT-1 to PT-26).

## 0. Bad news first

1. **SEC-3 (ALV-692, the live self-approval P0) is NOT in this slice.** Surbhi decided it ships first, as its own slice, `179-kpi-self-approval-block`. In this spec it is a **dependency met by slice 179** (section 2a). No 178 story or AC repeats it. **178 must not reach main until 179 is on main** (01c: "this slice cannot ship on main until SEC-3 is met"). Everything below that says "approved readings are the only input to the score" is only true once 179 has landed.
2. **A hole 01c did not list, in the same family as SEC-3, handed to slice 179 (not specified here).** The `value` and `log_date` of an *already approved* reading are not read-only (`kpi_progress_log.json`: `value Float`, no `read_only`), and the review recount reads them (`review_items._load_facts`, line 548; `_numbers_for`, line 608). So an approved 8 could be edited to a 10 after approval. Inferred from the code, not run. **Proposal for slice 179 and 01c's owner to confirm.** Also needed by 179: the 178 code that writes readings and recalculates (US-5) must set 179's document flag; the flag name is 179's to choose.
3. **Another lever: an employee can delete a measure that scores badly.** `delete_kpi` (`performance_api.py` line 2610) lets the creator delete her own KPI; `review_items.refuse_delete_while_held` stops it only once an open review holds it (`hooks.py` line 42). In a plain-average model, deleting a 0% measure lifts the objective. A cancelled measure also drops out (rule 2), and `status` is explicitly not locked (`enforce_definition_lock` docstring, `review_items.py` line 1824). Brief P-7 covers a generous manager only. Proposal in US-10, question Q-A.
4. **The story's rule 12 ("a number inside an open review never moves") is not what the code does, and it cannot be built without a new snapshot.** Open reviews follow approved readings until the freeze point (`review_items.refresh_copies_of`, line 1914; `open_review`, line 218; default freeze "HR sent"). I recommend we keep the code's rule and reword AC-85 (was story AC-19). Surbhi must confirm (Q-B).
5. **A second place creates cycles.** `hr_create_cycle` (line 1682) is not the only one: `save_cycle_wizard` builds its own `Appraisal Cycle` (line ~1790, `frappe.new_doc`). The brief's "only `hr_create_cycle` sets the new model" would leave the wizard on the old model. Spec says: one helper, both paths (US-4).
6. **A new-model score arrives early and wakes someone up.** `dotted_line.request_dotted_line_feedback` (hrms `alvoraa_org_structure/dotted_line.py`, line 113) treats any non-zero `total_score` as "manager has prepared". A machine-made score is non-zero at generation. That is 01c's W1; I resolve it in US-16 (AC-88).
7. **The HR cycle board will show a false alarm for every person.** `hr_cycle_summary` sets `weightage_ok = total_weightage == 100` from review copies' `weightage` (`performance_api.py` ~line 2875). In a by-KRA cycle those are all 0. US-16, AC-89.
8. **Demand is still unproven** (brief bad news 1). The read-only production look (07 §1 results) found **0 cycles, 0 goals, 0 KPIs on DTC and Grace**, and only demo data on the demo site. Nothing in flight can be broken, and nobody is waiting. Aahr, teemac, tft: not checked.
9. **Hindi is not delivered** (Surbhi's decision D). This is a recorded gap against `nfr-budget.md` section 7, not a miss.

## 1. Cross-module reach

| App | Touched? | How |
|---|---|---|
| `alvoraa_goals` | **Yes, most of it** | `controllers/goal.py` (recalculate, trajectory), `controllers/kpi.py` (refuse hook), `review_items.py` (copy field, lock, recount, payload), `scheduled_jobs.py` (hourly skip), `hooks.py` (new doc_events), Individual Goal / KPI / child-row DocType JSON |
| `alvoraa_portal` | **Yes** | `goals_api.py`, `performance_api.py`, `kra_api.py`, `hr_api.py` (read-only cross-check), `public/js/ess/portal.js` (screens), `goal_checkins.py` (label only) |
| `hrms` (the repo's own copy) | **Yes, small** | `alvoraa_hr_core/role.py` (read only, reuse), Appraisal Cycle custom field + guard, `alvoraa_org_structure/dotted_line.py` (one condition) |
| `erpnext` | Read only | Employee, Designation (`Designation.appraisal_template`, read at `role.py` line 53) |
| `frappe` | No change | REST `update_doc` behaviour is the reason for slice 179 (01c, `frappe/api/v1.py` lines 50-58) |
| `alvox_compensation` | **No** | Dropped app (memory). 01c grep found no increment or promotion code in `alvoraa_goals` or the two APIs |

HRMS domains: **appraisals** (core), **goals**, **org structure** (dotted line, reports-to), **payroll** (not reached; compliance question C), attendance (the final-score formula may include an attendance term, `attendance_score.py`; unchanged), leaves and learning: not touched.

Personas: **Employee** (Asha, phone first), **Line manager** (Rohit, up to 40 reports), **HR Manager** (Meena, month-end bulk). **CXO**: nothing changes and nothing new may appear (brief C1, C2). Frontline employee: Asha on a shared phone is the stress case.

## 2. Gap analysis (what Frappe HR and our apps already do)

| # | Requirement | What exists today (read) | Verdict | Cost |
|---|---|---|---|---|
| G1 | KRA % is the only weight; plain-average roll-up | HRMS "automated" mode reads Frappe's `Goal`, not our `Individual Goal`, so every KRA would score 0 (brief 3a; assessment 13 Dec; **not re-read by me**). Our manual path writes `Appraisal Goal` rows (`kra` Small Text, `per_weightage` Float, `score` Float; `appraisal_goal.json`), and HRMS computes `total_score = sum(score x per_weightage / 100)` (`appraisal.py` `calculate_total_score`, line 165) | **Extend**: reuse `Appraisal Goal`, one row per KRA; new pure scoring function | M |
| G2 | "Which maths" mark on the cycle | `Appraisal Cycle` JSON has 24 fields, none for this (proven). `kra_evaluation_method` exists but means Automated vs Manual, and old cycles are also Manual, so it cannot carry it | **Configure + Extend**: one Custom Field (the same `create_custom_fields` pattern as `review_items.after_migrate`, line 108) plus a guard | S |
| G3 | KRA on a review copy | `Alvoraa Review Item` has no `kra` (proven, JSON field list). Copy is built by `_goal_copy` (line 418) | **Configure**: one field in the app's own DocType JSON, set in `_goal_copy` | S |
| G4 | Area guide for another person | `get_my_kras` is self-only on purpose (ALV-580; `kra_api.py`). `role._kras_of` returns title, description, weightage only, **no KRA id** (`role.py` line 90) and `role_for_employee` says so deliberately (097 SEC-3) | **Build new** small whitelisted function `kra_api.get_kra_guide` (01c section 5). Rejected cheaper rung: passing `employee` to `get_my_kras` reopens ALV-580 | S/M |
| G5 | Set a goal's KRA later (Decision E) | `update_goal` has no `kra` argument (`goals_api.py` line 688, proven). Edit rights: creator or HR in scope (`_require_can_edit`, line 664) | **Extend**: one argument, same gate | S |
| G6 | Stop self-approval (SEC-3) | `controllers/kpi.refuse_rating_changes` (line 140) is the working shape: `before_validate`, no role exempt, a document flag for repair scripts | **Dependency: slice 179, not built in 178** | - |
| G7 | Active-only approvers, HR scope (SEC-4) | `my_emp` lookup has no status filter (`performance_api.py` line 577 area; `goals_api.py` line 1240 area, proven). HR branch uses `permitted_companies` | **Extend** | S |
| G8 | Freeze definition once a reading is approved (SEC-5) | `enforce_definition_lock` (line 1824) triggers only when "an open review holds it"; `kra` is not in `LOCKED_FIELDS` (line 1717, proven) | **Extend**: widen the trigger, add `kra` | S |
| G9 | HR Desk read follows company (SEC-10) | `employee_query_conditions` returns no filter for HR (`permissions.py` line 122; 01c proven) | **Extend** | S |
| G10 | Approval card "0% to 40%" | `get_pending_approvals` (line 1386) loops one `get_doc` per employee and per KPI/goal. Count version exists (`get_pending_approvals_count`, line 1461) | **Extend**: add `before_pct`/`after_pct` from grouped reads; do not add a per-row `get_doc` | M |
| G11 | HR ready-check list | None. Today `hr_generate_appraisals` returns a `skipped` list of names and reasons after the fact (line 2795, proven) | **Build new** read function (no new DocType) | M |
| G12 | Generate one row per KRA | `_apply_kpis_to_appraisal` (line 1517) throws unless item weights total 100 | **Extend**: branch on the cycle's mark | M |
| G13 | Written sum in the review; shut by default | `review_payload` (line 1106) has no goal score. `get_appraisal_data` shows totals only from "Employee Final Review" on (`goals_api.py` line 965) | **Extend**: new section, new on-purpose call | M |
| G14 | No typed KPI rating (rule 10) | Live KPI ratings are already refused (`refuse_rating_changes`). Ratings live on review copies; `submit_appraisal` demands every `score > 0` (line 1567) | **Extend**: server refuses `manager_rating` on item rows in a by-KRA cycle; skip the unrated check | S |
| G15 | Hourly job must not overwrite measured objectives | `recalculate_all_progress` loops `status Active, docstatus 1` and calls `recalculate_progress` (proven). Count today: 0 such goals on DTC, Grace, demo (07 §1) | **Extend**: guard inside `recalculate_progress`, so evidence approval is covered too | S |
| G16 | Cascade parent measured by its own measures only (rule 9) | `_validate_linked_objective` lets a KPI hang off an objective owned by someone above (`kpi.py` line 32) | **Configure by rule**: count only measures whose `employee` = the objective's `employee`. No roll-up code. | S |
| G17 | Weight box removed | Portal `create_goal` takes no weightage already (`goals_api.py` line 588, proven). KPI form asks Weightage (design 01b section 2, read by design; **not re-read by me**) | **Configure** (form only) + server refusal | S |
| G18 | "N team objectives linked" line (story step 8) | none | **Drop from this slice**: brief M4 says later and Surbhi said yes to all recommendations | - |
| G19 | Frappe automatic KRA mode | Reads `Goal` | **Drop** (brief 7) | - |
| G20 | Nightly job, settings page, formula chooser, snapshot table, cache | none | **Drop** (OPS-7, PRIV-4) | - |
| G21 | Hindi | none | **Drop for this slice** (decision D) | - |

**Single source of truth.** Two models describe a person's areas: the role's `Appraisal Template` (HR sets, 100% total) and the free `Individual Goal.kra` link. The **template is the truth for names and %**; `Individual Goal.kra` is the person's choice among them. A goal under a KRA not on the template counts nowhere and is listed for HR (Surbhi's decision). The **weights used in a review are frozen on the Appraisal's own `goals` rows at generation** (see 4), so a later template edit cannot move an open review.

**Ladder rung:** 4 (new code), plus 3 (two fields). Rungs 1 and 2 fail for the reason in G1. No new DocType, app, setting page, queue, job or cache.

## 2a. Dependency met by another slice

| Item | Where it is specified | What 178 needs from it | Test in 178 |
|---|---|---|---|
| **SEC-3 (ALV-692)**: nobody can mark a reading approved, or set the stored progress, except the server's own approve and recalculate code | **Slice `179-kpi-self-approval-block`** (Surbhi's decision, 14 Dec 2026). Not repeated here. | The refusal is live before 178 is on main. 178's server writes (recalculate on approve, reject, add, cancel; the hourly job; evidence approval) must still pass it, using 179's document flag | AC-19 and AC-32 run with 179 present. No 178 AC re-tests the refusal itself |
| Hand-off to 179 (a proposal, not a 178 requirement) | Section 0 item 2 | Freeze `value` and `log_date` of an approved reading; refuse deleting it; list every writer of approved rows (demo seeders, tests); the DPA line 658 correction | none in 178 |

## 3. How a score is made: the rules (numbered R1 to R14)

This is the calculation. Everything else follows it. One pure function, `kra_scoring.compute(...)`, is the only place these rules live. It is fed by two adapters: **live facts** (Goals page and generation) and **review copies** (the review). A browser never recomputes anything.

| # | Rule |
|---|---|
| R1 | **A reading counts only if its `approval_status` is `Approved`** and its `log_date` is inside the window. The window is the review period narrowed by the item's own period (`review_items._row_window`, line 586). On the Goals page the window is the person's current cycle dates narrowed the same way. `[inferred]` this makes Goals and review agree except for readings dated after the cycle end, which the live KPI total includes and the review excludes (`_reading_date` docstring, `performance_api.py` line ~470). The live figure must use the window, not `KPI.attainment_pct`. |
| R2 | **Measure %** = `controllers.kpi.attainment(actual, target, direction)` (line 93) on approved readings. Cumulative: sum of readings in window. Absolute: the latest by date. No approved reading: 0. Shown **uncapped** (500%) on the measure, **capped at 100 in the average**. Lower-is-Better with actual 0 scores 0: known quirk ALV-668, not in scope. |
| R3 | **Measures of an objective** = KPIs with `individual_goal` = the objective **and `employee` = the objective's `employee`** and status not Cancelled. Measures logged by someone else against it (allowed by `_validate_linked_objective`) are not counted (rule 9). A standalone KPI with no objective counts nowhere. |
| R4 | **Objective % with measures** = plain average of the capped measure %. A measure with no approved reading counts 0 and is counted in "M" of "N of M updated". If every measure is cancelled, the objective has no measures (R5). |
| R5 | **Objective % without measures** = its approved evidence and approved progress updates, as today (`_numbers_for`, line 608, the Objective branch), capped at 100. Nothing approved: 0. A typed % (`set_goal_progress`) and the optimistic number `submit_goal_update` writes (`goals_api.py` line 1155) **are never score inputs**; the live figure uses R5's formula, not `progress_pct`. |
| R6 | **Measures win.** Once an objective has a measure (R3), its % comes only from R4. Evidence stays listed as proof. `recalculate_progress` (`controllers/goal.py` line 73) must not overwrite it. |
| R7 | **KRA %** = plain average of the objective % for that person's **Business** objectives (`goal_type` = Business) under that KRA, in the cycle, not cancelled (`status` and `docstatus`), not removed from the review. Development goals are not scored. `[proven]` today's `_scored_live_items` has **no** `goal_type` filter (line 1493), so the story's "as today" is not accurate. This is new. Zero objectives: see R11. |
| R8 | **Goal score** = sum over the template's KRAs of `KRA weight x KRA %`, divided by 100. Out of 5: `rating_from_attainment` (`kpi.py` line 209), i.e. `% / 100 x 5`. Worked example: 40 x 88.75 + 60 x 70 = 35.5 + 42 = **77.5%** = 3.875, shown **3.88**. |
| R9 | **Rounding.** Objective %, KRA % and each "adds" figure are rounded half-up to 2 decimals with `flt(x, 2)`, then summed. The total is the sum of the rounded "adds". So the written sum always adds up on paper. Display: up to 2 decimals, no trailing zeros (88.75, 70, 77.5), **everywhere**. Today's Goals card uses `Math.round(g.progress_pct)` (`portal.js` `tvGoalRow`, line 24466): that line must change. |
| R10 | **The weights are frozen at generation** onto the Appraisal's `goals` rows: one row per KRA, `kra` = the KRA id (KRA is named by its title, `kra.json` `autoname: field:title`, so the id is the title), `per_weightage` = template % that day, `score` = 0-5. The review reads weights from these rows. Template edits later change nothing. Rows must total exactly 100 (HRMS refuses otherwise). |
| R11 | **KRA with no live objective** when the review is computed counts 0% and the sum says "no objectives, counts 0%". Generation prevents it for new reviews (R12); this covers objectives cancelled afterwards. |
| R12 | **Generation holds a person** for: (a) a KRA with no objective; (b) a template that does not total 100; (c) a Business objective under a KRA not on the role; (d) **[new, not in the prototype] the person has no role template, so no KRAs at all** (an empty sum would produce a 0 score silently; Q-C); and, with an HR override, (e) readings waiting and (f) role change. |
| R13 | **Waiting** = any Pending reading under it (Pending KPI Progress Log, Pending Goal Progress Update, Pending Goal Evidence). On the **Goals page** a figure is hidden at every level that has a waiting reading below it (Surbhi's decision A). In the **review** the missing reading is written as 0% in words (R2), never hidden. |
| R14 | **Recalculate on approve, reject, add or cancel of a measure**, one person at a time, no nightly job. Each change writes the usual progress history line, for example "Recalculated from 2 measures." (`_append_audit_log`, `goal.py` line 134). |

**Trajectory** (`_update_trajectory`, `goal.py` line 39) uses `actual_progress / target_value`. For a measured objective `actual_progress` stays 0, so the card would show "Off Track" beside 77.5%. **Rule:** for an objective with measures, trajectory is worked out from its `progress_pct` in place of `actual / target`. Inferred from `goal.py` line 39 and `tvGoalRow` which colours by `g.trajectory` (`portal.js` line 24467). AC-31.

## 4. Process flow (plain words)

Worked example, made-up people (Asha Verma, Sales Executive; Rohit Mehra, her manager; Meena Kapoor, HR Manager). Template: Sales 40%, Customer care 60%. All figures here are the test data.

```mermaid
flowchart TD
    S0["Surbhi switches new-model cycles on for a site. Until then every new cycle is made on item weights"] --> A
    A["Meena creates the cycle. The cycle is marked: By KRA"] --> B
    B["Asha opens Goals, Create New Goal, picks Sales or No area. No weight box"] --> C
    C{"Did the area list load?"}
    C -- "Yes" --> D["She sees each area with 'counts for N%' and how many objectives it has"]
    C -- "No, or refused" --> E["She can still save. The area is chosen later by the person who created the goal, or HR"]
    D --> F
    E --> F
    F["Add a measure: name, target, better when. Person, cycle, objective are filled in"] --> G
    G{"Does every area have an objective?"}
    G -- "No" --> H["A quiet line on Goals. Nothing is refused"]
    G -- "Yes" --> I
    H --> I["Asha logs a reading"]
    I --> J{"What does Rohit do?"}
    J -- "Approves" --> K["It counts. Objective and area figures update. A history line is written"]
    J -- "Rejects" --> L["It does not count. The measure says Rohit did not approve it"]
    J -- "No answer yet" --> M["Card says Waiting for Rohit. No percentage at any level above it"]
    M --> N["HR sees the waiting readings in the ready list"]
    K --> O{"Measure cancelled, or Asha leaves, or the manager changes?"}
    L --> I
    O -- "Cancelled" --> P["Drops out of the average. Only the manager or HR may cancel one that has a reading (proposal Q-A)"]
    O -- "Leaves" --> Q["Measures stop updating. Nobody approves. Her review is HR's call"]
    O -- "Manager changes" --> R["The new manager approves from then on"]
    O -- "No" --> T
    P --> T
    Q --> T
    R --> T
    T["Meena opens the ready list for the cycle"] --> U{"Is anyone held?"}
    U -- "Fix first: empty area, template not 100, goal under an area not on the role, no role template" --> V["Not generated until fixed. Link on every row"]
    U -- "Your decision: waiting readings, role change" --> W["HR fixes it or presses Generate anyway after reading what it costs the person"]
    U -- "Nobody held" --> X
    V --> T
    W --> X["One button creates the reviews. Weights are frozen on each review"]
    X --> Y["Asha opens her review on purpose: Sales 88.75 x 40% = 35.5. Customer care 70 x 60% = 42. Goal score 77.5% = 3.88 of 5"]
    Y --> Z["Rohit gives his feedback score as today. No typed rating per measure"]
    OLD["A cycle made before release"] --> OLD2["Everything works as it did. Nothing here changes"]
    CAS["Asha's objective is linked to Rohit's"] --> CAS2["Rohit's objective is measured by his own measures. Asha's work counts once, in her review"]
```

**Unhappy paths (not on the chart):** two approvals of the same reading at once (the later one fails with Frappe's "modified" message, `open_review` shows the pattern at line 218); a phone loses signal while logging a reading (the typed value stays on screen, "Not sent yet. Try again", per 01b section 9; the existing form's behaviour was **not checked**); a person with no manager (HR approves; see edge E-6).

## 5. States and transitions

Three state diagrams. Each transition names who may do it and the server-side guard. Terminal states are marked.

### 5.1 A reading (row in `KPI Progress Log` or `Goal Progress Update`)

```mermaid
stateDiagram-v2
    [*] --> Pending : log_kpi_progress / submit_goal_update (the owner only; new row, Pending only)
    Pending --> Approved : approve_kpi_update / approve_goal_update (direct manager, or HR in scope; never the subject)
    Pending --> Rejected : same call, action Rejected
    Approved --> Rejected : same call (existing behaviour: a decision can be reversed by the same people)
    Rejected --> Approved : same call (existing)
    Approved --> [*]
    Rejected --> [*]
```

| State | Counts in score | Refused in this state (server guard) |
|---|---|---|
| Pending | No (R1). Hides the figure on Goals (R13) | Any request that sets it Approved other than the two approve calls: refused by the SEC-3 hook (slice 179). The subject approving it: `refuse_own_decision` (AC-9) |
| Approved | Yes | Editing `value`, `log_date`, approval fields, or deleting the row, by anyone: SEC-3 hook (slice 179) |
| Rejected | No. Treated as no reading; the measure says so (AC-25) | Same field edits |

Reversal (Approved to Rejected) is allowed because it is today's behaviour (`_move_live_number` handles both, `performance_api.py` line 628). Both decisions write `approved_by` and `approved_on`, so the Version row shows who and when (KPI has `track_changes`, proven in 01c).

### 5.2 The cycle's scoring mark (`alvoraa_scoring_model`)

```mermaid
stateDiagram-v2
    [*] --> ItemWeights : created while the site switch is off, or any cycle that existed before release (default)
    [*] --> ByKRA : created by hr_create_cycle / save_cycle_wizard while the site switch is on
    ItemWeights --> [*]
    ByKRA --> [*]
```

Both states are **terminal**. Nothing changes the mark after the cycle exists (AC-15). Refused: any save that changes it (Desk, REST, API), for every role including Administrator; any insert with "By KRA" that does not carry the server's creation flag (AC-17).

### 5.3 A person in the ready list (one row per person per cause, computed per request, not stored)

```mermaid
stateDiagram-v2
    [*] --> Ready : no cause found
    [*] --> FixFirst : empty area / template not 100 / goal under an area not on the role / no role template
    [*] --> YourDecision : waiting readings / role change
    FixFirst --> Ready : HR fixes the data and presses Check again
    YourDecision --> Ready : HR fixes it, or the readings are approved
    YourDecision --> Generated : HR presses Generate anyway (in scope, not own review, not in the person's line)
    Ready --> Generated : HR presses Generate (in scope)
    Generated --> [*]
```

| State | Actor | Guard | Refused |
|---|---|---|---|
| FixFirst | HR in scope | server recomputes the causes on every call | Generate and Generate anyway for this person (AC-66) |
| YourDecision | HR in scope, not in the line, not own review | server re-checks the cause; trusts no browser flag (SEC-8) | Generate anyway by HR in the line or on own review (AC-71) |
| Generated | - | Appraisal exists (`_existing_appraisal`) | A second review for the same person and cycle: not created ("already existed") |

`Generated` is terminal for this list. Whether a generated review can be undone by HR: **not changed by this slice** (not checked).

### 5.4 What a card shows (display state, not stored)

| Display state | Condition | Words |
|---|---|---|
| Quiet line | area has no objective | "Customer care is 60% of your role. No objectives yet." + button **Add an objective** |
| No readings yet | nothing approved, nothing waiting | chip "No readings yet", "0 of 2 measures updated" |
| Waiting | any Pending below | chip "Waiting for Rohit", "0 of 2 measures updated", **no percentage** |
| Figure | at least one approved, nothing waiting | "40% From your measures · 1 of 2 measures updated" |
| Counts nowhere | no KRA, or KRA not on the role | chip + "**Counts nowhere in your review.**" then the cause |

## 6. Data model

**Two new fields. No new DocType.** (PRIV-4, brief section 7.)

| DocType | Fieldname | Label | Type | Mandatory | Default | Options / depends_on | Why an existing field cannot carry it |
|---|---|---|---|---|---|---|---|
| Appraisal Cycle (hrms, Custom Field via `create_custom_fields`, after migrate) | `alvoraa_scoring_model` | Scored by | Select | No | `Item weights` | `Item weights` / `By KRA`; read-only in Desk (the read-only flag protects nothing on save; the guard in 5.2 does) | `kra_evaluation_method` means Automated vs Manual and is Manual on old cycles too (`hr_create_cycle`, line ~1701). It cannot tell old from new. |
| Alvoraa Review Item (own app JSON) | `kra` | Key Result Area | Link to KRA | No | none | read-only; set only by `_goal_copy` for Objective rows | The copy has no area field (proven). The live goal's `kra` can change; the copy must keep the area it had when taken (R10 pairs it with the frozen weights). |

Description lines only (no schema): `weightage` on Individual Goal and KPI, and `manager_rating` on KPI: "Used only by cycles scored by item weights. Cycles scored by KRA ignore this." (H4). These are in the app's own DocType JSON, so it is a JSON edit, not a Custom Field. Desk was not opened (`01a` G14: read in JSON).

**Site switch (new, not a field).** Key `kra_scoring_new_cycles` in `site_config.json`, read by one helper. Unset or anything but `1` means off. Nobody in the app can change it (not in `ALLOWED_ORG_SETTINGS`, so `hr_api.set_org_setting` refuses it, line 3661). Surbhi flips it per site. This is how OPS-23 ("no new-model cycle until Surbhi says") and a dev rehearsal both work without a release. **Recommendation, Q-D.** Rejected cheaper rung: no switch means a code release is the only way to turn the model on.

Existing fields reused, unchanged: `Individual Goal.kra`, `goal_type`, `parent_goal`, `appraisal_cycle`, `progress_pct`, `trajectory`; `KPI.individual_goal`, `employee`, `direction`, `target_value`, `category` (default "Financial" stays; no screen of this slice shows it; which other screens print it: **not checked**), `status`; `Appraisal Goal` rows; `Alvoraa Review Item.parent_item`, `attainment_pct`, `source_cancelled`. `Individual Goal.weightage` and `KPI.weightage` stay, are **not deleted and not read** in a by-KRA cycle. `KPI._validate_weightage_budget` (`kpi.py` line 186) stays a no-op while weightage is 0.

No new store of personal data: no cache, no snapshot table, nothing outside the review records (PRIV-4). The "Generate anyway" record is a standard `Comment` on the Appraisal (SEC-8).

## 7. Permission and visibility matrix

Row rules are the existing ones unless a cell says **NEW**. Source for existing rules: `permissions.py` (lines 122-172), `goals_api._require_can_edit` (664), `approve_kpi_update` (565). Role counts on a real tenant: not checked.

| Action | Employee (self) | Line manager (direct report's manager) | Skip-level manager | HR Manager / HR User in scope | HR out of scope | System Manager without HR role | System Manager + HR role | CXO page |
|---|---|---|---|---|---|---|---|---|
| Log a reading on own measure | Yes | - | - | Yes for others in scope (goals only, `submit_goal_update` line 1160) | No | No | scope = own Company permissions | - |
| Approve or reject a reading | **Never own** | **Yes** (direct manager only, Active) | **No** (approval is `reports_to` only, line 577) | Yes in scope, never own, **NEW: not if in the person's line, not a leaver** | No (refused, logged) | **NEW: no** | **NEW: only own Company permissions** | - |
| Write `approval_status`, `approved_by`, `approved_on`, `actual_value`, `attainment_pct`, `progress_pct`, `actual_progress`, an approved row's `value` or `log_date`, by any path except the server's own approve and recalculate code | **NEW: No** | **NEW: No** | **NEW: No** | **NEW: No** | No | **NEW: No** | **NEW: No** | - |
| Read the area guide (names, %, count) | Own (`get_my_kras` and `get_kra_guide`) | **NEW: Yes** for the Active line | **NEW: Yes** (Active at every level) | **NEW: Yes** in company and branch scope | No, logged `178-SEC-1` | No | scope = own Company permissions | **No** |
| Create a goal for someone | Self | Yes (`_require_manages`) | Yes | Yes (`_hr_may_act_for`) | No | per existing gate | per existing gate | - |
| Set a goal's KRA later (`update_goal`, **NEW argument**) | Only a goal she created, **and** only while no reading under it is approved | Only a goal he created, same | Only a goal he created | **Yes** in scope, even after approval (recorded in Version) | No | per existing gate | per existing gate | - |
| Cancel or delete a measure that has any reading | **NEW (proposal Q-A): No** | **NEW: Yes** | NEW: Yes if in line | **Yes** in scope | No | No | scope | - |
| Open the ready list; Generate | No | No | No | **Yes** in scope (**NEW scope on `hr_generate_appraisals`, also for old cycles, Q-3**) | No | No | scope = own Company permissions | No |
| Generate anyway | No | No | No | Yes in scope, **not own review, not in the person's line** | No | No | scope | No |
| See the review's goal score and the sum | **Only after she presses Open my goal score, and only once released** (existing release rule: Employee Final Review and later, `review_items.RATING_RELEASED`, line 827) | In the review he already opens (existing rule) | Existing review rules | By the existing stage rule | No | No | existing | **No** |
| See the overall goal score on Goals, Home, any leader page | **No** | **No** | **No** | **No** | No | No | No | **No** |
| Read or write Individual Goal and KPI in Desk and REST | Own | existing | existing | **NEW: only own companies (SEC-10)** | **NEW: No** | existing | **NEW: held to Company permissions** | - |
| Change the cycle's scoring mark | No | No | No | No (any role, once created) | No | No | No | - |

**Negative cases (who must not see what), the ones to test:**
1. Asha must not see her overall goal score on Goals or Home, in the page, the response or the page source (PRIV-1).
2. Asha must not see a colleague's areas, objective counts, readings, figures or score (SEC-1, AC-48).
3. A peer manager must not see Asha's areas, even though both are managers (AC-48).
4. HR in company B must not see, approve, generate or "generate anyway" for company A (AC-12, AC-69).
5. Rohit must not see his own KRAs under Asha's name (AC-44; today he does, KG1).
6. A leaver's login (HR or manager) must read and do nothing (AC-10).
7. No log line, Error Log row, bell, email, export or chart carries a score or reading value (AC-94).
8. A System Manager with no HR role is not HR for any new call.
9. Asha must not see the progress of Rohit's objective that hers is linked to; only its name and wording as today (AC-96).
10. The ready list must not carry any figure, score or rating key (AC-69).

## 8. Epic and user stories

**Epic: for a cycle HR creates after release, the goal score in a review is a written sum of approved readings, built from the KRA % on the role.** (Brief section 7, one outcome.) Plus one live-defect fix that stands alone (US-1).

INVEST checked on each. Points: 1, 2, 3, 5, 8. No 8s. **US-2 and US-3** (SEC-4, SEC-10) are independent of the model and can ship ahead of the rest if Surbhi wants. **SEC-3 is slice 179 and ships before all of 178.** **Release 1** is dark behind the site switch.

| US | As a... | I want... | So that... | Pts | Screens / items | ACs |
|---|---|---|---|---|---|---|
| **US-1** | *Retired from 178.* | Moved to slice 179 (ALV-692, SEC-3). Number kept so the other story numbers do not shift. | | 0 | | none |
| **US-2** | HR Manager / Line manager | approvals to be decided only by the current Active manager or HR in scope, never the subject, never a leaver | an approval means a real person in the right place said yes | 3 | SEC-4 | AC-9 to AC-11 |
| **US-3** | HR Manager (**must-not**: HR in another company) | Desk and REST reads of goals and KPIs to follow my company | I cannot read or change another company's score inputs | 3 | SEC-10 | AC-12, AC-13 |
| **US-4** | HR Manager | the cycle to remember which maths it uses, and cycles from before release to keep the old maths for ever | no score moves partway through | 3 | PT-25, OPS-15, 23 | AC-14 to AC-19 |
| **US-5** | Employee | my objective, area and goal score to be worked out only from approved readings, by the plain averages | I can trust and check the number | 5 | PT-3 to PT-6, R1 to R14, OPS-16 | AC-20 to AC-33 |
| **US-6** | Employee, Line manager | to add objectives and measures with nothing to type that is a weight, and a typed % refused where measures exist | setting goals is simple and nobody can type a score | 5 | PT-7 to PT-9 | AC-34 to AC-40 |
| **US-7** | Employee, Line manager | to see each area's "counts for N%" and objective count when I write a goal, for me or for my report, and a quiet line for an empty area | I know where effort counts | 5 | PT-1, 2, 11 to 14, OPS-19, 20 | AC-41 to AC-51 |
| **US-8** | Line manager, HR Manager (Decision E) | to set a goal's area later | the "choose the area later" promise is true | 2 | PT-13, 14; 01b decision E | AC-52 to AC-56 |
| **US-9** | HR Manager, Line manager | the definition that decides a score to freeze once a reading is approved; a measure with readings not to be deleted or cancelled by the person it helps | no one can move a score without an approval | 3 | SEC-5 (+ proposal Q-A) | AC-57 to AC-59 |
| **US-10** | Line manager | to see "0% to 40%" before I approve, and why | I know what my tap changes | 3 | PT-15 to PT-17, SEC-9 | AC-60 to AC-65 |
| **US-11** | HR Manager | one ready list before I generate, in two groups, with a link on every row | I fix the few and generate the many | 5 | PT-23, OPS-17, OPS-12, SEC-7 | AC-66 to AC-69, AC-74, AC-75 |
| **US-12** | HR Manager | Generate and Generate anyway to work only in my scope and to leave a record | an override can be explained a year later | 5 | PT-24, SEC-8, OPS-18 | AC-70 to AC-73 |
| **US-13** | Employee, Line manager | the review to show a written sum; the employee opens it on purpose; the manager types no per-measure rating | I can check my score in ten seconds | 5 | PT-18 to PT-21, PRIV-1, PRIV-3 | AC-76 to AC-85 |
| **US-14** | Employee | the check-in "% done" and the measure % to be labelled apart and never feed the score | they do not look like a bug | 1 | PT-22, X-1 | AC-86, AC-87 |
| **US-15** | HR Manager | side effects not to surprise me: the dotted-line request, the cycle board, the Desk wording, the cycle label | no false alarms | 3 | H3, H4, X-7, X-8, W1 | AC-88 to AC-91 |
| **US-16** | Employee, colleague, CXO (**must-not**) | no overall score on Goals or any leader page, and nothing leaked to logs | my score stays mine | 2 | D1, C2, PRIV-1, PRIV-2, PRIV-4 | AC-92 to AC-96 |
| **US-17** | Surbhi (release owner) | the measurements and release checks written down | I can switch it on with evidence | 2 | OPS-6, 13, 14, 21, 22, 24, 25 | AC-97 to AC-100 |

Total 57 points (US-1 is 0 here; it was 5). Recommended order: slice 179 first, then US-2, US-3 (may ship early); then US-4, US-5, US-9, US-6, US-7, US-8, US-10, US-12 and US-11, US-13, then US-14 to US-17. Cheapest cuts if the build runs long (brief): "Add a measure" inside the objective (E4); US-14.

### YouTrack-ready table (not imported; Surbhi's call)

| Summary | Persona | Pts | Linked ACs | Requirements |
|---|---|---|---|---|
| Approvers: Active manager or HR in scope, never the subject | HR / Manager | 3 | AC-9 to AC-11 | SEC-4 |
| HR Desk and REST read of goals and KPIs by company | HR | 3 | AC-12, AC-13 | SEC-10 |
| Cycle scoring mark, site switch, old cycles unchanged | HR | 3 | AC-14 to AC-19 | OPS-1, 15, 16, 23 |
| Scoring function and recalculation (R1 to R14) | Employee | 5 | AC-20 to AC-33 | PRIV-3, OPS-16 |
| Goal and measure forms with no weight; typed % refused | Employee / Manager | 5 | AC-34 to AC-40 | SEC-6 |
| Area guide for self and report, quiet line | Employee / Manager | 5 | AC-41 to AC-51 | SEC-1, SEC-2, OPS-8, 19, 20 |
| Set a goal's area later (`update_goal` kra) | Manager / HR | 2 | AC-52 to AC-56 | SEC-5, decision E |
| Definition lock after approval; measure delete and cancel guard | HR / Manager | 3 | AC-57 to AC-59 | SEC-5 |
| Approval card before and after | Manager | 3 | AC-60 to AC-65 | SEC-9 |
| HR ready list | HR | 5 | AC-66 to AC-69, AC-74, AC-75 | SEC-7, OPS-11, 12, 17 |
| Generate by KRA and Generate anyway | HR | 5 | AC-70 to AC-73 | SEC-8, OPS-18 |
| Review: written sum, shut by default, no per-measure rating | Employee / Manager | 5 | AC-76 to AC-85 | PRIV-1, PRIV-3 |
| Check-in labels, never a score input | Employee | 1 | AC-86, AC-87 | D2, X-1 |
| Side effects: dotted line, cycle board, Desk lines, labels | HR | 3 | AC-88 to AC-91 | W1, H3, H4 |
| Privacy negatives and logs | All | 2 | AC-92 to AC-96 | PRIV-1, PRIV-2, PRIV-4 |
| Measurements and release checks | Surbhi | 2 | AC-97 to AC-100 | OPS-6, 13, 14, 21, 22, 24, 25 |

## 9. Acceptance criteria

**Conventions.** Asha, Rohit, Meena are the made-up people from section 4, on the local bench, in a cycle created after release with the switch on (except where a Given says otherwise). **ESS** = employee portal. "Navigation" is the click path; labels marked [P] were read in `portal.js` on `origin/dev`: "Create New Goal" (line 21389), "Log progress" (lines 24530, 24546), "Approvals" (line 8128, "Open Approvals"). Everything else uses the words of `01b` section 7 and **must be confirmed by the engineer against the build** [not checked in running portal]. Every refusal test reads the line in `security.log`, not a mock (01c, ALV-391 lesson). Every security test is **break-tested**: commit, remove the guard, watch exactly that test fail for the right reason, restore.

### Group A: retired. Closing the live P0 is slice 179

AC-1 to AC-8 are **not in this slice.** They moved to `179-kpi-self-approval-block`, which owns the SEC-3 refusal, its break-test and the list of every writer of approved rows. The numbers AC-1 to AC-8 are not reused. 178 only **depends** on 179 (section 2a). The rows of 178 that rely on it are AC-19, AC-32 and AC-61: they assume the server's own write path still works once 179 is in.

### Group B: who may approve (US-2)

| AC | Given / When / Then |
|---|---|
| AC-9 | **Given** Rohit holds KPIs of his own and also has the HR Manager and System Manager roles **When** he calls `approve_kpi_update` or `approve_goal_update` on his own reading **Then** refused (`refuse_own_decision`), logged, row Pending. |
| AC-10 | **When** an approver whose Employee record is Suspended or Inactive, or an HR user whose Employee record is Left (login still on, a Company permission present) calls either approve **Then** refused and logged. (Today `my_emp` has no status filter: `performance_api.py` line 577 area, `goals_api.py` line 1240 area.) |
| AC-11 | **When** a System Manager with an HR role and only a Company B permission approves for a Company A person **Then** refused. HR Manager in the right company: approved. Direct manager: approved. Break-test the leaver case. |

### Group C: HR read by company (US-3)

| AC | Given / When / Then |
|---|---|
| AC-12 | **Given** HR in Company A **When** she lists `/api/resource/KPI` and `/api/resource/Individual Goal` **Then** only Company A people's rows come back. |
| AC-13 | **When** she opens a Company B goal by name **Then** 403. System Manager + HR with Company B only: Company B rows only. (01c SEC-10: accept in writing or fix before main; **I specify the fix**.) |

### Group D: the cycle mark (US-4)

| AC | Given / When / Then |
|---|---|
| AC-14 | **Given** a copy of the demo with its 2 cycles, 363 draft appraisals, 19 KPIs, 19 goals **When** the field is added by migrate **Then** a snapshot of every cycle, every submitted appraisal, every review copy, every KPI and goal (all fields) before and after is **identical** except the new column, which reads `Item weights` on every cycle. Fails on any other difference. Break the default on purpose, watch it fail, restore. |
| AC-15 | **When** any save changes `alvoraa_scoring_model` on an existing cycle, by any role or path **Then** refused. |
| AC-16 | **Given** the site switch is off or unset **When** Meena creates a cycle by `hr_create_cycle`, by `save_cycle_wizard` (new branch) or by `hr_start_appraisal_process` **Then** the cycle reads `Item weights`. **Given** it is `1` **Then** all three read `By KRA`. One helper decides; there is no second copy of the rule. |
| AC-17 | **When** a cycle is inserted through Desk or REST with `By KRA` and no server creation flag **Then** refused. |
| AC-18 | **After deploy** the count of cycles marked `By KRA` is 0 on dev and on every production site until Surbhi flips the switch. |
| AC-19 | **Given** an Individual Goal with `docstatus` 1, status Active, in a by-KRA cycle, with one approved measure, **When** `recalculate_all_progress` and `recalculate_progress` run **Then** its `progress_pct` and status are unchanged. **And** a second goal with no measures is still updated (proves the skip, not a dead job). **And** an old-cycle goal is still updated as before. |

### Group E: the scoring (US-5). Test data: the worked example

| AC | Given / When / Then |
|---|---|
| AC-20 | **Given** "New accounts signed" target 10, "Demos done" target 40, Higher is Better; approved readings 8 and 30 **Then** the measures read 80% and 75% and "Win 10 new accounts" reads **77.5%**. With only the 8 approved: **40%** and "1 of 2 measures updated". |
| AC-21 | **Given** "Repeat-order complaints" target 10, Lower is Better, approved 2 **Then** the measure reads **500%** and "Grow repeat orders" reads **100%**. |
| AC-22 | **When** "Demos done" is cancelled **Then** "Win 10 new accounts" reads **80%**. |
| AC-23 | **Given** a Pending reading exists on any measure under an objective **Then** at every level above it (card, area header) the figure is hidden and replaced by "Waiting for Rohit"; the response carries `state = waiting` and no `pct` key. With no manager on the record: "Waiting for approval". |
| AC-24 | **Given** nothing approved and nothing waiting **Then** the card reads "No readings yet" and "0 of 2 measures updated". |
| AC-25 | **Given** Rohit rejects the 8 **Then** that measure counts 0, is not "waiting", and the measure line reads "Rohit did not approve the last reading, so it does not count. Log a new one." |
| AC-26 | **Given** the example **Then** Sales = **88.75%** (average of 77.5 and 100) and Customer care = **70%**, on the Goals page. |
| AC-27 | **Given** "Learn Excel pivot tables" has no KRA **Then** its card reads "Counts nowhere in your review. No Key Result Area is chosen." and the area figures do not change. |
| AC-28 | **Given** a Business objective under "Retail Ops", not on the Sales Executive template **Then** its card reads "**Counts nowhere in your review.** Retail Ops is not an area on your Sales Executive role. HR will see this before reviews are made." and the area figures do not change. |
| AC-29 | **Given** a Development goal under Sales **Then** it is not in Sales' average. |
| AC-30 | **Given** an objective at 60% from approved evidence **When** it gets a measure with an approved reading **Then** its % comes from the measure, the evidence is still listed, and approving more evidence does not change the % (R6). |
| AC-31 | **Given** a measured objective with `actual_progress` 0 and `progress_pct` 77.5 **Then** its `trajectory` is not "Off Track" because of that 0. [oracle: field value] |
| AC-32 | **When** a reading is approved or rejected, or a measure is added or cancelled **Then** one history line "Recalculated from 2 measures." exists on the goal, the stored `progress_pct` equals the figure, and nothing else (no nightly job) changed it. |
| AC-33 | **Then** every percentage on Goals and in the review prints with up to 2 decimals and no trailing zeros (88.75, 70, 77.5, 40). `Math.round` in `tvGoalRow` is gone. |

### Group F: forms (US-6)

| AC | Given / When / Then |
|---|---|
| AC-34 | **When** Asha opens ESS, bottom bar **Goals** > **Create New Goal** [P], and later **+ Add a measure** inside an objective **Then** neither dialog has a weight box. |
| AC-35 | **When** a direct call or a Desk save sends a non-zero `weightage` on a new KPI or goal in a by-KRA cycle **Then** it is refused with "Weights are not used in this cycle. The Key Result Area % on the role is the only weight." (Old cycles unchanged.) |
| AC-36 | **When** Asha taps **+ Add a measure** on "Win 10 new accounts" **Then** the title is "Add a measure", the first line reads "For Win 10 new accounts · Sales. The person and cycle are already filled in.", and only three questions show: **What do you count?**, **Target** with **Unit**, **Better when**. The saved KPI has `individual_goal` = that objective, `employee` = Asha, `appraisal_cycle` = the objective's cycle (or her company's current cycle if the objective has none; if neither exists the existing message applies). |
| AC-37 | **When** she saves with no name **Then** "Say what you count." With target 0 or blank **Then** "Give a target above 0." (the server also refuses a zero target, `_validate_target`, `kpi.py` line 80). |
| AC-38 | **Given** an objective with a measure, in a by-KRA cycle **When** anyone (owner, manager, HR) calls `set_goal_progress` or `submit_goal_update` on it **Then** refused with "This objective's progress comes from its measures. To change it, approve or reject a reading." **And** the drawer shows that sentence and no typed-progress box. |
| AC-39 | **Given** an objective with **no** measure **Then** evidence and typed % work as today. |
| AC-40 | **When** Asha opens a measured objective **Then** one line under the measures reads "Progress comes from your measures. To change it, log a reading." |

### Group G: the area guide (US-7)

| AC | Given / When / Then |
|---|---|
| AC-41 | **Given** Asha has no objectives **When** she opens **Goals > Create New Goal** [P] **Then** the Key Result Area section lists "Sales · counts for 40% · No objectives yet" and "Customer care · counts for 60% · No objectives yet", then "No area · Counts nowhere in the review". After two Sales objectives: "Sales · counts for 40% · 2 objectives so far". The count excludes cancelled goals (SEC-2 test: 2 live + 1 cancelled = 2). |
| AC-42 | Nothing is pre-picked (design change from today's "- None -"). The list is a radio group with a legend; rows are 44 px. |
| AC-43 | **When** she saves with nothing chosen **Then** "Pick the area it belongs to, or choose No area." and no goal is created. |
| AC-44 | **Given** Rohit opens **Create New Goal** and sets **Goal for** = Asha **Then** the list reloads and its heading reads "Asha Verma's areas (Sales Executive)", the choice is cleared, and **Rohit's own areas never appear under her name**. Changing back to himself reloads again. |
| AC-45 | **Given** he picks Asha then Divya quickly and Asha's answer arrives last **Then** the list shows Divya's areas (the last pick wins; OPS-19). Reverse the delivery order: same. One call per settled choice, no flood. |
| AC-46 | **Given** the call fails **Then** two grey rows and "Loading your areas..." first; on failure "Could not load your areas. You can still save the goal and choose the area later." + **Try again**. Saving is never blocked. |
| AC-47 | **Given** the guide is refused (a caller the guide refuses but `create_goal` allows, for example a System Manager with no HR role, see 01c section 5) **Then** a lock icon and "Asha Verma's Key Result Areas are not shown to you here. Save the goal now. **The person who created it, or HR, can choose its area.** Until then it counts nowhere." **[WORDING CHANGE from 01b: "Asha or HR".** The default of Q-E is creator and HR. Surbhi to confirm.] |
| AC-48 | **Guide matrix, over HTTP, one site, one test per actor** (01c SEC-1): self yes; direct manager yes; skip-level yes; peer manager refused; colleague refused; HR same company and branch yes; HR other company refused; HR with a Branch permission, other branch refused; System Manager + HR User with Company B asking about Company A refused; System Manager with no HR role and not in the line refused; HR leaver with login on and a Company permission refused; Suspended manager refused; leaver subject refused **with the same words as "not allowed"**; Guest refused. Every refusal writes one `178-SEC-1` line. The ALV-580 tests stay green, unchanged. Break-test: delete the `_leavers` check, the HR-leaver case fails. |
| AC-49 | **Then** the answer's keys equal exactly `{designation, kras}` and each row's keys equal exactly `{kra, title, weightage, objectives}`. No goal names, progress, score, description or template name (SEC-2; `kra` is the id `create_goal` needs, same as `get_my_kras` returns today). |
| AC-50 | **Given** Customer care has no objective **Then** Asha's Goals page shows "Customer care is 60% of your role. No objectives yet." + **Add an objective**, plain, dashed, no colour; Rohit sees the same line on Asha's goals; it disappears once the area has an objective; nothing is refused because of it. |
| AC-51 | **Given** the person's current cycle is `Item weights` (or no cycle) **Then** Create New Goal shows today's "Title (40%)" list and no counts, and the guide call is not made. |

### Group H: set the area later (US-8, decision E)

| AC | Given / When / Then |
|---|---|
| AC-52 | **Given** Rohit created a goal for Asha with no area **When** he calls `update_goal` with `kra` = Sales **Then** the goal's `kra` is Sales. |
| AC-53 | HR in scope can do the same; HR out of scope is refused (`_require_can_edit`, `goals_api.py` line 664). |
| AC-54 | **Given** Rohit made the goal **When** Asha calls `update_goal` with `kra` **Then** refused ("Only whoever created this goal — or HR — can change it." exact existing text, line 683). This is the Q-E default; if Surbhi says yes, see Q-E. |
| AC-55 | **Given** one reading under the goal is approved **When** the creator changes `kra` **Then** refused (SEC-5). |
| AC-56 | **Given** the same **When** HR in scope changes `kra` **Then** allowed, and a Version row shows who, when, old and new. `kra` is also in `LOCKED_FIELDS` so an open review holds it. The new `kra` argument is validated: a KRA that exists; an id outside the role is allowed (it simply counts nowhere, AC-28). |

### Group I: the definition lock (US-9)

| AC | Given / When / Then |
|---|---|
| AC-57 | **Given** one approved reading under a measure **When** Asha lowers its `target_value`, or moves its objective's `kra`, in the portal or over REST **Then** refused. Fields: Individual Goal `kra`, `appraisal_cycle`, `employee`; KPI `individual_goal`, `target_value`, `direction`, `progress_mode`, `baseline_value`, `employee`, `appraisal_cycle` (01c SEC-5). |
| AC-58 | **Given** no approved reading **Then** the same changes are allowed. HR in scope may change them after approval, and the Version row records it. HR out of scope: refused. |
| AC-59 | **[Proposal Q-A, BA addition]** **Given** a measure with any reading (any status) **When** its employee calls `delete_kpi`, or sets `status` = Cancelled in Desk or REST **Then** refused with "This measure has readings. Ask your manager or HR to cancel it." **And** the manager (in line) or HR in scope can. `hr_cancel_kpi` (line 2637) gains the missing scope check. If Surbhi declines Q-A, this AC is not built and the lever is accepted in writing. |

### Group J: the approval card (US-10)

| AC | Given / When / Then |
|---|---|
| AC-60 | **Given** Asha logged 8 and "Demos done" has no approved reading **When** Rohit opens ESS > **Approvals** [P] **Then** Asha's row shows "New accounts signed · 8 accounts · 12 Dec" and, in bold, "**Win 10 new accounts: 0% to 40%**", and a **Why?** link that opens "New accounts signed 8 of 10 = 80%. Demos done has no approved reading, so it counts 0%. (80 + 0) / 2 = 40." |
| AC-61 | **When** he approves **Then** the objective's stored % equals the row's `after_pct` (40). Oracle: field value. |
| AC-62 | **Then** the row exists only for people Rohit may approve for; for someone outside his line the row is absent from the answer. The row carries only that objective's `before_pct` and `after_pct`, never the area figure or the goal score. |
| AC-63 | **Then** **Reject** and **Approve** sit right-aligned on the same line as the facts; the decision is made on the row (no pop-up). Toasts: "Approved. It now counts. Asha sees the new figure." and "Rejected. It does not count. Asha sees that." |
| AC-64 | **Then** above the list: "Asha sees "Waiting for Rohit" until you answer. HR sees waiting readings before reviews are made." |
| AC-65 | **Given** nothing pending **Then** "Nothing is waiting for you" and "When someone logs a reading on a measure, it shows here with what your answer will change." |

### Group K: the ready list and generating (US-11, US-12)

Navigation (HR): ESS > the HR performance page > cycle picker (`pf-hr-cycle`, `portal.js` line 25094) > generate area. The exact menu label and button text are **[UNVERIFIED, engineer to confirm]**; `pfGenerateAppraisals` is at line 25884.

| AC | Given / When / Then |
|---|---|
| AC-66 | **Given** a by-KRA cycle with: Vikas Rao (no Sales objective); the Sales Executive template totalling 90; Imran Khan (goal "Run the Diwali window display" under Retail Ops, not on his role, no designation change); Sunita Das (designation changed inside the cycle, 2 objectives under areas the new role lacks); Rohit with 5 readings waiting from 3 people; a person with no role template **Then** the tiles read the counts ("214 people in this cycle", "208 ready", "6 need you first"), **Fix first** lists Vikas ("Sales, 40% of the role, has no objectives." + **Open Vikas's goals**), the template ("Sales Executive template totals 90%, not 100%. 12 people on it are not generated." + **Open the template in Desk**), Imran (the goal named, "It would count nowhere." + **Open the goal**), and the no-template person ("{name} has no role template, so there are no areas to score." + **Open the template list** [Q-C]); **Your decision** lists Sunita ("moved from Sales Executive to Store Manager on 1 Nov. 2 objectives are under areas the new role does not have." + **Open Sunita's goals** + **Generate with the Store Manager role**) and **one row per manager** for waiting readings ("Rohit Mehra has 5 readings waiting, from 3 people: Asha Verma, Divya Rao, Sam Thomas." up to 3 names then "and 37 more", + **Open Approvals** + **Generate for these 3 anyway**). |
| AC-67 | **Then** **Generate 208 reviews** creates the 208 and not the 6. The message reads "208 reviews created. The people below are not in yet. Fix them, then press Check again." and the button becomes **Check again**. Asha (ready) is generated. |
| AC-68 | **Query count:** the ready list for 20 people and for 200 people runs the **same number of queries, 10 or fewer** (OPS-17); the generate loop's added lookups (templates, objective counts per KRA) are read once before the loop (OPS-18). Nothing calls `template_for_employee` per person, except for the person whose Designation has no template (the fallback in `role.py` line 65), counted separately. Fails if any read sits inside a per-person loop. |
| AC-69 | **Scope.** **Given** two companies and two branches **Then** HR Delhi sees and generates Delhi people only; the tile counts count only them; an HR leaver is refused; a System Manager + HR with Company B only sees B only; a System Manager with no HR role sees nothing. Search the whole answer for any key ending `_pct`, `score` or `rating`: none (SEC-7). (`hr_generate_appraisals` has no company scope today: line 2795, proven.) |
| AC-70 | **Generate anyway, waiting readings.** **When** Meena opens the row's confirm line **Then** it reads, in bold, "Their 5 waiting readings count 0% in the review until Rohit approves them." then "This cannot be changed here afterwards." **Cancel** / **Generate anyway**. Confirm creates the reviews, and **one Comment** on each Appraisal holds who, when, the cause, and how many readings were left waiting. No figure, no reading value in it. A normal generate writes no Comment. Role change cost: "The 2 objectives will count nowhere in her review." |
| AC-71 | **Then** the server re-checks the cause on the call and does not trust a flag from the browser. Refused: HR in the person's line (`refuse_hr_step_in_line`), HR on her own review (`refuse_own_rating`), another company, a leaver. |
| AC-72 | **Then** each generated Appraisal has `rate_goals_manually` = 1 and **one `goals` row per template KRA**: `kra` = KRA id, `per_weightage` = the template % that day (40 and 60), `score` = KRA % / 100 x 5. `total_score` = 3.875. Edit the template afterwards: the Appraisal's rows are unchanged. |
| AC-73 | **Given** an `Item weights` cycle **Then** the picker label reads "Scored by item weights", the page says "This cycle keeps the rules it started with. Generating works as it did before this release. Nothing here has changed.", and generation, its message and its skipped list are the old ones, **except** that SEC-7 scope applies (Q-3, default yes). |
| AC-74 | **Then** loading shows three grey rows "Checking who is ready..."; failure shows "**Could not check this cycle.** Nothing was created." + **Try again**. |
| AC-75 | **Then** each group shows at most 50 rows with "N more" and a link (OPS-12); the two tile counts are for everyone. |

### Group L: the review (US-13)

Navigation (employee): ESS > the review screen (path [UNVERIFIED]; `portal.js` has `prRender*` functions at about lines 26955-27004).

| AC | Given / When / Then |
|---|---|
| AC-76 | **Given** Asha's review is released (stage Employee Final Review or later) **When** she opens it **Then** she sees "Your goal score" + "It is made from the readings Rohit approved, area by area. Open it when you want to see it." + **Open my goal score**, and **no number**: search the response and the page source for the score key and the "adds" keys: none until she presses it. |
| AC-77 | **When** she presses **Open my goal score** **Then** a separate call returns, and the screen shows **77.5%** "= 3.88 of 5", the table (Sales, counts for 40%, 88.75%, 35.5; Customer care, counts for 60%, 70%, 42; total 77.5%), and the sentence "40% x 88.75 + 60% x 70 = 35.5 + 42 = **77.5%**. 77.5% of 5 is **3.88**." **Hide** shuts it. |
| AC-78 | **Given** the review is not yet released **When** she presses the button **Then** "Your goal score is not released yet. It will show here when your manager's review reaches you." and no number (Q-5 default: keep the release rule). |
| AC-79 | **Then** the sum equals the stored `total_score` (3.875 for 77.5%); it is built by the server from the same function as R8; the browser does not recompute. Per area a native fold: "Every objective in an area counts the same. 2 objectives: (77.5 + 100) / 2 = 88.75." Over-target measure: "65 of 50 = 100% (counted as 100%)". No reading: "no approved reading, counts 0%". |
| AC-80 | **Given** a by-KRA review **When** Rohit opens it **Then** there is no rating box per measure, and a direct call setting `manager_rating` on a KPI or Objective row is refused by the server. His overall feedback score works as today. The review shows "You no longer type a rating on each measure. Your judgement is in the readings you approve and in your feedback score, below." |
| AC-81 | **When** the manager submits **Then** the old "Rate every KPI before submitting" check is not applied in a by-KRA cycle (`submit_appraisal`, line 1567), and `suggest_ratings` (line 1147) returns nothing for it. |
| AC-82 | **Then** a check-in with 100% "% done" changes no stored or shown score; no scoring code reads a Goal Check-in field (extends `test_ac85_no_score_code_reads_the_check_in_table`, `test_goal_checkins.py` line 869). |
| AC-83 | **Then** a Pending reading changes no score until approved. |
| AC-84 | **Given** an `Item weights` cycle's review **Then** it shows the label "Scored by item weights" and "This cycle started before KRA scoring, so it keeps the item weights it started with. Nothing here has changed.", the old table, no sum, **not shut**. |
| AC-85 | **[Replaces story AC-19; Q-B]** **Given** a review whose stage is **before** its freeze point (default "HR sent", `review_items.is_past_freeze_point`, line 187) **When** another reading is approved **Then** the copies follow it (R3, `refresh_copies_of`, line 1914). **Given** a review **past** the freeze point **Then** nothing in it moves. The "Generate anyway" cost sentence (AC-70) is true on exactly this rule. |

### Group M: check-ins (US-14)

| AC | Given / When / Then |
|---|---|
| AC-86 | **When** Asha opens a goal's check-in history **Then** two cells sit side by side: "**Your own estimate** · latest, 8 Dec: 80%" ("A note from you. It does not change your score.") and "**From your measures** · today: Waiting for Rohit" or the number ("Only readings Rohit approved. This is what your score uses."), then "They can differ, for example when a measure has no approved reading yet. Neither one is wrong." Each history line reads "Your own estimate 80%". Side by side **only here**. The check-in form's "% done" is renamed **Your own estimate** and stays required. The measure figure is today's figure, not a stored one (`Goal Check-in` has `completion_pct` only; no measure % is stored, field list read from `goal_check_in.json`). |
| AC-87 | Covered with AC-82. |

### Group N: side effects (US-15)

| AC | Given / When / Then |
|---|---|
| AC-88 | **Given** the org-structure feature is on and Asha has a dotted-line manager **When** a by-KRA review is generated (non-zero `total_score`) **Then** no Employee Performance Feedback request is created. It is created when the manager submits the review (`manager_submitted_on` set). Old cycles unchanged. |
| AC-89 | **Given** a by-KRA cycle **When** HR opens the cycle board **Then** `weightage_ok` is true for everyone whose frozen KRA rows total 100, `total_weightage` reads from those rows, and the "rated" count is not shown. (Today the board reads copies' `weightage`, which are 0.) The cheapest cut if Surbhi declines: leave and document. |
| AC-90 | **Then** the Desk description under `weightage` (Individual Goal, KPI) and `manager_rating` (KPI) reads "Used only by cycles scored by item weights. Cycles scored by KRA ignore this." |
| AC-91 | **Then** each cycle option in the picker ends with "Scored by KRA" or "Scored by item weights". |

### Group O: must-not and privacy (US-16)

| AC | Given / When / Then |
|---|---|
| AC-92 | **Then** no Goals, Home or leader-page answer (`get_my_goals`, the new figures call, the CXO and org endpoints) carries the overall goal score or the written sum. Search each answer for the score key: none. The Goals top card reads "Your goal score is in your review." / "This page shows where each objective stands." with **Open my review** and **+ New objective**. |
| AC-93 | **Then** colleague, peer and other-company HR can read no area, count, figure or score of Asha (AC-48, AC-12 are the oracles). |
| AC-94 | **Given** known figures (77.5, 88.75) **When** generate, approve, reject and the ready list run **Then** neither `security.log` nor the Error Log contains either number. The diff adds no `Notification Log`, `log_error` with values, `Report`, `Dashboard Chart` or print format (or each is shown to carry no figure). New `frappe.throw` texts name a cause, never a figure (a template total "totals 90%" is allowed). |
| AC-95 | **Then** the migration diff lists exactly two fields (the cycle mark and the review-copy `kra`), no new DocType JSON, no `frappe.cache` call (PRIV-4). |
| AC-96 | **Given** Asha's objective is linked to Rohit's "Region grows 20%" (his own KPI, 15 of 20) **Then** his objective reads **75%**, stays 75% when hers moves, hers (77.5%) is only in her review and his only in his, and Asha sees his objective's name and wording but not its progress. A KPI of Asha's hung under Rohit's objective is not in his average (R3). |

### Group P: measured and release checks (US-17)

| AC | Given / When / Then |
|---|---|
| AC-97 | **Given** a throwaway copy of the demo with one template made first (demo has 0 templates) **When** one generate of the 363 draft appraisals and the migrate are timed **Then** the figures, date and place are written in `04-test-report` and `07` §5. Over 120 s: it becomes a job on the `long` queue and Surbhi decides before it is built (OPS-6, 13, 21). |
| AC-98 | **Then** the Goals page on the Lighthouse 3G profile is timed before and after the build; the guide call is one read, about 5 to 7 queries for 3 and for 10 areas (OPS-13, OPS-20). |
| AC-99 | **Then** the portal HTML, `portal.js` and `/assets/` contain no score field; a shut review has no number in the page source; the response headers of one score call are read in the browser's network tab and written down (OPS-14, OPS-22). No cache. |
| AC-100 | **Then** after release the read-only checks of OPS-24 (cycles by mark, submitted appraisals against the pre-release snapshot, error logs, one image tag and live workers) are run with their output written down, and the rollback of OPS-25 is rehearsed on dev and timed (about 7 minutes today, lesson 22, not re-measured). |

## 10. Edge cases (the ones that can happen here)

| # | Case | Rule |
|---|---|---|
| E-1 | **Mid-cycle joiner.** Template and objectives exist for part of the window | Window is the cycle narrowed by each item's own period (R1). No proration code. |
| E-2 | **Leaver mid-cycle** | Measures stop updating (nobody to log). Her objectives stay counted in her own review; the review is HR's call. ERPNext stops a Left manager keeping Active reports (`employee.py` 274-292, 01c), so her reports then have a new manager. |
| E-3 | **Manager changes** | Approval follows `reports_to` today: the new manager approves from then on. Waiting readings move to the new manager's Approvals list and the "Waiting for ..." name changes. |
| E-4 | **Role change mid-cycle (Surbhi's decision)** | Template in force on generation day is used; HR gets "Your decision" with the cost. Detection of "role changed inside the cycle": **[UNVERIFIED]** I could not read ERPNext's `Employee Internal Work History` fields in this checkout (ERPNext is not in the repo). Engineer confirms the table and fields. If it cannot be done cheaply, fall back to: everyone with objectives under areas not on the role goes to "Your decision" with both buttons (Q-F). |
| E-5 | **Reading dated after the cycle end** | Live KPI total includes it; the review excludes it (R1). The Goals figure uses the window, so the two agree. |
| E-6 | **No manager on the record** | Nobody can approve except HR in scope. Chip reads "Waiting for approval". HR sees it in the waiting-readings row, grouped under "no manager". `_notify_manager_of_kpi_update` silently skips (`performance_api.py` line ~520). |
| E-7 | **Cancelled objective or measure; removed copy** | Left out of every average (R3, R7). The review excludes `removed` rows. |
| E-8 | **All of an objective's measures cancelled** | It has no measures; R5 applies (evidence or 0). |
| E-9 | **A KRA with objectives only Development** | Counts as no objective for R12(a). |
| E-10 | **Two approvals of one reading at once** | Frappe's "document has been modified" stops the second. Test with a double call. |
| E-11 | **Rejecting an Approved reading** | Allowed as today; the figure falls; the history line says so. |
| E-12 | **Re-hired employee, duplicate records** | One Appraisal per person per cycle (`_existing_appraisal`); a second Employee record is a second person. Not specially handled. |
| E-13 | **Cancelled or amended Appraisal** | Regenerating after cancel follows today's rule (a docstatus 2 appraisal does not block). Weights are frozen again from the template that day. |
| E-14 | **Bulk import of goals or KPIs** | Imports go through the slice 179 hook (not specified here). An import with `kra` outside the role counts nowhere. |
| E-15 | **A goal with no cycle yet** | Treated as in the current cycle (`in_cycle`, `goals_api.py` line 161). The generation ready list counts the goals `attach_ongoing_to_cycle` would attach, **read-only**, using the same overlap rule; the engineer factors that rule into a pure function instead of copying it. |
| E-16 | **KPI with no objective** | Counts nowhere in a by-KRA cycle. Not listed for HR (Q-G; proposal: accept, because "Add a measure" always links). |
| E-17 | **Two KRAs with the same title** | Impossible: `KRA.title` is unique (`kra.json`, `autoname: field:title`). |
| E-18 | **Time zones and DST** | `log_date` is a date, compared to server date (`_reading_date`, line 470 area). No time-of-day logic added. |
| E-19 | **Employee in two companies' HR scope** | Not applicable (one Employee, one company). |
| E-20 | **Half or hourly leave, holidays, negative balances, regional lists** | Not touched by this slice. |

## 11. Non-functional requirements (from `nfr-budget.md` and 07 §3; numbers marked estimate or measured)

| Item | Number for this slice | Label |
|---|---|---|
| Volume | 1,000 employees x about 8 items (NFR budget); 8 to 20 rows per person to recompute | NFR budget; estimate |
| Recalculation per approve | One person's measures, then that person's objectives under one KRA, then that person's KRAs: one grouped read, no per-row read | recommend (07 §1) |
| Goals page | Skeleton in 300 ms, finished in 2.5 s on 3G; **0 extra requests**: figures ride in the existing `get_my_goals` answer (OPS-10). `get_my_goals` already runs 3 to 4 queries per goal (lines 311-336, proven); the figures must be one grouped read, not added per goal | NFR budget; proven for today's loop |
| Area guide | One call per settled choice; about 5 to 7 queries for any number of areas | 07 §2 estimate |
| Ready list | About 8 to 10 queries, equal for 20 and 200 people; at most 50 rows per group plus "N more" | 07 §2 estimate; AC-68 proves it |
| Generate (1,000 people) | In the web request, 120 s limit. **Not measured.** Measure on the demo copy (AC-97); only if over, a `long` queue job | 07 §1 |
| Approval card | Adds `before_pct` and `after_pct` from the same grouped read as the list; must not add a `get_doc` per row (the list already does one per employee and per KPI, `goals_api.py` line 1409) | proven; recommend |
| Retention | Performance records: employment plus 6 months, per counsel's rule as recorded in memory `legal-retention-rules-2026-09` (a memory note, **not counsel's letter**; I did not read the letter). Nothing in this slice purges them (feature map A6, line 35, unbuilt) | see compliance section |
| Personal or sensitive data | Objectives, readings, approvals and the score are personal, performance and decision-bearing (01c section 3). Protected by section 7 | 01c |
| Cache, queue, job | None (OPS-7) | 07 |

## 12. Migration and backfill

| Step | What | Rollback |
|---|---|---|
| 1 | `create_custom_fields` adds `alvoraa_scoring_model` to Appraisal Cycle, default `Item weights`. Adds `kra` to Alvoraa Review Item (JSON, applied by migrate). Two columns on small tables; seconds, **not timed** (time it on the demo copy, AC-97) | Redeploy the previous image tag with migrations off (lesson 20). The two columns stay as unused columns. |
| 2 | Backfill: **nothing.** Existing cycles read `Item weights` by default. Existing review copies keep a blank `kra`. No old cycle is converted. Old weights are kept, not deleted. | - |
| 3 | Slice 179's hook is code only and lands first. 178 adds no hook for it. | Slice 179's rollback. |
| 4 | Site switch off everywhere at release (AC-18). | - |
| 5 | **One case a rollback cannot undo cleanly:** once a by-KRA cycle exists, rolling back leaves review copies with a `kra` and no code to read it (07 §1). That is why the switch stays off until Surbhi says. | Do not flip. |

## 13. Notifications and messages

**No new bell, email or Notification Log** (PRIV-2, 01c). The existing manager bell on a logged reading (`_notify_manager_of_kpi_update`, `_notify_manager_of_goal_update`) stays as it is and carries no value. "Asha is told" happens on her own screen, not by message.

| Message | Where | Exact copy | Must never carry |
|---|---|---|---|
| Waiting | Goals card | "Waiting for Rohit" / "0 of 2 measures updated" (no manager: "Waiting for approval") | any % |
| Rejected | Measure line | "Rohit did not approve the last reading, so it does not count. Log a new one." | the manager's comment is **not** shown (one-tap reject has none; Q-H) |
| Approve toast | Approvals | "Approved. It now counts. Asha sees the new figure." | any figure |
| Reject toast | Approvals | "Rejected. It does not count. Asha sees that." | any figure |
| Goal created | after create | "Goal created. Add a measure to start." (self) / "Goal created for Divya Rao. They are told." (manager). **Note:** "They are told" claims a notice. `create_goal` sends none that I read (lines 588-660). Either the words change to "Goal created for Divya Rao." or a notice is built. **Recommend the words change** (Q-I) | - |
| Measure added | after add | "Measure added. Log a reading when you have one." | - |
| Refusals (all) | toast and `security.log` | Name the cause and who to ask. Never a figure, a reading value or a rating. Existing refusal text is reused where the rule already exists | scores |
| Ready list, errors, empty states | per AC-66 to AC-75 | as in 01b section 6 | figures |

All user-facing strings go through the translation function (`__()` in JS, `_()` in Python). English only is **drawn and shipped**; Hindi wording is not drafted (decision D).

## 14. Localisation and accessibility

- Strings translatable, English only this slice. `nfr-budget.md` section 7 asks English and Hindi together: **recorded gap, Surbhi's decision D.** All 585 users are `en` today (memory).
- Numbers: up to 2 decimals, no trailing zeros (R9). Dates: the portal's existing format. Percent sign on every percentage.
- Accessibility (WCAG 2.2 AA per NFR §7): radio rows are real radios in a `fieldset` with a `legend`; the review fold is a native `details`; **dialogs must move focus in and return it on close** (the prototype did not; P2 if missed); colour is never the only signal; "Waiting" is grey with a clock and words; no red except an input error; 44 px targets and 16 px field text on a phone; usable at 200% zoom. The test engineer measures taps and zoom (the designer did not).
- Frontline phone: one figure per card, a worded **Log a reading** button (not an icon, replaces the icon at `portal.js` line 24546). A reading that fails to send stays typed with "Not sent yet. Try again." (existing form's behaviour not checked).

## 15. Audit and traceability of data

| What | Where it is recorded | Reconstructable in a year? |
|---|---|---|
| Who approved or rejected a reading, when | `approved_by`, `approved_on`, `approval_comment` on the row; KPI `track_changes` Version | Yes (01c: Version is on for KPI and Individual Goal) |
| A change to `kra`, target, cycle after approval by HR | Version row: who, when, old, new | Yes |
| Why a person scored 0 on waiting readings | One Comment on the Appraisal at "Generate anyway": who, when, cause, count | Yes; comments follow the review's read rule (`comment_query`, `hooks.py` line 69, 01c proven) |
| Objective recalculated | "Recalculated from N measures." progress history line (R14) | Yes |
| A refused attempt | `security.log`, **rotates at about 2 MB** (01c R5), so a refusal from months ago may be gone. Accepted for refusals; overrides are kept durably | Partly (accepted) |
| The weights that scored a review | Frozen on the Appraisal's `goals` rows (R10) | Yes |
| The written sum | Built on request from approved facts; not stored (PRIV-4) | Reproducible from the same facts, unless the facts changed after release |

## 16. Compliance-impact sub-analysis

I am not a lawyer. Nothing below is a legal ruling. Built on 01c; not re-derived.

### 1 · Data touched

| Field or object | Class | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Objectives, measures, readings, approvals | internal / personal (performance) | Appraisal | Employment (as recorded in 01c; **not checked** against the tenant's notice) | No |
| Objective %, area figures, goal score, written sum | personal, **decision-bearing** | Show the person how the score was made | same | **No new field of collected data.** Derived. The only stored new figure is the goal score the Appraisal already holds |
| Cycle mark | not personal | Which maths | - | Yes, 1 field |
| `kra` on a review copy | personal (performance) | Freeze the area | same | Yes, 1 field |
| Ready-list reasons | personal (a gap in someone's goals) | Let HR fix before generating | same | Computed, not stored |
| "Generate anyway" Comment | personal, decision-bearing | Explain a 0 later | same | Yes, a standard Comment |

Why the two new fields cannot be avoided: see section 6.

### 2 · Obligations engaged

| Obligation | Source | What this slice must do | Feature that does it |
|---|---|---|---|
| Accuracy of data used to decide about a person | DPDP s.8(3), wording read by 01c on dpdpa.com 14 Dec 2026, in force 13 May 2027 per most sources (baseline section 2, 23 Nov) | Make the score only from real approvals; let the person see the inputs | US-1 (SEC-3), US-9 (SEC-5), PRIV-3 (AC-79) |
| Reasonable safeguards, correction | DPDP s.8(5), s.12 | Access control; the employee can see and question inputs | Section 7, AC-76 to AC-79 |
| Performance records: employment plus 6 months, then erasure; right to access and to grieve | Counsel 18 Sep 2026 as recorded in memory (not the letter); baseline | Not breached by this slice; **not enforced either** | Retention engine A6 (`compliance-feature-map.md` line 35, unbuilt) |
| Human-intervention request / grievance | feature map E4 (line 96, status "?") | A named route to HR to challenge an input | **Not built; not this slice.** Q-J |
| GDPR Art 22 / EU AI Act | baseline, **stale (112 days)** | **Not relied on.** No AI in this slice | - |
| Segregation of duties | baseline ISO A.5.3 (stale) | Nobody approves their own reading | slice 179, US-2 |

### 3 · Visibility delta (who can see something they could not before)

| Who | Newly sees | Negative case |
|---|---|---|
| Skip-level manager | A report's area names, %, and objective count (the guide) | Not goal names, readings, scores. A direct manager already sees KRA titles and % today (`hr_api.get_employee_scorecard`, per 01c; **not re-read by me**) |
| HR in scope | The ready list: names and a plain reason | No figures, no scores, no ratings (AC-69) |
| HR in scope | Waiting-reading rows: manager and up to 3 names | No values |
| Employee | A written sum of her own score, after release, on her own request | Never before release; never on Goals or Home |
| Manager | Before and after % of an objective at approval | Only for people he may approve for |
| HR (Desk) | **Less**: only own companies (SEC-10) | |

### 4 · Decision automation

The system **calculates a score** from approved readings by a published sum. It does not set a rating by AI. Accountable humans: the **manager** (approves or rejects every reading; gives the feedback score and overall rating as today) and **HR** (decides "Generate anyway"). The employee is told how the score was made (the written sum) and that unapproved readings count 0 (the sentence in AC-77/79). She contests by asking her manager or HR; **no formal route exists in code** (feature map E4 unbuilt; Q-J). The system never decides alone: a person's delay can lower a score, which is why waiting hides the figure on Goals and HR sees waiting readings before generating (Surbhi's decisions A and B).

### 5 · Retention and deletion

Nothing changes. Records live and die with the objectives, KPIs and reviews they already belong to. The objects a future purge must cover do not grow: Individual Goal, KPI and child rows, Appraisal, Alvoraa Appraisal Extension, Alvoraa Review Item, Version and Comment rows about them (PRIV-4). A "Generate anyway" Comment is decision-bearing and survives an erasure request on the same terms as the review. Not enforced today (R2 in 01c).

### 6 · ⚠ Open compliance questions

| Question | Who must decide | What it blocks |
|---|---|---|
| **C.** Is the goal score tied to pay, increment or promotion at any tenant? If yes: one phrase on the review (design P10), counsel on "unapproved counts 0" when the delay is the manager's | Surbhi, then counsel | **Main, not the build** |
| Does the switch to KRA scoring have to be told to employees before a cycle starts? | Counsel | Flipping the switch on a client tenant |
| Is "no formal route to challenge an input" acceptable at launch? (Q-J) | Surbhi, counsel | A cycle with real client data |
| Does GDPR apply to any data subject? (EU data subjects question, still open) | Surbhi | Nothing in this slice |

### 7 · AI

**None.** No AI sets, suggests or influences any number, rating, emotion or inference. `suggest_ratings` is a deterministic pre-fill and is switched off for by-KRA cycles (AC-81). Nothing passive or behavioural is read. No prohibited capability is required.

## 17. Open questions, each with my recommendation (Surbhi decides)

Questions Q-2 to Q-5 are 01c's (Q2 to Q5). Q-1 (01c's SEC-3 question) is answered by Surbhi's decision: slice 179.

| # | Question | Class | Recommendation | Blocks |
|---|---|---|---|---|
| **Q-1** (01c Q1) | Is SEC-3 fixed in this slice, or in a ticket that lands first? | decided | **Decided by Surbhi: slice 179 ships first.** Still open for 179: correct the DPA sentence at `docs/product/legal/data-processing-agreement-template.md` line 658 ("no self-rating or self-approval") until 179 is live. | Main (178 waits for 179) |
| **Q-2** (01c Q2, designer's decision E) | May an employee set the area on a goal her manager made for her? | Must know | **No. Creator and HR in scope only** (the existing `_require_can_edit` gate). Reason: with D5 accepted the manager sees the list when he creates the goal; the "choose later" case is a failed load, and then the creator retries. Wording change in AC-47 and the failed-load line. If you say yes: allow the subject to set `kra` only while it is empty and no reading is approved (one more branch in `update_goal`, +1 point). | The spec (AC-47, AC-54) |
| **Q-3** (01c Q3) | Does the HR scope on generate apply to old-model cycles too? | Must know | **Yes, scoped, fail closed.** It changes who may generate, not the maths. A single-company tenant sees no difference. | US-12 |
| **Q-4** (01c Q4) | Does "no leader page" include the manager's team scorecard (`hr_api.get_team_scorecard`), which already shows a released review score per direct report? | Should know | **Leave it as today.** The manager already opens those reviews; it is released-only. Not widened, not narrowed. | Nothing |
| **Q-5** (01c Q5) | Should the employee see the machine-made goal score before release, given she can add it up from Goals? | Should know | **Keep the release rule.** Before release the button says it is not released (AC-78). She can already see each item % in the review today (`review_payload` returns `attainment_pct` to the subject always, line 1138), so this is about the total only. If you want her to see it earlier, it is a one-line change to the visibility rule, not a rebuild. | AC-76 to AC-78 |
| **Q-A** (new) | May an employee delete or cancel a measure that already has a reading? | Must know | **No.** Only the manager in line or HR in scope. AC-59. Without it, plain averaging lets a person drop her worst measure. | US-9 |
| **Q-B** (new; designer's Q1) | Story rule 12 says an open review's numbers never move. The code lets an unfrozen review follow approvals (R3) and freezes at "HR sent". Keep the code's rule? | Must know | **Yes.** Reword AC-19 (now AC-85). The alternative needs a new snapshot that fights R3. | US-13 |
| **Q-C** (new) | A person with **no role template** has no KRAs. The brief names five causes; this is a sixth. Hold them in "Fix first"? | Must know | **Yes.** Otherwise a by-KRA review is created with an empty sum and a score of 0. One more row of the same shape. | US-11 |
| **Q-D** (new) | A per-site switch (`site_config.json` key) to turn on new-model cycles, flipped only by you? | Should know | **Yes.** It is how "no new cycle until you say" (OPS-23) works and how a dev rehearsal is possible. | US-4 |
| **Q-E** | (see Q-2) | | | |
| **Q-F** (new) | Role change detection depends on a field I could not read (ERPNext work history). Accept the fallback, "everyone with objectives under areas not on the role goes to Your decision"? | Should know | **Yes if the engineer cannot confirm the table cheaply.** DTC and Grace have no goals, so no real case yet. | E-4 |
| **Q-G** (new) | A KPI with no objective counts nowhere in a by-KRA cycle. List it for HR? | Nice to know | **No.** "Add a measure" always links. Revisit if it happens. | Nothing |
| **Q-H** (designer's Q4) | Does Reject take a reason? | Should know | **No: keep today's one-tap reject** (as drawn). The flowchart's "Asha is told why" becomes "Asha is told it was not approved" (`approval_comment` exists and can be added later). | AC-25 |
| **Q-I** (new) | "They are told." after a manager creates a goal claims a notice that does not exist | Should know | **Change the words** to "Goal created for Divya Rao." | AC copy |
| **Q-J** (new) | No grievance route for a review input exists (feature map E4 unbuilt). Acceptable at launch? | ⚠ COMPLIANCE | Not for a client with real data. HR is the route in practice; a formal route is a separate slice. | A client cycle |
| **Q-K** (designer's Q2) | Objective with no measures yet: what counts? | answered | **Its approved evidence and approved updates (R5), else 0 / "No readings yet".** Never its typed % or the optimistic pending number. | - |
| **Q-L** (designer's Q3) | Who reads KPI `category`? | answered | Copied to the review copy; nothing scores it. The new form does not ask; default "Financial" stays. Which other screens print it: **not checked**. | - |
| **Q-M** (designer's Q5) | Is the measure % stored on each check-in? | answered | **No** (field list of `goal_check_in.json`). History shows today's figure (AC-86). | - |
| **Q-N** (designer's Q6) | Where can HR open a manager's waiting readings? | answered | The existing **Approvals** page: HR sees everyone pending in the companies they look after (`_pending_approvals_scope_query`, `goals_api.py` line 1322). The waiting row links there. | - |
| **Q-O** (designer's Q8) | The goal form still asks Target Value | Should know | **Leave it.** Required today (`individual_goal.json`) and `validate_individual_goal` needs > 0. Test in the usability session; do not change a required field in this slice. | - |
| **Q-P** (brief 15.1, 15.8, 15.9) | Run read-only queries 1 to 4 on other tenants; pay link; where the goal score travels | | Done for DTC, Grace, demo (07 §1). **Where the score goes after the review (X-6):** I grepped the repo: readers of `total_score` / `final_score` are `goals_api.py`, `hr_api.py`, `performance_api.py`, `portal.js`, `attendance_score.py` (final-score formula), `setup.py`, `dotted_line.py`. **No payroll or increment code** (matches 01c). What tenants do outside the product: **not checked**, only Surbhi knows. | Main (C) |

## 18. Persona scenarios (each gets an AC or a decision)

### Cross-functional impact

| # | Scenario | AC / decision |
|---|---|---|
| X-1 | Check-in "% done" never feeds the score | AC-82, AC-87 |
| X-2 | Open cycles and submitted appraisals stay exact | AC-14, AC-73, AC-84 |
| X-3 | Hourly job overwrites a measured objective | AC-19 |
| X-4 | Leaver mid-cycle; manager changes | E-2, E-3 (edge cases, no new rule). AC-10 covers a leaver approver |
| X-5 | Role change mid-cycle | AC-66, AC-70, E-4, Q-F |
| X-6 | Where the goal score goes downstream | Q-P (greped, no payroll code; tenant practice not checked) |
| X-7 | Desk forms still show `weightage` and `manager_rating` | AC-90 |
| X-8 | Reports and exports print old item rows | AC-89 (cycle board). **Not covered:** the CSV export and calibration views print copies' weightage (0) and manager rating (blank) for a by-KRA cycle. **Gap, Surbhi's decision:** accept and document, or add. Recommend accept for the first cycle. |
| X-9 | Migration adds two columns | AC-14, AC-97 (timed) |
| **X-10** (new) | Dotted-line request fires at generation | AC-88 |
| **X-11** (new) | HR cycle board shows "weightage not OK" for everyone | AC-89 |
| **X-12** (new) | `weightage` budget check, `hr_cancel_kpi` with no scope, the optimistic `submit_goal_update` number | AC-38, AC-59 |

### Persona usage bias

| # | Scenario | AC / decision |
|---|---|---|
| U-1 | Asha on a phone only: one figure per card, a worded button | AC-33, section 14 (44 px, "Log a reading"); AC-98 timing |
| U-2 | Rohit with 40 reports leaves readings waiting | AC-66, AC-70 (waiting row per manager, Generate anyway with the cost) |
| U-3 | Meena works in bulk | AC-66, AC-67, AC-75 |
| U-4 | CXO looks once a month | **Out**, Surbhi's decision (brief). AC-92 proves nothing leaks to leader pages |
| U-5 | Hindi-first user | **Out**, Surbhi's decision D (recorded NFR gap) |
| U-6 | One objective per KRA with several measures, or one easy huge objective | **Accepted** (brief: watch item). No AC. The manager sees the objective list. Kill criterion D4 stays |
| U-7 | Employee with no objectives under a KRA never opens Goals | **Decision: the quiet line shows on Goals only** (brief); Home carries nothing. AC-50 |

### Persona psychology

| # | Scenario | AC / decision |
|---|---|---|
| P-1 | "counts for 40%" reads as a quota | AC-41, AC-50 wording ("counts for", "guide", never "target"); the five-person test of 01b section 11 is a human check, not automated |
| P-2 | A waiting reading shows 0% and feels like blame | AC-23, AC-24 |
| P-3 | Employee adds up KRA figures in her head | Surbhi's decision D1: accepted; AC-92 |
| P-4 | A late approval costs marks | AC-66, AC-70, AC-85 (honest cost sentence). Counsel on fairness: question C |
| P-5 | Manager feels undermined by losing the typed rating | AC-80 (the one-line explanation) |
| P-6 | "% done" and measure % disagree | AC-86 |
| P-7 | A manager games approvals | **Accepted** by Surbhi (brief). Each decision has a history line (section 15) |
| **P-8** (new) | Asha deletes or cancels her worst measure | AC-59 / Q-A |
| **P-9** (new) | Asha edits an approved reading's value | **Handed to slice 179** (not a 178 AC). Surbhi's decision to leave it in 179 |
| **P-10** (new) | A person with no role template gets a silent 0 | AC-66 / Q-C |

## 19. Traceability

Statuses: **covered** (an AC proves it), **partly** (see note), **gap** (no AC; reason and owner), **not adopted** (with Surbhi's decision). "Test" is the AC's oracle; automated test names do not exist yet (code not written): the test engineer names them in `04-test-report`. A row is a claim that an AC exists, not that a test is written.

### Brief and story lines

| Source | Line | Story | ACs | Status |
|---|---|---|---|---|
| Brief | Worked example steps 1 to 8 | US-5, 6, 7, 10, 13 | AC-20 to AC-26, AC-36, AC-60, AC-77 | covered |
| Brief | KRA % is the only weight; no weight box | US-6 | AC-34, AC-35 | covered |
| Brief | Plain average at each level; measure capped at 100 | US-5 | AC-20, AC-21, AC-26 | covered |
| Brief | Linked parent measured by its own KPIs | US-5 | AC-96 | covered |
| Brief | Check-ins never feed the score | US-14 | AC-82 | covered |
| Brief | D1 no overall score on Goals or leader pages | US-16 | AC-92 | covered |
| Brief | D2 two labels, side by side only in history | US-14 | AC-86 | covered |
| Brief | D4 "each counts for N%" only in the review | US-13 | AC-79 (and AC-92: not on Goals) | covered |
| Brief | D5 per-person guide, Tier 1 look | US-7 | AC-44, AC-48, AC-49 | covered |
| Brief | Goal under a KRA not in the template: counts nowhere, card says so, HR sees it | US-5, US-11 | AC-28, AC-66 | covered |
| Brief | Role change: template on generation day, HR list, decides | US-11, US-12 | AC-66, AC-70 | covered (detection UNVERIFIED, E-4, Q-F) |
| Brief | Waiting readings listed for HR | US-11 | AC-66, AC-70 | covered |
| Brief | Cycle mark defaults to old; first release creates none | US-4 | AC-14 to AC-18 | covered |
| Brief | Hourly job skips measured objectives | US-5 | AC-19 | covered |
| Brief | Template not 100 joins the refusal list | US-11 | AC-66 | covered |
| Brief | OPS-4 / OPS-6 one read before the loop; time a 1,000 generate | US-11, US-17 | AC-68, AC-97 | covered |
| Brief | E4 "Add a measure" | US-6 | AC-36, AC-37 | covered |
| Brief | E5 "progress comes from your measures" | US-6 | AC-38, AC-40 | covered |
| Brief | E3 "Waiting for Rohit", never 0% | US-5 | AC-23 | covered |
| Brief | M1 before and after; M5 no rating box | US-10, US-13 | AC-60, AC-80 | covered |
| Brief | M3 goal for a report shows that report's KRAs | US-7 | AC-44 | covered |
| Brief | M4 "2 team objectives linked" line | - | - | **not adopted for this slice**: brief says later, Surbhi "yes to all recommendations" (story step 8 and AC-15's linked line dropped) |
| Brief | H1 generation list; H3 one word per cycle; H4 Desk wording | US-11, US-15 | AC-66, AC-91, AC-90 | covered |
| Brief | F1, F2 one figure per card, labelled Log | US-5, US-6 | AC-33, section 14 | partly: 44 px and the labelled button are NFR checks (AC-98 is timing; tap size is a manual check by the test engineer) |
| Brief | E7 Hindi; F3 offline draft; M2 team page; C1 CXO figures | - | - | not adopted (brief "Later"/"No", Surbhi) |
| Brief | Section 10.3 compliance question: pay link | - | - | **open**, Surbhi and counsel (C). Blocks main |
| Brief | Success measures and kill criteria | - | - | not a requirement of the build: they are measures taken after use. **Gap, owner Surbhi**: no AC |
| Story | AC-1 to AC-14 | US-5, 6, 7 | see rows above (AC-34, 41, 50, 36, 23, 60, 20, 21, 26, 77, 22, 30, 38, 27) | covered |
| Story | AC-15 linked objective | US-5 | AC-96 (without the "2 team objectives linked" line) | partly (line not adopted) |
| Story | AC-16 stop for empty KRA | US-11 | AC-66, AC-67 | covered |
| Story | AC-17 no typed rating | US-13 | AC-80 | covered |
| Story | AC-18 old cycles keep old maths | US-4 | AC-14, AC-73, AC-84 | covered |
| Story | AC-19 open review keeps its numbers | US-13 | AC-85 | **changed**, needs Surbhi (Q-B) |
| Story | AC-20 only the right people | US-2, 3, 11 (approval self-block is slice 179) | AC-9, AC-12, AC-69 | covered here; the SEC-3 part is slice 179 |
| Story | Section 8 pre-build checks 1 to 6 | - | - | 1 answered (AC-82); 2 and 3 answered by 07 §1 (no live cycles, no templates); 4 answered (section 6); 5 = Q-F; 6 stretch objectives: **not checked** (no `is_extra_initiative` rule read; unchanged by this slice) |

### Prototype (01b section 13)

| PT | Story | ACs | Status |
|---|---|---|---|
| PT-1 area header | US-5 | AC-26, AC-33 | covered |
| PT-2 quiet line | US-7 | AC-50 | covered |
| PT-3 card chip, figure, label | US-5 | AC-20, AC-23, AC-24 | covered |
| PT-4 Waiting | US-5 | AC-23 | covered |
| PT-5 No readings yet | US-5 | AC-24 | covered |
| PT-6 Rejected line | US-5 | AC-25 | covered |
| PT-7 Add a measure inside | US-6 | AC-36 | covered |
| PT-8 three answers, no weight | US-6 | AC-35, AC-36, AC-37 | covered |
| PT-9 typed-progress box gone | US-6 | AC-38, AC-40 | covered |
| PT-10 Counts nowhere | US-5 | AC-27, AC-28 | covered |
| PT-11 radio list | US-7 | AC-41 to AC-43 | covered |
| PT-12 guide reloads | US-7 | AC-44 | covered |
| PT-13 guide loading and failed | US-7 | AC-46 | covered |
| PT-14 guide refused | US-7 | AC-47 | covered (wording changed, Q-2) |
| PT-15 approval effect line, Why | US-10 | AC-60, AC-61 | covered |
| PT-16 Approve and Reject same line | US-10 | AC-63 | covered |
| PT-17 approvals empty | US-10 | AC-65 | covered |
| PT-18 review shut by default | US-13 | AC-76 | covered |
| PT-19 sum table, 2 decimals | US-13 | AC-77, AC-79 | covered |
| PT-20 per-area fold | US-13 | AC-79 | covered |
| PT-21 manager line, no rating box | US-13 | AC-80 | covered |
| PT-22 check-in history | US-14 | AC-86 | covered |
| PT-23 ready list | US-11 | AC-66, AC-67, AC-74 | covered (a sixth cause added, Q-C) |
| PT-24 Generate anyway, Check again | US-12 | AC-70, AC-67 | covered |
| PT-25 cycle label; old cycle page | US-4, US-15 | AC-73, AC-91, AC-14 | covered |
| PT-26 old cycle's review | US-13 | AC-84 | covered |
| 01b also: Desk lines; hourly job | US-15, US-5 | AC-90, AC-19 | covered |
| 01b: focus into and out of dialogs; 44 px; 200% zoom | - | section 14 | **gap: manual or UI test by the test engineer; no Given/When/Then written** (not a business rule) |
| 01b decisions A, B, D | US-5, US-11, - | AC-23, AC-66/70, section 0 item 9 | covered / recorded |
| 01b decision E | US-8 | AC-52 to AC-56, AC-47 | covered, Q-2 |

### Security (01c)

| ID | Story | ACs | Status |
|---|---|---|---|
| SEC-1 | US-7 | AC-48 | covered |
| SEC-2 | US-7 | AC-49, AC-41 | covered |
| SEC-3 | - | - | **moved to slice 179** (Surbhi's decision). Dependency, not a 178 item |
| SEC-4 | US-2 | AC-9 to AC-11 | covered |
| SEC-5 | US-8, US-9 | AC-55 to AC-58 | covered |
| SEC-6 | US-6 | AC-38 | covered (scoped to by-KRA cycles; flagged to 01c's owner in the handoff) |
| SEC-7 | US-11 | AC-69 | covered (Q-3 for old cycles) |
| SEC-8 | US-12 | AC-70, AC-71 | covered |
| SEC-9 | US-10 | AC-60 to AC-62 | covered |
| SEC-10 | US-3 | AC-12, AC-13 | covered |
| PRIV-1 | US-13, US-16 | AC-76, AC-77, AC-78, AC-92 | covered |
| PRIV-2 | US-16 | AC-94 | covered |
| PRIV-3 | US-13 (inputs depend on slice 179) | AC-79, AC-82, AC-83 | covered |
| PRIV-4 | US-16 | AC-95 | covered |
| 01c Q2 to Q5 | - | AC-54, AC-47, AC-78, Q-3, Q-4 | covered where a rule changes; Q-4 is "leave as today": no AC (a decision to leave it out, mine, **needs Surbhi**) |
| 01c W1 | US-15 | AC-88 | covered |
| 01c W2 | - | - | **gap**: the "Performance Score Distribution" Desk chart on Grace (`setup_grace_group.py` 477-485, per 01c) was not checked by me; owner: security engineer |
| 01c W3 | - | - | not adopted (low; a KRA id outside the role counts nowhere) |

### DevOps (07 §3 and earlier)

| ID | Story | ACs | Status |
|---|---|---|---|
| OPS-1 / OPS-15 | US-4 | AC-14 | covered |
| OPS-2, OPS-3 | - | - | **done** by the 14 Dec read-only look (07 §1 results); aahr, teemac, tft not checked: gap, owner Surbhi |
| OPS-4 / OPS-18 | US-12 | AC-68 | covered |
| OPS-5 / OPS-16 | US-5 | AC-19 | covered |
| OPS-6 / OPS-21 | US-17 | AC-97 | covered |
| OPS-7 | - | AC-95, AC-99 | covered (nothing added) |
| OPS-8 / OPS-20 | US-7 | AC-48, AC-49, AC-98 | covered |
| OPS-9 / OPS-19 | US-7 | AC-45 | covered |
| OPS-10 | US-5 | NFR table, AC-98 | partly: "0 extra requests" is checked by counting calls in the front-end test; AC-98 times it |
| OPS-11 / OPS-17 | US-11 | AC-68 | covered |
| OPS-12 | US-11 | AC-75 | covered |
| OPS-13 | US-17 | AC-97, AC-98 | covered |
| OPS-14 / OPS-22 | US-17 | AC-99 | covered |
| OPS-23 | US-4 | AC-18 | covered |
| OPS-24 | US-17 | AC-100 | covered (a release-time check, not a unit test) |
| OPS-25 | US-17 | AC-100 | covered |

## 20. Assumptions

- `[ASSUMPTION]` `origin/dev` `0476d26a1` is still current for the code facts. Fetched 14 Dec 2026; not checked again.
- `[ASSUMPTION]` The 01c probe (self-approval saves) holds over HTTP and on production. 01c ran it in-process on the local bench and inferred production from identical code. I did not run it.
- `[ASSUMPTION]` `KRA.name` equals `KRA.title`, so the `Appraisal Goal.kra` text can hold the KRA id and read as the area name (`kra.json` `autoname: field:title`, proven).
- `[ASSUMPTION]` The Approvals, review and HR-generation click paths and labels are as 01b wrote them. Only "Create New Goal", "Log progress" and "Open Approvals" were read in `portal.js`.
- `[ASSUMPTION]` Pay is not tied to the review score at any tenant until Surbhi says (01b assumption; question C).
- `[ASSUMPTION]` Five areas or fewer on a role (01b). Ten still works.
- `[ASSUMPTION]` A tenant's own Custom DocPerm rows on KPI or Individual Goal (DTC has hand-made rows on other DocTypes, per memory) do not reopen SEC-3, because the hook is code, not a permission. Not checked on any tenant.

## 21. Subtract pass

I removed from my first draft, and say what:
- the story's "2 team objectives linked" line and its 3-or-more average (brief "Later");
- a separate Version-reason box on HR's definition change (Version row already says who, when, from, to; same as 01c);
- a snapshot of the live figure on each check-in (not stored today; history shows today's figure);
- a "preview a review" screen and a reminder button for HR (01b removed them too);
- a CXO view, a Home card for the quiet line, a Hindi draft, a nightly job, an index on `kra`, a cache.

I **kept**, because the requirement needs it: the site switch (OPS-23 has no other way to be true), the cycle-mark guard (without it a Desk edit flips a running cycle), and AC-5 and AC-59 (each is a way to move a score with no approval). **Candidates Surbhi may cut:** AC-59 (Q-A), AC-89 (cycle board), US-14, "Add a measure" inside the objective (brief E4).

## 22. Ready check (`definition-of-ready-done.md`)

| Box | State |
|---|---|
| Brief: one outcome, JTBD, competitive analysis, Kano marked proxy, persona enhancements, WOW, flowchart, out of scope, approved | **Ticked.** Brief approved 14 Dec ("build it, yes to all recommendations"). Kano is a proxy |
| Design: prototype reviewed; states designed | **Ticked** ("go with the design", 14 Dec). Prototype not opened by me. `ux-learnings.md` logging: **not checked** |
| `01c` with SEC and PRIV | Ticked |
| `07` §1 to §3 with OPS | Ticked |
| Gap analysis from source | Ticked (section 2, files and lines named; two ERPNext facts marked UNVERIFIED) |
| Epic and stories: personas, INVEST, sized, "must not" stories, linked | Ticked (US-3, US-16 are must-not; US-1 moved to slice 179) |
| Every story has Given/When/Then with an oracle | Ticked |
| Traceability complete | **Partly.** Gaps listed in section 19: success measures (no AC, owner Surbhi); 01b accessibility checks (manual); 01c W2; X-8 exports. Each is named, none hidden |
| Permission matrix with negatives | Ticked |
| State diagram, guards, refused actions, mapped to ACs | Ticked (section 5) |
| Edge cases | Ticked |
| NFR numbers | Ticked; the generate time and the migrate time are **unmeasured** and AC-97 measures them |
| Migration | Ticked ("nothing" for data; two columns) |
| Compliance sub-analysis | Ticked |
| Every COMPLIANCE question has an owner and what it blocks | Ticked (section 16.6) |
| No prohibited capability | Ticked |
| Existing Frappe app installed? | Not applicable |
| **Open questions have owners and none blocks day one of work** | **Mostly.** Q-2, Q-A, Q-B, Q-C, Q-D should be answered **before the engineer starts the parts they touch**: US-2, US-3, US-4 start with no answer needed. US-5 and US-6 need Q-B. US-9 needs Q-A. US-11 needs Q-C. **Slice 179 must be on main before 178 is.** |

**Verdict: ready to start US-2, US-3 and US-4 now.** Ready for the rest once Surbhi answers Q-A, Q-B, Q-C, Q-D (four short answers). Fewer than three boxes are partly ticked, so the slice does not go back.

## Open questions (owner, and the decision each blocks)

See section 17. In one line each: **Surbhi** owns Q-2, Q-3, Q-4, Q-5, Q-A, Q-B, Q-C, Q-D, Q-F, Q-G, Q-H, Q-I, Q-J, Q-O, question C and the X-8 export decision. **Security engineer** owns: confirming the approved-row edit hole (section 0 item 2, now slice 179), the scoping of SEC-6 to by-KRA cycles, the new cycle-mark guard, and W2. **Counsel** owns: question C and the "tell employees before a cycle" question. **Engineer** owns: the click-path labels, the ERPNext work-history fields (E-4), and the list of every writer of approved rows (AC-8).

## Handoff note

To the engineer, test engineer and reviewer. **Slice 179 (SEC-3) lands first; 178 must not reach main without it.** Confirm 179's document flag name and make every 178 write path that sets a reading, an approval or a stored progress (US-5, US-10) use it. Four things are most likely to be built wrong. (1) **Two scoring paths**: write one pure function and two adapters, and never let the browser sum anything. (2) **The Goals figure and the review figure must use the same window** (R1) or readings dated after the cycle end make them disagree. (3) **Both cycle-creation paths** (`hr_create_cycle` and `save_cycle_wizard`) go through one helper. (4) **The shut review**: the number must not be in the first response, only in the call made when she presses the button. I **disagree with the brief in four places and say so rather than build quietly**: story rule 12 against the code's R3 rule (Q-B); the story's "Development goals are not scored, as today" (today's code has no such filter, R7); a sixth generation cause I think is missing (Q-C); and the "They are told." line that claims a notice that does not exist (Q-I). I did not run any test, query or screen. Two ERPNext facts (work-history fields, E-4) and the portal click paths are marked UNVERIFIED for you to confirm in the build.

## Surbhi's decisions on this spec — 14 Dec 2026

"yes to all recommendations on the 178 spec". Each question in section 17 is settled as recommended:

- Q-2 no: only the creator and HR in scope set the KRA later (AC-47, AC-54 wording as recommended).
- Q-3 yes: HR scope on generate applies to old-model cycles too, scoped, fail closed.
- Q-4 leave the manager's team scorecard as today.
- Q-5 keep the release rule for the total goal score.
- Q-A no: only the manager in line or HR in scope may delete or cancel a measure that has a reading (AC-59 kept).
- Q-B yes: keep the code's rule — an open review follows approvals until "HR sent" (AC-85 reworded).
- Q-C yes: a person with no role template is held in "Fix first".
- Q-D yes: a per-site switch turns on new-model cycles, flipped only by Surbhi.
- Q-F yes: use the fallback if the engineer cannot confirm the work-history table cheaply.
- Q-G no list for a KPI with no objective. Q-H keep one-tap reject; wording "told it was not approved". Q-I change the words to "Goal created for <name>." Q-O leave Target Value.
- Q-J (⚠ COMPLIANCE): accepted as recommended — not acceptable for a client cycle with real data; a formal grievance route is a separate slice; this stays a gate before any client cycle.
- OPS-1 to OPS-25 accepted. The CSV export and calibration views will not show the new breakdown (X-8 accepted).
- Still not hers to answer: question C and "tell employees before a cycle" stay with counsel.
- Order unchanged: 179 is built and reaches main first; 178 rebases on 179.
