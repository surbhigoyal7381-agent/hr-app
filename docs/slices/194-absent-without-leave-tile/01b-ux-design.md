---
slice: 194-absent-without-leave-tile
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-21
status: draft, waiting for Surbhi (design check: go, change or drop)
inputs: [01-product-brief.md (approved, with her decision at the end), 01a-ux-opportunities.md, 07-devops-inputs.md, .claude/context/ux-learnings.md]
risk tier: 1 (names people, scoped by reporting line and company, reads attendance). Usage rule applied (usage-discipline.md): when unsure of the tier, one up.
prototype: /Users/mac/hr-app/.claude/worktrees/194-absent-without-leave-tile/docs/slices/194-absent-without-leave-tile/prototype-v1/index.html
---

# 01b · Design: "Absent without leave" on Home, and a Home that does not bury it

**Bad news first.**
1. **I could not publish the prototype.** I have no artifact tool in this run. The file is local and self-contained (no outside scripts). The session that ran me must publish it. Open it by double-click or `file://`.
2. **I did not open the running portal.** Every size below is the portal's own CSS values drawn in the prototype and measured there. The live Home is **not checked**. First job of the build: measure the real Home at 360, 390 and 1440 and compare with the table in section 3. She told us before (memory, 19 Dec) that the live portal looks bigger and messier than past prototypes, so treat my numbers as the best case.
3. **I disagree with the brief on one of its three Home moves** (Policies, section 4.3). I drew it as the brief says, found it is probably not needed, and removed it from the prototype. You decide.
4. **My own first idea (the Needs-attention strip from 01a) is worse on a phone.** Drawn and measured: it pushes the new tile under the first screen at 360 px. I now recommend against it. This reverses my 01a recommendation (D13). I say so here, so it is not quoted back wrongly.
5. **A manager at 360 px with both lists filled sees Pending's heading and its count, but not its first row, on the first screen.** At 390 px and wider the first row fits. A trade-off, not a bug. Section 3.

Labels: **proven** = read in this worktree or measured in the prototype. **inferred** = worked out. **not checked** = I did not look. **proxy** = judgement, no survey.

## 1. Who, when, on what

- **One sentence.** A line manager (Ritu, 18 reports) or an HR Manager (Neha, one company) opens Home, on a phone between meetings or on a laptop at month end, and sees at once who has been marked absent 7 or more working days with no leave application on record, in plain words, with one tap to the days.
- **Personas in scope:** line manager (phone first), HR Manager (laptop first), the absent employee (one line on their own Home). **CXO:** nothing changes (brief section 7). **Frontline employee:** reads one line if they are on a list; the check-in button gets bigger and nearer the top on a phone, which is the frontline job.
- **The one-way rule** (product-context section 2): the manager sees a name, so the person sees the same fact, in the same words, on their own Home. That is why the employee line is in this slice.
- **Her decisions used:** build it; Q1 a waiting leave application counts as applied; Q2 the employee's line says "Ask HR" where they cannot clear the day; Q7 names on the Home tile, own call, first 3 per list, then "See all".

## 2. Evidence (what I read, what I did not)

| What | Label | Where |
|---|---|---|
| Live Home markup: 10 blocks, in a fixed order for everyone, none about absence | proven (read) | `alvoraa_portal/alvoraa_portal/templates/includes/ess/parts/home.html:1-157` |
| Phone font sizes: 12, 13, 15, 16 px for xs, sm, base, md; page title 18; hero name and clock 32 | proven (read) | `public/css/ess/frame.css:333`, `panels.css:367-372`, `design_system.html:11` |
| Laptop font sizes: 11, 12, 13, 15 | proven (read) | `design_system.html:11` |
| Row 56 px minimum, card head 52, foot 48, tap row 44 | proven (read) | `panels.css:673-692` |
| Hero on a phone: column, padding 22, gap 20 | proven (read) | `panels.css:367-368` |
| **Policies to accept are already a part of the inbox** and Pending for you has a label "Policies to read" for them | proven (read); **not seen drawn on a screen** | `inbox_api.py:83`, `portal.js:9250`, `:9486`, `:9548` |
| Real Home height on a phone or laptop | **not checked** | needs a login on the bench |
| Competitors' Home | read, 21 Dec 2026, in 01a section 4 (BambooHR "Needs Your Attention" first on Home; Workday "Awaiting Your Action", three items and a link). No product screenshot viewed | 01a |
| Screenshots of the live portal | none taken, none stored. I looked at two screenshots of the prototype only, kept in the session scratch folder, not in the repo | — |
| Login and tenant | none. The prototype uses made-up people at "PP Jewellers (Sample)" | — |

