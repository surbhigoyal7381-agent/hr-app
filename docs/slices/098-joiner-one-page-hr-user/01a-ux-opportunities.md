---
slice: 098-joiner-one-page-hr-user
artifact: 01a-ux-opportunities
author: hrms-ux-designer
date: 2026-12-06
status: draft - for the product manager and Surbhi
mode: opportunities scan (no prototype, no code changed)
risk tier: 1 for asks 1 and 7 (permissions, personal data); 2 for the form; 3 for wording
inputs: Surbhi's request of 5 Dec 2026; ux-learnings.md; the joiner code, read at dev 54218858
---

# 098 - Joiner form on one page, run by an HR User

## 0. Read this first

**What I read:** `/Users/mac/hr-app`, branch `dev`, commit `54218858`. Source only.
**What I did not do:** I did not sign in, did not capture a screen, did not run a test.
The bench (`hrlocal-bench`) is up, but a joiner login needs a made sign-in and I did not
make one. Every statement about a screen below is "read in code", not "seen". Phone sizes
are worked out from the CSS, not measured.

**Six things Surbhi should know before reading the rest:**

1. **The second emergency contact is already built (ALV-495, 28 Nov 2026).** It is on
   `origin/dev` and `origin/main`. Ask 6 needs a check, not a build. See 3.6.
2. **"Convert the documents when I click Make a new employee record" cannot work at that
   click.** At that click there is no Employee record yet, only an unsaved form. The move
   would have to happen at the *link* step. It is also a privacy decision that was
   deliberately refused on 4 Nov 2026. See 3.7. **Needs Surbhi, security and counsel.**
3. **Removing "bring it on day one" turns every required document into a hard stop.**
   Counsel ruled Aadhaar must be voluntary and alternative IDs accepted. If HR marks Aadhaar
   as must-fill-in, a joiner without it can never send the form. See 3.4. **Compliance
   decision.**
4. **There is no Back button anywhere on the joiner form.** Not on any of the five cards.
   When Send is refused, the error sits on the last card and the fields to fix are two
   cards away with no way to reach them. This is the real cause of "a lot of navigation".
5. **The browser checks nothing.** All checking happens on the server, at Send, after the
   joiner has been through five cards. That is why nobody can tell what is blocking them.
6. **"HR User" cannot do any of this today.** Invite, cancel, export and purge are refused
   for anyone who is not HR Manager or System Manager. The doctype gives HR User read only.

---

## 1. Frame

**Who:** an HR User at DTC, and a new starter (often frontline, on a shared Android phone,
patchy 3G, possibly Hindi or Punjabi first).
**When:** the days before the first day of work.
**Job:** HR gets a complete, correct record without retyping; the starter sends it in one
sitting without ringing anyone.
**Personas in scope:** HR User (new), HR Manager, Employee-joiner. CXO is in scope only as
"nothing changes". The line manager is not touched.

---

## 2. The product today - read in code

### 2.1 What the joiner sees (`www/joining.html`, 722 lines, one HTML file)

Six cards. The page shows one at a time with `show(id)` (line 346). There is no URL change
and no history entry, so the phone's Back button leaves the page.

| # | Card | id | What it asks | Button | Line |
|---|---|---|---|---|---|
| 1 | Before your first day (the notice) | `j0` | nothing; the employer's notice and the two retention clocks | Start | 177-189 |
| 2 | Your details | `j1` | up to **10** text fields (name always, plus up to 9 HR ticked) | Next | 194-202 |
| 3 | Your documents | `j2` | one block per document type, **3 buttons each**; card is skipped when HR asked for none | Next | 207-229 |
| 4 | Your photo | `j3` | optional photo, 3 buttons | Skip this / Next | 231-242 |
| 5 | Check and send | `j4` | a read-only summary of everything | Send to DTC | 244-250 |
| 6 | Thank you | `j5` | nothing | none | 254-260 |

So: **5 screens to get through (4 when no documents are asked), a 6th that is a dead end.**
Minimum taps for a joiner who has everything: Start, Next, Next, Skip this, Send = **5**.

The "steps" list (`j1-steps`, line 197) shows **two** rows, Details and Documents. The
photo and the check card are not in it. So the joiner is told there are two steps and then
meets five.

