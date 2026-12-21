---
slice: 197-absent-tile-actions
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-21
status: draft, waiting for Surbhi (go, change or drop)
inputs: 01-product-brief.md (her decisions at the end), 09-counsel-answers.md part B, slice 194 01b / prototype / Amendment 1, ux-learnings.md
risk tier: 1 (ends a person's employment record; names people)
prototype: docs/slices/197-absent-tile-actions/prototype-v1/index.html (local file, self-contained, no outside scripts; not published, I have no publish tool)
---

# 01b · Design: "Left?" and "Mark left" on the absent tile

**Bad news first.**
1. **The built tile row cannot hold a second button.** The whole row is one `button` (`portal.js` `awRowHtml`, ~12838). A button inside a button is invalid. The row must become a name part plus a button part. Proven (read).
2. **The existing manager form starts with today's date, not a blank.** `lvOpen` sets `date: lvIso(new Date())`. For someone absent 8 days, "today" is a wrong default and counsel says the date must be the last day actually worked. The brief says "starts blank". I drew the form as built and raise this as DECISION D3. Proven (read).
3. **The 31-day limit is also a date-picker limit.** The form sets `min` to 31 days back, so on a phone the picker may not offer the true date and a manager could pick the oldest allowed day instead. Inferred, not tried on a phone.
4. **Counsel wants the HR user, the tick and the time logged; her scope says "no new log".** Section 8, ⚠ COMPLIANCE.
5. **Not checked:** the running portal (no containers started, as asked), the 31 days-ago case on a real phone, ERPNext's own refusals when marking left, and whether Employee keeps a change history. The numbers below are from the prototype, drawn with the portal's own CSS values.

Labels: **proven** = read in this worktree or measured in the prototype. **inferred** = worked out. **not checked** = not looked at.

## 1. Worked example (made-up people, tagged Sample)

Ritu Sharma is the manager of Anil Kumar. Anil was last at work on Wed 9 Dec and has been marked Absent since Thu 10 Dec. It is Mon 21 Dec. Her company has ticked "Absence Follow-up".

1. Ritu phoned and wrote to Anil. No reply. On Home, Anil is on her tile ("8 working days · 10 to 18 Dec"). She presses **Left?** on his row. The form she already knows opens: "Anil Kumar left?". She enters 9 Dec and presses "Report that Anil left". It says "Sent for confirmation". Anil's row stays and now says **Waiting for HR**.
2. Neha Gupta (HR) sees Anil on her tile, with the line **"Reported left by Ritu on 18 Dec · last day Wed 9 Dec"**. She has sent two letters and waited. She presses **Mark left**. The sheet shows Ritu's report as a guide, asks for the last day Anil actually worked, and a tick: "I confirm the written notices were sent and the waiting time is over." She enters 9 Dec, ticks, presses **Mark left**.
3. The sheet says Anil is marked as left, that final settlement is due within 2 working days, and how to undo it. She presses Done. Anil is gone from her tile and from Ritu's on the next load. Ritu's open report closes by itself and she is told (existing 089 behaviour, proven in the brief).

Who it serves: **line manager** (phone) and **HR Manager** (laptop first, phone possible). **Employee:** nothing new on screen; the person already sees "Your manager reported…" on My profile (slice 089, proven, `lvEmployeeLine`). **CXO:** nothing changes.

## 2. The screens

Prototype controls: person (manager, HR), device (360, 390, 412, 1440), case, "Button" (on every row or only in See all), "Store on phone rows", theme. Open it by double-click.

| # | Screen | Who | Drawn in the prototype as |
|---|---|---|---|
| S1 | Tile rows with a compact right-aligned button | both | Case "Start" |
| S2 | Existing "Anil Kumar left?" form, as built | manager | Press Left? |
| S3 | Sent, then the row says "Waiting for HR" | manager | Case "Anil already reported", or press through |
| S4 | Refusal: last day more than 31 days ago | manager | Case "Pooja: last day more than 31 days ago" |
| S5 | "Mark Anil Kumar as left?" sheet | HR | Press Mark left |
| S6 | HR row and sheet when a manager already reported | HR | Case "Ritu reported Anil" |
| S7 | Saving, refused (other people report to her), success with how to undo | HR | Case "Meena" and Start |
| S8 | Both lists plus See all; a person leaving the list | both | Start, See all, finish S5 |
| S9 | The one setting's help text, in Desk | admin | Case "The one tick box in Desk" |

## 3. The exact words (English only)

**Tile rows.** Manager button: **Left?** (screen-reader name "Left? Report that Anil Kumar left"). HR button: **Mark left** (name "Mark left: Anil Kumar"). A reported row, manager view: a grey chip **Waiting for HR** in place of the button, no button. HR view: a third line **"Reported left by Ritu on 18 Dec · last day Wed 9 Dec"**.

**Manager form (S2, as built, not redesigned).** Title "Anil Kumar left?" · field "Last working day" · hint "The last day Anil worked, or will work." · "You are reporting: Anil Kumar · last working day 21 Dec 2026." · "This is sent for confirmation. Until it is confirmed, nothing changes for Anil: Anil stays on your team and is shown as working." · buttons "Not now", "Report that Anil left" · done: "Sent for confirmation. You reported this on 21 Dec 2026. Anil shows as working until it is confirmed. Wrong person or date? Ask HR." Source: `portal.js` `lvPaint`.

**Manager refusal (S4), proposed (D2):** "That day is more than 31 days ago, so it cannot be reported here. Ask HR to mark Anil as left." Today the server says "The last working day cannot be more than 31 days ago. Check the date." (`leaver_report.py:142-145`). "Check the date" sends the manager to fix something they cannot fix.

**HR sheet (S5).**
- Title: **Mark Anil Kumar as left?**
- If reported: **"Reported left by Ritu on 18 Dec. The last working day Ritu gave: Wed 9 Dec. It is a guide only."** (HR types the real date; the manager's date is not copied, proven in the brief.)
- Field **Last working day** (required, empty, not after today; no 31-day limit). Hint: "The last day Anil actually worked."
- Tick, not pre-ticked, whole line is the target: **"I confirm the written notices were sent and the waiting time is over."**
- One plain sentence (counsel item 7): **"After you press Mark left, final settlement is due within 2 working days. Anil's phone check-in stops."** The phone line is from the brief's reading of `field_checkin.py:1239-1262`; I did not re-read it.
- Buttons: **Cancel**, **Mark left**. Never greyed: an empty field or box shows its sentence and moves focus there: "Choose the last day Anil actually worked." · "The last working day cannot be in the future." · "Tick the box to confirm the written notices were sent and the waiting time is over."
- Saving: button says "Marking left…" and is disabled.
- Refused (example, **mark not checked against ERPNext**): "Meena Rao could not be marked as left. 2 people still report to her. Move them to another manager first, then try again. Nothing was changed." The server's own sentence wins, whatever it is.
- Lost connection: reuse the 089 wording: "It may not have been saved. We kept your date. Check before you try again." (inferred pattern; not drawn).

**Success and undo (S7), honestly.** "**Anil Kumar is marked as left.** Last working day Wed 9 Dec. Final settlement is due within 2 working days. Marked by you on 21 Dec 2026. Wrong person? In Desk, open Anil Kumar's employee record, set Status to Active and clear the Relieving Date. Phone check-in may need to be set up again." No Undo button (D4). That the phone setup does not come back by itself is **inferred** from the brief's reading of the hook; whether Desk accepts Active with the date cleared is **not checked**.

**Setting help text (S9).** Slice 194's text plus one added sentence, bold in the prototype: "It also adds a "Left?" button for managers and a "Mark left" button for HR on each name. HR must confirm every case and tick that the written notices were sent." Same one box, no second setting. Off = no buttons (the tile itself is off).

## 4. What changes from slice 194's tile

| Part | Slice 194 (built) | This slice |
|---|---|---|
| Row | One button: name, days, chevron "›". Whole row opens the fix-the-day screen (manager) or attendance month (HR) | A row holding a **name part** (same tap, same 44 px minimum) and a **compact button** on the right. The chevron goes on rows that have a button |
| Reported person | Same as anyone | Manager: chip "Waiting for HR", no button. HR: one extra line. The row never disappears because of a manager's press |
| Left person | Not on the tile (list drops non-Active people, brief) | Same: drops off on the next load |
| Store name on phone | Built code adds the store to every row. 194's design drew it on laptop only (proven, both read) | Proposed: store only on laptop and in See all (D1) |
| See all sheet | Rows, 25 at a time | Same rows and buttons, same words |
| Employee line, "How counted" | — | Unchanged |

## 5. Does the button grow the tile on a phone? (measured in the prototype, headless Chrome 159)

Tile height in px; same sample people. "No button" is today's rows but with no chevron, so it is slightly kind to today.

| Case | 360 | 390 | 412 |
|---|---|---|---|
| Manager, button on rows / no button | 520 / 500 (**+20**, one long row) | 492 / 492 (**0**) | 485 / 485 (**0**) |
| HR, button on rows, store shown / no button | 704 / 663 (**+41**) | 682 / 580 (**+102**) | 682 / 560 (**+122**) |
| **HR, button on rows, store only in See all** | **643** | **580** | **560** |
| Laptop 1440, manager or HR | 303 / 312 either way (0) | | |

**What this says (proven in the prototype, live not checked).** For the manager the button costs one 20 px row at 360 and nothing wider. For HR it costs up to 122 px, but **only because the store name already fills the second line**. Take the store off phone rows and the tile is the same height as with no button at all (580 and 560), and 20 px shorter than today at 360. So **keep the button on the row** and move the store to See all. A reported HR row is taller (119 px at 360), one row at a time, which is the exception HR needs to see.
Not drawn: the live Home above the tile. 194 found the first screen was already tight at 360 px; this slice adds at most 20 px for a manager.

## 6. States

| State | Manager | HR |
|---|---|---|
| Loading, empty, error, "how counted" | Unchanged from 194 | Unchanged |
| Setting off | No tile, so no buttons | Same |
| Sending | "Sending…", button disabled (existing) | "Marking left…", disabled |
| Wrong press | A wrong report changes nothing; HR can decline it (existing 089) | Undo is a Desk edit (section 3) |
| Row already reported | Chip, no button | Button stays; line shows who and when |
| Person is the manager's own report and HR | Not drawn. If the HR user reported the person, they must not also confirm it (rule "the raiser cannot approve", memory). **Goes to the BA.** | |
| 400 people | Tile shows 3 per list, buttons only on those; See all 25 at a time | Same |
| Dark, 200% text | Dark works in the prototype; 200% text **not checked** | |

## 7. Accessibility and privacy

- Tap targets: the prototype counts **0 buttons under 44 px and 0 text under 12 px** on the tile and the See all sheet at 360, 390, 412 and 1440, no page wider than the screen. One exception: the tick box itself is 24 px inside a 44 px line that is all clickable. Passes 24 px (WCAG 2.2) and the 44 px phone rule through its label.
- Every button has words, and its spoken name starts with the visible words. Sheets are dialogs with a title, Escape closes, focus goes to the first field, errors are read out (`role="alert"`). Colour is never the only signal: the chip says "Waiting for HR". The only red is the error sentence, which is an error (principle 9).
- The tick is not pre-ticked and the primary button is never greyed (no dark patterns).
- Privacy: no reason box, no free text anywhere. The manager sees only their own reports; HR their company. The manager's press shows no new person to anyone. **Names appear only on the tile (194's rules); nothing here widens who sees what.**
- **⚠ COMPLIANCE:** counsel item 5 to 7 asks that the HR user, the tick and the time are logged. Her scope says no new log. If Employee keeps a change history, status and relieving date will show who and when, but **not the tick** (history not checked). Owner: Surbhi with counsel and the security engineer. Until answered, the tick is a required step that is not stored.
- Counsel's "two registered letters and a waiting period" is the HR user's duty. The product can only ask. It cannot check that it happened.

## 8. Decisions for her (4)

| ID | Question | My recommendation |
|---|---|---|
| ⚠ DECISION **D1** | Where does the button go on a phone? On every row (drawn), or only in See all | **On every row, and take the store name off phone rows** (it stays on laptop and in See all). Measured: same tile height as no button (section 5). If she wants the store on phone rows, then put the button only in See all for HR. For managers the cost is 20 px at 360 and nothing wider, so keep it on every row |
| ⚠ DECISION **D2** | Change one sentence in the existing 089 refusal so it tells the manager to ask HR, for the Scorecard form too | **Yes.** One sentence, no layout change |
| ⚠ DECISION **D3** | The manager's date starts empty and is required (brief), instead of today's date (as built) | **Yes, empty and required,** for this entry point at least. A date already filled in is the likely wrong answer. Needs a small change to the existing form, so it needs her yes |
| ⚠ DECISION **D4** | An Undo button after a wrong "Mark left" | **No.** The success message says exactly how to undo in Desk. An Undo button would have to bring back phone check-in and device codes, which I believe do not come back by themselves (inferred). A button that half-works is worse than an honest sentence |

## 9. What is out (not in this slice)

Bulk "mark left"; auto-left after N days; a reason or comment box; a second setting or second log; a manager setting Left directly; moving a leaver's reports; stopping the login; showing the manager's report on a person to anyone else; an Undo button; Hindi (English only, as asked); a toast after the sheet closes (the sheet already says it).

## 10. For the business analyst (acceptance criteria to write)

1. Row markup: name part and button part are separate controls; no button inside a button; name part keeps today's destination and 44 px minimum.
2. Buttons show only when "Absence Follow-up" is on for the person's company; the server refuses a Mark left call otherwise.
3. Manager: "Left?" opens the 089 form; after a report the row shows "Waiting for HR" with no button, and stays until HR acts.
4. Manager refusal sentence per D2; the date field per D3.
5. HR: sheet needs a date (not after today, not before joining) and the tick; the server refuses without both and says which. No 31-day limit for HR.
6. HR with a manager's open report: row and sheet show reporter, report date and the date given. The date is not copied into the field.
7. Mark left runs the normal Employee save (status Left plus relieving date), so existing hooks run and open reports close. A refusal shows the server's sentence and nothing is saved.
8. After success the person is not on either list on the next load, for both HR and the manager.
9. Success message wording (section 3). The same HR user must not mark left a person they themselves reported.
10. Counsel's log condition (section 7) answered before switch-on.
11. Measure on the live Home at 360, 390 and 1440 and compare with section 5.

## 11. Usability test plan (High impact)

Five managers on a 360 px phone, five HR people on a laptop, prototype v1.

| Task | Success | What would change the design |
|---|---|---|
| Manager: "Anil has not come for 8 days. Tell the company he left." | Finds Left?, enters a date, says it now waits for HR | Fewer than 4 of 5 say "it is not final yet" → reword the done message |
| HR: "Anil's manager says he left. Close it." | Reads the reported line, enters the real date, ticks | Anyone ticks without reading → shorten the tick sentence |
| HR: "You pressed the wrong person. Fix it." | Names Desk and the status | Anyone asks for an Undo button → reopen D4 |
| Everyone: "What happens to his pay?" | Says final settlement within 2 working days | Silence → the sentence is too low on the sheet |

## 12. Subtract pass

Removed from my first draft: Hindi, a toast, an Undo button, a reason box, a separate "Reported" list for HR, a company field on phone rows, a second screen for the refusal, and the chevron on rows with a button. Nothing else could go and still meet the approved scope.

## Her decision on the design (21 Dec 2026)

Her words: "go with this design, yes to all five".

1. Store name comes off HR's rows on phones. It stays on the laptop and in See all.
2. The manager form's 31-day refusal tells them to ask HR.
3. The manager's date starts empty and must be chosen.
4. No Undo button. The success message says how HR changes the person back in Desk.
5. Who ticked "written notices sent", and when, is an automatic note on the employee's own record. No new log.
