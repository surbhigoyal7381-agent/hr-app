---
slice: 098-joiner-one-page-hr-user
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-06
status: draft v2 - Surbhi said v1 is fine apart from validation; section 14 is the validation work
inputs: [01-product-brief.md, 01a-ux-opportunities.md, 07-devops-inputs.md, ux-learnings.md, no-over-engineering.md, nfr-budget.md]
risk tier: 1 (an HR User can create a login; the form collects ID documents)
prototype: /Users/mac/hrlocal-data/prototypes/098-joiner-one-page-hr-user/prototype-v2.html (v1 kept beside it; v2 adds section 14 only. Link for v2: pending, the lead session publishes)
published link: https://claude.ai/artifact/UXgk34v8TkLU13K95Y4zC5 (v2 is live at this link; v1 is in the artifact's version history)
---

# 098 - Joiner on one page, run by an HR User: design

## 0. Read this first

**What I read (this session):** `/Users/mac/hr-app`, branch `dev`, commit `54218858`. Source only: `www/joining.html` (all 722 lines), `joiner_public.py` (`_LABELS`, `submit_invite`, `what_is_still_needed`, `save_draft`), `joiner_invite.py` (`hr_contact`), `field_app_limits.py`, `public/js/alvoraa_joiner_submission.js` (Desk form), the submission DocType `.json`, and `public/js/ess/portal.js` lines 9506-10125 (the People settings card and its document dialog). **I did not sign in, did not capture a screen of the real product, and did not touch the bench.** Every "today" below is "read in code". Every "prototype" below is what the prototype draws. They are marked.

**Bad news first, in bold:**

1. **The settings screen's own words become false when "bring it on day one" goes, and the brief does not list them.** `portal.js` says "they cannot send the form until they have sent a photograph or said they will bring it on their first day" (line 9604-9608), "A photograph or 'I will bring it on my first day' both count" (9821-9825), and the column is called "Must answer for". Four strings, same file. Section 6.6 rewrites them.
2. **Today HR's form shows "Export everything held" and "Purge on their request" to anyone who can open the row** (`alvoraa_joiner_submission.js` lines 101-120 add them with no role check; the server refuses later). Surbhi's Decision 1 says an HR User sees no export control at all. That needs a role check on the client, which is a code change the brief did not name. Section 6.5.
3. **Autosave on every field would hit a limit nobody mentioned.** `save_draft` is capped at 40 calls per joiner per hour (`joiner_public.py:321`, window `WINDOW_SECONDS = 60*60`). Today it is called once per "Next". Section 5.3 keeps the calls low on the page; the engineer and security must still decide the number.
4. **There is no screen for the "counts".** `joiner_counts` has no caller in the portal or Desk code (searched `alvoraa_portal` and `hrms`, `.js`, `.html`, `.py`, `.json`, excluding tests). Decision 1 lets an HR User "see the counts"; they can only see them through the API. I did not design a screen for it (out of scope; named in section 12).
5. **On one page, two pairs of fields read identically.** The second contact's "How they are related to you" and "Their phone number" carry the same words as the first contact's (`joining.html` LABELS). In a list of what is still needed, two pills would say the same thing. ⚠ DECISION 6.

**Publishing:** published by the lead session, 6 Dec 2026 - https://claude.ai/artifact/UXgk34v8TkLU13K95Y4zC5 . The source file is also kept at `/Users/mac/hrlocal-data/prototypes/098-joiner-one-page-hr-user/prototype-v1.html`.

## 1. Frame

**Who, when, where:** a new starter (often frontline, cheap Android, patchy 3G) fills in their joining form on a phone in one sitting; an HR User at DTC sends them the invite and turns the answers into an employee.
**Personas in scope:** Employee-joiner, HR User (new), HR Manager. CXO: nothing changes (no number on any CXO screen). Line manager: not touched.

| Persona | What changes |
|---|---|
| **Employee-joiner** | Two screens, not six: the notice, then one page. A bar that says what is still needed and jumps to it. Quiet "Saved". No "I will bring it on my first day". |
| **HR User** | The same four buttons HR Manager has, minus export and purge, which are not drawn for them. |
| **HR Manager** | Nothing taken away. Gets a warning when Aadhaar is ticked "Must send". |
| **CXO** | Nothing. |

**One-way rule check:** HR gets complete files, the joiner loses one escape. The cost to the joiner is the hard stop, and I add three things so it is not a dead end: the HR-contact line, the notice naming the Needed documents before they start, and the Aadhaar warning for HR. Surbhi decided the hard stop; I did not re-open it.

## 2. Decisions already made (not re-asked)

| # | Decision | How this design honours it |
|---|---|---|
| 1 | HR User: invite, view, make employee record, link, cancel, counts. Export and purge HR Manager only. | Section 6.5. The HR User screen has no "Their rights" menu at all. |
| 2 | Aadhaar ticked mandatory: warning in settings, no gate. | Section 6.6. Save always works. |
| 3 | The notice keeps its own first screen. | Section 6.1. Two screens for the joiner. |
| 4 | **Settled by me, as instructed:** the navigation problem is the one the brief proved. There is **no Back control on any card**, and the server's refusal lands on the last card naming fields two cards away. One page removes both. I did not redesign HR's navigation between Desk screens. | Section 6.2. |
| 5 | No auto-link. | Not drawn. HR still goes "Make their employee record", saves, then "Link the employee record". |

## 3. Evidence and benchmark

- **Current state: read in code, not seen.** See section 0. Counts from `joining.html`: six cards `j0`-`j5`, no Back control on any, `#j4-err` on the last card, `bring` button on every document, a `stepList()` that shows two rows for five screens.
- **Competitors:** nothing new. The scan (`01a` section 4) found no source on how any competitor shows a blocked Send. The bar is our own 013 pattern ("consent tick and Agree in a fixed bottom bar") plus the brief's idea. **No competitor evidence, and I am not claiming any.**
- **Screenshots:** none of the real product. The prototype was checked in Chrome on the Mac (Playwright, Chrome channel) at a 390 px phone frame. No file with tenant data was written.

## 4. Findings

| ID | Where | Finding | Impact | Kind | Size | Severity |
|---|---|---|---|---|---|---|
| J1-J3 | Joiner form | No Back, nothing checked until Send, refusal on the last card. **Solved by the one page and the bar.** | High | Fix | M | P2 (already in the brief) |
| J7 | Joiner form | Draft saved only at "Next"; one page has no Next. Autosave is required. | High | New | S | P2 |
| **B1** | Settings words | Four strings still describe "bring it on my first day" (section 0, item 1). | High | Fix | S | **P2** |
| **B2** | HR form | `bring_on_day_one` is shown as "Bringing on the first day" for ever, empty. Hide it unless it holds a value. | Low | Fix | S | P3 |
| **B3** | HR form | Export and purge show to everyone with read (section 0, item 2). | High | Fix | S | **P2** (it is a Decision 1 acceptance point) |
| **B4** | Joiner thank-you | "Your sign-in still works until {0}, so you can come back and send a document you promised" (`S.still_works`) becomes untrue. Also, `#j5-docs` is an empty div that nothing writes (read in code), so **the page cannot take a document after Send at all**, although the server would (`save_draft` docstring: "Documents are not [read-only]"). Delete the sentence. Optional documents say, before Send, that they cannot be added afterwards. | Medium | Fix | S | P2 |
| **B5** | Rate limit | 40 saves per hour (section 0, item 3). | Medium | Decide | S | P2 |
| **B6** | Server | The hard stop must be enforced by the server, not the page: `what_is_still_needed` counts `bring_on_day_one` as an answer, and `submit_invite` still accepts `bringing`. A page without the button is not a gate; a crafted request still gets through. | High | Fix | S | **P1 for "mandatory means mandatory"** |
| **B7** | Identical labels | Section 0, item 5. | Medium | Fix | S | P3 |
| J5 | Server message | Second-contact labels missing from `_LABELS`: already in the brief. | Medium | Fix | S | P2 |
| K1 | Notice, 16 px text, 48 px targets, server is final judge | **Keep.** | - | Keep | - | - |