Fields that can appear (`LABELS`, lines 322-333): name, mobile, email, address, emergency
contact name / relation / phone, and the three second-contact fields. Which are asked, and
which are marked "Needed", is HR's tick in People settings (`alvoraa_joiner_fields`,
`alvoraa_joiner_required_fields`). The document list is HR's tick too
(`alvoraa_joiner_document_types`, `alvoraa_joiner_required_documents`,
`joiner_public.py:70-79`).

### 2.2 What HR does today (`public/js/alvoraa_joiner_submission.js`, 314 lines - Desk)

Four places, in this order:

1. **New Alvoraa Joiner Submission** (Desk form): type name, type "Signs in with", Save.
2. **Make the sign-in**: a dialog shows the one-time password; HR copies a message by hand.
3. After the joiner sends: open the row, **Make their employee record**. A new, unsaved
   **Employee** form opens, prefilled. HR types the joining date and the rest, and saves.
4. Go back to the submission, **Link the employee record**: a prompt asks HR to find the
   Employee, then a second confirmation names the person, then a result message.

That is 3 different Desk screens, 2 dialogs and 1 confirm, and HR has to remember to go back
to step 4. If HR forgets, the row stays "Submitted" and the joiner's sign-in stays open.
(Read in code: the link is what closes the sign-in; see the `link_the_employee` docstring in `joiner_to_employee.py`.)

### 2.3 Who may do what today

| Action | Rule | Where |
|---|---|---|
| Invite (Make the sign-in), cancel, export, purge, counts | `HR_ROLES = ("HR Manager", "System Manager")` | `joiner_invite.py:78, 151-158`; `joiner_housekeeping.py:374` |
| Doctype rights | System Manager: all; **HR Manager: read, write, create**; **HR User: read only** | `alvoraa_joiner_submission.json` permissions |
| Make their employee record (prefill) | `create` on Employee, `read` on the row | `joiner_to_employee.py` |
| Link the employee record | `write` on the row | `joiner_to_employee.py` |
| Employee doctype, stock ERPNext | HR User: read, write, create, delete | `erpnext/setup/doctype/employee/employee.json`, read on `hrlocal-bench` |

So an HR User *could* already open the prefilled Employee form. They are stopped at
inviting and at linking. Two gates, one constant and one permission row.

---

## 3. Surbhi's seven asks, one by one

For each: what exists, what is missing, and the cheapest rung (`no-over-engineering.md`).

### 3.1 Ask 1 - an HR User runs it end to end

**Missing:** the role list and the permission row. Nothing else.
**Rung:** configuration plus one constant. Not a new role, not a new doctype.
**What widening costs (this is why it is Tier 1):**

- `make_sign_in` ends with `user.insert(ignore_permissions=True)` (`joiner_invite.py`, `make_sign_in`).
  The only guard before it is `_require_hr()`. Widening the role list lets an HR User create
  a login with a password. That is the intent, but it should be said out loud.
- **Export and purge are rights requests**, and counsel wanted unmasked exports kept to
  super-admins (31 Oct rulings). Today's export is masked and logged
  (`joiner_invite.py:756-831`). I recommend HR User gets invite, view, make employee, link
  and cancel, and **export and purge stay with HR Manager**.
- **Not checked:** whether DTC's own hand-made field locks on Employee (memory note
  `dtc-handmade-permlevel-rows`) stop an HR User saving the prefilled Employee form.
  Someone must try it as an HR User on a copy before this is called done.
- **Not checked:** which role DTC's HR staff actually hold.

⚠ DECISION 1 - which buttons does an HR User get? Recommendation above. Owner: Surbhi, with
`hrms-security-privacy-engineer`.

### 3.2 Ask 2 - show all the validation messages clearly

**Where messages appear today:**

- On the details and documents cards: **none.** "Next" on details only saves the draft
  (`$("to-docs")` handler, line 680-683, calls `keep()` and moves on). It does not look at
  which fields are Needed. The legend "Anything marked Needed has to be filled in before you
  can send the form" (line 284) is the only hint, and a "Needed" chip on the label.
- At Send: one server sentence in `#j4-err`, on the **last** card. The code:
  > "Not sent yet. These still need an answer: {0}. Nothing has been sent and you are still
  > signed in - fill them in and press Send again." (`joiner_public.py:452-455`)

  `{0}` is a comma list of labels. It is shown above a summary list, and the fields it names
  are two cards back. There is no link, no highlight, no Back button.
