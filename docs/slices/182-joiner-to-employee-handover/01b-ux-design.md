---
slice: 182-joiner-to-employee-handover
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-16
status: draft (v2 awaiting Surbhi)
inputs: [00-counsel-answers-2026-12-16.md, 02-functional-spec.md, 00-requirements-as-given.md, 01-product-brief.md, 01a-ux-opportunities.md, ux-learnings.md]
---

# Slice 182 — UX design: joiner to employee handover

**Prototype v2 (current):** `/Users/mac/hrlocal-data/prototypes/182-joiner-to-employee-handover/prototype-v2.html` (self-contained, opens by double-click). **Not published: I have no artifact tool in this run.** The session that ran me publishes it.
**Prototype v1 (approved 16 Dec, no changes):** `prototype-v1.html`, same folder, published at https://claude.ai/artifact/Cyv7Bs1tmSxETZe7XRdGhY. Kept so the change stays visible.
**Risk tier carried from the brief: 1.** Design only. No production code, no commit, no push.

## 00. What changed in v2, and why (16 Dec 2026)

**Why v2 exists.** Counsel answered Surbhi's two questions on 16 Dec and both answers went against the plan. She accepted both fixes. Three things now need drawing that v1 did not have. Everything else in v1 is **left exactly as she approved it**. Source: `00-counsel-answers-2026-12-16.md`; spec US-20 (AC-108 to AC-116), D-C (AC-121 to AC-125), OQ-1, AC-107.

**Where I looked:** the three documents named above, the v1 prototype source, and `field-checkin.html` lines 864-885. Not checked: any live Desk screen, any phone. The prototype was opened once in headless Chromium at 1200 px and 390 px; no script errors, no page wider than the screen, no button under 44 px on the phone layout.

### The three things drawn

| # | What | Where in the prototype | Source |
|---|---|---|---|
| 1 | **Sent to wrong number**: button, confirm box, result box, failure box | Joiner form state line, second row, right-aligned. Review control "The press fails" and "The sign-in check cannot be read" show the other outcomes | US-20, AC-108 to AC-116 |
| 2 | **Fourth state line**: the starting password expired, with **Issue a new password** | Review control "Starting password expired" | D-C, AC-121 to AC-125 |
| 3 | **OQ-1 decided: the button exists in the not-ready state too**, and both places now say the same thing | Review controls "Username sign-in is off" and "A System Manager has since switched it on" | OQ-1, AC-40, AC-59 |

### The message changed in four ways (every one counsel's or Surbhi's)