## 5. Flows, with every state

### 5.1 Joiner, happy path (prototype: "Returning joiner: 2 still needed")

1. Notice screen. **Start.** 2. The one page. 3. Fill what is Needed, send documents. 4. Bar goes solid. **Send to {HR name}.** 5. Thank-you.
Taps with everything to hand: Start, Send = **2**, plus typing (brief's target met).

### 5.2 The Send bar (the WOW)

| State | Words | Send button |
|---|---|---|
| 2 outstanding | "Still needed (2)" then two buttons: the two names | Muted, `aria-disabled="true"`, still tappable |
| 3 or more | "Still needed (12)", the **first** name, and "+ 11 more" | Muted |
| Empty list | "✓ Everything needed is in" | Solid brand colour. Same words: "Send to {HR name}" |
| Nothing marked Needed by HR | One item, "At least one answer, or one document" (the server's own rule, `what_is_still_needed`, so the page shows it rather than inventing it) | Muted until one answer or document exists |
| Send tapped while muted | Page scrolls to the first outstanding item and focuses it; every outstanding field gets its line; the bar says "Not sent yet. 12 still need an answer. Nothing has been sent and you are still signed in." | - |
| Sending | Button says "Sending…" | - |
| Server refuses anyway (page and server disagree) | The server's own sentence shows in the same alert slot above the button. **The server stays the only judge.** | Back to muted |
| Signal lost on Send | "That did not reach us. Nothing is lost — try again in a moment." | Back to normal |

**Order of items:** the order on the page (details, then documents). Tap an item: the page scrolls it to the middle of the screen (clear of the bar), flashes it once (a still outline if the phone asks for less motion), and puts the cursor in it (for a document, on its first button). The per-field line **"Needed — add this to send"** appears under that field. It does **not** appear on a fresh form: ten amber lines on first sight would be a wall of nagging. It appears when (a) the person jumps to it, (b) they leave a Needed field empty, or (c) they press a muted Send.

**With 12 items:** the bar shows one name and "+ 11 more", so it never grows beyond about 195 px (measured in the prototype: 195 px with 12 items, 107 px when everything is in). "+ 11 more" opens a list above the bar: every name as a 48 px row, scrolling if long, "Hide" button, Escape closes it. Tapping a name closes the list and jumps. It is a disclosure, not a pop-up: no focus trap.

**Keyboard open (phone only):** while a text box has focus the bar shrinks to one line, "Still needed (2)" and the Saved word, 47 px (measured). The pills, the contact line and Send come back when the cursor leaves the box. This is a phone rule (under 560 px, the width the page already uses for `.row3`); on a laptop the bar does not collapse.

### 5.3 Quiet autosave

| State | Words (in the bar, top right) | Announced to a screen reader |
|---|---|---|
| Nothing typed yet | (nothing) | No |
| Saving | "Saving…" | No |
| Saved | "✓ Saved" | No (a "Saved" every field would be chatter) |
| Failed, will retry | "Not saved yet. Trying again…" in amber | **Yes, once, as an alert** |
| Failed three times | "Not saved. Your answers are still here — keep this page open." plus a **Try again** button (44 px) | Yes |
| Back after failure | "✓ Saved" | Polite |

**When it saves:** when a field loses focus **and its value changed** (not every blur), and once more before Send. Never per keystroke. **Retries** after 5 s, 15 s, 30 s, then stops and shows Try again. The prototype uses 4 s gaps so a reviewer can watch it; the product numbers are mine, `[ASSUMPTION]`. Typed text is never cleared by a failure. The page deliberately keeps **nothing in the browser** (`joining.html` header comment: no `localStorage`, so a borrowed phone holds nothing), so the **only** copy while a save is failing is on screen. Therefore: a "leave this page?" prompt while a save is pending or failed. That is the one browser-side addition and it is there to protect the one copy.

**The limit (B5).** 40 saves per joiner per hour. With "only if changed", a normal ten-field run is about 10 to 15 saves, but a hesitant person correcting answers can reach 40. Retries also count. ⚠ DECISION 7 (engineer and security): raise the number on `save_draft` (one constant, not a new setting), or accept and show the refusal as "Not saved yet. Wait a minute." I recommend raising it to 120 and keeping the "only if changed" rule, because a joiner locked out of saving during onboarding is a worse outcome than a higher cap on an already per-user limit. Not my call to set a security limit; I flag it.

**Documents** already save one at a time on choosing a file (`sendFile` in `joining.html`), so a dropped signal costs one file. Unchanged. Failure words per document (today's): "That did not reach us. Nothing is lost — try again in a moment." For a **Needed** document the contact line is added under it at that moment (section 5.5).

### 5.4 Mandatory and optional documents

| | Needed (HR ticked "Must send") | Optional (HR ticked "Asked for" only) |
|---|---|---|
| Chip on the document | amber **Needed** (the page's existing word and look) | grey **Optional** (a new word, one added string) |
| Section sentence (said once, not per document) | "Documents marked Needed have to be sent before you can send the form." | "Documents marked Optional are your choice: if you send one, we keep a soft copy (a photograph or PDF) only, and you cannot add it after you send the form." |
| Buttons | **Take a photo**, **Choose a file** (two, side by side; the third is gone) | the same two |
| In "Still needed" | Yes, until sent | Never |
| Send | Cannot send without it | Can send without it |

`[Surbhi's own word, to check]` "we keep a soft copy only": it is her statement of what the company holds ("we hold only a softcopy"). She should confirm the sentence is true for every tenant before it is shown to joiners.

**The notice screen** also says which is which, before the joiner starts: the existing sentence "{0} document(s): {1}" gains "(optional)" after each optional name. That moves the hard stop from "surprise at the end" to "known at the start", so a person with no Aadhaar learns it before they spend five minutes. My call, reversible (one suffix).

### 5.5 "Cannot find a document?"

One line, in the bar, **only while a Needed document is still outstanding** (not under every document, which would repeat it five times). It is also added under a Needed document the moment its upload fails.

| HR contact set | Words |
|---|---|
| Phone and email | "Cannot find it, or cannot upload it? Ring {phone} or write to {email}." |
| Phone only | "Cannot find it, or cannot upload it? Ring {phone}." |
| Email only | "Cannot find it, or cannot upload it? Write to {email}." |
| Neither | "Cannot find it, or cannot upload it? Ask the person who sent you the message." (the same words the page already uses in `ask_them_plain`) |

I changed Surbhi's "Ring {HR contact}" for the email-only case: `hr_contact()` returns a phone and/or an email and **no person's name** (read in `joiner_invite.py`), so "Ring Priya" in the brief's example cannot be built, and "Ring" is wrong when only an email exists.

### 5.6 After Send

Thank-you card as today, without the "bring on the first day" line (kept only for an older invite that holds a promise) and without the "document you promised" sentence (B4).

## 6. Screen specs

### 6.1 Screen 1 of 2: the notice (unchanged except one suffix)

Same as `j0`. One change: optional document names carry "(optional)". Button: **Start**. No Back (nothing before it). To re-read the notice later: not in this slice (section 12).

### 6.2 Screen 2 of 2: the one page

Order, top to bottom (all strings exist in `joining.html` unless marked **new**):

1. Header: tenant name, "Signed in as {name}".
2. Welcome-back strip when a draft exists (existing `S.back` strip).
3. Hidden page heading "Before your first day" (for screen readers).
4. **Your details** card: the legend "Anything marked Needed has to be filled in before you can send the form. You can leave the rest blank." (only when something is Needed), then every field the server sent: label, hint, 48 px box, Needed chip, the empty line for "Needed — add this to send" (**new**).
5. **Your documents** card (only when HR asked for documents): the two sentences in 5.4 (**new**, replacing the per-document line), the existing "A clear photograph…" and the existing masked-Aadhaar advice, then one block per document.
6. **Your photo** card: existing words, chip **Optional**, two buttons. The "Skip this" button goes: not choosing is skipping.
7. Existing footer: rights sentence, Sign out, the two small paragraphs.
8. The fixed bar (5.2).

**Fields as drawn in the prototype and their labels (all from `LABELS` in `joining.html`):** Your full name · Your mobile number · Your email · Where you live now · Who to ring in an emergency · How they are related to you · Their phone number · Second emergency contact · and the two proposed below.

⚠ **DECISION 6 (small, mine to propose, hers to say yes):** change two existing second-contact strings so a list can tell them apart:
"How they are related to you" -> **"Second contact: how they are related to you"**; "Their phone number" -> **"Second contact: their phone number"** (second contact only), in both `LABELS` (page) and `_LABELS` (server), which the existing test keeps equal. The brief already adds those three names to `_LABELS`, so it is the same edit. The prototype draws the new words. If she says no, the "Still needed" list will show two identical names on a long form.

**Length (measured in the prototype, not on a real phone).** I copied the page's own CSS and measured the page height in Chrome. The visible screen I used is 390 x 758 (an 844 px phone minus the browser's own bars, `[ASSUMPTION]`).

| Tenant form | Page height | Phone screens |
|---|---|---|
| Returning joiner: 4 fields, 2 documents, photo | 1,968 px | **2.6** |
| Nothing marked Needed: 3 fields, no documents, photo | 974 px | **1.3** |
| **Worst case I can build: 10 fields, 5 documents, photo** | 2,972 px | **3.9** |

The worst case is **at the edge of the brief's kill criterion (about four screens)**. It is the worst case because the server allows at most 6 files (`joiner_public.py` lines 93-96, per DevOps), so 5 documents plus the photo is the ceiling. **I do not know what DTC ticked** (brief open question 6), so I cannot say which row DTC is. Two things I already did to stay under four: said the Needed/Optional rule once per section instead of once per document (saved about 90 px), and put the two document buttons side by side (a document block is about 140 px, not 220). If DTC's real list is the worst case, the cheapest cut left is to move the rights footer (about 230 px) behind a "Your rights" link; I did not do it, because counsel's rule wants the rights text on the form.

### 6.3 Thank-you

As today. Words: "Thank you. There is nothing else to do." "You will hear from {HR}. You can reach them on {contact}."

### 6.4 HR: submissions list and one submission (Desk, as an HR User)

Standard Frappe Desk; no new screen. Prototype: "HR: submissions" and "HR: one submission", with a switch for HR User or HR Manager. **The prototype draws a Desk look-alike, not the real Desk.**

| Control | HR User | HR Manager |
|---|---|---|
| New joiner submission | Yes | Yes |
| Make the sign-in | Yes | Yes |
| Make their employee record | Yes | Yes |
| Link the employee record | Yes | Yes |
| Cancel this invite / Invite again | Yes | Yes |
| **Their rights: Export everything held** | **Not drawn** | Yes |
| **Their rights: Purge on their request** | **Not drawn** | Yes |
| Counts | API only; no screen (section 0, item 4) | same |

**What an HR User does not see:** the "Their rights" menu, and no sentence about it. A line saying "ask an HR Manager" would be a second way to point at a button that is not there; none is needed for a task they never meet. Implementation hint for the analyst: the Export and Purge buttons are added in `refresh()` with no condition; they need `frappe.user.has_role("HR Manager")` or "System Manager" (the server's own `HR_ROLES` split for those two calls). The server check stays.

**If an HR User cannot save the prefilled Employee** (the brief's kill criterion, not yet tried): the "Make their employee record" button already hides itself when `frappe.model.can_create("Employee")` is false; the form then says nothing. If that happens, the form should say who can: "You cannot make employee records. Ask an HR Manager." (**new**, used only in that case.) I did not draw it; it is a fallback for a failure that may not occur.

**B2:** the read-only field "Bringing on the first day" shows only when it holds a value.

### 6.5 Settings: the Aadhaar warning (Decision 2, option A)

**Where:** People settings, the "Documents a new joiner is asked to upload" dialog (`portal.js`, `ocsSummary()`), in the same amber footer line that already warns about identity documents; and the standing sentence on the card (`portal.js` around 9821), so the next HR person who opens the page sees it without opening the dialog. No block: **Save always works, and the Save button's text does not change.**

**How the page knows a document is Aadhaar: by its name, and that is fragile.** Nothing in the code identifies an Aadhaar type. `joining.html`'s own comment says tenants spell it "Adhaar card". I propose one match on the name, `aadhaar|aadhar|adhaar|uidai` (the same shape as the pattern already in `event_form.py:97`). **A type named something else gets no warning. This is a known gap and I have written it down so nobody reads the warning as a guarantee.** The joiner-side masked-Aadhaar advice is shown to everyone, so the joiner is covered either way.

Words (dialog footer, amber, while an Aadhaar-named type has "Must send" ticked):

> **Aadhaar is set to Must send.** Aadhaar should be voluntary: a person must be able to give a different ID instead. A joiner who has no Aadhaar cannot send the form. You can still save this. Safer: leave Aadhaar as Asked for only, and set a different identity document to Must send.

Words (standing, on the card, while saved):

> Aadhaar is set to Must send. Aadhaar should be voluntary: a person must be able to give a different ID instead. A joiner who has no Aadhaar cannot send the form.

⚠ COMPLIANCE: I paraphrased counsel's rule ("must be voluntary, alternative IDs accepted", 31 Oct 2026) and did not quote legal advice at the customer. Surbhi or counsel should check the wording. I am not a lawyer.

### 6.6 Settings: the four strings that go false (B1)

| Where | Today (read in `portal.js`) | Proposed |
|---|---|---|
| Column heading | "Must answer for" | **"Must send"** |
| Dialog sentence under the table | "...they cannot send the form until they have sent a photograph or said they will bring it on their first day." | "A document you tick under **Must send** shows the joiner a [Needed] beside it, and they cannot send the form until they have sent a photograph of it. A document ticked only under **Asked for** is optional: the joiner may send it or leave it." |
| Card sentence | "{0} document type(s) must be answered for: {1}. A photograph or "I will bring it on my first day" both count." / "No document has to be answered for." | "{0} document type(s) must be sent: {1}. The joiner cannot send the form without them." / "No document has to be sent. A joiner may send any of these, or none." |
| Save button | "Save — {0} documents asked for, {1} must be answered for" | "Save — {0} documents asked for, {1} must be sent" |

The column heading is my call: "answer" meant "photo or promise"; with one way to answer it is the wrong verb. "Must send" matches the joiner's "Needed" without borrowing "Must fill in" (which is HR's word for details). Reversible: four strings. The existing test that keeps the settings words and the joiner page words equal will need these.

## 7. Accessibility (WCAG 2.2 AA; `nfr-budget.md` section 7)

- **Send** is `aria-disabled="true"`, not `disabled`: focusable, announced as unavailable, and the bar's status line is its `aria-describedby`. Activating it when muted moves focus to the first missing field and sets the alert (5.2).
- **The status** ("Still needed (2)") is a polite status region that announces the **count only, and only after typing stops for about a second**. Never per keystroke.
- Each "Still needed" name is a real `<button>` (not a link: an in-page `#` link would add a browser-history entry and the phone's Back would then step through them) with an accessible name "{name}, go to it". Min height 44 px.
- Each Needed field has `aria-required` and `aria-describedby` pointing at its (usually empty) line. Documents are `role="group"` with the title as the label.
- The "+ N more" button has `aria-expanded` and `aria-controls`. Escape closes the list and returns focus to the button.
- Colour is never the only signal: "Needed" is a word, "Optional" is a word, the muted button has the words above it, amber lines start with "!" and say what to do.
- Muted Send text is 7:1 on its grey (`#3d3d45` on `#e6e6ea`, `[recall: estimated, not run through a checker]`).
- Scroll targets use `scroll-margin` and the page adds bottom padding equal to the bar height, so the focused field is never behind the bar (WCAG 2.2 focus not obscured). Measured in the prototype: the bar's height is read live.
- Motion: the flash on a jumped-to field becomes a still outline when the person's device asks for less motion; scrolling is not animated in that case.
- **Measured in the prototype at 390 px:** no target under 44 px, no text under 12 px, no text box under 16 px, no sideways scroll. **Not measured:** 200% text size (the page uses px; flagged in section 11), and a real screen reader (VoiceOver and TalkBack are the first thing to try).

## 8. Privacy and the counsel rules

- The page collects nothing new. "Two clocks" stay on the notice. Aadhaar masking stays advice only (counsel's masking of the image is out of scope, ALV-215).
- The HR User sees the same submission data HR Manager sees today (read already was theirs). **Nothing new about any person is shown to any manager.** Export, which carries the unmasked-per-counsel question, stays with HR Manager and is still logged by the server.
- The contact line shows the **employer's** phone or email, never ours (the existing rule on `hr_contact()`).
- Errors never carry personal data: the "Not sent yet" sentence names field labels, not values.
- `ignore_permissions=True` on user creation (`joiner_invite.py`) now sits behind a wider role: said out loud for security.

## 9. NFR numbers turned into screen decisions

| NFR | Screen decision |
|---|---|
| Frontline phone, 360 px, 44 px targets, 16 px field text | Measured at 390: all met. Not measured at 360. |
| Weak signal | Autosave with named states; each file posts alone; nothing typed is cleared by a failure; a prompt before leaving a page with an unsaved answer. |
| Page weight | Unchanged: one 35 KB document, no new request (DevOps, measured). One page changes layout only. |
| Rate limits | 40 per hour on `save_draft` (B5). nginx 120 per minute per address, unchanged. |

## 10. Prototype

`/Users/mac/hrlocal-data/prototypes/098-joiner-one-page-hr-user/prototype-v1.html` (one file, no network). **Not published; the lead session publishes it and puts the link in the header of this file.**

**What a reviewer can do:** pick a tenant form; tap **Start**; tap a name in "Still needed" and watch the page jump; fill a Needed box and watch the list shrink; tap **Choose a file** on a Needed document (simulated) and watch it clear; watch Send go solid when the list is empty; tap muted Send; tap "+ N more"; tap a text box on the phone to see the bar collapse; switch **Signal: Dropped** to see the autosave and upload failures (and **Good** to see recovery); switch the HR contact between four cases; switch to desktop; open the HR list and form as **HR User** and **HR Manager**; open the settings dialog and tick **Must send** on Aadhaar.

**What the prototype does not do:** real uploads, real saving, a real keyboard (the collapse is triggered by focus, which on a real phone also raises the keyboard), dark mode (the joiner page has none today and the HR screens are stock Desk), Hindi (none shipped, ALV-267, ALV-462), 200% text. **Everything invented carries a "Sample" tag**: the person, the document names and descriptions, the employer's notice text, the retention days, the phone and email, the HR rows.

**Parity note:** the prototype's rules for the bar are written for the product's own 560 px breakpoint. The code must match the prototype or Surbhi must say yes to each difference.

## 11. Checks

**Heuristics:** visibility of status (bar, Saved), match with real world (field names, "Needed"), user control (every item jumps; no forced order), consistency ("Needed" on both settings and joiner screens; one word per idea), error prevention (the list is there before Send), recognition not recall (no summary card; the answers are on the page), help (contact line). **Weak:** "Optional" is a new word on a page that so far has only "Needed".

**Persona walkthrough (steps to finish):** joiner, today 5 taps and a refusal two cards away; now Start, fill, Send = 2 taps plus typing. HR User, today refused at invite; now 5 clicks with no HR Manager.

**The two-minute frontline bar:** a joiner with the Needed fields typed and documents photographed can finish in a few minutes; the length (3.9 screens worst case) is the risk, not the taps.

**Red-team:**

| Case | What happens |
|---|---|
| Brand new person, no documents to hand | Told at the notice; the bar shows the contact line; they ring. No dead button. |
| Camera refused / file over 5 MB | Per-document failure line with the contact line. **There is still no in-page way past a Needed document: it is Surbhi's decision, and the answer is HR.** |
| No data (HR asked for nothing) | The one-answer rule shows as an item. |
| 12 outstanding | One name and "+ 11 more". |
| Network drops mid-typing | "Not saved yet. Trying again…", then Try again; text stays. |
| Phone dies with a failed save | The typed text since the last good save is lost: nothing is kept in the browser by design. Said, not hidden. |
| A returning invite already holds "I will bring it" (written before this ships) | The document shows Needed again. **The server must stop counting it (B6).** Production has had zero invites, so I expect none; DTC's feature is on and I did not check its rows. |
| HR User opens a submission | No export, no purge, nothing greyed. |
| A document type is named something that is not Aadhaar | No warning (6.5). |

**Usability test plan (High impact: the bar and the hard stop).** Five people who have not seen the form, on a cheap Android phone with Chrome and a throttled "Slow 3G" setting, each with a made-up starter pack of two ID photos and a mobile number but **not** the third Needed document. Tasks: (1) finish and send; (2) say what is stopping them when Send is muted; (3) get past the missing document. **Success:** 4 of 5 send within 6 minutes (the form's own promise is five) with no help; all 5 can say why Send is muted; for task 3, 5 of 5 find the contact line. **What would change the design:** two or more people tap muted Send and look puzzled (then the list needs to be above the fold, not in the bar); two or more miss "+ N more" (then show 3 names); anyone loses typed text.

## 12. Not in this slice (for Surbhi to decide, not planned)

- A screen for the counts (none exists).
- "Read the notice again" link on the page.
- Letting a joiner add an optional document after Send (the page cannot today).
- Moving the rights footer behind a link (only if DTC's real form measures over four screens).
- "One of these IDs" for mandatory documents (rejected in the scan).
- Hindi and Punjabi (ALV-462). Upload on behalf, Remind, OCR, wizard, progress ring: out of scope in the brief.

## 13. For the business analyst: what to turn into acceptance criteria

1. **Server enforces the hard stop (B6):** a Needed document counts as answered only by an uploaded file; `bringing` is ignored for a required document; a request that sends it still gets the "Not sent yet" refusal. Test with a crafted request, not only the page.
2. The page shows the server's `required` flags only; where page and server disagree, the server's sentence is shown and nothing is sent.
3. "Still needed" list: order (page order), count, one name plus "+ N more" above two, the empty state, the one-answer rule item, each item jumps and focuses, muted Send jumps to the first. Never visible per-field lines on a fresh form.
4. Send is `aria-disabled`, not `disabled`, in every outstanding state; solid only when the list is empty.
5. Autosave: saves on blur only if changed, once before Send, never per keystroke; the five visible states with the exact words; retries 5, 15, 30 s then Try again; typed text never cleared; the leave-page prompt while unsaved. **Decide the `save_draft` limit (B5)** and test that a normal 10-field run never meets it.
6. Optional and Needed chips, the two section sentences, two buttons per document, "Skip this" removed from photo.
7. Contact line: four cases (5.5), shown only while a Needed document is outstanding and under a failed Needed upload.
8. Notice: "(optional)" after optional documents.
9. Thank-you: no "document you promised" sentence; "Bring on your first day" only for an older invite that holds a promise.
10. Second contact labels distinct on the page, in `_LABELS`, and equal in both (Decision 6).
11. HR User: can invite, view, make employee, link, cancel; **no Export or Purge control in the DOM**; HR Manager unchanged. A test as a real HR User; a test that the server still refuses those two for HR User.
12. The permission patch writes both the shipped and the custom permission rows, and reads them back per site (OPS-3).
13. HR form: "Bringing on the first day" shown only when it holds a value.
14. Settings: the Aadhaar warning in the dialog footer and as the standing sentence; Save never blocked; the four renamed strings in 6.6; the match by name and its documented gap.
15. Measured: page length on a real phone with DTC's real ticks (kill criterion), 360 px, 200% text, a screen reader on the bar.

## Subtract pass

**Removed from my own first draft:** a per-document contact line (said once in the bar), a "Save draft" button, a progress indicator, a step list, a "Check and send" summary, a per-field red wall on first sight, a "Hindi test" toggle in the prototype, dark mode for a page that has none, a count screen. **Kept because the requirement needs it:** the leave-page prompt (the only copy of typing), the "(optional)" suffix on the notice, the four renamed settings strings. Everything else in the brief stands.

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| 1 | ⚠ DECISION 6: make the second contact's two labels distinct ("Second contact: ...")? | Surbhi | The labels, `_LABELS`, the test |
| 2 | ⚠ DECISION 7: the `save_draft` limit (40 per hour). I recommend 120 and "only if changed". | Engineer and `hrms-security-privacy-engineer` | Autosave being safe |
| 3 | ⚠ DECISION 8 (small): rename "Must answer for" to "Must send" and the three sentences (6.6). | Surbhi | The settings strings |
| 4 | Is "we keep a soft copy (a photograph or PDF) only" true for every tenant? | Surbhi | The Optional sentence |
| 5 | ⚠ COMPLIANCE: the Aadhaar warning wording (6.5). | Surbhi / counsel | The warning text |
| 6 | Which fields and documents did DTC tick? Decides whether the page is 2.6 or 3.9 screens. | Surbhi / DTC HR | The kill criterion |
| 7 | Does an HR User save the prefilled Employee at DTC? | Engineer, on a dev copy | Ask 1 |
| 8 | Do DTC rows already hold "bring it" promises? | Engineer, read-only count | B6 test data |

## Assumptions

- [ASSUMPTION] The visible phone screen is 758 px high (844 minus browser bars).
- [ASSUMPTION] Retry gaps of 5, 15, 30 s are right for a weak signal.
- [ASSUMPTION] Matching an Aadhaar type by name is acceptable as a warning (not a control).
- [ASSUMPTION] "Optional" and "Must send" read clearly to DTC's staff; not tested with them.
- [ASSUMPTION] Muted Send contrast is above 4.5:1; not run through a checker.

## Handoff note

To the business analyst, then security. **Two things in the brief are wrong or incomplete**: it lists the joiner-side changes for removing "bring it on day one" but not the settings screen's four strings or HR's "Bringing on the first day" field, and it says HR User "sees the counts" when no screen shows them. The server must enforce the hard stop (B6); a page without the button is not a gate. The `save_draft` limit decides whether autosave is safe (B5). Do not add auto-link, upload-on-behalf, a counts screen, or a way to add documents after Send without a new decision. The worst-case page is 3.9 screens in my prototype and I do not know DTC's real list: measure it on a phone before you call this done.

---

# 14. Validation, v2 (6 Dec 2026, after Surbhi's feedback)

Her words: "Form validation are not working like wrong phone number etc", "Address can't be a few characters", "Rest the design is fine". **Nothing in sections 1-13 changes** except where this section says so. Prototype: `prototype-v2.html`. Facts about the code (no format check anywhere, `Data` fields with no `options`, `current_address` is `Small Text`, the save runs validation, no minimum length) are the coordinator's, verified on dev `54218858`; I did not re-derive them. I did not open or edit any implementation file.

## 14.1 A. A draft accepts an unfinished value (the most important rule)

**Autosave never runs a format or length rule.** How:

- **Do not switch on `options` ("Phone", "Email") on the DocType.** Frappe would run it inside `doc.save(...)`, which is what `save_draft` calls, and "98100" would fail the save. Passing `ignore_validate` instead is worse: the DocType's `validate()` also holds `_refuse_a_revival`, `_follow_the_employee` and `_stamp_the_closing` (read in the `.py`), and skipping it would skip those guards on every draft.
- **Put the checks in one small function that only `submit_invite` calls.** `save_draft` is not touched. It keeps trimming and truncating, and saves whatever is typed. No DocType change, no migrate, no new endpoint, no new setting.
- The page shows the same rules on blur so a person is told early. **The server's check at Send is the only judge** (the page rules are display). One shared table of test cases (14.8) is run against both so they cannot drift.
- Prototype: type "98100" and leave the box. The red line appears **and the bar still says "✓ Saved"**. A half-typed number is saved as a draft.
- Returning joiner with a wrong value already in the draft: the value counts in the bar ("To check") at once; its line appears when they jump to it, leave it, or press muted Send (same as "Needed").

## 14.2 B. Three states, not two

| State | Meaning | Line under the field | Colour and mark |
|---|---|---|---|
| **Needed** | empty, HR marked it required | "Needed — add this to send" | amber, "!" |
| **Does not look right** | filled, wrong format **or too short** | "**Does not look right.** {reason}" | red, "✕", red box border, `aria-invalid="true"` |
| fine | - | nothing | - |

**Too short is the same state as wrong format, not a third.** One reason: for the joiner it is one action ("change what I typed"), it shares the place, the colour, the clearing rule, the bar entry and the Send behaviour. A third state would add a word to learn for no different action. The reason sentence says which of the two it is.

**Words (all new strings; English only, Hindi not shipped).**

| Field | Case | Reason sentence |
|---|---|---|
| Your mobile number | fewer than 10 digits | "This number looks too short. An Indian mobile number has 10 digits." |
| | more than 10 | "This number looks too long. An Indian mobile number has 10 digits." |
| | first digit 0-5 | "An Indian mobile number starts with 6, 7, 8 or 9. Check the first digit." |
| | has letters | "A phone number can only have digits. Remove the letters." |
| | other symbols | "Use digits only. You can use spaces and a + at the start." |
| | +country code that is not 91, wrong length | "This number does not look right. Check the country code and the digits." |
| Their phone number (both contacts) | under 8 digits | "This number looks too short. Add the area code if it is a landline." |
| | over 15 digits | "This number looks too long. Check the digits." |
| | letters / symbols | same two sentences as above |
| Your email | has a space | "An email cannot have a space in it. Remove the space." |
| | no @ (or two) | "This email has no @. It should look like name@example.com." |
| | nothing after the @ / no dot | "This email looks unfinished. Check what comes after the @." |
| Where you live now | under 10 characters | "This address looks too short. Add your house or village, and your town or district." |
| Your full name, Who to ring in an emergency, Second emergency contact | under 2 characters | "This name looks too short. Write the full name." |

**When it appears: on blur (leaving the box), never per keystroke.** Someone halfway through "98100 0" is not wrong, only unfinished; a red line under every keystroke punishes typing. **It clears the instant the value is fixed** (live, while they type), because telling someone "now it is fine" has no cost. Emptying a box turns the red line into "Needed" (if required) or nothing. It also appears when they tap its name in the bar, and on every wrong field at once when they press muted Send. Same rule as "Needed".

**The bar.** One list, one count, no second list. A wrong value is outstanding (Send would be refused), so the bar must not say "Everything needed is in".

| Case | Bar heading |
|---|---|
| only missing | "Still needed (2)" (unchanged) |
| only wrong | "To check (1)" |
| both | "Still needed (2), to check (1)" |
| none | "✓ Everything needed is in" (unchanged) |

A wrong item's button reads "{label} (check it)", for example "Your mobile number (check it)". Tapping it jumps and puts the line under the field. Measured in v2: the bar is **195 px** with 10 missing and 2 wrong, and with 12 missing. It did not grow.

**Screen reader.** The line under each field is `role="status"` and is `aria-describedby` of its box; the box gets `aria-invalid="true"` while it is wrong. The line is read once when it appears (on blur), not per keystroke. The count announcement becomes "{m} things still needed, {w} to check." (still after typing stops for about a second). Button names: "{label}, does not look right, go to it".

## 14.3 C. Send with a wrong value

Muted Send behaves as before: every missing and wrong field gets its line, the page jumps to the first outstanding one in page order, and the message is "Not sent yet. {m} still need an answer and {w} do not look right. Nothing has been sent and you are still signed in." (only the parts that apply). **The server re-checks at `submit_invite` and refuses with one sentence in the same style**, "Not sent yet. These do not look right: {labels}." If page and server ever disagree, the server's sentence shows in the same alert slot. The server's sentence must use the labels (never the raw field name; this is the `_LABELS` defect J5 again).

**One flaw I found in my own v1 while measuring:** after muted Send the page focuses the first field, the phone-size bar collapses to one line, and the alert inside the bar is hidden with it. v2 also writes the message to the screen-reader status region so it is still announced; sighted users have the line under the field. Said plainly: the bar's alert slot is invisible while a box has focus. The engineer should keep the status region.

## 14.4 D. Keyboard and autofill for every field drawn

All stay `type="text"` (no browser clean-up of what is typed) with `inputmode` and `enterkeyhint="next"`.

| Field | `inputmode` | `autocomplete` | Why |
|---|---|---|---|
| Your full name | text | `name` | |
| Your mobile number | `tel` | `tel` | it is the joiner's own number; `+91` is tolerated by the rule |
| Your email | `email` (+ `autocapitalize="none"`, `spellcheck="false"`) | `email` | phone shows the @ keyboard |
| Where you live now | text | `street-address` | |
| Who to ring in an emergency, How they are related to you, Second emergency contact, Second contact: how they are related to you | text | **`off`** | someone else's name: autofill would put the joiner's own |
| Their phone number, Second contact: their phone number | `tel` | **`off`** | someone else's number: autofill would write the joiner's own number there |

I did not use `type="tel"` or `type="email"`: both are `<input>` types with built-in clean-up of the value; `inputmode` gives the same keyboard with no change in behaviour.

## 14.5 E. What counts as a valid number, and what is minimum length ⚠

⚠ **DECISION 9 (phones).** Recommended:

| Field | Rule I recommend |
|---|---|
| **Your mobile number** | Remove spaces, hyphens, dots, brackets. A leading `+91`, `91` (if 12 digits in all) or `0` (if 11 digits in all) is removed. What remains must be **exactly 10 digits and start with 6, 7, 8 or 9.** A number starting `+` and some other country code is accepted if it has 8 to 15 digits. |
| **Their phone number** (both contacts) | 8 to 15 digits after removing spaces and punctuation, letters refused. Not limited to mobiles. |

*What the strict mobile rule rejects that a real joiner might legitimately type:* a **landline** (for example `011 2345 6789` becomes 10 digits starting 1, rejected), a short code or an extension, and a typo that happens to be 10 digits starting 6-9 (nothing can catch that). It **accepts** `98100 00000`, `+91 98100 00000`, `098100 00000`, `+44 7911 123456`.

**If Surbhi's answer is "landlines too" for the joiner's own number:** the mobile rule becomes the looser one used for emergency numbers (8 to 15 digits) and loses the "starts with 6-9" and "10 digits" sentences; the only thing still caught is letters, junk and far too short or long. A foreign number is already accepted in my recommendation; if she says "no foreign numbers", delete the `+` clause. **I have asked nothing; she has not answered, and I did not assume.** Stored value: kept as typed (trimmed), so HR's Employee prefill is unchanged. **Not checked:** whether the Employee form's own mobile field has a stricter check that could refuse a value we accepted (for example a `+44` number with spaces).

⚠ **DECISION 10 (minimum lengths), my recommended set, per field:**

| Field | Minimum | Why this number | A real value it could reject |
|---|---|---|---|
| Where you live now | **10 characters** (after trimming) | "Vill Dhani" (10), "Rampur, UP" (10), "Vill Rampur PO Sadar" (20), "H-12 Sector 5" (13), "Plot 7, Rampur" (14) all pass. | Only a **one-word place**: "Rampur" (6), "Delhi", "Noida". That is not a postal address and HR would chase it anyway. If a tenant's joiners really write one word, lower it to 6. |
| Your full name | 2 characters | One letter is not a name. "Om" and "Li" pass. | A one-letter name (rare, and HR can correct it by hand). |
| Who to ring in an emergency; Second emergency contact | 2 characters | same | same |
| How they are related to you (both) | **none** | "Ma", "Maa", "Wife", "Pita" are all real. A minimum buys nothing. | - |
| Mobile, phones, email | see 14.5 and 14.6, not lengths | | |

A minimum length catches "a" and "ok"; it does not catch "aaaaaaaaaa". I did not add a junk check (repeated characters, a dictionary): that is more code for a rare case. HR sees the address on the submission and can query it.

## 14.6 What Frappe gives us and what we write

| Field | Rule | Enforced by | Runs where |
|---|---|---|---|
| Mobile (strict Indian) | 10 digits, starts 6-9, `+91` tolerated | **Ours.** Frappe's `validate_phone_number` accepts `123`, `.....` and 1-20 characters, so it cannot catch a typo | page on blur; server at Send only |
| Emergency phones | 8-15 digits | **Ours** (same function, looser setting) | same |
| Email | no space, one @, something after it | **Frappe's `validate_email_address` on the server at Send** (it is what `options="Email"` would run; called by us so it never runs on a draft). The page mirrors it for display. **Not checked:** how strict Frappe's function is; if it accepts `ravi@x`, the "looks unfinished" sentence is our rule on top and the test table (14.8) must say so. | page on blur; server at Send only |
| Address minimum | 10 characters | **Ours.** `options` only works on `Data`; `current_address` is `Small Text`; there is no framework check | page on blur; server at Send only |
| Name minimums | 2 characters | **Ours** (`Data` has no length option that gives a lower bound) | same |
| Needed (missing) | HR's tick | Ours, exists today (`what_is_still_needed`) | page shows the server's flags; server at Send |
| Documents: type, size, count | JPEG, PNG, PDF; 5 MB | Ours, exists today | server at upload |
| **Nothing on a draft** | | `save_draft` runs none of the above | - |

New code is one small function (about 30 lines) called from `submit_invite`, and the mirror in the page. No library, no endpoint, no setting, no DocType change. Rung: new code in two existing files; configuration (the `options` switch) rejected because it runs on drafts (14.1).

## 14.7 The 12-file cap and replace-on-retake (decided by her; designed small)

Decided: `MAX_FILES_PER_JOINER` 6 to 12, and **a retake replaces the earlier file of the same document type**, so one document never uses two slots. Design (prototype v2; sending a file is simulated):

- Before a file is held: unchanged (two buttons, "Take a photo", "Choose a file").
- After a file is held, the line under the document reads **"Sent: {file name}. Sending another one replaces it."** and the buttons read **"Take a new photo"** and **"Choose another file"**. The joiner sees which file is held (its name) and swaps with one tap. No gallery, no thumbnails.
- **If the new one fails to send:** "That did not reach us. Your earlier file is still held. Try again in a moment." The earlier file is only removed after the new one is safely stored.
- The photo block does the same.
- Both cap refusals today end "Bring the rest on your first day" (coordinator). **That sentence contradicts the hard stop and must be rewritten**; I did not draw a cap refusal because with 12 slots and replace-on-retake a joiner cannot reach it with up to 5 documents plus a photo. If a tenant asks for more than 11 documents it still can, and the words need a contact line like 5.5. ⚠ not a new decision; flagged for the analyst.
- **Not checked:** how the server picks the file to replace (by document type, per the decision), and what happens to the old file's retention clock. Security should confirm the replaced file is deleted, not orphaned.

## 14.8 Test table the engineer and tester run against both the page and the server

| Field | Value | Expected |
|---|---|---|
| mobile | `98100 00000`, `+91 98100 00000`, `098100 00000`, `+44 7911 123456` | accepted |
| mobile | `98100`, `98100 000000`, `5123456789`, `98100abc00`, `98100#0000`, `011 2345 6789` | refused (short, long, starts 5, letters, symbol, landline) |
| emergency phone | `011 2345 6789`, `123` | accepted; refused (short) |
| email | `ravi@x.com` / `ravi@`, `ravi.example.com`, `ravi kumar@x.com` | accepted / refused (unfinished, no @, space) |
| address | `Vill Dhani`, `Rampur, UP` / `Rampur`, `Delhi` | accepted / refused |
| name | `Om` / `R` | accepted / refused |
| draft save of every refused value above | - | **saved, no error** |

(I ran the page's side of these in Chrome in the prototype: all behaved as the table says except the ones I did not try: `98100 000000`, the symbol case and `123` for the emergency phone.)

## 14.9 Length, re-measured (prototype, 390 px wide, 758 px visible)

| Tenant form | Height | Phone screens |
|---|---|---|
| Returning joiner (v2 adds the optional email box; v1 was 1,968 px) | 2,054 px | **2.7** |
| Nothing marked Needed | 974 px | **1.3** |
| Worst case v1 (10 fields, 5 documents, photo), no messages showing | 2,972 px | **3.9** |
| Same, **2 wrong values showing** (mobile, email) | 3,055 px | **4.0** |
| Same, **all 8 rule-bearing fields wrong at once** | 3,324 px | **4.4** |

**Plainly: the new messages push the worst case past the 3.9 I reported, to 4.0 with two errors and 4.4 in the unlikely case that every box is wrong.** The red lines clear as soon as a value is fixed, so a person is rarely looking at more than two or three. Still, with DTC's real tick list unknown (open question 6) the kill criterion needs the phone measurement before build. Cheapest cut if needed: move the rights footer (about 230 px) behind a link.

## 14.10 ACs the analyst must add

16. Autosave never fails because of a format or length: a draft with `98100` in the mobile box saves and reads back. A test that fails if anyone later switches on `options` for these fields.
17. `submit_invite` refuses any value in 14.8's "refused" column with one sentence naming the labels (not raw field names), and accepts the "accepted" column.
18. Page and server give the same answer for every row of 14.8.
19. Wrong-value line: on blur only; clears live; red with "✕" and words; `aria-invalid`; `role="status"`.
20. Bar wording for the three cases (only missing, only wrong, both); wrong item "{label} (check it)"; count announcement; bar stays at or under 195 px with 12 outstanding.
21. `inputmode` and `autocomplete` as in 14.4; emergency fields `autocomplete="off"`.
22. Replace-on-retake: the held file's name is shown; a failed replacement keeps the earlier file; the earlier file is deleted after the new one is stored; cap is 12; the cap refusal no longer says "Bring the rest on your first day".

## 14.11 Decisions and open items from v2

| # | Item | Owner |
|---|---|---|
| ⚠ 9 | Mobile rule (10 digits, 6-9) and whether landlines and foreign numbers are accepted. **Her answer pending; I recommend as 14.5.** | Surbhi |
| ⚠ 10 | Minimum lengths: address 10, names 2, relation none | Surbhi |
| Open | Is Frappe's email check strict enough, and does the Employee form's mobile field refuse a value we accepted? | Engineer, on dev |
| Open | Replacement deletes the old file (retention) | Security |
| Still open from v1 | Decisions 6, 7, 8, the Aadhaar wording, DTC's tick list | as in section "Open questions" |

## Subtract pass (v2)

Removed: a second "To check" list, a live per-keystroke check, a junk-address check, a thumbnail view for held files, a new endpoint to ask the server on blur (the page shows the rule and the server judges at Send). Kept the three-state wording because "Needed" and "does not look right" need different actions.

---

## 15. Decisions settled at the design gate (6 Dec 2026)

Surbhi approved the design on 6 Dec 2026 with **"Rest the design is fine"**, after asking for
validation to be added (her words: *"Form validation are not working like wrong phone number
etc"* and *"Address can't be s few characters"*). Her two remaining answers, verbatim:
**"Non landline, looser"**.

How that is read, so nobody has to guess later:

| ⚠ | Question | Her answer | What it means in the build |
|---|---|---|---|
| **9** | Must the **mobile** field accept a landline or a non-Indian number? | **"Non landline"** | **The strict Indian mobile rule stands as drawn in §14.5**: 10 digits starting 6, 7, 8 or 9, with `+91`, a leading `0` and spaces tolerated and stripped. A landline in **"Your mobile number"** is refused — `011 2345 6789` is rejected on purpose. A foreign `+` number of 8-15 digits is still accepted, as §14.5 recommended; she did not object to that and it was in front of her. **The emergency phone fields are unchanged** — they still take 8-15 digits and a landline is fine there, because the person you ring in an emergency may well have one. Her answer was given to a question asked specifically about the mobile field. |
| **10** | The address minimum, drawn at 10 characters | **"looser"** | **6 characters, not 10.** Claude put the case to her that 10 rejects `Rampur` and `Delhi`, and that for a village address with no street a one-word place name can be the whole truthful answer — rejecting a real address is worse than accepting a lazy one, because HR can ring and ask but a joiner who cannot get past the screen simply stops. **No new town/district field** was added: that was offered as the alternative and "looser" chose the simpler path. The name minimum stays at 2 and relation keeps no minimum. |

**Still to prove before this is called done** (carried into the spec, not settled here):

- The worst case measured **4.0 phone screens** with two error lines showing, against her
  four-screen kill criterion. It only passes four when many fields are wrong at once, and the
  lines clear as each is fixed. **Measure on a real phone with DTC's own tick list before build.**
- The cap refusals at `joiner_public.py:571-575` and `:589-592` still end with
  *"Bring the rest on your first day."* Those words contradict the hard stop and must be rewritten.
- A replaced file must be **deleted, not orphaned** — for the security agent to confirm.
- Whether the Employee form's own mobile field refuses a value this form accepted — not checked.

---

## 16. Surbhi's decisions, 6 Dec 2026 — the three open numbers

She was asked three questions and answered **"Yes to all three"**. These are now fixed
inputs to the spec, not recommendations.

| # | Question | **Her decision** | Where it lands |
|---|---|---|---|
| 1 | `legal_hold` is writable at permlevel 0, so a plain HR User could set or **clear** a legal hold | **Fail closed — HR Manager and above only.** `legal_hold` moves to a permlevel that HR User does not hold | `SEC-5` (01c §SEC-5, C-2 closed) |
| 2a | `save_draft` limit 40 → **120** per joiner per hour | **Yes, 120** | `OPS-14` |
| 2b | `upload_invite_file` limit 20 → **40** per joiner per hour | **Yes, 40** | `OPS-23` |
| 2c | Shrink a photograph in the **browser** before sending, reusing the server's own 1600 px / quality 82 | **Yes.** PDFs untouched; if the browser cannot decode the file, send it as is | `OPS-25` |
| 3 | ALV-588 — a plain HR User can export the whole `Employee` table, both emergency contacts included | **A separate slice, soon. NOT inside 098.** No permission on `Employee` is changed by this slice | [ALV-588](https://alvoraa.youtrack.cloud/issue/ALV-588) |

**C-2 is therefore closed.** Of the five ⚠ compliance items, C-2 is decided; C-3 is
deferred to ALV-588 by her word; C-5 (DTC's stored retention value) still needs a read
of DTC's own settings row and is not a 098 blocker.

**What decision 3 means for this slice's own scope.** 098 must not widen anything on
`Employee`. The second emergency contact field (ask 6) is created at the same permlevel
as Frappe HR's existing `emergency_phone_number`, so it inherits whatever `Employee`
already allows and adds no new exposure of its own. The fact that `Employee` is already
too open is ALV-588's problem, not a reason to hold 098 — but it does mean the spec must
**not** claim that keeping joiner export at HR Manager protects emergency-contact data.
It does not, today.

---

## 17. Ask 8 — the joiner's photograph becomes the Employee's profile photo (6 Dec 2026)

**Her words: "Photo needs to be added to the employee profile photo."** New ask, added
after the design gate. It changes no screen the joiner sees — the photo step already
exists. It changes what happens when HR presses Save on the new `Employee`.

**It is nearly free, and that is proven, not hoped.**

| What is needed | Where it already exists |
|---|---|
| A 512 px, metadata-stripped JPEG of the joiner's face | `joiner_public.py:606-618` already re-encodes a joiner photo through `employee_photo._reencode(blob, employee_photo.STORED_EDGE, employee_photo.STORED_QUALITY)` — the employee module's own constants, *"so a joiner's face and a member of staff's face are one treatment, not two"* |
| Writing `Employee.image` safely | `employee_photo._store` (`:231-245`), `frappe.db.set_value` on `IMAGE_FIELD` (`:54`), `_keep_the_login_in_step` (`:193-208`), `derive_thumbnail` |

**All four steps, in that order. Three of the four is a bug.** `_keep_the_login_in_step`
is not a nicety: without it the next Desk save of that `Employee` raises
`TypeError: a bytes-like object is required, not 'str'`, every time, because ERPNext's
`Employee.update_user()` inserts a `File` with only a `file_url` whenever the linked
`User.user_image` is empty.

**The bytes are copied into a new, Employee-owned `File` row. The joiner's row is not
reused.** Two reasons, both read in source: the joiner's `File` is attached to the
submission and is deleted at the 45-day document clock, so the Employee's picture would
silently vanish; and it carries no `attached_to_field`, so there would be no thumbnail
and no login sync.

**Ask 8 is not blocked by counsel, and it is not ask 7.** Ask 7 (identity documents onto
`Employee`) is blocked on 082-PRIV-1 and 082-PRIV-2, tracked as ALV-585. A profile
photograph is a different thing: it is *meant* to be seen by colleagues, it is already
bounded and stripped, and the employee can take it off themselves
(`employee_photo.remove_my_photo:406`). **Separate stories, no dependency** — dropping
ask 7 unpicks nothing.

**⚠ DECISION for Surbhi, not a blocker.** The joiner uploaded that photograph on a
joining form. Does that amount to agreeing it becomes the picture colleagues see? My
reading is yes in practice, because the employee can remove it and the alternative is
that every new joiner has no picture until they log in and upload one again — the exact
problem slice 078 was built to solve. But the joiner-facing wording on the photo screen
may need one line saying what the picture is for. Her call.

### 17.1 The photo screen's own line — her decision, 6 Dec 2026

**Her word: add one line on the photo screen saying what the picture is for.**

**The line already exists.** `www/joining.html:233` carries it today, under the heading
*"Your photo"*:

> *"This is the picture colleagues will see next to your name on the organisation chart
> once you join. It is not used for anything else — nobody checks your face against it.
> You can skip it and add one later."*

Two things are wrong with it once ask 8 lands:

1. It never says the picture **becomes their staff photo**. That is the thing ask 8 does.
2. *"on the organisation chart"* is too narrow. The 48 px copy (`alvoraa_photo_48`,
   `people_fields.py:241`) is rendered across the portal's people panels, not only the
   chart.

**The agreed wording.** One line, same length, same two reassurances, same way out:

> *"This becomes your staff photo — the picture colleagues see next to your name in the
> portal once you join. It is not used for anything else, and nobody checks your face
> against it. You can skip it and add one later."*

Acceptance criterion: the photo step on the one-page form renders exactly this sentence,
and the `keeps` retention line at `joining.html:279` is **not** changed by it — a
photograph of a face is not a photograph of an identity card, and the two clocks stay as
counsel set them.

### 17.2 The address minimum is 5 — settled 6 Dec 2026

**§15 said 6. It is now 5.** Her words, after being shown that 6 refuses `Delhi`, `Noida`
and `Patna`: **"5 for address, rest agreed."**

| Version | Minimum | First value refused | Why it changed |
|---|---|---|---|
| Prototype v2 (as drawn) | 10 | `Rampur` (6) | Rejected real towns |
| §15, 6 Dec (interim) | 6 | `Delhi` (5) | Still rejected real towns |
| **Settled** | **5** | `Agra` (4) | A real five-letter town must pass |

The prototype still draws 10. That is a **recorded, agreed difference**, not a parity
break — the same standing as the photo sentence in §17.1.

**Also agreed in the same breath ("rest agreed"), so these are closed:**

- **Q4** — only a System Manager can relax a "must send" tick, and a stuck joiner is told
  to ring HR, who usually cannot. Keep the contact line as drawn. HR can still hire
  without the form. Worth its own ticket later; not 098's job.
- **Q15 / D-8** — the photograph is copied at **"Link the employee record"**, not at HR's
  Save, because the prefill fills an unsaved form. All four `employee_photo` steps are
  reused.
- **Q3** — the relabelling ("Second contact: …", "Must send") is covered by her "Rest the
  design is fine". The assumption is confirmed.
