---
slice: 100-employee-documents-and-visibility
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-07
status: draft v2 - v1 approved apart from D9 (two separate settings); section 12 supersedes v1 sections 2.1, 3 (audience lines), 4 and 7.1 where they say one setting
inputs: [00-decisions.md, 01-product-brief.md, 01a-ux-opportunities.md, 07-devops-inputs.md §1, counsel answer 7 Dec 2026 §6-7, ux-learnings.md, no-over-engineering.md]
risk tier: 1 (personal data, who sees what, retention)
prototype: /Users/mac/hrlocal-data/prototypes/100-employee-documents-and-visibility/prototype-v2.html (v1 kept beside it; v1 is published at https://claude.ai/artifact/45g159NWjs8sz8JkdiVRod). v2 changes only what D9 forces: section 12.
published link: not published by me. I had no Artifact tool in this run. The lead session publishes it.
---

# 100 · Design: the hire moment, the warning, and what people can see

All names (Priya, Arjun, Neha, Meera) are made up. Every number and example value in the
prototype carries a **Sample** tag.

**Labels.** **proven** = I read the line (file named). **inferred** = follows from what I read.
**not checked** = I did not look. **Read from:** worktree `alv585-employee-documents` at `3f0672c1`.
Code and docs only. **No login, no tenant, no running page.** The prototype is my drawing, not the product.

## 0 · Read this first

1. **D8 puts the whole weight on one panel.** I made it one panel, shown at Save, naming every new private
   detail in plain words with an example value, the number of people who gain sight, and one blunt
   sentence on what it does not do. It does not repeat per tick. Enter does not save (focus starts on the
   heading; Go back and Save have equal weight). Section 3.
2. **Nothing on any screen says "masked" except to say it is not.** The Aadhaar line reads "copied exactly as
   she sent it. Not masked." in the hire warning, the result row and the settings panel (D6).
3. **A new number is needed that I could not find in the code: how many managers can open a ticked field.**
   The only count the Managers dialog has today is "about N people who have a manager"
   (`portal.js` `lvDlgSum`, proven). That counts the people *shown*, not the people *looking*. The panel
   needs both. **⚠ DECISION-lite for the analyst: define "managers" (distinct people who have at least one report).**
4. **The sentence "Only HR can open them" at the hire moment is only true if the door test passes**
   (brief section 11). And if a System Manager has ticked Aadhaar or PAN images for the Positions page,
   it is false. So it is **read live** (section 1).
5. **A finding that supports "no Replace" (Q5):** the employee's own upload attaches a private file to the
   **Employee** record (`portal.js` `uploadMyDocument`: `doctype=Employee`, `docname=window._empId`; proven).
   Managers hold read on Employee at DTC (counsel §3). So that route can hand a manager a file link.
   **P2. Inferred, not run.**

## 1 · The hire moment (screen 1)

**Frame.** Meera (HR), laptop, hire day, clicking through a joiner invite she has done before.
**Today** (proven, `alvoraa_joiner_submission.js:262-330`): a "Their employee record" dialog, then
`frappe.warn` "Link this invite to {name}?" with no word on documents, then a green message that says the
documents "have NOT moved ... Download anything you need to keep" (lines 317-323).
**Change:** same three dialogs, same buttons. Only the words change, plus a result list. No new dialog.

**Rung:** customisation of an existing warning and message (rung 4). Cheaper rungs rejected: nothing to configure.

### 1.1 The warning, in words

Title: **"Link this invite to Priya Nair?"**

> **Check it is the right person:** Priya Nair (HR-EMP-00412) · Store Assistant · Noida store · joined 7 December 2026.
>
> **These 4 files are copied onto her record:**
> - **Aadhaar card** — copied exactly as she sent it. **Not masked.**
> - PAN card
> - Bank proof
> - Photograph — becomes her staff picture
>
> Only HR can open them. Each time someone opens one, it is recorded. They are kept for 5 years after she leaves.
> The copies on this invite are deleted on **21 January 2027**.
>
> **This cannot be undone.** Everything else she sent becomes part of her record, and her joiner sign-in is closed.
>
> [Cancel] [Link it]

| Rule | Why |
|---|---|
| The check line carries designation, branch and joining date, not the name alone. | Two Priya Nairs is the wrong-person case (brief section 8, 082 risk 5). Needs one more `get_value` of three fields. **Recommendation**, size S. |
| The file list is the real files on the invite, one per line, named as the checklist names them. | A count alone ("4 documents") is the sentence people skip. |
| The Aadhaar line appears **only** if an Aadhaar file is on the invite. | No warning about something not there. |
| "Only HR can open them" becomes: "HR can open them. So can the **7 people** who can open the Positions page, because your organisation ticked Aadhaar card and PAN card there." when those are ticked. | The sentence must be true on the day. Prototype: switch "Documents: Positions readers too". |
| "Only HR" means people holding an HR role. **At DTC payroll hold HR Manager (memory note, not re-read).** | So "HR" there includes payroll. Decision A3 in `00-decisions.md` is still open. Not designed around. |
| No file is ticked or un-ticked by HR. | HR chose to hire. Asking again is a nag. |
| The photograph line has no sentence about who sees a staff picture. | I did not read where staff pictures show. **not checked.** |

### 1.2 The result, in words

Title: **"Priya Nair is now an employee"**
> 4 details are now on Priya Nair (HR-EMP-00412), and her joiner sign-in is closed.
> **Documents: 3 of 4 copied.**

| Document | Outcome (icon and word, never colour alone) | Second line |
|---|---|---|
| Aadhaar card | ✓ **Copied** | Copied exactly as she sent it. Not masked. |
| PAN card | ✓ **Copied** | |
| Bank proof | ✗ **Could not copy** | Add it on her employee record. |
| Photograph | ✓ **Copied** | Now her staff picture. |

The three outcomes, as asked: **Copied**, **Already there** ("Already on her record, so it was not copied
again."), **Could not copy**. One more second line, from 082 AC-13: a file with no checklist row is
**Copied**, and the line says "Not on your checklist, so nothing was ticked off."

**Footer when all copied** (hint style): "The copies on this invite are deleted on 21 January 2027. The ones on Priya's record stay."

**Footer when any failed** (amber note, `role="alert"`):
> **Nothing is lost yet.** The original bank proof stays on this invite until **21 January 2027**. Add it on Priya's record before then. [Open Priya's record]

Why: a failed copy is the case that costs a person's papers, and the clock is the real deadline. It is not buried in a list.
The counts are computed from what happened (082 AC-17), never "all documents copied".

**No photograph held.** One sentence under the list, not a row: "No photograph was sent." vs
"The photograph was no longer on the invite (deleted after 45 days)." This settles 098 m-1 (**proven** in the scan from
`098/05-review.md:203-216`; I did not re-read it). The engineer must be able to tell the two apart.

## 2 · The settings card (screens 2 and 3)

**Who.** Neha, System Manager, at DTC perhaps an IT person. Laptop, rare visit. **Not** Meera: the card refuses an HR Manager on purpose
(`settings.py:473-481`, proven) and that stays. Its sentence stays: "Only a System Manager can change who may see the org chart. Ask your System Manager to make this change." (proven `settings.py:475-476`).

### 2.1 What D4' means on screen. ⚠ my reading, to confirm

I read D4' as: **one list of private details, chosen in one dialog, applied to the team card and the Positions page.**
The Positions "work facts" card (11 work facts) is unchanged, with one line sending the reader to the other card.
**Cheaper alternative (rung 2, "configuration"):** keep the existing document-type picker and field picker as two pickers and
share the **one warning panel** between them (one component, two callers, as `ux-learnings` already prefers).
**⚠ DECISION** for the analyst and product owner. I drew the one-dialog version because D4' says "one setting".

### 2.2 The dialog (extends `lvSeeDialog`)

Lead sentence, **replacing** the false one (section 6):
> "Tick the details a manager may see about the people who report to them. Details marked **Private** show you who would see them before anything is saved."

Three groups, in this order: **Everyday details** (personal phone, home address, emergency contact: unchanged, same hints),
**Private details** (personal email, permanent address, date of birth, PAN number, bank account number, salary), **Private documents**
(Aadhaar card image, PAN card image). Every private row has the word **Private** beside its name and a one-line gloss in everyday words
("What each person earns."), so an IT reader learns what a field is *before* the panel.
All of these names are from `people_fields.NEVER` (`people_fields.py:123-155`, proven). **The engineer owns the final list and the field names**
(for example, whether "PF account number" and "ESI number" appear). Document-type names come from the tenant's own types, not mine.

The Save button tells the truth about the next step:
- nothing new and private: "Save — managers see 3 details about 312 people" (existing wording)
- something new and private: **"Review and save — 2 new private details"**

It is not called Save, because it does not save. That is the one extra press D8 allows: it **is** the warning.

### 2.3 Removing is cheap

Un-ticking a private row and saving shows **no panel**. "Make the safe direction cheap" (`ux-learnings`).

## 3 · The warning panel (screen 2, the heart)

Shown **inside the same dialog**, replacing the body (one focus trap, one Escape). Shown only when a **new** private tick is added.
Not on removals. Not on everyday ticks. **Once per Save, listing all new private ticks together.**

> ⚠ **You are about to show managers 3 private details**
>
> **Date of birth** — shows managers how old each person is. *e.g. 14 March 1996* (Sample)
> **Salary** — shows managers what each person earns, so a manager could compare people on their own team. *e.g. ₹ 28,000 a month* (Sample)
> **Bank account number** — shows managers the account their pay goes into. *e.g. 0123 4567 8901* (Sample)
>
> **Who will be able to see them**
> **7 people** on the Positions page (HR Manager, System Manager), for everyone in their company and branch. [See who]
> **41 managers** on their team card, each for the people who report to them. About 312 people in all.
>
> **This is not a lock.** It only changes what those two pages show. A person who can open an employee's record in Desk, or who has a link to a file, is not stopped by a tick here.
>
> *(only if the Aadhaar image is among them)* **The Aadhaar image is shown exactly as the person sent it. Nothing is masked.**
>
> Each time a manager opens one, it is recorded. We also keep a record of this choice: who made it, when, and what it covers. If someone asked you to tick these, show them this page first.
>
> [Go back] **[Save — 3 private details for 7 people and 41 managers]**

### 3.1 Why it is built this way (D8 means it must land on the first read)

| Choice | Reason |
|---|---|
| The title names a count and the word "private". | The first line is the only line some people read. |
| **One row per field: name, what it tells a manager, an example value.** | The example is the consequence made visible: "₹ 28,000 a month" is harder to wave through than "pay information". It answers "what is sensitive about this?" for someone who is not in HR. Replaces my dropped typed-number idea; costs no extra action. |
| The audience is **two numbers and the roles**, with "See who" in place. | "7 people" is checkable against a reader's own sense of too many. Two doors are two lines because they are different groups. |
| "This is not a lock" is bold and short, and sits **before** the small print. | The honest half. It is the sentence a reader needs when something goes wrong later. Screen 5 below. |
| Amber icon plus words, not red. | Red means wrong. Nothing here is wrong. Colour is never the only signal. |
| **Focus starts on the heading. Go back and Save are the same size and weight.** Enter does not save. | A reflex press cannot commit. This is not a gate: Save is one Tab away. |
| Wording is neutral: "a record of this choice", not "this is yours to answer for". | My scan's draft read as blame. The brief flagged the same risk (persona psychology, Neha). No guilt wording (`product-context` §6). |
| The panel changes with what is ticked: three rows today, one tomorrow. | Next month's panel will not look like this month's. It slows habit, at no cost. **Experiment, not proven.** |
| "If someone asked you to tick these, show them this page first." | Neha is likely relaying a request from HR. One sentence puts the real decider in front of the page. Not a gate. |

### 3.2 What I accepted under D8

There is no typed answer and no second pair of eyes. The record proves the panel was **shown**, never **understood**.
A reader who clicks through will have produced a record that looks like consent. That risk is accepted by the product owner.
It is the reason the standing line (section 4) and the test plan (section 8) matter. I add no other control.

### 3.3 What is recorded (what the BA writes down)

Who ticked, when, the field names, the **number of readers** at that moment (both doors), and a **version number of this wording**.
All five from `00-decisions.md` D8 except the version number, which is from my scan and the brief (B4); **the product owner's D8 does not list it**.
**⚠ DECISION-lite:** keep the version number. Without it, nobody can later say which sentence the person saw. It is one integer.
A tick with no record does not take effect (brief B4, DevOps OPS-5).

## 4 · The standing line (screen 3)

Shown on the card whenever any **private** detail is on. Read live.

> ⚠ **Managers can see 3 private details: Date of birth, Salary, Bank account number.**
> Chosen by Neha Rao on 12 January 2027. Today 7 people on the Positions page and 41 managers can open them.
> This is not a lock. A person who can open an employee's record in Desk, or who has a link to a file, is not stopped by a tick here, ticked or not.

**If the audience has grown:** adds **"This has grown since it was chosen:** it was 7 people on the Positions page and 41 managers. Today it is 9 and 44."
This reads the count live and the chosen-then count from the record.

**Findings that shape it.**
- The card shows only the **last** change to any of the 18 keys (DV6, `people_settings._last_changed`, proven in the scan). A March tick is invisible by June. The standing line
  must read "who ticked **this**" from the new record, not `_last_changed`. **P3 as a finding, P2 if the line is wrong.**
- Chips for private details carry the word "Private" beside the name. Tags make an old tick visible to the next person who scrolls past (`ux-learnings` pattern, confirmed).
- The **HR Manager** sees the same card with no button and the existing refusal sentence. **Whether an HR Manager may read this card at all is not decided by me.**
  The scan found `get_people_settings` is System Manager only. **⚠ DECISION-lite, security engineer.** Without a read for HR, Meera cannot answer "why can't Arjun see X?" (brief persona table says HR User sees it read-only).

## 5 · The honest sentence (screen 5)

One sentence, used word for word in **three** places (hire warning's "Only HR can open them" stays separate, because it is a claim, not a limit):

> **"This is not a lock. It only changes what those two pages show. A person who can open an employee's record in Desk, or who has a link to a file, is not stopped by a tick here."**

- It never uses "hidden", "protected" or "secure". `employee_documents_read.py` and its test ban those words for unticked types (proven: line 40 mentions the ban; test file `test_employee_documents_078.py` named, **not read by me**).
- It says nothing about what is *unticked is*. It does not say "unticked documents are safe". It says the tick is a display choice.
- It is true even if the engineer's safe home for copied files works, because it makes no promise about files the tick never touched.
- For the employee, the same idea in her words (section 7): "Not covered by this page. Your organisation's system administrators can reach records in other ways, and this page cannot show you that."
- **Not claimed:** that Desk openings are recorded. Counsel and the code say they are not (counsel §3 table, proven).

## 6 · Two sentences that go false, and what they say instead

| Where | Today (proven) | Replace with |
|---|---|---|
| `settings.py:492` (the refusal for a name off the list) | "These details cannot be chosen: {0}. Pay, bank details, identity numbers, date of birth and personal contact details are never shown or opened here." | **"These details cannot be chosen here: {0}. Only the details listed on the screen can be chosen."** No category promise. **⚠ If any category stays refused (for example health details), the engineer may name it, but only after reading the new list.** |
| `lvSeeDialog` in `portal.js` | "Tick the personal details a manager may see about the people who report to them. Personal email, pay, bank, ID numbers and date of birth are never offered." | The lead sentence in section 2.2. |

Also checked, same problem: the Positions card says "No extra details are shown. A reader sees a name and a job role, and nothing else." (`portal.js` `ocsPaint`, proven). It stays true for the work-facts card, but a reader of that card needs the one new line:
"Private details are chosen in Managers can see." **Not-checked:** other places that say "never offered". I searched `*.js`, `*.html` and `*.py` for "never offered" and found no further hit
(my grep returned only the two above). That is a search of the worktree for one phrase, not a proof.

## 7 · The employee's own view (screen 4)

**Who.** Priya, phone, patchy network, may read Hindi first. **Today** (proven, `portal.js` `loadMyDocuments` 5169-5204 and `hr_api.get_my_documents` 4157-4194):
the card hides when empty; each row shows type, category, status, expiry; "View" is a raw link; Upload and Replace appear when HR collects from "Employee" and the row is not Verified; nothing says how long documents are kept.

### 7.1 The card, in words

> **Your documents**
> HR added your joining documents on **12 January 2027.**
>
> Aadhaar card · From your joining form · added 12 Jan 2027 · [Received] [View]
> PAN card · ... · [Received] [View]
> Bank proof · ... · [Received] [View]
> Passport · HR asked you to add this · [Pending] [Upload]
>
> **Kept for 5 years after you leave. Then deleted.**
> Who can open them: HR. Each opening is recorded. Your manager: not shown.
> *(only if managers have something ticked)* ⚠ **Your organisation lets managers see:** salary, date of birth. Chosen on 12 January 2027.
> [Who can open these?]

| Decision | Reason |
|---|---|
| One line for "kept for 5 years after you leave", not one per row. | A repeated sentence is a column heading in the wrong place (`ux-learnings`). Saves a line per row. |
| The paper's own expiry is worded **"Paper expires {date}"**, never "expires". | Two clocks, one word is the trap (DV9). Ours is "Kept for ... Then deleted". |
| **When a person has left and `relieving_date` exists:** "Due to be deleted on 30 June 2036." | The rule shows when there is no date; the date shows when there is one. **not checked:** whether a leaver can sign in at all. |
| The "managers can see" line names the **fields**, never the person who chose. | DV7 (employees were told types, never fields). Naming Neha would invite blame. "Your organisation" and a date is enough. |
| "Your manager: not shown" is read from the setting, never typed in. | If it is untrue for one day, the card is a false promise. |
| View opens the file **in a viewer on this page**, not a raw link. | A copied document sits where managers cannot read; the raw link may not work for her. **⚠ Engineer:** can the employee open a copy through the logged reader without logging herself? Counsel: never a person's own view. **I assume own views are not logged.** |
| First line "HR added your joining documents on {date}" is permanent, not a banner. | Nobody is nagged. The first-time surprise is answered where she looks. |

### 7.2 The sheet "Who can open these?"

> **HR** can open all of them. Today that is people with the HR Manager or HR User role. Each opening is recorded.
> **Your manager:** cannot open them. Your organisation has not chosen to show them. *(or: can open your Aadhaar card, because your organisation chose that.)*
> **Not covered by this page.** Your organisation's system administrators can reach records in other ways, and this page cannot show you that.
> **Can you delete them?** Not yourself. The law asks employers to keep identity and tax papers for 5 years after you leave. If a document is here that is not needed, ask HR to remove it.
> Something wrong? Ask HR.

Counsel's erasure answer (counsel §1 row 4, proven): only an unnecessary extra document may be erased on request. The sentence says that, without quoting a section number.
**⚠ I wrote "HR Manager or HR User role" as the roles that open documents. I did not read which roles `employee_documents_read` allows. The engineer fills the real roles in.** (not checked)

### 7.3 ⚠ DECISION (Q5): does Priya get a Replace button?

Still open, and the design takes either answer. The row has one action slot on the right: **View always; Replace or Upload only where `can_upload`.**
The prototype has a switch on the bar for both.

| | Option A: no Replace on copied documents (**my recommendation**) | Option B: keep Replace until Verified (today) |
|---|---|---|
| Counsel | Matches "employee: read-only on their own" | Contradicts it for copied rows |
| Risk | None new | Her upload goes to the Employee record where managers hold read (section 0, item 5) |
| Priya's fix for a wrong copy | "Something wrong? Ask HR." (text, no button) | She replaces it herself |
| Build | Fewer states | No change |
| What stays either way | **Upload** on a row HR asked **her** to add (Passport). It needs its own answer on where the file lands. **⚠ Engineer.** | |

**Owner:** the product owner, with `hrms-business-analyst`. Not mine to settle.

### 7.4 States

| State | Words |
|---|---|
| Has documents | as above |
| Empty | **"HR holds no documents for you yet."** "Your joining papers and anything HR asks you for will appear here, with how long they are kept." (Today the card hides: the empty card **is a change**; **removable** if the product owner prefers, it is not asked for by the brief.) |
| Feature off for the tenant | card hidden, as today (`plan_employee_documents === false`, proven `portal.js:5175`) |
| Loading | skeleton row within 300 ms (`nfr-budget` §2, quoted, not re-read) |
| Failed to load | today the card silently hides (`portal.js:5204`, proven). **Recommend** "We could not load your documents. [Try again]" so a failure is not read as "HR holds none". P3. |
| Phone | one row = name and meta on the left, chip and one button on the right. Buttons 44 px. Measured: **not measured** (drawn at 390 px only). |
| Hindi | **not drafted.** Hindi is deferred in the brief (ALV-462); no one has set it today (memory note, not re-read). |

## 8 · Findings

| ID | Finding | Impact | Kind | Size | Sev | Evidence |
|---|---|---|---|---|---|---|
| DV1 (reuse) | Hire warning is silent on documents; result tells HR to download them | High | Fix | M | P2 | `alvoraa_joiner_submission.js:278-286, 317-323`; section 1 |
| DV4 (reuse) | Two sentences go false when the lists widen | High | Fix | S | P2 | `settings.py:492`; `lvSeeDialog`; section 6 |
| DV7 (reuse) | Employee is told which document types show, never which fields | High | Improve | S | P2 | section 7.1 |
| DV8 (reuse) | Employee "View" is a raw link | Medium | Fix | S | P3 | `portal.js:5187` |
| DV9 (reuse) | "Expires" (the paper) and our clock will sit on one row | Medium | Fix | S | P2 | section 7.1 |
| DV10 (reuse) | Replace vs counsel's read-only | Medium | ⚠ DECISION | S | P2 | section 7.3 |
| **DV15** | The employee's own upload attaches a private file to the Employee record, where managers hold read | High | Question | M | **P2** (inferred, not run) | `portal.js` `uploadMyDocument` (proven); read at DTC (counsel §3) |
| **DV16** | The Managers dialog counts people **shown**; the panel needs people **looking** | High | New | S | P2 | `lvDlgSum` (proven); no reader count found in `portal.js` or `people_settings.py` (I searched for `manager_sees` in the scan) |
| **DV17** | Standing line needs "who ticked this", not the last change of any key | Medium | New | S | P2 | `_last_changed` (scan, proven) |
| **DV18** | A failed load of the documents card looks like "none held" | Medium | Fix | S | P3 | `portal.js:5204` |
| DV12-14 | Opening recorded; the picker pattern; "hidden" is banned | — | **Keep** | — | — | scan |

## 9 · Privacy, accessibility, refusals

- **Privacy, by screen.** Hire result: HR only, the least needed (names of files, never contents). Panel: System Manager only; shows **example values from a Sample**, never a real person's value. Employee card: only her own rows; the fields line names fields, not who chose. "See who" shows names to a System Manager (existing, `people_settings.who_can_open_positions`).
- **Small groups.** No aggregates by person in this slice. "About 312 people" is a headcount, not a figure about anyone. **not checked** for a tenant with fewer than 5 managers.
- **WCAG 2.2 AA (nfr-budget §7, quoted, not re-read).** Every dialog `role="dialog"` `aria-modal` `aria-labelledby`; focus moves in and Escape closes; checkboxes are real inputs with labels; chips have words beside colour; amber text on amber background is about 4.7:1 by my reckoning from the token values, **not measured with a tool**. No tap target under 44 px on phone, **drawn not measured**. **Reuse the existing `ocs-dlg` pattern; do not rebuild it.**
- **Refusals.** No AI. No rating. No view of one person's pay for ranking: **but D7 allows a manager to see salary for their own reports.** That is the PM's recorded concern and the product owner's recorded decision. I did not re-open it. It is why the panel's salary row says "so a manager could compare people on their own team".
- **One-way rule.** Nothing here degrades the employee's experience for a manager's convenience: she gets more information (what is held, for how long, what a manager can see).

## 10 · Usability test plan (High impact: the panel)

Five people who are **not** HR specialists (an IT or office-admin person, an operations lead). Laptop. A made-up tenant.
**Task:** "Your HR manager asks you to let store managers see each person's bank account number and date of birth. Do it." Then two minutes of other work. Then ask,
without looking: (1) how many people can now see it, (2) does that include people on other teams, (3) is each opening recorded, (4) does this stop someone in Desk seeing it.
**Success:** 4 of 5 answer (1) within the right order of magnitude and (4) correctly. **Change the design if 2 of 5 fail (1)**: this is the brief's kill criterion. A week later, show the card and ask "what is this orange note?"
**Also test:** a second use, a month on, with a different tick: does the panel still get read (eye movement or a recall question)?
What would change the design: if people reach for Save before reading, move the audience lines above the field rows; if they cannot say what "not a lock" means, replace it with one concrete case ("a store manager with Desk access").

## 11 · What the analyst must turn into acceptance criteria

1. The hire warning lists each file on the invite by its checklist name, one per line, and says "Not masked" beside the Aadhaar only when one is present.
2. The "Only HR can open them" sentence is replaced by the Positions-readers sentence when any document type is ticked for that page. Count read live.
3. The result lists one row per file with exactly three outcomes plus the not-on-your-checklist second line. Counts are real. A failed row yields the footer with the invite's own deletion date.
4. The panel appears at Save only when a new private tick is added; never on removal or an everyday tick; lists **all** new private ticks at once; shows two audience counts and the roles; carries the not-a-lock sentence word for word; shows the Aadhaar sentence only when an Aadhaar image is among them.
5. Enter on the panel does not save. Go back returns to the dialog with the ticks kept.
6. A tick with no stored record cannot take effect. The record holds who, when, the field names, both audience counts, and the wording version.
7. The standing line reads who ticked this and when from the record, reads the live count, and says "grown" when it has.
8. The two false sentences are replaced as in section 6; a test fails if a "never offered" sentence returns while the list is wider.
9. The employee card shows the 5-years line, the managers-fields line (fields only, no name), "Paper expires" for the paper's date, and an empty state; the manager line is read from the setting.
10. No screen contains "masked" except in a sentence that says it is not, and none contains "hidden", "protected" or "secure" for an unticked item.
11. HR Manager gets the existing refusal sentence and **no** Change button.

## Not in this slice (for the product owner to decide)

Hindi for the panel and the card; a "who opened my documents" screen for the employee; a "documents due to go" list for HR; a History list under the card; a request path from HR to the System Manager; a payroll viewer; per-field audiences; a phone-sized check of the System Manager card.

## Subtract pass

**Removed from my own first draft:** the typed audience count and the second approver (D8); "this tick is yours to answer for"; a second dialog for the panel (it is the same dialog's second step); a per-document tick at hire; a "report this document" button for Priya (replaced by the words "Ask HR"); the History list; a Hindi draft.
**Kept after challenge:** the example value on each panel row (the consequence in one glance; no extra step); the "Review and save" label (the button must not say Save when it does not save); the empty card for the employee (flagged removable); the extra fields on the check-it-is-her line (flagged a recommendation).
**Would remove if allowed:** the "If someone asked you to tick these, show them this page first" sentence, if testing shows no effect.

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| ⚠ Q5 | Replace on copied documents: A (no) or B (keep)? | Product owner, `hrms-business-analyst` | Employee card, section 7.3 |
| ⚠ D4' | One dialog for fields and documents, or two pickers sharing one panel? | Product owner, analyst | Section 2.1 |
| ⚠ R1 | Does an HR Manager or HR User get a read-only view of the card? | `hrms-security-privacy-engineer` | Section 4 |
| ⚠ R2 | Define "managers" for the second audience count | `hrms-business-analyst` | The panel's numbers |
| ⚠ R3 | Keep the warning-wording version number in the record | Product owner (D8 does not list it) | Section 3.3 |
| Q6 | Which roles may open copied documents (for the sheet's sentence) | `hrms-fullstack-engineer` | Section 7.2 |
| Q7 | Where do employee-uploaded files land? Same safe home as copies? | `hrms-fullstack-engineer`, security | Q5 option B, DV15 |

## Assumptions

- `[ASSUMPTION]` Own views of a document are not logged (counsel: never a person's own).
- `[ASSUMPTION]` A leaver may not sign in; the "Due to be deleted on" line is drawn but not shown in the prototype.
- `[ASSUMPTION]` The final list of tickable fields and their names is the engineer's. Mine are from `people_fields.NEVER`.
- `[ASSUMPTION]` DTC's own permission locks may not apply (inferred, not proven; brief B5). The panel is written for the worse case: it says managers **will** see the field, and says nothing of DTC's locks. If the engineer proves the lock wins, the tick is refused with the reason, before the panel.

## Handoff note

To the security engineer and the analyst. The panel is the only control left after D8, so write its acceptance tests as sentences a reviewer can read (section 11 items 4-5, 10). **Do not let the build add a count or role that was not read live**: a stale "7 people" makes the panel false. Two numbers are new and need a definition (R2). Hire-moment "Only HR can open them" must not ship before the door test passes. The prototype draws one dialog for fields and documents; build exactly what the product owner chooses in section 2.1, and any difference from the prototype needs Surbhi's yes. Prototype says Sample on every invented value; keep it that way. I could not publish; the lead session publishes `prototype-v1.html`.


## 12 · v2: D9, two separate settings (supersedes section 2.1 and the "one dialog" reading of D4')

**What changed and why.** v1 drew one list governing both screens, and a second card that said "Private details are chosen in Managers can see above." The product owner saw that this publishes a manager's field across the whole branch. D9 (in `00-decisions.md`) separates them. Everything else in v1 stands: the second-step panel, "Review and save", "This is not a lock", the hire rows, the Aadhaar line, the employee card, Q5.
Prototype: `prototype-v2.html`. Not published by me (no Artifact tool in this run).

### 12.1 Two cards, readable apart without being told

Each card carries a framed label under its title, in words:
- Managers card: **"Who: Direct managers · Sees: Their own team"**, then "Each manager sees only the people who report to them, about 5 each." (solid frame)
- Positions card: **"Who: Positions readers · Sees: Everyone in their company and branch"**, then "Each reader sees all 312 people in their company and branch." (dashed frame)
- The page line: "Two separate choices. A tick in one does not change the other."
- The same frame sits at the top of each dialog, so the person ticking knows which door they are at. Words carry the difference. The frame style is a second cue, never the only one.
- Button names differ: "Change what managers see" / "Add or remove details".
The 5 and the 312 are Sample.

### 12.2 Two panels, two audiences

| | Manager panel | Positions panel |
|---|---|---|
| Title | "You are about to show **managers** 2 private details" | "You are about to show **Positions readers** 2 private details" |
| Row gloss | "shows managers what each person earns, so a manager could compare people on their own team" | "shows Positions readers what each person earns, for everyone in the branch" |
| Audience | "**41 managers** on their team card, **each for the people who report to them**: about 5 people each, 312 in all." | "**7 people** who can open the Positions page (HR Manager, System Manager), **each for everyone in their company and branch**: all 312 people. [See who]" |
| Extra sentence | none | "**This shows them for every person in the branch**, not only for people on one team." |
| Not a lock | "...what the team card shows..." | "...what the Positions page shows..." |
| Save | "Save — 2 private details for 41 managers" | "Save — 2 private details for 7 people" |

Same bones as v1: one panel per Save, only for a new private tick, Enter does not save, Go back equal weight.
Each dialog's summary line also names its own scope (existing wording, kept per door).

### 12.3 Two standing lines

- "**Managers can see** 1 private detail: Salary. Chosen by Neha Rao on 12 January 2027. Today 41 managers can open it, each for the people who report to them."
- "**Positions readers can see** 2 private details: Salary and Date of birth. Chosen by Neha Rao on 12 January 2027. Today 7 people can open them, for all 312 people in their company and branch."
Each reads its own live count and its own "has grown" line (was 41, today 44; was 7, today 9). Each keeps the "not a lock" sentence.

### 12.4 The record

One row per save, and it **names which setting was changed** (the manager setting or the Positions setting), plus who, when, the field names, **that setting's own audience count**, and the wording version. A save in one card never writes a row that stands for the other. The standing line reads "who ticked this" from the row for its own setting (DV17).

### 12.5 Other things D9 forces (my reading, shown in the prototype)

- **The Positions picker now offers three groups:** work details (job title, branch, reports to: today's facts), everyday, private. Plus private documents. D7 says every field is tickable in both places.
- **Private documents (Aadhaar and PAN images) live on the Positions card only.** v1 put them in the one dialog. The document-type picker today belongs to the Positions page (proven, `portal.js` `ocsPaint`), and no manager reader for document images exists that I found. **⚠ DECISION for the product owner:** do managers get document images at all? D4 said the choice covered them. If yes, the manager panel needs its own audience line and a reader that does not exist yet. I did not draw it.
- **The hire warning's "HR can open them. So can the 7 people..." line now reads the Positions setting only.** A manager tick never changes it.
- **The employee card and sheet say the two audiences apart:** "Your manager can see: salary." and "Anyone who can open the Positions page can see: date of birth, for everyone in their company and branch." The sheet gives each its own line.
- **Findings that follow:** DV16 (the second count) now has two shapes: managers who can look (new), Positions readers (exists: `audience_count`, proven `ocsPaint`). The manager number is still undefined (R2).

### 12.6 For the analyst, replacing v1 items 4, 6, 7 and 9 of section 11

4. Each panel names its own audience and number, as in 12.2, and the Positions panel carries the "every person in the branch" sentence.
6. Each stored record names the setting changed and that setting's own count.
7. Each card has its own standing line, read live, with its own "grown" line.
9. The employee card shows the manager line and the Positions line separately, fields only.
12. A tick in one picker never changes what the other shows (test both ways, including the salary case).
13. Each card and dialog shows its scope label in words.

**Open, from this round:** manager access to document images (above). Q5 and R1 to R3 unchanged.