## 3. What the prototype measures (the answer to her second request)

The prototype draws the whole Home, before and after, and measures where each block sits against the end of the first screen. Dashed line in the prototype = that end. First screen = device height minus the 28 px status bar, the 56 px top bar and the 68 px bottom bar (assumption `[ASSUMPTION]`: the portal is opened as a home-screen app, with no browser bar). Numbers are pixels from the top of the page, **drawn, not live**.

**What the "after" changes (two moves, not three):**
1. The new card sits directly above Pending for you (manager and HR only). For the absent employee, one line sits there.
2. **On a phone only**, the check-in hero drops from **370 px to 128 px**: one status line, a "Today" link, and one full-width Check In button of 52 px. The name, department, clock and day strip sit behind "Today". The laptop hero is unchanged.

| Case | First screen | Before | After 1 (tile and short hero) | After 2 (adds the strip) |
|---|---|---|---|---|
| Manager, 1 person in a row, 1 this month, **phone 390** | 690 px | Pending 462, first row 515-575 above | Tile 220-525, Pending 541, **first row 594-655 above** | not run at 390 |
| Same, **phone 360** | 626 px | Pending 462, first row 515-575 above | Tile 220-552, Pending 568, first row 621-682 **cut by the fold** | Strip 220-316, tile 332-664 **cut**, Pending 680 below |
| Same, **phone 412** | 761 px | as above | not run; same layout as 390, inferred above | Strip 220-316, tile 332-705, Pending 721, first row 774 **below** |
| HR, names (4 in a row, 7 this month), **laptop 1440 x 900** | 856 px | Pending 408, first row 461-517 above | Tile 408-727 above, Pending 743, **first row 796-852 above (4 px to spare)** | not run |
| HR, same, **phone 360** | 626 px | as manager | Tile 220-872 cut, Pending below | — |
| HR, 12 and 49 people, **phone 390** | 690 px | — | Tile 220-997 cut | — |
| Page length, manager, phone 360 | — | 2,384 px | 2,561 px | — |

**What I read from it**
- **The hero was the real problem on a phone.** It is 370 px of a 626 px first screen. Cutting it to 128 px gives back 242 px. That one move, not the tile, is what lets a manager see anything else. (proven in the prototype; live not checked)
- **A manager at 390 px or wider sees the tile and Pending's first row.** At 360 px (the DTC handset size in the brief) Pending's heading and its count of 6 stay on the first screen and the first row is cut. The bell also shows 6. **Risk (P3):** a manager who only ever looks at the first screen of a 360 px phone sees fewer approvals than today, while the tile is showing. I judge that acceptable, because the tile is rare (hidden when empty for a manager) and the count stays visible. Experiment: ask five managers (section 8).
- **The strip makes it worse, not better.** It costs 96 px on a phone and repeats the tile's number. At 360 px it pushes the tile under the first screen. Evidence is the table above. **Recommendation: do not build the strip in this slice** (⚠ DECISION Q8 below).
- **An HR person with a long list on a phone sees only the tile.** 3 per list is 6 rows, about 650 px. That is the worst case for HR on a phone. Showing 2 per list saves 120 px and still does not fit. HR works on a laptop (persona table), so I keep her "3 per list" and flag it (⚠ DECISION UX-7).
- **On a laptop, Pending's first row fits by 4 px at 1440 x 900.** That is fragile. A 1366 x 768 laptop will cut it. Not drawn (P3). If this matters, the laptop tile can drop its second line.

## 4. Decisions (all mine to flag, hers to make)

Defaults below are the brief's recommendations, unless I say otherwise. Each is marked in the prototype only where it changes what is drawn.

