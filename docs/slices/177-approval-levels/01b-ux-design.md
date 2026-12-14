---
slice: 177-approval-levels
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-14
status: draft
inputs: [01-product-brief.md, 01a-ux-opportunities.md, 07-devops-inputs.md, slice 099 prototype-v3, slice 103 01b]
mode: design (prototype v1)
read_from: worktree 177-approval-levels (code read only). The running portal was not opened. No login, no tenant, no screenshots of the live portal.
tier: 1 (brief)
---

# 177 · Approval levels for attendance fixes: UX design

**Prototype v2 (current; v1 kept beside it):** `docs/slices/177-approval-levels/prototype-v2.html`. Copies outside the repo: `/Users/mac/hrlocal-data/prototypes/177-approval-levels/`. v2 adds the configurable wait (section "Round 1 feedback" below). Older text: **Prototype v1:** `docs/slices/177-approval-levels/prototype-v1.html`. Copy outside the repo: `/Users/mac/hrlocal-data/prototypes/177-approval-levels/prototype-v1.html`. **Not published** (I had no publish tool in this run). Everyone in it is made up and tagged "Sample". It opens on the employee phone screen. Buttons at the top switch screen, company setting, state, laptop or phone, English or Hindi, light or dark. You can start on any state with a link tail such as `#scr=hr&mode=two&d=desk&sub=changed`.

**Prototype or code:** every "today" below was read in code (`portal.js`, `attendance_correction.py`, `attendance_proof.py`, `org-settings.html`). Everything marked "prototype" is drawn, not built. The build copies the prototype exactly (parity rule); any difference needs Surbhi's yes.

## 1 · Who it serves
| Persona | What changes |
|---|---|
| **HR Manager (main)** | Sees only what they may decide, with one trail line per row. Declines by managers are visible, read only. |
| **Line manager (360 px)** | Gets a real job: a row with day, times and reason, and one honest button. |
| **Employee** | The status names the step and the date. A decline shows its reason and "Raise again". |
| **CXO** | No new screen. The request record names who cleared, who decided, and the rule. |
| Frontline employee | Short words, one big button, 44 px targets, text 12 px or more. |
The one-way rule holds: nothing here makes an employee worse off. In "Unchanged" mode every screen is today's.

## 2 · The four checks (P9)
| Check | How it is met |
|---|---|
| Space | One line of status on the employee row; one trail line on an HR row; no stepper. "With managers" is a collapsed count. |
| Sleek | Buttons right-aligned, one line, as in 099. Colour never alone: every pill carries words. |
| Time | Manager: one tap to clear, one line to decline. HR: nothing to open when the manager has already verified the proof. |
| Right facts | Day, times, reason, note, proof, and the trail. Nothing else. |

## 3 · Screens and words (prototype, English first)
### S1 · HR settings (Organisation settings, "Attendance rules" card)
Lives in the card that already holds the on-behalf switch and the filing windows (`org-settings.html`, `org-attrules-card`). One radio group, saved when a choice is made, like its neighbours, with the same green "Saved." line.
- Legend: **Who approves an attendance request an employee raises**
- **Unchanged** · Works as it does today. (default)
- **HR only** · Every request goes straight to HR.
- **Manager, then HR** · The employee's manager clears it first. HR then makes the final decision.
- **Manager only** · The employee's manager decides. HR steps in only if the manager has not acted in 2 working days.
- Hint (always visible): **This applies to new requests only.** Requests already waiting keep the rule they were raised under. It applies to everyone in this organisation.
- Hint: Punch fixes, and requests that HR or a manager raises for someone, always go to HR. If an employee has no manager recorded, their request goes to HR.
- Saved lines: "Saved. New requests from employees now go to their manager first, then HR." and the matching line for each choice.
- Someone without rights sees the existing line "Only HR with company-wide access can change these." and the radios disabled (existing pattern; not redrawn).
Why radios, not a drop-down: four choices with a consequence each; the person reads them all before choosing. No confirm box: the change is reversible and touches new requests only.

