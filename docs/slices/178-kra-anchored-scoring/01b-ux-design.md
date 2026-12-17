---
slice: 178-kra-anchored-scoring
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-14
status: draft
inputs: [01-product-brief.md (with Surbhi's decisions of 14 Dec 2026), 01a-ux-opportunities.md, 07-devops-inputs.md section 1, ux-learnings.md, design_system.html, 176-goal-check-ins 01b]
---

# 178 KRA-anchored scoring: the screens

**Prototype v1:** `docs/slices/178-kra-anchored-scoring/prototype-v1/index.html`. One file, no server, open it in a browser. It starts as Asha on a 390 px phone, in the employee portal (ESS).
**I could not publish it as an artifact.** This run has no publish tool. The session that ran me should publish it and put the link here: `https://claude.ai/artifact/3KL9AqkNPv2QgGGiULkNT2`.
**Risk tier:** 1 (set in the brief). This design changes what a person reads about a score that may later touch pay.

**Bad news first.**
1. **Nothing here was seen on the running portal.** I read the code on `origin/dev` at `d904915fd` (fetched 14 Dec 2026) and did not log in anywhere. Every "today" statement below is what the code draws, with the function named. Prototype is what I drew. They are kept apart in every table.
2. **The HR generate message today prints employee IDs, not names** ("Skipped: EMP-0042 ... check their KPI weightages total 100%"). It is what `pfGenerateAppraisals` builds (`portal.js:25884-25896`). The fix list in this design replaces it for new-model cycles. Old cycles keep it, by your rule that old cycles do not change.
3. **One design choice leans on your word, not on the brief:** a figure is hidden while any reading under it waits for approval (decision A below). Without it the card would show a number that is about to jump.
4. **Hindi is not drawn.** The brief defers it (ALV-462), but `nfr-budget.md` section 7 asks for English and Hindi together on employee screens at launch. These two disagree. See decision D.

## 0. The worked example, in the prototype

Made-up people: Asha Verma (Sales Executive, on a phone), her manager Rohit Mehra, HR Manager Meena Kapoor. The role has two areas: **Sales 40%, Customer care 60%.** The prototype has a "Where Asha's year is" control with four steps, and every screen follows it:

| Step | What has happened | What Asha's page says |
|---|---|---|
| 1 | "Win 10 new accounts" written under Sales, two measures, no readings. Customer care empty. | "Customer care is 60% of your role. No objectives yet." The card says "No readings yet · 0 of 2 measures updated". |
| 2 (opens here) | Rohit added "Resolve tickets in 24 hours". Asha logged 8 accounts. Rohit has not answered. | "Waiting for Rohit · 0 of 2 measures updated". No percentage. |
| 3 | Rohit approved the 8. | "40% · From your measures · 1 of 2 measures updated". Rohit's card said "0% to 40%". |
| 4 | 30 demos approved. | Win 10 = 77.5%. Sales 88.75%. Customer care 70%. In her review: 40% x 88.75 + 60% x 70 = 35.5 + 42 = **77.5%, 3.88 of 5**. |

The review screen always shows step 4 (a closed cycle). A tick box shows the other case: Demos done never got a reading. Then Win 10 is 40%, Sales 70%, goal score 70%, 3.5 of 5. The numbers are worked out by the page, not typed in, so they cannot disagree.

## 1. Frame

**Who, when, where, what:** Asha, on a shared phone between tasks, wants to know what counts toward her review and add a measure in under a minute. Rohit, between meetings, wants to approve a reading knowing what it changes. Meena, at month end, wants to generate reviews for 200 people and fix only the few that cannot be.

**Served:** Employee (primary), Line manager, HR Manager. **Left out on purpose:** CXO (the brief says nothing changes for him), frontline-supervisor-specific screens, Hindi.

**Three-persona check:**

| Persona | What changes |
|---|---|
| Employee | Gets the guide, the card with one figure, "Waiting for Rohit" instead of 0%, a written sum in the review. Cannot type a percentage on a measured objective. |
| HR Manager | Gets a fix list at generation, with a link on every row, instead of employee IDs. Decides on waiting readings and role changes. |
| CXO | Nothing. No leader page shows one person's goal score (brief D1). Not drawn. |

**One-way rule:** I checked every screen against "never improve a manager's convenience by degrading an employee's". The only place a manager gains and an employee could lose is a slow approval. That is why the card says "Waiting for Rohit" and not 0%, and why HR sees waiting readings before reviews are made.

## 2. Evidence

**Read, not run.** Source: `origin/dev` `d904915fd`, files copied with `git show` into a scratch folder. No login, no tenant, no screenshot of the real portal, no measurement of the real phone layout. Prototype was looked at once in headless Chrome at 430 px and 1300 px. Screenshots were kept in the scratch folder, not in the repo.

| Today (what the code draws) | Source |
|---|---|
| The goal form's Key Result Area is a plain list, "Title (40%)", filled once when the form opens, for the caller only | `gpLoadKras`, `portal.js:21312` |
| Each objective row shows its own %, a bar, and "Check in" and "Past check-ins" buttons for the owner. The KRA is not on the row | `tvGoalRow`, `portal.js:24465` |
| Each KPI row says "weight 60%" and has a small log icon | `tvKpiRow`, `portal.js:24514` |
| The KPI form asks person, cycle, linked objective, name, target, **Weightage %**, unit, direction, category | `growth-modals.html:815-885` |
| A progress approval card says "Goal: name · Value: 8" with Approve and Reject, no effect line | `renderProgressApprovals`, `portal.js:17513` |
| HR generate is a cycle picker, one button, one message line, and skipped IDs | `pfGenerateAppraisals`, `portal.js:25884` |
| The review lists each KPI with "weight", a self-rating, the manager's rating and a % | `prRenderKpi`/`prRenderListGoals`, `portal.js:~26955-27004` |
| The appraisal screen has a table called "KPI Performance" | `portal.js:22220` |

Surfaces searched for "overall goal score on Goals or a leader page": the Goals tree (`tvGoalRow`, `tvKpiRow`), the approvals list, and the appraisal screen. I did not search the CXO pages in code in this run; the brief says none shows one person's overall score and I rely on it.

## 3. Benchmark

Not repeated. It is in `01a` section 2 and the brief section 3, all search summaries, none opened pages, no trial accounts. **What I take from it:** equal or plain-average defaults are common; I found no product that shows an employee a written sum. **Deliberately not copied:** Keka "sum" mode, "Skip Rating", soft warnings that save while totals are wrong, child-to-parent roll-up, and a weight box for the employee.

## 4. Findings the design answers

Severity uses P0 to P4. None is P0. Impact is High, Medium or Low.

| ID | Where | Finding | Impact | Kind | Severity | Evidence |
|---|---|---|---|---|---|---|
| KG1 | Create goal | A manager picking a report sees his own areas | High | Fix | P1 (wrong data, and a privacy edge: D5) | `gpLoadKras`, `kra_api.get_my_kras` answers the caller only |
| KG2 | Create goal | A list that defaults to "None" lets people skip the area, and under the new rule a goal with no area counts nowhere | Medium | Improve | P2 | `gpLoadKras` sets `- None -` |
| GP1 | Goals card | One objective shows its own %, which will come from measures, and no KRA | High | Improve | P2 | `tvGoalRow` |
| GP2 | Goals card | A waiting reading would show 0% | High | New | P2 (feels like blame, brief P-2) | design |
| MF1 | Add a measure | Nine questions, a weight box, and the person, cycle and objective are asked again | High | Fix | P2 | `growth-modals.html:815-885` |
| MF2 | Objective drawer | Manager or HR can type a progress value on an objective that has measures | Medium | Fix | P2 | `goals_api.py:919-925` (from `01a` G6) |
| AP1 | Approvals | The card does not say what approving changes | High | Improve | P2 | `renderProgressApprovals` |
| HG1 | Generation | A person with a problem is a bare ID in one message; no link to the fix | High | Fix | P2 | `pfGenerateAppraisals` |
| RV1 | Review | No written sum; three numbers per KPI | High | New | P2 | `prRenderKpi` |
| CH1 | Check-ins | "% done" and the measure % sit on one objective with no explanation | Medium | Improve | P3 | slice 176 field list |
| OC1 | Old cycles | Must look and score exactly as before | High | **Keep** | P1 if it changes | brief OPS-1 |
| K1 | Role and KRAs card | Read-only, explains the role, says "Your scores are not shown here" | Low | **Keep** | | `portal.js:17194` |

## 5. The three biggest decisions

1. **One rule for every figure, at every level.** A percentage is shown only when something under it is approved and nothing under it is waiting. If a reading waits, the line says "Waiting for Rohit" and "0 of 2 measures updated", in plain grey with a clock and words, not red. If nothing has been logged, it says "No readings yet". Never 0% on a card (brief P-2, P-4). The sum in the review is the only place a missing reading is written as 0%, and it says so in words: "no approved reading, counts 0%".
2. **HR sees one ready-check list before pressing Generate, in two groups.** "Fix first" cannot be generated until fixed (empty area, template not 100%, goal under an area not on the role). "Your decision" is for waiting readings and role changes: fix it, or generate anyway after a plain sentence saying what that costs the person. Everyone else is generated by one button. Each row has its link. This is the answer to "cure the few, not block the many".
3. **The area guide is a radio list that reloads for the person the goal is for, with nothing pre-picked.** A phone's native drop-down cannot show a second line ("2 objectives so far") and hides the other areas. The guide's whole job is to show all areas at once. **Rung on the ladder:** customisation of an existing form (rung 3). A standard select fails here for the reason given. The list has 44 px rows and a "No area" row that says "Counts nowhere in the review".

## 6. Flows and every state

Happy path is the worked example. Unhappy paths, each drawn in the prototype unless it says "not drawn":

| Screen | State | What the person sees (exact words) |
|---|---|---|
| Goals | Empty area | "Customer care is 60% of your role. No objectives yet." + button **Add an objective**. Plain, dashed border, no colour. |
| Goals | Waiting | Chip "Waiting for Rohit", line "0 of 2 measures updated". |
| Goals | No readings | Chip "No readings yet", line "0 of 2 measures updated". |
| Goals | Rejected reading | Under the measure: "Rohit did not approve the last reading, so it does not count. Log a new one." (`rej` flag in prototype) |
| Goals | Goal with no area | Chip "No area", "**Counts nowhere in your review.** No Key Result Area is chosen." + **Choose an area**. |
| Goals | Goal under an area not on the role | Chip with the area name, "**Counts nowhere in your review.** Retail Ops is not an area on your Sales Executive role. HR will see this before reviews are made." Same first sentence as "no area", as the brief asks. |
| Create goal | Loading | Two grey placeholder rows and "Loading your areas...". |
| Create goal | Failed | "Could not load your areas. You can still save the goal and choose the area later." + **Try again**. Never blocks saving (same as today's code comment in `gpLoadKras`). |
| Create goal for a report | Allowed (D5 yes) | Heading line "Asha Verma's areas (Sales Executive)". Changing "Goal for" reloads the list and clears the choice. |
| Create goal for a report | Refused (D5 no) | Lock icon, "Asha Verma's Key Result Areas are not shown to you here. Save the goal now. Asha or HR can choose its area. Until then it counts nowhere." Rohit's own areas are never shown under her name. |
| Create goal | No area picked | Error under the list: "Pick the area it belongs to, or choose No area." |
| Add a measure | Missing name or target | "Say what you count." / "Give a target above 0." |
| Approvals | Empty | "Nothing is waiting for you" + "When someone logs a reading on a measure, it shows here with what your answer will change." |
| Review | Shut (employee) | "Your goal score" + "It is made from the readings Rohit approved, area by area. Open it when you want to see it." + **Open my goal score**. |
| Generation | Loading / failed | Three grey rows, "Checking who is ready..." / "**Could not check this cycle.** Nothing was created." + **Try again**. |
| Generation | After Generate | "208 reviews created. The people below are not in yet. Fix them, then press Check again." |
| Not drawn | Offline mid-measure, Rohit away, a leaver, 400 reports | Rules in section 11 and the BA list. |

**A team of 400, a long name:** the generation list is paged by the server, 25 at a time, and the line under it says so. The waiting-readings row is one row per manager (names listed, up to 3, then "and 37 more"), never one row per reading.

## 7. Screen by screen, the real words

Everything English. Hindi is not drafted (decision D).

### 7.1 Goals page (ESS, Asha). Prototype: "Asha · Goals page"
- Page title **Goals**. Top card: **"Your goal score is in your review."** / "This page shows where each objective stands." Buttons right, one line: **Open my review**, **+ New objective**.
- Group header per area: **Sales** · "counts for 40% of your role" · the area's figure on the right (same one rule). "Counts for", never "target" or "should have" (brief P-1).
- Objective card, phone and desktop the same: chip with the area name, objective name, then one figure with "From your measures · 1 of 2 measures updated" beside it. The label "From your measures" shows only when a number is shown. A thin bar sits under the figure.
- One line under: "2 measures" (a button that opens or shuts them) on the left, **+ Add a measure** on the right, same line.
- Open measure row: name, "8 of 10 accounts · 80%" and "Approved by Rohit Mehra, 12 Dec" (the evidence), or "8 accounts sent to Rohit. Not counted until he approves.", and on the right **Log a reading** (a worded button, 44 px on the phone, not an icon).
- One sentence under the measures: "Progress comes from your measures. To change it, log a reading." This replaces the typed-progress box for any objective that has measures (MF2).
- Footer right: **Past check-ins**, **Check in** (slice 176, unchanged except the label, 7.6).
- **Each objective does not show "counts for N%"** (decision D4). The KRA figure stays on this page (decision D1).
- The Role and KRAs card on Profile (K1) is untouched.

### 7.2 Create goal with the guide. Prototype: "Asha · Create goal with the area guide", "Rohit · Create goal for Asha"
Fields I redrew: **Goal for**, **Goal name**, **Key Result Area**. The other fields are asked as today and are not redrawn. There is no weight box.
- Area section line: "Your areas (Sales Executive). "Counts for" is how much of the role an area is worth. It is a guide, not a target."
- Each row: **Sales** · counts for 40% / "2 objectives so far" or "No objectives yet". Last row **No area** / "Counts nowhere in the review".
- Nothing is pre-picked. This changes today's default of "- None -". ⚠ It is my recommendation, small and reversible; say if you want the old default.
- Footer right: **Cancel**, **Create goal**. After it: "Goal created. Add a measure to start." (employee) or "Goal created for Divya Rao. They are told." (manager).
- Also: the old "Weightages total 90%, not 100%" hint to the employee (`gpLoadKras`) goes. A template fault is HR's to fix, and the fault now lands in HR's generation list. That is the only sentence I removed from today's form.

### 7.3 Add a measure. Prototype: "Asha · Add a measure"
Title **Add a measure**. First line: "For **Win 10 new accounts** · Sales. The person and cycle are already filled in."
Questions, three answers: **What do you count?** (name) · **Target** with **Unit** beside it (default Number) · **Better when** (Higher is better / Lower is better). A line: "Progress is each approved reading against this target, and it counts up to 100%. Only readings your manager approves count." Footer right: **Cancel**, **Add measure**. After: "Measure added. Log a reading when you have one."
**Dropped from today's form:** Weightage %, person, cycle, linked objective, category. Category needs a default (question 3).
The "+ New > KPI" menu entry stays, and opens the same form with one extra first field, **Objective**. One form, two doors.

### 7.4 Approval card (Rohit). Prototype: "Rohit · Approvals"
One row: initials, **Asha Verma**, "New accounts signed · 8 accounts · 12 Dec". Under it, bold: **"Win 10 new accounts: 0% to 40%"** and a **Why?** link that opens one line: "New accounts signed 8 of 10 = 80%. Demos done has no approved reading, so it counts 0%. (80 + 0) / 2 = 40." **Reject** and **Approve** sit right-aligned on the same line as the facts (Surbhi's compact rule, 6 Dec). The decision is made on the row, not in a pop-up.
Above the list: "Asha sees "Waiting for Rohit" until you answer. HR sees waiting readings before reviews are made." This says the consequence in plain words and does not scold.
Approve: "Approved. It now counts. Asha sees the new figure." Reject: "Rejected. It does not count. Asha sees that." Whether Reject takes a reason is open (question 4).

### 7.5 The review. Prototype: "Asha · My review (shut / opened)", "Rohit · Review he opens"
- **Employee: shut by default (P9).** Card with a lock, "Your goal score", the sentence in section 6, button **Open my goal score**. When shut it shows no number and no warning colour. The person opens it; **Hide** shuts it.
- **Open:** big **77.5%** with "= 3.88 of 5". A three-column table, readable at 390 px and at 200% zoom: **Area / Your figure / Adds**. Sales, counts for 40%, 88.75%, 35.5. Customer care, counts for 60%, 70%, 42. A total row: Goal score 77.5%.
- The sum, written once: "40% x 88.75 + 60% x 70 = 35.5 + 42 = **77.5%**. 77.5% of 5 is **3.88**."
- **How each figure was made**, one fold per area (native `details`, keyboard and screen-reader ready): "Every objective in an area counts the same. 2 objectives: (77.5 + 100) / 2 = 88.75." Then each objective, then each measure: "New accounts signed: 8 of 10 = 80%". A measure over target reads "65 of 50 = 100% (counted as 100%)". A measure with no reading reads "no approved reading, counts 0%". This is the only place "each objective counts the same" is said (decision D4).
- Line: "Only readings Rohit approved count. Check-in estimates are notes and do not change this score."
- Line: "The rest of the review (manager feedback and attendance) is shown below as today." Not redrawn.
- **Manager:** the same sum, open, no shut state, plus one line: "You no longer type a rating on each measure. Your judgement is in the readings you approve and in your feedback score, below." (brief P-5).
- **One number format everywhere: up to two decimals, no trailing zeros** (88.75%, 70%, 77.5%). Goals and review then always agree. If Goals rounded to 89%, the review would look like a different number.
- ⚠ COMPLIANCE (brief item 8, decision C below): if this score feeds pay, increment or promotion at any tenant, a one-phrase line must go on this screen (learning P10). I have not drawn it because I do not know the answer.

### 7.6 Check-in history. Prototype: "Asha · Check-in history"
Top, two cells side by side: **Your own estimate · latest, 8 Dec: 80%** ("A note from you. It does not change your score.") and **From your measures · today: Waiting for Rohit** (or the number) ("Only readings Rohit approved. This is what your score uses."). Under them: "They can differ, for example when a measure has no approved reading yet. Neither one is wrong." Then the history lines of slice 176 as they are, each showing "Your own estimate 80%".
Side by side **only here** (brief D2). The check-in form's "% done" is renamed **Your own estimate** and stays required (176 unchanged otherwise). Today's measure figure is shown, not a figure frozen on the day of each check-in, because I do not know that one is stored (question 5).

### 7.7 HR generation (ESS, Meena). Prototype: "Meena · Generate reviews"
- Cycle picker. Each option ends with a plain label: **Scored by KRA** or **Scored by item weights** (H3).
- Three tiles: "214 people in this cycle", "208 ready, will be created", "6 need you first".
- **Fix first** · "Cannot be generated until fixed". One row per problem, link on the right:
  - "**Vikas Rao** (Sales Executive): Sales, 40% of the role, has no objectives." **Open Vikas's goals**
  - "**Sales Executive template** totals 90%, not 100%. 12 people on it are not generated." **Open the template in Desk** (the one Desk-only step; the template is an Appraisal Template)
  - "**Imran Khan** (Sales Executive): the goal Run the Diwali window display is under Retail Ops, which is not on his role. It would count nowhere." **Open the goal**
- **Your decision** · "Fix it, or generate anyway". Two buttons on the row, right-aligned:
  - Role change: "**Sunita Das** moved from Sales Executive to Store Manager on 1 Nov. 2 objectives are under areas the new role does not have." **Open Sunita's goals** · **Generate with the Store Manager role**
  - Waiting readings, one row per manager: "**Rohit Mehra** has 5 readings waiting, from 3 people: Asha Verma, Divya Rao, Sam Thomas." **Generate for these 3 anyway**
  - "Generate anyway" opens a confirm line inside the row (no pop-up): the cost in bold, "This cannot be changed here afterwards.", **Cancel**, **Generate anyway**. Costs: "The 2 objectives will count nowhere in her review." / "Their 5 waiting readings count 0% in the review until Rohit approves them."
- Primary button, bottom right: **Generate 208 reviews**. After it: "208 reviews created." and the button becomes **Check again**.
- **Old cycle:** the picker shows "Scored by item weights". The page says "This cycle keeps the rules it started with. Generating works as it did before this release. Nothing here has changed." and the same button and message as today. A link shows how an old review reads.

### 7.8 An old cycle's review. Prototype: "Asha · An old cycle's review"
The label **Scored by item weights** and the line "This cycle started before KRA scoring, so it keeps the item weights it started with. Nothing here has changed." Then the old table: item, weight, result, weights adding to 100%. No sum, no "From your measures". It is not shut: shutting it would change an old screen, and "unchanged" is your rule. (P9 on old reviews is a separate question, not in this slice.)

### 7.9 Desk, words only (H4). Not drawn
One description line under `weightage` on Individual Goal and KPI, and under `manager_rating` on KPI: **"Used only by cycles scored by item weights. Cycles scored by KRA ignore this."** Today these say the old rule (`01a` G14, read in JSON, Desk not opened).

## 8. Privacy, who sees what

| Screen | Who | The least they need |
|---|---|---|
| Area guide for self | the person | own areas, counts |
| Area guide for a report (D5) | the manager chain, HR in scope | area names, %, a count of objectives. **Nothing else** (no scores, no goal names). Refusal fallback drawn. |
| Review sum | the person; the manager and HR in the review they already open | no leader page shows it |
| Approvals effect line | the approving manager | only that objective's figures |
| HR generation list | HR in scope | names and a plain reason. No scores. |

The generation list names people with a plain, non-judging reason ("has no objectives"). It shows no figure and no rating. Waiting-readings rows name the people so HR can chase the right manager. **Small groups:** not applicable, nothing aggregated. No screenshot with real data is stored in the repo.

## 9. Accessibility (WCAG 2.2 AA, nfr-budget section 7) and phone numbers

- Every input has a label; radio rows are real radios in a `fieldset` with a `legend`; the review fold is a native `details`.
- Dialogs have `role="dialog"`, `aria-modal`, a labelled close button and close on Escape. **Focus is not moved into the dialog and not returned on close in the prototype** (it was not built). The engineer must do both. P2 if missed.
- Colour is never the only signal: "Waiting for Rohit" has a clock and words; "No readings yet" has words. No red anywhere except an input error line. Waiting is grey (principle 9).
- Taps on the phone: 44 px on buttons, radios, fold headers and the measure toggle. Field text 16 px on the phone. **I did not measure the prototype with a script; I set the sizes in CSS and looked once.** Measuring is the test engineer's job.
- 200% zoom: the prototype has a "Desktop at 200% zoom (640 px)" view that uses the phone layout. I looked at the phone and desktop layouts once. **I did not open the 640 px view.**
- Performance (nfr-budget section 2): the Goals page and area guide must show a skeleton within 300 ms and finish within 2.5 s on a 3G profile; the guide call counts as one read. The 1,000-person generate is the one expensive thing. The ready-check must read templates and per-area counts once, before any loop (DevOps OPS-4), or its first screen will not load in time.
- Network drops: a reading that fails to send must stay on screen as typed with "Not sent yet. Try again." The existing Log progress form is not redrawn; I did not read how it handles a lost connection (not checked).

## 10. Heuristics, quickly
Visibility: waiting and no-reading are named. Match to real world: "counts for", "Better when". Control: Cancel everywhere, Hide on the review. Consistency: one figure rule, one number format, "Counts nowhere" same first words for two causes. Error prevention: area must be chosen or "No area". Recognition: fix links are on the row. Minimalist: one figure per card. Help: "Why?" on approvals, the written sum in the review.

## 11. Usability test plan (High impact: the area guide and the approval line)
Five people, two of them on a phone only. Tasks: (1) add an objective and a measure with a target of 40; (2) say what "counts for 40%" means; (3) say why a card says "Waiting for Rohit"; (4) Rohit: approve and say what changed. **Success:** task 1 under one minute with no help; at least 4 of 5 say "counts for" is a guide, not a quota; all 5 can say who they are waiting on. **What would change the design:** if two people read "counts for 40%" as a target, the guide drops the percentage and keeps the name and the count only (brief P-1).

## 12. Decisions ⚠
| # | Decision | My recommendation | Owner |
|---|---|---|---|
| ⚠ DECISION A | **Hide a figure while any reading under it waits** (instead of showing the approved part as a number). | Hide. A number about to jump invites a "why did it change" call, and it would hide a 0 inside an average. | Surbhi |
| ⚠ DECISION B | **Waiting readings and role changes hold a person until HR fixes it or chooses "Generate anyway".** Your brief says the list shows them; it does not say whether they stop generation. | Hold, with the override and its plain cost. Without the override a manager on leave blocks 40 reports. Without the hold, 40 reports silently score 0 on a reading that was only waiting. | Surbhi |
| ⚠ DECISION C (⚠ COMPLIANCE) | Is the goal score tied to pay, increment or promotion at any tenant? If yes, one phrase goes on the review (P10). | Answer before the spec. Blocks main, not the build (as in the brief). | Surbhi, counsel |
| ⚠ DECISION D | **Hindi.** Brief: later. `nfr-budget.md` section 7: English and Hindi together on employee screens. | Follow the brief, and record that the NFR is not met on this slice. | Surbhi |
| ⚠ DECISION E | **If security refuses the manager's area guide (D5),** the fallback wording in section 6 is "Asha or HR can choose its area. Until then it counts nowhere." This promises that an employee or HR can set the area later. | Confirm the later edit exists. | Security engineer, then BA |

Decided by me, reversible, say if you disagree: nothing pre-picked in the area list; up to two decimals everywhere; "Counts nowhere in your review" for both causes; no percentage on an objective for "how much it counts" outside the review.

## 13. What the business analyst must turn into acceptance criteria
Every row maps to a screen the prototype draws (parity table). Rows are PT-1 to PT-26. Prototype review controls, the Sample tag and the invented people are not part of the product.

| PT | Screen, state or rule (prototype) | Needs a test that... |
|---|---|---|
| 1 | Goals: area group header "counts for N% of your role" with the area figure | shows the figure by the one rule |
| 2 | Quiet line for an empty area + **Add an objective** | appears only for an area with no objective; no colour |
| 3 | Card: chip, name, figure, "From your measures", "N of M measures updated" | label shows only with a number |
| 4 | "Waiting for Rohit" chip, never 0% | any waiting reading below hides the number at every level |
| 5 | "No readings yet" | nothing approved, nothing waiting |
| 6 | "Rejected" line on a measure | after a reject, the measure counts 0 and says so |
| 7 | "+ Add a measure" inside the objective | opens the form with objective and cycle filled in |
| 8 | Measure form: 3 answers, no weight, no category | server refuses a typed weight; target above 0 |
| 9 | Typed-progress box gone on an objective with measures; the one sentence | server refuses a typed % on a measured objective |
| 10 | Goal with no area, goal under an area not on the role: "Counts nowhere in your review." | card and generation list agree |
| 11 | Area guide: radio list, counts, "No area", nothing pre-picked | needs a choice or "No area" |
| 12 | Guide reloads for "Goal for" | a manager never sees his own areas under a report's name |
| 13 | Guide loading and failed states; goal still saves | |
| 14 | Guide refused (D5) fallback | |
| 15 | Approval card effect line "0% to 40%" and **Why?** line | the numbers equal what Approve then produces |
| 16 | Approve and Reject on the same line as the facts | |
| 17 | Approvals empty state | |
| 18 | Review shut by default for the employee; **Open my goal score**, **Hide** | no number in the page source while shut |
| 19 | Review sum table and the written sum, 2-decimal format | the sum equals the stored score; 77.5% = 3.88 of 5 |
| 20 | Per-area fold: plain average, cap at 100%, "no approved reading, counts 0%" | |
| 21 | Manager review line (P-5); no per-measure rating box | |
| 22 | Check-in history: "Your own estimate" beside "From your measures"; form label renamed | check-ins never reach the score (extends 176 `test_ac85`) |
| 23 | HR ready-check: three tiles, Fix first, Your decision, links on every row | each of the five refusal causes appears; everyone else is generated |
| 24 | Generate anyway: inline confirm with the cost; Check again | |
| 25 | Cycle label "Scored by KRA" / "Scored by item weights"; old cycle page and message unchanged | a migrate test: old cycle and submitted appraisal unchanged |
| 26 | Old cycle's review as today | |

Also (not in the prototype): Desk description lines (7.9); the hourly job skips measured objectives (brief OPS-1).

## 14. Not in this slice (for you to decide later)
Team page "3 people with an empty area" for managers; a "team objectives linked" line; offline draft of a reading; a reminder button for HR to nudge Rohit; Hindi wording; shutting old reviews (P9).

## 15. Subtract pass
**Removed from my own first plan:** a separate "preview a review" screen for HR; a reminder button on waiting rows; a "what if" switch in the review (kept only as a review control in the prototype); a Hindi draft; a per-objective "counts for N%" chip on Goals; a snapshot of the measure figure on each check-in; a drawn Rohit team page. **Kept only because the requirement needs it:** the "Generate anyway" override (without it one absent manager blocks a team), the cycle label chip.

## Open questions
1. **BA/engineer:** does an open review re-read measure percentages when a reading is approved later? The "Generate anyway" cost sentence ("count 0% until Rohit approves them") assumes it does, and the line changes if it does not.
2. **BA:** what counts for an objective that has no measures yet (old typed progress, or nothing)? The prototype only shows objectives with measures or with no area.
3. **BA:** who reads the KPI `category` field? The measure form drops it and the server needs a default.
4. **BA:** does Reject take a reason? The flowchart says "Asha is told why". The prototype uses the one-tap reject of today.
5. **Engineer:** is the measure % stored on each check-in day? If yes, history can show it per line; if no, it shows today's figure only (as drawn).
6. **BA:** where can HR open a manager's waiting readings? The waiting row has no link because I found none I could name (not searched beyond the portal file).
7. **Surbhi:** decisions A to E.
8. **BA:** the goal form still asks "Target Value" on an objective that now takes its progress from measures. Is that field still needed?

## Assumptions
- `[ASSUMPTION]` `d904915fd` is still current for the code facts above. I fetched `origin/dev` at the start of this run and did not check again.
- `[ASSUMPTION]` A manager can see the HR "Open the goal" targets for goals of people in scope, as today.
- `[ASSUMPTION]` Five areas or fewer on a role. With ten, the radio list scrolls; the guide still works.
- `[ASSUMPTION]` Pay is not tied to the review score at any tenant until Surbhi says (decision C).

## Handoff note
To the business analyst: the prototype is the contract, so build the parity table from section 13, not from this prose. The three places most likely to be built wrong are the one rule for a figure (any waiting reading below hides the number at every level, including the area header), the shut review (the number must not be in the page until the person opens it), and the generation groups (five causes, two groups, only the second has an override). Do not lose "Counts nowhere in your review" as the shared first sentence. Security must answer D5 before the spec; the fallback screen is drawn. I did not run the real portal; check the "today" column against a running page before the spec is signed. I do not disagree with the brief, with two flags: decision B (it is silent on whether waiting readings stop generation) and decision D (the brief and the NFR file disagree on Hindi).

---

## Surbhi's decision on the design (14 Dec 2026: "go with the design")

prototype-v1 is agreed as drawn. That covers ⚠ DECISION A: a figure is hidden while any reading under it waits, never a partial number. It covers B: waiting readings and role changes hold a person from generation, with a per-row "Generate anyway" that first states its cost. It covers D: no Hindi in this slice, a recorded gap against nfr-budget.md section 7. C (pay/promotion link) stays with Surbhi and counsel and blocks main, not the build. E goes to the security engineer and the business analyst.
