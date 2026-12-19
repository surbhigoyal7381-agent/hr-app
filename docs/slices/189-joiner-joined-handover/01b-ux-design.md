---
slice: 189-joiner-joined-handover
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-19
status: draft
inputs: [01-product-brief.md (approved 19 Dec, her decisions at the end), 01a-ux-opportunities.md, 07-devops-inputs.md]
---

# Slice 189 — UX design: the "Joined" hand-over

**Risk tier: 1** (named in the brief). **Prototype:** `docs/slices/189-joiner-joined-handover/prototype-v1/index.html`. It holds only made-up data (Anil Kumar is invented), so it may live in the repo. **Not published as an artifact.** I have no artifact tool in this run. The session that ran me should publish it for Surbhi.

**Scope:** slice 189 only. The colleague announcement and welcome notes are slice 190 and are not drawn.

## 0. What I read, and what I did not

- **Read (code, this worktree, branch `slice/189-joiner-joined-handover`, from `origin/dev` b0553902):** the Home card markup `templates/includes/ess/parts/home.html` (cards "Pending for you" and "Notices"), the row styles `public/css/ess/panels.css:672-700` (`.hm-row`, `.hm-chip`, `.hm-foot`), `homePending` in `public/js/ess/portal.js:9332`, and `joiner_login.py` (`_the_message`, `link`, `DAYS = 7`). Also the design tokens, `ux-learnings.md`, the brief, 01a and 07.
- **Not done:** I did not open the running bench and did not sign in as anybody. "Today" statements are **read in code**, not seen on a screen. Competitor claims are carried from 01a (read 19 Dec 2026).
- **The prototype is not the product.** It draws; it runs no server. Where I say "the code does", I read it. Where I say "the prototype draws", I mean `prototype-v1`.
- **Home page:** the live Home is `/hrms-employee`. I designed for its two cards, Pending for you and Notices. Not for `/hrms-employee-next` (a preview that 404s on production, learning from slice 104).

## 1. Frame

HR (laptop, Desk) fills in a joining block. The reporting manager (phone, between tasks) presses **Joined** on the day. That makes the Employee record. The joiner (frontline, phone) sees a welcome. HR and payroll get one task. Leadership gets one line.

**Serves:** the line manager first, then HR, then the joiner. **Left out on purpose:** ordinary employees (slice 190).

**Three-persona check (CLAUDE.md):**
- **CXO / Leadership:** one Home line "3 joined this week". No task, no badge.
- **HR Manager:** a Joining block on Desk, one shared task, and rows for the exceptions.
- **Employee:** the manager gets two buttons. The joiner gets a welcome. Everyone else sees nothing new.

**One-way rule check:** the manager's convenience must not cost the joiner. It does not. The manager's reason for "Not here yet" goes to HR only. The joiner never sees it and is not shown as late to anyone but HR.

## 2. The worked example

Made-up person: **Anil Kumar**, Packer, Noida. HR agreed **Tue 22 Dec**. Reporting manager: **Sakshi Verma**. HR contact: **Meera Nair**. All three are invented.

1. **Sat 19 Dec.** Meera opens Anil's joiner form on Desk. She types the agreed day 22 Dec, picks Sakshi, attaches his CV and offer letter. She presses **Make the sign-in**. It works.
2. **Sat 19 Dec to Mon 21 Dec.** Sakshi's Home shows, under Pending for you, a quiet group **Joining soon**: "Anil Kumar · Packer · Noida · joins Tue 22 Dec (in 3 days)". No button. It does not count on her bell.
3. **Tue 22 Dec.** The row moves up into Pending for you and counts: **"Anil Kumar joins today"** with **Not here yet** and **Joined**.
4. **Anil arrives.** Sakshi taps **Joined**. A sheet asks **"Anil Kumar started on 22 Dec?"** The first day is already 22 Dec. She taps **Yes, he started**.
5. The press makes Anil's Employee record, links it, copies HR's and Anil's documents. Sakshi sees **"Done. Anil Kumar is in your team's records."** Then a card: **Send Anil his sign-in**, with **Send on WhatsApp** and **Copy message**.
6. Meera and the other HR Managers see one task on Home: **"Set up attendance and bank details · Anil Kumar"** with **Done**. If December's salary slips already exist, a line says so (section 6.8).
7. A leader sees **"3 joined this week"** on Home.
8. Anil signs in, chooses his own password, and sees **"Welcome, Anil"** for 7 days, with **Hide**.

**If he did not come.** On step 4, Sakshi taps **Not here yet** and writes "called, coming Monday". The row stays on her list. Meera sees a row **"Anil Kumar: manager says not here yet"** with the reason. Only Meera can set a new date or mark did not join.

## 3. Click path for each persona

