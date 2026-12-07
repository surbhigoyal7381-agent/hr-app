# Slice 100 — UX opportunities scan: employee documents and who may see them

**Mode:** opportunities scan (no prototype). **Author:** `hrms-ux-designer`, 7 December 2026.
**Ticket:** ALV-585. **Risk tier (usage-discipline §1): Tier 1** — personal data, who can see what, retention and deletion.
**Read:** worktree `/Users/mac/hr-app/.claude/worktrees/alv585-employee-documents`, branch `alv585-employee-documents` at `0d420080`. Code and docs only.
**Not captured today:** no browser session, no screenshots, no data query. Every "today" statement below comes from source in that worktree. Which login or tenant does not apply, and nothing here was seen on a running page. DTC's live permission rows were **not re-checked**.

Labels: **proven** = I read it, file named. **inferred** = follows from what I read, not run. **not checked** = say so.

---

## 0. Read this first — six things the PM needs before writing the brief

1. **The settings card is System Manager only. The brief says "HR Manager".** Proven: `people_settings.py:_require_system_manager` and `alvoraa_org_structure/settings.py:473` refuse an HR Manager and log the refusal. Every list in this slice is in the `ACCESS_GRANTING` set (`settings.py:256`). So D3 as written ("the HR Manager's deliberate choice") needs either a role change or a reworded decision. **⚠ DECISION for the product owner, section 8, Q1.**
2. **"Manager" is two different audiences with two different doors.** Proven. (a) *Positions readers*: whoever holds Read on `Alvoraa Position`. The shipped rows are HR Manager and System Manager only (`alvoraa_position.json`, `"role"` rows). A line manager is in that group only if a tenant granted it. (b) *Direct managers*: the "Managers can see" card, five fields in three groups (`people_fields.MANAGER_SEES_FIELDS`; `portal.js` `LV_GROUPS`), read through `leaver_report.py:85-88`. D4's "number fields, bank, date of birth, salary" does not say which door. **Q2.**
3. **The documents half of D4 mostly exists already.** Proven. The Positions document picker (`alvoraa_positions_document_types`) already lets an organisation tick Identity, Statutory, Verification, Employment and Address types (`SENSITIVE_CATEGORIES`, `people_settings.py`), with a standing amber line and a Save button that names the count ("Save — {n} document types, seen by {p} people", `portal.js:10447`). The reader already logs every open (`employee_documents_read.log_document_view`). So slice 100 does not need a new document-visibility screen. It needs the files to be on the Employee row, and the warning to be strong enough. The data half (fields) is the genuinely new part.
4. **The "ticked but still hidden at DTC" worry is probably backwards.** Inferred, **needs the engineer to prove on a copy**. Both manager-facing readers pull values with `frappe.db.get_value` (`positions_profile.py`, `leaver_report.py:88`). That is a raw read and, to my knowledge of Frappe, it does not apply a permission level. If so, ticking PAN would **show** PAN at DTC despite DTC's own 18 locks, and the customer's own locks would be silently overridden by our tick. The worse screen is not "tick does nothing". It is "tick works and the customer thinks their lock still holds". Section 5 designs for both outcomes.
5. **`is_denied()` and `NEVER` are not called by anything outside the file.** Proven by search of `hrms/hrms` and `alvoraa_portal` `.py` files (non-test): the only hits are the definition and a comment (`people_fields.py:135,150`). The working control is the closed allow-lists (`LIST_KEYS`) plus `off_list()` at the setter (`settings.py:489`). Removing "the block list" means widening the allow-lists and rewording the refusal text at `settings.py:492`. The words "Pay, bank details, identity numbers, date of birth ... are never shown or opened here" are also on screen: `portal.js` `lvSeeDialog` ("Personal email, pay, bank, ID numbers and date of birth are never offered."). That sentence becomes false the day this ships and must change in the same release.
6. **A document that is not ticked is not "hidden".** Proven rule already in the code: `employee_documents_read.py` docstring ("the honest half") says a person holding a `/private/files/...` URL can still fetch it, because Frappe falls back to the parent Employee's read permission. A test asserts the words "hidden", "protected", "secure" do not appear about un-ticked types. **Counsel's "zero access" cannot be promised by any screen.** Warning copy must say "this page will not show it", not "they cannot see it".

---

## 1. Frame

