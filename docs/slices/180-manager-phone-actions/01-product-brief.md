# 180 - Product brief: the branch head's phone, "Whole team" first

Date: 15 Dec 2026 · Mode: slice · Status: **draft for Surbhi's decision** · Risk tier (recommended): **2**, one up from the lowest because the screen touches a pay-affecting mark (grooming red). If the build has to change who can mark or the mark's server rules, it becomes Tier 1.

**Bad news first.**
1. On a phone, a branch head with 80 reports scrolls **9,676 px (12 screens) before the first day that needs a look**. The cause is one card: grooming red, drawn first, one row and one button per person who clocked in (66 identical buttons). [proven by measurement on a static render of the real code, 01a §2]
2. I **could not open the live portal or ask a branch head.** Everything about DTC's branch heads (how many reports, how often each action happens) is an assumption. [Needs validation, Q6]
3. I have **no shell in this session**, so I did not run `git rev-list --left-right --count dev...origin/dev`. I rely on the UX scan, which read `origin/dev` at `11035b63e`, fetched 15 Dec. Treat "built / not built" below as true for that commit only.

## 1. Job to be done

Surbhi's words (15 Dec): *"DTC's branch head ... reporting of 50 to 100 employees ... some don't have mobile, some are uneducated, so they need to regularize their attendance etc ... the mobile view is very cluttered ... all our clients have mobile preferred usage."*

One sentence: **"As a branch head on my feet between customers, when I open my team on my phone, I want the first screen to show what needs me, so that I fix the day for my staff, including those with no phone, without scrolling past a list of everyone."**

Persona: **Branch head (a Manager)**. For the other two:
- **CXO:** no change. Their Home already draws one count per kind, which is the pattern we borrow.
- **HR Manager:** no change to their screens. They receive the same fix requests, with the manager's name on them, as today.
- **Employee** (the one-way rule): nothing a manager gets easier may hide what the employee is owed. A grooming mark still tells the person at once, with the reason.

## 2. Current pain

Measured, made-up team, 360 x 800 (01a §2): 50 reports = 6,462 px to the first day needing a look (8.1 screens); **80 = 9,676 px (12.1)**; 100 = 12,019 px (15.0). About 130 px per person. The colour is not the problem. The word "Grooming red" repeats 66 times, and no element in the card is red. The jobs that matter (Held, Absent, No clock-out, "Fix for several people") sit below it. Story: Sanjay, a branch head, has a 10-minute gap. He opens Whole team to see who forgot to scan out. He sees 70 names, each next to a pay button, on a handset a customer can see over his shoulder.

Already built and **not** to be rebuilt (rung 1, "already there"; 01a and DevOps §1): the Approvals page with inline decisions and "Tick all verified" (max 20), the count-chips (Held, Absent, No clock-out), the held-day send bar, "Fix for several people", the grooming reason sheet (`gmOpen`) with the "told in person" tick for a report with no login, and the inbox that already counts and lists approvals.

## 3. Competitors (whole products; all **read**, search summaries, 15 Dec 2026; no trial, no screenshots seen; from 01a §5)

| Area | What they do | What we do |
|---|---|---|
| Manager queue on a phone | Keka, greytHR, Zoho, Workday, SAP: one inbox, one request at a time | Approvals page, already ahead on verified bulk |
| Bulk | Mostly web or admin. Workday: cap of 100, errors kept out of the bulk grid. Keka web bulk regularisation skips the usual approval | Keep "verified only", cap 20 |
| Acting for another person | Zoho Payroll (admin), Workday delegation, one small vendor on mobile | A manager can already raise a fix for a report; HR decides |
| Language | Darwinbox: Hindi among about 20 languages (store text) | Manager pages mostly English (0 translate calls in the grooming block) |
| A 50-100 report branch head on a phone | **No source found.** [not a finding that nobody does it] | Our own measurement is the evidence |

**We will not copy:** a push for every request (email is muted at DTC; the bell stays numbers only); a bulk path that skips approval; "approve all" for leave or money; a dense task grid on a phone; any ranking of people for a manager.

## 4. Three ways to solve it