| Persona | Where | Steps |
|---|---|---|
| **HR Manager, making the link** | Desk, form "Alvoraa Joiner Submission" | Open the joiner. In the **Joining** section: type **Agreed joining date**, pick **Reporting manager**, **Attach file** for **CV**, **Attach file** for **Offer letter**, optionally **Add a file** for other interview documents. Press **Make the sign-in**. If something is missing, a dialog lists it and nothing is made. |
| **Manager, before the day** | ESS Home (phone) | Nothing to press. Home, Pending for you, group **Joining soon**. |
| **Manager, on the day** | ESS Home (phone) | Home, Pending for you, **Anil Kumar joins today**. Tap **Joined**. Check or change **First day**. Tap **Yes, he started**. Then **Send on WhatsApp** or **Copy message**. Then **Done**. |
| **Manager, he is not there** | ESS Home | Tap **Not here yet**. Optionally type a reason. Tap **Tell HR**. The row stays; only **Joined** is left on it. |
| **Manager, already marked** | ESS Home | Tap **Joined**. A sheet says who marked it and when. Tap **OK**. |
| **HR Manager, day to day** | ESS Home (laptop or phone) | Home, Pending for you. Tap **Done** on the attendance and bank task. Tap **Try again** on a failed file. Tap **Open** on an exception row (goes to the joiner on Desk). |
| **HR Manager, a "not here yet" row** | Desk, same joiner form | **Joining status** lists what Sakshi said. Press **Set a new date** (type the day, **Save the new date**) or **Mark did not join** (confirm). |
| **Leadership** | ESS Home | Home, line **3 joined this week**. Tap it. A sheet lists name, job, branch and first day. **Close**. |
| **Joiner** | ESS Home | Sign in. Choose own password (existing first-sign-in page). Home shows **Welcome, Anil**. Tap **Hide** to remove it for good. |

## 4. Screens and exact words

English first. Hindi is not live (ALV-462), so Hindi is a **machine draft for a native reader**, drawn only where the person is frontline (section 4.9). The sign-in message already carries both languages (`_the_message`, read in code).

### 4.1 HR on Desk: the Joining section

A new card above "Details the joiner fills in" on the joiner form.

| Field | Label | Rule | Help line under it |
|---|---|---|---|
| Date | **Agreed joining date** * | Required. Today or later. | "Today or later. The manager sees this day." |
| Manager | **Reporting manager** * | Required. Must have a sign-in. | "Must have a sign-in. They get the Joined row." |
| File | **CV** * | Required. | "PDF, JPG or PNG, up to 5 MB" `[ASSUMPTION: types; the 5 MB cap is the joiner's own cap, read in 07]` |
| File | **Offer letter** * | Required. | same |
| Files | **Other interview documents (optional)** | Any number. | none |
| Line | — | — | "The manager sees the name, job and date only. The Joined row shows no file and no pay." |

**The button stays pressable.** A required field never greys a button (ux-learnings, Slice 104). Pressing **Make the sign-in** with something missing shows a dialog:

> **Cannot make the sign-in yet**
> Still needed:
> • Agreed joining date • Reporting manager • CV • Offer letter *(only the missing ones)*
> Fill these in the Joining section, then press Make the sign-in again. Nothing was made.   **[OK]**

The fields that are missing also get a red border and a `*`. Colour is not the only signal: the dialog names each one.

**Reporting manager has no sign-in:** the refusal says "Rahul Mehta has no sign-in, so the Joined row cannot reach them. Pick someone with a sign-in." This is the only added refusal.

**Joiners made before this slice** (already signed in, no date or manager): the Joining section is shown unfilled with a line "Add the day and the manager so the manager's row appears". Nothing is forced.

### 4.2 Desk: Joining status (after the sign-in is made)

A card of dated lines, newest at the bottom. Examples the prototype draws:

- "Sign-in made. Joining Tue 22 Dec. Reports to Sakshi Verma."
- "Sakshi Verma said: not here yet. "called, coming Monday" Nothing was cancelled. Only you can set a new date or mark did not join." **[Set a new date] [Mark did not join]**
- "Sakshi Verma marked Anil Kumar as joined on 22 Dec at 9:12 am. First day: 22 Dec." Then "Employee record made and linked: HR-EMP-00431." Then "Files: 2 of 3 copied. **Offer letter did not copy.** **[Try again]**" or "All 3 copied."
- Arrival only (no form): "Anil has not sent his details. No record was made. Ask him to send the form, then press Make their employee record. The first day will be 22 Dec."
- Did not join: "Marked as did not join. His files are erased after 45 days, like any joiner who does not join."

**Set a new date** dialog: "Set a new joining date", one date field, "The manager's row waits for that day.", **[Back] [Save the new date]**. Error: "Pick today or a later day."

**Mark did not join** dialog: "**Mark Anil Kumar as did not join?** The row leaves the manager's list. His files are erased after 45 days. This cannot be undone. **[Back] [Yes, he did not join]**." A destructive action with a confirm and a stated consequence.

### 4.3 Manager Home: Pending for you

Reuses the Home card (`.hm-card`, `.hm-row`). Two groups, same pattern as slice 083's "Waiting on someone else": the counted rows first, the uncounted group last.

| State | Row words | Buttons | On the bell? |
|---|---|---|---|
| Before the day | **Anil Kumar** / "Packer · Noida · joins Tue 22 Dec (in 3 days)" under a grey heading **Joining soon** *not your turn yet, nothing to do* | none | No |
| The day | **Anil Kumar joins today** / "Packer · Noida · agreed Tue 22 Dec" | **Not here yet** (text button), **Joined** (primary) | Yes |
| Late | **Anil Kumar was due on 22 Dec** / "Packer · Noida · 2 days ago" | same | Yes |
| After "Not here yet" | **Anil Kumar was due on 22 Dec** / "Packer · Noida · you told HR he is not here yet, 23 Dec" | **Joined** only | Yes |
| Many | first 5 rows, footer "Showing 5 of 6" and **See all 6** (the existing Home footer) | | Yes |
| Empty | "**Nothing waiting for you**. People joining your team show here from their first day." | | — |