| ID | Question | Default drawn | Owner |
|---|---|---|---|
| ⚠ DECISION Q3 | List A means a run that is still going, so a person who came back leaves A at once | Yes | Surbhi |
| ⚠ DECISION Q4 | DTC Location Managers: the tile shows direct reports only; their branch view stays as it is | Direct reports only | Surbhi |
| ⚠ DECISION Q5 | Multi-company HR: follow how Home scopes HR today (**how that is read: not checked**) | Follow Home | BA |
| ⚠ DECISION Q6 | No "HR is already handling this" mark | None | Surbhi |
| ⚠ DECISION **Q8** | Home change: **After 1** (tile above Pending and shorter phone hero) or **After 2** (add the strip) | **After 1.** The prototype shows all three: Before, After 1, After 2 (control "Home design") | Surbhi |
| ⚠ DECISION Q9 | Agency staff off the list unless they have a real device id | Off | Surbhi |
| ⚠ DECISION **UX-3** | **Drop the third move (Policies up).** The code already lists "Policies to read" inside Pending for you, oldest first. The bottom card is a second place for the same item. Moving it adds a block and another 60 px above Pending. If the policy row turns out **not** to show in Pending on the live page, bring the move back as a one-line card | Dropped | Surbhi; engineer to confirm on screen |
| ⚠ DECISION UX-7 | Phone rows per list: 3 (hers) or 2. Control "Phone rows per list" in the prototype | 3 | Surbhi |
| ⚠ DECISION UX-8 | The employee line appears **when the person is on either list** (brief), not from day 3 (my 01a idea). Day 3 needs steps and words and stays out | On a list | Surbhi |
| Decided by me (small, reversible) | "See all" opens a **sheet** (same style as Notices "See all"), not a new page. Reason: a new page needs a menu item or a reload sends the person back to Home (ux-learnings checklist, router rule). Row label is the neutral **"See days"**, because the tap may end in "this is wrong, fix it" or in "yes, call them" | Sheet | me |
| ⚠ COMPLIANCE | Names on Home (her Q7 yes), HR seeing a company's list including store, the employee line. `hrms-security-privacy-engineer` must confirm before the spec | — | security |

**Where I disagree with the brief:** only UX-3, and the brief's section 10 says "three reorders". Everything else I built as written.

## 5. Flows, every state

**Manager (phone, between meetings)**
1. Opens Home. Hero and header paint. The tile shows a slim "Checking who is absent…" row (56 px), loaded by its own call.
2. Result:
   - **People on a list** → the card draws (section 6.1).
   - **Nobody** → nothing draws. Home looks as it does today, with the short hero. (Never a green tick: a tick is a claim, ux-learnings 11 Dec.)
   - **Could not check** → a card with the title and one line: "Could not check who is absent just now. This is not an all-clear." and a **Try again** button. Never "No one".
3. Taps a name → the **existing fix-the-day screen** for that person (drawn only as a stand-in). Fixes a wrong day, or phones the person. The name leaves the list on the next load.
4. Taps "See all 4" → the sheet with up to 25 per list and "Show 25 more".

**HR Manager (laptop, month end)**
1. Same card, company wide, two lists side by side. Each row also shows the store.
2. **No one** → a short card, never hidden: "No one has been absent 7 or more working days without a leave application. Checked up to Tue 15 Dec." (An all-clear is information for HR; it names the check and the date.)
3. Tap a name → the person's existing attendance month.
4. A company with 12 and 49 people → 3 per list on Home, "See all 12" and "See all 49", 25 at a time in the sheet. The prototype case "Many" shows it.

**Absent employee (any device)**
- One line above Pending for you, only while they are on a list. It disappears the moment the list drops them (leave applied, day fixed, back at work for list A).
- **Can apply** → text and a compact **Apply leave** button on the right. Opens the existing Apply Leave form (nothing prefilled in this slice).
- **Cannot apply** (company rule: current month only, 5 unpaid days) → text ends "Ask HR." **No button** (a button that fails on click teaches people the portal is broken).