- The page says on purpose that the browser never decides: "THE SERVER DECIDES WHAT IS
  MISSING" (line 693). That is sound for security. But the page already receives the
  `required` flag for every field and every document from the server
  (`_fields_for_the_page`, `_document_types`), so showing the same list early costs no new
  endpoint. The server stays the final judge.

**Two real defects found on the way:**

- **UX-D1.** `_LABELS` (`joiner_public.py:518-526`) has seven names. It has **none of the
  three second-contact fields.** `_label_for` falls back to the raw name
  (`_LABELS.get(tick, tick)`), so if HR marks the second contact "must fill in", the joiner
  is told to fill in `alvoraa_second_relation`. Inferred from the code; I did not run it.
  Same shape as the "word map fixed in one function and not the other" anti-pattern (OCS5).
- **UX-D2.** The error is worded for the whole form, but on a document it says only the
  document's name, with no "send a photo" hint.

**Opportunity:** show what is missing **on the page, beside the button, and next to the
field**, before Send is pressed (see 3.3). Words in English and Hindi both come through the
existing `_()` path (the strings are already server-translated, line 271).

### 3.3 Ask 3 - Send visible while blocked, with the reasons next to it

**What the button does today:** it is never disabled for a validation reason. It exists
only on card 5. It is disabled only while a request is in flight (lines 691, 699, 708). On a
missing answer the **server throws on click** and the page prints the sentence above. So
today: *not hidden, not disabled, throws on click.*

**Proposal (recommendation):**

- Send is always on screen on the one page, in a fixed bar at the bottom on a phone. The
  pattern is already in our own learnings: "consent tick and Agree in a fixed bottom bar ...
  Agree never greyed (unticked -> the error and focus move)" (Slice 013 M3 redesign).
- While anything is missing it looks muted, uses **`aria-disabled="true"`, not `disabled`**,
  and stays tappable. A real `disabled` button cannot be focused and says nothing to a
  screen reader or a thumb. Tapping it moves focus to the first missing field.
- Right above it, a short plain list: "Still needed: Your mobile number, Aadhaar card". Each
  item is a link to its field. Colour is never the only signal: the words say it, and the
  field gets a text line "Needed - add this to send".
- When nothing is missing the list reads "Everything needed is in" and the button is full
  strength: "Send to DTC".

Rung: new code in the one page (about the size of the existing `typed()` and `toCheck()`
functions). No new component library. Frappe UI is not used on this page by design
(standalone, inline assets - OPS-44, lines 111-116), so the "standard component" here is the
page's own CSS.

### 3.4 Ask 4 - remove "submit the document later on day 1"

**Where it lives (all counted):**

| Piece | File and line |
|---|---|
| The third button "I will bring it on my first day" | `joining.html:576-577` (`data-bring`), words at 297, `S.bring` |
| The browser's `BRING` list | `joining.html:341, 427, 601, 627, 697` |
| The send argument `bringing` | `joiner_public.py:415-446` |
| The stored column `bring_on_day_one` | doctype json line 158; erased at `alvoraa_joiner_submission.py:170` |
| Counts as a valid answer | `what_is_still_needed`, `joiner_public.py:491-497` |
| Shown on the thank-you card and the summary | `joining.html:667-671`, 653-655 |
| Read back to the joiner on return | `joiner_public.py:280` |
| In HR's export | `joiner_invite.py:787` |

**What removing it breaks:** nothing is lost for data (the column can stay, existing rows
keep it). What changes is the rule: **a document HR marked "must fill in" can only be
answered by uploading it.**

**The risk is the person, not the code.** A frontline starter may have no scanner and no
copy to hand. Today the third button was the answer for them. Counsel's ruling (31 Oct): an
Aadhaar must be **voluntary and alternative IDs accepted**. If HR ticks Aadhaar as "must fill
in" and the bring-later button is gone, a joiner without it is stuck on a "Needed" chip until
the sign-in expires. Leaving them with only "ring HR" is poor.

**Smallest safe version (recommendation):**

- Remove the third button and the `bringing` path.
- Keep a document that is **not** marked must-fill-in skippable by simply not uploading it
  (already true).
- Beside a blocked required document, one sentence with HR's contact, which the page already
  holds (`contactWords()`): "Cannot find it? Ring {HR contact}. They can help."
- In People settings, **warn when Aadhaar is marked must-fill-in** (same place as the
  existing sensitive-type warning, slice 079).
