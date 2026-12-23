---
slice: 194-absent-without-leave-tile
ticket: ALV-750
artifact: 01-product-brief
author: hrms-product-manager
date: 2026-12-21
status: draft, waiting for Surbhi (build, change or drop)
inputs: [01a-ux-opportunities.md, 07-devops-inputs.md §1]
risk tier: 1 (it names people, it is scoped by reporting line and company, it reads attendance)
---

# Brief 194: "Absent without leave" on Home, and a Home that does not bury it

**Bad news first.**
1. **I could not run `git rev-list --left-right --count dev...origin/dev`** (no shell). The worktree was cut from `origin/dev` 8d4f780c today, so I treat it as current. Not checked by me.
2. **I did not count real cases.** Nobody has counted how many people at DTC, Grace or PPJ have 7 or more Absent days. If the answer is "none", the tile never shows. One read-only count on a copy answers it, before any build (Step 0 below).
3. **The list can accuse the wrong person.** DTC had 429 worked days stored as Absent (ALV-573). Section 5 says how the tile avoids that. If it cannot, kill it.

Labels: **proven** = I read it in this worktree. **inferred** = worked out, not seen on a screen. **not checked** = I did not look. **proxy** = a judgement, no survey.

## 1. Job to be done

Her words (21 Dec 2026): *"add a tile on HR and the manager home page to notify to list those employees who regularly absent for at least 7 days, without leave application."* And: *"improve the page design such that critical information like above doesn't go hidden due to large scroller down the page."*

One sentence: **As an HR Manager or a line manager, when I open Home, I want to see who has been away 7 or more days with no leave on record, without scrolling or opening another screen, so I can ask what happened before payroll closes.**

- **Persona served first:** HR Manager (company) and line manager (direct reports).
- **HR Manager and manager** change: they see a new tile. **CXO** changes nothing (section 7). **The absent employee** gets one plain line on their own Home (the one-way rule, section 6).

Her two lists, shown separately:
- **List A:** absent 7 or more working days **in a row**, no leave application.
- **List B:** absent 7 or more working days **this calendar month** (in a row or not), no leave application.

## 2. What she sees: a worked example (made-up people)

Ritu Sharma manages a team of 18. She opens Home on **Wed 16 Dec**. Her team works Monday to Saturday. Sunday is the weekly off.

| Person | What the records say | On the tile? |
|---|---|---|
| **Anil Kumar** | Absent Tue 8 to Sat 12, Sunday off, Absent Mon 14 and Tue 15 Dec. No leave, no punches. | **List A**: "7 working days in a row, 8 to 15 Dec". The Sunday does not break his run. |
| **Suresh Patel** | Absent 8 days spread over the month. No leave. | **List B**: "8 working days this month". |
| **Meena Rao** | Absent 7 days, but she applied leave for 4 of them. | **No.** Leave days do not count, so she has 3 absent days. |
| **Dev Singh** | Absent 8 days. Applied leave, still waiting for Ritu's decision. | **No.** A waiting application counts as applied (Q1). Her own Pending list already asks her to decide it. |
| **Kavita Das** | Stored Absent for 7 days, but there are punches on 5 of them. | **No.** Any punch that day removes it. A data fault, not an absence. |

What Ritu sees, directly above "Pending for you":

> **Absent without leave** · up to 15 Dec · your direct reports only
> **7 or more working days in a row** · 1 person
> Anil Kumar · 7 working days · 8 to 15 Dec
> **7 or more working days this month** · 1 person
> Suresh Patel · 8 working days
> Marked absent. No leave application on record.

Anil's own Home shows one quiet line: *"You were marked absent 7 working days (8 to 15 Dec). No leave application on record. If you were on leave, apply here."*

## 3. How it flows (plain words; branches marked OPEN are questions for her)