**Late is not red.** Red is for "wrong". A late row may be late because HR never told the manager. Neutral words, no colour change. The words carry the date.

**Why "Joining soon" is not counted:** nothing can be done yet. A badge counts only what the person can act on (ux-learnings, Slice 083). Shown up to 14 days ahead (⚠ DECISION D4, small).

Buttons: **44 px high**, text 13 px on the button face, right-aligned on the same line as the facts (P9, rule given 6 Dec). At 390 px the facts wrap to two or three lines to make room (seen in the prototype). At 200% text the buttons wrap under the facts.

### 4.4 Manager: the Joined sheet (confirm)

> **Anil Kumar started on 22 Dec?**   *(the date in the title follows the picker)*
> Packer · Noida
> **First day** [ 22/12/2026 ]  *Agreed day was Tue 22 Dec. If he started later, pick that day. You can pick up to today.*
> Anil joins your team's records. Payroll, HR and leadership are told. Next you can send him his sign-in on WhatsApp.
> **[Back]  [Yes, he started]**

- The picker is the phone's own date picker, **minimum = the agreed day, maximum = today**. A day outside the range cannot be chosen.
- The title is a question about a fact, "started on", not "create a record". No word about creating, no word about blame (brief §13 psychology row).
- The button names the result: **Yes, he started**.
- **While saving:** the button reads **Saving...**, is disabled, and the line "Saving. This can take a few seconds. Please do not press again." appears. The press is locked on the server too (OPS-1).
- The manager is **not** shown any pay or payroll warning. That goes to HR (section 4.8).