| State | Manager | HR | Employee |
|---|---|---|---|
| Loading | slim row 56 px, no spinner art | same | none (no call) |
| Empty | nothing shown | "No one… Checked up to …" | nothing shown |
| Error | card with Try again | same | line simply not drawn |
| No permission | no call made; server refuses a plain employee (brief handoff) | — | — |
| First time | no special state; the "How counted" sheet explains the rules | same | the line itself says what it is |
| Long name | name wraps, never cut | wraps | — |
| Team of 400 | 3 per list, total in "See all N", 25 per sheet page | same | — |
| Early in the month (4 Jan) | list B says "No one yet in January. This list starts again on 1 January, so it is short early in the month." List A can still hold a run from December | same | — |
| Hindi (about 30% longer) | draws; some names and dates stay in English | same | draws |
| Dark | uses the design-system dark tokens | same | same |
| 200% text | **not checked** | **not checked** | **not checked** |

## 6. Screen specs, with the exact words

English first. Hindi is machine-drafted and **needs a native check** before it ships.

### 6.1 The card (manager and HR)

Placed directly above "Pending for you". On a laptop it spans both grid columns and the two lists sit side by side (the grid already has a full-width class). On a phone the lists stack.

| Part | English | Hindi (draft) |
|---|---|---|
| Title | Absent without leave | बिना छुट्टी के अनुपस्थित |
| Right of the title (button) | How counted › | कैसे गिना › |
| Meta line (manager) | Up to Tue 15 Dec. Your direct reports. No leave application on record. | 15 Dec तक। आपके सीधे रिपोर्ट करने वाले। छुट्टी का कोई आवेदन दर्ज नहीं। |
| Meta line (HR) | Up to Tue 15 Dec. Everyone in {company}. No leave application on record. | {company} के सभी कर्मचारी… |
| List A heading, count | 7 or more working days in a row · 1 person / 4 people | लगातार 7 या अधिक कार्य दिवस · 4 व्यक्ति |
| List B heading, count | 7 or more working days this month · 7 people | इस महीने 7 या अधिक कार्य दिवस · 7 व्यक्ति |
| Empty list | (heading) · No one | कोई नहीं |
| Row, list A | **Anil Kumar** / 7 working days · 8 to 15 Dec ›  (laptop adds " · Noida store" and "See days ›") | 7 कार्य दिवस · 8 to 15 Dec |
| Row, list B | **Suresh Patel** / 8 working days this month | इस महीने 8 कार्य दिवस |
| More than 3 | "See all 4 ›" in the list heading, on the right | सभी 4 देखें › |
| HR, nobody | No one has been absent 7 or more working days without a leave application. Checked up to Tue 15 Dec. | किसी को भी… {date} तक जाँचा गया। |
| Loading | Checking who is absent… | जाँच हो रही है कि कौन अनुपस्थित है… |
| Error | Could not check who is absent just now. This is not an all-clear. [Try again] | अभी जाँच नहीं हो सकी… [फिर कोशिश करें] |

Rules the words follow: **no reason** is ever shown; no "AWOL", "absconding" or "unauthorised"; no red; days are a plain fact; sort is longest run, then name; one person is shown once (list B skips people already in list A). **Every row is the whole row as a button, at least 56 px tall.** Compact buttons sit on the right.

### 6.2 "How counted" sheet (one tap from the card)

Title **How this is counted**. Eight lines, each one sentence (text is in the prototype): only Absent days count; weekly offs and holidays on the person's own list neither count nor break a run; a leave application counts even while waiting, rejected or cancelled does not; any check-in punch removes the day; held and half days do not count; days before joining or after leaving, and today, do not count; a day when almost a whole branch is marked absent is left out; each person shown once; nothing shown is a reason. **Why it is here:** "explain every number that touches a person". It is the single answer to "why is my name here" and to the kill criterion about wrong names. **Could delete** (subtract pass): if she wants fewer parts, this is the one I would cut last.

### 6.3 "See all" sheet

Phone: bottom sheet up to 92% high. Laptop: centred, 600 px. Title "Absent without leave", **Close** on the right (44 px). Same meta line, same rows (store shown). 25 per list, then "Showing 25 of 49 · **Show 25 more (24 left)**". Escape closes. Tap a name goes to the destination (6.5).

