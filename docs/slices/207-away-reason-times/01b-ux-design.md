# Slice 207 (ALV-789) - UX design: times on On Duty, Work From Home, Field Work, Training

Mode: design, small change. Tier 1 (it decides who writes a day's hours). Owner's words, 24 Dec 2026: "allow people to enter timing in all these cases as well. even manager does it on their behalf it would work same as currently absence regularization does." She approved the engineer's approach and its recommended answers.
Prototype: `prototype-v1/index.html` (one file, made-up people only: Meera Rao field sales, her manager Arjun Nair, Dev Kulkarni; Fri 11 Dec). Not published by me.

## What I read (labels: proven = read in code this session; not run on a bench)
Worktree `alv-789-away-reason-times`, `portal.js`: `acForm` 8136, `acSubmit` 8203, `acReasonHelp` 8179, the day panel 7155-7227, `pfxPicker` 7049, `pfxVerdict` 6990, `bkLastBox` 22016, HR card `apPunchFacts` 8613 and `apRowHtml` 8653. Also the ALV-770 12 sentences (`05p-pm-final-review.md` section 4).
Surfaces searched for a half-day box: `portal.js` and `next-time.js`.

## Findings that shape the design
1. **The employee's Tell HR form can only file one day.** `acSubmit` sends `from_date` only for the person's own request (`portal.js:8265`). Only the manager's form has "Last day, up to 7 days" (`bkLastBox`). So the "several days" state exists in the **manager form only**. (proven)
2. **The phone form has no half-day box.** `grep half_day` in `portal.js` finds only leave forms (14584, 14667, 15179). The half-day refusal can only be met on Desk or by a direct call. It needs a sentence, not a screen. (proven for `portal.js`; I did not read Desk)
3. **HR's card needs no change.** Line 1 already shows the reason ("Meera Rao - On Duty - Fri 11 Dec"). The facts already say "Asks to add 9:40 AM as IN, 6:15 PM as OUT - typed by the employee, not scanned", then "Now" and "If approved". For a manager's request it already names the manager and says "typed by Arjun Nair (manager), not scanned". (proven, `portal.js:8613-8636`)
4. **A second door exists but is not live.** `next-time.js` has its own fix sheet (a range, no time boxes). Per the project's notes the page it lives on (`/hrms-employee-next`) is a preview that returns 404 on production (`ux-learnings.md` lines 271, 344). I did not re-check that this session. Not designed. (inferred)
5. **The engineer's server code already has a long sentence for times plus a range** ("Times can be added to one day at a time. Send each day on its own..." 22 words, `attendance_correction.py`, uncommitted in the worktree). On the manager form the boxes go before that can happen, so the short note below is what people read. The server sentence stays as a backstop.

## Persona check
Employee: gets two boxes only where it helps (no-scan day, away reason). Manager: same boxes in the existing manager door, third person. HR: no new screen; the card already says typed, not scanned. CXO: nothing on screen changes; fewer Held days later. One-way rule: the manager's convenience does not reduce Meera's rights; the request still shows to her and she can say Not right (existing).

## The three big design decisions
1. **Inside the existing Tell HR form, not a new panel.** Two boxes appear between the reason line and "Anything HR should know", only for the four reasons on a no-scan one-day request. They are the existing time picker, the existing "When did you come in?" and "When did you leave?", the existing verdict line.
2. **Several days: the boxes go and a short note takes their place** (manager form only, and one day per request when hours are wanted).
3. **Send is never greyed.** A missing or wrong time is said in words beside the button and focus moves there, as the proof check does (`portal.js:8244-8253`). The refusal is not put in a toast: the toast is one line and cut off on a 360 px phone (learning of 23 Dec).

## States
| # | State | What the person sees |
|---|---|---|
| 1 | No-scan day, reason not chosen | Today's form. Four reasons only (ALV-770). No boxes |
| 2 | One of the four chosen | Two boxes, empty, each tagged "Required". Nothing pre-filled |
| 3 | Switch between the four | Boxes stay, picked times stay |
| 4 | Back to "Choose a reason" | Boxes hide. Picks are kept while the form is open |
| 5 | Both times picked | Green line says what will be recorded |
| 6 | One time missing, Send pressed | Red line beside the button; focus moves to it; nothing sent |
| 7 | Out before in | Red line, live and on Send |
| 8 | Outside the shift window, or same two times | Existing ALV-770 sentences, unchanged |
| 9 | Night shift | 5:55 AM accepted after a 10:05 PM start; the green line adds it is the next day |
| 10 | After sending | Existing "waiting" view: IN and OUT drawn dashed "you asked for this", "Take it back" |
| 11 | Day that already has scans | Full reason list, no boxes. Unchanged ("Add missing time" path) |
| 12 | Manager, one day | Same boxes, names in third person; button right-aligned; "Reason, Required" stays |
| 13 | Manager, last day moved on | Boxes replaced by the note. Reasons still offered |
| 14 | HR deciding | Existing card, no change |
| 15 | Half day with times | Server sentence only (Desk or direct call) |
| 16 | Person with no shift | No boxes, as today. HR sets the shift first. Not drawn |

Size: the two boxes and the line add about 270 px to the form. No cap applies (the 74 px cap is for ask cards, P12).

## Every sentence on screen
New = written for this slice. Existing = already in the product (word counts of existing ones are for information).

| ID | Where | Words | Status | Words |
|---|---|---|---|---|
| W1 | Employee box 1 | When did you come in? | existing | 5 |
| W2 | Employee box 2 | When did you leave? | existing | 5 |
| W3 | Tag beside each question | Required | existing (ALV-432) | 1 |
| W4 | Under the boxes, employee | HR sees these as times you typed, not scans. | new | 9 |
| W5 | Manager box 1 | When did Meera come in? | new | 5 |
| W6 | Manager box 2 | When did Meera leave? | new | 5 |
| W7 | Under the boxes, manager | HR sees these as times you typed for Meera, not scans. | new | 11 |
| W8 | Missing time, employee | Add when you came in and when you left. | new | 9 |
| W9 | Missing time, manager | Add when Meera came in and when Meera left. | new | 9 |
| W10 | Out before in, employee | You left before you came in. Check the two times. | new | 10 |
| W11 | Out before in, manager | Meera left before coming in. Check the two times. | new | 9 |
| W12 | Night shift, added to the green line | 5:55 AM is on the next day. | new | 7 |
| W13 | Several days, line 1 | No times for several days. They may stay held. | new | 9 |
| W14 | Several days, line 2 | For hours, send one day at a time. | new | 8 |
| W15 | Half day with times (server) | A half day cannot have times. Remove one of them. | new | 10 |
| W16 | Green line | You came at 9:40 AM. It will be your IN. You left at 6:15 PM. It will be your OUT. | existing | 19 |
| W17 | Same two times | The two times are the same. Pick when you came in, and when you left. | existing (ALV-770 #11) | 14 |
| W18 | Outside window | 4:00 AM is outside the shift's punch window, which runs 5:00 AM to 10:00 PM. Enter the time you really came in or left. | existing (ALV-770 #3) | 22 |
| W19 | Button, toast | Ask HR to fix this day / Sent to HR. | existing | - |
| W20 | HR card | Asks to add 9:40 AM as IN, 6:15 PM as OUT - typed by the employee, not scanned | existing | - |

Also changes: the engineer's refusal sentences for a no-time away request on a no-scan day (study, 3.1) must be re-read against W13 and W8 so one idea has one wording. The ALV-770 sentence #5 ("...choose On Duty, Work From Home, Field Work or Training") becomes false for one-day no-scan days: the engineer already has this on his list.

## Flowchart in plain words
```
Meera's day shows Absent, no scans
   |
   v
She opens the day. Two ways to fix it:
   |-- "Add missing time" (forgot to scan) ------ unchanged
   |
   '-- "Something wrong? Tell HR"
          |
          v
       Picks a reason
          |-- Forgot-type reason, not offered on this day
          |
          '-- On Duty / Work From Home / Field Work / Training
                 |
                 v
              Two boxes appear: came in, left (empty)
                 |
        +--------+---------------------+
        | both picked and sensible     | one empty / out before in / outside window
        v                              v
     Press "Ask HR to fix this day"    Words beside the button. Nothing sent.
        |
        v
     Waiting for HR. Meera sees her two times, can take it back.
        |
        v
     HR card: reason + typed times + Now + If approved
        |-- Decline: day unchanged
        '-- Approve: two punches written, day Present with hours, leaves the Held list

Manager (Arjun) for Meera: same road, but
   - boxes say "When did Meera come in?"
   - he must write a reason
   - if he moves "Last day" past the first day: boxes go, note appears,
     request goes as today with no times (days may stay held)
   - HR decides; Arjun never can
   - Meera can still say "Not right" (existing)
```

## Accessibility and privacy
Every picker select has a label. Focus moves to the refusal. The verdict line is a live region. Colour never the only signal: red line also has words. Fields 16 px, 44 px targets (prototype and portal phone values). The typed times show as typed, not scanned, to HR and to the person. No new personal data, no new field. The reason text stays private as today.
Not run: screen reader, 200% text, Hindi (not drawn; Hindi strings would be machine drafts), a real phone.

## ⚠ DECISIONS (owner)
1. **Several-days note: say "They may stay held"?** (W13). Recommend **yes**, plus the action line W14. Why: without it a manager sends a week of work from home and finds it unpaid. It says "may" because I have not rerun the Held outcome for each company. Option: keep only W14.
2. **Out before in: refuse in words (W10, W11)?** Recommend **yes**. The labels say "came in" and "left"; the existing missed-punch path quietly sorts the earlier time as IN, which would record the opposite of what a person typed. This also catches a 12-hour phone left on AM when she meant PM. Cost: one more refusal; the engineer must confirm what the server does on a day shift (**not checked**).
3. **Work From Home day keeps the label "Work From Home" on the "The day would be marked ..." line.** This follows the engineer's decision 10 (recommended yes, still open). If she says no, the line says Present.

## Not in this slice (for her to decide later)
Hindi strings; times for several days; pre-filled shift times (she said no); a half-day box on the phone form; a second proof rule shown live when times are filled (the proof line may change once both times are in, engineer to say); the preview page's fix sheet; HR portal form (HR uses Desk).

## For the analyst: acceptance criteria to write
- Boxes show only when: own or report's day, one day, no counted scan, reason in the four, person has a shift. Hidden in every other case.
- Boxes do not show on a day with scans or for any other reason.
- Switching among the four keeps picked times.
- Employee Send with a missing time: nothing is sent, W8 beside the button, focus on it. Same for manager with W9.
- Out before in, same time, outside window: refused with W10/W11, W17, W18. Night shift accepts an out time after midnight and says so (W12).
- Manager form: Last day after first day removes the boxes, shows W13 and W14; request goes with no times.
- Payload carries reason plus both times, never the In/Out type.
- HR card shows reason (line 1) and typed times with "typed ..., not scanned" (no code change; test it).
- Half day with times is refused with W15 on the server.
- Buttons: employee left-aligned, manager right-aligned on one line, as today.

## Subtract pass
Removed from my first plan: a Required star legend, a per-reason help line about times, a "typed" badge on the waiting view, a reason shown on the waiting view, and a stored-draft of the times across a reload. Nothing else cut.