```mermaid
flowchart TD
  A[Morning: a manager or HR person opens Home] --> B{Is anyone in my group marked absent for 7 or more working days, with no leave application?}
  B -- No, and I am a manager --> C[Tile is not shown. Home looks as it does today]
  B -- No, and I am HR --> D[HR sees: No one. Checked up to yesterday]
  B -- The check could not run --> E[Tile says: Could not check. Try again. It never says No one]
  B -- Yes --> F[Tile lists the people in two groups: in a row, and this month]
  F --> G[Each name shows days and dates. First 3 shown, See all for the rest]
  G --> H[Tap a name: manager opens the existing fix-the-day screen, HR opens the person's month]
  H --> I{What happened to that person?}
  I -- They had worked, the record is wrong --> J[Day is fixed, name leaves the list at once]
  I -- They applied for leave --> K[Leave days stop counting, name leaves the list]
  I -- They came back --> L[Run ends, name leaves list A. List B keeps them until the month ends]
  I -- Still absent, no answer --> M[Name stays. No email, no ranking, no label like AWOL]
  K -.-> N{OPEN Q2: leave cannot be filed for last month or past the 5-day unpaid cap at a rule-set company}
  N -- Employee cannot clear it --> O[Only HR can fix it. The employee line says Ask HR]
  B -.-> P{OPEN Q1: leave application still waiting}
  P -- Waiting counts as applied, recommended --> C
  P -- Waiting counts as absent --> F
```

Every "no" here has an answer except the two OPEN boxes (Q1 and Q2).

## 4. Current pain and what already exists

- **Pain, as a story (no data):** Anil is gone 7 days. His manager finds out at month end, when attendance is closed. HR finds out when payroll asks. Today nothing on Home mentions absence or held days (`home.html`, ten blocks; proven in 01a section 3).
- **Already there (proven, 01a section 2.1):** the manager's "Absent days" list for direct reports (`held_team.py:345-403`), which looks at Absent days to **fix** them but does not ask about leave or count runs. Attendance Insights counts Absent per person for a range (`attendance_analytics.py:316-376`), no run length, no leave test. Frappe HR standard: my grep of `hrms/hrms` for "consecutive" and "absent_days" found no attendance report that does this (inferred; I did not open every report).
- **Rung on the cost ladder: new code that reads existing records.** Already there and configuration were rejected because nothing answers "7 in a row with no leave application". New DocType, stored count, nightly job and cache were rejected (DevOps OPS-1: a stored list goes stale at every reprocess or regularisation). **One whitelisted call, two lists, computed when asked.**

## 5. What counts as "absent without leave" (my recommended rules)

These are recommendations. The business analyst writes them as acceptance criteria. Anything marked **Q** is for Surbhi.

| Case | Rule | Basis |
|---|---|---|
| Stored status Absent | Counts | `attendance_analytics.py:367` (proven) |
| **Held day**, **Half Day**, **On Leave** | Never counts as absent. A Held day does not break a run either, and is not added to it. It stays on its own existing list | held-day rule, 01a 2.2 |
| **Any punch that day** | Never absent. This is the cheap guard against ALV-573 and wrong-shift faults | memory "one punch = present"; 01a 2.3 |
| Leave application **Approved** or **Open** (waiting) covering the day | Counts as applied. Breaks a run | Q1 |
| Leave application **Rejected** or **Cancelled** | Counts as absent | statuses are Open, Approved, Rejected, Cancelled (`leave_application.json:179`, proven) |
| Open attendance request or punch fix for the day | Does not count while open | `held_team.py:366-383` |
| **Weekly off and holiday** | Not counted, and do **not** break a run. Use the **employee's own** holiday list, never a site-wide one | `time_api.py:166-199`; Ambala Monday fault (ALV-354) |
| **Doubtful day** (95% or more of a branch Absent) | Not counted | `data_review.py:33-34` |
| Before joining or after relieving date | Not counted | 01a 2.2 (not checked in code) |
| Today | Not counted. Data is "up to yesterday" | inferred |
| "In a row" | Working days for that employee. Eight calendar days can be seven working days (the Anil example) | DevOps red flag 2 default |
| List A means a run that is **still going** (includes the last processed working day) | A person who came back leaves A at once. List B keeps their month | **Q3** |
| A person in A is not repeated in B | B shows "this month, not already above" | 01a D9 |

