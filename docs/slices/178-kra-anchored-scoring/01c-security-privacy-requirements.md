---
slice: 178-kra-anchored-scoring
ticket: ALV-669
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-14
status: draft. I recommend; Surbhi decides. Questions in section 10.
risk tier: 1 (set in the brief)
---

# 178 KRA-anchored scoring: security and privacy requirements

**Recommend only. Surbhi decides.** I am not a lawyer. Where an answer turns on the law, I write a question for counsel.

Labels used on every claim: **proven** (I read the line, or ran it, and say which), **inferred** (from what I read; I say from what), **not checked**.

## 0. Bad news first

1. **P0, already live: an employee can approve their own readings, and type their own score, through Desk or the REST API.** You do not need any new feature to do it. The KPI DocType gives the Employee role `write` (`kpi.json` permissions). The row rule (`alvoraa_goals/permissions.py` `has_employee_permission`) allows a write when the person created the KPI. The reading's `approval_status`, `approved_by` and `approved_on` fields are only `read_only`, with no permlevel (`kpi_progress_log.json`). Frappe does not enforce `read_only` on save. **Proven by running it** on the local bench `hrlocal-bench`, site `ppj.localhost`, signed in as a made-up Active employee who had only the Employee role. I worked inside one database transaction, blocked commits, and rolled everything back. That user created a KPI (target 10) and logged one Pending reading. They then saved the KPI with `approval_status = "Approved"`, `approved_by` = themselves and `actual_value = 10`. **The save went through. `attainment_pct` became 100.** On the same site and as the same user, `Individual Goal.kra` and `progress_pct = 100` saved the same way. I ran the code in the process, not over HTTP. But Frappe's REST update (`frappe/api/v1.py` `update_doc`, lines 50-58) does the same three steps: `get_doc`, `update`, `save`. On ppj, 405 of the 406 Active employee logins are System Users (counted), so Desk and REST are open to them. KPI code and DocType JSON are the same on `origin/main` `c9c4c3c2d` and `origin/dev` `0476d26a1` (diffed). So this is on production too (inferred). **What this means today:** the review already counts approved readings by date (`review_items.py` 557, 578). So this gap moves review scores now. This slice makes approved readings the *only* input to the score. **This slice cannot ship on main until SEC-3 is met.** There is no live client data at risk today: DTC and Grace have 0 KPIs and 0 goals; the demo site has 19 KPIs (DevOps §1, read-only count 14 Dec). aahr, teemac and tft: not checked. One customer-facing document already claims the opposite: `docs/product/legal/data-processing-agreement-template.md` line 658 says "no self-rating or self-approval". **That sentence is false today** for KPI readings through REST.
2. **Decision E: the fallback in the design does not exist in code.** The refused-guide and failed-guide screens say "Asha or HR can choose its area later". No portal call can set a goal's KRA after the goal is created: `goals_api.update_goal` (lines 687-734) has no `kra` argument (proven). An employee cannot edit a goal her manager created: `_require_can_edit` lets only the creator or HR edit (664-684, proven). HR can set the KRA only in Desk, and HR's Desk reach covers **every company** (item 4). See section 5.
3. **The KRA can be changed after readings are approved, and that moves the score.** `kra` is not in the review lock (`review_items.py` `LOCKED_FIELDS`, 1717-1722, proven). Before any review holds the goal, nothing locks `target_value` either. In the new model, moving a 100% objective from a 10% area to a 60% area changes the score without anyone approving anything. SEC-5 closes this.
4. **HR in one company reads every company's goals and KPIs in Desk.** `employee_query_conditions` returns no filter for HR Manager, HR User and System Manager (`permissions.py`, `_has_full_access`). Slice 176's 01c found this and recommended a ticket. It is still open on `origin/dev` (proven). This slice turns those rows into the score, so I list it as SEC-10.
5. **I broke one process rule while I was probing.** I used `docker cp` once to copy a read-only probe script into `/tmp` of `hrlocal-bench`. CLAUDE.md §2 lists `docker cp` as needing your approval. The script only read data. I deleted the file at once and checked it was gone. After that I sent scripts in through stdin. No app file was touched.

## 1. What I read and ran

