---
slice: 178-kra-anchored-scoring
ticket: ALV-669
artifact: 01a-ux-opportunities
author: hrms-ux-designer
date: 2026-12-14
mode: opportunities scan (no prototype, no design yet)
risk tier: 1 for the score change (per the story); this scan is Tier 3 (docs only)
inputs: ux-learnings.md, kra-anchored-scoring-alv669.md (memory), ALV-669 story, 2026-12-13 assessment
---

# 178 KRA-anchored scoring: how it should feel to use

**Bad news first.**
1. **The goal form cannot show a report's KRAs today.** When a manager picks "Goal for: Asha", the KRA list stays the manager's own. The "Sales (40%) · 2 objectives so far" guide needs a new, permission-checked call. (G1, proven.)
2. **"The Goals page never shows the overall score" is not fully true under this model.** It will show each KRA score and each KRA %. Anyone can do 40% x 88.75 + 60% x 70 in their head. The rule hides a number it still hands over. Surbhi has to choose how honest to be. (D1, inferred from the story.)
3. **A check-in (slice 176) asks for a "% done" on every goal.** An objective with measures will also show a % from its measures. Two percentages for one objective, from two sources, will look like a bug. (G11 and D2: the field list is proven; the clash is inferred.)

## What I read, and what I did not

- **Code:** `origin/dev` at `d904915fd`, fetched 14 Dec 2026. I did not read the shared checkout. I copied the files from `origin/dev` with `git show` to a scratch folder and read them there.
  - `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js`, `templates/includes/ess/growth-modals.html`, `templates/includes/ess/parts/growth.html`
  - `alvoraa_portal/alvoraa_portal/performance_api.py`, `goals_api.py`, `kra_api.py`
  - `alvoraa_goals/.../doctype/individual_goal/individual_goal.json`, `kpi/kpi.json`, `goal_check_in/goal_check_in.json`
  - `hrms/hrms/hr/doctype/appraisal/appraisal.js` (search for "kra" and "goal" only)
- **Not done:** I did **not** open the running portal. No login, no screenshot, no measurement of the phone layout, no check of Hindi. Every "screen" below is **what the code draws**, not what I saw. I did not open the Desk forms in a browser. I did not read `review_items.py` in full, the Appraisal Cycle JSON (so I do not know if a cut-over mark exists yet), or any prototype.
- **Competitors:** web search on 14 Dec 2026, plus the 13 Dec assessment. **Most of this is search summaries, not opened pages.** Keka help returned 403 again. Nobody here has a trial account. Ratings reflect what each company publishes.

Labels: **proven** = read in code or an opened page. **inferred** = follows from what I read. **not checked** = said as such.

## 1. The screens today

Everything is the employee portal (ESS) unless it says Desk. Login and tenant: none; read from code.