### S2 · Employee (phone)
**Status pill and one line.** Same words in the month list, the day panel and the request list. One source of wording for the server and `portal.js` (they must not drift; today they repeat `SAY["waiting"]`).
| Situation | Pill | Line under it |
|---|---|---|
| Manager then HR, with the manager | With your manager, then HR | Dev Malhotra clears it first. Then HR decides. |
| Manager cleared it | With HR | Your manager cleared it on Wed 9 Dec. HR decides next. |
| Manager only, with the manager | With your manager | Dev Malhotra decides this one. |
| Manager only, manager approved | Approved | Your manager approved it on Wed 9 Dec. Your attendance has been corrected. |
| Manager declined (both modes) | Not cleared by your manager (manager then HR) / Not approved by your manager (manager only) | Dev Malhotra, Tue 8 Dec: "reason". Then: Nothing was changed on your day. You can raise it again. Button **Raise again**. |
| No manager recorded | With HR | No manager is set for you, so this goes straight to HR. |
| Manager silent 2 working days | With HR | Your manager has not acted in 2 working days. HR can decide it now. |
| HR decided (manager then HR) | Approved | Your manager cleared it on Wed 9 Dec. HR approved it on Thu 10 Dec. Your attendance has been corrected. |
| Unchanged, HR only | Waiting for HR | (today's words, nothing added) |
**Raising a request.** The form is today's (missing time, "Why?" chips, reason line). Two changes only: a grey box above the button says where it goes, and the button names the person.
- Manager then HR: button **Send to Dev Malhotra**; box: "Dev Malhotra clears it first, then HR decides. Nothing changes until HR says yes."
- Manager only: **Send to Dev Malhotra**; "Nothing changes until Dev Malhotra says yes."
- No manager: **Send to HR**; "No manager is set for you, so this goes straight to HR. Nothing changes until HR says yes."
- Unchanged, HR only: **Send to HR**; today's line.
**Raise again** opens the same form for that day, with the manager's reason shown above it. It makes a new request. The old one stays on the record.
Pill size: **12 px** (`--fs-sm`). Today's `.ac-tag` is 11 px (`--fs-xs`); the nfr floor is 12. This is a deliberate difference for this pill only; it is drawn in the prototype.

### S3 · Manager (Approvals page, 360 px)
Rows follow the 099 pattern: facts left, buttons right on one line (phone: the buttons sit under the facts, right-aligned, 44 px).
- Row: **Isha Banerjee · Forgot to punch out** / day · Now: In 09:42 · Out missing · **Asks to add: Out 18:05** / "reason note" / proof line (S5).
- Buttons: **Clear for HR** and **Decline** (manager then HR). **Approve** and **Decline** (manager only).
- Group note under the heading, always visible: "Clearing sends it to HR. HR makes the final call and corrects the day." / "Approving corrects the day. You cannot take it back here."
- Decline opens the 099 inline box: "Why are you declining? Isha will read this." One line, 140 characters, required. Button **Send decline**. Toast: "Declined. They will see your reason. HR can read it too."
- Clear toast: "Cleared. It is now with HR."
- **A request the manager raised themselves** is not a row to clear. It sits in a quiet group **Not yours to clear**: "You raised this one. Your own manager clears it, so it is not in your number."
- Unchanged and HR only: the manager sees no attendance fixes here, as today (the empty text says so).
- Empty: "Nothing is waiting for you." plus one sentence of what will appear.

### S4 · HR (Approvals page)
- **Decidable rows only.** The page counts and lists: manager-cleared, manager-raised, punch fixes, no-manager, and past-2-working-days. Nothing else has Approve.
- **One trail line per row**, a small grey tag: "Cleared by Dev Malhotra, Wed 9 Dec" · "Punch fix. No manager step." · "Raised by her manager. No manager step." · "No manager is recorded for him." · (amber) "Her manager has not acted since Fri 27 Nov. You can decide it now."
- **With managers** (collapsed, count only): "Not in the number on the menu. Each becomes yours if the manager has not acted in 2 working days." Opens to rows saying who has it and when it becomes HR's. Collapsed because DTC could have hundreds. ⚠ DECISION 2.
- **Declined by manager**, read only, dashed quiet card, no buttons: "Read only. A manager's decline is final. The employee can raise the day again, and it comes to you only after the manager clears it." Each row: **Declined by Dev Malhotra, Tue 8 Dec:** "reason". Shown for 14 days then drops off (still on the record). ⚠ DECISION 1.
- **Manager who is also HR** (prototype state): the row they cleared moves to **Not yours to decide**: "You cleared this as her manager. Another HR person decides it." No Approve.
- **...and the only HR person:** the row stays decidable with an amber trail: "You cleared this as her manager. No other HR person is set, so you can decide it. The record will say so." Toast after Approve says the same.
- **HR acting before the manager.** On this page it cannot happen: a row is not decidable until the manager clears it or 2 working days pass. The one way in is Desk. The record then reads "Skipped. HR approved it from the Desk before the manager acted." (S6). After 2 days: "Not done. The manager did not act in 2 working days." Approving such a row toasts "Approved. The record says the manager did not act in 2 working days."
- HR sees no counts or names of slow managers (psychology: managers are not ranked).

### S5 · Proof (slice 103) together with the levels
Facts (read, `attendance_proof.py`, `attendance_proof` header, 103 `01b`): two Company switches; proof is stamped only on a request the **employee** raised (the same set that gets level 1); `verify_proof` marks the one private file "looked at" after the server sees the caller opened it, never approves, and is derived (a changed file voids it); `approve_verified` approves up to 20 ticked verified rows, each through `decide()`. In 103, verifying is **optional**: an unverified row still approves in one tap. Slice 103's agreed design deliberately removed any forced step or confirm.
**Decided by the founder (14 Dec 2026, after v1):** (1) **Both levels check the proof.** The manager opens the proof and marks it verified before "Clear for HR". HR then opens it and marks it verified itself before approving. HR sees the manager's check as context only. (2) **The proof cannot change from the portal.** A raised request cannot be edited; it can only be withdrawn and raised again. So there is no "proof changed" screen. If someone attaches a file in Desk, 103's existing guard voids the check and its existing sentence tells the approver to look again. If the manager's check is voided that way, the request simply needs the manager's check again. Nothing new is drawn for it.
**What the prototype draws (103's line and words, unchanged):**
| Where | What the person sees |
|---|---|
| Manager row, proof attached, not yet verified | "Proof attached · View · Open the proof and mark it verified to clear this." **No Clear for HR button yet.** After View: "Mark proof verified". After that: "✓ Verified by you, Wed 9 Dec" and **Clear for HR** appears. Decline is always there. |
| Manager row, none asked | "No proof asked for this one (optional at this company)." Clear for HR is there at once. |
| Manager row, needs proof and has none (made in Desk) | **This request needs proof and has none.** Decline it, or ask HR to attach proof first. Clear for HR hidden, Decline stays. |
| HR row, manager-cleared | "Proof attached · View · Manager checked: Dev Malhotra, Wed 9 Dec · Open the proof and mark it verified to approve this." **No Approve button until HR has opened and verified.** Then "✓ Verified by you" and Approve and the tick box appear. |
| HR row, no manager / manager step skipped / manager silent | "Proof attached · View", as today. HR verifies as today. |
| HR bulk | Header "Tick verified rows to approve them together", then **Approve N verified**. Only rows HR verified itself carry a tick. |
| Manager only | Manager opens, verifies, then **Approve**. HR's side is as today. |
| Unchanged, HR only | As today. |
Words: I kept 103's "Mark proof verified" and "Verified by". The founder said "checked"; one word for one thing, so the screen says "verified" everywhere, and "Manager checked:" is used only as the context tag on HR's row. If she wants "checked" everywhere, that is a words change across 103 too.
**Rows with no manager step stay as 103 has them** (one tap, verifying optional). Only manager-cleared rows require HR's own check. `[ASSUMPTION]` this is what she meant; say so if she wants HR to verify every row with a file.
**Build facts for the analyst:**
- The manager's check and HR's check are two checks. 103 stores one verifier. If the manager's check is kept in the same three fields, HR's bulk would see the row as already verified. The manager's check needs its own fields (who, when, file), or the clear step must reset the verified fields. Engineer to choose.
- `verify_proof` refuses anyone without `_may_review()`, so an Employee-role manager cannot verify today. The level-1 path must allow it for direct reports, with the same scope check as clearing. Not checked: the view-log rule for a manager.
- The manager's "Clear" must itself refuse when the proof is not verified (the button is hidden, the server must also refuse).

### S6 · Request record (the audit answer)
Shown in the request block of the day panel (HR, employee, and anyone who audits). Dates only. Lines: Raised by · Rule when it was raised · Manager step · **Proof** · HR step · Result. Six variants are in the prototype: cleared then approved, manager declined, manager step skipped (Desk), manager silent 2 days, no manager, same person with no other HR.

## 3b · Round 1 feedback (14 Dec 2026): the HR wait is a setting
Surbhi: "in case of managers only case, the limit of days to enable for HR to step in, should be configurable". Today the wait is a fixed 2 (`HR_WAIT_WORKING_DAYS`, `attendance_correction.py` ~1502; the HR sentence in `not_yours_yet` ~2080 also says "two").
**Drawn in prototype-v2 (settings card, inside the same group, under the radios):**
- Field **Working days before HR can step in**, a number, shown when "Manager only" is chosen (and, if she agrees, "Manager, then HR"). Help: "A whole number from 1 to 10. Counted on the employee's own holiday list. If the manager has not acted by then, HR may decide. Unchanged and HR only keep 2. Default 2." Error: "Give a whole number of working days between 1 and 10." Saved line: "Saved. HR can step in after N working days if the manager has not acted." Same save-on-change pattern as the filing windows.
- Every place that said "2 working days" reads the number: the two radio descriptions, the employee line "Your manager has not acted in N working days. HR can decide it now.", HR's "With managers" note and each "Becomes yours on <date>", the amber trail "Her manager did not act in N working days", the toast, and the record line. The prototype's top bar has a "Days field on" switch so she can see both versions.
- Unchanged and HR only keep 2, so today does not move.
- ⚠ DECISION 3 (new). **Range:** I drew 1 to 10, default 2. Why: 0 would remove the manager step; above 10 a held day waits two weeks. Owner: Surbhi.
- ⚠ DECISION 4 (new). **Does the same number apply to "Manager, then HR"?** She said manager only. I recommend **yes, one number for both new modes** (today's constant is already the fallback for both, so two numbers would mean a second setting and a second sentence to keep true). Drawn both ways; the default view is "both". Owner: Surbhi.
- ⚠ DECISION 5 (new). **Waiting requests.** The mode is stored on each request, but I drew the number as read live, so changing it moves "Becomes yours" on requests already waiting, and the hint says so. Alternative: store the number on each request (one more field, and "new requests only" stays true). I recommend live: smaller. Owner: Surbhi.
Still open as recommended and unchanged: 14 days for "Declined by manager" (DECISION 1), collapsed "With managers" (DECISION 2).

## 4 · States
| State | Design |
|---|---|
| Loading | The 099 skeleton. Not redrawn. |
| Network drops on Send or Clear | Existing rule: say it may have gone through, check before re-sending. Draft text stays. |
| Manager is on leave or has left | No live manager: request goes to HR and the employee line says so. Manager silent: after 2 working days HR may decide. |
| Team of 400 | The manager list uses 099's paging. "With managers" is a count. |
| Hindi | About 30 percent longer. Pill is one line plus a wrapped line below; the prototype's Hindi switch shows it. **Machine-drafted, needs a native reader.** Today all users are English (ALV-462), so Hindi ships later; strings go through `drT`. |
| Dark | Checked in the prototype with the same tokens. |

## 5 · Findings
| ID | Impact | Kind | Size | P | Evidence |
|---|---|---|---|---|---|
| L1 | High | Fix | S | P2 | One sentence "Waiting for HR" in `SAY` (server) and `acSay`, `acOwnStatus` (portal.js). Both must change from one source. |
| L2 | High | New | M | P1 if missed | A manager's clear must not read as "fixed". Button words and the group note carry this. |
| L3 | Med | New | S | P2 | Needs-proof-none rows reach HR dead unless the manager row hides Clear. |
| L4 | Med | Keep | - | - | 099 row shape, inline decline, "Not yours yet" quiet group carry the new work without a new component. |
| L5 | Low | Improve | S | P3 | `.ac-tag` is 11 px; the new pill is 12 px. |

## 6 · Three biggest decisions
1. **The button says what it does.** "Clear for HR" in the two-level mode, "Approve" only where it corrects the day.
2. **The employee reads the step and the date in plain words**, from one wording table shared by server and portal.
3. **HR sees only what it may decide, one trail line each.** The rest is two quiet, read-only groups: "With managers" (collapsed) and "Declined by manager".

## 7 · ⚠ DECISIONS (for Surbhi)
- **⚠ DECISION 1.** How long "Declined by manager" shows to HR. I drew **14 days**, then it drops off (the record keeps it). Alternative: until the employee raises again. Owner: Surbhi. Blocks: the group's filter.
- **⚠ DECISION 2.** "With managers" is **collapsed, count only** in the new modes (today's 099 "Not yours yet" group is open). Recommend collapsed: DTC could have hundreds. Owner: Surbhi. Blocks: that group.
- **Decided 14 Dec (was 3, 4, 5):** both levels verify the proof; the proof cannot change from the portal, so no "proof changed" state (see S5).
Not decisions, already decided in the brief: button words (Q3), HR fallback after 2 days, Desk skip recorded, same person on both levels.

## 8 · Accessibility and privacy
- Every pill has words; colour never alone. Radios and ticks are real inputs with spoken names. Decline reason box has a label and an alert for the empty case. Targets 44 px on phone (prototype), 34 px on laptop rows as in 099. Field text 16 px.
- Privacy: the decline reason is seen by the employee and HR only, never by colleagues (brief §12). A manager sees only direct reports. The proof file is opened only through "View" (existing log); no file name on the list. The record never shows the reason for absence to colleagues.

## 9 · Subtract pass
Removed: a drawn stepper, a bulk "clear all" for managers, a reminder to slow managers, a confirm box on the setting, a send-back state, a "proof changed" state, a per-row "who is slow" list for HR, a separate Declined page. Kept: nothing the brief did not ask for. The prototype's controls are chrome, not product.

## Not in this slice (for her to decide later)
Manager bulk "approve verified"; per-company setting; reminders; Hindi release; a filter on the declined strip; what a manager decline sends the employee as a bell notice (not checked what a decline sends today).

## For the business analyst: criteria to write
1. Setting: four values in the "Attendance rules" card, default Unchanged, the two hint lines word for word, saved on change, disabled with the existing line for those without rights.
2. Employee status table in §3 S2, same words in month list, day panel and request list; one wording source for server and `portal.js`; Unchanged and HR only keep today's words.
3. Form: routing box and button names as in S2; no manager → "Send to HR" with its line; Raise again prefilled and reason shown.
4. Manager rows, buttons by mode, group notes, decline reason required and shown to employee and HR, own requests in "Not yours to clear".
5. HR rows: only decidable kinds; one trail line each; collapsed "With managers"; read-only "Declined by manager"; same-person rules with the two exact lines.
6. Proof: rows in S5. Clear for HR only after the manager verified; Approve on a manager-cleared row only after HR verified; Clear hidden when needs proof and none; verify path for Employee-role managers; two separate checks; a Desk-attached file voids the check under 103's guard and the request needs the manager's check again.
7. Record: six variants, with Proof and Result lines.
8. Each prototype state maps to a test.

## Usability test plan (High impact: manager clear, employee status)
Five people: 2 managers on a 360 px phone, 2 employees on a phone, 1 HR. Tasks: manager clears one and declines one; employee finds where their request is and raises again; HR approves a cleared row. Success: manager under 30 seconds per row; employee says who has it and since when; nobody thinks "Clear for HR" fixed the day. Change the design if two of five read "Clear for HR" as final.

## Assumptions
- `[ASSUMPTION]` Names in the prototype are made up. The row can take one more line without breaking 099's height budget (not measured).
- `[ASSUMPTION]` The Attendance page's existing day panel can carry the status and record lines.
- Not checked: Hindi wording, what a decline sends today, view-log rule for managers, live screens.

## Design gate — founder decision, 14 Dec 2026

**Design agreed at prototype v2** ("go with the recommendations"). Decided:

1. "Declined by manager" shows to HR for 14 days; the record keeps it after that.
2. "With managers" is collapsed to a count, opened with a tap.
3. "Working days before HR can step in": 1 to 10, default 2, never more than "How far back an employee can ask about their own day" (when that is set).
4. The same number applies to both new modes (Manager, then HR and Manager only). Unchanged and HR only keep 2.
5. Changing the number moves the date on requests already waiting, and the settings hint says so.
6. Lowering "How far back" below the wait is refused, naming the wait field; checked on both saves on the server. A window of 0 is refused while a manager mode is on.

Earlier, same day: both levels check the proof (manager before "Clear for HR", HR again before approving); the proof cannot change from the portal, and the 103 Desk guard is kept as it is.