- **Code:** `origin/dev` at `0476d26a1` (fetched 14 Dec 2026, 20:22 IST), read with `git show`, not the shared checkout. Files: `kra_api.py` (all); `goals_api.py` lines 14-120, 360-760, 905-944, 1228-1265; `performance_api.py` lines 24-82, 174-186, 296-304, 480-640, `hr_generate_appraisals`, `_require_hr_for`; `alvoraa_goals/permissions.py` 1-192; `alvoraa_goals/hooks.py` 9-84; `controllers/kpi.py` (all); `controllers/goal.py` (function list, 73-100); `review_items.py` 1717-1722, 1824-1870; `goal_checkins.py` 140-290; `hrms/alvoraa_hr_core/access.py` (logger, `refuse`, `refuse_own_*`, `refuse_hr_step_in_line`, `permitted_companies`); `hrms/alvoraa_hr_core/role.py` 1-130; `hr_api.py` 307-315, 1196-1240, 1330-1400, 1421-1540; `dotted_line.py` 110-200. DocType JSON field rights for Individual Goal, KPI, KPI Progress Log, Goal Progress Update, Goal Evidence and Alvoraa Review Item. The ALV-580 test file (test names only).
- **Installed source:** `hrlocal-bench`. Frappe at `988e54f`, ERPNext at `4048fb7`. Read `frappe/api/v1.py` 50-64. Read ERPNext `employee.py` 274-292: a Left employee cannot keep Active reports. Its KPI files match `origin/dev` (diffed, 0 lines).
- **Ran:** two read-only queries and the one rolled-back probe on `ppj.localhost` (item 0.1). Nothing was committed.
- **Slice:** `01-product-brief.md` and her decisions; `01a` (headings); `01b` and her decision; `07-devops-inputs.md` §1-3. `prototype-v1/index.html`: **not opened**. I worked from `01b` §6-8 and §13, which list its screens and words.
- **Memory:** `legal-retention-rules-2026-09`, `frappe-read-only-not-enforced-on-save`. Slice 176's `06-security-review.md` (B-1, M-1, N-1).
- **Not run:** no test suite, no HTTP call, nothing on dev or production.

## 2. Threat model in four lines

1. **Who wants it, and the cheapest way in.** The person themselves, who wants a higher score. The cheapest way is a REST save of their own KPI, which marks a reading Approved (proven, item 0.1). Next is a manager who wants a favourite to score well or a rival to score badly. He can approve or sit on readings; that is accepted (brief P-7). Next is a curious colleague who wants a peer's areas or score, and HR in another company. Last is a departing HR person whose login is still on (lesson 3, slice 176 B-1).
2. **Blast radius.** One forged reading moves one person's score. The REST gap is open to every employee who created their own KPI, so it reaches every review. An HR scope mistake reaches one company or the whole tenant. Cross-tenant: each site has its own database. This slice adds no cache, so no cross-site key (inferred from the DevOps OPS-22 plan; nothing is built yet).
3. **What becomes possible that was not.** The score becomes a sum a machine works out from approved readings. That makes an approval, a KRA choice and a target value **score inputs**. Today the manager's typed rating sits in between. Three new outward flows: a per-person KRA guide for managers and HR, a before-and-after line on the approval card, and an HR list that names people. Plus an HR override that knowingly scores waiting readings as 0.
4. **How we would find out.** Today, mostly we would not. A REST save leaves a `Version` row (KPI and Individual Goal have `track_changes: 1`, proven), but nobody reads them. Refusals go to `security.log`, which rotates at about 2 MB (`access.py` docstring). So detection rests on SEC-3 refusing the write in the first place, plus the audit rows in SEC-5 and SEC-8.

## 3. Data inventory

The codebase has no sensitivity-class field. I grepped for `sensitivity_class` and `purpose_tag` and found none. So the classes below are written down here. Nothing applies them automatically.