| ID | Where | What it does today (proven) | Source |
|---|---|---|---|
| G1 | Goals > **+ New > Objective** (title "Create New Goal") | The **Key Result Area** list shows `Title  (40%)`. It is filled **once, when the form opens**, from `get_my_kras`, which answers only for the caller. There is no second caller. So a manager creating a goal for a report sees **their own** KRAs. ALV-580 removed the employee argument on purpose, so a colleague cannot read another person's template. | `portal.js:21312-21379`, `kra_api.py:82-110` |
| G2 | Same form, under the KRA list | If the template does not total 100, the employee reads "Weightages total 90%, not 100%. HR may still be setting these up." A setup fault HR should fix is shown to the employee. | `portal.js:21331-21335` |
| G3 | Same form | There is no weight box on the objective form. The create call takes none. | `growth-modals.html:30-120`; `goals_api.py` (the only `weightage` hits are reads) |
| G4 | Goals > Objectives and KPIs tree | A row per objective with its own **%**, and each KPI row says **"weight 60%"** and its own %. The tree does not show the KRA on an objective row. (Check-in forms do print "KRA: ...".) The objective % comes from approved evidence or a typed number. | `portal.js:24457-24560`; no "kra" in 24239-24560; `portal.js:28741` |
| G5 | Goals > **+ New > KPI** | One form asks for person, cycle, objective, name, target, **Weightage % \*** (placeholder 60), unit, direction and category. The objective row has no "add a KPI here" button. The only "+ KPI" entry points are the **+ New** menu, the empty state, and the review page. | `growth-modals.html:815-885`; `growth.html:212`; `portal.js:24410, 27250` |
| G6 | Objective detail drawer | A manager or HR can **type a progress value** on an Active objective. The server refuses only when an open review holds it. Under the new rule this box must disappear for any objective with measures. | `portal.js:21738-21759`; `goals_api.py:919-925` |
| G7 | Approvals (manager) | A progress approval card says "Goal: name, Value: 8" with **Approve** and **Reject**. It does **not** show what the approval will change. The story's "0% to 40%" line is new. | `portal.js:17515-17550` |
| G8 | Review > goals page | Each KPI row shows "weight 40%", a 1-5 **self-rating**, the manager's rating box, and its attainment %. Three numbers for one KPI. | `portal.js:26970-27000` |
| G9 | Appraisal screen | Score breakdown bars (Targets / Manager feedback / Attendance, by weight), then a table titled **"KPI Performance"** with weights. The Appraisal's own `kra` column holds the item's title, not a KRA. | `portal.js:22123-22147, 22212-22260`; `performance_api.py:1488-1560` (`"kra": label`) |
| G10 | Profile (self) and Team scorecard (manager, HR) | **"Role and KRAs"**: "You are measured on ... Counts for 40%". Read-only. It says "Your scores are not shown here. You see them in your review." This is the one place the KRA % already lives. | `portal.js:10226-10275, 17194` |
| G11 | Goal check-in (slice 176, on dev) | Fields include `completion_pct` (typed "% done"), `trajectory`, `note`, `progress_value`. **`performance_api.py` and `review_items.py` do not mention check-ins (git grep, nothing found), and `goal_check_in.py` has no mention of progress, score or weightage.** So "check-ins never feed the score" is true today. | `goal_check_in.json` field list |
| G12 | Appraisal generation | Refuses unless the weights of goals and KPIs together total exactly 100 ("weightages total X%, not 100%"). A person with nothing weighted is refused with a count. | `performance_api.py:1520-1550` |
| G13 | Words | The Goals tree and empty state are plain English strings. The check-in buttons go through `drT`, the translation helper. Hindi on the tree: not checked in a browser. | `portal.js:24404-24410` vs `:24475` |
| G14 | Desk | `Individual Goal.weightage` ("Share of the appraisal score") and `KPI.weightage` ("must total 100") and `KPI.manager_rating` ("Feeds the appraisal goal score") are plain editable fields. Not opened on screen. After release these fields still say the old rule while new cycles ignore them. | `individual_goal.json`, `kpi.json` |

**Keep (works, do not touch):** the read-only "Role and KRAs" card (G10); the rule that evidence stays as proof; the server's refusal to type progress into an objective held by an open review (G6); the review reading from its own frozen copies.

## 2. How the market does it

Whole-product view. Labels: **page** = opened; **summary** = search summary only; **not found** = I looked and got nothing.

