---
slice: 178-kra-anchored-scoring
ticket: ALV-669
artifact: 01-product-brief
author: hrms-product-manager
date: 2026-12-14
status: draft for Surbhi's review. I recommend; she decides.
risk tier: 1 (it changes the number a review is built from, and that number later touches pay)
---

# 178 KRA-anchored scoring: brief

**Bad news first.**
1. **The only evidence of demand is Surbhi's own question on 13 Dec.** I found no customer request, no lost deal and no ticket. I do not know whether DTC, Grace or PPJ will run a review cycle in the next two quarters. If none will, this slice earns nothing yet. Answering that costs one read-only query (OPS-2). Do it before the build.
2. **"The Goals page never shows the overall score" is not true as written.** The same page shows each KRA's score and %, so anyone can add them up in their head (D1 below).
3. **A manager making a goal for a report sees his own KRA list today.** The guide ("Sales (40%) · 2 objectives so far") needs a new permission-checked read. That is a security item, not a wording item (D5 below).
4. **I could not run `git` (no shell in this session), so I did not confirm my checkout is current.** The checkout has no `completion_pct` in `alvoraa_goals`, which fits slice 176 living only on `origin/dev`. So I rely on the UX scan (`origin/dev` at `d904915fd`, read 14 Dec) and the DevOps notes for code facts. I did not open the running portal. Nothing live was checked.

The model is decided (Surbhi, 13 Dec 2026) and this brief does not reopen it:
- the KRA % is the only weight;
- each level is the plain average of the level below;
- a linked parent goal is measured by its own KPIs;
- check-ins never feed the score.

## 0. A worked example first

Made-up people. Asha Verma (Sales Executive), her manager Rohit Mehra, HR Manager Meena Kapoor. Meena's template for the role: **Sales 40%, Customer care 60%.**

1. Asha opens **Goals > Create New Goal**. The KRA list reads "Sales (40%) · 0 objectives so far". She writes "Win 10 new accounts" under Sales. **No weight box.**
2. She taps **Add a measure** twice: "New accounts signed" (target 10) and "Demos done" (target 40). Three answers each.
3. Her Goals page says, quietly: "Customer care is 60% of your role. No objectives yet." Rohit adds "Resolve tickets in 24 hours". The line goes away.
4. Asha logs 8 accounts. The card says "Waiting for Rohit · 0 of 2 updated". It does **not** say 0%.
5. Rohit's approval card says: "Win 10 new accounts: 0% to 40%". Why: 8 of 10 is 80%; "Demos done" has no approved reading, so it counts 0; (80 + 0) / 2 = 40.
6. After 30 demos are approved: (80 + 75) / 2 = **77.5%**. "Grow repeat orders" is 100% (its one measure is capped at 100). Sales = 88.75%. Customer care = 70%.
7. In her review, on purpose: 40% x 88.75 + 60% x 70 = 35.5 + 42 = **77.5%, which is 3.88 of 5**, with that sum written out.
8. A cycle HR created before the release still finishes on the old maths. Nothing in flight moves.

## 1. Job to be done

*"As an employee, when I open my review, I want to see how my goal score was made from the things my manager approved, so I can trust it or challenge it."* Primary persona: **Employee**. For the others:
- **Manager:** stops typing a rating on every KPI; his judgement is in approving readings and in the feedback score. He gains a "what will this change" line at approval.
- **HR Manager:** gets one list at generation, of people with a KRA that has no objectives, instead of a bare refusal.
- **CXO:** nothing changes. No leader page shows one person's overall score.

## 2. Current pain

No numbers; a story. Today the appraisal adds one weight per objective and per KPI until they total 100. The KRA % on Meena's template is shown on a "Role and KRAs" card and **scores nothing**. Asha's manager types a rating on each KPI, so the goal score is partly his typed number. Asha cannot trace her score to what she did. Surbhi called weight entry "confusing for an employee" (13 Dec).

## 3. Competitive analysis (whole products)

Source: the UX scan `01a` section 2, searched 14 Dec 2026, and the 13 Dec assessment. **Most rows are search summaries, not opened pages.** Nobody here has a trial account of any of them.