| | Idea | Verdict |
|---|---|---|
| Conventional | Add a search box and a "load more" to the grooming list | Keeps a daily menu of pay marks next to every name. Rejected |
| **Better (recommended)** | **Put the work first. Shrink grooming to one line plus a search sheet.** | Same effort, big drop in distance |
| Reimagined | One "Needs you" home for the branch head (I3, I4), "Acting for Ravi" page (I5) | Right direction, needs a prototype. Separate slices, each standing alone |
| Could we not build it? | Moving the grooming block below the list is a one-block move (I2). That alone takes the first day from 9,676 px to about the Held chip. | **This is the floor of the slice.** The search sheet is the part Surbhi must approve (Q2) |

**Rung: customisation** of two existing blocks (the order on Whole team; the grooming card). Configuration fails: no setting moves or collapses the card. Already-there fails: nothing collapses it today.

## 5. Kano and demand (all **proxy**; no survey)

| Item | Class | Evidence | Would change if |
|---|---|---|---|
| Work first on Whole team | **Performance** (proxy): a manager compares vendors on speed to act | **seen:** Surbhi's request, 15 Dec (one source). **Measured:** 12 screens. No ticket or lost-deal count | Two branch heads say the scroll does not bother them |
| Grooming as a count plus search | **Attractive to Indifferent** (proxy): staff will not notice; managers may | None beyond the request. Risk of **Reverse** if managers use the daily list as a checklist | Branch heads say they use the list every morning |
| No red on a count | Must-be, small (proxy) | Logged three times (PF4, NB4, C10) | - |

Run the survey kit in section 10 on two or three branch heads before the design gate if she allows it.

## 6. Persona enhancements through the portal

| Persona | Idea | In this slice? | Why |
|---|---|---|---|
| **Branch head** | Counts line first, day list next, grooming last and short (I1, I2) | **In** | The whole outcome |
| Branch head | No red on count badges (I10) | **In** | One CSS change; same screen family |
| Branch head | Manager words on this page wrapped for Hindi (I8, only the strings this slice touches) | **In (wrapping only)**; Hindi text needs a native reader first | Dignity for a Hindi-first manager. Do not ship machine Hindi |
| Branch head | "Needs you" counts on Home (I3), two doors (I4) | Later, own slice | Needs a prototype; needs Q3 |
| **Report with no phone** | "Acting for Ravi" page: banner, preset reasons as large buttons, "I told Ravi in person" (I5) | **Later; recommended next slice** | Bigger, new page. Today's path (Whole team, day row, "Ask HR to fix") still works |
| **Report who reads slowly** | Nothing on their screen. The manager is the interface; presets already exist. No label such as "uneducated" anywhere | In (a rule on the wording) | They are served through the manager's screen |
| **Area manager** | Per-branch counts (I11) | Later | Needs new roll-up code; no evidence yet |
| **HR Manager** | ~~Check that HR's and the manager's numbers agree (I12)~~ | **Cut, 15 Dec** (see the clarification at the end) | No real pair of numbers exists |
| **CXO** | None | No | Already has the pattern |

Not in this slice, with reasons: apply leave for a report (Q4, a permission and counsel question); loans (Q5, money, company rule); bulk with a check step (I6, a different outcome); bell digest (I13, needs a check that the bell can carry it); voice or read-aloud (no evidence); WhatsApp (needs counsel and a tenant decision).

## 7. The WOW

**Screen:** Attendance, picker "Whole team", on a phone. **Moment:** Sanjay opens it and the first thing under the date is one line of chips: **"Held 9 · Absent 5 · No clock-out 6"**, with the first day to fix right under it. No scrolling. At the bottom, one quiet line: **"Grooming red: 3 marked this month. Mark someone"** opens a searchable list of people who clocked in.
Micro-copy for the sheet title: "Who do you want to mark?" Search hint: "Type a name".

## 8. Thin slice

| Pile | Items |
|---|---|
| Needed to validate now | Counts first; day list second; grooming last as one line (I1, I2) |
| Needed before ship | No red on counts (I10); wrapped words on touched strings; the day-name buttons at least 44 px high (01a C4 found 20 px) if they are on this page; a test at 50, 80, 100 reports |
| Worth doing later | I3, I4, I5, I6, I7, I8 Hindi review, I13 |
| Not doing | I11 now; new endpoint; bulk anything new; any change to the grooming rules (limit of 3, told at once, one reason, undo until midnight) |

**Out of scope, with reasons:** Team View tiles (I7: same idea, but a second screen; do after we see this one work); every item in "Not in this slice" above.