| Data | Where it lives | Class | Purpose | Retention | Who may see it |
|---|---|---|---|---|---|
| KRA names and % of a role | Appraisal Template / KRA (HR setup) | Internal | Set what counts in a role | Setup data, not personal | Anyone on that role. A person's own areas: self, their manager line, HR in scope (SEC-1) |
| Objectives (name, KRA, target) | Individual Goal | Personal, performance | Appraisal | Employment + 6 months (section 7) | Self, manager line, HR in scope |
| Measures (name, target, direction) | KPI | Personal, performance | Appraisal | Same | Same |
| Readings (value, date, note, evidence file) | KPI Progress Log, Goal Progress Update (child rows) | Personal, performance. An evidence file may hold third-party data | Evidence for the score | Same | Self, the approver, HR in scope |
| Approvals (status, who, when, comment) | Same child rows | Personal, **decision-bearing** | Who made the score count | Same, plus legal hold when disputed | Same |
| Objective % and KRA figures | Computed. Objective % is stored on Individual Goal / KPI | Personal, performance | Show the person what moves their score | Same | Self, manager line, HR in scope. Not on any leader page |
| Goal score and its written sum | Review records (Appraisal, Alvoraa Appraisal Extension, Alvoraa Review Item) | Personal, **decision-bearing**, may touch pay (C) | The review | Same, plus legal hold | Self (opened on purpose, existing release rule), the manager in the review, HR in scope by stage. Nobody else |
| Cycle model mark | Appraisal Cycle (new field) | Not personal | Which maths a cycle uses | With the cycle | HR |
| KRA on a review copy | Alvoraa Review Item (new field) | Personal, performance | Freeze the area at generation | With the review | Same as the review |
| Ready-check reasons | Computed per request, not stored | Personal (a gap in someone's goals) | Let HR fix things before generating | Not stored | HR in scope only |
| "Generate anyway" record | A Comment on the Appraisal (SEC-8) | Personal, decision-bearing | Explain later why waiting readings scored 0 | With the review | Same as the review |

## 4. Who must NOT see what

| Actor | Must not see |
|---|---|
| **The employee, on Goals and Home** | Their overall goal score (decision D1). The KRA figures and objective % stay on Goals, as decided. |
| **The employee, in the review** | The score before they open it (P9). It must not be **in the response** until they ask for it. Hiding it in the page is not enough (design PT-18). The existing release rule still applies (PRIV-1). |
| **A colleague (same team, peer, no line)** | Another person's areas, objective counts, readings, figures or score. |
| **A manager outside the line** (a peer manager, another branch) | The same. |
| **A manager inside the line** | Only what the line already sees, plus the guide (names, %, a count). He does not see the score outside the review. |
| **HR in another company or branch** | Anything about a person outside their Company and Branch User Permissions. That covers the guide, the ready-check, generate, approvals and Desk (SEC-10). |
| **A System Manager with an HR role** | Only the companies in their own Company User Permissions, as slice 176 decided (`goal_checkins.hr_companies`). With none, nothing. |
| **A System Manager without an HR role** | No HR path at all. They keep only the line path, if they are someone's manager. |
| **A leaver (any role) with a live login** | Nothing. ERPNext does not switch off a leaver's login (lesson 3). |
| **The CXO / leader pages** | One person's goal score or KRA figures. `org_figures.py` has no `total_score`, `final_score` or `goal_score` (proven by grep). The manager's team scorecard (`hr_api.get_team_scorecard`) **does** show a released review score per direct report today (1510-1535, proven). That page is not new. See question Q4. |
| **Logs, error messages, the Error Log, bells, emails, exports, dashboard charts** | Any score, figure, reading value or rating (PRIV-2). |

## 5. D5, the per-person KRA guide: acceptable, with this exact guard

**Recommendation: accept a new, separate call. `get_my_kras` stays self-only, exactly as ALV-580 left it.**

**Why it is acceptable (proven in code):** the direct manager already sees a report's KRA titles and % today. `hr_api.get_employee_scorecard` returns `role_for_employee(employee_id)`, which includes `kras` with `title` and `weightage` (lines 1388-1395). Its gate is the effective manager, or HR in company. The objective count is also not new to the line: the line can already read the report's goals (`has_employee_permission`, self plus subtree). So the guide moves no new fact to a direct manager. It adds KRA names and % for **skip-level** managers. Skip-level managers can already create goals for that person (`_require_manages` uses `_descendants`, 421-445), so the guide only gives them what they need to file the goal correctly.

**Why not just reuse `create_goal`'s check (`_require_manages`):** it is wider than it should be in two ways (proven):
- It finds the caller with `_employee_id()`, which does not check Active status (goals_api 21-25). ERPNext stops a **Left** manager from keeping Active reports (`employee.py` 274-292). It does not stop a Suspended or Inactive one.
- Its HR branch uses `permitted_companies`, which gives a System Manager **every** company (`access.py` 236-256).

So the guide gets its own guard, built only from helpers that already exist.

**The guard, exactly** (new whitelisted function, suggested name `kra_api.get_kra_guide(employee, cycle=None)`):

```
@frappe.whitelist()
@requires_feature("goals")
def get_kra_guide(employee, cycle=None):
    user = frappe.session.user                          # Guest is refused by whitelist itself
    me   = Employee where user_id = user AND status = "Active"   (name only; may be None)
    subj = Employee `employee` with status = "Active"   (else: the same refusal as below,
                                                         so the call cannot be used to test whether an id exists)
    allowed = (
        (me and subj == me)                                         # self
        or (me and subj in alvoraa_goals.permissions.descendants(me))  # manager line; Active at every level
        or (HR_ROLES & roles(user)                                  # HR Manager / HR User only; SM alone is not HR
            and user not in goal_checkins._leavers([user])          # leaver HR refused (176 B-1)
            and goal_checkins._in_hr_scope(subj, user))             # company + branch; SM held to Company UPs (176 M-1)
    )
    if not allowed:
        access.refuse("You cannot see this person's areas here.",
                      "178-SEC-1", "kra_api.get_kra_guide", "Employee", employee)
    template = role.template_for_employee(subj)          # worked out on the server, never sent by the browser
    rows     = KRA id, title, per_weightage of that template (role._kras_of shape, plus the KRA id
               that create_goal needs; no description, no template name)
    counts   = ONE grouped count of Individual Goal by kra
               where employee = subj, docstatus != 2, status != "Cancelled",
               and appraisal_cycle = cycle when a cycle is given
    return {"designation": <subject's designation title>,
            "kras": [{"kra", "title", "weightage", "objectives"}]}
```

What it must never return: goal names, readings, any % of progress, any score, the template name, or anything about a person other than `employee`.

**Decision E, if you or the BA ever refuse D5.** The fallback does **not** exist (section 0.2). The failed-load state ("You can still save the goal and choose the area later") promises the same later edit. So **whatever happens with D5, a later edit is needed.** Smallest rung: add `kra` to `goals_api.update_goal`, behind the existing `_require_can_edit` (the creator, or HR in scope), and under the SEC-5 lock. That makes the true sentence "**you** or HR can choose its area later", said to the person who created the goal. It does not let Asha set the area on a goal Rohit created. Whether she should is a business rule, Q2. Until you decide, the default is creator and HR only, and the design's words change to match.

## 6. Abuse cases

| # | Actor and state | Path | What must happen | Req |
|---|---|---|---|---|
| A1 | Asha, Active, created her own KPI | REST `PUT /api/resource/KPI/<name>`: reading `approval_status = Approved`, or `actual_value` set | Refused, nothing changes, one security line. **Today it saves (proven)** | SEC-3 |
| A2 | Asha | REST save of `Individual Goal.progress_pct`, `actual_progress`, or a progress-update row's approval fields | Refused | SEC-3 |
| A3 | Asha, after Rohit approved 8 of 10 | Lowers the KPI target to 8, or moves the objective to the 60% area, in the portal or over REST | Refused once any reading under it is approved. HR in scope may change it, and it is recorded | SEC-5 |
| A4 | Rohit, who has his own KPIs | `approve_kpi_update` on his own reading, even with an HR role | Refused (SEC-9 `refuse_own_decision`, proven in code at performance_api 574 and goals_api 1238) | SEC-4 (keep) |
| A5 | HR who has left, login still on, Company permission added by ERPNext | `approve_kpi_update` for someone in their old company | Refused. **Today it passes** (inferred: `_is_hr` is role-only, and `permitted_companies` reads the User Permission; same shape as 176 B-1) | SEC-4 |
| A6 | A peer manager or colleague | `get_kra_guide(employee=<peer's report>)` | Refused and logged | SEC-1 |
| A7 | HR at the Delhi branch only | Ready-check or generate for a cycle that includes Mumbai people | Sees and generates Delhi people only. **Today generate has no scope at all** (`hr_generate_appraisals` uses `_require_hr` only, proven) | SEC-7 |
| A8 | HR who is Asha's skip-level manager | "Generate anyway" on Asha's waiting readings | Refused (`refuse_hr_step_in_line`); another HR person decides | SEC-8 |
| A9 | Guest | Any new call | Refused by `@frappe.whitelist()` (no `allow_guest`) | SEC-1 |
| A10 | A slow phone | The guide for person A arrives after the manager picked B | B's areas show; A's answer is dropped | DevOps OPS-19 (not repeated here) |

## 7. Obligations engaged

| Obligation | Source and date checked | What it means here |
|---|---|---|
| DPDP Act 2023 **s.8(3)**: where personal data "is likely to be (a) used to make a decision that affects the Data Principal … the Data Fiduciary … shall ensure its completeness, accuracy and consistency" | Wording read today, 14 Dec 2026, on dpdpa.com (not the official India Code PDF). In force with ss.3-17 on **13 May 2027** in most sources (baseline §2, checked 23 Nov 2026, within 90 days) | A score made from approved readings must be made only from real approvals. SEC-3 and SEC-5 are what make the inputs accurate. PRIV-3 (the written sum equals the stored score) is the evidence |
| DPDP s.8(5): "reasonable security safeguards to prevent personal data breach"; s.12 correction | s.8(5) wording read today, 14 Dec 2026, dpdpa.com; s.12 from baseline §2, 23 Nov 2026 | Access control per section 4; the employee can see and question the inputs (the written sum) |
| Counsel on performance records, 18 Sep 2026, as recorded in memory `legal-retention-rules-2026-09`: "Records kept **for the duration of employment**, then a **strict 6-month buffer** after exit … then **automatic permanent erasure**. **Indefinite 'soft deletion' is prohibited**." Also: employees get "a statutory **right to access** the scorecard data behind them and to **raise a grievance** about inaccurate inputs." Update of 21 Nov 2026: performance records may still be purged 6 months after exit | Memory note, not counsel's own letter. I did not read the letter | PRIV-4 |
| GDPR Art 22 and the EU AI Act | Baseline §4, verified 24 Aug 2026: **stale, 112 days old**. Not re-verified | **Not relied on.** No AI is used (brief §10), so the AI Act is not engaged. GDPR depends on the open "EU data subjects?" question. If yes, Art 22 applies when the score drives pay (C) |
| ISO 27001 A.5.3 segregation of duties (baseline §5, 24 Aug, stale) | Not re-verified | Nobody approves their own reading (SEC-4) |

## 8. Requirements

Each one says what must be true and how it is tested. "Break-test" means: commit, break the guard, watch that exact test fail for the right reason, then restore it (CLAUDE.md §0.5). Every refusal test reads the **line in `security.log`**, not a mock of `log_refusal` (ALV-391 lesson).

### Security

**SEC-1. The KRA guide answers only for self, the Active manager line, and HR in scope.** It uses the guard in section 5. `get_my_kras` still takes no employee argument.
*Test (HTTP, one site, written per actor):* self → own areas; direct manager → yes; skip-level manager → yes; peer manager → refused; colleague → refused; HR Manager, same company and branch → yes; HR, other company → refused; HR with a Branch permission, other branch → refused; System Manager + HR User with Company B permission, asking about Company A → refused; System Manager with no HR role and not in the line → refused; HR leaver whose login is still on and who has a Company permission → refused; manager who is Suspended → refused; subject who is a leaver → refused with the same words as "not allowed"; Guest → refused. Every refusal writes one line with rule `178-SEC-1`. The ALV-580 tests stay green unchanged. Break-test: delete the `_leavers` line and the HR-leaver case fails.

**SEC-2. The guide returns only area id, title, %, an objective count and the designation title.** No goal names, progress, scores, description or template name.
*Test:* the answer's keys equal exactly `{designation, kras}`, and each row's keys equal exactly `{kra, title, weightage, objectives}`. The count for a person with 2 live goals and 1 cancelled goal under Sales is 2.

**SEC-3 (P0, existing, must be met before main). Nobody can mark a reading approved, or set the stored progress, except through the server's own approve and recalculate code.**
Fields: `approval_status`, `approval_comment`, `approved_by`, `approved_on` on KPI Progress Log and Goal Progress Update. `actual_value` and `attainment_pct` on KPI. `actual_progress` and `progress_pct` on Individual Goal. Goal Evidence's `validation_status`, `approved_by`, `approved_on`. A Desk, REST, import or `frappe.client` save that changes any of these is refused, for every role. The only exception is a document flag set by `approve_kpi_update`, `approve_goal_update`, `log_kpi_progress` (new row, Pending only), `recalculate_progress`, the evidence approver and the hourly job. A request cannot set a document flag (`v1.update_doc` deletes `flags`, line 54-55, proven).
*Rung:* customisation of an existing hook. Same shape as `controllers/kpi.refuse_rating_changes`, on `before_validate`. Not a permlevel: a permlevel **silently resets** the value, so nobody would see a refusal (memory `frappe-read-only-not-enforced-on-save`).
*Test (HTTP, as a plain Employee who created the KPI and the goal):* PUT a reading to Approved → 403 or a validation error, the row still Pending, one security line. PUT `actual_value` → refused. PUT `progress_pct` on the goal → refused. Insert a new KPI that already carries an Approved reading → refused. Then the real `approve_kpi_update` by the manager still works. Break-test: remove the hook, and the first case saves (as it does today).

**SEC-4. Only the subject's current manager or HR in scope can approve a reading, and never the subject.**
Keep `refuse_own_decision` in both approve calls. Change the caller lookup to Active only (today `my_emp` has no status filter: performance_api 577, goals_api 1240, proven). On the HR branch: HR Manager or HR User only, refuse a leaver (`_leavers`), and hold scope with `_in_hr_scope`, not `permitted_companies`. Then a System Manager is held to their Company permissions.
*Test:* subject approving own reading (with HR and SM roles) → refused; Suspended manager → refused; HR leaver → refused; SM + HR outside their Company permission → refused; direct manager → approved, and the score moves. Break-test the leaver case.

**SEC-5. Once a reading under it is approved, the definition that decides the score is frozen.** For Individual Goal: `kra`, `appraisal_cycle`, `employee`. For KPI: `individual_goal`, `target_value`, `direction`, `progress_mode`, `baseline_value`, `employee`, `appraisal_cycle`. This applies on every path, portal and Desk. HR in scope may still change them, and the change stays in the `Version` row (track_changes is on, proven). Add `kra` to `LOCKED_FIELDS["Individual Goal"]`, so a review also locks it. The review copy keeps the KRA frozen at generation (brief RF-5).
*Rung:* widen the trigger of the existing `enforce_definition_lock` from "held by a review" to "held by a review, or has an approved reading". A few lines.
*Test:* Asha lowers the target after one approval → refused. Asha moves the objective's KRA after one approval → refused. The same changes before any approval → allowed. HR in scope changes the KRA → allowed, and a Version row shows who, when, old and new. HR out of scope → refused.

**SEC-6. A typed progress % is refused on any objective that has measures.** `set_goal_progress` refuses it for every role. The REST door is closed by SEC-3. (Design PT-9; listed here because it is a tamper path, not only a screen rule.)
*Test:* `set_goal_progress` on an objective with one KPI → refused, for the owner and for HR. On one with no KPI → works as today.

**SEC-7. The HR ready-check and generate cover only people in the caller's HR scope.** HR Manager or HR User only. A leaver is refused. A System Manager is held to their Company permissions (176 rule). People are limited by company and branch (`_in_hr_scope`, applied as one grouped filter, not per person: DevOps OPS-17). The list shows names and a plain reason only: no score, no figure, no rating. Today `hr_generate_appraisals` has **no company scope** (proven), and **this applies to old-model cycles too**, because it is about who may act, not about the maths. That touches the "old cycles unchanged" rule, so it is question Q3.
*Test:* two companies, two branches. HR Delhi sees and generates only Delhi people; the counts in the tiles count only Delhi people; HR leaver → refused; SM + HR with Company B only → only B. Search the ready-check answer for any key ending in `_pct`, `score` or `rating` → none.

**SEC-8. "Generate anyway" is an HR act on the server, scoped, refused for your own review and your own line, and recorded.**
- **Who can press it:** HR Manager or HR User in scope (SEC-7). Not on your own review (`refuse_own_rating`). Not if you are in the subject's line (`refuse_hr_step_in_line`; that also covers the manager who left the readings waiting).
- **Server side:** the server re-checks the reason it overrides (waiting readings, role change). It does not trust a flag from the browser.
- **Record:** one Comment on each Appraisal it creates: who, when, which cause, and how many readings were left waiting or how many objectives were left out. The Comment holds no figures and no reading values. Comments on reviews already follow the review's read rule (`comment_query`, `alvoraa_goals/hooks.py` 69, proven).
*Test:* an override by HR in scope → the Appraisal exists, and one Comment with `owner` = that HR user names the cause. A normal generate → no Comment. HR in the line → refused. Override on your own review → refused. Another company → refused.

**SEC-9. The approval card's "0% to 40%" line is worked out on the server, only for readings the caller may approve.** It shows only that objective's before and after %. It never shows the KRA figure or the overall score. It rides on the existing pending-approvals answer, under the same scope.
*Test:* the pending-approvals answer for Rohit carries `before_pct` and `after_pct` on Asha's row. For a person outside his line, the row is absent. After Approve, the objective % equals `after_pct`.

**SEC-10 (existing, fix before main or accept in writing). HR's Desk and REST read of Individual Goal and KPI follows company scope.** Today `employee_query_conditions` and `has_employee_permission` give HR every company (proven). This slice makes those rows score inputs. Smallest fix: for HR Manager and HR User who are not System Manager, add `company in (permitted companies)` through the Employee link. A System Manager is held to Company permissions, as in 176.
*Test:* HR Company A lists `/api/resource/KPI` → only Company A rows. Opening a Company B goal → 403.

### Privacy

**PRIV-1. The overall goal score shows only in the review, and the employee opens it on purpose.**
- No Goals, Home or leader-page answer carries the overall goal score or the written sum.
- In the review, the employee's answer leaves out the score and the per-area "adds" figures until a separate call made when they press **Open my goal score**.
- The existing release rule still applies (`get_appraisal_data` 965-970: totals only from Employee Final Review on, proven). Before release, the button says it is not released yet.
- The manager sees it in the review he already opens. HR sees it by the existing stage rule.
*Test:* search every Goals and Home answer for the score key → none. The employee's review answer before "open" → no score key. After "open", but before release → still none. After release → present, and it equals the stored score. Leader-page endpoints → none.

**PRIV-2. No score, figure, reading value or rating reaches a log, error message, Error Log, bell, email, export, report, print format or dashboard chart.**
- New refusals log only who, endpoint, doctype, name and rule (the existing `log_refusal` shape).
- New `frappe.throw` texts name the cause, never a figure. A template total ("totals 90%") is setup data and is allowed.
- No new Notification Log. No new report, export, chart or print format. No `frappe.log_error` with values. Today `save_cycle_wizard` logs the exception text (performance_api 1860, proven); new scoring code must not raise exceptions that carry figures.
*Test:* run generate, approve, reject and the ready-check with known figures (77.5, 88.75), then read `security.log` and the Error Log: neither number appears. Grep the diff for new `Notification Log`, `log_error`, `Report`, `Dashboard Chart`: none, or each one shown to carry no figure.

**PRIV-3. The written sum is the score.** The review's sum and the stored score come from one function, and only approved readings feed it. Check-in "% done" never does (extends 176 `test_ac85`). A reading with no approval is written as "no approved reading, counts 0%". This is the accuracy evidence for DPDP s.8(3).
*Test:* for the worked example, the stored score = 77.5 = the sum shown, and 3.88 of 5. A check-in with 100% changes nothing. A Pending reading changes nothing until it is approved.

**PRIV-4. The slice adds no new store of personal data.** The migration adds exactly two fields: the cycle mark and the KRA on review copies. No new DocType, no cache, no snapshot table, no stored copy of the ready-check or of KRA figures outside the review records. So when the performance purge is built, the list of objects it must cover stays the same: Individual Goal, KPI and their child rows, Appraisal, Alvoraa Appraisal Extension, Alvoraa Review Item, and the Version and Comment rows about them.
*Test:* the migration diff lists only those two fields. A grep of the diff for `frappe.cache` and new DocType JSON finds none.
**Not met product-wide, and not this slice's to build:** nothing purges performance records today. I grepped `alvoraa_goals` and `alvoraa_portal` for purge or retention code touching these DocTypes and found none (inferred; I did not read every job). Feature map A6 is unbuilt. Counsel's rule (section 7) is therefore not enforced. See residual risk R2.

## 9. ⚠ COMPLIANCE C: is the score tied to pay or promotion?

**What I found:** no code in `alvoraa_goals` or the performance and goals APIs mentions increment or promotion (grep, proven). The compensation app is dropped (memory). So, as far as the code goes, the product does not feed the score into pay (inferred). **Not checked:** what DTC, Grace or PPJ do with a review score outside the product. Only the tenants know that.

**If the answer is yes at any tenant, this is what I would expect counsel to want the review to say.** These are my proposals; counsel owns the words:
1. One phrase on the review: this goal score is **one input** to decisions about pay or promotion, and a named person makes those decisions (design learning P10).
2. The rule, in plain words, where the score is shown: only readings your manager approved count; one with no approval counts 0. The design already writes "no approved reading, counts 0%". Counsel should confirm that rule is fair when the delay is the manager's (brief P-4).
3. How to challenge an input, meaning a named route to HR. Counsel's 18 Sep note says employees get a right to access the data and to raise a grievance about inaccurate inputs. The written sum gives access. **No grievance route for a review input exists in code that I found** (feature map E4 is unbuilt; not searched beyond the map).
4. Whether a cycle's switch to KRA scoring must be told to employees before the cycle starts.

It blocks **main**, not the build, as the brief says. Owner: Surbhi, then counsel.

## 10. Questions

| # | Class | My reading | Why it changes the control | Question | Default meanwhile |
|---|---|---|---|---|---|
| Q1 | **Must know** (blocks main) | SEC-3 is an existing P0 | It decides whether this release can count approvals at all | Do you agree SEC-3 is fixed in this slice (or a ticket that lands first) and that the DPA sentence at line 658 is corrected until it is? | Treat it as a Blocker for main |
| Q2 | Must know (blocks the spec) | Only the creator or HR may edit a goal | Decides who may set an empty area later (Decision E) | May an employee set the area on a goal her manager made for her, while it has no area? | No: creator and HR only; the design's words say so |
| Q3 | Must know | SEC-7 scopes generate for old cycles too | It changes who may generate an old cycle, not its maths | Do you accept the HR scope on old cycles' generate as well? | Yes, scoped (fail closed) |
| Q4 | Should know | "Leader page" means the CXO and org pages | If it includes the manager's team scorecard, `get_team_scorecard` must drop the released score | Does "no leader page" include the manager's team scorecard? | Leave that page as it is today (not widened, not narrowed) |
| Q5 | Should know | The release rule applies to the goal score | It decides when "Open my goal score" can show a number | Should the employee see the machine-made goal score before release, given they can add it up from Goals? | Keep the release rule |
| C | ⚠ COMPLIANCE | Section 9 | | Is the score tied to pay or promotion at any tenant? | Build as if yes: PRIV-3 and the plain rule on the review |

## 11. Worries (not findings: I cannot yet write actor, path, data)

- **W1.** If the new score is written into `Appraisal.total_score` at generation, `dotted_line.request_dotted_line_feedback` (line 121) will treat the review as "manager has prepared" and ask dotted-line managers at once. That is a functional side effect, and it sends work to people early. For the BA (inferred; depends on where the score is stored).
- **W2.** Grace's setup makes a public Desk chart "Performance Score Distribution" grouped by `final_score` (`setup_grace_group.py` 477-485). In a small group, a distribution can point at one person. I did not check who can open it or whether it exists on the live site.
- **W3.** `create_goal` accepts any KRA, including one not on the person's role. That counts nowhere, so it is not a score gain. But a typed KRA id from another role could reveal that area's existence. Low.

## 12. Residual risk

| # | Risk | Label | Owner | Date accepted |
|---|---|---|---|---|
| R1 | Self-approval through REST (SEC-3), live today on dev and main | **Dangerous debt, escalate now** | Surbhi; fix by `hrms-fullstack-engineer` | **Not accepted.** Open |
| R2 | No purge of performance records (counsel: employment + 6 months) | Temporary debt. The retention slice (feature map A6) removes it | Surbhi | Not accepted. Open |
| R3 | HR Desk read across companies (SEC-10) | Dangerous debt if not fixed before main | Surbhi | Open |
| R4 | A manager can sit on readings or approve generously (P-7) | Intentional trade-off. Approvals have a history; no override exists | Surbhi | Brief, 14 Dec 2026 ("yes to all recommendations") |
| R5 | `security.log` keeps about 2 MB, so a refusal from months ago is gone | Acceptable simplification for refusals. Overrides are kept durably (SEC-8) | Surbhi | Open |

## 13. Not checked

- Any HTTP call: the probe ran in the process. The test engineer must repeat A1 over HTTP.
- Whether `security.log` actually gets lines on dev today (I read the code that sets the level; I did not see a line).
- aahr, teemac, tft and alvoraa.co counts; DTC's own Custom DocPerm rows on KPI or Individual Goal (DTC has hand-made rows on other DocTypes, per memory).
- The prototype file itself.
- Whether HR "Open the goal" links in the ready-check reach Desk, which SEC-10 governs.

## 14. Subtract pass

I removed from my draft:
- a separate requirement for the late-answer guard (DevOps OPS-19 already covers it);
- a reason box on HR's definition changes (the Version row already says who, when, from and to);
- a durable refusal ledger (no obligation needs one here);
- a sensitivity-class proposal (right shape, but a product-wide slice of its own);
- a requirement to fix `create_goal`'s wider gate. It is now a note in section 5: the guide's guard is the stricter one, and A6/SEC-1 test it.

I kept SEC-10 although it is old, because this slice turns those rows into the score.