| Capability | Frappe HR (our base) | Zoho People | Keka | SuccessFactors / Workday | Evidence | What we do |
|---|---|---|---|---|---|---|
| KRA weight set by admin on a template | Yes | Yes (admin rules) | Weights on KPIs under a KRA, total 100 | Section weights on the template | code read 13 Dec (Frappe HR); summaries for the rest | Same: HR sets it once. |
| Roll-up from goals to KRA | Plain average (its "automatic" mode) | Not documented in what I found | Admin picks average or sum | Weighted average of sections | code read; summaries | Plain average at every level. |
| Child to parent across two people | Only same-person children | Not found | On by default, per-child switch | Workday locks weights on cascaded goals | summaries | **Not counted.** A parent uses its own KPIs. |
| Employee sees how the number was made | Not checked | Not found | Not found | Not found | not found | A written sum in the review. I found no product that does this. I did not look at every screen, so I do not say "nobody". |
| Mobile and Hindi | Not checked | Not found | Not found | Not found | not checked | Phone first; Hindi wording later (ALV-462 is undecided). |

**What we will deliberately NOT do that they do, and why it is better for our user:**
- **No Keka "sum" mode.** It adds raw values of different units. A plain percent per measure is explainable.
- **No Keka "Skip Rating" or "leave a KRA out and re-scale".** It lets the hard KRA disappear. We stop and list instead.
- **No SuccessFactors-style soft warnings that save while totals are wrong.**
- **No Lattice/Keka-style child-to-parent roll-up.** One weak report would drag down a manager's own score, and the same work would count in two reviews.
- **No weight box for the employee.** Fewer numbers to argue about.

## 3a. Three ways to solve it

| Way | What it is | Verdict |
|---|---|---|
| Conventional | Keka-style: weights on objectives and KPIs, an admin formula switch | **No.** It double counts in our appraisal, and Surbhi rejected it. |
| Better | Frappe HR's own "automatic" scoring, KRA average times KRA % | Right idea, **cannot use it as is**. It reads Frappe's `Goal`; ours are `Individual Goal`, so every KRA would score 0 (assessment 13 Dec, read in code). We copy the shape: one row per KRA, our own arithmetic. |
| Reimagined | The score is a sum a person can read, from approved facts only. No AI sets or suggests any number | **This is what I propose.** |
| Not at all? | Only show the KRA guide, change no scoring | Smaller, but the KRA % would still score nothing. That is the complaint. **Rejected.** |

**Ladder rung: 4, new code**, plus 3, two Custom Fields (a cycle mark; a KRA on review copies). Rungs 1 and 2 fail: Frappe's automatic mode scores 0 for our goals, and no setting changes how our portal builds review rows. No new DocType, no new app, no new setting page, no queue, no cache (DevOps OPS-7).

## 4. Kano class and demand

- **Class (proxy, not a survey): Must-be** for "the KRA % counts in the score". Frappe HR, Zoho, SuccessFactors and Workday all weight by KRA or section (summaries). **Attractive** for "the sum written out" (I found no product that shows it; limited search).
- **Demand evidence:** seen: Surbhi's question and her decision, 13 Dec. Customer requests: **none seen**. Evidence required: whether any tenant runs a cycle soon.
- **What would change the class:** if tenant HR says they never use KRAs in review, it is Indifferent and the slice waits. A five-customer Kano survey is the proper test. I have not run one.

## 5. Persona enhancements (from `01a`)

| Persona | Idea | In this slice? | Why |
|---|---|---|---|
| Employee | E1 KRA guide and quiet line | **In** | Core of the decision. Needs D5. |
| Employee | E2 "How this was made" tap on an objective | **In, in the review only** | Review sum is AC-10. A tap on Goals risks D1. |
| Employee | E3 "Waiting for Rohit", never 0% | **In** | Protects against feeling punished for a manager's delay. |
| Employee | E4 "Add a measure" inside the objective | **In** (cheapest cut if the build runs long) | We edit that dialog anyway to remove the weight box. |
| Employee | E5 "progress comes from your measures" sentence | **In** | Avoids a dead end (AC-13). |
| Employee | E6 one review table, KRA, %, score, sum | **In** | It is the WOW. |
| Employee | E7 Hindi wording | **Later** | All 585 users are `en` today; decision ALV-462 is open. |
| Frontline employee | F1 one figure per card on a phone; F2 labelled Log progress | **In** (S) | Words beside icons, 44 px target. |
| Frontline employee | F3 keep a reading draft offline | **Later** | Not needed to validate. |
| Manager | M1 approval card shows before and after | **In** | AC-6. |
| Manager | M3 goal for a report shows that report's KRAs | **In** | Needs D5. Today it is wrong. |
| Manager | M4 "2 team objectives linked" line | **Later** (ask) | The rule is met by not rolling up. The line moves no score. |
| Manager | M5 no rating box per KPI; one place for judgement | **In** | AC-17. |
| Manager | M2 team page "3 people with empty KRA" | **Later** | Generation list covers month-end. |
| HR Manager | H1 generation list, fix in place | **In** | AC-16. |
| HR Manager | H2 separate "templates not 100%" page | **No** | One list at generation does it (see section 8). |
| HR Manager | H3 one word per cycle: "Scored by KRA" or "by item weights" | **In** | S. Stops "which maths?" calls. |
| HR Manager | H4 Desk fields still say the old rule | **In, wording only** | One description line. |
| CXO | C1 KRA figures by team | **No** | C2 stays: no one person's overall score on any leader page. |