**Run-side (DevOps §1):** no new container, job or endpoint; the grooming list API (`grooming.today`) already returns every clocked-in report with no limit, so I1 may still send 70 rows to the phone and show them only on search. Build on `inbox_api.Part` if a new count is needed (OPS-1); no bell timer (OPS-2); under about 10 KB gzipped of new `portal.js` (OPS-3; this slice should shrink code, not grow it). Any new part gets a flat-query test at 20 and 100 reports (OPS-4). [Measured: portal.js is about 445 KB gzipped; run cost near zero, not measured.]

### Workflow in plain words (what the branch head does; no technical terms)

*Replaced 15 Dec 2026 by the business analyst, on the coordinator's instruction (the earlier chart had no timeout, cancelled or leaver branch and still showed the dropped grooming line). This is the chart from `02-functional-spec.md` §4a. The product manager owns this file and should read it.*

```mermaid
flowchart TD
  A[Sanjay opens Attendance, then Whole team on his phone] --> B[First screen: count chips, filters, first day to fix]
  B --> C{Anything to fix?}
  C -- No --> Z[Done. No grooming on this page]
  C -- Yes --> D[Tap the day, Ask HR to fix, pick reason, send]
  D --> E{Does the report have a login?}
  E -- Yes --> F[Report sees the request in their own month. HR decides]
  E -- No --> G[Manager tells the person; HR still decides]
  D --> H{No answer / offline?}
  H -- Yes --> I[Existing message. Nothing was sent. Try again]
  A --> J[Rare: mark someone. Open navigation, then Team View]
  J --> K[Type a name in Find a person. Tap the tile]
  K --> L[Person's card opens. Three calls start together]
  L --> M{Is this person in today's list for me?}
  M -- No, or call fails --> N[No grooming card. Nothing greyed]
  M -- Yes --> O{State of the person today}
  O -- Not clocked in --> P[Words only, no button]
  O -- Contract / any other refusal --> P
  O -- Can mark --> Q[Mark grooming red. Pick reason. Mark]
  Q --> R{Server accepts?}
  R -- No: moved team, leaver, limit, closed slip --> S[Server's own sentence in the sheet. Nothing saved]
  R -- Yes --> T[Person told at once, with manager's name and reason. Undo shows until midnight]
  T --> U{Marked by mistake?}
  U -- Yes, before midnight --> V[Undo. Record kept as cancelled. Person told]
  U -- After midnight --> W[Server refuses. Only HR can remove]
  O -- At the limit --> X[Raise it with HR. HR bell. No fine, no mark]
```

## 9. Success measures (instrument with the same static render the scan used, then once on a real phone)

Main measure: **distance to the first day needing a look, at 360 x 800.**

| Measure | Baseline (proven, made-up team) | Target | How |
|---|---|---|---|
| Px / screens to the first day needing a look, 80 reports | **9,676 px / 12.1** | **at most 800 px / 1 screen** (counts line in the first 400 px) | Repeat the 01a render, 360 x 800 and 390 x 844 |
| Same, 50 and 100 reports | 6,462 px and 12,019 px | Same target; it must not grow with team size | Same render |
| Taps to mark one person | 3 (plus 2 to open the page) | **no more than 4** | Count by walking the flow on a phone |
| "Fix a held day" real-time test with two branch heads (E1 and E2 in 01a) | baseline unknown, measure first | Find "who has not scanned out" in under 30 s [ASSUMPTION: my target, not evidence] | Timed, two people |
| Grooming marks per month, DTC | baseline unknown, measure first | Not a target. **A watch line:** a big fall or rise means the list was a checklist | Count Grooming records per month before and after |

No logins or page views.

## 10. Kano survey kit (two questions per feature, for two or three branch heads)

For each of "the first screen shows what needs me, not everyone" and "grooming is a one-line count with a name search": (a) "If your Whole team page worked like this, how do you feel?" (b) "If it stayed the way it is, how do you feel?" Answers: Like / Expect it / Neutral / Can live with it / Dislike.

## 11. Persona scenarios

**Cross-functional impact**

| Scenario | Persona | Effect, size | Call |
|---|---|---|---|
| Report transfers or leaves while the grooming sheet is open | Branch head, HR | Server must still refuse a mark outside the reporting line; a stale name shows an error | **In** (a test); small |
| Manager changes mid-month: marks and held days belong to whom? | HR, payroll | Existing behaviour; this slice must not change it | **Ask**: Surbhi, confirm "no change" is fine; medium |
| Held-day send cap (default 50) vs a branch of 100 | Branch head, HR | The chip count can show 9 while the cap is 50: unchanged, but a bigger count on the first line makes it more visible | In; say it on screen |
| Moving grooming last: does the employee still get the notice at once? | Employee | Must be untouched | **In**; test that the notice is still sent |
| HR's Approvals count differs from the manager's chip | HR | Month-end confusion. 01a C7 inferred two numbers can differ | Cut (I12), see the clarification of 15 Dec |
| Hindi strings on the touched block | Manager | Wrapping a string with no Hindi line shows English: no harm, no gain | In |