1. **The password is a unique random value per worker.** Nothing in the screens changed for HR: HR still copies it. The prototype shows a **fake placeholder** (`SAMPLE-PASSWORD-NOT-REAL`), not anything usable. The real format is the engineer's (`_new_credential()`, spec). I deleted the old placeholder from the prototype source too.
2. **New pair after the first-time step: "After you have set your own password, please delete this message."** Hindi draft: "अपना पासवर्ड बनाने के बाद कृपया यह मैसेज डिलीट कर दें।" (the spec's AC-107 wording).
3. **New pair under "Keep Alvora on your phone": "Do this AFTER you have signed in and the app is open."** Hindi draft: "यह तभी करें जब आप साइन इन करके ऐप खोल चुके हों।" Reason: the sign-in page has no install manifest, so Chrome there offers only a plain shortcut.
4. **Install steps still carry both Chrome on Android and Safari on iPhone, word for word from `field-checkin.html`** (checked again: identical, Hindi and English). Unchanged from v1.

Hindi and English stay **together** in one block (Hindi is not live, ALV-462). The message is now 1,660 characters; the username and password end at character **199** (v1: 1,423 and 186). **Every new Hindi line is a DRAFT for Surbhi to correct. Nothing in Hindi ships until she has read it.** The language switch in the prototype is review scaffolding and does not ship.

### Item 1 in detail: Sent to wrong number

**Where it lives.** On the joiner's form, inside the state line (the box HR already looks at), as a **second row at the bottom, right-aligned**: "Did the message go to the wrong number?" then a small quiet button **Sent to wrong number**. Reasons: (a) HR comes back to this box when they realise; it is where they would look in a panic. (b) It is visible on every state where a password was ever sent, so HR never hunts through a menu. (c) It is **smaller and quieter** than **Issue a new password** and sits on its own row, so it is not pressed by habit. (d) The question in words lets HR recognise their own situation. I rejected the form's "…" menu (hidden in a panic) and a red button (red means "wrong", and HR has not necessarily done wrong).

**Which states show it.** Grey, amber, green **and the new expired line**. This is **wider than AC-114** (S2, S3, S4). I added the expired line because an expired password is still a message that already left with the worker's name, login and app link; counsel says the breach is the sending, not the password. **Not shown** where nothing was sent: "login is not ready" and "no login was made". BA: extend AC-114.

**Before pressing (the confirm, built into the page, not a browser `confirm()`).**
- Title: **"Sent to the wrong number?"**
- First line: **"It happens. Telling us straight away is the right thing to do."** This is on purpose: HR is admitting a mistake. The wording must not punish, or a frightened HR person hides it and the worker is the one who loses.
- Four bullets in plain words say exactly what happens: the old password stops and everyone signed in is signed out; a new password is made; we check whether anyone signed in before the press; **a record is saved for the company's breach report** (time, HR's name, what we found, never a password).
- "You cannot undo this." and "Not sure it went to the wrong number? Press **Go back**. Nothing changes."
- Buttons right-aligned: **Go back**, **Stop the old password**. **Focus lands on Go back, not the action**, so a stray Enter does nothing. (v1's boxes put focus on the main button; this one does not, because it is rare and serious.) I changed the spec's draft button words (M-23: "Cancel" and "Cancel the old password") because two buttons both starting "Cancel" are a mistake waiting to happen.
- I did **not** add a typed word, a tick box or a countdown. Two deliberate steps (the small button, then a box that names its effect) are enough, and anything more is nagging a person already under stress.

**After pressing (the result box).** In this order, top to bottom:
1. **What we found**, in one coloured box with words (never colour alone): "The old password is cancelled." then one of four lines: no sign-in found; a sign-in on {time}, "we cannot tell whether it was Hemant"; a password was chosen on {date}, "…if it was not, Hemant could not sign in. The new password below fixes that"; or "we could not tell… Treat it as if someone did, and report it". It **never says "nobody signed in"** when the check could not be read (AC-110).
2. **What your company needs to do now:** tell the worker, tell the Data Protection Board ("your company makes this report, not Alvora"), write down when you found out. And one line: "This screen does not send those notices." **I did not design the letters** (out of scope).
3. **The record**, in one line, so HR can see it was saved: what it is called, when, by whom, "holds no password".
4. **A short note:** check the number before sending; if you closed this box too soon, **Issue a new password** (that makes another new one).
5. **The new message** in the same box and with the same **Copy message** button as v1. **Close** and **Copy message**, right-aligned. The new password is shown here only; it is not stored.

**If the press fails** (AC-113): "Nothing was changed. The old password still works. … **Do not wait for the button.** If it fails again, write down the time you found out and tell your company's data protection contact now." Buttons: Close, **Try again**.

**Not designed, left for Surbhi:** a permanent line on the form afterwards saying "sent to wrong number on 16 Dec, 15:20". Today the record exists but the form shows the normal grey line again. Cheap to add; not asked for.

### Item 2 in detail: the fourth state line

**"The starting password expired on 23 Dec. Hemant did not choose their own password within 7 days. Issue a new one."** with **Issue a new password** on the right, one line. **Colour: amber, not grey.** The spec (AC-122) said grey; I changed it because the worker cannot get in and HR must act, and grey means "nothing needed". BA and Surbhi to agree. The three lines Surbhi kept (grey, amber "signed in but no password yet", green) are **unchanged**, including the amber middle one. The 7-day rule is **not** told to the worker in the message (OQ-14b, default).

### Item 3 in detail: OQ-1, the button, drawn in both places

**Decision: build the button.** The dialog promised it, so the form must have it. Both screens now say the same: **"The login is not ready. Signing in with a username is switched off for PP Jewellers. Ask a System Manager to switch it on, then press Issue a new password."** The joiner form shows that amber line **with the button** on the right. Pressing it before the switch is on gives a short box ("Signing in with a username is still switched off… Nothing was changed"). Once the switch is on, it makes the login and shows the message. The "no login was made" line (C3, person never signed in) **stays as v1: no button**, because there is nothing to issue a password for.

### The button is renamed: **Issue a new password** (was **Show login message**)

Surbhi's 16 Dec answer: "Show login message becomes issue a fresh password." With a unique password and no stored copy, a message cannot be re-shown; each press makes a new one and **the earlier one stops working**. The word "show" would be false. The box says so: "A new password is made each time you press the button. The earlier one stops working. If you already sent a message, send this one instead." **A risk I designed for:** HR could use this routine button to quietly replace a password after a wrong-number mistake, with no breach record. So the same box says: "Did the first message go to the wrong number? Close this box and press **Sent to wrong number** on the form." **I left the routine button without a confirm step**, as approved in v1: it is the common action and the cost of a stray press is one resend.

### What I changed, and what I left alone

**Changed (only because of the three items):** the joiner form's state box (new second row, fourth line, not-ready line with its button); the button name; the C2 dialog sentence; the message (placeholder, two new pairs); the confirm, result and failure boxes (new).
**Left exactly as approved in v1:** the Employee form (Screen 1); the link dialog and its confirm (Screen 2, K1); the message box and its Copy, Copied and copy-blocked behaviour (Screen 3); the stale-form box (Screen 4's refusal); the three kept state lines; C3; the blue banner (K2); the phone layout and 44 px targets; the message order (values first).
**Subtract pass for v2:** I removed from my own plan a permanent "wrong number reported" line on the form, a typed confirmation, a second place for the button (inside the message box), a "why not use Issue a new password" help page, and any letter text. Kept: nothing extra.

### New questions for Surbhi and the analyst (v2)

| # | Question | Owner |
|---|---|---|
| V2-1 | Agree the wrong-number placement and the confirm wording? | Surbhi |
| V2-2 | Amber (mine) or grey (spec) for the expired line? | Surbhi |
| V2-3 | Show **Sent to wrong number** on the expired line too (mine, wider than AC-114)? | Surbhi, BA |
| V2-4 | Add a permanent "sent to wrong number" line afterwards? Default: no | Surbhi |
| V2-5 | "Your company makes this report, not Alvora" and "the report counts from when you found out": confirm these two sentences match counsel's answer, and say whether the CERT-In clock (OQ-8) needs a line | Counsel, via Surbhi |
| V2-6 | Review the new Hindi: the delete line and the "do this after you have signed in" line | Surbhi |
| V2-7 | After the press, the form shows "Login not used yet" again, with a made-on date that is the original handover. Is that the right date? | BA, engineer |

### For the business analyst (v2): acceptance criteria to add or change

1. The button sits in the state line's second row, in states S2, S3, S4 **and expired**; hidden in "not ready" and "no login". (Extends AC-114.)
2. The confirm box lists the four effects in words, has **Go back** and **Stop the old password**, focus on **Go back**, no browser `confirm()`.
3. The result box shows findings first, then the company's duties, then the one-line record notice, then the new message. A test fails if the words "nobody signed in" appear when the check could not be read.
4. The expired line says the date and "within 7 days", is amber, and has **Issue a new password**; it writes no breach record.
5. The button on the form and in every dialog is **Issue a new password**; the string "Show login message" no longer appears anywhere. The not-ready line has this button; the C3 line has none.
6. The message holds, in this order: values, first-time pair, delete-this-message pair, install heading, "do this after you have signed in" pair, both phones. A test checks the order.
7. No string in any doc or prototype is a usable password.
8. Hindi lines marked DRAFT do not ship before Surbhi has approved them.

---

> **Everything below this line is the v1 design, approved on 16 Dec with no changes. Where v2 overrides it, the v2 section above wins: the button name (now Issue a new password), the three state lines (now four), the placeholder password, and the unused-login expiry (now 7 days; see the next note).**

## 0. The answer first

1. **The message puts the login and password first, written once, with one bilingual label each.** The two values are the same in Hindi and English, so they need no translation. In the sample, the username and password end at **character 186 of 1,423** (measured in the prototype). Everything after them is optional help.
2. **The long part is install steps for two phones in two languages.** They go last, grouped by phone, with the Hindi line and English line side by side. A person finds their phone once, then reads their own language. This halves the headings and numbers against four separate blocks.
3. **A finding that changes the wording, proven by reading Frappe:** the page every joiner lands on asks for **"Old Password", "New Password" and "Confirm New Password"** (`frappe/www/update-password.html` in `a104t-bench`, read 16 Dec 2026). The message must say the Old Password is the starting password. Without that line a nervous joiner is stuck on the first screen.
4. **Two sentences in today's code become false.** `linkEmployeeRecord` ("their joiner sign-in is closed … cannot be undone") and `linkItNow` ("their joiner sign-in is closed") both describe the old behaviour (`alvoraa_joiner_submission.js:275-277`, `:313`, read). They must be rewritten. See §7.
5. **v1 said unused logins do not expire. Superseded on 16 Dec by counsel and Surbhi: they now expire after 7 days (section 00).** *(v1 text follows.)* Unused logins did not expire, so there was no expiry line, state or button anywhere. **She reviews the Hindi herself**, so all Hindi here is a **draft for her to correct**.

Label key: **proven** = I read it or measured it this run. **[ASSUMPTION]** = my guess. **not checked** = I did not look.

## 1. Frame and personas

**One sentence:** an HR Manager at a laptop (sometimes a phone) has just linked a joiner to their employee record and wants one block to paste into WhatsApp; the joiner, often on a cheap Android phone or an iPhone, reads Hindi or English, and must sign in, choose their own password and put the app on their phone without calling HR.

| Persona | In scope | What changes |
|---|---|---|
| **HR Manager** | Yes, the main user | One extra block on a dialog they already use. Joining date is filled. The "Copy message" button works on a phone. |
| **Employee** (the joiner, frontline) | Yes, the reader of the message | Gets a readable login, the starting password, steps for their phone, in their language. |
| **CXO** | No screen | Nothing to see. One fact, for Surbhi: username sign-in is a per-tenant switch (§7, state C2). |
| Line manager | Left out | Not in this moment. |

**One-way rule check:** nothing here degrades the joiner for HR's convenience. HR's gain (one paste) is the joiner's gain too.

## 2. Evidence

- **Read, this run (proven):** `alvoraa_joiner_submission.js` lines 36-58 (banner and buttons), 151-200 (`makeSignIn`, the pattern being replaced: one language, "Copy it with Ctrl+C"), 255-375 (`linkEmployeeRecord`, `linkItNow`); `www/field-checkin.html` 864-885 (the install wording, copied word for word); `frappe/www/update-password.html` and `frappe.utils.copy_to_clipboard` (`utils.js:1087`) in container `a104t-bench`.
- **Not seen in a browser:** the real Desk form. I read the code, then drew Desk's look from memory of Frappe. **Not checked** on any live tenant or any phone. Screens carry no tenant data; all names, ids and the address are **Sample**.
- **Not checked:** what WhatsApp's "Read more" fold position is on a real phone; what Chrome on a given Android phone actually calls its install item; whether Frappe's change-password page works on a 360 px phone; whether the Desk modal traps focus the way I assume.

## 3. Findings on today's screens

| ID | Screen | Finding | Impact | Kind | Size | Severity |
|---|---|---|---|---|---|---|
| E1 | Employee form | Joining date empty; the warning is on a different form (the joiner's) | Medium | Fix | S | P3 |
| L1 | Link dialog | HR picks the Employee they just saved a second time | Medium | Fix | S | P3 |
| L2 | Link warning and result | Both say "their joiner sign-in is closed"; false after this slice | High | Fix | S | **P1** (wrong words about access, on the screen that makes the login) |
| M1 | `makeSignIn` pattern | English only; "Ctrl+C" does not exist on a phone | High | Fix | S | P2 |
| J1 | Joiner form | After linking, nothing says whether the login was used | Medium | New | S | P3 |
| K1 | Link dialog confirm | **Keep:** the name is read back from the Employee row and HR says yes to that name (082-SEC-6). Prefill must not remove it. | | Keep | | |
| K2 | Joiner form banner | **Keep:** the blue joining-date warning stays as agreed. | | Keep | | |

## 4. The hardest problem: what goes in the message, and in what order

**The forces.** WhatsApp is read on a phone, in a hurry. Long messages get folded behind "Read more" (position **not checked**, [recall — verify]). The joiner needs two values first, then one surprising step, then an optional install. The message cannot know the phone or the language. It must carry both.

**Options I weighed.**

| Option | Verdict |
|---|---|
| A. Hindi block, then English block, each with login, password and both phones | The two values appear twice. Longest. An English reader scrolls past all Hindi. **Rejected.** |
| B. **Values once, with bilingual labels; first-time step; then install steps grouped by phone, Hindi and English side by side** | Shortest. Values are first. **Chosen.** |
| C. Two messages: sign-in, then install | Guarantees the fold cannot hide the password, but HR copies and pastes twice. **Kept as the fallback** if the phone test shows the fold falls before the password (§10, E1). Not built. |

**The order, and why.**

| # | Block | Why here |
|---|---|---|
| 1 | Title and "Hello {first name}" | Says what this is, in both languages, in one line. |
| 2 | **Username**, **Password**, **Open** (link) each as label line then value line | The first things the person needs. Value on its own line so it can be selected. No translation needed. Ends at character 186 in the sample. |
| 3 | "Type them exactly as shown above." | The commonest failure is a changed letter. It is a Hindi reader's first fear. Whether a capital first letter is refused is **not checked** (brief Q8). |
| 4 | **First-time step:** a page in English will open; Old Password = the password above; New Password and Confirm New Password = your own | Proven wording from Frappe's page. This is the step most likely to stop a joiner (§8 ⚠ DECISION 2). |
| 5 | "Keep Alvora on your phone" | Optional. A person can use the app in the browser without it. Comes after the work that matters. |
| 6 | **ANDROID (Chrome)**, 3 steps; **iPHONE (Safari)**, 3 steps; Hindi line then English line | The phone names are the same in both languages, so the person finds theirs with one glance. |
| 7 | "For any help, call: {HR name, number}" | Last, where a stuck person looks. Left out if HR has no number. |

**Language order inside each pair:** Hindi first. **[ASSUMPTION]** the frontline reader is the harder audience. The prototype has a switch to see English first. An experiment, not a fact.

**No markup, no emoji.** Plain text pastes the same everywhere. **No blame wording** ("do not share your password"). That reminder belongs after the change, not in this message.

## 5. The message, exactly as sent (sample data)

Hindi marked **DRAFT** is mine and is for Surbhi to correct. Lines marked **REUSED** are copied word for word from `field-checkin.html`.

```
Alvora — आपका नया लॉगिन / Your new login                       DRAFT
नमस्ते / Hello Hemant                                          DRAFT

यूज़रनेम / Username                                             DRAFT
hemant.bhandari4827                    (Sample)

पासवर्ड / Password                                              DRAFT
‹the starting password, from the code›

खोलें / Open                                                    DRAFT
https://ppj.alvoraa.co/hrms-employee   (Sample)

जैसा ऊपर लिखा है, ठीक वैसा ही लिखें।                           DRAFT
Type them exactly as shown above.

पहली बार एक पेज (अंग्रेज़ी में) खुलेगा। “Old Password” में ऊपर वाला
पासवर्ड लिखें। “New Password” और “Confirm New Password” में अपना नया
पासवर्ड लिखें। उसके बाद ऐप खुलेगा।                              DRAFT
The first time, a page in English will open. In “Old Password” type the
password above. In “New Password” and “Confirm New Password” type your own
new password. The app opens after that.

— — —

फ़ोन पर Alvora रखें / Keep Alvora on your phone                  DRAFT

ANDROID (Chrome)
1. Chrome में ऊपर दाईं ओर के तीन बिंदु दबाएँ।                    REUSED
   In Chrome, press the three dots at the top right.
2. “Add to Home screen” या “Install app” दबाएँ।                   REUSED
   Press “Add to Home screen” or “Install app”.
3. “Add” दबाएँ। अब ऐप होम स्क्रीन पर है।                         REUSED
   Press “Add”. The app is now on your home screen.

iPHONE (Safari)
1. Safari में नीचे शेयर बटन दबाएँ (तीर वाला बक्सा)।              REUSED
   In Safari, press the Share button at the bottom (a box with an arrow).
2. नीचे स्क्रॉल करके “Add to Home Screen” दबाएँ।                   REUSED
   Scroll down and press “Add to Home Screen”.
3. “Add” दबाएँ। अब ऐप होम स्क्रीन पर है।                         REUSED
   Press “Add”. The app is now on your home screen.

— — —

किसी भी सहायता के लिए फ़ोन करें: {HR name, number}                       DRAFT
For any help, call: {HR name, number}
```

**Where the values come from:** username, address and HR contact from the code that builds them (the engineer decides how). **The starting password is not written in this document**, because the repo's demo-password check flags it. The prototype holds the real text.
**Length:** 1,423 characters in the sample (measured in the prototype). **Not stated by the field page, added by me:** the name "Alvora" in the heading, which matches the installed app name (`PORTAL_APP_NAME = "Alvora"`, from the scan, read).
**The old joining login:** the message does **not** claim it stops working. Whether it still works is **not checked**. I said "your new login" and nothing more.

**Install steps carry a risk I could not check:** a link tapped inside WhatsApp may open in WhatsApp's own browser, where "Add to Home screen" may be missing. **[recall — verify]** If a phone test shows it, one line goes at the top of each phone block: "Open this link in Chrome / Safari first". See §10, E2.

## 6. Screens

All five are **Desk** screens (Frappe's own look). Rung: **configuration and customisation of existing Desk dialogs** — a field description, a prompt default, two sentences, one dialog body, one button, one dashboard line. No new page, no new DocType. The portal design tokens do not apply to Desk; the prototype uses Desk-like styling and has no dark theme or language switch, because the HR screens are English Desk. (Hindi appears only inside the message.)

Buttons are **right-aligned on one line**, the safe one left of the main one. On a phone they stay on one line and are 44 px high.

### Screen 1 — Employee form, as it opens from the joiner

- **Date of Joining** shows **today** (sample: 16-12-2026; Desk shows each user's own format).
- Help text under the field (J3, a field description): **"Today's date. Change it to their real first working day. A date in the past marks them absent for every day since."**
- **Only** the form opened by "Make their employee record" is prefilled. A plain "New Employee" stays as it is today. **[ASSUMPTION]** the engineer can tell the two apart; the brief says the button opens an unsaved form.
- The blue banner on the **joiner** form stays word for word (K2).

### Screen 2 — Link dialog

1. **"Link the employee record"**, one field, **"Their employee record"**, filled with the record HR just saved, shown as id and name ("HR-EMP-00431 · Hemant Bhandari"). Help: "The record you have just saved for this person. Filled in for you. Change it if it is the wrong one." Buttons: **Cancel**, **Next**.
2. **Confirm** (existing step, wording changed, K1 kept). Title **"Link this invite to Hemant Bhandari?"**. Body keeps the name, id, designation, branch, joining date, photo and document lines. The changed sentence: **"Their joiner sign-in becomes their employee login, with a new username and a starting password. This cannot be undone. Check the name is the right one."** Buttons: **Cancel**, **Link and make their login**. The button names what happens.
- If HR saved nothing, the field is empty, as today.

### Screen 3 — Message box after linking (the heart)

Title **"Hemant Bhandari is now an employee"**, green dot.
Under it, in this order:
1. **"Send this to Hemant on WhatsApp"** and one line: "Hindi and English in one message. Copy it, open WhatsApp, paste."
2. The message in a **read-only box**, 16 px text (no zoom on iPhone), about 15 lines visible, scrolls, resizable. HR can read all of it before sending.
3. A status line, read aloud by a screen reader.
4. **What moved** (existing counts, now below, small): "14 details are now on {name} ({id}). Their joiner sign-in is now their employee login." Photograph and documents lines unchanged.
- **Actions, right-aligned, one line: Close · Copy message.** Focus lands on **Copy message**.
- **After copy:** the button shows a tick and **"Copied"** for four seconds; the status says **"Copied. Now open WhatsApp and paste it."**
- **If the browser refuses:** the whole message is selected and the status says **"Copying did not work here. The message is selected: press Ctrl+C, or on a phone hold and choose Copy."** Nothing is lost.
- **Why the message comes before the counts:** it is the job. **Exception:** a document that did not copy needs HR's action, so the existing amber line stays **above** the message box when it exists. **[ASSUMPTION]** the engineer keeps that order; BA to confirm.

### Screen 4 — "Show login message" on the joiner's form

A button in the form's button row, **visible while the person has not chosen their own password.** It opens the same box with the title **"Login message for Hemant Bhandari"**, the same text, the same Copy. Its note: "Same message as before. It stops being available once they have chosen their own password."
- **Hidden** (not greyed) once they have chosen their own password. **Never shown after that.** The server must refuse too: a stale form gets **"Hemant has already chosen their own password. The starting password no longer works, so there is no message to copy."** and a Close button. The prototype has a button to see it.

### Screen 5 — State line on HR's form

A line under the title on the **joiner's form** (the form that holds the button). **[ASSUMPTION]** that is "HR's form". The Employee form carries nothing (see §9).

| State | Words | Colour and button |
|---|---|---|
| Never used | **"Login not used yet."** Made on 16 Dec. | Grey. **Show login message** |
| Signed in, no own password yet | **"Signed in on 18 Dec, but has not chosen their own password yet."** They may be stuck on the password page. | Amber. **Show login message** |
| Chose own password | **"Signed in on 22 Dec."** They have chosen their own password. | Green. No button |

The middle row is **mine, not Surbhi's.** She asked for two lines. "Signed in" is ambiguous: the lock lets them sign in and sends them to the password page. Without a third state, HR would read "signed in" and think the job is done while the joiner is stuck. This is also the signal the brief wants for decision 2 below. Delete the row if she prefers two. Colour is never the only signal; the words carry it.
**Not checked:** whether the code can tell "signed in" from "chose own password" (last sign-in versus the password date). The BA and engineer confirm.

## 7. States that are not the happy path

| ID | Situation | What HR sees |
|---|---|---|
| C1 | Link works, login made | Screen 3 |
| C2 | **Username sign-in is off for this company** | Amber, `role=alert`: **"The login is not ready. Signing in with a username is switched off for {company}, so the username would not work. Ask a System Manager to switch it on. Then press Show login message on the joining form."** No message is shown. Counts still shown. **⚠ the brief's default (Q5) is that the link still happens.** What state the account is left in is the engineer's call. |
| C3 | **The person never signed in to the joining form** | Amber: **"No login was made. {First name} never signed in to the joining form, so there is no login to hand over. The employee record is saved. A login for them has to be made another way."** The joiner form shows "No login was made for this person." Brief Q6 default. "Another way" has no designed route: **⚠ BA**. |
| C4 | Copy refused | Screen 3 fallback |
| C5 | Dialog closed before copying | Press **Show login message** (Screen 4). This is why J6 exists. |
| C6 | A name in Devanagari only | Username stem fallback is the engineer's (brief §17). The message shows whatever username is made. **Not drawn.** |
| C7 | Slow or failed server call | Existing `freeze` and Frappe's error. **Not redesigned.** |
| C8 | A very long name | The title wraps. Checked at 390 px in the prototype. |

## 8. ⚠ Decisions

**⚠ DECISION 1 — Unused-login expiry: SETTLED in v1, REVERSED later the same day (7-day expiry, section 00).** The paragraph below is the v1 position, kept for the record. Surbhi, 16 Dec: "leave it working." No expiry, countdown, "valid until" line or "stops working" wording appears anywhere. I had drawn an expiry slot and removed it. What still reduces the risk stays: random digits in the username and the "Login not used yet" line. Residual risk (a colleague guessing the login first and locking the joiner out) belongs to the security engineer to record with an owner. **Owner: `hrms-security-privacy-engineer`. Not re-proposed.**

**⚠ DECISION 2 — Frappe's change-password page.** English, Frappe's logo, "Back to sign in", and it is **the first screen every joiner sees** (proven).
- **Default (PM): a named follow-up, not this slice.** In this slice the message carries the fix: one pair of lines names the three real labels (§5).
- **Conflict:** the Hindi-first joiner meets an English page. Priority ladder: the person's outcome, then simplicity.
- **Options:** (a) follow-up, with the message as a patch (recommended); (b) restyle the page in this slice, about as large as the whole slice (brief §8).
- **Who is affected:** every joiner. **Risk if it waits:** a joiner stuck on a page they cannot read. HR will see it in the amber state line, which is why that row earns its place.
- **Change without a redraw:** if the follow-up lands, delete the first-time pair in the message. The rest does not move.
- **Also not checked:** Frappe's page says "Use minimum of 8 characters (case sensitive) with at least one number or special character" in English. A weak new password gets an English refusal. Test it. **Owner: Surbhi; `hrms-product-manager` if it moves into this slice.**

**⚠ DECISION 3 — Who reviews the Hindi: SETTLED.** Surbhi reviews it herself before any real person receives it. **Every Hindi line above marked DRAFT is a draft for her to correct, not approved copy.** The prototype says so on screen. The message is built from one table of strings in the prototype (`buildMessage`), so her corrections change text only. **No Hindi ships until she has read it.** The REUSED install lines come from a page already in use; her review still covers them in this new place.

**⚠ DECISION 4 (small, mine) — state line on the Employee form too?** I put it on the joiner form only. HR who opens the Employee later will not see it. Default: not in this slice. **Owner: Surbhi.**

## 9. Not in this slice (for Surbhi to choose from)

- A banner on the saved Employee form that takes HR back to the joiner form. (The prefill removes the retyping, which is the real pain.)
- Showing the state line on the Employee form.
- Any list of "logins not used yet" across the company.
- A "Copy sign-in only" second button (the fallback C in §4).
- A language setting, English-first switch, or SMS or email delivery.
- The tenant-wide username backfill (slice 182).

## 10. Experiments

| ID | Test | Why |
|---|---|---|
| E1 | Send the real draft to one cheap Android phone and one iPhone. Note where WhatsApp folds it. | If the fold is before character 186, build option C. |
| E2 | Tap the link inside WhatsApp on both phones. Does "Add to Home screen" appear there? | May need a line "open in Chrome or Safari first". |
| E3 | Type the username with a capital first letter on a real Android keyboard. | Brief Q8. |
| E4 | Hindi first versus English first, with five joiners. | The Hindi-first assumption. |

## 11. Checks

**Heuristics.** Visibility of status: state line and "Copied". Match with the real world: the labels in the message are Frappe's real labels. Error prevention: the name is confirmed before the irreversible step; prefilled, not auto-linked. Recognition over recall: the message can be re-opened. Consistency: one word for the login ("login") throughout; "sign in" for the act.

**Persona walkthrough.** HR before: about 9 steps and a second typing of the Employee; after: save, open the joiner form, Link (prefilled), Next, Link, Copy, paste. Joiner: tap the link, type two values, type three password boxes, optionally install.

**Frontline bar:** two minutes on a phone is **plausible, not tested** (E1 to E4).

**WCAG 2.2 AA (Desk modals not checked in this version of Frappe).** The box has a label. The status line is `role=status`. Focus moves to Copy, Escape closes. Targets are 44 px on a phone; 24 px on a laptop. Colour is never alone. Text is 16 px in the box and not below 12 px on a phone.

**Privacy.** The username and starting password are visible to HR users who can open the joiner form, the same people who made the login. The password is never shown after the person chooses their own. The message sits in HR's clipboard and in WhatsApp; that is Surbhi's accepted route. **Ask the security engineer (not designed here):** is "who opened the login message, and when" logged without the password?

**Refusals.** None crept in. No monitoring, no AI, no dark pattern.

**Red-team.** A joiner new to phones: values on their own lines, "exactly as shown". HR in a hurry: one button. Network drops: Desk's own errors, not redesigned. A stale form: refused in words. Someone else types the login first: accepted residual risk (decision 1).

**Subtract pass.** Removed: the expiry slot and expired state; a "change the message language" setting; a "Hindi reviewed" badge in the product (the gate is Surbhi's reading, not a screen); a banner on the Employee form. Left: the amber middle state line, labelled as mine.

## 12. For the business analyst: acceptance criteria to write

1. Employee opened from the joiner has Date of Joining = today and the help text of Screen 1; a normal new Employee does not.
2. The link prompt opens with the just-saved Employee filled in; the name is read back before the irreversible step.
3. Both old sentences "their joiner sign-in is closed" are replaced (L2).
4. The result dialog shows the message, in the §4 order, with values first. A test fails if the username or password is not before the first install step.
5. The message holds the install steps for **both** phones, in **both** languages, taken from `field-checkin.html`, and the three real change-password labels.
6. **Copy message** copies the exact text shown; the refused-copy fallback selects it.
7. **Show login message** appears only while the person has not chosen their own password, on the server as well as the browser; a stale press gets the refusal in words.
8. The state line has the states of Screen 5. Needs the BA to confirm what data separates "signed in" from "chose own password".
9. C2 and C3 show their words. **No expiry, countdown or "valid until" text anywhere** (a test searches the strings).
10. No Hindi string ships until Surbhi has approved it.
11. The password is never written into a log, a job argument or a doc.

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| 1 | Change-password page: follow-up (default) or in this slice? | Surbhi | message first-time lines, slice size |
| 2 | State line also on the Employee form? Default no. | Surbhi | Screen 5 |
| 3 | Keep the amber middle state? | Surbhi | Screen 5 |
| 4 | Can the code tell "signed in" from "chose own password"? | `hrms-business-analyst`, engineer | Screen 5 |
| 5 | C3: what is "another way" for a joiner who never signed in? | BA | C3 words |
| 6 | Is the amber document alert kept above the message box? | BA | Screen 3 order |
| 7 | Log who opened the login message, without the password? | `hrms-security-privacy-engineer` | audit |
| 8 | E1 to E4 phone tests. | Surbhi or the engineer, on real phones | the final wording |

## Assumptions

- `[ASSUMPTION]` Hindi first inside each pair.
- `[ASSUMPTION]` "HR's form" means the joiner submission form.
- `[ASSUMPTION]` Only the joiner-opened Employee form is prefilled.
- `[ASSUMPTION]` Desk's styling in the prototype is close enough to react to the flow; real Desk was not opened.
- `[ASSUMPTION]` Chrome on Android offers "Add to Home screen" or "Install app", as the field page already says. Not checked on a phone.

## Handoff note

For the business analyst: the order of the message is the design, so test that order, not just that the words exist. Two old sentences in `alvoraa_joiner_submission.js` become false and must change. The Hindi is the designer's draft and Surbhi reads it before it ships; do not treat any Hindi string as approved, and do not add an expiry. I did not disagree with the brief. One thing I added that was not asked for: the amber middle state line, labelled as mine. The prototype is not published (no artifact tool in this run).