## 6. The WOW

On **Rohit's approval card**, before he taps Approve: **"Win 10 new accounts: 0% to 40%"**. Then, in **Asha's review**: **"Sales 88.75% x 40% = 35.5. Customer care 70% x 60% = 42. Goal score 77.5%, which is 3.88 of 5."** Both fit in this slice. The first makes the manager see what his tap does. The second lets Asha check her own score in ten seconds.

## 7. Thin slice

**One outcome: for a cycle created after release, the goal score in a review is a written sum of approved readings under the KRAs on the role.**

| Pile | What |
|---|---|
| Needed before it can ship | The cycle mark (default **old**); the KRA on review copies; recalculate on approve, reject, add, cancel; generation builds one row per KRA and lists empty KRAs; no weight box and no typed % on measured objectives; the KRA guide and quiet line (with D5); before-and-after on approval; the review's written sum; no manager KPI rating; a test that old cycles and submitted appraisals do not change |
| Needed to validate | "Add a measure" inside the objective; "N of M updated"; "Waiting for Rohit" |
| Worth doing later | Team-objectives-linked line; Hindi wording; offline draft; manager exceptions list; any CXO view |
| Not doing | Weights on objectives or measures; "bigger objectives count more"; "not applicable" KRA; formula chooser; settings page; nightly job; backfill of old cycles; Frappe automatic mode; AI of any kind |

**Out of scope:** the Lower-is-Better "actual 0 scores 0" quirk (ALV-668), and any change to slice 176's screens other than two labels (D2).

## 8. Run-side reality, the design questions, and my recommendation on each

DevOps §1 says **no red flag, no new part to run.** Cost to run is about zero (estimate). The risk is data, not servers. Every cell below is a recommendation.

| # | Item | Recommendation |
|---|---|---|
| **D1** | Where the overall score hides | Reword rule 13 to be true: **no overall score on the Goals page or any leader page**. Keep objective % and KRA figures on Goals (decided, AC-9; employees need them to know what moves their number). Do not call the overall "hidden". Line on Goals: "Your goal score is in your review." UX leaned to dropping KRA scores from Goals. I do not, because it would re-open AC-9. **Ask.** |
| **D2** | Two percentages on one objective (check-in "% done" and the measure %) | Label the check-in figure **"Your own estimate"** and the measure figure **"From your measures"**. Show them side by side only in the check-in history. Keep "% done" required in 176 (no change to 176 beyond the label). **Ask**, with the 176 owner. |
| **D4** | Equal-weight average: a small objective counts as much as a big one | Agree with UX. Do not show "each objective counts for 20%" on Goals. Show it only in the review's sum. Watch whether employees ask "why is my small task worth 20%". That is a kill-criterion signal, not a reason to add a weight now. |
| **D5** | The per-person KRA guide is a new call | **Tier 1 security look before the spec.** Allowed: the person, their line-manager chain, HR within their companies. Returns KRA names, %, and an objective count. Nothing else. Same check the goal form already uses for "create for a report". ALV-580 closed the old open hole on purpose, so the new call must not reopen it. If the security engineer says no, the guide shows for self only, and the manager's form must not show his own KRAs under a report's name (that is wrong today). Block that picker instead. **Ask the security engineer.** |
| OPS-1 / RF-2 | Open cycles must keep old maths | The cycle mark **defaults to old**. Only `hr_create_cycle` sets new. A test reads an old cycle and a submitted appraisal before and after migrate and fails on any difference. **First release creates no new-model cycle until Surbhi says.** This also makes rollback clean. |
| RF-1 / OPS-5 | Hourly `recalculate_all_progress` job | The spec must say: **skip any objective that has measures**. A test proves it. The count of `docstatus 1` goals is a read-only query for Surbhi to approve (OPS-3). |
| RF-4 / OPS-3 | Templates that do not total 100 | A normal save cannot make one. Imports or patches can. Run the read-only count first. At generation, a template that does not total 100 goes **into the same refusal list** as an empty KRA ("Sales Executive template totals 90%"). **No separate HR page** (H2 removed). Kill criterion if most are wrong. |
| RF-4 | A goal whose KRA is not in the person's template | Count it nowhere, **and say so** on the card, same words as "no KRA", and list it for HR at generation. **Ask**, because it is a new rule. |
| RF-5 | Role change mid-cycle | Use the template in force on the day HR generates; the review copies freeze it. **Risk:** work done under the old role's KRAs then counts nowhere. So generation **lists** that person ("2 objectives under KRAs not in the new role"), HR decides before generating. No automatic split. **Ask.** |
| OPS-4 / OPS-6 | 1,000-person generate inside a 120 s request | The slice must read templates and per-KRA counts **once before the loop**, not per person. Time one 1,000-person generate on a throwaway copy before release. A queue job only if the measured time misses the limit. Not before. |