| Product | Weighting and roll-up | What the employee sees | Label |
|---|---|---|---|
| **Frappe HR (our base)** | Automatic mode: KRA completion = **plain average** of the person's goals under that KRA; KRA score = completion x KRA %; total out of 5. Docs example: 30% KRA at 75% done = 22.5 of 30. | Not checked | code read 13 Dec; docs [Frappe HR appraisal](https://docs.frappe.io/hr/appraisal) summary 14 Dec |
| **Zoho People** | Three admin rules for goal weights under a KRA (total 100 overall, 100 per KRA, or within the KRA's weight). Admin can restrict weight ranges. Rate KRAs directly, or goals mapped to KRAs. Overall = average KRA rating x KRA weight (+ competencies). | Not found | summary: [KRA settings](https://help.zoho.com/portal/en/kb/people/administrator-guide/performance/settings/articles/kra-settings), [KRA guide](https://www.zoho.eu/people/help/adminguide/performance-kra.html). No full formula found. |
| **Keka** | Weights on KPIs under a KRA, must total 100; admin picks average or sum; child-to-parent roll-up on by default, can be switched off per child; "Skip Rating" leaves out non-applicable goals and the rest is used. Own help page on ratings from goals, sub-goals and section weights exists, but **403 to me twice**. | Not found | summary, [rating calculation](https://help.keka.com/hc/en-us/articles/39946792417041-How-Are-Ratings-Calculated-Based-on-Goals-Sub-Goals-and-Sectional-Weightages) (not opened) |
| **Darwinbox** | **Nothing found on KRA weight or roll-up**, in two searches (13 and 14 Dec). Marketing page only: [OKRs](https://explore.darwinbox.com/okrs-on-darwinbox). Not claimed. | Not found | not found |
| **Lattice** | Parent inherits child progress; unequal key-result weights exist but the formula was not in the snippet. A Lattice post says parent/child links are being removed as more confusing than helpful (date not seen). | Not found | summary: [help](https://help.lattice.com/en-us/articles/15179450-understand-progress-calculation-in-lattice) |
| **15Five** | Equal weights by default; three key results show 33.3% each; higher weights move the parent more. | Not found | summary: [weighting](https://success.15five.com/hc/en-us/articles/42109542197915-Weighting-Key-Results-and-child-Objectives) |
| **SAP SuccessFactors** | Goal weights per role permission; min/max rules are **soft warnings, not errors**; total weight shows only if a min or max is set; the check does not run if the "ability to rate" switch is off. Overall = weighted average of section ratings (13 Dec). | Weight column is blank in the goal list if no weights are entered | summary: SAP knowledge-base titles ([example](https://userapps.support.sap.com/sap/support/knowledge/en/2072231)); weak |
| **Workday** | Employee may add a weight; manager can set; weights locked on cascaded goals; admin switches the field on (13 Dec). **Not re-checked on 14 Dec.** | Not found | summary, not opened |
| Others read on 13 Dec | Culture Amp (equal start, parent progress cannot be typed), Perdoo (admin picks what drives an objective), Leapsome (equal unless weighted) | | summary |

**What this supports, with limits.** Equal or plain-average defaults are common. The KRA/section weight is set by the admin on a template. I found **no product that shows an employee how a number was made** as a written sum, and no source about double counting across two people's reviews. I did not look at every product's screens, so I do not say "nobody does it".

**Not copying:**
- Keka's "sum" mode (adds raw values; breaks across units) and its per-goal roll-up switch.
- Keka's "Skip Rating" (lets a hard KRA be left out). Surbhi chose to refuse generation instead.
- SuccessFactors' soft warnings that let a form save while totals are wrong.
- Lattice-style child-to-parent roll-up of someone else's work into a manager's objective. Surbhi's rule: nobody's work counts twice.

## 3. Ideas, persona by persona

The PM decides which go in. Size: S, M, L. Each names the job it serves.

### Employee (Asha, often on a phone)

| # | Idea | Job | Evidence | Size |
|---|---|---|---|---|
| E1 | In the KRA list: `Sales (40%) · 2 objectives so far`. One quiet line on Goals for an empty KRA, worded as guide: "Customer care is 60% of your role. No objectives yet." | Know where effort goes without a rule | Story steps 1-2; G1 and G10 | S for wording; **M if it needs the new per-person call (G1)** |
| E2 | A "How this was made" line on each objective: "From 2 measures · 1 updated · approved readings only". One tap opens the sum: 80% + 0% = 40%. | Understand a number that affects them (north star) | Story step 5; design principle 3 | S-M |
| E3 | A reading that waits is shown as "Waiting for Rohit", **never as 0%**. | Not feel punished for a manager's delay | Assessment §7 | S |
| E4 | "Add a measure" **inside** the objective. It asks name, target, direction (person, cycle, objective are filled in). Drops the "Weightage % \*" box entirely. | Two minutes on a phone | G5 vs story step 1; 9 fields to 3 | M |
| E5 | On an objective with measures, replace the typed-progress path with one sentence: "Progress comes from your measures. To change it, log a reading." | No dead end | G6; story step 9 | S |
| E6 | In the review, one table: KRA, its %, its score, with the sum written out. Not two bars and a "KPI Performance" table. | Defend the score | G9, G12; agent principle 3 ("explain every number") | M |
| E7 | Say it in Hindi as well. The goal tree strings are not on the translation helper in the lines I read (G13). | Frontline staff | G13 | M (not checked on screen) |

### Frontline employee or supervisor

| # | Idea | Job | Evidence | Size |
|---|---|---|---|---|
| F1 | Phone: the objective card shows **one** figure (its %) and one line. Measures open under it; no table. | Read at a glance on 390 px | Inferred. Phone layout of the tree **not measured** | S |
| F2 | Log progress offered on the measure itself (it is today as a small icon with a title and aria label, `portal.js:24546`). Make it a labelled button on the phone. | Words beside icons; 44 px target | G4; nfr-budget phone rules | S |
| F3 | Keep the draft of a reading on the device if the network drops. | Patchy 3G | nfr-budget; today: not checked | M |

### Line manager (Rohit, up to 40 reports)

| # | Idea | Job | Evidence | Size |
|---|---|---|---|---|
| M1 | Approval card shows the effect: "Win 10 new accounts: 0% to 40%". Today it shows only the reading. | Decide knowing what changes | G7; story AC-6 | S-M |
| M2 | Exceptions before lists: on the team page, one line "3 people have a KRA with no objectives" and "5 readings waiting", with names. Not a table of 40. | Act on the few | Principle 5; "Needs you" pattern in ux-learnings | M |
| M3 | When Rohit creates a goal **for** Asha, the KRA list and the "N objectives so far" must be **Asha's**. | Do not mislead | G1 | M, plus a security check (ALV-580 history) |
| M4 | Beside Rohit's own objective: "2 team objectives linked". An average only at 3 or more. | See contribution, no double count | Story step 8 | S-M |
| M5 | No rating box per KPI in the review (story rule 10). Keep one place for his judgement: the feedback score. Say so on the screen. | Know where judgement goes | G8; story step 11 | S |

### HR Manager (Meena, month-end pressure)

| # | Idea | Job | Evidence | Size |
|---|---|---|---|---|
| H1 | Generation stops for people with an empty KRA and lists them: "Sales, 40% of Vikas Rao's role, has no objectives." **Fix in place:** each row links to that person's goals. Everyone else still generates. | Cure the few, not block the many | Story step 11; AC-16 | M |
| H2 | Before a cycle opens: "Templates that do not total 100%: 4 roles." The story's own kill criterion says to find out first. | See who is not ready | Story §8.3; G2 shows employees the same fault today | S-M |
| H3 | One word on each cycle: "Scored by KRA" or "Scored by item weights" (the cut-over mark, story rule 11). Say it on the cycle page and in the generation list. | Know which maths a cycle uses | Story step 12 | S |
| H4 | Desk: hide or relabel `weightage` and manager rating on goal and KPI forms for KRA cycles. | No old rule on a new screen | G14. Desk not opened. | S-M |

### CXO (phone, five minutes)

| # | Idea | Job | Evidence | Size |
|---|---|---|---|---|
| C1 | Nothing new in the first slice. If shown at all, a KRA-level figure by team, with "not updated yet" as a label, **never red**, and small groups hidden as the leader view already does (slice 012 patterns). | One number they can trust | Principle 9 (colour means something); slice 012 | not now |
| C2 | Do not show one person's overall score on any leader page. | The one-way rule | Product-context §2 | rule |

## 4. Where the idea and the screens collide (for the PM, Surbhi)

| ID | The collision | My recommendation | Owner |
|---|---|---|---|
| **D1** ⚠ DECISION | Rule 13 says the Goals page hides the overall score. The same page shows KRA scores and KRA %. The overall is then a one-line sum. UX learning P9 (a screen about a person's standing is shut by default, opened by the person) is the reason for rule 13. | Either (a) show KRA scores on Goals and **say plainly** that the overall is in the review, or (b) keep KRA scores in the review too and show only objective % on Goals. I lean (b): the Goals page tracks work, the review tracks the score. | Surbhi |
| **D2** ⚠ DECISION | Slice 176 makes "% done" required on every check-in. The new model forbids a typed % on an objective with measures. Two percentages on one card. | Label the check-in figure "Your own estimate" and the card figure "From measures". Show them side by side only in the history. Needs a look at 176's design v2 before the design starts. | Surbhi, with 176 owner |
| **D3** | KRA % beside "2 objectives" can read as a quota. | Words: "counts for", never "target" or "should have". Test on five people (Experiment). | UX |
| **D4** | A plain average means one small objective counts as much as a big one. Showing "each objective counts for 20% of your score" would fix understanding but is a derived weight, which Surbhi wanted gone. | Do not show on Goals. Show only in the review's "how this was made" table. Experiment: see if employees ask "why is my small task worth 20%". | Surbhi |
| **D5** | The guide for a report needs a new call. ALV-580 closed the "ask for any employee" hole on purpose. | New call must allow only self, the line manager chain, and HR in scope. Hand to the security engineer before the spec. | security-privacy engineer |
| **D6** | A "Needs review" or "not updated" label on one person's screen needs a place where the person who can fix it sees what to do (checklist). The employee sees "Waiting for Rohit"; Rohit needs the waiting list (M2). | Draw both in the design. | UX |

## 5. What the story already gets right (Keep)

- No weight box for the employee. Fewer numbers is the point.
- Approved readings only; "N of M updated" beside the number.
- Overall score in the review, where a person opens it on purpose.
- A cascade parent measured by its own KPIs. Nobody's work counts twice.
- Check-ins are notes. They do not score (G11, proven).

## 6. Questions the design needs answered (one line each, with why)

1. **D1 and D2 above.** They change which numbers appear on which screen.
2. **Is the review score tied to pay, increment or promotion at any tenant?** If yes, P10 applies: say so on the screen, in one plain phrase. I did not check.
3. **Do existing manager "can see" rules cover a manager of a manager?** The "team objectives linked" list says "only that manager's own reports". Not checked in code.
4. **How many live templates total 100%?** (Story §8.3.) If most do not, H2 is not optional.

## 7. Not in this slice (ideas I am not pushing)

Heat-map of KRA coverage for CXO; templates that pre-create objectives per KRA; a "what-if" slider for scores; auto-suggested objectives. None is needed to meet the story.

## 8. Subtract pass

Removed from my own first list: a "what-if" calculator, a KRA coverage dashboard for HR, per-objective derived weights on Goals, a new settings page for guide wording. Nothing else.

## 9. Learning log

Entries to add to `.claude/context/ux-learnings.md` (I have not edited that file; the lead session or the next design run should):
- **Checklist:** *when a number is hidden for a reason, check whether its parts are shown elsewhere on the page.* (D1)
- **Checklist:** *when one record is edited by two features (a typed check-in % and a measure-driven %), draw both on one card before the first review.* (D2)
- **Checklist:** *before drawing a guide that depends on "who this is for", read whether the call behind it answers for that person.* `get_my_kras` answers only for the caller. (G1)
