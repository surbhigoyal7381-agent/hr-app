---
slice: 100-employee-documents-and-visibility
artifact: 01-product-brief
author: hrms-product-manager
date: 2026-12-07
ticket: ALV-585
risk_tier: 1 (usage-discipline §1: personal data, who sees what, retention and deletion)
status: draft, for the product owner's approval
---

# 100 · A joiner's papers stay on their record, for the right time, and managers see only what the customer chose

All names below (Priya, Arjun, Neha, Meera) are made up.

**Bad news first.**

1. **Three kinds of risk land in one release, to a live customer:** how files are stored, a job that deletes things, and a setting that widens who sees personal data. The product owner decided on 7 December 2026 that all three stay in one slice. Section 7 says how to stage it.
2. **Counsel's letter of 7 December 2026 says managers must have zero access. This slice ships a setting that lets a customer give them access.** That is the product owner's decision (D3', D4', D5). I record it. I do not re-open it.
3. **We cannot mask Aadhaar, and no screen can promise a document is "hidden".** Section 4 says what we say instead.
4. **The team size in `product-context.md` §9 is still `TODO`.** I cannot say how many weeks this is. Sizes here are S, M, L from the UX and DevOps notes. So "thin" below means a rule about what is in, not a promise about when.
5. **I could not run git.** I did not run `git rev-list --left-right --count dev...origin/dev`. The worktree is on `alv585-employee-documents` at `0d420080` (from the git status I was given). **Not checked:** whether `origin/dev` has moved since. The engineer fetches before editing.

Labels: **proven** (file named), **inferred**, **not checked**.

---

## 1 · The story, then the job

**Today.** Priya joins DTC. On the joining form she uploads her Aadhaar and PAN. HR (Meera) clicks "Make employee". Priya's details become her Employee record. **Her two files do not.** The screen tells Meera: "NOT moved. Download anything you need to keep." Forty-five days later a nightly job deletes them. (Proven: `alvoraa_joiner_submission.js:317-323`; `joiner_housekeeping.py:215`.)

**After this slice.** Meera clicks "Make employee". Priya's Aadhaar and PAN are copied onto her Employee record. Meera sees one line per file. Only HR can open them. They are kept until 5 years after Priya leaves. Her store manager Arjun cannot open them. If DTC's System Manager (Neha) ever chooses to let managers see Priya's PAN, Neha reads a plain warning first, and the system records that she was shown it and what she chose.

**Job, in HR's voice** `[ASSUMPTION: not a quote]`:
> "I hired Priya today. I do not want to chase her for her Aadhaar again, I do not want it to vanish in 45 days, and I do not want her store manager to be able to open it."

**Personas.** Main user: **HR Manager** (hire day, laptop). Second: **System Manager** (chooses what managers see; at DTC may be an IT person, not HR).

| Persona | What changes |
|---|---|
| HR User (the 098 role) | Same as HR Manager for the copy. Whether they may open documents is **not checked**; the engineer states it role by role. Sees the manager choice read-only. |
| Employee (Priya) | Finds her own papers on My profile on hire day. Is told what a manager can see. |
| Store manager (Arjun) | Sees nothing personal by default. If Neha ticks a field, sees it, and each opening is recorded. |
| CXO | Nothing. A count of "sensitive fields shared" would read as ranking HR. |

## 2 · Why now: the deadline

DTC has three joiner invites holding 13 documents. A **legal hold** is set on them (a tick that makes the deletion job skip that invite; proven `joiner_housekeeping.py:90`). It was set on 7 December. It is a stopgap.

- The held invites would have been deleted on **19 January 2027**.
- A hire made today would have its invite copy deleted on **21 January 2027** (7 Dec + 45 days).

**The copy must work and be proven before 19 January. The hold comes off only after it does.** I do not know how many DTC hires are in flight (**not checked**).

## 3 · What 082 already agreed (do not redo it)

On 4 November 2026 slice 082 specified this. The document half was cut at the strategy gate. Its criteria AC-13, 14, 15 and 17 shipped **NOT met** (`082-joiner-to-employee/03-implementation-notes.md`, gap G3). Reused as they are:

- **AC-13/14.** A file with no matching checklist row still lands, ticks nothing, and the message says "not on the checklist". Example: Priya sends a driving licence and DTC has no such type. It is copied and listed as "not on the checklist".
- **AC-15.** A copied row says **Received**, never **Verified**. Verifying is a person's judgement.
- **AC-17.** Counts are real. Never "all documents copied".
- **082 risk 5, now worse.** Meera links Priya's invite to the wrong Employee, and Priya's Aadhaar lands on a stranger. The existing confirm names the person. It must also name the documents.
- **082 question OQ-2.** Who holds read on `Employee` at DTC? Asked on 4 November. **Still nobody has counted.**

Two differences. 082 said *move*; counsel's answer implies *copy*, so the invite copy still purges on its own 45-day clock. And 082 had no manager choice.

## 4 · How we solve it, and the honest limits

| | Approach | Verdict |
|---|---|---|
| Conventional | Attach the files to Priya's own `Employee Document` rows | **No.** Frappe lets anyone who can read an Employee open its private files, with no hook to narrow it (`employee_documents_read.py:26-37`). DTC store managers hold read on Employee (counsel letter §3). Arjun could open her Aadhaar. |
| **Better (proposed)** | Copy, but keep the file attached to something managers cannot read, and open it only through our logged page (counsel's option 1) | **Yes.** |
| Reimagined | Build a masker and a vault | **No.** The masker was dropped on 2 November 2026; it would not cover PAN either. |
| Do nothing | Leave the hold on for ever | **No.** Keeps papers past counsel's 45-day rule. |

**Cost ladder.** Configuration: rejected, nothing copies a file between records. Narrowing DTC's own Employee read (counsel's option 2): rejected, it breaks the phone directory they granted it for and is not ours to decide alone. So: **new code**. The engineer's impact analysis may find that "something managers cannot read" needs a **new DocType** (a new record type, which is a new database table). If so, they name why nothing cheaper works and ask the product owner first.

**What we say about "hidden".** Example of the honest sentence on screen: *"This page will not show it."* Never: *"Managers cannot see it."* Why: a person with a file link, or a Desk user with Employee read, is not stopped by a tick (proven `employee_documents_read.py:26-42`). A test already bans "hidden", "protected" and "secure" for unticked types.

**What we do about Aadhaar, since there is no masker.** Masking means hiding all but the last four digits. We copy the file as the joiner sent it. We show it to HR roles only. We log each opening. We say so on the hire screen: *"Aadhaar — copied as sent. Not masked."* The only masking control today is a sentence asking the joiner to send UIDAI's masked copy (`joining.html:226`). **Is this enough? Not by counsel's standard.** Counsel wants masked unless unmasked is strictly needed for EPFO/UAN. → **Ask 1.**

## 5 · The thin slice: one slice, three parts, in build order

### Part A — the copy at hire. **This part is load-bearing for the 19 January deadline. Build and prove it first.**