## 9. Thriving-workplace check

| Lens | Answer |
|---|---|
| Engagement | Clarity: a person can see where effort counts and how a score was made. |
| Collaboration | The manager sees what his approval changes. A reading left waiting hurts the report, so the approval card becomes the shared moment. |
| Inclusiveness | Phone first, no weight box, fewer fields. **Risk:** a frontline person whose manager is slow to approve scores 0 through no fault of theirs (scenario P-4). Hindi not in this slice. |
| Transparency | The sum is visible to the person it is about. No leader sees one person's overall score. |

## 10. Regulatory read (not a lawyer)

1. **Regime:** employment fairness and data protection (DPDP). The EU AI Act is not engaged: **no AI is used and none may set a rating**. Nothing passive or behavioural is read.
2. **Whose obligation:** the employer's. A written sum helps our customer explain a score. That is worth more than a feature that only protects us.
3. **What is new:** an automated calculation of a score that affects standing and later pay. Judgement stays human, in approving readings and in the feedback score. `⚠ COMPLIANCE`: **is the review score tied to pay, increment or promotion at any tenant?** If yes, counsel should see the "unapproved reading counts 0" rule. Owner: Surbhi. It blocks main, not the build.
4. **Honest downside:** "my score fell because my manager was away" on the front page. We would defend the rule only if generation also lists waiting readings (P-4).

## 11. Persona scenarios

### Cross-functional impact

| # | Scenario | Effect and size | Call |
|---|---|---|---|
| X-1 | **Slice 176 check-ins.** The check-in "% done" is a note. It never becomes a score input. This slice adds a test that no scoring code reads any check-in field, extending 176's `test_ac85`. | Large if it ever happens: a self-typed number moving pay-linked scoring. Today none (proven in 176's review, `test_ac85`) | **In.** Requested by the 176 final review. |
| X-2 | Open cycle and submitted appraisals stay exact (RF-2, RF-3) | Large: scores in flight change on deploy | **In** |
| X-3 | Hourly job overwrites a measured objective | Medium, inferred from a code comment only | **In** (RF-1) |
| X-4 | Leaver mid-cycle: measures stop updating; cancelled ones drop from the average | Medium | **In**; spec states it. A manager who changes: the new manager approves from then on. |
| X-5 | Role change mid-cycle | Medium to large, per person | **Ask** (RF-5) |
| X-6 | Payroll, increment, calibration read the goal score downstream | Not checked | **Ask**: Surbhi names where the goal score goes after the review |
| X-7 | Desk forms still show `weightage` and manager rating | Low, but HR will edit them expecting an effect | **In**, one description line |
| X-8 | Reports and exports that print the old item rows for a new-model cycle | Not checked | **Ask**: the BA lists them |
| X-9 | Migration adds two columns | Small, seconds. Not timed | **In**, time on a copy |

### Persona usage bias