**Persona usage bias**

| Scenario | Effect | Call |
|---|---|---|
| Branch head never scrolls; only reads the first screen | The first screen must hold the whole outcome | **In**; this is the design rule |
| Manager with no clock-ins yet that morning | Grooming search list is empty; counts say 0; must not look broken | In: empty text |
| A report is present but never punches (no phone, no card) | Not on the "clocked in" list, so a branch head cannot mark them. Same as today | **Ask**: Surbhi; a possible gap, not new |
| Manager used the daily list as a checklist and now misses it | Fewer marks, which may or may not be what she wants | **Ask** (Q2) |
| Manager of 5 people | Search for 5 is silly; one tap more than today | **Ask**: Q2 option (c), list when 8 or fewer. My default is one rule for all |
| Larger text (200%) and glare | Design step must test 200% text; chips must wrap | In (design) |
| Hindi-first manager | Screen is mostly English; not new, not worse | In (wrap), Hindi text later |
| Report with no phone | Today's path still works; slow; unchanged | Later (I5) |

**Persona psychology**

| Scenario | Effect | Call |
|---|---|---|
| A pay mark beside every name, every day, on a visible handset | Staff feel watched; marking becomes the default act. Removing it is the point | **In** |
| "Grooming red: 3 marked" as a number | Could read as a target ("get to 0") or a quota. Word it as a fact, never a score; no per-person ranking | In; **Ask** on wording |
| Manager acting for a report who cannot read | Power over pay with no check from the employee. The server records the manager; the screen should say so | Later (I5); today's rows unchanged |
| Hiding the list so staff are marked less, then blame on HR when a real case is missed | HR may feel blamed | Accept, with the watch line in section 9 |
| Red kept only for "No clock-out" and "Absent" | Colour means one thing | **In** |
| A tool built "for the uneducated" | Dignity risk if a label ever appears | **In**: no such label, words only about the task |

## 12. Thriving-workplace lens

- **Engagement:** a manager gets momentum (first screen shows what to do); staff get no new recognition. Small.
- **Collaboration:** no effect in this slice. Counts only, no new sharing.
- **Inclusiveness:** serves the Hindi-first and no-phone cases only indirectly now; I5 and the Hindi review do it directly.
- **Transparency:** makes the manager's own to-do visible to the manager; removes the daily display of staff names beside pay marks. Nothing newly visible to anyone else.

## 13. Regulatory read (not a lawyer)

1. **Regime:** DPDP (staff names and a pay-affecting mark on a screen); employment law for the mark rules.
2. **Whose duty:** the customer's. We help them by showing fewer named staff by default.
3. **New:** no new data, no new visibility, no new automation. Search lists the same people the list shows now. ⚠ COMPLIANCE **only if** the mark's server rules change: then counsel (the grooming rules were counsel-checked, slice 066).
4. **Honest downside:** defensible on the front page. The risk is the reverse: someone says we hid a tool. We did not remove it.

## 14. Risks (red team)

- **Prototype parity:** the grooming card was agreed as prototype v2 on 24 Oct. Changing it needs Surbhi's yes. It does not touch the counsel-checked rules.
- **10x data:** at 100 reports the grooming API still sends every row. Fine for the screen, measured only on a static render.
- **Real data differs** (long names, "no login" lines): the numbers above are lower bounds. Re-measure on a throwaway site with 100 reports (OPS-6).
- **Wrong screen:** if Surbhi meant another page (Q1), the first cut changes.
- **Support tickets likely:** "where did the grooming list go?" Cheapest way to find out before building: show two branch heads the one-line version drawn on paper (E1/E2).

**Kill criteria:** stop if (a) two branch heads say they use the daily grooming list every morning and Surbhi still wants it kept (then do I2 alone: move it last); (b) the first action still cannot be within about 1.5 screens at 100 reports; (c) a test shows the employee's notice or the per-reporting-line check changes; (d) the build needs more than about 10 KB gzipped of new `portal.js`.