- Keep uploads open after Send for documents that were not required ("Documents stay open
  after Send", `joiner_public.py` docstring, decision 4a). That is not "later on day 1"; it
  is the same form, still open.

⚠ DECISION 2 / ⚠ COMPLIANCE - may a required identity document be a hard stop? Options:
(a) as above, with the warning and the HR contact line; (b) also allow HR to mark a
"required" document as "one of these" (more build, I do not recommend it now). Owner:
Surbhi, then counsel on the Aadhaar wording. **Do not build until answered.**

### 3.5 Ask 5 - one page, and "a lot of navigation"

**Counted, not claimed.** Joiner: 5 cards to cross (4 when no documents) and no way back,
plus a 6th dead end. HR: 3 Desk screens, 2 dialogs, 1 confirm.

⚠ QUESTION for Surbhi: which navigation did she mean - the joiner's form, HR's trip between
the submission and the Employee form, or both? I have scoped both. If it is only the joiner's
form, 3.8 can be dropped.

**One page for the joiner. What it costs and what it saves:**

*Saves:*
- Taps: 5 become 1 Start + 1 Send (plus the notice, see below).
- The "no Back" problem disappears: the error and the field are on the same scroll.
- The stepper that lists 2 of 5 steps is no longer needed (delete it).
- The "Check and send" card, a read-only copy of what was just typed, becomes unnecessary,
  because the person is looking at the answers (delete it).

*Costs:*
- **Length on a phone.** From the CSS: a field is about 110 px (label, hint, 48 px input);
  each document block is about 220 px (title plus three 48 px buttons stacked, 10 px apart,
  because `.row3` is one column below 560 px, lines 77-79, 92). With 10 fields and 4
  documents that is about 2,000 px, plus photo and the bar: roughly **2,300-3,000 px at 390 px
  wide, about 3-4 screens of scrolling.** Inferred from CSS, not measured. DTC's real list is
  not known: ticks are per tenant and I did not read DTC's settings. **Measure it on a phone
  before design is called done.**
- **Nothing saves between cards any more.** Today `keep()` posts the draft at "Next"
  (line 680-683). On one page there is no "Next", so a dropped connection on a long page
  loses typing. The page needs to save quietly when a field loses focus, and say "Saved"
  in words. Uploads already post one by one (`sendFile`, line 588), so they are safe. This is
  the one genuine extra in the one-page design, and it uses the existing `save_draft`
  endpoint. NFR budget (reliability on frontline networks) is why it is not optional.
- **Page weight does not change.** All six cards are already in the one HTML file, shown and
  hidden by script. One page changes layout, not bytes. Inferred from reading; not measured.
- The 48 px targets, 16 px text and 420 px width already on this page stay (lines 60-68,
  `nfr-budget.md` frontline rules).

**The notice.** Counsel's ruling 6 puts the employer's notice **first, before any input**
(comment at lines 173-176). I recommend the notice stays its own first screen with Start. It
asks nothing, so it is not one of the "multiple pages" Surbhi means, and putting 600 words of
notice above 10 fields on a phone makes the form look longer than it is.

⚠ DECISION 3 - notice stays as a screen before the one page (recommended), or sits at the
top of the page. Owner: Surbhi. Counsel's rule is met both ways.

**Photo:** keep it, optional, as a small block at the bottom of the same page. Do not drop
it. It is the only thing the joiner is told is optional that is not.

### 3.6 Ask 6 - second emergency contact as a custom field, copied across

**Verified in code:**

- The three Employee custom fields exist: `alvoraa_second_person_to_be_contacted`,
  `alvoraa_second_relation`, `alvoraa_second_emergency_phone_number`
  (`second_emergency_contact.py`, ALV-495).
- They are in the joiner row (`second_emergency_*` columns) and mapped in `COLUMN_FOR_TICK`
  (`alvoraa_joiner_submission.py:82-84`), so the prefill reads them back to the Employee
  form (`joiner_to_employee.py`, inverts the map, so no second list).
- HR chooses them with the same picker tick as every other field. "If selected by HR" is
  already how it works. They are optional unless HR also ticks must-fill-in.
- Commit `3ac90381`, 28 Nov 2026, is on `origin/dev` and `origin/main`.

**Not checked:** I did not run `test_second_emergency_contact_495.py` or the 082 test, and I
did not do it end to end on the bench. **The only change I would make is UX-D1 above** (the
missing labels in the error), and a stale line in the prefill docstring that still says
"seven values". Everything else for ask 6 is a verification step.

### 3.7 Ask 7 - documents become attachments on the new employee

**It is built the other way on purpose.** `joiner_to_employee.py` says, in its own header,
"What is deliberately NOT here: the document move", citing 082-PRIV-1 (who can read an
Employee file) and 082-PRIV-2 (no retention answer), "out of scope on Surbhi's word, 4
November 2026". 082's own privacy file calls the count of Employee readers "a gate, not code"
(`docs/slices/082-joiner-to-employee/01c`, line 291).

**Why it cannot be "on clicking Make a new employee record":**

- That click opens an **unsaved** form (`frappe.new_doc("Employee", ...)`). Nothing exists to
  attach to until HR saves it with a joining date. The prefill "never writes"
  (`joiner_to_employee.py` header).
- The only moment both records exist is `link_the_employee`, which already runs as one
  all-or-nothing step (082-SEC-5). If documents move, it belongs there.

**What the move puts at risk (Tier 1):**

| Risk | Where it comes from |
|---|---|
| Anyone with read on the parent Employee can open the file | Frappe's private-file gate; 082 attack row A1 |
| Retention: the joiner clock deletes ID photos in 45 days for people who did not join; an employee file has its own clock | `joiner_housekeeping.py`; memory `joiner-retention-180-45`, counsel 24 Nov (5 years) |
| **Aadhaar is not masked on the uploaded image.** The form only asks the joiner to use UIDAI's masked copy (`joining.html:210-226`: "we do not mask, we do not check") | counsel ruling: first 8 digits masked. A move multiplies copies of an unmasked card |
| A wrong link sends someone's ID to the wrong Employee | 082-SEC-6, already guarded by the name check |

⚠ DECISION 4 / ⚠ COMPLIANCE - move documents onto the employee at link time? If yes, it
needs: the reader count (082-PRIV-1), a retention answer for the Employee copy, a decision on
Aadhaar, and a test that the move is all-or-nothing. Options: (a) not now - leave as today
and show the HR a plain "documents stay on the invite, download them" line (already there,
`alvoraa_joiner_submission.js`, `linkItNow`); (b) move only non-identity types at link time
(smallest, lowest risk, partial); (c) move all. **I recommend (b) as the first step if she
wants it, and (c) only after the reader count and counsel.** Owner: Surbhi; security; counsel.
Rung: new code in `link_the_employee` plus an `Employee Document` or `File` row; no new
DocType.

### 3.8 The HR trip - not asked in so many words, but "navigation"

If Surbhi's "a lot of navigation" includes HR, the biggest saver is the manual Link step.
After HR saves the Employee, the client already knows which submission it came from. It could
link by itself (client script on Employee after save, calling `link_the_employee` with the
saved name) with the confirmation showing the name once. That removes the "go back and find
the person again" trip and the risk of a forgotten link, and it removes the wrong-person
risk, because the Employee is the one just made from this prefill. Rung: customisation, a
client script. The link is terminal, so it still needs one confirm.

⚠ DECISION 5 - auto-link after the Employee is saved, with one confirm? Recommend yes, but
only after she answers the navigation question in 3.5, since it changes a guard that was
added on purpose (082-SEC-6).

---

## 4. How whole products handle this

**Honest limit:** this is from search summaries and help pages read on 6 Dec 2026. I saw no
product screenshots and have no trial accounts. Nothing here is "seen". Nothing about
required-field messages or button states in any competitor could be found, so I cannot say
how any of them handle ask 3.

| Product | What the sources say (read, 6 Dec 2026) | What it means here |
|---|---|---|
| **Keka** | Candidates reach a limited portal by emailed link, from a mobile browser. Admin picks documents to collect. HR can **upload on the candidate's behalf**; the window lists uploaded and pending documents, with a **Remind** option. Uploads go to approvers as inbox items. Preboarding was moved from Keka Hire into the HR portal; older help pages may describe the old flow. Upload fails if the file type or size is blocked. ([Keka help](https://help.keka.com/hc/en-us/articles/39946627677585-How-to-collect-required-documents-during-candidate-s-preboarding)) | HR sees "uploaded / pending" in one place. Our HR sees a Desk row with a count. Idea, not for this slice. |
| **Zoho People** | Candidate onboarding records; **Convert to employee** offers "Invite user", "Add user directly" or "Employee profiles", with a **Map Form Fields** step. Date of joining is mandatory to start. Bulk file upload by zip. ([Zoho help](https://help.zoho.com/portal/en/kb/people/administrator-guide/onboarding-service/articles/candidate-onboarding-flow)) | Conversion is one action with field mapping. Ours is three screens and no mapping UI. Mapping UI is not worth copying; our map is one dict. |
| **greytHR** | Employee gets a welcome email and a link; a form with sections (personal, previous employment, accounts and statutory, family, nomination); documents attached after personal details; a **summary page at the end**; HR reviews and validates. ([greytHR help](https://www.greythr.com/help-admin/employee-settings/configure-employee-onboarding-form/)) | Same shape as our five cards. A summary at the end is the pattern we would be removing. I found no source on how it explains missing fields. |
| **Darwinbox** | Admin starts onboarding from a template per grade; blogs name digital document submission, OCR and e-sign as must-haves. No source I found says how the candidate form is laid out or how a missing answer is shown. ([Darwinbox blog](https://blog.darwinbox.com/seven-must-have-features-for-employee-onboarding-software)) | No evidence either way for one page versus steps. |

`[recall - verify]`: all four are multi-section or multi-step forms with progress, and
some mark mandatory fields with an asterisk. I could not confirm any of that this session.

**What the benchmark does *not* tell us:** whether any competitor shows the Send button
while blocked. The ask comes from Surbhi's own reading of our form, and the in-house pattern
(013 bottom bar) is better evidence than a competitor would be.

**Do not copy:**
- **Keka's Remind and "upload on behalf".** Good for HR convenience, but "on behalf" lets HR
  put a document into someone else's record. Wait until there is a real case and a log.
- **Zoho's field-mapping screen.** A new settings screen for a map that has nine rows and one
  author. Banned list, `no-over-engineering.md` section 2.
- **A progress ring or step wizard.** The one-page design removes the thing it would explain.
- **OCR on ID documents.** It is AI reading identity cards, and the Aadhaar and masking rules
  have not been settled.

---

## 5. Persona by persona

| Persona | Idea | Job it serves | Evidence | Size |
|---|---|---|---|---|
| **Employee-joiner (frontline)** | One scrolling page: details, documents, optional photo, Send bar | Finish on a phone in one sitting | 5 cards and no Back today (2.1) | M |
| Employee-joiner | "Still needed: ..." list above Send, each item a link to the field; tap on a muted Send jumps to the first one | Know what blocks them | Server sentence on the last card only (3.2) | S |
| Employee-joiner | Quiet autosave on leaving a field, "Saved" in words | Not lose typing when the signal drops | Draft saved only at Next today (3.5) | S |
| Employee-joiner | "Cannot find it? Ring {HR contact}" beside a required document | No dead end once bring-later goes | 3.4 | S |
| Employee-joiner | Fix the raw field names in the server sentence (UX-D1) | Plain words | `_LABELS` has 7 of 10 | S |
| **HR User** | Invite, view, make employee, link, cancel; no new screen | Do the whole job without HR Manager | 2.3 | S (config + 1 constant) |
| HR User | One clear message in Desk when they are refused (today the refusal is `refuse(... "079-SEC-1")`) | Know why, not just "no" | `_require_hr` | S |
| **HR Manager** | Keeps export and purge (rights requests); sees who sent / who is stuck | Answer a candidate's rights request | counsel 8 and 9 | none |
| HR Manager | Warn in People settings when Aadhaar is marked must-fill-in | Avoid a trap for the joiner | counsel: voluntary | S |
| **CXO / owner** | Nothing. One-page form and role change add no number to any CXO screen | Not touched | `product-context` | none |

**One-way rule check:** the HR User gain (fewer steps, fewer roles needed) does not degrade
the joiner's experience; the joiner gets a shorter path. Removing bring-later is the one place
where HR's convenience (complete files) and the joiner's (a person without the document)
pull apart. That is why it is a decision, not a default.

---

## 6. Findings table (current screens, read in code)

| ID | Where | Finding | Impact | Kind | Size | Severity |
|---|---|---|---|---|---|---|
| J1 | Joiner form | No Back control on any card; the browser's Back leaves the page | High | Fix | S | P2 |
| J2 | Joiner form | Nothing is checked until Send; the "Needed" rule is a chip and one legend | High | Fix | M | P2 |
| J3 | Joiner form | Send error is on the last card, the fields it names are two cards away | High | Fix | S | P2 |
| J4 | Joiner form | Step list shows 2 steps; the form has 5 | Medium | Fix | S | P3 |
| J5 | Server message | Second-contact labels missing from `_LABELS`; the raw field name is printed | Medium | Fix | S | P2 if HR marks them required, else P3 |
| J6 | Joiner form | Document buttons: 3 stacked at 48 px each on a phone, per document | Low | Improve | S | P4 |
| J7 | Joiner form | Draft saved only at Next | Medium | Keep for now; becomes a real gap on one page | S | P2 once one page ships |
| H1 | Desk, HR | Three screens, two dialogs, one confirm; a forgotten Link leaves the sign-in open | Medium | Improve | M | P3 |
| H2 | Roles | HR User cannot invite, link, cancel (2.3) | High | Fix | S | P2 for the ask |
| K1 | Joiner form | **Keep:** notice first and as its own screen; masked-Aadhaar advice; 16 px text, 48 px targets; server is final judge; a refusal costs the joiner nothing | - | Keep | - | - |
| K2 | Joiner form | **Keep:** the form is drawn from what the server accepts, so it cannot ask a field the server drops | - | Keep | - | - |

---

## 7. Evidence we do not have

- **There is no usage data.** Production has had **zero invites** (memory note
  `joiner-feature-unused-on-production`, counted read-only on 21 Nov 2026). DTC has the
  feature ON. I cannot say anyone has struggled with this form. Surbhi's description is the
  evidence, plus the code. Any claim like "joiners get stuck" is **inferred from the code**.
- I do not know **which fields and documents DTC ticked.** The page length in 3.5 depends on
  it.
- I did not test on a phone or a slow network.

---

## 8. Not in this slice (for Surbhi to decide, not planned)

- HR "upload on behalf" and a "Remind" button (Keka).
- A list on HR's side of who is stuck on which field.
- Hindi and Punjabi for the joiner form. Every string already goes through `_()`; the
  language file is almost empty (memory `portal-hindi-nobody-set`, ALV-462).
- Masking Aadhaar on the uploaded image (counsel ruling; real engineering, not part of this).
- Bulk "make employees" for many joiners at once (082 brief marked it "later").

---

## 9. Subtract pass

Removed from my own first list, because the ask does not need them: a progress ring, a
per-keystroke checker, a "Save draft" button (autosave does it with no button), an
"upload on behalf" screen, a settings page for the field map, a new role, and a bulk
convert. **Removed from the design:** the step list and the "Check and send" card, because
one page makes both unnecessary. Nothing else could go and still meet the seven asks.

## 10. For the product manager

- Asks 3 and 5 are one change to one file (`joining.html`) plus a few lines in
  `joiner_public.py`; one page does not need a new endpoint.
- Ask 1 is a constant and a permission row, Tier 1 because of who can create a login.
- Ask 6 is already done; the gap is a wording fix and a verification.
- Ask 7 is a different size of work from the other six and carries the privacy gates. I
  would keep it out of the first release of this slice unless Surbhi answers Decision 4.
- Answers needed first, in this order: **Decision 1** (HR User scope), **Decision 2**
  (hard stop on required documents), the **navigation question** (3.5), **Decision 4**
  (document move).

## 11. Sources

- Code read at `/Users/mac/hr-app` dev `54218858`: `www/joining.html`, `www/joining.py`,
  `joiner_public.py`, `joiner_invite.py`, `joiner_to_employee.py`, `joiner_housekeeping.py`,
  `second_emergency_contact.py`, the submission doctype `.py` and `.json`,
  `public/js/alvoraa_joiner_submission.js`.
- Docs: `docs/slices/082-joiner-to-employee` (brief, `01c`), `083-joiner-form-fields`
  (brief), `alv-318-joiner-role-lockout` (impact analysis).
- Bench: `hrlocal-bench`, stock `erpnext/setup/doctype/employee/employee.json`, permissions
  only. No site data was read or changed.
- Memory: `legal-joiner-form-rules-2026-10`, `joiner-feature-unused-on-production`,
  `joiner-retention-180-45`.
- Competitors (read 6 Dec 2026, search results, not screenshots): Keka help
  (`help.keka.com`), Zoho People help (`help.zoho.com`), greytHR help (`greythr.com/help-admin`),
  Darwinbox blog (`blog.darwinbox.com`).