| # | Scenario | Effect and size | Call |
|---|---|---|---|
| U-1 | Asha, phone only: one figure per card, labelled log button | Medium | **In** |
| U-2 | Rohit with 40 reports leaves readings unapproved for weeks | Large: 40 reports at 0 | **Ask**: generation also lists waiting readings, so HR clears them first. Maths unchanged. |
| U-3 | Meena works in bulk: one list, fix in place, others still generate | Medium | **In** |
| U-4 | CXO looks once a month | Small. Nothing new for him | **Out** |
| U-5 | Hindi-first user | Medium | **Out** (ALV-462) |
| U-6 | One objective per KRA, with several measures, to be safe | Medium. Plain average makes splitting pointless; one huge easy objective is the gaming route | **In** as a watch item; the manager sees the objective list |
| U-7 | Employee with no objectives under a KRA never opens Goals | Medium | **Ask**: the quiet line shows on Goals only, not on Home. Say if Home should carry it too. |

### Persona psychology

| # | Scenario | Effect and size | Call |
|---|---|---|---|
| P-1 | "Sales (40%) · 2 objectives so far" reads as a quota | Medium | **In**: words say "counts for" and "guide", never "target". Test on five people. |
| P-2 | A reading waiting shows 0% and feels like blame | Medium to large | **In**: "Waiting for Rohit", never 0%. |
| P-3 | Employee does the sum in their head from KRA figures (D1) | Small, honest | **Ask** (D1) |
| P-4 | A late approval costs the person marks. Product-context §6 item 6 says never to show zero for an unreachable source. That is about machine feeds, but the spirit applies | Large: this is the fairness question of the slice | **Ask** (U-2) |
| P-5 | The manager loses his typed KPI rating and feels undermined | Small to medium: judgement now sits in approval and the feedback score. The review says so in one line | **In** |
| P-6 | Check-in "% done" and the measure % disagree | Small, until it looks like a bug | **In** (D2 labels) |
| P-7 | A manager gaming approvals to nudge a person's score | Medium. No override exists; he can only approve or reject, and each has a history line | **Accept** |

## 12. Workflow flowchart (plain words, functional only)

```mermaid
flowchart TD
    A["Meena sets the role template once: Sales 40%, Customer care 60%"] --> B["Asha writes an objective under a KRA. No weight to type"]
    B --> C["Asha adds measures: name, target, direction"]
    C --> D{"Does every KRA have an objective?"}
    D -- "No" --> E["A quiet line tells Asha and Rohit. Nothing is refused"]
    E --> B
    D -- "Yes" --> F["Asha logs a reading"]
    F --> G{"Does Rohit answer?"}
    G -- "Approves" --> H["Reading counts. Objective, KRA figures update"]
    G -- "Rejects" --> I["Reading does not count. Asha is told why"]
    G -- "No answer" --> J["Card says Waiting for Rohit. Counts nothing yet, never shown as 0%"]
    I --> F
    J --> K["HR sees waiting readings in the generation list"]
    H --> L{"Is a measure cancelled, or does the person leave?"}
    L -- "Measure cancelled" --> M["It drops out of the average"]
    L -- "Person leaves" --> N["Their measures stop updating"]
    L -- "No" --> O["Meena generates reviews for a new-model cycle"]
    M --> O
    K --> O
    O --> P{"Any KRA with no objective, a template not totalling 100, or a goal under a KRA not in the role?"}
    P -- "Yes" --> Q["That person is not generated. Meena gets a plain list and fixes it in place. Everyone else is generated"]
    Q --> O
    P -- "No" --> R["Review shows the written sum: KRA by KRA, then the goal score"]
    R --> S["Rohit adds his feedback score as today. No typed KPI rating"]
    S --> T["Asha opens her review on purpose"]
    U["A cycle made before the release"] --> V["Finishes on the old item weights. Nothing changes"]
    W["Asha's goal is linked to Rohit's goal"] --> X["Rohit's goal is measured by his own measures only. Asha's work counts once, in her review"]
```

**Other cases (plain list):** a person changes role mid-cycle (HR is told, decides); the manager changes (the new manager approves from then on); Asha has a goal with no KRA (allowed, counts nowhere, the card says so); a measure is at 500% (shown as 500%, counts 100%); someone tries to type a % on a measured objective (refused, with the sentence).

## 13. Success measures

| Measure | Baseline | Target | Instrument |
|---|---|---|---|
| Activation (leading): share of people in the first new-model cycle generated on the first try | baseline unknown, measure first | 90% or more | the generation list already returns who was skipped |
| Quality (leading): measures with an approved reading 2 weeks before cycle close | baseline unknown, measure first | 80% or more | one read-only count by HR |
| Efficiency: time to add a measure | Today: three dialogs, about 30 fields (inferred, not timed) | Under 1 minute, 3 answers | five-person timing at the usability session |
| Lagging: "why is my number" questions to HR per cycle | baseline unknown, measure first | fewer than the first cycle | HR tallies in YouTrack |
| Guard: old cycles that changed after release | n/a | **0** | the migrate test |