**Subtract pass:** removed from this brief the Team View tiles (I7), the bulk confirm (I6), the bell digest (I13), the area-manager roll-up, and the Hindi text itself (wrapping stays). Nothing removed from the measure: distance is the one number.

## 15. Open questions (each with my recommendation)

| # | Blocks design? | Owner | Question | My recommendation |
|---|---|---|---|---|
| Q1 | **Yes** | Surbhi | Is "grooming red lined up" the Whole team card? No screenshot of her phone | Assume yes; confirm with one screenshot |
| Q2 | **Yes** | Surbhi | May the approved grooming card (v2, 24 Oct) change? (a) list moved last, (b) count + search sheet, (c) list only for 8 or fewer | **(b)**: one rule, a deliberate act. If she says no, do (a) |
| Q3 | No (later slice) | Surbhi | Two doors named "Approvals" and "Fix for my team"? | Yes, decide when I4 starts |
| Q4 | No | Surbhi, then security | May a branch head apply leave for a report? | **Not now.** Needs a permission rule and counsel |
| Q5 | No | Surbhi | May a branch head decide loans? | Leave as is (Loan Approver role) |
| Q6 | No (should know) | Surbhi | Real reports per branch head and action counts at DTC | Let me ask two branch heads; a read-only count would also do |
| Q7 | No for design; **yes before any Hindi ships** | Surbhi | Who reads the Hindi? Is anyone set to Hindi (not checked)? | A native reader reviews; ship English wrapping meanwhile |
| Q8 | No (later) | PM | Keep Finances in the manager's four bottom slots? | Keep; decide after I4 |
| Q9 (new) | No | Surbhi | Should a branch head be able to mark a present report who never punches? | Leave as today; ask later |

## Clarification, 15 Dec 2026: I12 is cut (answers OQ-10)

**I12 ("HR's and the manager's counts agree") is cut. I could not name two numbers that must be equal.**
- The Whole team chips (Held, Absent, No clock-out) count **days** that need a look. HR's Approvals count is **requests** waiting. They are different things, so they are not meant to match. A held day the manager has not yet sent is not yet in HR's queue by design.
- The pair that did look real, the Home "waiting" count and the Approvals tab badge, already comes from one function, `ntWorkOwed` in `portal.js` (about line 8157). Its comment says every place must give the same number. I read the code only. I did not run it, and I did not see the two numbers on a screen.
- **What this slice must still obey instead:** the new counts line takes its numbers from the same source as today's chips. It must not add a second count. This is covered by the "no second definition" rule above, not by a new check.
- Remove I12 from the spec's traceability gap list. No story is needed.

## Assumptions

- `[ASSUMPTION]` Every action frequency in 01a §3, and the number of reports per branch head at DTC.
- `[ASSUMPTION]` DTC facts from Surbhi's memory notes of 12-13 Dec (held days, reports with no login) are still true; I did not re-check them.
- `[ASSUMPTION]` The static render predicts the real phone; real data will change row heights.
- `[ASSUMPTION]` The 30-second find target is mine, not measured.
- No priorities review exists in `docs/product/priorities/` (the folder had no files when I looked), so the Kano classes above are proxy, labelled.

## Surbhi's decision on the brief — 15 Dec 2026

"yes, build it with grooming as one line plus search"

- Build the thin slice as written (Whole team page, phone first, web the same).
- Q1: taken as yes — the clutter is the grooming list at the top of Attendance > Whole team.
- Q2: option (b) — grooming becomes one line ("Grooming red: N marked this month. Mark someone") that opens a searchable sheet. The approved 24 Oct card changes on her word.
- Scope: the small first step, not the bigger first slice. Later slices stay as listed.
- Q9 (a present report who never punches cannot be marked): not answered; the recommendation (leave as today) stands until she says otherwise.

## Change from Surbhi — 15 Dec 2026 (before the design was shown)

"i din't like the idea the way grooming red is shown here. it should be shown somewhere like may be in the team's view"

- Grooming leaves Attendance > Whole team entirely, including the one line at the bottom.
- Grooming moves to Team View. The designer will recommend how it looks there; "maybe" leaves room for a nearer alternative if Team View has a real problem.
- Whole team becomes attendance work only: counts, then the first day needing a look, then the day list.
- Refined the same day: "when Individual team member card is open" — grooming shows only inside one team member's opened card in Team View (marks this month, Mark, Undo, 3-mark review, raise with HR). Not on the tiles, not as a team-level section.