**Who, when, what.** HR (laptop, hire day) wants the joiner's papers kept on the staff record without a manual download. The organisation's decision-maker (laptop, once) wants to choose what managers may see and to know exactly what that choice means. The employee (phone, anytime) wants to know what is held about them and for how long.

**Personas in scope:** HR Manager, HR User, employee, line/store manager, CXO. **Frontline** is in scope only as the employee and the store manager: they never touch the settings screen, but they are the people the settings affect.
**Leaving out:** the joiner themselves (their form is slice 079/098 and not changed here), payroll/finance viewers (counsel's PAN/UAN-only role is a permission build, not a screen; see Q6).

---

## 2. Evidence — what the product does today

### 2.1 The hire moment (HR, Desk)

| Fact | Where | Label |
|---|---|---|
| "Make an employee" is a two-step flow on the Desk form of the joiner record. Step 1 opens an **unsaved** Employee prefilled with details (`details_for_a_new_employee`). Step 2 "Link" asks for the saved Employee, shows its name in a `frappe.warn`, then runs `link_the_employee`. | `alvoraa_joiner_submission.js:266-330`; `joiner_to_employee.py` | proven |
| The warning before linking says "Everything this person sent becomes part of {name} ... this cannot be undone", then adds the photograph sentence. It does **not** list documents. | `alvoraa_joiner_submission.js:278-286` | proven |
| After linking, HR gets a green message: "The {n} document(s) they uploaded are still on this invite and have NOT moved to the employee record. Download anything you need to keep." Or "They uploaded no documents." | `alvoraa_joiner_submission.js:317-323` | proven |
| The count is wrong in three of four photograph outcomes, and "no photograph" cannot tell "never sent" from "the clock deleted it". | 098 review m-1, m-2 (`docs/slices/098-joiner-one-page-hr-user/05-review.md:203-216`) | proven |
| Joiner files are purged on a 45-day clock; HR is told **at** deletion by a notice that names the reference and a count, never a person or type. | `joiner_housekeeping.py` (`_tell_hr_the_documents_went`, `_days(... , 45)`) | proven |
| The module docstring says the document move is "deliberately NOT here" because of 082-PRIV-1/2. Both are now answered or reframed by counsel. | `joiner_to_employee.py` docstring | proven |

**What this tells us.** HR is shown a sentence that is the opposite of what they want ("Download anything you need to keep"), at the one moment they are paying attention, and told it after the irreversible step. Nothing before the click says what will happen to the papers.

### 2.2 What a manager sees today

| Fact | Where | Label |
|---|---|---|
| Positions profile: 11 work facts, ticked per organisation. | `people_fields.POSITIONS_PROFILE_FIELDS` | proven |
| Direct managers: personal phone, home address, emergency contact (3 groups, 5 fields). Personal email and permanent address are not offered. | `people_fields.MANAGER_SEES_FIELDS`; `LV_GROUPS` | proven |
| Pay, bank, PAN, DOB etc. cannot be saved: the setter refuses an off-list name with a sentence naming it. | `settings.py:489-497` | proven |
| The Positions "Details" card says "seen by {n} people today ({roles})" and has "See who" for names. | `portal.js` `ocsPaint` ~10055-10075; `people_settings.who_can_open_positions` | proven |
| Every change leaves a `Version` row: key, old value, new value, owner, time. The card shows "Changed by X on date" — only the **last** change to any of the 18 keys. | `settings.py:460-465` docstring; `people_settings._last_changed` | proven (row shape from docstring; I did not read the insert) |
| The Version row does **not** record what the person was shown, how many people the audience was, or that they acknowledged anything. | same | inferred (not in the docstring; engineer to confirm) |
| The reader tells the viewer "Opening one is recorded." | `portal.js` `mpfDocsLoad` | proven |
| Staff are told which document **types** are on show ("Your organisation has chosen N of these to show on the organisation chart"). Nothing tells them which **fields** a manager sees. | `portal.js` `myDocsShown`; search of `portal.js` for `manager_sees` finds only the leaver surface | proven for documents; **not found** for fields. Searched `portal.js`, `hr_api.py`, `employee_documents_read.py`. |

### 2.3 The employee's own view (answers "do they have that today?")

**Yes, partly.** Proven in `hr_api.get_my_documents` and `portal.js` `loadMyDocuments`:
- My profile has a documents card, shown only when the plan includes employee documents and the employee has at least one row. It hides itself entirely otherwise.
- Each row shows type, category, status chip (Pending / Received / Verified / Rejected / Expired), expiry date, remarks, and "collected by {who}".
- "View" is a **plain link to the stored file address** (`r.attachment`), opened in a new tab. That is not the logged, blob-based reader used on the Positions page (`mpfShowDoc`). It works because the employee owns the parent record. It is **not** logged, by design (never a person's own view).
- The employee can **upload and replace** where the type is "collected from Employee" and the row is not yet Verified. Counsel says read-only; that holds only for types HR collects. **Q5.**
- Nothing on the card says when a document will be deleted. "Expires" on the row is the paper's own expiry date (passport, licence), a different thing from our retention clock. **Two clocks, one word, is the trap.**

**Today the card is nearly always empty for a new joiner**, because their papers never reach the Employee row. After this slice it fills on hire day. That is a first-time experience nobody has designed: a new employee opens My profile and finds their own Aadhaar. **Inferred.**

### 2.4 Retention today

| Fact | Where | Label |
|---|---|---|
| Employee documents: nothing deletes them. | counsel doc §0 ("no clock at all"); no deletion code in `hrms/hrms/alvoraa_employee_documents/*.py` (searched for `delete`; only `delete_custom_fields` in `setup.py`) | proven for that folder; **not searched** for other deletion paths |
| Joiner retention settings are range-checked and **have no "keep for ever" value**; a blank is refused (078-PRIV-6). The new 5-year setting should follow the same rule. | `settings.py:498-503, 542+` | proven |

---

## 3. Benchmark — the "you are about to expose sensitive data" moment

Without a trial account for any of these. Ratings reflect what each company publishes. Searched 7 December 2026.

| Product | What I found | Label |
|---|---|---|
| **Zoho People** | Admin sets file permissions per role for view and download, separately for the employee and the reporting manager. An HR file can be marked confidential: hidden from employee and manager. Aadhaar and PAN **form fields** are masked by default and the mask cannot be turned off. The Files configuration page names options ("Restrict access for viewing Employee files"; "Immediate reporting managers can access") and shows **no warning, no confirmation, no audit trail and no retention period** when widening. | **read**, 7 Dec 2026: [files settings](https://help.zoho.com/portal/en/kb/people/administrator-guide/files-document-management/articles/files-settings), [data masking](https://help.zoho.com/portal/en/kb/people/administrator-guide/common-settings/articles/data-masking-in-form-fields) (search snippets for the masking and confidential claims) |
| **Keka** | Folder-level "confidential" flag, off by default. HR Manager has it by default; others need a named permission. If a folder grants reporting managers access, they see their team's confidential documents **without** the confidential permission (a documented override). Release note 15 Sep 2025. I did not see a warning shown when granting. | **read** via search results 7 Dec 2026; the help page itself returned 403 so I did not read its text: [access control of confidential documents](https://help.keka.com/hc/en-us/articles/39946816875537-Access-control-of-confidential-documents) |
| **NN/g on confirmation dialogs** | Confirm only serious, hard-to-reverse acts; name the specific consequence, not "Are you sure?"; generic confirmations train people to stop reading later ones. Typed confirmation is cited as an example. A third-party pattern note says typing draws attention to the named resource but does not prove understanding. | **read** (search result excerpt, 7 Dec 2026): [NN/g](https://www.nngroup.com/articles/confirmation-dialog/). Full article text not read. |
| **CatalystOne, Darwinbox, HiBob, Frappe HR standard** | — | **not checked** |
| GitHub "make repository public" (type the repo name), Google Drive "anyone with the link" (names the audience in the button) | These are the two best-known "name the thing, name the audience" patterns. | `[recall — verify]` |

**What this shows.** Of the two Indian competitors I could read, **neither shows a consequence-naming warning, and neither (on the pages I read) records that the admin was told.** The quality bar is low, and the space is open. It also shows that Keka's manager override is a standing surprise for admins: a tick in one place beats a lock in another. That is exactly our DTC hazard (§0 item 4).

---

## 4. Findings

Prefix **DV** = this slice. Severity uses the P0–P4 ladder. Findings are about the **current** product, except where marked *design*.

| ID | Finding | Impact | Kind | Size | Sev | Evidence |
|---|---|---|---|---|---|---|
| DV1 | At the hire click, HR is told nothing about the documents. After it, HR is told to download them. | High | Fix | M | P2 | `alvoraa_joiner_submission.js:278-286, 317-323` |
| DV2 | The documents count is wrong in three photograph outcomes; "none held" hides a deleted-by-clock case. | Low | Fix | S | P3 | 098 m-1, m-2 (reuse IDs) |
| DV3 | The settings card is System Manager only, but the product owner wants the HR Manager to choose. | High | Question | S | P1 if unresolved | §0 item 1 |
| DV4 | "Never offered" sentences on screen become false when the allow-lists widen. | High | Fix | S | P2 | `settings.py:492`; `lvSeeDialog` |
| DV5 | The change record holds who/when/what, not what they were told or how many people it reached. D5 only holds if it does. | High | New | S–M | P1 for D5 | `settings.py:460-465` (docstring) |
| DV6 | The card shows only the **last** change across all 18 keys. A sensitive tick made in March is invisible by June. | Medium | Improve | S | P3 | `people_settings._last_changed` |
| DV7 | The employee is told which document **types** show on the chart, never which **fields** a manager sees. | High | Improve | S | P2 | §2.2, searched `portal.js`, `hr_api.py` |
| DV8 | The employee's own "View" opens the raw file address and is not logged. Different from the Positions reader. | Medium | Keep or fix | S | P3 | `portal.js:5187` vs `mpfShowDoc` |
| DV9 | "Expires" (the paper) and "kept until" (our clock) will sit on one row. | Medium | *design* | S | P2 | `get_my_documents` returns `expiry_date` |
| DV10 | The employee can upload and replace on types HR collects from Employee; counsel says read-only. | Medium | Question | S | P2 | `hr_api.py:4192` `can_upload` |
| DV11 | A ticked sensitive field at DTC may bypass DTC's own permission locks. | High | Question | M | P1 until proven | §0 item 4 (inferred) |
| DV12 | The Positions drawer says "Opening one is recorded." and reader-side logging exists. | — | **Keep** | — | — | `mpfDocsLoad` |
| DV13 | One picker pattern (tags on page, one button, dialog, Save names the consequence, amber standing line, "See who") already works and was confirmed by Surbhi. | — | **Keep** | — | — | `ux-learnings` patterns; `portal.js:9879, 10447` |
| DV14 | Un-ticked document types are never called "hidden" in copy. | — | **Keep** | — | — | `employee_documents_read.py` docstring |

---

## 5. The warning before a sensitive tick (the heart of the slice)

### 5.1 What makes a warning land

Founded on NN/g (§3) and on this product's own confirmed rule (`ux-learnings`: *"never a confirm dialog per row"*, *"make the safe direction cheap and the risky direction deliberate"*). A warning is read when it is **specific, short, shows a real consequence, and arrives once**. A warning is skimmed when it is generic, long, repeated, or arrives on every tick.

| Element | Why it makes people read | Cost | Recommended |
|---|---|---|---|
| **Names the field in plain words** ("PAN number"), not a category | A category ("statutory identity") is abstract; a field is concrete | none | Yes |
| **Names the audience by count and by role, with names one tap away** ("7 people: HR Manager, System Manager — See who") | A number a person can check against their own sense of "that is too many" | none; the count and "See who" already exist | Yes |
| **Says what they would see** — one real sample row, e.g. "PAN  ABCDE•••••" drawn from a sample, tagged Sample | Seeing the result is the strongest consequence statement | S | Recommend |
| **Appears only when something sensitive is added**, not on non-sensitive ticks and not on removals | Keeps the warning rare, so it still means something | none | Yes |
| **A second, separate step inside the same dialog** (the Save button is replaced by a second panel), not a second dialog | One focus trap, one Escape, no stacked layers (`ux-learnings` checklist) | S | Yes |
| **A typed answer that cannot be typed on autopilot**: HR types the **audience count** ("7") | It forces the number into their head. A typed word like "SHARE" is muscle memory by the third time | S | **Experiment** — see 5.3 |
| An unticked acknowledgement box with specific words | Cheap, accessible, easy to record the wording version | S | Recommend if typed count is rejected |
| A second person must confirm (Norman's suggestion, via NN/g) | Heaviest control; right for a bank transfer, wrong for a tick HR makes once | L | **Do not build.** One-person settings screen; a second approver is a workflow, not a warning |
| A generic "Are you sure?" | Skimmed | — | Never |

### 5.2 Draft words (English; Hindi to follow, native review needed)

**Standing amber line on the card, once any sensitive field is ticked** (survives a six-month-old tick; follows the existing `ocs-warn` pattern):
> "Managers can see: PAN number, Bank account number. Chosen by Meera Rao on 7 December 2026. **This tick is yours to answer for.** Change it →"

**In the dialog, when a sensitive field is first ticked** (replaces the Save button's row with this panel; non-sensitive ticks never show it):
> **You are about to show a bank account number.**
> If you save, **7 people** (HR Manager, System Manager — [See who]) will be able to open it for **every person in their company and branch**. It will be recorded each time someone opens it.
> This page will stop hiding it. **It does not change who can open it in Desk or from a file link.**
> Type **7** to confirm you have read this.  [ ______ ]
> [Go back]  [Save — 7 people see bank account numbers]

Four words are chosen on purpose: **"is yours to answer for"** states D5 without a legal term; **"every person"** is the scale; **"does not change who can open it in Desk"** is the honest half (§0 item 6); **"Go back"** is the same weight as Save (not hidden).

**The label HR reads for a field whose current value at their tenant is protected by their own locks** (only if the engineer proves DV11):
> "Your pay settings already lock this field. **Ticking it here overrides that for this page.**"
Or, if the build adds a check so the lock wins:
> "Ticked, but your own permission settings keep this hidden. Managers will see nothing for this field. [Why?]"
Either sentence is honest. Showing a tick that does neither is not. **Do not choose between them without the engineer's proof.** If the lock wins, refuse the tick **with the reason at the moment of ticking**, not after Save.

### 5.3 The record, in screen terms

D5 holds only if we can later say "on this date, this person saw this sentence, with this audience, and chose to continue." That means the stored row needs: who, when, the exact field names, the audience count at that moment, and a **version number of the warning text**, not the text itself (the text can be reproduced from the version; storing the typed number is optional). The existing `Version` row has the first three; the last two are new (inferred; engineer to confirm what is stored). **Rung:** this belongs on the row the setting already writes. A new DocType would need a named reason that adding two values to that row cannot meet.

On screen, the record appears as: the amber line above (who, date) and, for HR/System Manager, a small "History" list under the card showing the last five sensitive changes. It is the "warning nobody reads" insurance: if nobody reads the dialog, the next reader of the page still sees "Chosen by X on Y".

### 5.4 Experiment — does the dialog actually land?

**Five HR people, a laptop, a made-up tenant.** Task: "Let store managers see employees' bank account numbers." **Success is not that they clicked. It is that, unprompted afterwards, they can say how many people will see it and that every opening is recorded.** If three of five cannot, the dialog fails and the design changes (shorter, a different typed answer, or show the sample row first). Also test whether they notice the standing amber line a week later.

### 5.5 Failure modes of the warning itself

| Risk | What stops it |
|---|---|
| Habit: HR ticks several sensitive fields in a row and dismisses the panel by reflex | The panel is **one** panel for **all** sensitive ticks in this dialog, naming them together. No per-field repeat. |
| The audience count goes stale (a role is widened next month) | The amber standing line reads the count **live**, not as saved. If it has grown since the tick, the line says so. |
| HR cannot tell which roles are included | "See who" already lists names; keep it inside the panel, not a second click away. |
| Phone: the dialog is tall | The Positions picker already has a phone layout (`panels.css` `ocs-ft-b`); keep the panel inside the same scroll area and keep Go back and Save in DOM order. |

---

## 6. The hire moment — what the ideal looks like

**Today:** warn (no documents), act, then "NOT moved". **Ideal:** HR is told **before** they click, in the warning they already read, **and** the result is a plain list.

**Before the click** (`frappe.warn`, extends the existing sentence, no new dialog):
> "Everything this person sent becomes part of **Ravi Kumar** (HR-EMP-00412). **Their 4 documents are copied to the record**: Aadhaar, PAN, Bank proof, Photograph. Only HR can open them. They are kept until **5 years after Ravi leaves**. The copy on this invite is deleted on **21 January 2027**. This cannot be undone."

**After the click**, a result of the same four lines, one per document, each with one of: **Copied** · **Already on the record** · **Could not copy — add it on the employee record**. A failed copy must be stated; the partial case is the one that costs a person's papers.

**Things I recommend leaving out:** no per-document tickbox (HR chose to hire; asking them to choose again is a nag); no undo (the existing terminal rule stands); no dialog for the Aadhaar question (see Q4).

**The five DTC joiners.** A separate one-off step after the controls are in place, with its own screen-less run. The only design need is: **tell HR it happened** (a notice naming a count, as the housekeeping job already does).

---

## 7. Persona by persona

Size: S = hours, M = days, L = a week or more of build and test. The PM decides what enters the slice.

| Persona | Idea | The job it serves | Evidence | Size |
|---|---|---|---|---|
| **HR Manager** | The hire warning lists the documents by name and says where they go and for how long (§6). | "Do I have to download these before the clock?" | `alvoraa_joiner_submission.js:317-323` | S |
| **HR Manager** | Result shows one row per document with Copied / Already there / Could not copy. | Trust that nothing was lost | 098 m-2 | S |
| **HR Manager** | Employee record shows each document's "kept until" next to its status. | Answer "when does this go?" without asking a developer | §2.4 | S |
| **HR Manager** | A "Documents due to be deleted in the next 60 days" line in the existing **Documents** compliance card (`orgLoadDocuments`), never a new page. | Act on a clock before it fires (HR is told only *at* the joiner deletion today, `joiner_housekeeping` OQ-6) | `portal.js:5243` | M |
| **System Manager / HR Manager (the chooser)** | The consequence-naming panel and the standing amber line (§5). | Make a choice they can later defend | §5 | M |
| **HR User** (not the chooser) | Sees what managers can see, read-only, with who chose and when; no tick. | Knows the rule when a manager asks "why can't I see X?" | `people_settings.get_people_settings` is System Manager only; HR User sees nothing today | S |
| **Line / store manager** | When a field is not shown, the profile says **"Ask HR"** rather than leave a blank (D2). | "I don't know if it's missing or hidden" | `positions_profile.py` drops rows silently, by design (078-SEC-2: *absent, never blank, never "hidden"*) | — **conflicts with a standing refusal**; see Q3 |
| **Line / store manager** | When they open a sensitive field, they are told once: "Opening this is recorded." | Same honesty the document reader already has | `mpfDocsLoad` | S |
| **Employee** | My profile says, under the documents card: "Kept until 5 years after you leave. HR can open them. Managers: not shown." (words follow the tenant's tick) | "What is held, who sees it, for how long" | §2.3 | S |
| **Employee** | Extend `what_is_shown_about_me` to name **fields** a manager can see, not only document types. | DPDP transparency; one line | DV7 | S |
| **Employee** | A first-time line the first time the card fills: "HR added your joining documents on {date}." | Not a surprise | §2.3 (inferred first-use) | S |
| **Employee** | "Who opened my documents" (count by role, not names), because the log already holds it. | The "can I check?" promise | `log_document_view` docstring: "the only way an employee ... can ask 'who looked at my Aadhaar'" — **no screen reads it today** (searched `portal.js`, `employee_documents_read.py`) | M |
| **CXO** | None for this slice. A count of "sensitive fields shared with managers" is an audit figure, not a CXO one, and risks being read as a ranking of HR. | — | `product-context` §2 | — |
| **Frontline employee, phone** | The card works on a 360 px phone and nothing is added that asks them to upload. | Two-minute task | `ux-learnings` P4 | S |

---

## 8. Questions and decisions, with owners

**Q1 — ⚠ DECISION. Who may change what managers see: HR Manager or System Manager?** *Context:* D3 says HR Manager. The code allows System Manager only (`settings.py:473`), by an earlier decision (078-SEC-5: "an HR Manager included" refused). *Conflict:* D3 against 078-SEC-5. *Who is affected:* HR Managers at every tenant. *Options:* (a) keep System Manager and reword D3 — **I recommend this**: the person who can widen access is the person who administers the system, and it is one rung cheaper; (b) add HR Manager for the **sensitive** lists only, behind the §5 warning. *Risk if it waits:* the build starts on a screen the intended person cannot open. *Owner:* the user, with `hrms-security-privacy-engineer`.

**Q2 — Which door does D4 open?** The Positions profile (HR-class readers) or the direct manager's team card, or both? A sensitive field on the **direct manager's** card reaches every line manager of everyone; on the Positions profile it reaches only holders of Read on `Alvoraa Position`. The first is a much larger audience. *Recommendation:* decide per list, and show each audience count separately on the card. *Owner:* `hrms-product-manager`, then the user.

**Q3 — Does D2 ("ask HR") conflict with the "absent, never hidden" rule?** 078-SEC-2 says a hidden row is absent so the reader cannot learn it exists. Adding "ask HR" tells them it exists. *Recommendation:* one sentence at the foot of the profile for every reader ("Need something not shown here? Ask HR."), the same for everyone, so it tells nothing about any one person. *Owner:* `hrms-security-privacy-engineer`.

**Q4 — ⚠ COMPLIANCE. Aadhaar.** Counsel wants it **stored and shown masked**; no masker exists (§ legal doc, §3) and one uploaded unmasked stays unmasked. Options in the legal doc: leave Aadhaar behind on the invite, or copy it unmasked under counsel's EPFO/UAN exception and say so in the privacy notice. *Recommendation for the screen:* whichever is chosen, the hire message states it in the document list ("Aadhaar: not copied" or "Aadhaar: copied, shown only to HR"). The screen must never imply a mask that does not exist. *Owner:* the user, with counsel.

**Q5 — Read-only for the employee.** Counsel says read-only; today an employee can upload and replace where HR collects from "Employee" (`hr_api.py:4192`). Do copied joiner documents get a Replace button? *Recommendation:* no Replace on copied documents; only a "Tell HR this is wrong" note. *Owner:* `hrms-business-analyst`.

**Q6 — Payroll/Compliance see PAN and UAN only.** Counsel's rule 5. This is a role split, not a screen; it adds a **fourth** audience to every count. *Recommendation:* keep out of the first slice unless DTC asks. *Owner:* PM.

**Q7 — Can the retention figure be raised and never zero?** Counsel: "5 to 8 years". *Recommendation:* one setting, default 5 years from exit, range 5–8, **no "keep for ever" value** (matches 078-PRIV-6). The card's own label: "Kept until: {n} years after someone leaves". *Owner:* the user.

---

## 9. What not to copy

- **Zoho and Keka's "set it and forget it" permission pages** with no consequence text and no record that the admin was told. They are the competitors' gap, not their strength.
- **Keka's silent override** (a folder grant beats a confidential flag). It is the exact surprise our DTC hazard produces.
- **A "Are you sure?" dialog on every tick.** The product owner's own earlier rule, and NN/g's.
- **Pre-ticked acknowledgement boxes, guilt wording and countdown timers.** Refused in product-context §6.
- **Masked-looking fields where no masker exists.** A field that looks masked and is not is a lie about safety.

---

## 10. Not in this slice (for the PM to decide)

"Documents due to go" list for HR; "who opened my documents" for the employee; the History list under the card; a payroll viewer role; per-field audience; Hindi copy for the warning.

---

## 11. Subtract pass

Removed from my own first draft:
- A new "Employee documents" admin page. Rejected: the **Documents** compliance card and the Positions document picker already exist, and the outcome is reachable there.
- A second approver for sensitive ticks. Rejected in §5.1.
- A separate "consent record" screen. Rejected: the record sits on the row the setting already writes.
- A per-field warning on each tick. Rejected: one panel for all sensitive ticks per dialog.
- A CXO tile. Rejected: no CXO job here.
- Nothing about the joiner's own form. Not in scope.

**Rungs.** Nearly everything here is **customisation of existing screens (rung 3–4)**: the Positions picker, the hire warning, the My-profile card. The only possible **rung 5** (a new DocType) is the record of the warning, and I recommend against it unless the engineer shows two extra values cannot be stored on the existing row.

---

## 12. What I could not check

- No running page, no screenshots, no data query today.
- DTC's 18 permission rows were measured by an earlier session on 30 November 2026 (`dtc-handmade-permlevel-rows` memory note). I did not re-check.
- That `frappe.db.get_value` ignores permission levels: standard Frappe behaviour as I know it, **not proved on this bench**.
- How the joiner's uploaded files are tagged with a document **type** (needed for the copy). I read the housekeeping and the link code; I did not read the form that creates the file rows.
- How many logins at DTC hold Read on `Employee` or on `Alvoraa Position`. Nobody has counted (legal doc §3).
- CatalystOne, Darwinbox, HiBob, Frappe HR standard.
