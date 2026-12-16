---
slice: 104-held-days-at-month-end
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-11
status: draft - for Surbhi's review
inputs: [01-product-brief.md, 01a-ux-opportunities.md, 07-devops-inputs.md s1, ux-learnings.md]
prototype: /Users/mac/hrlocal-data/prototypes/104-held-days-at-month-end/prototype-v1.html
---

# 104 Held days at month end: UX design v1

I recommend. Surbhi decides. Risk tier 1 (pay, messages to named people).

**Bad news first.**
1. **The prototype is not published.** This session has no artifact tool. The file is at the path above. It uses made-up people only (Priya, Mohan, Neha, Rahul), so it is safe to publish.
2. **Half of the staff will never see the reminder** (brief: 238 of 457 have not signed in since before November). Every employee screen below is a pull screen. The supervisor screen is the real answer for those people. I designed the supervisor moment to work when the supervisor opens the portal once.
3. **I did not open the running portal.** I read the code in worktree `slice-104`, branch `slice/104-held-days-month-end`, at `76b40563e` (portal.js, `home.html`, `held_team.py`, `notices.py`). I looked at the prototype once at desktop and phone (390). Nothing here is confirmed on a real login.

**What is drawn vs what the code does.** The banner, the Home Notices card, the held list header and the Company form are drawn by me. The day panel, the bulk bar and the "Send N to HR" line are the existing code, repeated only as far as the story needs. Parity rule: after Surbhi agrees, the build follows this prototype exactly.

**Persona check.** Serves: the frontline employee (main), the supervisor, HR. CXO: nothing changes. HR Manager: three new settings, one closing line, one honest approval message. Employee: sees all unpaid months in one place and is told what a supervisor did for them.
**One-way rule:** a manager's convenience is never bought with the employee's. The employee is told when a supervisor adds a time (consent), and the glance line never names a person.

---

## 1. The three biggest decisions

1. **The Attendance banner speaks for every open month, and a green tick is shown only when that is proven.** (Part 0b, the green tick.) Section 3.
2. **One notice, two places, no new screen.** The daily reminder is one Notification Log row, shown in the bell and as a pinned row in the Home Notices card that already exists (`alvoraa_portal/templates/includes/ess/parts/home.html:53` (the `home-notices-card` section)). It opens with the existing "Open it" button, straight on the oldest held month. At hand-over its words change; the supervisor gets the same kind of notice and opens the existing held list. Sections 4 and 5.
3. **The screen says what is true and who it is true for.** The employee is told in one line why earlier months were not shown before (first-sight line). The arrear is spoken of only at a switch-ON company, and the server picks the sentence. Sections 3.4 and 7.

---

## 2. Subtract pass (what I took out, and why the rest stays)