### 6.4 The employee's own line

Calm box (border, not colour), above Pending for you, no dismiss.
- **List A, can apply:** "You were marked absent 7 working days (8 to 15 Dec). No leave application on record. If you were on leave, apply here." [Apply leave]
- **List B, can apply:** "You were marked absent 8 working days this month. No leave application on record. If you were on leave, apply here." [Apply leave]
- **Cannot apply (Q2):** "You were marked absent 8 working days this month. No leave application on record. You cannot apply for these days yourself. Ask HR." (no button)
- Hindi (draft): "आप 7 कार्य दिवस (8 to 15 Dec) अनुपस्थित दर्ज हैं। छुट्टी का कोई आवेदन दर्ज नहीं है। यदि आप छुट्टी पर थे, तो यहाँ आवेदन करें।" The Ask HR line ends "कृपया HR से पूछें।"

### 6.5 Where a tap lands (existing screens, **not changed by this slice**)

- **Manager** → the existing fix-the-day screen for that person (Time, then the person's month; bulk fix in `portal.js:21171`). The prototype draws a stand-in with a ribbon "Stand-in".
- **HR** → the person's existing attendance month. What HR can do there is whatever that screen allows today (**not checked**).
- **Employee "Apply leave"** → the existing Apply Leave form, nothing prefilled.

### 6.6 The shorter hero (phone only)

One row: status ("Not checked in yet", dot and words, never colour alone) on the left, **Today ▾** on the right (44 px). Under it, one full-width **Check In** (52 px). "Today ▾" opens the existing day strip inside the hero. Hindi: "अभी चेक इन नहीं", "आज", "चेक इन". This **changes the approved 076 design** (brief Q8 and 01a D12). It needs her yes. The check-in function itself does not change.

## 7. Accessibility and privacy

**WCAG 2.2 AA (nfr-budget section 7), for what I drew:**
- Every row and button is at least 44 px on a phone. The prototype counts them itself: **0 under 44 px, 0 text under 12 px, 0 pages wider than the screen** on the frames I ran (each frame prints this under "What is above the first screen"). Inline text links are not used on the card.
- Words beside every icon. The chevron on a row is not an icon; the row's name is its label. The bell and menu in the top bar are existing.
- Status is never colour alone ("Not checked in yet"; list counts in words). Nothing is red: red is for wrong or overdue, and an absence record is neither (principle 9).
- Sheets are dialogs with a title, a Close button that takes focus, and Escape. Keyboard focus outline is 3 px (the portal's own).
- Hindi, dark theme and 200% text: Hindi and dark drawn; **200% text not checked**.
- Reduced motion: the loading row stops pulsing.

**Privacy (who sees what, and least needed):**
- Manager: direct reports only. HR: their company, and store HR only their store (Branch permission, brief). Neither list shows a reason, a leave type or a punch time.
- The card is loaded by **its own call**, so Home's first paint stays names-free (brief section 15). Nothing is stored or kept in the browser. **Needed in the build:** no name in browser storage after logout.
- If an HR person is themselves on a list, their own row is hidden from their own tile and their manager sees it (brief section 11). **Not drawn;** goes to the BA.
- The employee sees the same fact in the same words.
- Sample people only in this prototype, tagged "Sample".

## 8. Usability test plan (High impact: a named list on a front page)

Five people in each group: five line managers on a 360 px phone, five HR people on a laptop. Prototype v1 on a real phone for the first group.

| Task | Success | What would change the design |
|---|---|---|
| "You open Home. Who needs a call today?" | Names the person in under 10 s without scrolling | Fewer than 4 of 5 → the card is not at the top enough, or the title is unclear |
| "Is that list right? How would you check?" | Opens "How counted" or the person's days | If nobody does, the sheet is hidden too well |
| "You have six approvals waiting. Where are they?" (360 px, tile showing) | Finds Pending's count without scrolling | Fewer than 4 of 5 → put Pending's count in the tile's head or reduce rows to 2 |
| HR: "Is anyone absent 7 days with no leave? Are you sure?" | Reads "Checked up to …" aloud | If they read "No one" as a promise without the date, bring the date into the title |
| Employee (frontline, Hindi): "What does this line mean? What would you do?" | Says "apply leave" or "ask HR" | If they read it as an accusation, soften the first sentence |
| Everyone: "How does this make you feel about being on it?" | Records only; no fear words | Any "accused" or "watched" answer → reopen the wording |

## 9. What the analyst must turn into acceptance criteria

1. **Tile placement and order:** manager and HR see the card directly above Pending for you; a plain employee never calls it; a manager with nobody sees no card; HR with nobody sees the "No one… Checked up to {date}" card.
2. **First-screen checks** (test by measurement on the live Home, not the prototype): at 390 x 844, a manager with 1+1 people sees the card and Pending's first row; at 360 x 780 the card fully and Pending's heading with its count; at 1440 x 900, an HR person with 3+3 sees the card and Pending's first row. Record the numbers.
3. **Phone hero:** at 768 px and below, the hero is the short version (status line, Today, one 52 px button); "Today" opens the existing day strip; laptop hero unchanged; check-in behaviour unchanged.
4. **Every number in the card equals its list** (count = rows after "See all"). "Up to {date}" is the last day checked.
5. **Rows:** names wrap; days and dates shown as in 6.1; no reason anywhere; sort longest run then name; one person once; "See all N" only when N is above 3 (or above the phone cap if UX-7 changes).
6. **Sheet:** 25 per list per page, "Show 25 more (n left)", Escape and Close work, focus returns to the button that opened it.
7. **States:** loading row, error card (never "No one" on failure), early-month wording, HR none, manager empty hides the card. A failed call never breaks Home (its own call).
8. **Employee line:** appears only while on a list; the three wordings in 6.4; no button in the Ask HR case; disappears when the list drops the person; works in Hindi.
9. **Taps:** manager row opens the existing fix-the-day screen for that person; HR row opens that person's month; "Apply leave" opens the existing form.
10. **Words:** never "AWOL", "absconding" or "unauthorised"; no red; no reason; "How counted" lines match the rules table in the brief (section 5), including "waiting leave counts as applied".
11. **Measure:** one statement count for Home for 20 and for 1,000 people (OPS-3); the card's own call within 500 ms at 600 people (OPS-4).
12. **A test that fails when the rule is removed:** "any punch removes the day" and "a held day does not break a run".
13. Persona scenarios carried from the brief (HR on their own row; transfer mid-run; Location Manager; multi-company) each need an AC or her written "out".

## 10. What changes from today (short list)

1. New card on Home for managers and HR, above Pending for you. Hidden for a manager with nobody.
2. New one-line notice on the absent person's own Home.
3. Phone: a shorter check-in hero (370 px down to 128 px, drawn). The rest of the hero sits behind "Today".
4. Nothing else moves. No strip, no collapsed cards, no policies move (UX-3).
5. Existing screens reached from a tap: unchanged.

## 11. The "not in this slice" list (for her, none drawn)

The Needs-attention strip; collapsing Leave balance, Holidays and Goals on a phone; a held-days chip; a day-3 employee nudge; a CXO count; a bell entry or an email; a report or download; a "handling" mark; a setting for the number 7; per-user ordering.

## 12. Heuristics and checks

- **Visibility of status:** "Up to {date}", "Checked up to", "Checking…". **Match with real world:** "working days", "no leave application on record". **User control:** Close, Escape, Back to Home, Try again. **Consistency:** reuses `hm-card`, `hm-row`, `hm-chip`, `hm-sheet` styles; no new component. **Error prevention:** no Apply button where it would be refused. **Recognition:** whole row names the person. **Minimalist:** one card, two lists, no reasons. **Help:** "How counted".
- **Walkthrough, manager, before:** open Home, scroll about two screens to Pending, no absence view on Home at all (01a section 3.3, read from the template). **After:** open Home, read the card, one tap.
- **Frontline bar (two minutes on a phone):** manager: open, read, tap, fix = under a minute in the prototype; employee: open, read, tap Apply leave. Not timed with real users.
- **Plain-language test:** passed on my own read. Not tested with someone new.
- **Refusals check:** no ranking (sort only by days, then name), no reason, no AI, no monitoring signal, no dark pattern, no bell, no nag. Nothing from the refusal list.
- **Red-team:** brand new manager (card explains itself); expert in a hurry (one tap); no data (hidden or "No one"); too much data (3 and "See all", 25 per page); network drops (Try again, never "No one"); not allowed (no call, server refuses); 100x data (paged); wrong name on the list (How counted, plus the person sees the same line and can answer it; **cannot recover without calling support if the days are wrong in the record**, which is the existing fix-the-day screen).

## 13. Learnings I expect to log after her feedback (not written yet)

1. A card that adds to a page needs the page's biggest block cut first; measure the page, not the card. (The hero was 370 of 626 px.)
2. A second summary that repeats the tile loses on a phone (strip: +96 px, pushed the tile under the fold).
3. A reorder from a brief is a claim about the page; check the page's own code for the item before drawing it (policies were already in Pending).
4. Show the measurement inside the prototype (above or below the fold, per block), not only in a document.
5. "Ask HR" with no button where the employee cannot act; a button that would be refused is not drawn.
6. A list heading can hold its own "See all N", saving a 48 px footer per list.

## Open questions (owner, and what each blocks)

| # | Question | Owner | Blocks |
|---|---|---|---|
| Q3, Q4, Q5, Q6, Q9 | As in section 4, drawn at the brief's defaults | Surbhi (Q5: BA) | The spec's rules |
| Q8 | After 1 or After 2 (I recommend After 1) | Surbhi | Home build scope |
| UX-3 | Drop the Policies move | Surbhi, engineer confirms on screen | Home build scope |
| UX-7, UX-8 | Phone rows per list; employee line from "on a list" or from day 3 | Surbhi | Card and line wording |
| ⚠ COMPLIANCE | Names on Home, HR company-wide view, employee line | `hrms-security-privacy-engineer` | The spec |
| Hindi | Native review of every Hindi line above | Surbhi or a native reviewer | Shipping Hindi |
| Live measure | Real Home at 360, 390, 1440, 200% text | `hrms-fullstack-engineer` | Trusting section 3 |

## Assumptions

- `[ASSUMPTION]` The portal opens as a home-screen app with no browser bar (so first screen = device height - 28 - 56 - 68).
- `[ASSUMPTION]` Line height 1.4 and the hero's day strip about 105 px tall; both are drawn, not read from the live page.
- `[ASSUMPTION]` The bottom bar labels (Home, Time, Pay, Team, More), the sidebar and the two existing screens are stand-ins.
- `[ASSUMPTION]` The Pending row for a policy is drawn from `portal.js:9250` and `:9486`; not seen live.
- `[ASSUMPTION]` Sample counts (1+1 for a manager, 4+7 and 12+49 for HR) are typical, not real. No count of real cases exists yet (brief Step 0).

## Handoff note

For the business analyst: section 9 is the list; ACs 2 and 12 need a measurement and a test that fails when the rule is removed. Do not turn the prototype's heights into requirements; they are drawn, not live. For the engineer: measure the live Home first, and confirm whether Pending already shows a policy row (UX-3). For security: section 7 and the Q7 compliance flag. **I disagree with the brief on one point (the Policies move) and with my own 01a on another (the strip); both are in section 4. I built the prototype so that her Q8 answer can be seen, not guessed.** Nothing was committed, pushed or deployed. No container was touched.

---

## Her decision on the design (21 Dec 2026)

Her words: "go with this design, yes to all five".

- **Design agreed: After 1.** Shorter check-in panel on phones, the absent tile directly above Pending for you, and no Needs-attention strip.
- **Q3 yes.** Someone who comes back drops off list A. List B keeps them until the month ends.
- **Q4 yes.** DTC Location Managers see only their direct reports on the tile.
- **Q9 yes.** Agency staff are left off both lists.
- **UX-7: 3 rows per list on a phone,** knowing HR's tile fills the first screen on a phone.
- **UX-3: Policies stay where they are,** because they already show inside Pending for you. The engineer confirms this on the real screen.
- Still unanswered and kept at the brief's defaults: Q5 (multi-company HR scope), Q6 (no "HR is handling this" mark).