**Joiner never sent the form** (⚠ DECISION D3, same as the brief's recommendation). The sheet replaces the last paragraph with an amber note:

> Anil has not sent his details yet. We will note that he started on this day. HR will finish his record. There is no sign-in message to send yet.

Result: "Done. We noted that Anil Kumar started on 22 Dec. HR has been told." **[OK]**. No Employee record is made, because the Employee needs details the joiner never gave. HR gets a task row (4.7).

### 4.5 Manager: send the sign-in (shown once)

After a successful press. Her D3 change: the manager sends it.

> ✓ **Done. Anil Kumar is in your team's records.** Payroll, HR and leadership have been told.
> **Send Anil his sign-in**
> Send it on WhatsApp now. It will not be shown again after you close this.
> *[the message, Hindi then English, as `_the_message` writes it. The password shows as ••••••••.]*  **Show the password**
> Anil chooses his own password the first time he signs in. This one stops working after 7 days. After you send it, please delete the message from your chat.
> **[Done]  [Copy message]  [Send on WhatsApp]**

- **Password hidden until tapped.** Why: a manager on a shared or crowded phone. One tap shows it. (My choice, small.)
- **Send on WhatsApp** opens WhatsApp with the message ready. If the joiner gave a mobile number on his form, it opens to that number; if not, WhatsApp asks who to send to. `[ASSUMPTION: the joiner's number is on his form. Not checked.]`
- **Shown once, with a guard.** If the manager taps **Done** and has neither sent nor copied, a warning appears inside the sheet: "You have not sent or copied it yet. It will not be shown again. HR can make a new one if you close now." **[Go back] [Close anyway]**. Not a second pop-up.
- **7 days, own password:** the 7 days is `DAYS = 7` and the first-sign-in password change is what the existing message tells him (`joiner_login.py`, read, not tested).
- **If the manager closes it unsent,** HR already sees "login not used" and "expired" states on the existing joiner list (`joiner_login.py:687-710`, read in code) and can make a new one. No new nag.
- **Compliance note:** the password sits in a WhatsApp chat on the manager's phone. She accepted this (19 Dec). The delete line and the 7-day expiry are the mitigation. ⚠ COMPLIANCE for the security engineer to write down (D7).

### 4.6 Manager: Not here yet

> **Anil Kumar is not here yet?**
> This does not cancel anything. HR is told. The row stays on your list until he starts.
> **Reason (optional)** [ e.g. called, coming Monday ]  *Only HR sees this. Please do not write health or family details. 100 letters at most.*
> **[Back]  [Tell HR]**

- Result toast: "HR has been told. The row stays here until he starts."
- **Used once.** After it, the row has only **Joined** (4.3). Why: a second "not here yet" every morning is a daily chore and does not tell HR anything new. If he does not come, HR decides. (⚠ DECISION D1.)
- **The reason is free text, so it is a privacy risk.** A manager may type an illness. It is limited to 100 letters, goes to HR only, and the hint says what not to write. The joiner never sees it. Leadership never sees it. ⚠ COMPLIANCE for D8.

### 4.7 HR and payroll Home

Rows in Pending for you. All counted: each is work owed.

| Row | Words | Button |
|---|---|---|
| Attendance and bank | **Set up attendance and bank details · Anil Kumar** / "Packer · Noida · joined 22 Dec · for HR and payroll" | **Done** |
| Payroll warning (on the row above, only when it applies) | "! December salary slips are already made. Anil's days from 22 Dec are not in them. Add those days as arrears." | — |
| File failed | **1 file did not copy · Anil Kumar** / "Offer letter. His record is made, the other 2 files are on it." | **Try again** |
| Not here yet | **Anil Kumar: manager says not here yet** / "Sakshi Verma · 23 Dec · "called, coming Monday"" | **Open** (to Desk) |
| Arrived, no form | **Anil Kumar started on 22 Dec, details not sent** / "Ask him to send the form, then make his record. Noted by Sakshi Verma." | **Open** |
| Empty | "**Nothing waiting for you.** New joiners' tasks show here from the day the manager says Joined." | — |

- A caption under the card says "Seen by: every HR Manager of the company. Anyone can tick Done and it closes for all." This is review text in the prototype. In the product the row says who ticked Done on the Desk status.
- **The row names the document type ("Offer letter"), never the file name.**
- **One task, not two** (⚠ DECISION D2): the brief asks for a Payroll task and an HR task. At DTC payroll people hold the HR Manager role (memory note, not re-checked), so both would go to the same people. I drew one task. If a tenant gets a separate payroll role, the same row goes to that role as well.
- **No notice for these people in the Notices card.** The task row is the notice. Why: a stored notice text would have to carry the person's name or a reference only (07, OPS-4). Rows drawn live can show the name. So there is **no new Notification Log kind** for HR, payroll, the manager or leadership. This removes work (see the subtract pass).
- **Done has no undo.** A mistaken tap closes the task for everyone. P3 risk (D9).

### 4.8 The payroll warning

**Where:** on the payroll task row (4.7) and in the Desk Joining status, only when the first day falls in a month whose salary slips already exist. Never on the manager's screen, never on the joiner's. No cut-off setting (her decision).

> December salary slips are already made. Anil's days from 22 Dec are not in them. Add those days as arrears.

Amber box, with a "!" and words (colour is not the only signal).

### 4.9 The joiner's Home

> **Welcome, Anil**
> We are glad you are here. Your manager is Sakshi Verma.
> Need help? HR: Meera Nair, 98xxxxxx12 *(shown only when the tenant has an HR phone number, as `hr_contact()` does for the sign-in message)*
> *Shows for 7 days. After Hide it does not come back.*   **[Hide]**

- At the top of Home, above Check In. Compact. Not a pop-up. Not shown at every open once hidden.
- **Hide** stays hidden (stores only the hide). After 7 days it is gone with no action.
- **Counted from the press** (her D7), not from the first sign-in. Risk: if the manager sends the sign-in late, the joiner sees fewer than 7 days. P3. ⚠ DECISION D5.
- No count, no "nobody has said hello" line, nothing about pay.

**Hindi drafts (machine, for a native reader; not in the prototype):**

| English | Hindi draft |
|---|---|
| Welcome, Anil | स्वागत है, अनिल |
| We are glad you are here. Your manager is Sakshi Verma. | हमें खुशी है कि आप यहाँ हैं। आपकी मैनेजर सकशी वर्मा हैं। |
| Hide | छिपाएँ |
| Shows for 7 days. After Hide it does not come back. | यह 7 दिन दिखेगा। "छिपाएँ" दबाने के बाद वापस नहीं आएगा। |

### 4.10 Leadership Home

One tappable line above Pending for you:

> **3 joined this week**
> Noida 2, Ambala 1 · See who  ›

- Tap opens a sheet **"Joined this week"** with "Your company. Name, job, branch and first day only." and the rows.
- **Not a task.** Adds nothing to the bell. **When nobody joined, the line is not drawn** (no "0 joined").
- Audience: users with the role **Leadership**, **their own company** (her D4; the role is read in `people_trends.py:37`, brief).
- The Leadership line is not an announcement to colleagues. It is the leaders' own view. It does not use the joiner's opt-in of slice 190. ⚠ COMPLIANCE confirm with security that naming a joiner to Leadership needs no tick (D6).

### 4.11 Error and odd states

| State | Where | Words |
|---|---|---|
| Already marked | Manager sheet | "**Already marked.** Sakshi Verma marked Anil Kumar as joined on 22 Dec at 9:12 am. Nothing new was made." **[OK]** If the viewer did it: "You marked Anil Kumar as joined on 22 Dec at 9:12 am." (a line says "you" only to the person who did it) |
| Save failed | Manager sheet | "**Could not save.** Nothing was changed. Check your signal and try again. If it keeps happening, tell HR this code: JN-4F2A." **[Back] [Try again]** (code is a sample) |
| Slow | Manager sheet | button "Saving...", line "Saving. This can take a few seconds. Please do not press again." |
| Network drops mid-press | Manager sheet | The date stays in the sheet (not cleared). On return: "It may have gone through." and the app re-reads the row before allowing another press. Not drawn; see risk R2. |
| File retry fails | HR row | "Still could not copy the Offer letter. Try again, or tell support: JN-4F2A." |
| Reporting manager changed or left before the date | Manager, HR | The row follows the joiner's reporting manager field. If it is empty it goes to HR. (Brief §13.) Not drawn. |
| No-show marked by HR | Manager | The row disappears at the next Home load. A tap on a stale row says: "HR has marked this person as did not join. Nothing for you to do." |

## 5. Notifications that are not ignored (her UX request)

Her question: "make sure the login user sees the notification, not just ignores it."

| Person | What must happen | How it is made unmissable | What it is not |
|---|---|---|---|
| Manager | Press Joined | A counted row in Pending for you, from the agreed day. **It stays until acted on** and adds to the bell number. | Not a pop-up. Not e-mail (muted bench-wide, memory note). No dismiss. |
| HR and payroll | Set up attendance and bank | A counted row with **Done**. Stays until someone ticks it. | Not a Notices item. Not e-mail. |
| HR | Handle exceptions | A counted row for each: not here yet, no form, file failed. | Not a daily summary. |
| Leadership | Know | One line on Home. | Not a task. Not counted. |
| Joiner | Know they are welcome | A card at the top of Home for 7 days. | Not a pop-up. Not shown again after Hide. |

**Why this works and a plain notice does not:** the row sits in the card people already open, it counts on the bell, and it leaves only when the work is done, someone else did it, or it is no longer theirs. This is the 083 rule "no dismiss on work owed", which I reused as is.

## 6. States and the heavy cases

| Case | What the prototype draws |
|---|---|
| Empty | Manager, HR: "Nothing waiting for you". Leadership: no line. Joiner: Home as today. |
| Soon | Joining soon, uncounted. |
| Due, late, not here yet | Section 4.3. |
| Heavy (6 joiners at once) | Footer "Showing 5 of 6" and **See all 6** (the Home footer; reuses a component). Review control "Manager has 6 joiners". |
| Loading | The Home card's existing skeleton (`.hm-skel`). Not redrawn. |
| Failed load | The existing `failBox` with its retry. Not redrawn. |
| No permission | A person who is nobody's reporting manager sees no row. Hidden, not greyed. |
| Long name | Rows wrap (`overflow-wrap:anywhere`); no name is cut off on the Joined row. |
| 200% text | Buttons wrap under the facts. Facts do not truncate. |
| Hindi at +30% | The rows already wrap. Not measured. |

## 7. Privacy, on every screen

| Screen | Who sees it | The least they need |
|---|---|---|
| Joining block | HR roles only (Desk) | CV, offer letter, other documents |
| Joining soon / today | The joiner's reporting manager only | Name, job, branch, date. **Never CV, offer letter, pay, phone.** |
| Not here yet reason | HR only | One line, 100 letters |
| Sign-in message | The manager who pressed Joined, once | Username and temporary password, 7 days |
| Payroll task and warning | HR Managers of the company | Name, job, branch, first day |
| Leadership line | Role Leadership, own company | Name, job, branch, first day |
| Welcome card | The joiner | Own first name, manager's name, HR contact |

**⚠ COMPLIANCE (D7):** the Joining block says the manager never sees the files. That is true of the Joined row. But once the files are copied to the Employee, slice 100 lets a tenant tick which document types a manager may read. If a tenant ticks "CV" or "Offer letter", the manager could read them there. I wrote the on-screen line about **the row** only, not about the Employee record. Security and the analyst must decide whether these two types are locked away from that setting. Owner: `hrms-security-privacy-engineer`.

**Small groups:** the Leadership line shows the number and the branch split. At one person per branch the split names that person. It is already a list of names behind the tap, so there is nothing hidden to protect. No small-group rule applies because it is not a statistic about leave, ratings or pay.

## 8. Accessibility (WCAG 2.2 AA, nfr-budget §7)

- Every control is a real button or input with a visible label. Sheets and dialogs carry `role="dialog"` and `aria-modal`. Focus outline 3 px.
- **Words beside colour:** "Joining soon", "was due on 22 Dec", "Saving...", "!" plus the warning text.
- Tap targets 44 px on the phone (measured by reading the CSS: `.bp,.bs,.tb` min-height 44). The hide-password button is a 44 px text button.
- Field text 16 px (the date picker and the reason box).
- Dark theme drawn; the "on-primary" text colour is a token, not white, so it passes in both themes (learning, slice 083).
- **Not done:** I did not run a measured 390/360/195 px pass or a keyboard pass on this prototype. One look at desktop and phone only. P3 gap. The reviewer should do it.

## 9. NFR numbers as screen decisions (nfr-budget)

- **A press can copy up to 12 files** (07). The press shows **Saving...** and locks the button; the Employee is made first and files copy after, so a slow file never loses the arrival. If a file fails, HR gets the row (4.7). `[ASSUMPTION: engineer measures; if over 500 ms the copy moves to the existing queue, and HR's file status says "Copying..." until done. Not drawn.]`
- **Patchy network:** the date the manager picked stays in the sheet if the call fails (draft kept on the device while the sheet is open). It is not saved to storage on a shared handset.
- **Many rows:** the manager's list caps at 5 with "See all", as Home does.

## 10. Findings

Kind: New unless said. IDs use the prefix J (joiner).

| ID | Finding | Impact | Kind | Size | Severity |
|---|---|---|---|---|---|
| J1 | No field for agreed date or manager; no HR upload for CV or offer letter (01a §1.1, read in code) | High | New | M | P2 |
| J2 | The manager has no list of incoming joiners (01a, grep) | High | New | M | P2 |
| J3 | Nothing tells payroll or leadership that someone arrived (01a §1.2) | High | New | M | P2 |
| J4 | **Not here yet** has to leave the row open and tell HR (her D6) | High | New | S | P2 |
| J5 | A document that fails to copy must be named by type and be retryable | Medium | New | S | P2 |
| J6 | Reassurance "manager never sees the files" can be falsified by slice 100's setting | High | Fix | S | **P1 until security answers** |
| J7 | The password shows on a manager's phone and sits in a chat | High | Improve | S | P2, accepted by Surbhi |
| J8 | The Home Pending card and the bell already count work (083); reuse them | — | **Keep** | — | — |
| J9 | The existing sign-in message (Hindi first, English second) is fit to forward as is | — | **Keep** | — | — |
| J10 | The existing "Link the employee record" step and its confirm by name | — | **Keep** (HR's manual path still exists for arrival-only joiners) | — | — |

## 11. Heuristics, red team, test plan

**Nielsen, one line each where they apply:** visibility of status (the row says "was due on 22 Dec", the sheet says "Saving..."); match to real world (started on, not create record); user control (Back on every sheet, Not here yet cancels nothing); error prevention (date picker limited to the legal days, press locked); recognition (names and dates on the row); help recover (every error says what to do, with a code); minimalist (one task, one line, no new screen).

**Persona walkthrough, steps to finish the top task:**

| Persona | Before | After |
|---|---|---|
| Manager | Nobody tells her; she hears from HR on WhatsApp; no record | Open Home, tap Joined, tap Yes, tap Send on WhatsApp: **4 taps**, under 2 minutes |
| HR | Makes the record by hand on Desk after chasing the date | Fills one block; later ticks Done |
| Joiner | No welcome | Home shows it |

**Frontline bar:** manager row to sent WhatsApp is 4 taps. Phone, 16 px fields, 44 px buttons. **Passes in design; not measured on a device.**

**Refusals:** nothing designed that ranks or watches a person. The reason box is the one risk and is limited.

**Red team:**
- *Brand-new manager:* the row says what to do in two buttons; no training.
- *Expert in a hurry:* two taps plus the date, already filled.
- *Tapped too early:* the row appears only from the agreed day, and the date picker cannot be before it. **Not here yet** answers her worry that the joiner is late and nobody told the manager.
- *Tapped too late:* pick the real first day, up to today. HR sees the payroll line if a closed month is touched.
- *Network drops:* nothing is half-saved; the Employee is made in one step or not at all. Risk R2: if the answer is lost after a save, the second press returns "Already marked" with "You marked...". That is the honest recovery.
- *100x bigger:* 6 joiners is drawn; 600 is the same cap.
- *Wrong person pressed Joined for a different joiner:* not possible; the row is one name. Pressing for the wrong **day** is a manager's call and the date is shown.

**Usability test plan (High impact: the manager press).** Five branch managers, phone, a sample row. Tasks: (1) find out who is joining this week; (2) mark the joiner as joined, backdated one day; (3) send the sign-in; (4) say what the joiner has to do next; (5) tell HR the joiner is not here. Success: all five finish tasks 1, 2, 3 and 5 without help in under 2 minutes; four of five say what Joined does in their own words. **What would change the design:** if two managers cannot tell Not here yet from "cancelled", the words change; if anyone closes the sign-in sheet without sending, the guard becomes a blocking step.

## 12. ⚠ DECISION items

| # | Decision | My call in the prototype | Owner | Blocks |
|---|---|---|---|---|
| **D1** | Is **Not here yet** usable once or every day? | Once. After it only Joined is left. HR decides after that. | Surbhi | Spec |
| **D2** | One shared task for payroll and HR, or two tasks? Who is "payroll" on a tenant with a payroll role? | One task, to every HR Manager of the company. Done closes it for all. | Surbhi (role names); analyst | Spec, who gets the row |
| **D3** | A joiner who never sent the form: Joined records arrival only, no Employee, HR task | **Same as the brief's recommendation.** I do not differ. | Surbhi | Spec |
| **D4** | How far ahead "Joining soon" shows | 14 days. A cap is needed or a joiner entered months early sits on the list. | Surbhi (small, reversible) | — |
| **D5** | The welcome card counts 7 days from the press, not from the first sign-in | As she said (D7). Risk: a late message eats days. | Surbhi | — |
| **D6** | Naming the joiner to Leadership needs no tick (slice 190's tick is for colleagues) | Yes, no tick for Leadership. | Surbhi; security | Spec |
| **D7** | ⚠ COMPLIANCE: slice 100's manager-can-read setting could expose the CV and offer letter; and the password in a manager's WhatsApp | Row-only promise on screen; delete line and 7-day expiry. | `hrms-security-privacy-engineer` | 01c |
| **D8** | ⚠ COMPLIANCE: free-text reason for Not here yet | 100 letters, HR only, hint says what not to write | Security | 01c |
| **D9** | Done has no undo | Accept for now (P3) | Surbhi | — |
| **D10** | Late row is neutral, not red | Neutral, words carry the date | Surbhi (small) | — |
| **D11** | A past agreed date is refused ("Today or later"), but HR may need to enter someone who already started | Refuse. If she wants it, HR enters today. | Surbhi (small) | Spec |

## 13. What the business analyst must turn into acceptance criteria

1. **Make the sign-in is refused** when date, manager, CV or offer letter is missing, and the message names each missing item. Optional documents never block. A past date and a manager without a sign-in are refused with their own sentences.
2. **Manager row timing:** no counted row and no button before the agreed day; a counted row with two buttons from the agreed day; it stays until acted on; it adds to the bell and Pending count; "Joining soon" never adds to either.
3. **Joined:** the date field starts at the agreed day, accepts only agreed day to today; the press makes the Employee, links it and copies the documents in one locked step; a second press (same person or another) makes nothing and says who and when.
4. **No form sent:** Joined records the arrival and the first day, makes no Employee, and gives HR a counted row.
5. **A failed file** is named by type; the Employee still exists; HR can retry; a retry that succeeds removes the row.
6. **Not here yet:** stores the optional reason (100 letters), tells HR, cancels nothing, leaves only Joined on the row, and is not visible to anyone except HR.
7. **HR only:** set new date and mark did not join; the second asks a confirm and cannot be undone; the manager's row goes away at the next load, and a tap on a stale row says why.
8. **Sign-in message:** shown to the manager once, only after a successful Joined that made an Employee; password hidden until tapped; closing unsent shows the guard; the password is never stored by the browser; the joiner must choose a new password at first sign-in; the old password stops working after 7 days.
9. **Payroll warning** appears only when salary slips exist for the first day's month, only to HR Managers, and says add the days as arrears. No cut-off setting.
10. **Payroll and HR task:** one counted row per joined person, **Done** closes it for all HR Managers, shows who closed it.
11. **Leadership line:** only role Leadership, own company, this week; hidden when zero; no task; no badge.
12. **Welcome card:** 7 days from Joined; **Hide** persists; none after day 7; first name only.
13. **Privacy:** the manager never sees the CV, offer letter or pay on any screen or in any message. No stored notice text carries a name or a file name. No browser storage holds the password.
14. **Words:** the exact strings in section 4.
15. **Phone:** buttons 44 px, fields 16 px, text at 12 px or more, no sideways scroll at 390 px or at 200% text.

## 14. Not in this slice (for Surbhi to choose)

A reminder to the manager on the day after (a nag, and the row is enough). A "first week" checklist for the manager. An undo on Done. A Hindi switch on the manager's and HR's screens. A photo on the welcome card. A per-tenant "joining soon" window. A count of how long a row has waited, shown to HR. Backdating an agreed date for someone who already started.

## 15. Subtract pass

**Removed from my own first idea:** a separate Joining page; a Notification Log kind for the manager, payroll and HR (the rows are drawn live); a second task for payroll; a "Did not join" button on the manager's side (her change: Not here yet); a reminder to HR after 3 days (the brief's flowchart had one; with payroll and HR being the same people it adds nothing); a Hindi switch. **Kept:** the password guard on Close, because a secret shown once needs one check.

**Rung on the cost ladder:** new fields and a Joining card on the existing joiner doctype (customisation); one new part in the existing Home Pending feed and the 083 count; one new Home line and one card. No new DocType, page, app, queue or e-mail. Cheaper rungs rejected: "already there" fails (no field, no list, no row); "configuration" fails (no setting gives a manager a button that makes an Employee).

## 16. Learning loop

Added to `.claude/context/ux-learnings.md` in this run: a feedback row for this design and three checklist items (a reassurance that a setting can falsify, a reason box as a privacy surface, a row that serves two meanings of "late").

## v2 change log (19 Dec 2026, after Surbhi's feedback on v1)

**Her words:** "Make the joining date a date picker and also same way the manager's name should be a search box to type and search the name of the manager." **Prototype:** `prototype-v2/index.html`. Only these two Desk fields changed. Nothing else differs from v1.

**What the HR screen is (read in code):** a **Desk form**, "Alvoraa Joiner Submission", with its buttons in `public/js/alvoraa_joiner_submission.js` (`frappe.ui.form.on`, `add_custom_button`). It is not a Desk dialog and not an ESS page. So both fields are **standard Frappe field types, no custom component**:

| Field | Frappe type | What it gives for free | v2 draws |
|---|---|---|---|
| Agreed joining date | **Date** | The calendar picker; typing is allowed. | A date picker. Dates before today refused (D11): the picker greys them, and a typed past date shows "Pick today or a later day." |
| Reporting manager | **Link to Employee** | Type-ahead search; the dropdown lists matches; the field shows the employee **name**, not the ID, when the Employee doctype shows its title in links `[recall - verify: I did not open employee.json this run; check `show_title_field_in_link`]`. | A type-to-search box. Each match shows name, then designation and branch under it. A person with no sign-in is marked "no sign-in" and refused on pick. No match: "No employee in your company matches "zzz". Check the spelling, or ask the manager to be added as an employee." |

**Two things the engineer must add to the standard Link:** (1) a **query filter** to the HR user's own company and Active employees; (2) the designation and branch in the dropdown (Frappe shows these as the description line through the doctype's search fields; configuration, not code `[recall - verify]`). The "no sign-in" refusal stays a server check.

**New findings from reading the Desk file (not asked, P2):**
- The existing code shows **Make the sign-in only after HR types "Signs in with" and saves**, and the button is absent before that. v1 and v2 draw it always pressable with a refusal. The spec must pick one. Recommendation: keep the existing rule for "Signs in with" (absent plus a line saying why) and add the refusal only for the four new items.
- The existing header comment records a **logged DTC fault**: a back-dated joining date makes Frappe mark the person Absent for every day since. The manager's **First day** picker can go back to the agreed day. If the manager picks an earlier day than the press, Frappe may mark Absent days. ⚠ DECISION D12 (Surbhi, engineer): confirm the press cannot trigger that backfill, or limit the first day to today. I have not changed the design.

## v3 change log (19 Dec 2026, after Surbhi's feedback on v2)

**Her words:** "pending for you will be a growing list of actions that needs the manager's attention so these list might loose attention, it should have its dedicated section". **Prototype:** `prototype-v3/index.html`. Changed: only where the joiner rows live. Everything else is as v2.

- **Manager Home:** a new card **New joiners**, placed **above Pending for you** and Notices. It holds the **Joining soon** group (no button) and the **joins today / was due** rows with **Not here yet** and **Joined**. Words, buttons and sheets are unchanged. Section 4.3's table now describes rows in this card, not in Pending.
- **Hidden when empty:** if nobody is joining the manager's team there is no card and no empty state (a card that says "nothing" every day is the noise she is avoiding). Pending for you keeps its own empty state.
- **The badge still counts the rows to mark.** The chip reads "1 to mark". Joining soon never counts. Pending's own chip no longer includes joiners. The bell number is unchanged (rows to mark, plus unread notices). One number, one writer still holds (083): the bell sums the New joiners count and the Pending count that the browser already has.
- **Cap:** 5 rows then "Showing 5 of 6" and **See all 6**, as before, now inside this card.
- **HR and payroll (⚠ DECISION D13):** I recommend the same move. The payroll task, the file-failed row, the not-here-yet row and the no-form row are per-person, time-bound items, and HR's Pending is the biggest generic list in the product (approvals, regularisations), so the same loss of attention applies. Logic is the same, so v3 draws them in the **New joiners** card too, with a review-bar switch **HR joiner rows** (Own card / Inside Pending) so Surbhi can compare. Default: own card. Her call. Cost if she says no: none, the rows are the same.
- **Leadership, joiner:** unchanged. Leadership has one line, not a list.
- **Cheaper rung check:** one more card on Home, drawn from the same live feed as Pending. No new endpoint or DocType. The count source is one more part in the existing inbox feed (the engineer should confirm).

## Open questions

| Question | Owner | Blocks |
|---|---|---|
| D1 to D11 above | Surbhi (D7, D8 with security) | Spec, 01c |
| Does the Employee save need fields beyond the joiner's nine? | Engineer | Whether the press can ever fail on a clean joiner |
| Is the joiner's mobile number on his form (for the WhatsApp button)? | Engineer | The WhatsApp wording |
| Which roles are "payroll" on each tenant? | Surbhi | D2 |
| Does slice 100's setting let a manager read CV or offer letter once copied? | Security, analyst | The privacy line on the Joining card (J6) |
| A measured pass at 390, 360 and 195 px and a keyboard pass | Reviewer or test engineer | Release |

## Assumptions

- [ASSUMPTION] The manager's phone has WhatsApp and she presses Send herself.
- [ASSUMPTION] CV and offer letter file types are PDF, JPG and PNG, 5 MB each (the joiner's own cap).
- [ASSUMPTION] "Joining soon" shows 14 days ahead.
- [ASSUMPTION] The date picker on the manager's phone is the browser's own; its range is enforced again on the server.
- [ASSUMPTION] Leadership users have a Home on `/hrms-employee`.
- [ASSUMPTION] The prototype's desk date field is a plain number box only because the prototype has no calendar; the product uses Frappe's date control.

## Handoff note

For the analyst and security engineer: the two things I could not settle from code are whether slice 100's "managers may read this document type" tick can expose the CV and offer letter after the copy (J6), and whether the Employee can always be made from the joiner's nine details (if not, the press can fail for a clean joiner and the error sheet is the only way out). The prototype draws two choices of mine that differ from the brief's list: one shared task instead of two, and no Notices item for HR or payroll. Both remove work, and both are listed as decisions so Surbhi can say no.

## Her design decision (19 Dec 2026, in chat): "go with this design, yes to D12 and D13"

- **Design agreed at prototype v3.**
- **D12, yes:** the manager's first-day choice is **today only**. A back-dated joining date makes Frappe mark the person Absent for every day since. If the person really started earlier, HR fixes those days.
- **D13, yes:** HR's joiner items get their own "New joiners" card, the same as the manager's, not inside Pending.
- **The designer's other defaults** (D1-D11 in §12) stand under "go with this design": "Joining soon" shows 14 days ahead; "Not here yet" can be used once; the welcome card runs 7 days from the press; a joiner with no form is recorded as arrived and HR gets a task; Done cannot be undone; a past agreed date is refused.
- **The payroll role is not named yet.** Until she names one, the shared payroll and HR task goes to the company's HR Managers (the default in 01b D2).

## Payroll role (19 Dec 2026, in chat)

Her words: "payroll team uses the HR Manager role but they also have their own specific role. Ideally they would use their own roles, it is because DTC has given them the responsibility to upload employee data so they are getting HR manager rights".

A read-only check on DTC production (19 Dec 2026) found the role **"Payroll team"**, held by 2 users. 1 of them also holds HR Manager. DTC has 9 HR Manager users. It is a site-made role on DTC; other tenants were not checked. **Consequence:** sending the payroll task to HR Managers only would miss one of DTC's two payroll people. Proposal (waiting for her yes): the payroll task goes to a role picked per company, and DTC picks "Payroll team". If no role is picked, it goes to HR Managers.
