---
slice: 096-manager-bulk-attendance-fixes
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-04
status: draft
inputs: [01-product-brief.md (with Surbhi's decision, 4 Dec 2026), 01a-ux-opportunities.md, 07-devops-inputs.md §1, 086 01b and prototype-v2, ux-learnings.md]
---

# 096 Ask HR to fix several days, or several people, in one go

**Prototype:** `docs/slices/096-manager-bulk-attendance-fixes/prototype-v1.html` (a copy is in `/Users/mac/hrlocal-data/prototypes/096-manager-bulk-attendance-fixes/`). Opens in a browser. Phone 360 and laptop 1280, light and dark, English and a machine-drafted Hindi. **I have no Artifact tool in this run, so it is not published. The session that ran me publishes it.** Every name, date and number in it is Sample. No tenant data.

## Bottom line

1. **Two changes, no new page.** (M1) A "Last day" box on the two forms that exist. (M2) A button on Whole team, "Fix for several people", that opens a tick-list inside the same page.
2. **Bad news first: two open rulings change what the screens say, and one of them (D-2) is not in the brief.** D-1 is the shared sentence (ALV-418). **D-2 is new: counsel's "no employee Confirm" exemption covers a manager adding a time. It does not cover a manager's status fix, so those requests may wait for an employee who has no login.** See section 7.
3. **The server has two gaps this design cannot fix by drawing.** It checks "not in the future" on the first day only, and it has no limit on how many days a request covers. A box that stops at 7 days is a courtesy. The server must refuse too (section 8, AC-3).
4. **Not done:** no running page, no login, no measured tap targets. I looked once at the prototype in a browser at phone and laptop width and fixed what that showed.

## 1. Frame

A line manager (a branch head, phone or laptop), after a reader failed or a person was wrongly marked Absent for a week, wants to ask HR to fix it without typing the same sentence again and again.

**Serves:** line manager. **What changes for the others:**

| Persona | What changes |
|---|---|
| **HR Manager** | Receives requests as today, one per person, each with a day count and the manager's name. **Still decides each one.** Gets "One of 11 sent together" on the stamp. Nothing new to learn. More requests can arrive at once (DevOps OPS-3). |
| **Employee** | Sees one request for the run of days, with the manager's name and the sentence. **Never sees how many other people were sent with it.** Confirm block only if the company has it on (D-2). |
| **CXO** | Nothing. No count of who files for whom. |
| **Frontline employee** | Nothing on their phone. Their manager's phone is the screen. |

**One-way rule check:** it makes the manager's work easier and does not make the employee's worse: every request moves a day up only, the employee still sees it, and HR decides.

## 2. Evidence, and what I did not do

| Label | What |
|---|---|
| **Read (proven)** | `origin/dev` 4fa61064, fetched 4 Dec 2026 (shared checkout is stale). `portal.js`: `acForm`, `acSubmit`, `acReqCard` (~7686-7860), `trChips`, `trDay`, `trAskForm`, `trSubmit` (~17560-17735), `hdl*` (~17775-18130). `attendance_correction.py`: `REASONS`, `raise_for_report` (~2443), `_refuse_outside_filing_window`, `manager_filing_window_days`, `_shape`. `held_team.py` (cap 50, 30 sends an hour). `punch_fix.py` ~676-725 (Confirm). `overrides/attendance_request.py`. 086 `01b` and `prototype-v2.html`. |
| **Not done** | No login, no tenant, no screenshots of the real page. "Today" below is code reading. Nothing timed or measured. Hindi not read by a native speaker. |
| **Surfaces searched for "does the portal do this already?"** | Month page form, Whole team form, held-day form, Held view, `raise_for_report`. No range box and no multi-person send exist. Other modules, and Desk, not searched. |

## 3. Benchmark

Unchanged from `01a` §2 and the brief §3 (read on 4 Dec 2026, search summaries only, nothing seen running). Keka and greytHR let a manager write the result straight in. **Not copied.** HR decides each request.

## 4. Findings (code reading)

| ID | Impact | Kind | Size | Severity | Finding |
|---|---|---|---|---|---|
| R1 | High | Fix | S | P2 | Both forms send `from_date` only. `raise_for_report` already accepts `to_date`. A run of five days costs five forms. (`acSubmit`, `trSubmit`) |
| R2 | High | Fix | S | **P1** | **No cap on days.** The server takes any span. The 7-day limit must be enforced there, not only by the date box. |
| R3 | High | Fix | S | **P1** | **The "not in the future" check reads `from_date` only.** A range ending tomorrow passes. |
| R4 | High | New | M | **P1** | **ALV-419 Confirm covers a manager's added time only** (`manager_adds` needs a time). A status fix has no time, so on a company with Confirm on the request waits for the employee. For a person with no login that wait has no end except the register signing (088). One range request makes this one problem instead of five; a bulk send makes it fifteen. Not traced: what an unconfirmed request does to the salary slip. (D-2) |
| R5 | Medium | Improve | S | P2 | The brief found no paid-month guard in `attendance_correction.py` or the override. A range can reach further back than a single day does today. Engineer to settle. |
| R6 | Medium | Unknown | S | P2 | What the server does with a weekly off, holiday or leave day inside a range: skip it, or refuse the whole request. The override refuses Holiday and On Leave days (ALV-476 note). **Not checked.** The design assumes "skip", and says so on screen. |
| R7 | Medium | Unknown | S | P3 | Whether a 5-day request counts once or five times against the monthly limit (brief Q4). No allowance line is drawn. If it counts five, one is needed. |
| R8 | Medium | Keep | | | **Keep:** the button is absent where the server would refuse (`can_raise`); one press, one call (`acSending`); a refusal keeps what was typed; the employee's request card already prints the manager's stamp (`acReqCard` prints `explanation`). |
| R9 | Low | Improve | S | P3 | The native date box shows the device's own order (12/11/2026 on one machine, 11/12/2026 on another). Each form prints the day as "Thu 12 Nov 2026" beside it. |

## 5. The design

### 5.1 M1 — one person, a run of days (month page and Whole team)

**Flow.** She taps the first wrong day (as today), picks a reason, and now sees **Last day**. It is already set to the first day, so doing nothing asks for one day, exactly as today. She moves it to 16 Nov, types one sentence, taps **Ask HR to fix 5 days**.

| Part | Words (English) | Notes |
|---|---|---|
| Label | **Last day** · "Up to 7 days" | Date box, 16 px text, 44 px tall. `min` = first day, `max` = the earlier of first day + 6 and today, so only days that fit can be picked. |
| Help | "First day: Thu 12 Nov 2026. Leave the last day as it is to ask for one day only." | |
| Reasons for several days | Only: Missed Punch Both Ways, Marked Absent by Mistake, Work From Home, On Duty, Field Work, Training. Line: "Several days: only reasons that put a day right are offered. A reason that lowers a day, or needs its own words, is for one day at a time." | ⚠ D-3. A reason already chosen that is not on the list is cleared, not silently kept. One day keeps today's list of nine. |
| Covers (month page) | "Covers 5 days, 12 to 16 Nov 2026. 4 Absent, 1 weekly off." then "Sun 15 Nov is a weekly off. It is left as it is." | The month page knows each day. The second line is **uncertain (R6)**. |
| Covers (Whole team) | "Covers 5 days, 12 to 16 Nov 2026." | That page holds only the tapped row, so it cannot list the days. Refusals come from the server. |
| Line above the button | One day: today's words, "HR decides this. Your name goes on the request, so they know you are standing behind it." Several: "HR decides once, for all 5 days. Your name goes on the request." + (Confirm on) " Ravi is asked to confirm in the app." | The second sentence is ⚠ D-2. |
| Button | "Ask HR to fix 5 days" (month page) · "Send 5 days to HR" (Whole team) · one day: today's words | Never greyed. A press with something missing says what, beside the box, and moves focus there. |
| Sending | Button says "Sending… please keep this page open". | One press, one call. |
| Sent | Month page: green banner "**Sent to HR.** 5 days, one request. HR will decide once." The 4 Absent days turn to "Waiting for HR". Whole team: the row says "Waiting for HR" and a banner names the range. | |

**Errors (exact words).**

| Case | Words |
|---|---|
| Last day before first | "The last day cannot be before the first day." (the server's own) |
| Last day after today | "You cannot raise a correction for a day that has not happened yet." (the server's own) |
| **Range over 7 days** | "7 days at most in one request. The last day you can pick is 18 Nov 2026. For more days, send a second request." Red box under the date, box outlined red. |
| **A day already waiting with HR** (month page, known in advance) | "Ravi already has a request waiting with HR for Tue 17 Nov. One request cannot cover it. Pick a last day before Tue 17 Nov, or wait for HR." |
| Same, on Whole team (found by the server) | "Nothing was sent. Ravi already has a request waiting with HR for Sat 14 Nov. One request cannot cover it. Send the days before Sat 14 Nov, or wait for HR. What you typed is still here." |
| No reason picked / no sentence | "Choose what went wrong." / "Write a reason so HR can decide." |
| Offline | "Nothing was sent. You are offline. What you typed is still here. Connect, then press Send again." |
| Answer lost | "We did not get an answer from the office. It may have gone through. Please do not send again. Check Ravi's month for "Waiting for HR" first." |

### 5.2 M2 — several people (Whole team)

**Entry.** A button beside the chips: **Fix for several people**. It shows only where at least one row has `can_raise`. It opens a view in the same page (like Held). "← Back to the whole team" returns.

**The view, top to bottom.**

1. Title "Ask HR to fix the same days for several people" and one line: "Pick the days, say what went wrong, tick the people. Each person gets their own request, and HR decides each one."
2. **Pointer, not a flow:** "A reader down for the whole store? Tell HR. They can repair every day for everyone at once." (Store-wide outage stays HR's.)
3. **First day** and **Last day** (up to 7 days; same box, same limits and errors as M1).
4. **What went wrong?** (the six reasons; one for the whole send; shows "The day would be marked Present.") A person who needs a different reason goes in a second send.
5. **Each ticked person has their own reason box.** A checkbox "Use the same reason for everyone ticked" is above the list (D-1 decided, see v3 changes).
6. **The list: one row per person**, not per day. "12 people" and **"Tick everyone you can fix on this page (10)"**.
7. A bar that sticks to the bottom: "**10 people ready** · HR decides each one. Your name goes on each. [Send 10 to HR]".

**Who is listed.** People with at least one Absent day in the range. Everyone else is left out, with the line "2 people are not listed: they have nothing to fix on these days." No one is named there.

**A row.**

| Kind | What it shows | Tick? |
|---|---|---|
| Can fix | Name, then "Absent on Thu 12 Nov" or "Absent on 4 of 5 days". Tick makes the row's own box appear: "Reason for Ravi · Required". | Yes. The whole row is the target. |
| Already waiting with HR | "Already waiting with HR for Thu 12 Nov. Nothing more to send." and a tag "Waiting for HR". | No box, no tick. |
| Held | "Held on Thu 12 Nov: a punch is missing. Send the time from the Held view." and a tag "Held". | No. Held keeps its own bar (086). |
| Sent just now | "Waiting for HR. You sent this just now. HR will decide." | No. |
| No login, company asks for Confirm | An extra line "No login, so cannot confirm in the app." **Still tickable.** | ⚠ D-2 |

A ticked row with an empty box says "Add a reason to include Ravi." and is not counted as ready.

**⚠ DECISION D-1: does one shared sentence meet ALV-418?** (Owner: Surbhi, with counsel. Blocks: M2's wording, not M1.) The design works both ways with **one box to keep or delete**:

| If counsel says | Do this | What does not change |
|---|---|---|
| A copied sentence is enough, as long as each request carries it and the manager can see and change it per person | Keep the box. The sentence is copied into each ticked row's own box; any box can be edited | Rows, bar, confirm, HR's view |
| **Each reason must be typed for that person** (086's rule: "no copied reason") | **Delete the shared box.** Each ticked row shows an empty box. The help line changes to "Write a reason for each person you tick. HR needs a reason on every request..." | Same |

My recommendation: ask counsel the strict question first, because 086 refused a copied reason for held times. A reader outage is a true shared reason, so I expect the copy is acceptable, but I am not the one to say. The prototype has a switch (top bar, "D-1") that shows both.

**Cap.** 50 people in one send, as 086. More than 50 ticked: the bar adds "50 at most in one send. The first 50 go now; 6 stay here for the next send." The confirm lists exactly the 50. A page holds 50 people ("Showing 1 to 50 of 56 people", Previous, Next); ticks stay across pages **in memory only**.

**The confirm** (a dialog on laptop, a bottom sheet on phone; `role="dialog"`, Escape and "Go back" close it): "Send 10 requests to HR?" · "Your name goes on each request. HR decides each one. Each person gets one request, for the days you chose." [Confirm on: "Each person is asked to confirm in the app."] · reason and days ("Marked Absent by Mistake · 12 Nov 2026") · a list, one line per person with their own sentence (scrolls after about 5) · **Go back** and **Send 10 to HR**. Nothing pre-ticked, no guilt wording.

**The result.** A banner above the list, then each row speaks for itself.

| Case | Banner | Rows |
|---|---|---|
| All sent (green) | "10 of 10 sent to HR. HR will decide each one." | Each becomes "Waiting for HR. You sent this just now. HR will decide." |
| **Mixed** (amber) | "Sent 8 of 10 to HR. 2 not sent. The reason is on each one below." + "Go to the first one" | Sent rows as above. Refused rows stay ticked, keep their sentence, and get a red box: "**Not sent.** [sentence] Change the reason or untick, then send again." The bar says "2 not sent. Change the reason or untick, then send again." The refused row is not "ready" until she edits it. |
| **All refused** (red) | "Nothing sent. 10 not sent. The reason is on each one below." | Every row has its red box. |
| Offline (red) | "Nothing was sent. You are offline. What you typed is still here. Connect, then press Send again." | Unchanged |
| Answer lost (amber) | "We did not get an answer from the office. Some requests may have gone through. Checking now, please do not send again." Then "Checked with the office. 8 of 10 are now waiting with HR. 2 still ready." | Those that went turn to "Waiting for HR" |

**Per-row refusal sentences** (the server's sentence wins when it names a real day or number; the engineer matches these to the real ones):
- "Already waiting with HR. Someone sent a request for this day a moment ago, so nothing more is needed."
- "12 Nov is already a day off for Meena (leave or holiday), so there is nothing to fix."
- "This day is more than 5 working days old, so it is outside the filing window - ask HR to correct it. The oldest day you can file for is 18 Nov 2026, counted in working days." (the server's own sentence)
- Anything else: "Could not send this one. Nothing was filed for it. Try again." No raw server text.

### 5.3 HR sees it (existing request card, two small additions)

- Dates line: "Ravi Kumar · 12 Nov to 16 Nov 2026 · **5 days**" (the day count is new).
- The manager's stamp keeps its words ("Raised by Sunita Rao (ID), their reporting manager, on behalf of the employee.") and, for M2, ends with **"One of 11 sent together."** No new field is needed: the sentence goes on the stamp when the request is made (wording is the engineer's).
- HR decides each request with the buttons that exist. **Not in this slice:** a filter by "sent together", deciding all 11 at once (H2), a count per manager.

### 5.4 The employee sees it

- Month page and My requests: the card that exists, now with the range: "12 Nov to 16 Nov 2026 · 5 days · Waiting for HR", the manager's sentence and the stamp. **It never says how many other people were sent with it.**
- Day sheet for any day in the range: "A request for 12 to 16 Nov is waiting for HR. Sunita Rao sent it." **Check, not drawn from code:** does each day's sheet find a request that spans it? (`own_day_state` handles ranges; I did not trace the sheet.)
- Confirm company: the existing block, "This was sent for you. Is it right?" with "Yes, it is right" and "Not right". Not-confirm company: "You do not need to do anything. HR will decide, and you will see the answer here."

**⚠ DECISION D-2: employee Confirm on a manager's status fix (ALV-419).** (Owner: Surbhi, with counsel; the engineer first says what an unconfirmed request does to the salary slip.) Today's code asks the employee to confirm every request somebody else files, **except** a manager adding a time. So if the company has Confirm on, M1 and M2 requests wait for the employee. People with no login cannot confirm. *Options:* (a) **Counsel extends the exemption to a manager's move-up fix that HR decides** (my recommendation: HR still decides, the manager's name is on it, the change is in the employee's favour). Then delete the amber Confirm sentences. (b) **Keep Confirm.** Then people with no login need a clear line, and bulk sending to them is pointless; I would hide the tick for them as 086 did. The prototype draws the line and leaves the tick, so that you can see it, and has a switch "D-2". **Risk if it waits:** release to production is blocked; building first risks requests that wait for ever.

### 5.5 States

| State | What the person sees |
|---|---|
| Loading | The existing "Loading…" with "Try again" after a timeout. |
| **Empty (M2)** | "Nobody needs fixing on Thu 19 Nov." "People appear here when they are marked Absent on the days you pick, and have no request waiting. Pick other days to look again." Button "Pick other days". |
| First time | The line under the title is the help. No tour. |
| Nobody reports to you | Today's sentence; the button is not shown. |
| **Range over 7 days** | Error under the dates (5.1). In M2 the list is hidden until the dates fit. |
| **Day already waiting** | M1: error before sending. M2: that person's row has no tick. |
| **Over cap** | Bar line (5.2). |
| Sending | "Sending 10… please keep this page open". Takes more than 10 seconds: the lost-answer path takes over. |
| Typing, then the network drops | Everything typed stays on the page. **Nothing in `localStorage` or `sessionStorage`** (shared handsets, as 086). Reloading loses it; the bar makes unsent work visible. |
| A team of 400 | Pages of 50 people. The bar counts ticks across pages. The confirm list scrolls. |
| Hindi (30% longer) | Bar and chips wrap and never clip. Machine-drafted Hindi is in the prototype's switch; **needs a native reader**. |

### 5.6 Phone (360 px)

One column. A person is a card; the tick and name are the whole top row (56 px). The sentence box is full width, 16 px text, 44 px tall. Date boxes sit side by side and wrap. The send bar sticks to the bottom of the page above the portal's bottom bar; the confirm is a bottom sheet. Same rules as 086, which are the product's own `@media(max-width:768px)` rules; the prototype's phone frame copies them. **Not measured:** 200% text, 3G timing, tap targets in a browser. P3 until measured.

## 6. Privacy and accessibility

**Privacy.**
- **Who sees what:** a manager sees only her direct reports (the server refuses the rest, as today). The list shows presence ("Absent on 12 Nov") and **never a reason for absence**. Leave and holiday people are not named as such; they are simply not listed.
- **The sentence** is free text and can hold health or family detail. It stays visible to HR, the person and the filing manager only, and appears in no log, error, refusal sentence, bulk response or notification (as 086 SEC rules).
- **The employee never sees the batch size.** HR does.
- **No watch view:** no count per manager, no ageing colours, no reminders.
- No `localStorage`; Back after logout shows nothing from cache.

**Accessibility (WCAG 2.2 AA).** Every box has a visible label. Ticks are real checkboxes, the row is the label, 24 px box in a 56 px row. Tick changes update the page in place (no redraw), so the keyboard stays put. Banner is `role="status"`, errors and refusals are `role="alert"`. The confirm traps focus, closes on Escape and returns focus to Send. Colour is never alone: every state has words (Held, Waiting for HR, Not sent). Text 12 px or more. Dark theme drawn.

## 7. Decisions needed from Surbhi

| ID | Question | Owner | Blocks | My recommendation |
|---|---|---|---|---|
| D-1 DECIDED (Surbhi, 4 Dec 2026): each person own reason, optional copy checkbox. Was: Does one shared sentence (copied into each person's box) meet ALV-418? ⚠ COMPLIANCE | Surbhi with counsel | M2 wording | Ask counsel the strict question. Design needs one box deleted if the answer is no (5.2). |
| **⚠ D-2** | Does employee Confirm (ALV-419) apply to a manager's status fix? ⚠ COMPLIANCE | Surbhi with counsel; engineer first on the slip effect | Release to production | Extend the exemption to a manager's move-up fix that HR decides (5.4). |
| D-3 DECIDED (Surbhi, 4 Dec 2026, yes) | Reasons offered for several days: the six that put a day right, not "Other", not Forgot to Punch In/Out (brief Q3). | Surbhi | M1 and M2 reason list | Yes, as drawn. |
| **⚠ D-4** | "Tick everyone you can fix on this page" is a new control the brief did not list (it left out "select everyone Absent"). It saves 14 taps for 15 people. The confirm still lists every name. | Surbhi | One checkbox | Keep it. Delete it if you fear rubber-stamping. |

**Engineer questions (not for Surbhi):** R2, R3, R5, R6, R7 above; whether the HR review screen has a bulk approve (brief Q6); the data call for a person-level list (Whole team returns day rows, 50 a page; M2 needs one row per person, and must refuse to fill past 50 per send).

## v2 changes (4 Dec 2026, round 1 feedback)

**Feedback (Surbhi):** "i couldn't see held days very clearly it only felt to be for the absent days." Her choice: keep held days separate, make it clear. Prototype: `prototype-v2.html` (v1 untouched).

- **Said plainly what the screen is for.** On the several-people screen and on Whole team: "This screen is for Absent days only. Held days (a punch is missing) need a time, not a reason. Fix those in the Held view." (Hindi drafted by machine, needs native review.)
- **A held-days line near the top of both screens.** It counts held days on the picked dates (Whole team: the 3 in the Held chip). Amber when above zero: "3 held days on these dates need a time. Not fixed here." with the button "Open Held view (3)". At zero it is a quiet line: "No held days on these dates." The count follows the dates, so it changes as the manager changes them.
- **Held days are still not in the list.** Rohit Malik now has 3 held days in the sample (was 1) so the count matches the chip. His row stays greyed with "Held" as in v1.
- **Not changed:** the Absent list, the form, the confirm sheet, every state and every review control.
- **Rung:** configuration of existing text and one existing button style. No new component, no new page. The button opens the existing 086 Held view; in the prototype it shows a note because that page is not drawn here.
- **For the analyst:** acceptance criteria needed for (a) the scope sentence on both screens, (b) the held count equals the number of held days for the people the manager may see on the picked dates, (c) the button opens the Held view, (d) the zero state shows no button. **Question for the engineer:** can the Held view open with the dates already set? If not, the button opens it unfiltered. No new ⚠ DECISION.

## v3 changes (4 Dec 2026, round 2 feedback)

**Feedback (Surbhi):** "the reason should be separate for different employees if required there could be a checkbox that copies the same reason for all request. D3 is a better approach." Prototype: `prototype-v3.html` (v1 and v2 untouched).

**Decided: D-1 (Surbhi, 4 Dec 2026).** On the several-people screen every ticked person has their OWN reason box. The always-on shared sentence box is gone. Above the list there is one checkbox, "Use the same reason for everyone ticked". When ticked, one box "Reason for everyone ticked" appears and its words are copied into every ticked person's box.
- **Typing in the shared box** copies into every ticked person's box as you type. If you had edited one person's box before, typing in the shared box replaces it. Edit a box after that and it stays yours.
- **Someone ticked after the checkbox is on** gets the copy, if their box is empty. A box that already has words is not overwritten.
- **Unticking the checkbox** wipes nothing. Every box keeps what it has. The shared box goes away.
- **ALV-418 (a reason on every request):** met, because every request still carries its own reason text and the send is blocked for a ticked person with an empty box. Whether counsel needs to see the copied-reason design is not decided here. That stays with Surbhi and counsel.
- Removed: the D-1 review toggle and the "D-1" tag.

**Decided: D-3 (Surbhi, 4 Dec 2026).** For several days, only the six up-moving reasons are offered. No "Other", no Forgot to Punch In/Out. The tag is removed.

**Still open, untouched:** D-2 and D-4.
**Rung:** one existing checkbox and the existing text box. No new component.
**For the analyst:** acceptance criteria for (a) per-person reason required, (b) the checkbox copy rules above (type, tick later, untick), (c) the server receives each person's own text. AC-16 is replaced by these.

## 8. For the business analyst: turn these into acceptance criteria

1. **AC-1** The month-page and Whole-team forms show "Last day", set to the first day, with `min` and `max` as in 5.1. Doing nothing sends one day, as today.
2. **AC-2** A range sends one `raise_for_report` call with `to_date`; one request, one HR decision.
3. **AC-3 (server)** The server refuses a span over 7 days and a `to_date` after today, in the words in 5.1, **whatever the screen sent**. Test with a call that bypasses the page.
4. **AC-4** The window and direct-report rules hold for the whole range; a paid-month guard decision is recorded (R5).
5. **AC-5** A range containing a weekly off, holiday or leave day behaves as the engineer confirms (R6); the screen's line matches it.
6. **AC-6** More than one day offers only the six reasons; a chosen reason not in the list is cleared.
7. **AC-7** A sentence is required on every request (ALV-418); the server refuses an empty one.
8. **AC-8** A day already waiting: M1 month page refuses before sending; the server refuses with the sentence in 5.1.
9. **AC-9** M2 sends one request per person, same range, same reason, each with its own sentence; at most 50 per send; extra ticks stay for the next send. The call returns a result per person.
10. **AC-10** Per-person result: sent, or a sentence. A refused row keeps its tick and sentence and is not "ready" until edited. The bar and banner counts match the rows.
11. **AC-11** A person who is Held, or already waiting, has no tick.
12. **AC-12** Offline and answer-lost states match 5.2; nothing sent twice; nothing in browser storage (test).
13. **AC-13** Reuse 086's rate limit (30 sends an hour), day-row lock and per-row commit. Time a 50-person send on a copy against the budget (a call over 2 s is not one blocking request).
14. **AC-14** HR card shows the day count; the stamp ends "One of N sent together." for M2. No new field.
15. **AC-15** The employee's card and day sheet show the range and the manager's name, **not** how many others. Check each day in a range finds the request (5.4).
16. **AC-16** D-1: with the shared box on, the sentence is copied into each unedited ticked row and the server receives a per-request sentence either way. With it off, no box.
17. **AC-17** D-2: the Confirm sentences show only when the company has Confirm on and the ruling says it applies; the no-login line matches the ruling.
18. **AC-18** Tap targets 44 px on phone; field text 16 px; the Confirm dialog traps focus and closes on Escape.
19. **AC-19** Hindi strings checked by a native reader before release.
20. **AC-20** No per-manager count anywhere. The "Fix for several people" button is absent where no row can be raised.

## 9. Check before hand-off

- **Heuristics:** status (banner, per-row state); control (Go back, Escape, nothing sent without the confirm); error prevention (only fitting dates are offered, reasons narrow, confirm lists names and sentences); minimalist (no new page, one new box on each form, one button on Whole team).
- **Persona walk, 15 people, one outage day:** today about 60 taps and 15 typed sentences (estimate from code, not timed). Now: pick day, pick reason, type once, tick all (1 tap), Send, Send: about 5 taps and 1 sentence. One person, 5 days: 25 taps and 5 sentences, now 4 taps and 1 sentence.
- **Frontline bar (two minutes on a phone):** plausible, **not timed. Experiment.**
- **Refusals:** no skip-HR, no one status stamped by the manager, no watch view, no AI, nothing pre-ticked. Reasons move a day up only.
- **Red team:** a manager with 400 people (pages and cap); a stale list (per-row refusals); offline (kept); two managers on one person (server refuses the second); an employee who leaves mid-range (engine refuses, not re-checked for ranges); HR drowned (OPS-3, outside this design, flagged).

**Usability test (High impact):** five branch heads on a phone. Tasks: fix one person's week; fix an outage day for ten people; recover from a refused row. Success: each done in under two minutes, with no help, and the person can say what HR will do next. Change the design if two or more cannot find "Fix for several people" or tick the wrong people.

## 10. Subtract pass

**Removed:** a batch id and a "sent together" field (a sentence on the stamp does the job); a per-person date range in M2 (everyone shares one range); a reason per person (one reason per send); a filter by batch and a bulk decide for HR; mixed held and other rows; a per-manager count; a "select everyone Absent on 12 Nov" button apart from the tick-all box; a draft or saved list; the day-by-day list on the Whole team form (that page does not hold the days). **Kept, and why:** the tick-all box (D-4); the weekly-off line (only on the month page, marked uncertain). Nothing else could be removed and still meet "many people at once, 7 days".

**Rung:** customisation (M1: a box on a form) and new code, small (M2: one wrapper beside `send_held`, one view). Configuration and "already there" rejected: no setting gives a range box or a many-person send. New DocType: not needed.

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| D-1 | Does a shared sentence copied into each box meet ALV-418? | Surbhi with counsel | M2 wording |
| D-2 | Does employee Confirm apply to a manager's status fix? What does an unconfirmed request do to the salary slip? | Surbhi with counsel; engineer | Release to production |
| D-3 | Six reasons for several days, not "Other"? | Surbhi | Reason list |
| D-4 | Keep "tick everyone on this page"? | Surbhi | One checkbox |
| R5-R7 | Paid-month guard over a range; weekly off, holiday and leave inside a range; monthly limit once or per day | Engineer | AC-4, AC-5; an allowance line |
| Q6 | Does HR's review screen have a bulk approve? | Engineer | Whether HR's queue is a risk |

## Assumptions

- [ASSUMPTION] Code is as read at `origin/dev` 4fa61064 on 4 Dec 2026. Nothing was run or measured.
- [ASSUMPTION] A weekly off inside a range is skipped, not refused (R6). The month-page line says so and is tagged uncertain.
- [ASSUMPTION] The "One of N sent together." sentence can go on the existing stamp with no new field.
- [ASSUMPTION] The filing window is blank at the tenant (no limit). If it is set, the first day's `min` becomes the oldest day allowed and the form says so.
- [ASSUMPTION] The server can return one result per person from a many-person call, as `send_held` does.
- [ASSUMPTION] Hindi strings in the prototype are machine drafts.

## Kill criteria

Stop and rethink if: the engineer finds a request over a range skips the window, direct-report or paid-month rules (the design then needs a server fix first); a range counts against the monthly limit once per day without anyone choosing that; counsel says every request filed for another person needs the employee's Confirm and most affected staff have no login (M2 then reaches almost nobody who needs it); or HR says they cannot decide this many requests inside the pay period.

## v4 changes — agreed design (Surbhi, 4 Dec 2026)

Surbhi, verbatim: "D-2 skip confirm, D-4 remove it, design agreed". **`prototype-v4.html` is the agreed design.** v1 to v3 are kept.

- **D-2 decided: skip.** A manager's status fix (one day or several) does **not** ask the employee to confirm, even when the company has employee Confirm on. Removed from the prototype: the D-2 review toggle, "is asked to confirm in the app", "No login, so cannot confirm in the app", and the employee "This was sent for you. Is it right?" block. The employee sees "You do not need to do anything. HR will decide, and you will see the answer here." AC-17 now reads: no Confirm sentence or block appears for a manager's status fix, on any company.
- **D-4 decided: remove.** The "Tick everyone you can fix on this page" checkbox is gone, with its tick-all wiring. The manager ticks people one by one. The review button now ticks the first three people one by one.
- **Unchanged, stated plainly:** editing the shared reason box re-copies it into every ticked box, **including boxes the manager edited by hand**. This stays as drawn; Surbhi did not ask to change it.
- **Decisions list:** D-2 and D-4 are closed. D-1 (shared sentence and ALV-418) was not mentioned in this round, so it stays as its own earlier ruling and is not closed here. No new ⚠ DECISION.

## v5 changes — employee is shown the change (Surbhi, 4 Dec 2026)

Surbhi, verbatim: "Showing the employee the changes and a link to raise concern should suffice." This answers security finding **01c ⚠ C1**: with D-2 the employee neither confirms a manager's status fix nor sees it on a notice. **`prototype-v5.html`** changes screen 5 only. Everything else is v4. v1 to v4 are kept.

**What the employee sees (My requests and the day sheet), in two states:**
- **Waiting for HR:** days ("12 Nov to 16 Nov 2026 · 5 days"), what they become ("Absent to Present"), who sent it and when, the manager's reason, and "HR decides this. Nothing on your days changes until then. You do not need to confirm it."
- **Approved by HR:** the same facts plus "HR approved this on 17 Nov 2026. What changed: 12 to 16 Nov now show Present instead of Absent." The day sheet says "HR approved a request from Sunita Rao... This day changed from Absent to Present."
- **Raise a concern** is a button on the request and a link on the day sheet. It opens one box ("What is not right?", required, "Only HR will read this") and "Send to HR". After sending: "Sent to HR. HR will read it and reply here. Your day stays as it is until HR decides." The review bar has buttons for each state. It is still never told how many other people were sent.

**Reuse (read at origin/dev 4fa61064, the code did not change):** the nearest route is 087's "Not right" block, `pfxConfirmBlock` in `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js:6877-6930` (button 6908, "What is not right?" box 6917, "Send to HR" button), fed by `punch_fix.py:885-889` (`can_not_right`) and `punch_fix.confirm(name, ok, reason, time)` at `punch_fix.py:1369`, which stores the words in `alvoraa_disputed_on` and `alvoraa_dispute_reason`. **It does not reach a status fix:** the day-sheet request is built only when `is_punch_fix(r)` is true (`punch_fix.py:224-225`: the request has a time or a set-aside punch), and a status fix has neither. I found no grievance or ask-HR route in the searches of `*.js`, `*.py`, `*.html` for "grievance", "raise a concern" and "not right". **So the one-box form is marked New:** same words, same two fields, one extension so a status fix can carry a concern. **Not checked:** whether other routes (a Feedback doctype, HR helpdesk) are switched on for a tenant; I searched code, not settings.
- **Not in this slice:** replying inside the portal, a concern on a request HR has declined, a concern that changes the day by itself (HR still decides). ⚠ **Open for the engineer and counsel:** the existing "Not right" reason is printed on the monthly notice (portal.js:6919). For a status fix I drew "Only HR will read this" — confirm which is lawful before build.
- **Subtract pass:** I removed nothing from v4; the added lines are the facts Surbhi asked for, one button and one box.

**Surbhi, 4 Dec 2026, on the v5 concern form:** "Private to HR". Only HR reads a concern. It is never printed on the monthly notice and never shown to the manager.

## v6 changes (Surbhi, 4 Dec 2026)

> "Instead of saying raise a concern, any query? Reach your HR."

- The employee's button on the request card, and the link on the day sheet, now read **"Any query? Reach your HR."** instead of "Raise a concern".
- Nothing else changed. The form behind it is the same, and only HR reads it.

## v7 changes (Surbhi, 4 Dec 2026)

> "Link not button"

- On the request card, "Any query? Reach your HR." is now a text link, not a button. It matches the day sheet, which already used a link.
- Nothing else changed.

**Surbhi, 4 Dec 2026:** "Go ahead, just improve the fore mentioned text in real implementation". v7 is agreed. The one exception to prototype parity: the engineer may polish the wording of "Any query? Reach your HR." at build. It must stay a short, friendly question pointing to HR, and stay a text link. The final words go in the implementation notes.

## v8 changes (Surbhi's decisions, 4 Dec 2026)

**`prototype-v8.html`** = v7 plus the HR side of the employee's query. v1 to v7 are kept. Screens 1 to 3 are unchanged.

**Decisions this follows:** the employee's query is private to HR and is delivered as a **ToDo to each HR user in scope** (not stored on the request). HR does not reply in the app. Nothing blocks payroll.

**Screen 4 (HR) now draws:**
1. **The bell and the To Do.** Bell: "Ravi Kumar sent HR a query about a request filed by Sunita Rao." (AC-116, no query text). The To Do holds the words: "Query from Ravi Kumar, 17 Nov 2026", the request it is about, and the employee's text. Only HR users who look after Ravi get either. Nothing goes to the manager or the employee. No email.
2. **One line on the request card:** "Ravi Kumar sent HR a query about this request. Read it in your To Do." It shows only when a query exists, only on HR's card, and never carries the query text. **Recommendation for the engineer, not checked in code:** work out "a query exists" by looking for the To Do on that request, so nothing is added to the request that the manager could read. If that lookup is not cheap, drop the line; the bell and the To Do are enough. This replaces the v7-era idea in AC-115 of printing the words on the card.
3. **AC-121 on HR's existing before-payroll card.** The card is drawn as it is today (`portal.js:7011-7035` at origin/dev 4fa61064, data from `before_payroll`, `punch_fix.py:1230`): heading "N changes not yet confirmed this month", the line "A salary slip cannot be submitted...", then one row per person with "Not yet" and Withdraw. **One new line under that sentence:** "3 requests filed by managers are still waiting for HR this month. They do not stop payroll." It is a count, with no names, for the current calendar month and for the people HR looks after. **Catch:** today the card is not drawn at all when no change is unconfirmed (`portal.js:7010`), so the count line has to show on its own in that case.

**Screen 5 (employee):** the sent message now reads "Sent to HR. Your day stays as it is until HR decides." ("and reply here" removed.)

**For the analyst:** AC-112 and AC-117 follow this. AC-115 becomes the one-line card pointer above (not the text). AC-116 gains "the words live in the To Do". AC-121 is the count line.

**Subtract pass:** removed the query text from the card (the To Do carries it); no reply box; no new field.