The tile **never shows a reason** for absence (the Home inbox forbids one, `inbox_api.py:109-122`). Words are "Marked absent. No leave application on record." Never "AWOL", "absconding" or "unauthorised". It does not rank. Sort: longest run, then name. Days are shown as a plain fact, with no red scale.

## 6. Competitive headline

| Capability | Zoho People | Keka | greytHR | Frappe HR | Us |
|---|---|---|---|---|---|
| Flags unexplained absence | Absent Scheduler: email employee and manager, up to 10 days (read 21 Dec 2026) | "No show" report and dashboard count (read 21 Dec 2026) | Absent Report, shows days with leave pending (read 21 Dec 2026) | no report found (inferred) | Tile on Home |
| Where the manager sees it | Email | Dashboard and report | Report | none | **First screen** |
| Tells the employee | Yes, by email | not found | not found | no | One line on their own Home, no email |
| Treats weekly offs | not found | Can count adjacent offs for penalties | Converts offs to Absent after N days | n/a | Offs neither count nor break a run |

Sources are in 01a section 2.8. Workday, Darwinbox, BambooHR and Rippling: not opened, `[recall — verify]`. **Headline:** the market answer is a scheduled email plus a report. In what I read, none puts a named list on the home screen.

**What we will NOT copy, and why it is better for our user:**
- **Zoho's auto-convert of absence to leave without approval.** It changes pay and balances with nobody deciding.
- **greytHR's conversion of weekly offs to Absent.** It turns a rest day into a pay problem.
- **A daily email or push.** DTC logins have no mailbox (memory, not re-read). Our rule is one standing notice, not a nag.
- **Any "AWOL" label, a ranking of absentees, or a setting for the number 7.** She gave 7.

## 7. Kano class and demand

- **Class: proxy, not surveyed.** The capability "flag long unexplained absence" is **Must-be / Performance (proxy)**: all three competitors I read ship some form of it. Putting it on the **first screen** as a named list is **Attractive (proxy)**: I found none that does. The "named on a front page" part also carries **Reverse** risk for the person named, which is why the employee line is in the slice.
- **Demand evidence:** **seen: one source**, Surbhi's own request on 21 Dec 2026. No customer ticket, demo note or lost deal found. **Not checked:** any customer asking. Do not call it "high demand".
- **What would change the class:** Step 0 shows zero cases (Indifferent); or HR users say a Home name list is uncomfortable (Reverse).
- **Survey kit (two questions each):** "If your Home listed people absent 7+ days with no leave, how would you feel? If it did not, how would you feel?" Ask the same for "the person sees the same line on their own Home".

## 8. Persona enhancements (portal)

