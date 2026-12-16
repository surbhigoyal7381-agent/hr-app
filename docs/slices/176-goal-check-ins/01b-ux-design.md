---
slice: 176-goal-check-ins
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-13
status: draft
inputs: [01-product-brief.md (with Surbhi's decisions at the brief gate and her 13 Dec 2026 list), her review of prototype v1 (13 Dec 2026), 01a-ux-opportunities.md, 07-devops-inputs.md §1, ux-learnings.md, design_system.html]
---

# 176 Goal check-ins: the form, the history, the manager's list and the company setting

**Current prototype: v2** at `docs/slices/176-goal-check-ins/prototype-v2/index.html` (the lead session publishes it). v1 stays in `prototype-v1/` so the change is visible. **Where v1 and the v2 section below disagree, v2 wins.** The rest of this page is the v1 text.

**Prototype v1:** `docs/slices/176-goal-check-ins/prototype-v1/index.html`. One file, no server, open it in a browser. **I could not publish it** (no publish tool in this run). The session that ran me should publish it. Every name, goal and number in it is **Sample** and is tagged so on screen. Two things to know: the demo bar at the top has a "Jump to" list for every state in section 4, and a "Network" list that fakes no signal and no answer. A link ending `#j1` opens that jump directly (`?dev=desk` for desktop).

**Risk tier:** Tier 1 (set in the brief). This design adds no pay, rating or score. It does show one person's words to a second person, so section 7 matters.


## v2: what changed after Surbhi's review (13 Dec 2026)

Her words: "shouldn't all ongoing goals be mandatory to cover in check-in. Also i can't see how the older comments from the manager and employee will show to themselves or the new manager. and what would the HR manager see once the check in is submitted." Logged in `ux-learnings.md` first.

**Prototype v2** adds a fourth person in the demo bar, Sunil Kumar (Asha's new manager), and a "Jump to" entry for every new screen. In the sample, Asha's manager changed on 1 Dec 2026: Ravi Sharma until 30 Nov, Sunil Kumar from 1 Dec. I read nothing new in code for v2; every statement about today's screens above still holds only as read in v1. The Team page and the HR page are drawn from scratch and are **not** copies of the real Team View or any real HR page (I did not open them).

### Change 1. Every open goal must be covered

- Each goal needs **% done** (a whole number 0 to 100) and **On track / Needs help**. **The note is needed only when "Needs help" is picked**; otherwise it is optional, and the label says it helps. Nothing is pre-filled. "Last time" is shown as text.
- Footer: **"3 of 5 goals covered"**. A row shows a green "Covered" chip with a tick, or the words "To do".
- **Send stays tappable, it is not greyed.** Her words were "before Send is enabled". A greyed button does not say what is missing (learnings, slice 013). So Send works as the check: tapped with a gap, every missing row opens with its own sentence, the top says "2 goals still need an answer. The first one is open for you.", and the screen scrolls to the first missing field and puts the cursor there. If she wants a truly greyed button, say so.
- Row sentences: "Type how far along it is, a whole number from 0 to 100." / "Pick On track or Needs help." / "Tell Sunil what help you need."
- Each open row shows a **"Last time" block**: the date, % and outlook, the last note and the reply under it with the writer's name and date (or "Not answered yet."). This answers "what did I say, and what did they say" at the moment of writing.
- Because every goal now gets a line, **a line with no note and "On track" has nothing to reply to**, so it does not wait in the manager's list. The manager sees under the person: "Also covered in this check-in: 2 goals, on track, no note. Nothing to reply to." The history still lists them ("No note."). ⚠ D8.
- v1 states S3 and S4 are replaced by this; the "needs at least one" rule is gone.

### Change 2. History for every reader, one component

One history, drawn once, shown to everyone who may read it. Each line shows the goal, outlook, % and the words, then each reply under it as **"name (role then) · date"**.

| Reader | Where | What they see |
|---|---|---|
| **Asha (employee)** | Goals page: each goal has **"Past check-ins (2)"**; the page has **"All my check-ins"**; the form shows "Last time" | Her own notes and every reply. Ravi's reply reads **"Ravi Sharma (your manager until 30 Nov) · 29 Nov 2026"**, Sunil's reads "Sunil Kumar (your manager since 1 Dec) · 3 Dec 2026". A dashed line marks "Your manager changed on 1 Dec 2026. Ravi Sharma until 30 Nov, Sunil Kumar from 1 Dec." |
| **Ravi (manager)** | Waiting card: **History** button on the person. **Team** page: "Check-in history" per person | Everything of that person, all goals, grouped by check-in, newest first. For his own reports, his own replies read "You" |
| **Sunil (new manager)** | Same doors | All of Asha's earlier notes and Ravi's replies, "Ravi Sharma (Asha's manager until 30 Nov)", Sunil's own as "You", the same dashed marker. A note written before he became her manager shows in his waiting list with the chip "Written before you were her manager" ⚠ D9 |
| **HR** | Check-ins page, "Open history" | The same screen, read-only, with the first line **"Your opening of this history is recorded. HR can read it but cannot reply or change anything."** |

"You" is used only for the person who wrote it (learnings, slice 013). The history shows a pending note as "Not answered yet. Sent 15 days ago." for the employee and manager, and as "Waiting for Sunil Kumar, 15 days." for HR. Never red.
A new nav item **Team** (manager) holds the person list; the real portal already has a Team View, so the engineer adds a "Check-in history" button to each row there instead of building a page (⚠ D6 route, now answered as "Team View row").

### Change 3. What HR sees after a check-in is submitted

New nav item **Check-ins** for HR. It is a list, not a dashboard.
- Top line: "This page shows names and dates only. You see someone's words only when you open their history, and that opening is recorded."
- One card per company: "December check-in. Everyone with at least one open goal: 214 people. Due 1 Dec 2026, Monthly."
- Four plain count buttons, one choice at a time: **Not checked in yet 46 · Notes waiting for a reply 37 · No manager on record 3 · Checked in 168**. No red, no percentage, no ranking.
- Below, the people for the chosen count, **longest-waiting first** (not alphabetical, not by score): name and one line, for example "Waiting 15 days for Sunil Kumar. 2 notes." and a button "Open history". Paged by the server; the footer says "Showing 5 of 46, longest-due first."
- HR **Home** gets one Needs-you row: "3 people have no manager on record. Their check-ins wait for HR until a manager is set." The bell says the same.
- HR cannot reply, edit or mark anything. All numbers on the page are Sample.
- **HR sees less than a full dump on purpose:** the list carries no note text, no % and no outlook. The words appear only inside a history that HR opens, and each opening is logged. ⚠ D10 asks whether even names of "not checked in" people should be visible; I recommend yes, because HR needs them to help.

### New ⚠ decisions

| # | Decision | Owner | Recommendation |
|---|---|---|---|
| ⚠ D8 | **A goal covered as "On track" with no note: does it need a manager reply?** Drawn as no (it would give a manager with 18 reports about 90 replies). The alternative is "note required on every goal", which her feedback offered | Surbhi | As drawn. If she says "note on every goal", the Covered rule changes to "note, % and outlook" and every line waits for a reply |
| ⚠ D9 | **Who answers a note written before the manager changed?** Drawn: the new manager, tagged. Otherwise the note is orphaned. Ravi stops seeing Asha entirely | Surbhi, security (Q4) | New manager answers; old manager keeps no access once someone is not their report |
| ⚠ D10 | **HR list shows names of people who have not checked in.** A chasing list can turn into pressure on people | Surbhi, security | Yes with names, no words, opening logged, no export in this slice |
| ⚠ D11 | **Send greyed until all goals are covered (her words) or tappable with errors (drawn)** | Surbhi | Tappable with errors, because it says what is missing |

### v2 acceptance criteria to add for the analyst

11. Send is refused unless every open goal has a whole-number % and an outlook, and a note where the outlook is "Needs help"; one row is saved per open goal; nothing is pre-filled.
12. "Last time" on each row comes from the latest row for that goal and shows its reply with writer and date.
13. Every history screen labels each reply with the writer's name and, for a reply by a former or later manager, their role at the time; a marker line shows the date the manager changed. The writer sees "You" only on their own lines.
14. A new manager can read the person's whole history, can reply to notes still unanswered, and an old manager can no longer read it.
15. A goal row with no note and "On track" is not counted as waiting for a reply anywhere (Home, list, badge, HR).
16. The HR Check-ins page lists names, dates and waiting days only, longest first, paged; opening a history writes an audit row and shows the line saying so; HR has no reply or edit control; counts carry no colour.

### Subtract pass, v2

Removed from my own v2 draft: an HR chart of completion by branch, a per-manager reply rate, an export button, a "remind" button on the HR list (a nudge from HR would be a refused pattern), and a search box on the HR list. Kept: one count row, one list, the same history component as the manager's.

## 1. Frame

Asha, a store assistant on a shared Android phone, wants to tell Ravi, her store manager, how her goals are going, in two minutes, and see that he answered. Ravi wants to see who is waiting for him and answer in one tap or one short line. Meena, in HR, sets how often once.
**In scope:** employee, line manager, HR Manager. **Left out on purpose:** CXO (the brief gives CXO nothing in this slice), the appraisal link (Surbhi, later slice), HR counts per branch.

**Rung on the cost ladder:** everything here is a new use of what exists (Home Needs-you card, bell, goal detail panel, gp-style modal, the Org settings company card, the Check-In row). One new screen only: the manager's "Waiting for your reply" list. It is the only way to reach the outcome, because the Needs-you card shows a count and cannot hold a reply box. No new menu item.

## 2. Evidence

- **Read in code, this session, on the shared checkout (branch `slice/alv-659-change-emi`), not run in a browser, no login, no tenant:** `growth-modals.html` 362-400 (today's check-in modal: Note required, "% Complete", "Likely to Succeed / Unlikely to Succeed"); `portal.js` 22484 (the check-in button on a goal row, icon only, own goals only), 26414-26455 (`gpOpenCheckin`, `gpSubmitCheckin`), 19682 (`gpOpenDetail`, the slide-in goal panel; I did not read what it holds today); 26580-26640 and `org-settings.html` 187-212 (the held-days card: one card per company, a company picker only when HR looks after more than one, "Only an HR Manager of this company can change these."). Design system tokens: `design_system.html`, light and dark.
- **Not checked:** the running portal at any width; whether the goal tree works on a 360 px phone; how the bell and Inbox count today (083 patterns say Inbox "Waiting on me" exists, I did not open it); how many Companies DTC has.
- **Benchmark:** I used the brief's and the scan's competitor table (read, 13 Dec 2026). I did not re-check it.
- **Measured:** in the prototype only, one pass in headless Chrome at 390 px, the form, the history and the manager list (looked at once, no overflow seen). Not measured: tap targets by script (no browser driver was available). Buttons are 44 px by CSS on the phone width and I have not proved it.

## 3. Findings the design answers

| ID | Impact | Kind | Size | Severity | What |
|---|---|---|---|---|---|
| CI1 | High | Fix | S | P1 | Percent and outlook are lost on save (ALV-662). The form shows "Last time: 40% done" under each goal, so it is untrue until ALV-662 is fixed. Build order: fix first |
| CI2 | High | New | M | P2 | History under a goal, newest first, reply under each note (screen 2) |
| CI3 | High | New | M | P2 | Manager's list and reply (screen 3) |
| CI4 | Medium | Improve | S | P3 | The check-in button on a goal row has no word. Drawn as a word button, "Check in". **Parity: differs from today's icon. Needs her yes (D3)** |
| CI6 | Medium | Improve | S | P3 | Two names for one idea. Now one pair everywhere: "On track" and "Needs help" (her decision) |
| CI7 | Keep | Keep | - | - | Note required, % and outlook optional. Kept, per goal line |
| CI8 | Keep | Keep | - | - | Server refuses non-owners and cancelled goals. Kept |

## 4. Flows and every state

**One word for one thing.** *Check-in* is what a person sends in one go. *Note* is one line on one goal. A manager's count is in notes ("5 notes are waiting for your reply"), because the reply is stored per note.

| # | State | Who | What the person sees | Prototype jump |
|---|---|---|---|---|
| S1 | Check-in due | Employee | Bell item and a Needs-you card with a "Check in" button | Employee: Home with check-in due |
| S2 | The form, happy path | Employee | One row per open goal, folded. Tap a row, write, optional % and outlook. Footer: "2 of 5 written" and "Send to Ravi Sharma" | The check-in form |
| S3 | Nothing written | Employee | Message at the top and focus moves to the first row: "Write on at least one goal before you send." | Send with nothing written |
| S4 | % or outlook with no note | Employee | Under that row: "Add a few words about this goal, or clear the % and the outlook." Row opens, focus goes to it | Fill % only, then Send |
| S5 | % not 0 to 100 | Employee | "Type a whole number from 0 to 100." | |
| S6 | Sent | Employee | "Sent to Ravi Sharma. He will see your notes in his list. His reply will show under each goal. Your next check-in is due 1 Jan 2027." Button "See my goals" | Fill one note, Send |
| S7 | No manager on record | Employee | Amber note at the top of the form: "We have no manager on record for you. HR will be told, and only you and HR can read this until one is set." Send button says "Send check-in". After sending: "We have no manager on record for you, so HR has been told." | No manager on record |
| S8 | No open goals | Employee | "You have no open goals to write on. Goals appear here once you or your manager create them. Nothing is due from you." Button "Go to Goals". No bell is sent for this person | No open goals |
| S9 | Already checked in this period | Employee | "You have checked in for December. Sent today, 2 notes. Your next check-in is due 1 Jan 2027. You can still add a note if something changes." Buttons "See my goals", "Add another note" | Already checked in |
| S10 | No signal | Employee | Where the Send button is, in the footer: "Not sent. There is no signal. What you wrote is still here and saved on this phone. Try again when you have signal." Button becomes "Try again". The words never leave the screen | Not sent, no signal |
| S11 | No answer from the office | Employee | "We did not get an answer from the office. Your check-in may have gone through. We check before sending again, so please do not send twice." Button "Check if it went through". Result: it did save, so S6; or "It did not go through. What you wrote is still here. Try again." (Network list: No answer, saved / not saved.) Learned from slice 070 | Network list |
| S12 | History, with replies | Employee | Goal panel, section "Check-ins", newest first, reply under each note with the name and date | History under a goal |
| S13 | Note not answered | Employee | Grey line with a clock: "Not answered yet. Sent 15 days ago to Ravi Sharma." Same wording on day 2 and day 20. No red, no "overdue", no "late" | |
| S14 | "Seen" reply | Employee | Under the note: "Ravi Sharma · 2 Nov 2026" and the single word "Seen" | |
| S15 | Manager waiting list | Manager | Grouped by person, oldest person first. Each person: name and "Waiting 15 days" chip. Each note: goal, KRA, date sent, outlook, "50% to 60% done", the words, and two buttons "Reply" and "Seen" on the right | Manager: waiting list |
| S16 | Reply box | Manager | Opens in place under the note. Label "Your reply to Asha". Line: "Asha reads this as you write it. Keep it about the work." Buttons "Cancel", "Review reply" | |
| S17 | Send confirm | Manager | In place, not a second pop-up: "Send this to Asha now? Asha sees it straight away. You cannot change it after it is sent." Shows the reply. Buttons "Go back and edit", "Send to Asha" | |
| S18 | "Seen" | Manager | One tap sends, no confirm (D2). A status line says "Sent to Asha: Seen." and the row leaves | |
| S19 | Reply after 7 days | Manager and employee | Manager: the chip simply says "Waiting 9 days", still neutral, and the same Reply and Seen work. Employee: sees the reply with its date and nothing about lateness. No penalty, no mark, no second reminder | Waiting list (Asha, Mohit) |
| S20 | Nothing waiting | Manager | "Nothing is waiting for your reply. When someone in your team sends a check-in, it appears here, oldest first." | Manager: nothing waiting |
| S21 | Company setting | HR | Card "Goal check-ins" with Weekly, Monthly, Quarterly, a live line "Next due 1 Jan 2027, 214 people" and a Save button that says what it does | HR: the company setting |
| S22 | Reply typed but empty | Manager | "Review reply" with an empty box: box marked invalid, focus goes to it, "Write a reply, or use Seen." | |
| S23 | A reply that is too long | Both | Box stops at 500 characters, counter "412 of 500" is always visible | |

**Not drawn, and why:** a reply failing to send (same pattern as S10 and S11, same words with "reply" for "check-in", and the typed reply is kept; the engineer reuses the S10 and S11 component); the employee seeing HR read their notes (there is no such screen, only the sentence on the form); the manager changing mid-period (the new manager's list simply contains the notes, old replies keep the old name).

## 5. Screen by screen, the real words

**Phone first, 360 to 390 px. Desktop uses the same pieces.** Field text 16 px, buttons 44 px, nothing wider than the screen, words beside every icon (the bell has a spoken name, "Notifications, 2 unread").

### 5.1 The door
- **Bell** (existing): "Your December check-in is due" with the line "Write on the goals that moved." Tapping it opens the form. Once only per due date (brief).
- **Home, Needs you** (existing strip): "Your December check-in is due. Write a few words on the goals that moved. It takes about 2 minutes." Button right: **Check in**. When not due: "Nothing needs you right now. Your next check-in is due 1 Jan 2027."
- **Home, "New replies from your manager"** (a small second card, not inside Needs you, because a reply is something to read, not work to do; see learnings, "read and done are different ideas"). Row: "Ravi Sharma replied on Stock count accuracy. 'Scanner arrives Wed. Seen.' · 1 Dec 2026", button "Open goal". A reply leaves the card once the goal panel has been opened.
- **Goals, on each of your own goals:** a word button "Check in" (CI4, D3). It opens the same form with that goal's row already open.

### 5.2 The form
- Title: "December check-in" (Weekly: "This week's check-in", Quarterly: "October to December check-in"). One title per period, taken from the company setting.
- Top note, with a lock icon: "Ravi Sharma and HR can read this. When HR opens your notes, it is recorded." (The brief says the employee is told on the form that HR reads are logged.)
- Line: "Write a few words on any goal that moved. Skip the rest. You need at least one."
- "What you write is saved on this phone as you type."
- **Each goal is a folded row**, 56 px tall: goal name, "KRA: Store operations", on the right "Add a note" and a chevron. When written, the right side shows a green "Written" chip with a tick (word plus colour). Eight goals fit on a phone screen and a half, not eight forms.
- **Open row:** "What moved? Anything blocking?" (note, 3 lines, 500 characters). "% done in total (optional)" with the placeholder "Now 40". "Outlook (optional)": two toggle buttons, **On track** and **Needs help**, pressed state is colour plus fill, and tapping the pressed one clears it. Hint: "Last time: 40% done. Type where you are now, not the change." (A running-total box next to a bar gets the running total typed in; learnings, slice 009.)
- **Outlook colours:** both options use the same neutral purple when chosen. "Needs help" is **not amber or red** and the word is "help", an offer, not a verdict. The brief's psychology table asks for this.
- Footer: left "2 of 5 written", right **Send to Ravi Sharma**. On desktop the footer also has a "Close" button. Closing never loses the words (saved on the device).
- Closing and reopening restores the draft. After a successful send the draft is cleared.

### 5.3 History under a goal (the goal panel, `gpOpenDetail`)
Goal name, "KRA: Store operations", progress bar and "40% done". Right-aligned button "Check in on this goal". Section **Check-ins**: a lock note "Only you, Ravi Sharma and HR can read these notes." Then each check-in, newest first: date, outlook chip, "40% done" chip, the words, and below it either the reply box (name and date, then the words or the single word "Seen") or the grey "Not answered yet. Sent 15 days ago to Ravi Sharma." If there is no manager: "No manager on record. HR can read this note."
**Changed from today:** the panel gets one new section. I did not read what the panel holds now; the engineer places the section after the existing evidence block.

### 5.4 The manager's list (new screen: "Waiting for your reply")
- **Door 1, Home, Needs you:** "5 notes are waiting for your reply. From 4 people. The oldest has waited 15 days." Button right: **Open**.
- **Door 2 (D4):** the same row inside Inbox "Waiting on me", so the badge counts it. **Not drawn**, see D4.
- Intro: "Oldest first. 'Seen' tells the person you read it, and they will see the word 'Seen' under their note. A reply shows to them as soon as you send it."
- A person card shows all of that person's waiting notes, because one person writes on several goals in one go. The card, not the note, is what is ordered by age.
- A note shows "50% to 60% done" so the manager sees what moved without opening anything.
- Reply and Seen sit right-aligned and compact (her rule). "Seen" is a real button with the spoken name "Mark as seen, for Asha".
- After a send the row leaves the list and a status line says "Sent to Asha." The count falls. There is no way to dismiss a note without replying (learnings, "no dismiss on work owed").
- **Rubber stamp guard (brief):** Seen is never counted as a "real" reply anywhere, and the employee sees only the word "Seen".

### 5.5 The company setting (HR, on the existing Org settings company card area)
Card "Goal check-ins". Line: "How often each person is asked to write on their goals. Their manager is asked to reply." Three big radio rows, 44 px: **Weekly** "every Monday"; **Monthly** "on the 1st of the month"; **Quarterly** "on 1 Jan, 1 Apr, 1 Jul and 1 Oct". Default Monthly. Under them: "**Next due 1 Jan 2027, 214 people**" (changes as the choice changes), then "Everyone with at least one open goal is asked. Changing this never marks anyone as late. It only changes when the next bell goes out." Button, right: **"Save: Weekly, 214 people"**, the effect in the button's words (learnings, slice 078).
Company picker only when HR looks after more than one company, as the held-days card does. A person who is not the HR Manager of that company reads the choice as text: "Only an HR Manager of this company can change this." (the held-days card's own sentence).

## 6. Decisions I made, the three biggest

1. **Folded rows, one form, not one modal per goal.** A person with 8 goals writes on 1 or 2. A folded row costs 56 px; an open form per goal costs 380. The count "2 of 5 written" is the progress, and the Send button never greys (it says what is wrong instead).
2. **The send confirm for a reply is in place, and "Seen" has none.** Her rule is a Send confirm after a reply is typed. I drew it inside the card (no second pop-up on a phone), showing the exact words. For "Seen" a confirm on every tap defeats one tap for a store manager with 18 reports. See D2.
3. **"Waiting" is shown in plain days, never in red, and nothing changes after 7 days except the manager's one bell.** An employee never sees that a manager was "late". This is the brief's psychology answer, drawn.

## 7. Privacy, who sees what

| Who | Sees | Does not see |
|---|---|---|
| Employee | Own notes, replies, the sentence about who reads | Anyone else's notes |
| Manager | Notes of direct reports (via `reports_to`, Q4 open), reply box | Skip-level notes, anyone's reason for absence |
| HR | Any history, with the read logged | n/a |
| CXO | Nothing in this slice | |

- No count of "replied or not" is shown to anyone other than the manager's own list. No ranking, no streak, no completion figure for a manager.
- "Seen" is visible to the employee as the word "Seen". It is never hidden to make it look like more.
- The notes are free text and may hold something sensitive (a health reason). The form does not ask for any. The reply box carries "Keep it about the work." Error and bell texts carry no note text (the bell says "Imran Khan sent a check-in", never the words).
- Counts for a team: a manager's own direct reports only, so no small-group suppression applies on screen. HR counts per branch are not in this slice, so none is drawn.

## 8. Three personas

| | What changes |
|---|---|
| **Employee** | Gets a door (bell and Needs-you), one short form, and an answer under each note. Nothing is taken away |
| **Manager** | One new list of notes waiting, oldest first, with reply and Seen. No new menu item. No ranking of them |
| **HR Manager** | One setting per company with the effect in the button. Reads a history on request, logged |
| CXO | No change |

**One-way rule check:** the manager's convenience ("Seen") does not degrade the employee: the employee sees honestly that it was only "Seen". The reply cannot be edited after it is sent, so the employee's copy is the manager's copy.

## 9. Accessibility (WCAG 2.2 AA) and performance

- Every input has a visible label. The folded row is a real `<button>` with `aria-expanded`. Outlook uses `aria-pressed`. Errors are in `role="alert"` regions and focus moves to the first problem.
- The form is a dialog with a spoken title, Escape closes it and returns focus to the button that opened it. The goal panel does the same. There is one overlay at a time: the manager's confirm is inside the card.
- Colour never alone: "Written" has a tick and a word, outlook has a word, "Waiting" has a clock and the days.
- Dark and light were both drawn from tokens. I did not measure contrast. The `--primary` on `--primary-lt` chip pairing should be measured in dark by the reviewer (learnings: the dark `--primary` is a light purple).
- Phone targets 44 px by CSS. Text under 12 px: none intended; I did not measure.
- **Performance (nfr-budget):** the manager's list is one joined, paged query for all reports (brief, DevOps OPS-5). The form draws without a round trip per goal: one call for the open goals with KRA names and last percent. I did not look up the `nfr-budget.md` numbers this run beyond the brief's citation of them, so the engineer should quote the 500 ms and 1.5 s targets from DevOps §1.
- **Skeleton within 300 ms** for the form and the list; the saved draft makes the form usable the moment it opens.
- **Hindi:** nobody has Hindi set today (ALV-462), so no Hindi switch is in the prototype. Strings are kept short and in the table in section 10 for native review. Layout must hold at +30% length: the rows wrap, the footer button is the only fixed-width item, and "Send to Ravi Sharma" would run long with a long name, so the label may wrap to two lines on a phone.

## 10. Hindi, machine-drafted, needs a native reader before any use

| English | Hindi (draft) |
|---|---|
| Check in | चेक-इन करें |
| Your December check-in is due | आपका दिसंबर का चेक-इन बाकी है |
| On track | सही राह पर |
| Needs help | मदद चाहिए |
| Seen | देखा |
| Waiting for your reply | आपके जवाब का इंतज़ार |
| Send to Ravi Sharma | रवि शर्मा को भेजें |
| Not answered yet | अभी जवाब नहीं आया |

## 11. Parity table: prototype against today's code

| Prototype draws | Code today | Same? |
|---|---|---|
| Check-in modal with one folded row per goal | Modal for one goal (`gp-checkin-modal`) | **New, needs her yes** (her decision 2 asks for it) |
| "On track / Needs help" | "Likely to Succeed / Unlikely to Succeed" | **Changed on her instruction** |
| Word button "Check in" on a goal row | Icon button, title "Log a check-in" | **Different, needs her yes (D3)** |
| History and reply in the goal panel | Panel has no check-in section (not read in full) | New |
| Manager list screen, Home and bell doors | None | New |
| Company card for check-in rhythm | Held-days card exists; this is a second card in the same place | New, same pattern |
| "Next due" as one calendar date per company | Brief flow says "recomputed from the last check-in" | **Conflict, see D1** |

## 12. Decisions ⚠

| # | Decision | Owner | Why it matters | My recommendation |
|---|---|---|---|---|
| ⚠ D1 | **Is "due" a calendar date for the company, or a date counted from each person's last check-in?** The brief says both: "already checked in this period" (calendar) and "next due date is recomputed from the last check-in" (per person). The setting line "Next due <date>, <n> people" is only one date if it is the calendar | Surbhi, with `hrms-business-analyst` | Changes the setting line, the bell and the "due" test | **Calendar periods.** Weekly Monday, Monthly the 1st, Quarterly 1 Jan, 1 Apr, 1 Jul, 1 Oct. A person who changed frequency mid-period is not made late: the period they are in just changes length. Easier to explain, one date on the setting |
| ⚠ D2 | **Does a one-tap "Seen" need the Send confirm?** Her rule says Send confirm after a reply. For Seen it costs a second tap on every note | Surbhi | The store manager with 18 reports | **No confirm on Seen**; the button says what it does and the status line confirms. The demo bar has a switch to try the other way |
| ⚠ D3 | **Change the goal row's icon button to a word button "Check in"?** Fixes CI4 and is a change to a live screen | Surbhi | Parity rule | Yes. A mid step: keep the icon and add the word on the phone only |
| ⚠ D4 | **Does the manager's "waiting" count join the Inbox badge?** Work owed that cannot be dismissed, so my rule says yes. I did not read how `inbox_api` counts, so not drawn | Surbhi, `hrms-business-analyst` | One number per thing owed | Yes, as one row "Check-in replies, 5 notes" in Waiting on me. The BA checks the count cannot go stale |
| ⚠ D5 | **The unit of "waiting" is a note (one goal line), not a person.** The reply is stored per note, so a manager with 2 notes from one person has 2 jobs. The brief's wording "4 check-ins waiting" mixes the two | Surbhi | Counts and wording on every screen | Notes in the count, grouped by person on the page. A one-tap "Seen for all of Asha's notes" would help, but I did not draw it (nobody asked). Say yes if you want it |
| ⚠ D6 | **Where does a manager read a person's earlier notes, and where does HR open one person's history?** Not one of the five screens she named. The goal panel is the natural place (it already holds the history), reached from the person's goals in Team View | `hrms-business-analyst`, security (reads logged) | HR read must be logged and the access path must be the permission-checked one | Reuse the goal panel. I did not draw the Team View route |
| ⚠ D7 | **Character limit on a note and a reply.** Prototype draws 500 | BA | Word on the counter | 500 for both. `[ASSUMPTION]` |

## 13. Checked

- **Heuristics:** visibility of status (every send has a result line); match with the real world (the person's own words, "Needs help"); user control (draft kept, close any time, no edit after send is stated before it happens); consistency (one word per idea, section 4); error prevention (the confirm for a reply, words kept on failure); recognition (last percent shown); minimal (folded rows).
- **Frontline bar:** from the bell: tap bell, tap item, open one row, write, tap Send. Five taps and one typed line. I did not time it with a person.
- **Refusals:** nothing about a person's emotion, no ranking, no streak, no AI, no hidden note. "Needs help" is never coloured as a warning.
- **Red team:** a person with 40 goals (folded rows scroll, the count shows progress); a manager with 400 reports (the list is paged by the server, 20 people at a time, "Show more" with the total; not drawn); a reply written in anger (the in-place confirm shows the words and says it cannot be changed; no stronger guard drawn, on purpose); the network drops mid-send (S10, S11); no manager (S7); employee leaves or manager changes (old replies keep the writer's name).
- **Plain-language test:** every sentence above is the sentence on screen. Sentences I am least sure of: "Seen tells the person you read it" and "Check if it went through".

## 14. Usability test plan (High impact: the manager's reply)

Five people: three DTC store managers, two employees. Tasks: (1) as the manager, answer the oldest note in under 30 seconds with Seen; (2) answer another with a line, including the confirm; (3) as the employee, find where the reply is. **Success:** 4 of 5 finish each task without help. **Changes the design:** two managers who say they would never type on a phone (then Seen only, no reply box on a phone); an employee who reads "Seen" as a brush-off (then reword it); a manager who does not see the confirm as protection (then remove it). This is also her Kano check (brief, decision 5).

## 15. What the business analyst must turn into acceptance criteria

1. The form lists exactly the person's open goals with KRA name; cancelled and completed goals are absent; at least one note is required; a row with % or outlook and no note is refused with the row-level sentence; % is a whole number 0 to 100.
2. Sending saves one row per written goal and none for the others; the percent and outlook are kept (ALV-662); the draft survives a closed form and a lost connection; a timeout is checked before any second save.
3. The bell and Needs-you card appear once per due date for a person with an open goal who has not checked in this period (D1), and never for a person with no open goal.
4. History shows newest first with reply name and date; a plain Employee cannot read anyone else's check-in by any route (ALV-663, a test that fails first).
5. Reply shows to the employee at once after the in-place confirm; one reply per note; no edit; "Seen" shown as the word "Seen"; the reply writer's name stays when the manager changes.
6. The manager's list shows only direct reports' unanswered notes, oldest person first; a replied note leaves it and the count falls; nothing can dismiss a note.
7. The 7-day bell goes to the manager once; HR gets the "no manager" notice; the employee sees no lateness anywhere.
8. The setting is per Company, default Monthly, writable only by the HR Manager of that company, and shows "Next due <date>, <n> people" using the same function that decides who is due (so the line cannot disagree with the bell).
9. Failure words and the kept-words behaviour as in S10 and S11, for both the check-in and the reply.
10. No note text appears in any bell, error or log line.

## 16. Not in this slice (for you to decide later)

CXO figure and HR counts per branch; the appraisal list (Surbhi: later); a 1:1 agenda; threads; editing a sent note; a "Seen for all" button (D5); a Hindi switch (nobody has Hindi set); email reminders; a manager's private notes.

## 17. Subtract pass

**Removed from my own draft:** a separate "Check-ins" menu page; a mood or confidence slider; a "reasons" choice list for Needs help; a person-level "Seen for all" button (kept as D5); a language switch and a Hindi layout in the prototype; a second confirm for Seen (kept only as a demo switch); an HR "who is late" screen; the manager's team-completion figure. **Kept:** one new screen, because the Needs-you card cannot hold a reply box.

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| D1 | Calendar period or per-person date for "due" | Surbhi, BA | Setting line, bell, due test |
| D2 | Confirm on "Seen" | Surbhi | One screen state |
| D3 | Word button on the goal row | Surbhi | Parity |
| D4 | Inbox badge counts the waiting notes | Surbhi, BA | Badge code |
| D5 | Unit of "waiting", and "Seen for all" | Surbhi | Counts and buttons |
| D6 | Route for a manager's and HR's reading of history | BA, security | Permission design |
| D7 | 500 characters | BA | Counter |
| Q4 (brief) | Which "manager" may reply | Security, BA | Permission rule |

## Assumptions

- `[ASSUMPTION]` Period names: Monthly uses the month name; Weekly "This week's"; Quarterly "October to December" (drawn for December only).
- `[ASSUMPTION]` Folded rows are right for 8 goals on a phone. Test with the five people in section 14.
- `[ASSUMPTION]` "214 people" is Sample; the real figure is everyone with an open goal in that Company.
- `[ASSUMPTION]` One-tap Seen is acceptable to counsel as a reply (brief assumption, not checked with counsel).

## Handoff note

For the analyst: this design leans on four things I could not verify, so check them before writing criteria. (1) How `get_inbox` and the bell count, for D4. (2) What the goal panel shows today, so the "Check-ins" section does not duplicate an existing evidence block. (3) That the percent and outlook really save (ALV-662), because the form promises "Last time: 40%". (4) The D1 conflict in the brief; it changes the setting line and the due rule, and I drew calendar periods. I disagree with the brief on one small point: it counts "check-ins" waiting for the manager, but the reply is stored per note, so the screen counts notes (D5). The prototype's data is all invented and tagged Sample, and nothing is real tenant data, so the file sits in the slice folder; if you would rather keep prototypes out of the repo, move it to `/Users/mac/hrlocal-data/prototypes/176-goal-check-ins/`.

## Her decision at the design gate (13 Dec 2026)

"go with v2, yes to all recommendations". Prototype v2 is agreed: https://claude.ai/artifact/AqPy1VWqH2WSDQWNvipA71 (file prototype-v2/index.html).
Every recommendation is accepted:
- **D1:** due dates are calendar periods: Weekly on Monday, Monthly on the 1st, Quarterly on 1 Jan, 1 Apr, 1 Jul and 1 Oct.
- **D2:** "Seen" needs no confirm.
- **D3:** the goal row button becomes the word "Check in".
- **D4:** the manager's waiting count joins the Inbox "Waiting on me" badge.
- **D5:** waiting is counted in notes, and there is no "Seen for all".
- **D6:** history is read on the existing goal panel or person view, and HR reads are logged.
- **D7:** notes and replies are limited to 500 characters.
- **Note on an On-track goal:** optional. It is required only for "Needs help".
- **D8:** an On-track goal with no note needs no reply.
- **D9:** the new manager answers notes written before the change, and the old manager loses access.
- **D10:** HR's list shows names, with no note text and no export, and opening a history is logged.
- **D11:** Send stays tappable and then shows what is missing.
- **Draft on the phone (DevOps OPS):** decided by security, using the guards (user id in the key, cleared on send and discard, 7-day expiry) or dropping the draft.