## 14. Kill criteria

Stop and rethink if:
- no tenant will run a new-model cycle within two quarters (park it);
- most live templates do not total 100 (fix with HR first);
- a 1,000-person generate misses 120 s after the grouped-read fix;
- more than a third of people are refused at the first generation for an empty KRA (managers will not set goals under every KRA, so revisit the refusal);
- employees keep asking "why is my small task worth 20%" (D4).

## 15. Open questions

| # | Question | Class | Owner | Blocks |
|---|---|---|---|---|
| 1 | Will DTC, Grace or PPJ run a cycle soon? May the engineer run read-only queries 1 and 2 on them (OPS-2) and 3 and 4 (OPS-3)? | Must know | Surbhi | The build start |
| 2 | D1: do you accept "no overall score on Goals or leader pages", keeping KRA figures on Goals? | Must know | Surbhi | The design |
| 3 | D2: do you accept the two labels, with "% done" still required in 176? | Must know | Surbhi, 176 owner | The design |
| 4 | D5: the per-person KRA call | Must know | Security engineer | The spec |
| 5 | Role change mid-cycle: template on generation day, HR lists and decides? | Should know | Surbhi | The spec |
| 6 | Does generation also list waiting readings (U-2, P-4)? | Should know | Surbhi | The spec |
| 7 | A goal under a KRA outside the role: count nowhere and list it? | Should know | Surbhi | The spec |
| 8 | Is the review score tied to pay or promotion at any tenant? | `⚠ COMPLIANCE` | Surbhi, counsel | Main |
| 9 | Where does the goal score travel after the review (calibration, increments, exports)? | Should know | Business analyst | The spec |
| 10 | Team-objectives-linked line: this slice or later? I say later | Nice to know | Surbhi | Nothing |

## 16. Assumptions

- `[ASSUMPTION]` The code facts in the UX scan and DevOps notes (`origin/dev`, `d904915fd`) are still true. I did not re-read them, and I could not run `git` to check.
- `[ASSUMPTION]` Templates saved normally total 100.
- `[ASSUMPTION]` Kano classes are proxies; no survey was run.
- `[ASSUMPTION]` Cost to run is near zero, per DevOps (an estimate, not measured).
- `[ASSUMPTION]` A shop-floor employee on a shared phone is the person who loses most from a slow approval.

## 17. Subtract pass

I removed from my own first draft: a separate HR "templates not 100%" page (the generation list covers it); a Home card for the quiet line; the team-objectives-linked line from the "must ship" pile; a Hindi workstream. Nothing else removed. I kept "Add a measure" because the weight box leaves that dialog anyway; it is the first thing to cut if the build runs long.

---

## Surbhi's decisions on the brief (14 Dec 2026: "build it, yes to all recommendations")

- **Build it.**
- **D1:** keep the KRA figures on the Goals page. No overall score on Goals or any leader page; it shows only in the review ("Your goal score is in your review").
- **D2:** the check-in figure is labelled "Your own estimate" and the measure figure "From your measures". They appear side by side only in the check-in history.
- **D4:** the equal-weight average is accepted. "Each counts for N%" shows only in the review's sum, never on Goals.
- **D5:** the per-person KRA guide call gets a Tier 1 security look before the spec. The allowed callers are the person, their manager chain, and HR in scope. If security refuses, the guide is self-only and the manager's picker hides it.
- **A goal under a KRA not in the person's template:** it counts nowhere, the card says so, and HR sees it in the generation list.
- **Role change mid-cycle:** the template in force on generation day is used. HR gets a list of affected people and decides. There is no automatic split.
- **Waiting readings:** the generation list shows HR any readings still waiting for approval.
- **Also, as recommended:** the cycle mark defaults to old, so cycles already open keep the old maths. The first release creates no new-model cycle until Surbhi says so. The hourly recalculate_all_progress job skips objectives that have measures. A template that does not total 100% joins the generation refusal list.
- **Not decided here:** the read-only production look (OPS-2, OPS-3) needs its own explicit approval. The pay/promotion link is a compliance question for Surbhi and counsel; it blocks main, not the build.