1. **A safe home.** Test: Arjun (store manager) and a line manager are both refused when they try the portal, Desk and a direct file link. The test runs over real HTTP on a fresh site. (082 owed this test and never ran it: gap G2.)
2. **The copy keeps its bytes.** Frappe stores identical files once, matched by a **content hash** (a fingerprint of the file's contents). When Priya's invite copy is deleted, Frappe deletes the bytes **only if no other row shares the fingerprint**. So the copy must carry the fingerprint. The safe ways are a normal `File` insert with `content=`, or Frappe's own attachment copy. **Never write the row straight into the database** (DevOps OPS-1; proven in `file.py` per DevOps S4). Test: copy, run the invite delete, open the copy.
3. **The hire screen tells the truth.** Before the click, the confirm says: *"Priya Nair's 3 documents are copied to her record: Aadhaar, PAN, Bank proof. Only HR can open them. The copies on this invite are deleted on 21 January 2027. This cannot be undone."* After it, one row per file: **Copied · Already on the record · Could not copy — add it on the employee record.** This replaces the wrong count (098 review m-2) and tells "never sent a photograph" from "the clock deleted it" (098 m-1).
4. **The joiner's own notice must stay true.** `joining.html:279` tells Priya a photo of an identity card "is deleted sooner". After this, the copy on her record is not. That line changes in the same release. Reason: a person must be told at collection how long it is kept (DPDP).
5. **Counsel's other controls.** HR and Payroll openings logged (exists: `log_document_view`, `employee_documents_read.py:213`). **Bulk download and export blocked.** I have **not** listed the export routes (File list, report view, data export). **Not checked.** The engineer lists them.
6. **Do not frighten HR.** When the nightly job erases a hired invite's leftovers, the notice says "your copy is safe on the record", not "documents went" (DevOps OPS-7).

*Proof step.* The five DTC joiners are copied **after** these tests pass. Each hold is lifted only after that invite's copy is opened and read back.

### Part B — what managers may see (D3', D4', D5). Build second. It is the riskiest.

1. **One setting, two doors.** Today the "Managers can see" card offers five fields (personal phone, home address, emergency contact: `people_fields.MANAGER_SEES_FIELDS`). The Positions page (org chart) offers eleven work facts. One setting governs both. Only the **System Manager** may change it. HR Manager is refused, on purpose (`settings.py:473`).
2. **What is removed.** Today the control is a closed **allow-list** (the fixed list of fields the screen may offer), not the `NEVER` list. Nothing outside `people_fields.py` calls the `NEVER` check, `is_denied()` (UX scan, not re-run by me). Removing the block means widening the allow-list. Two sentences then turn false and must change in the same release: the refusal at `settings.py:492` and the on-screen line "Personal email, pay, bank, ID numbers and date of birth are never offered" (`lvSeeDialog`).
3. **The warning, in the words on screen.** It shows once per dialog, only when a sensitive field is first ticked. Example, if Neha ticks bank account number:
   > **You are about to show a bank account number.**
   > If you save, **7 people** (HR Manager, System Manager — *See who*) will be able to open it for **every person in their company and branch**. Each opening is recorded.
   > This page will stop hiding it. **It does not change who can open it in Desk or from a file link.**
   > Type **7** to confirm you have read this. [ ___ ]
   > [Go back] [Save — 7 people see bank account numbers]

   Why the typed number: a typed word like "SHARE" becomes muscle memory by the third time. A number forces her to look. (UX `01a` §5.)
4. **The record: in this slice.** Without it, D5 ("the customer was told and chose") is only our word. The record keeps who, when, **the exact fields, the audience count at that moment, and the version of the warning wording.** Example row: *Neha Rao · 12 Jan 2027, 11:04 · bank account number · 7 people · warning v1.* It is written in the same step as the tick, and **a tick with no record does not take effect** (DevOps OPS-5). Frappe's own change history (a `Version` row) holds who, when, key, old and new value, not the last two (**inferred**; the engineer confirms). A setting kept as a site default has no history, so a small table of its own may be unavoidable. That is the only new-table reason I accept. It is never purged.
5. **Prove DTC's locks on a copy first.** DTC hand-made 18 permission rules on its own pay fields. Both readers fetch values with `frappe.db.get_value` (`positions_profile.py:108,115`; `leaver_report.py:88`). **If** that skips field locks, then Neha ticks "salary" and managers see it, **while DTC believes its own lock still holds.** Inferred, not proven. Design for the worse case. If the lock wins, refuse the tick with the reason: *"Your own settings already keep this hidden, so a tick would do nothing."* If the tick wins, the warning says so.
6. **One departure from D4, for her to decide (Ask 2).** My rule: I never propose showing a manager data that lets them rank or infer something sensitive about one person. Example: a manager who sees date of birth can work out age; one who sees salary can rank the team. **Date of birth, salary and bank sit against that rule.** I am not re-opening D4. I recommend the first release does not list those three; everything else works the same. She decides.

### Part C — the 5-year clock. Build third. **It ships switched off for deleting.**

1. **One setting:** default 5 years from exit, range 5 to 8, no "keep for ever" value. Example: Priya leaves on 30 June 2031; her documents become eligible on 30 June 2036.
2. **One extra step in the existing nightly job**, `joiner_housekeeping.run_daily` (DevOps). No new scheduler entry.
3. **First run counts only.** Deleting is a second switch. Why: a job that sleeps for five years and then deletes 500 files a night has never been tried at scale (OPS-2). DTC cannot reach five years past exit before 2031 (live since October 2026), so the deadline does not need it.
4. **Never touch an employee with no `relieving_date`.** Whether DTC fills that field for leavers: **not checked.**
5. **A hold on the Employee**, one tick, like the invite's. Today none exists (OPS-3). Example: a leaver is in a dispute; HR ticks it; nothing is deleted.
6. Delete with `delete_permanently=True` so Frappe keeps no `Deleted Document` copy (inferred).

### Out of scope, and where each cut went

| Cut | Pile | Example |
|---|---|---|
| HR Manager asks the System Manager from the screen | **Later.** The card already says "Ask your System Manager" (`settings.py:474-476`) | Meera wants PAN shown; she walks over to Neha |
| Payroll sees PAN and UAN only (counsel rule 5) | **Not here → Ask 3** | At DTC payroll staff hold HR Manager (memory index, 7 Dec; not re-read), so they see everything |
| "Who opened my documents" for Priya | Later. The log exists; no screen reads it | — |
| "Documents due for deletion" list | Later | — |
| Hindi for the warning and card | Later (ALV-462) | — |
| Masker, second approver, CXO tile, new admin page | **Not doing** | — |

## 6 · Kano, competitors, thriving lens

| Part | Kano | Label | Evidence |
|---|---|---|---|
| Copy at hire | **Must-be** | **proxy** | Frappe HR ships file attachments; Zoho and Keka both hold employee files (read 7 Dec 2026, UX scan). DTC already loses records. No survey. No customer asked in my sources. |
| 5-year clock | **Must-be** for a security reviewer | **proxy** | Counsel, 7 Dec 2026; reviewers ask "how long?" (`product-context.md` §9). |
| Recorded, warned choice | **Attractive** | **proxy** | Of the two Indian products I could read, neither shows a consequence warning or a record. |
| Managers seeing sensitive fields | **Unknown. Likely Reverse for employees** | **proxy** | **Demand seen: none.** It comes from a decision, not a request. |

**Competitors** (read 7 Dec 2026 by the UX designer, search results; CatalystOne, Darwinbox, HiBob, standard Frappe HR **not checked**): Zoho People lets an admin set who may view employee files, including "Immediate reporting managers", and shows no warning and no record. Keka lets a folder grant override its own "confidential" flag, so managers see more than the admin thinks. **We will not copy:** a permission page with no consequence text; a silent override; a per-tick "Are you sure?"; any field that looks masked when it is not.

**Thriving lens.** *Engagement:* Priya is not asked twice. *Collaboration:* HR's work is kept, not lost. *Inclusiveness:* a driver who sent photos from a phone gains most; agency staff may never use the joining form (**not checked**). *Transparency:* Priya sees what is held and who may see it.

**Persona enhancements in this slice:** HR Manager (document list in the hire confirm, per-file result); System Manager (the warning and the standing line "Managers can see: bank account number. Chosen by Neha Rao on 12 January 2027."); HR User (read-only view of the same line); store manager ("Opening this is recorded"; one footer line "Need something not shown here? Ask HR", the same for all, so it names no one); Priya (a My profile card: what is held, who sees it, "HR added your joining documents on 12 January 2027"). **Later:** CXO (none), request inbox, "who opened my documents", Hindi.

## 7 · The combined risk, and how to stage the release

| Kind | Part | Worst case | Undoable? |
|---|---|---|---|
| Storage | A | Priya's copy loses its bytes at day 45. Or Arjun opens her Aadhaar | Loss: no. Seen: no |
| Deletion | C | A mass delete on the first night | No |
| Exposure | B | A tick shows pay at DTC, DTC thinks its lock holds | The setting yes; what was seen no |

They multiply, not add. A fault in B can hide one in A. C can destroy the evidence of both.

**Recommendation (she decides every gate; each push needs her word):**

1. **Each part ships with its dangerous half off.** B: widened, but nothing offered to a tenant until the record and warning pass tests. C: counts only. A: runs only when HR clicks.
2. **Prove three questions on a copy of DTC's data first:** the field-lock question (B5), the content-hash question (A2), the Employee-read count (Ask Q6).
3. **Order: A, B, C.** If A is slow, nothing waits on it, and nothing else ships before it either.
4. **Copy the five DTC joiners last**, one invite at a time, then lift that hold.
5. **Do not switch on C's delete in this release.**
6. **Release notes say:** the hired invite's leftovers are erased the night after the copy (OPS-7); restoring an old backup brings deleted documents back (production backup retention **not checked**, OPS-4).
7. **Re-read Frappe's `file.py` on the pinned v16.35.0**, not the local v16.33.1 (OPS-8).

## 8 · Persona scenarios

Format: persona · scenario with an example · effect and size · **in / out / ask**.

**Cross-functional impact**

| Persona | Scenario | Effect | Call |
|---|---|---|---|
| Meera (HR) | Links Priya's invite to the wrong Employee | Aadhaar on a stranger. High | **In:** confirm names the person and the files. Recovery path: **ask** |
| Arjun | Moves to another store | Documents are unaffected. A ticked field follows him. Low | In |
| Payroll | Sees everything, not PAN/UAN only | A gap against counsel rule 5. Medium | **Ask 3** |
| Leaver | `relieving_date` is blank, or cleared on rehire | Clock never starts, or restarts. Fails safe, keeps too long. Medium | In: blank is never touched |
| Compliance | A leaver in a dispute | Job deletes on schedule. Medium | In: hold tick |
| IT | Exports attachments through the File list | Counsel says blocked. High | In: engineer lists routes |
| HR | A backup is restored | Deleted files return. Low | Out: release note |

**Persona usage bias**

| Persona | Scenario | Effect | Call |
|---|---|---|---|
| Meera, one-person HR | Clicks through the hire confirm | Never reads the new lines. Medium | In: lines inside the existing confirm, no new dialog |
| Neha (IT) | Ticks "date of birth" without knowing why it matters | Wide exposure. High | In: warning written for a non-specialist; **Ask 2** |
| Arjun | Never opens Desk, but holds Employee read | A file link is the only door. Invisible to him, still open. High if a link leaks | In: Part A closes it. Where a link could leak from: **not checked** |
| Priya, phone, Hindi-first | Opens My profile and finds her Aadhaar in English | Alarm. Medium | In: one plain line. Hindi later |
| Agency worker | Never uses the joining form | Left out. Medium | **Ask Q9** |
| CXO | Looks once a month | No effect | Out |

**Persona psychology**

| Persona | Scenario | Effect | Call |
|---|---|---|---|
| Neha, Meera | **Learn to click through the warning** | **The record becomes a false record of informed consent, worse than none.** High | In: show it only for a sensitive tick, one panel, typed count; test with 5 HR people first; kill criterion below. The record proves it was **shown**, not **understood**. **Ask 4** |
| Neha | "This tick is yours to answer for" | Feels blamed, or refuses every tick. Medium | **Ask:** wording |
| Priya | Learns managers *may* see PAN | Fear, less candour. Medium | In: tell her what *is* chosen, plainly |
| Arjun | "Ask HR" | Feels distrusted. Low | In: same line for all |
| Neha | Ticks at DTC, nothing appears | Confusion. Medium | In: refuse with the reason (B5) |

## 9 · Regulatory read (I am not a lawyer)

1. **Regime:** DPDP (security, notice, retention); employment law (statutory registers, EPF/ESIC, Income Tax KYC).
2. **Whose duty:** the **customer's**. D5: they decide what to do with the data (the *controller*); we run the software on their behalf (the *processor*). The slice helps them by recording what they were told. **Counsel's letter does not say D5 is sound. It says zero access.**
3. **Newly possible:** identity images held for years; a delete job; a manager seeing bank or PAN. Each is a compliance event.
4. **Honest downside.** On the front page: "software let an admin show managers staff bank details after a warning". Defensible only if the warning was real and the record exists.

**⚠ COMPLIANCE.** The product owner and counsel decide whether the EPFO/UAN exception covers DTC (Ask 1) and whether D5 stands (Ask 4). **The named compliance owner is `TODO` in `product-context.md` §5.** This blocks lifting the hold on invites with Aadhaar, and shipping Part B to any tenant.

## 10 · The WOW

On the joiner form, straight after Meera links Priya's Employee:

> **3 documents are now on Priya Nair's record.**
> Aadhaar — copied as sent. **Not masked.**
> PAN — copied.
> Bank proof — copied.
> Only HR can open these. The copies on this invite are deleted on 21 January 2027.

It replaces "Download anything you need to keep." A failed file reads **"Could not copy — add it on the employee record"** in the same list.

## 11 · Success criteria

| Measure | Baseline | Target | How |
|---|---|---|---|
| Joining documents on the Employee record at hire | **0** (photograph only) | 100% of files on the invite, read back after day 46 | Test, then a one-time count after the five DTC copies |
| Logins that can open a copied file and should not | **Unknown, measure first** | **0** of: store manager, line manager, peer, other employee, by portal, Desk, direct link | Real-HTTP door test on a fresh site |
| DTC invites still on legal hold | 3 of 3 | 0 before 19 January 2027, each read back | Manual check, per invite |
| First 10 hires showing "Could not copy" | Unknown | 0 | The result line, logged |
| Sensitive ticks with a complete record | n/a | 100%; a tick with no record cannot save | Test |
| Of 5 HR testers, those who can say how many people a tick reaches and that openings are recorded | n/a | 4 of 5 or more, before B ships | The UX experiment (`01a` §5.4) |

No AI in this slice. No logins or page views.

## 12 · Subtract pass

**Removed:** the HR request inbox, a history list, "who opened my documents", a Payroll role, per-field audiences, a CXO tile, a masker, Hindi for the warning. **Kept after challenge:** the stored record (D5 fails without it); the delete switch for the clock (the one place a switch earns its keep); the Employee hold tick (the 5 years carries the same duty to keep evidence for a claim). **Would remove if allowed:** Part C. It cannot fire at DTC before 2031. It stays because the product owner kept it, and it ships with deleting off.

---

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| **Ask 1** | Aadhaar: copy as sent under counsel's EPFO/UAN exception and say "not masked"? I recommend yes, with counsel confirming for DTC in writing | Product owner, counsel | Lifting the hold on invites with Aadhaar |
| **Ask 2** | Should the picker list date of birth, salary and bank in the first release? I recommend no | Product owner | Part B's field list |
| **Ask 3** | DTC payroll staff are HR Managers; counsel wants PAN/UAN only. Accept for DTC? | Product owner | Claiming we meet counsel's rule 5 |
| **Ask 4** | Is a record that the warning was *shown* enough for D5? | Product owner, counsel | Shipping B to any tenant |
| Q5 | May Priya replace a copied document? I recommend no, only "tell HR this is wrong" | Business analyst | Her card |
| Q6 | How many DTC logins hold read on `Employee`? A read-only count | Security engineer; needs her go for DTC data | The size of the Part A risk |
| Q7 | Who is the named compliance owner? | Founder | Every ⚠ COMPLIANCE flag |
| Q8 | Does DTC fill `relieving_date` for leavers? | DTC HR | Part C |
| Q9 | Are agency workers covered by this flow? | Product owner | Inclusiveness |

## Assumptions

- `[ASSUMPTION]` The job sentence is HR's voice, not a quote.
- `[ASSUMPTION]` The joiner's file name carries its document type (`joiner-<row>-<type>.<ext>`, from the 082 brief). Nobody has read the form that creates it.
- `[ASSUMPTION]` DTC is the only live tenant for this feature (memory index; not re-checked).
- `[ASSUMPTION]` `frappe.db.get_value` ignores field permission levels. Inferred; B5 must prove it.

## Kill criteria

Stop and go back to the product owner if:

- The engineer cannot find a home for copied files that Arjun cannot reach, **without a new app or without narrowing DTC's Employee read**.
- Two or more of five HR testers cannot say how many people a sensitive tick reaches. The warning is theatre. Do not ship B.
- A tick on a field DTC has locked shows the value, and the fix is not small.
- A copy loses its bytes after the invite delete (OPS-1).
- Counsel says unmasked Aadhaar may not be kept for DTC. Then Aadhaar stays off the copy and those holds need a new decision.

## Handoff

- **UX designer:** one result screen, one dialog (B3), one card. No new page.
- **Security engineer:** the real-HTTP door list, the export routes, Q6, B5, and the privacy of the record itself (it holds names).
- **DevOps:** OPS-1, OPS-2, OPS-5 and OPS-8 become acceptance criteria, not advice.