Removed from my first thinking: a new Home "Needs you" strip (the Notices card does the job); a month dot on the arrows; a "snooze" or "mute"; a manager screen of reminder counts (a watch view, refused); a separate arrear page; a "tell supervisor I do not know" button (an unsent row already means that and shows on HR's close line); per-month list in the banner (names the oldest month and a total only); a Hindi build. Kept: the Home notice, since it is the same row as the bell, so it costs no extra component. **Rung: configuration and customisation of what exists** (banner, Notices card, held list, Company form section). The only new code is the signal and the notice text (Part 1 and 2 of the brief).

---

## 3. Part 0b: the Attendance banner and the green tick

### 3.1 What the screen needs (not how to get it)
For the person whose month is open: **how many held days are still unpaid in each earlier month, oldest first**, and **how many of them the person can still fix** (days that pair, or already have a request, are "with HR"). And a plain "could not check" when that answer fails. The signal is the person's own; for HR or a manager viewing someone else it is that person's, with the name in the sentence.

### 3.2 Recommendation on the green tick ⚠ DECISION D1
**Show a green tick only when the screen has checked every open month and found no held day. In every other case, no tick and no green.**

| State | What the person sees | Colour | Why |
|---|---|---|---|
| A. Nothing held in any month | `&#10003; No held days in December 2026. Earlier months are clear too.` | Green, tick | True, and now provable. The tick is earned. |
| B. This month clear, earlier month holds days | `&#9888; 3 days from November are still not paid.` then small line `December has no held days.` and a right-aligned **Show** button | Amber, warning sign | The first thing read is the problem. No tick. |
| C. This month holds days and an earlier month does | `&#9888; 2 days are Held in December. Not paid until fixed.` small line `And 3 days from November are still not paid.` **Show** | Amber | The two facts, in the order of the month on screen. |
| D. The check failed | `No held days in December 2026. We could not check earlier months. Try again.` **Try again** | Grey, no tick | Unknown is never green. Fail honest, not fail pleasant. |
| Viewing an earlier month with held days | The existing amber sentence, unchanged: `&#9888; 3 days are Held. Not paid until fixed. Tap a held day and send the missing time to HR.` | Amber | Shipped text, no change. |

Why not drop the tick everywhere: a person with nothing held deserves to hear it, and a tick with plain words is the cheapest reward in this slice. Why not keep it as today: it is the false all-clear the reviewer flagged. The tick is now tied to a check, not to the month on screen.

Singular and plural: `1 day from November is still not paid.` / `3 days from November are still not paid.` Two earlier months: name the oldest, then `and 2 days from December`... for v1 I name the **oldest month and the total**: `5 days from October and November are still not paid.` The Show button opens the oldest. After the fix the banner moves to the next month. `[ASSUMPTION]` this is enough for the six heavy people (up to 29 days); the day list below shows each day.

**Show** opens the oldest month with held days (calls the same month change the arrows use). 44 px high, on the right of the banner line, label "Show", and `aria-label="Show the 3 held days in November"`. On a phone the text wraps to two lines beside it. Same line, right-aligned: standing preference P9.

### 3.3 Where it lands
The panel still opens on today's month (`acOpen`). Opening it on the oldest held month instead would hide today. Not done. The notice link (section 4) opens the oldest held month directly.

### 3.4 First sight (P6) ⚠ DECISION D2
The first time a person's banner is B or C, one line sits under it with an **OK** button:

> **We used to show only one month here, so you could not see these. That was our fault, not yours.**

It says what changed, and takes the blame off the worker. It carries no date, no amount. Tapping **Show** or **OK** dismisses it. It is kept on the device (not saved on the server), so a cleared phone shows it once more, which does no harm. It is not a pay claim. Recommend yes. The alternative is silence, which I advise against: 66 of 92 people with November days have exactly one, and a screen that suddenly shows a debt looks like an accusation.

---

## 4. Part 1: the daily reminder

### 4.1 Channel (brief Q2)
Bell plus the Home Notices card, one row. No email (13,818 queued, ALV-652), no push (no handler found in the app). **Experiment:** measure how many people open the portal within 3 days of the first notice, against the brief's 219 of 457.

### 4.2 One standing notice, renewed each morning
It is one row per person. It becomes unread again each morning while days remain, so the bell shows 1, never 30. It leaves when nothing the person can fix remains. It never lists a day the person cannot fix (ALV-648 "Ask HR" days, or a request already waiting).

**Row text (this is what the bell and the Home card show):**

| When | Text |
|---|---|
| Before hand-over, one day | `1 day not paid yet: 4 Nov. Add the missing time by 3 Dec.` |
| Before hand-over, up to 3 days | `3 days not paid yet: 4, 7 and 9 Nov. Add the missing time by 3 Dec.` |
| Before hand-over, more than 3 | `6 days not paid yet: 4, 7, 9 Nov and 3 more. Add the missing time by 3 Dec.` |
| Payroll day not set (brief Q1) | same, without ` by 3 Dec` |
| After hand-over | `Your supervisor has been asked to help with 3 days not paid yet. You can still add the time yourself.` |

**The glance rule (shared phones):** the row names no supervisor, no amount, no reason. Dates only. The name appears only inside the sheet the person opens (4.3).

**Home card:** the row is **pinned** at the top of the Notices card, drawn like a pinned announcement (the code already has a pin style, `ntRowHtml`). It reads "Alvora · Today". Nothing red. No "last warning". No count of misses.

### 4.3 When the person taps it
The existing notice sheet opens. Title `Held days`. Body:

> The machine has one scan for these days, so we cannot pay them yet. If the machine failed, choose "Machine not working" when you send the time.
> Days: 4, 7 and 9 Nov.

Buttons, right-aligned, one line: **Close**, **Open it**. **Open it** goes to Attendance on the oldest held month (needs a link that carries the month; the engineer decides how). The sheet says nothing about fault or forgetting (P2). After the person sends, the notice for that day goes away and the next morning's text counts one fewer.

### 4.4 When a supervisor sends a time (brief Q6; consent) ⚠ see D3
Row: `Your supervisor added 6:10 PM for 4 Nov. HR will decide. Tell HR if this is wrong.`
Sheet: `Mohan added 6:10 PM for 4 Nov. If this is not right, say so on the day and HR will see it.` with **Close** and **Open it**. "Say so on the day" uses the existing "You said this is not right" flow on that day. I did not draw a new dispute button. **I used "Your supervisor" in the glance row and the name inside the sheet.** The brief's example names Mohan on the row; I advise against it for the shared-phone case (brief U4). I decided this myself.

### 4.5 Honest states
| State | What is shown |
|---|---|
| Person has no held day | No row. The Notices card is as today. |
| Loading | The card's existing skeleton. |
| The list did not load | Existing: `We could not load your notices. Try again.` |
| 29 held days | Up to 3 dates, then `and N more` |
| Person on leave, or leaver | No row (brief X5, X11; the engineer checks) |

---

## 5. Part 2: the supervisor at the deadline

### 5.1 How the supervisor learns
On the hand-over day (company payroll day minus 5), the supervisor gets one notice, pinned in their Notices card and in the bell:

> **Pay runs 8 Dec. 3 people, 4 days need a time from you.**

Sheet: `Pay runs 8 Dec. 3 people, 4 days need a time from you.` then `These days have one scan from the machine. Ask each person, then enter the time you were told or saw. HR decides.` Buttons: **Close**, **Open it**. **Open it** uses the existing link `/hrms-employee?held=team` (ALV-637), which opens Attendance on Whole team with Held chosen. Nothing new is built to reach the list.

It is one notice, renewed, and counts people and days only. No names, no ranking, no count of who ignored a reminder (AC-62 stands).

### 5.2 What the list shows
The existing held list, with **one new line above it** (the same kind of strip as the list's own `hdl-banner`):

> `Pay runs 8 Dec. 3 people, 4 days need a time from you. Each time goes to HR to decide.`

Rows are the existing ones: first name, date, machine scans, time, reason. The time stays **empty**. The hint under it reads `Enter the time you were told or saw.` Never pre-fill the shift end (brief §8). The bulk bar is the existing one: `3 people ready` and a right-aligned **Send 3 to HR**. If more are ready than the company number: `2 at most in one send. The first 2 go now; 1 stay here for the next send.` (existing sentence, the number now comes from the server's answer, not from `BK_MAX`). After a send: `3 sent to HR. The people are told.`

### 5.3 The edge cases
| Case | What happens | Words |
|---|---|---|
| Supervisor does not know the time | Leaves the row empty. Nothing is sent. It stays Held and appears on HR's close line as "not sent". | no new control, no words |
| Person has no supervisor who uses the portal | Goes to HR's list. | on HR's row: `No supervisor on the portal` |
| Payroll day passed, nothing done | Stays Held and unpaid. Nothing decides it by the clock (brief, Oregon). | HR's close line shows it |
| Supervisor and employee both act | The employee's own request wins; the supervisor's row disappears from the list. `[ASSUMPTION]` the existing code handles this. Not checked. | n/a |

### 5.4 HR's close line
On the existing `heldall` view, one line above the list, counts only:
> `At close: 11 days, 5 people. 1 with HR, 4 with a supervisor, 6 not sent.`

It shows where each day is, never who failed (brief P8). A person's name appears only in the list below, as today.

---

## 6. Part 3: the cap setting (Desk, Company form, Held Days section)

Goes after the five settings already there. Plain Desk fields.

| Label | Type | Help text | Rule |
|---|---|---|---|
| **Most People In One Bulk Send** | Int | `A manager can send this many people to HR at once. They can send again for the rest. From 1 to 50.` | Default 20. Floor 1. Ceiling 50. The server enforces it. Not 0 for "no limit". |
| **Payroll Runs On Day** | Int | `The day of the next month when HR runs payroll, 1 to 28. For example, 8 means November's pay runs on 8 December, and supervisors are asked to help on 3 December. Leave empty for no hand-over to supervisors.` | 1 to 28 (a day that every month has). Empty means no hand-over. |
| **Pay A Late-Fixed Held Day As An Arrear** | Check | `When HR approves a held day after that month's salary slip is final, add it to the next open month as a named Arrear line. Off: nothing is added and HR pays it by hand. Switch on only after your counsel agrees. Off by default.` | Default **off**. ⚠ D4 |

**Error words:** `Most People In One Bulk Send can be 1 to 50. You entered 80.` (names the field, the range and the value; the Save is refused, not clamped silently). `Payroll Runs On Day can be 1 to 28. You entered 31.`

**Naming:** unlike its neighbour "Monthly Request Limit", which means requests per person. The page length of the held list stays fixed at 50 (brief; a cap of 5 must not make a five-row list).

The employee never sees any of this. Only a manager meets the number, in the existing send bar.

---

## 7. Part 4: the arrear, what a person sees

**Switch ON** (the company has chosen to pay a late-fixed day as an Arrear):

| Where | Words |
|---|---|
| Employee notice, HR approves before the slip is final | `4 Nov is approved and paid in your November salary.` |
| Employee notice, HR approves after the slip is final | `4 Nov is approved. It is added to your December salary.` (the open month) |
| Payslip, a named earnings line, tappable | `Arrear: held day 4 Nov` with **Why?** |
| Why? sheet | `4 Nov was a held day. HR approved it on 10 Dec, after your November salary slip was final, so it is added to your December salary as a named line.` |
| Payslip, the held-days block | `Held days, not paid: 3` ... `4, 7 and 9 Nov. These days were not paid on this slip. HR decides them. If HR approves one, it is added to your next open month as an Arrear line.` |
| Day panel (existing, `portal.js:7734`) | `It was released after your salary slip was made final. It is added to your December salary as an Arrear.` |

**Switch OFF** (the word **Arrear** is never shown to an employee):

| Where | Words |
|---|---|
| Employee notice, approved after the slip is final | `4 Nov is approved. HR will tell you how it is paid.` |
| Payslip, the held-days block | `Held days, not paid: 3` ... `4, 7 and 9 Nov. These days were not paid on this slip. HR decides them. A day released later is not added to a later slip by itself. HR will tell you how it is paid.` (today's sentence plus one honest clause) |
| Day panel | unchanged: `... HR will tell you how it is paid.` |

**For HR, the same moment** (a message on Approve, so HR is never surprised):
- Slip still a draft: `Approved. The day is paid on November's slip, which is still a draft.`
- Final and switch ON: `Approved. November's slip is final, so 4 Nov is added to December's salary as an Arrear line.`
- Final and switch OFF: `Approved. November's slip is final and the arrear switch is off, so nothing was added to any slip. Pay this day by hand, then tell Priya.`

**HR's slip comment** (today it describes a flow that does not exist, brief 01a section 6): the server writes one of two true sentences by switch. ON: `Held days released after this slip was final are added to the next open month as an Arrear line.` OFF: `Held days released after this slip was final are not added to any later slip. Pay them by hand.` The server picks the sentence; the script never decides it. Needs: the payslip data carries the switch (not checked whether `hr_api` returns it; the engineer confirms).

No amounts in notices (shared phone). Amounts appear only on the payslip, which the person opens deliberately.

---

## 8. Flows: every unhappy path

| Persona | Happy | Empty | Failure | Not allowed |
|---|---|---|---|---|
| Employee | Banner B, Show, Add missing time, Send to HR | State A, green tick | State D, grey, Try again | Not asked: sees only their own days |
| Supervisor | Notice, Open it, fill time and reason, Send N to HR | `Nothing left here. All sent to HR.` | existing refusals per row | Only direct reports, as `held_team` already enforces |
| HR | Company form, close line, Approve with the right message | `No requests waiting.` | field error words in section 6 | HR sees counts on the close line; names only in the list |

**NFR to screen decisions** (`nfr-budget.md`): the cross-month signal is one extra answer on the month load, so the banner draws with the page, and if the answer is slow the banner paints state D only after the failure, never a green tick while waiting (skeleton first, within 300 ms). On a drop in the network mid-send the existing "Check your connection and try again" stays. The held list is paged at a fixed 50 rows.

---

## 9. Accessibility (WCAG 2.2 AA) and privacy

- Every state carries a glyph **and** words: tick, warning sign, none. Colour is never the only signal (grey for D has words).
- The banner has `role="status"`. **Show**, **Try again** and **OK** are real buttons, 44 px high, focus ring 3 px (the prototype draws it).
- Sheets close on Escape and return focus to the row that opened them.
- Field text 16 px (the prototype's inputs are 16 px; measured in the file, not on the product).
- Notices carry no amount, no reason, no supervisor name. Dates only.
- Hindi: all-user language is `en` (ALV-462), so English only. Every string above goes through `drT` so it can be translated later. Hindi runs about 30% longer, and the banner wraps to two lines at 390 px already, so a longer line wraps with the button staying on the right. Machine drafts are not provided; they need a native reader.
- Nothing here is a view that lets a manager watch or rank a person; no AI.

## 10. Hand-off to the business analyst (acceptance criteria to write)

1. The signal: per earlier month, days still unpaid, days the person can fix; fails as "could not check", never as zero.
2. Banner states A to D exactly as in section 3.2, including that A and only A shows a tick.
3. The first-sight line shows once per device and is dismissed by OK or by Show.
4. The notice: one per person, renewed each morning, skips unfixable days, text at the three moments, no names/amounts on the glance row.
5. Hand-over date = Payroll Runs On Day minus 5; empty means none and no date in any text.
6. Supervisor notice and list line; `held=team` link; no prefill; cap read from the server.
7. Company form: three fields, ranges, error words, defaults (20, empty, off).
8. Arrear wording ON and OFF: the word Arrear never reaches an employee at an OFF company (test the strings).
9. HR messages on Approve and the two slip comments.

## 11. ⚠ DECISIONS for Surbhi

> **ALL DECIDED, 11 Dec 2026. Surbhi: "yes to all four, go ahead."**
>
> | # | Decision | Outcome |
> |---|---|---|
> | **D1** | The green tick is earned: green only when every open month is checked and clear; amber with the problem first when an earlier month holds days; **grey** when the check fails. | **Approved as drawn (§3.2).** |
> | **D2** | The one-time first-sight line, including "That was our fault, not yours." | **Approved as drawn (§3.4).** Shown once per device. |
> | **D3** | The employee is told when a supervisor adds a time. Row says "Your supervisor"; the name only inside the sheet. | **Approved as drawn (§4.4).** This closes brief Q6. |
> | **D4** | ~~Arrear switch default OFF everywhere~~ | **Overruled earlier the same day: defaults ON where held days are on, OFF elsewhere.** See the brief, decision 8. |
> | **D5** | **A reminder on/off switch** — raised by DevOps §2, not in this design. | **Approved.** A fourth Company field in the Held Days section. Without it a bad reminder can only be stopped by turning off held days altogether, and there is no way to roll back in minutes without a deploy. |
>
> **D5 means §6 now needs a fourth field.** Proposed, for the analyst to spec and Surbhi to correct:
> **"Send Daily Held-Day Reminders"**, Check, help text `A daily notice to each person with a held day, and to supervisors five days before payroll. Switch off to stop all reminders at this company at once; held days and pay are not affected.` Default: **on only where held days are already on**, matching the arrear switch's rule. The job must read this field before any other query (DevOps §2 3.4), so a company with it off costs one read.


| # | Decision | My recommendation | Who |
|---|---|---|---|
| **D1** | The green tick: only when every open month is checked and clear; grey with "could not check" if the check fails; amber otherwise | As section 3.2 | Surbhi |
| **D2** | The first-sight line, including "That was our fault, not yours." | Yes, shown once per device | Surbhi |
| **D3** | The employee is told when a supervisor adds a time (brief Q6), with "Your supervisor" on the glance row | Yes | Surbhi |
| **D4** | ~~Arrear switch default OFF everywhere~~ | ~~Off~~ | **DECIDED 11 Dec 2026 by Surbhi: the arrear switch defaults ON at any company where held days are already on, and OFF elsewhere.** My recommendation of OFF is overruled, and the reason is recorded in the brief: with it off, a held day fixed after the slip is final is never paid at all, and silent non-payment is the worse failure. Counsel's answer to brief Q8 is still owed and no longer gates the default. |

Decided by me, small and reversible: the name field `Most People In One Bulk Send`; the 1 to 28 day range; the pinned Home row; Show opens the oldest held month. Open items already in the brief and not mine: Q1 (where the date lives; I drew option A), Q5 (the day-one backlog; it affects what the first notice lists), Q7.

## 12. Usability test plan (High impact: the banner and the first-sight line)
Five frontline staff, phone, three tasks: (1) open Attendance and say what is unpaid; (2) get to November's day and start the fix; (3) read the first-sight line and say who they think is at fault. Success: 4 of 5 name the right number of unpaid days and reach the day in under 30 seconds; none says the company blames them. A result where two read the tick as "all paid" changes the design. Not done: no real users yet. **[Experiment]**

## 13. Not in this slice (for Surbhi to decide)
Hindi text; WhatsApp or SMS; a "next held day" button; a month dot on the arrows; a snooze; the HR "how it was released" word on a row.

## 14. Evidence
Code read in worktree `slice-104` at `76b40563e`: `portal.js` (`acHeldBanner`, `acOpen`, `AC_MONTHS`, `ntRowHtml`, `hmPaintNotices`, `hdlBanner`, payslip held block ~14520, day panel ~7734, `BK_MAX` ~20065), `alvoraa_portal/templates/includes/ess/parts/home.html:53` (the `home-notices-card` section), `notices.py:52`, `held_team.py:33-34`. Prototype looked at once, desktop and phone, no console errors. Screenshots held outside the repo; none taken of tenant data. Not checked: the running portal, any login, what the Home card looks like on a real DTC login, whether the Home Notices card is placed high on the page.