| Persona | Idea | Job | In this slice? | Why |
|---|---|---|---|---|
| HR Manager | The tile, company-wide, with "No one. Checked up to <date>" | See who is not ready before month end | **In** | The ask |
| HR Manager | Row opens the person's existing month | One tap to the evidence | **In** | Reuses a screen |
| Line manager | Same tile, direct reports only, hidden when empty; row opens the existing fix-the-day screen | Sees the one person who needs them | **In** | The ask |
| Line manager | Held-days chip on Home | Held days are invisible on Home today (01a 3.3) | **Out, separate slice** | Real gap, but a different problem. For her to choose |
| Absent employee | One line on own Home when on either list | Hears it first from the system, not a manager. The one-way rule | **In** | Without it the tile is surveillance. Reuses the same calculation for one person |
| Absent employee | Earlier nudge from day 3 (Zoho's ladder) | Fix before a manager sees | **Later** | Needs steps and wording. Not needed for the tile to work |
| Frontline employee | Line is in the same language switch as the rest; Hindi needs a native check | Hindi-first | **In (wording), check by a native speaker** | |
| CXO | Count with no names | One trusted number | **Out** | Not asked. CXO is a System Manager and today sees counts only (`portal.js:9423-9440`) |
| Customer IT / DPO | Nothing stored, nothing cached, no name in browser storage | Smallest footprint | **In** | Falls out of live compute |

## 9. The WOW

Ritu opens Home on her phone. **Before she scrolls**, the first thing under the check-in button is: *"Absent without leave · 1 person in a row · Anil Kumar, 7 working days, 8 to 15 Dec."* One tap opens Anil's days. Today she would have found out at month end.

## 10. Thin slice

**Needed to validate now (Step 0, before any build):** one read-only count of people who would be on each list, on a copy, plus 30 sampled names checked by hand. Also time the two lists on a 600-person fixture (OPS-4).

**Needed before it ships:**
1. One new call that returns both lists for a manager or HR, with the section 5 rules, scoped by reporting line or company (and Branch permission for store HR). Own call, not in the inbox or the bell (OPS-5).
2. The tile on Home for managers and HR, **directly above Pending for you**, hidden when empty for a manager, "No one, checked up to <date>" for HR, first 3 names with "See all N" per list.
3. The employee's own one line.
4. **Home design, smallest version that meets her second ask:** (a) the tile above Pending for managers and HR; (b) a **shorter check-in hero on a phone** (one status line and the big button; the Today strip behind a tap); (c) **Policies waiting for acceptance move up** next to Pending when any are due (a legal item, now the last card). All three are reordering and hiding, no new content.
5. A Home statement-count test: same count for 20 and for 1,000 people (OPS-3).

**Worth doing later:** the Needs-attention strip, collapsing Leave balance, Holidays and Goals on a phone, a day-3 employee nudge, a CXO count, a held-days chip. Ask for them only if the phone measurement shows critical items still fall below the first screen.

**Not doing:** a nightly job or stored list; a new DocType or setting; a bell or email entry; a report; "HR already handling" mark; per-user widget order; a setting for 7; ranking.

**Rung on the Home change:** order and hide existing blocks. **I disagree with 01a on one point:** its strip duplicates the tile (the same fact twice) and adds a new component. One fact once is smaller. If she wants the strip for held days and approvals too, that is its own slice.

**Run side (DevOps section 1, proven):** no new container, job, table or migrate. Two grouped reads on Attendance plus a leave check, only for managers and HR. Estimate only: tens of milliseconds; not measured. No index unless the timing misses the 500 ms whitelisted-call budget.

## 11. Persona scenarios

**Cross-functional impact**

| Scenario | Persona | Likely effect, size | Verdict |
|---|---|---|---|
| Employee transfers or manager changes mid-run | Manager | The run follows the person; the new manager sees it, the old one stops. Computed on read, so no stale list. Medium | In |
| Leaver, or relieved but still Active | HR | Days after the relieving date must not count. Small | In |
| New joiner with Absent rows from before joining | HR | False name. Small | In |
| Branch-wide bad day (machine down) | HR | Day skipped as doubtful. Small | In |
| Absent rows on a weekly off (Ambala Mondays) | HR | Not counted. Small | In |
| Payroll: the tile touches no pay. HR may use it before payroll, and an LWP cap (5 a month) exists at rule-set companies | HR | The tile must never feed or auto-trigger a deduction. Large if it did | In (no link to pay) |
| Rule-set company: employee cannot file leave for last month, LWP capped at 5, so list B cannot be cleared by the employee | Employee, HR | Employee sees "Apply" and is refused. Medium. **Q2** | **Ask** |
| Held days and the attendance-fix queue | Manager | They stay on their own list, not merged | In |
| Reports, exports | HR | None. No stored list. A downloadable report is not in this slice | Out |

**Persona usage bias**

| Scenario | Persona | Effect | Verdict |
|---|---|---|---|
| Manager with 400 reports (DTC branch head) | Manager | Shows 3 and a total, never 400 rows | In |
| **DTC Location Manager** sees branch requests today but is not the direct manager | Location Manager | Tile shows direct reports only, so a branch head sees nothing for staff they supervise. Medium | **Ask (Q4)** |
| Phone-only, 360 px, shared handset | Manager | Tile fits the first screen; no names kept in browser storage after logout | In |
| HR works in bulk, wants a full list | HR | See all N, then each row. No export | In |
| Month turn (1 to 7 Jan) | HR | B is nearly empty by design; the tile says "this month so far" so it does not read as "nobody is absent". A can hold a run from last month | In |
| Multi-company HR | HR | Follows the company scope Home already uses (not checked how) | **Ask (Q5)** |
| Nobody opens Desk | All | The tile is on the portal Home only | In |
| CXO who looks once a month | CXO | Sees nothing. Accepted | Out |

**Persona psychology**

| Scenario | Persona | Effect | Verdict |
|---|---|---|---|
| A name on a front page feels like a verdict | Absent employee | Wording states records only. The employee sees the same line. No label, no colour scale | In |
| A manager games it by keying leave or a punch fix to clear a name | Manager | Real risk. An attendance fix already needs a reason and an approver (existing rules); the tile adds no new route. Accepted | Accept |
| Employee files "leave" only to leave the list | Employee | Counts as applied, and the manager's Pending list decides it. That is the correct place | Accept |
| HR is on the list; HR cannot act on their own row | HR | Their own row is hidden from their own tile; their manager sees it | In |
| Manager blamed for "not acting" | Manager | Not counted in the bell, no red badge. It is information, not work owed | In |
| An all-clear read as a promise | HR | Says "checked up to <date>" and never appears if the check failed | In |
| Known long sickness shows as absent | HR | Real absence, wrong feeling. The fix is for HR to key the leave. An "already handling" mark is out | Out, **Q6** if she wants it |

## 12. Success measures

| Measure | Baseline | Target | How |
|---|---|---|---|
| **Wrong names** (leading, quality): names with a punch or leave that day | not measured | **0 of 30** sampled names on a dev copy | Hand check in Step 0 and again on dev |
| **Days from 7th absent day to the person leaving the list** (lagging, efficiency) | baseline unknown, measure first | Lower than month-end discovery; set the number after one month | Read from Attendance and leave created dates; no new tracking |
| **Critical item on the first phone screen** (quality of the Home change) | inferred: Pending half visible at best | Tile or its count and the first Pending row visible at 390 x 844 and 360 px, for a manager with a non-empty tile | Screenshots in the design step |
| **Home call time** (reliability) | not measured | Within the 500 ms whitelisted-call budget at 600 people; same statement count at 20 and 1,000 | OPS-3, OPS-4 |

Logins and page views are not measures.

## 13. Regulatory read (I am not a lawyer)

1. **Regime:** data protection (DPDP Act 2023, Rules 2025). No AI, no scoring, no pay automation.
2. **Whose duty:** the employer's (our customer, the Data Fiduciary). The feature helps them see a gap in their own records. The employee's own line helps them see what the employer sees.
3. **New:** a named absence list on first view, and a new visibility for HR across a company. No new data is collected or stored.
4. **Honest downside:** a name on the front page can be read as an accusation. We would defend it only with plain wording, the employee seeing the same line, and no link to pay.

**⚠ COMPLIANCE:** confirm purpose, who may see it and retention (none) with `hrms-security-privacy-engineer` before the spec. Decision owner: Surbhi (interim). It blocks the spec.

## 14. Thriving-workplace lens

- **Engagement:** a person is told early that their record has a gap, which gives them a chance to fix it. Narrow effect.
- **Collaboration:** the manager sees one person who needs a conversation, at the moment it matters.
- **Inclusiveness:** it must not catch shift workers on a different weekly off, new joiners, or people with punch faults. Section 5 is that protection.
- **Transparency:** the manager sees the name, and so does the person. Aggregate-only would not meet her ask. The line holds: records only, no reason, no rank.

## 15. The "names on Home" conflict (resolved as a recommendation)

Home's team card is "counts only, never names" (`home_api.py:72`, proven). DevOps asks for counts on Home and names behind a link. She asked for a **list of employees on the tile**. **Recommendation:** the tile is its **own call**, separate from the main Home call, so Home's first paint stays names-free and a failure never breaks Home. Names show only to the manager of those people or to HR of that company (the same scope as the existing fix list). First 3 per list, then "See all". This is a privacy call: **⚠ Q7**, needs her yes and the security engineer's.

## 16. Subtract pass

Removed from my draft: the Needs-attention strip (duplicates the tile), collapsing of Leave balance and Holidays (do not know it is needed until measured), the day-3 nudge, a CXO count, a held-days chip, a bell entry, a download. Kept: one call, one tile, one employee line, three Home reorders. Nothing else removed.

## Open questions

**Must know (block the spec)**

| # | Question | My recommendation | Owner | Blocks |
|---|---|---|---|---|
| Q1 | Does a leave application **waiting for approval** count as applied? Rejected and Cancelled count as absent? | Waiting = applied. Rejected, Cancelled = absent | Surbhi | Who is named |
| Q2 | At a rule-set company, leave is current-month only and unpaid leave is capped at 5 a month, so the employee cannot clear list B. What does the tile and the employee's line say? | Employee line says "Ask HR" when they cannot file. Tile has no per-row advice | BA with Surbhi | Employee line, list B rows |
| Q7 | Names on the Home tile, loaded by its own call, first 3 per list (section 15)? | Yes | Surbhi, then security engineer | The whole tile |

**Should know (improve the design)**

| # | Question | Recommendation | Owner |
|---|---|---|---|
| Q3 | List A: a run that is still going, so a returned person leaves A? | Yes | Surbhi |
| Q4 | DTC Location Managers: direct reports only on the tile, or their branch? | Direct reports only (her answer), branch view unchanged | Surbhi |
| Q5 | Multi-company HR: switcher or combined list? | Follow how Home already scopes HR | BA |
| Q6 | "HR is already handling this" mark? | No | Surbhi |
| Q8 | Home design: tile only plus three reorders (mine), or add the strip (UX scan D13)? Shorter hero on phone changes the agreed 076 design (D12). | Mine | Surbhi |
| Q9 | Agency staff (44 at DTC) off the list unless they have a real device id (D4) | Off | Surbhi |

**Nice to know:** whether a count column for days should show beside each name (I assume yes, as a plain fact).

## Assumptions

- `[ASSUMPTION]` The checkout is current (cut from `origin/dev` 8d4f780c today); I could not run the behind-count.
- `[ASSUMPTION]` The example week (Monday to Saturday, Sunday off) is illustrative. Each person's own list decides.
- `[ASSUMPTION]` "7 or more" means 7 working days, not 7 calendar days (DevOps default).
- `[ASSUMPTION]` Frappe HR has no ready report for this (grep only).
- `[ASSUMPTION]` DTC logins cannot receive email (memory, not re-read), so a tile beats an email.
- `[ASSUMPTION]` Computing on read fits the budget (estimate, not measured).

## Kill criteria

Stop if any of these is seen:
1. Step 0 finds nobody on either list anywhere, so the tile would never show.
2. More than 1 in 10 of 30 sampled names is wrong (a punch or leave exists) and the rules in section 5 cannot fix it. A false accusation is worse than no tile.
3. The calls cannot meet the 500 ms budget at 600 people without a stored list.
4. Surbhi or the security engineer decide named absence on Home is not acceptable (Q7).
5. After release, HR or managers report that the tile is used to rank or discipline people without checking. Pull it back and rethink.

## Handoff note

For the BA: section 5 is the rule table; each row becomes a test, and "any punch removes the day" needs a test that fails when removed. For security: the call is scoped by reporting line and company, never by a list of ids sent from the browser, and the tile's own call must refuse a plain employee. For UX: Home measurement at 390, 360, 1440 and 200% text comes first. I disagree with 01a on the strip (section 10). Nothing was built, committed or deployed.

---

## Her decision on the brief (21 Dec 2026)

Her words: "build this, yes to Q1, Q2 and Q7".

- **Build this.** The brief is approved.
- **Q1 yes.** A leave application still waiting for approval (Open) counts as applied. Rejected and Cancelled count as absent.
- **Q2 yes.** Where the employee cannot clear a day themselves (current-month-only filing, 5-day unpaid cap), their line says "Ask HR".
- **Q7 yes.** Names on the Home tile, loaded by its own call, first 3 per list, then "See all". The security review still checks this.
- **Not answered: Q3, Q4, Q5, Q6, Q8, Q9.** The design uses the brief's recommendations as draft defaults, and each one is marked for her yes at the design check.
