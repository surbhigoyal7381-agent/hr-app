---
slice: 100-employee-documents-and-visibility
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-07
status: draft
ticket: ALV-585
risk_tier: 1 (usage-discipline §1: who sees what, personal data, retention and deletion)
inputs: [00-decisions.md (D1-D13), 01-product-brief.md, 01b-ux-design.md incl. §12, prototype-v2 (file read), 01c-security-privacy-requirements.md, 07-devops-inputs.md §1-§3 + D13 addendum, docs/legal/2026-12-07-counsel-answer-joiner-documents.md]
---

# 100 · Functional spec: a joiner's papers stay on their record, managers see only what the customer chose, and the employee can send what HR is waiting for

All people are invented: **Priya** (new joiner, Store Assistant, Noida store), **Arjun** (her store manager), **Neha** (DTC's System Manager, an IT person), **Meera** (HR Manager).

## Corrections after sign-off

| Date | What | Why | Where it changed |
|---|---|---|---|
| 8 Dec 2026 | **AC-114 first specified a privacy leak.** It said the reason HR types when removing a document goes in a "Comment on the Employee". Now: a read-only `reason` field on `Alvoraa Photo Access Log`, HR Manager and System Manager only, written before anything is removed. | A Comment is readable by anyone who can read the Employee: manager, peer, employee. A removal reason can name a visa problem, a name mismatch or a disciplinary note. Counsel, 7 Dec 2026: zero access for managers, supervisors and peers. **Review missed it; the test engineer found it** (`04-test-report.md` D1; `03-implementation-notes.md` D2). | AC-114, section 10.2 paragraph after the access-log table, W10 dialog text, the audit table row "Who removed a document and why?", traceability row PRIV-12. **The same wrong text remains in `00-impact-analysis.md:242` and `03-implementation-notes.md:205` (as a test name to avoid); do not copy from them.** |
| 8 Dec 2026 | **AC-17 and AC-75 banned a word where they meant to ban a claim.** They said "masked" may appear only inside "Not masked" or "Nothing is masked". Now: no string may claim **our copy** is masked, hidden, protected or secure; the slice 079 sentence at `www/joining.html:226` ("Use the masked copy if the issuer offers one. For Aadhaar, download the masked Aadhaar from the UIDAI website.") is named as permitted; comments are not tested. | The aim is never to claim our copy is masked, because we have no masker (dropped 2 Nov 2026) and counsel asked about masking on 7 Dec 2026. The sentence asks the joiner to send a masked card; it makes no claim about our copy. Obeying the old wording would have deleted our only control that nudges joiners to send masked Aadhaar. The test also tripped on an HTML comment (`joining.html:211-217`) that no one sees. **Found by a test, not by review.** | AC-17, AC-75 |
| 8 Dec 2026 | **AC-17 and AC-75 widened again, on the product owner's decision D29.** The permitted list was "Not masked", "Nothing is masked" and the slice 079 sentence. It now also permits the Positions warning in `alvoraa_portal/public/js/ess/portal.js` line 10107 ("shows {0} the whole document image, not a masked number.") and line 10650 ("A reader given one of these opens the whole document image, not a masked number. ..."). The ban on any claim that **our copy** is masked, hidden, protected or secure is unchanged. | Both sentences warn the reader that the whole image is visible. They say the opposite of a claim. The test engineer's round 3 test went red on exactly these two strings (`04-test-report.md`, "Still broken" item 2). Read in the source this session: both lines. | AC-17, AC-75 |
| 8 Dec 2026 | **AC-60's word ban relaxed for one sentence, on D29.** "consent" is now allowed in one fixed sentence that says the recorded choice is **not** consent. "informed", "your responsibility" and "answer for" stay banned everywhere, and "consent" stays banned in every other string. | Banning the word stopped us saying the true thing: the record proves the browser sent the warning version, not that anyone read it or agreed (spec 7.6). | AC-60 |
| 8 Dec 2026 | **AC-60's exempt wording corrected to the product owner's own text, the same day.** The first version of the exemption used a sentence the analyst proposed ("This record is not employee consent."). It is now "This is not consent. It is a record of your choice.", the text shown to her when she decided D29. | The analyst did not choose this sentence and the criterion must not read as if they did. | AC-60 |
| 8 Dec 2026 | **D39.1 and D40.2: a generic warning on every newly ticked document type, plus the named one for Aadhaar and PAN. D40.1: the card says "Kept for at least {N} years after you leave."** New AC-125 and AC-126. AC-47, AC-53 and the record table are read with them. | Product owner, D39 and D40. The name-based warning let a type called "Identity Card" be ticked with no warning and no record. The old card sentence promised a deletion nothing does. | AC-47, AC-53, AC-69, AC-85, AC-125, AC-126 |
| 8 Dec 2026 | Note only: the engineer confirmed the AC-114 work needs no revisit. A PRIV-1 question resolved in the spec's favour (code changed to match; the test engineer withdrew its claim). No spec change. | | none |

`00-decisions.md` is the product owner's own record and no agent may edit it, so this correction is recorded here.

**Labels.** **proven** = I read that file and line this session. **inferred** = follows from what I read. **not checked** = I did not look, or could not. `[ASSUMPTION]` = my working guess. `⚠ DECISION` = the product owner decides; every one has a **fail-closed default** so nobody waits (section 19). `⚠ COMPLIANCE` = counsel or the compliance owner decides. **I am not a lawyer.**

**What I read.** Worktree `/Users/mac/hr-app/.claude/worktrees/alv585-employee-documents`, branch `alv585-employee-documents` at `c1c5fbd1`. Source read in that worktree. Frappe read inside container `hrlocal-bench`, **Frappe v16.33.1**; production pins **v16.35.0** (`deploy/Dockerfile:50`, per `07` §1), which I did **not** read. The prototype I read is the local file `/Users/mac/hrlocal-data/prototypes/100-employee-documents-and-visibility/prototype-v2.html`. **I could not open the published artifact link** (https://claude.ai/artifact/L4ernZSUFhcstYMWupav4M); I assume it is the same file. **Not checked.** Nothing was run against dev or production. No test for this slice exists yet.

---

## 0 · Read this first

**Bad news first.**

1. **The employee can delete her own uploaded file today, in every status, by a plain REST call.** Role `All` holds `create, delete, read, write` on `File` (`frappe/core/doctype/file/file.json`, read in the container), and `File.has_permission` returns True for the file's owner for every right (`file.py`, `has_permission`, lines 989-1022 of the container copy, read). D12 says "never delete, in any state". **It is not true today and the slice must make it true** (AC-23, AC-93). Proven by reading; **not run**.
2. **The 03:00 job re-opens a filed document with no person and no record, and the loop never ends.** `expire_documents` (`employee_documents.py:224-258`) sets `Received`/`Verified` rows past `expiry_date` to `Expired`. Priya then uploads her renewed passport. `attach_document` (lines 160-178) sets the row `Received` **and leaves the old `expiry_date` in place**, so the next 03:00 run (and the next Employee save, `validate_documents` line 114) flips it straight back to `Expired`. Under D12 + D13 she is chased and can replace again, for ever, until HR edits a date. **A bug D12 and D13 would otherwise make daily.** Fixed in AC-96.
3. **A tick on salary, bank or PAN shows a field our own lock hides everywhere else.** `leaver_report.py:88` and `positions_profile.py:115` read with `frappe.db.get_value`, which asks no permission question (`database/query.py:233` default `ignore_permissions=True`, `:260`). `employee_field_rights.py:66-70` puts 13 fields at level 1, HR Manager alone. **Of the six private fields the prototype draws, three are level 1** (`pan_number`, `bank_ac_no`, `ctc`); three are not (`personal_email`, `permanent_address` at level 0; `date_of_birth` at level 2). Ticking the three level-1 fields is the real widening. Ticking the other three moves an exposure that exists already to a new screen. **That is the honest staging line**, and section 19 DEC-2 says what ships by default.
4. **The existing document notice emails every enabled HR Manager on the site**, with no company or branch filter, naming the person in the subject (`employee_documents.py:261-300`). D13 would make that daily. The chase must not reuse it (AC-107, AC-108), and the existing one-off notice is scoped in the same release (AC-104).
5. **A refused employee upload still writes the bytes**, because the portal posts to Frappe's generic `upload_file` first (`portal.js:5229-5243`) and calls `attach_my_document` after. D12 is only real if we take the bytes in our own endpoint (AC-89).
6. **`attach_my_document` takes any `file_url` from the caller** and does not check the file is theirs (`hr_api.py:4199-4210`). **Inferred, not run:** a caller who knows another person's private file address can point their own row at it. The new endpoint takes **bytes only** (AC-94).
7. **The existing `verified_on`/`verified_by` are wiped on the next Employee save once a row is `Expired`** (`validate_documents`, lines 106-113: any status other than `Verified` clears them). So the proof of who verified a passport disappears before anyone can ask for it. AC-100.
8. **OPS-7 in `07` is slightly wrong.** It says the invite's typed details are erased "the night after" the copy. The copy leaves the invite's own files in place (they are copied, not moved), and `_still_holds_its_documents` (`joiner_housekeeping.py:143-158`) keeps the hired row while files remain. The erase comes **after the invite's own 45-day file clock**, not the night after the copy. The release note must say that.
9. **The fix to the 996 wrongly-`Expired` DTC rows (7 December 2026) is already done**, on the product owner's instruction; the undo list is `/Users/mac/hrlocal-data/alv585/alv585-expired-to-verified-2026-12-07.json`. After it, D13's first daily chase at DTC is **226 documents and 9 people** (the lead's figure, not re-queried by me; down from 1,221 and 250). `mute_emails` is 1 on DTC, so no mail leaves today; the product owner plans to set mail up on 8 December 2026.
10. **I cannot say how many DTC logins hold read on `Employee`** (OQ-2, open since 4 November). Nothing in this spec depends on the count, because the safe home (section 7.3) removes the dependency. **Not checked.**
11. **Existing documents HR attached in Desk stay attached to `Employee`** and remain readable by anyone who can read the Employee (`file.py`, `has_permission`, ends at the parent's read). This slice does not move them. **At DTC that is about 995 files** (offer letters, CVs, Aadhaar and PAN) per the lead's 7 December figure, not re-queried. See DEC-22.
12. **The approved prototype has no screen for D12 or D13** (the chase item, the HR "earlier copy" line, HR removal, the team-card footer). Those words are mine and are listed in section 10.8 for the product owner's yes. **Definition of Ready: two boxes fail** (section 22).

**What I recommend dropping** (the product owner kept all three parts; these are pieces inside them, and each is hers to decide):

| Drop | Why | What stays |
|---|---|---|
| **The delete branch of Part C, its second switch and the Employee hold.** | Nobody at DTC can reach five years past exit before 2031 (live since October 2026). The code would sit untested for four years and could delete identity documents on its first real night. A hold checkbox with no job reading it is "a status nothing reads". | The setting, the count-only nightly line, the leaver-date rule. Delete branch + hold return in a slice dated **before 1 January 2031**. ACs marked `[IF KEPT]` are written anyway, so her choice costs nothing to follow. |
| **The per-employee cap of 10 files** (OPS-15). | After an upload the row is `Received` and locked. The only way to upload again is for HR to reject it. HR's own action is already the brake; the size limit and rate limit cover the rest. | Size 5 MB, type by first bytes, rate limit, status check. |
| **A `Notification Log` bell row for the chase.** | `07` OPS-35: a stored row can linger; the derived task cannot. | The derived task plus one email. |
| **The employee's pre-expiry email** ("expires soon"). | Under D12 the employee cannot act on a `Received`/`Verified` row. D13's own sentence: if they cannot act, leave them alone. | HR still gets the pre-expiry notice, scoped (AC-103). |

---

## 1 · The epic, and who it touches

**Epic.** *Joiner documents on the Employee record, kept for the right time, seen by the right people, and sent by the right person.* One slice, four parts, built in this order: **A** the copy at hire, **D** the employee's upload and the daily chase, **B** the two visibility settings, **C** the 5-year clock. (The brief's order was A, B, C; D12/D13 arrived after it. D goes before B because D12's server check and the safe home are shared with A; B is the riskiest and goes last of the live-data parts.)

**Cross-module reach (named, as the agent brief asks).**

| App | Touched? | How |
|---|---|---|
| `hrms` | **Yes** | `alvoraa_employee_documents/employee_documents.py` (D12 rule, expiry job, chase), `Employee Document` JSON (2 new fields), `alvoraa_org_structure/settings.py` + `people_fields.py` (two keys, allow-lists, new retention keys), `alvoraa_hr_core/access.py` (read only: `employee_in_scope`), `hooks.py` (one cron line) |
| `alvoraa_portal` | **Yes** | `joiner_to_employee.py` (copy), `employee_documents_read.py` (HR path, employee reader), `leaver_report.py` + `positions_profile.py` (readers), `people_settings.py` (counts, record), `hr_api.py` (`get_my_documents`, upload), `inbox_api.py` (one new Part), `joiner_housekeeping.py` (retention pass), `portal.js`, `alvoraa_joiner_submission.js`, `joining.html` |
| `erpnext` | Read only | `Employee` fields (`ctc`, `bank_ac_no`, `date_of_birth`, `reports_to`, `relieving_date`, `status`, `user_id`) |
| `frappe` | Read only | `File` permission and hash behaviour; `Version` |
| `alvoraa_goals`, `alvox_compensation` | **No** | Not touched. `ctc` is read as a display field only; no Salary Structure, Salary Slip or compensation record changes |
| New app / new DocType | **No** | None (SEC-13) |

**HRMS domains touched:** org structure (reports_to, branch scope), onboarding (joiner to Employee), documents, and the retention clock for leavers. **Not touched:** leaves, attendance, payroll, appraisals, goals, learning. `ctc` is shown, never changed.

**Personas (seven, because the permission matrix is the feature):**

| Persona | Count at DTC | What they do here |
|---|---|---|
| **CXO** (all companies) | `[ASSUMPTION]` same as System Manager scope | Nothing new. No tile. A count of "sensitive fields shared" would read as ranking HR |
| **System Manager** (Neha) | not counted | Chooses what managers and Positions readers see, and the retention years |
| **HR Manager** (Meera) | **not counted. At DTC payroll also hold it (memory note, not re-read; A3)** | Links the invite, opens any document in their scope, removes an unneeded one |
| **HR User** | not counted | Today refused by `_require_hr` (`hr_api.py:3640-3645`, read). Stays out unless DEC-3 says option B |
| **Line manager / store manager** (Arjun) | not counted | Sees only the ticked fields of direct reports. Never a document image (D11) |
| **Positions reader** | `position_readers()["people"]`, 7 in the prototype sample | Sees ticked fields and ticked document types for their company and branch |
| **Employee** (Priya) | all active, with a login | Sees her own papers, sends what is asked, cannot delete |

## 2 · Question the ask

**Symptom or cause?** The brief names a real deadline and a real hole: DTC's joiner files are deleted at day 45, and a hired invite's documents "are NOT moved". That is the cause, and it is solved by the copy (Part A).

**What decision does each surface drive?**

| Surface | Who decides what | Could the system act instead? |
|---|---|---|
| Chase email + "Pending for you" item | The employee decides to send a file | Yes, and it does: the Replace button is the action. The reminder is only a pointer to it |
| "Managers can see" standing line | Neha decides whether to keep a tick | No. A person must judge |
| Nightly count of leavers past 5 years | Nobody, today. It is a number in a log | It would act only with the delete branch (dropped above) |

**One honest warning about D13.** The brief's "employees do not send documents" is **not** traced to a cause. Before the 7 December fix, 1,221 documents and 250 people would have been chased, because a data error marked 996 rows `Expired`. The daily chase is only as good as the status data under it. That is why the chase ships **off**, counts first, and is turned on by a person (AC-109).

---

## 3 · Gap analysis (what Frappe HR and our apps already do)

| # | Requirement | What exists today (read) | Verdict | Cost |
|---|---|---|---|---|
| G1 | Copy joiner files onto the Employee | `link_the_employee` copies **only the photograph** (`joiner_to_employee.py:145-235`). The checklist is `Employee.employee_documents`, one `Pending` row per applicable type (`employee_documents.py:44-53`). Frappe shares bytes by `content_hash` and `is_private` (`07` S1, proven there) | **Extend** the existing function | M |
| G2 | A home managers cannot read | `Employee Document` is a child table with **no permission rows** (JSON, read); `File.has_permission` ends at the parent's read (`file.py`, read); `Employee` has no row-narrowing hook (01c §1, proven by enumeration there) | **Extend, no new DocType**: a private `File` with no parent (section 7.3). If the door test fails, ask the product owner before building a DocType | M |
| G3 | HR opens a copied document, logged | `open_employee_document`: five checks, 60/hour, one log row per viewer per document per day (`employee_documents_read.py:131-264`) | **Extend**: add an HR role path | S |
| G4 | The employee views her own document | `get_my_documents` returns the raw `attachment` URL (01c worry 3; `portal.js:5188`) | **Build new, small**: one own-row reader | S |
| G5 | Two settings, chosen apart, with a record | Both keys exist and are in `ACCESS_GRANTING` (`settings.py:256-308`, read); a `Version` row is written before `set_default` in one transaction (`settings.py:628-639`, read) | **Configure + Extend**: widen the lists, add two entries to `Version.data`. **No new table** | M |
| G6 | The warning's audience numbers | Positions: `position_readers()` (`people_settings.py:255-270`). Managers: only "active people who have a manager" (`people_settings.py`, `manager_sees_people`), which counts the people **shown**, not the managers **looking** | **Extend** + one new count (R2, section 7.5) | S |
| G7 | Readers honour the choice | Both readers intersect the list again (`people_fields.allowed`) but read with `db.get_value` (no permission) | **Extend** | M |
| G8 | Log a manager's read of a private field | Not found. The photo and document logs exist (`alvoraa_photo_access_log.json`, 9 `source` options, read) | **Extend**: one `source` option on an existing Select | S |
| G9 | 5-year clock | `joiner_housekeeping.run_daily` (read); `Employee.relieving_date` exists (`employee_field_rights.py:52` lists it; `leaver_report` and `positions_profile` read it); **no hold on Employee** (`alvoraa_legal_hold` exists on Employee Checkin only: `field_checkin.py:1185`) | **Extend** (count). Hold + delete `[IF KEPT]` | M (count) / L (delete) |
| G10 | D12 on the server | `attach_document` checks owner and `collect_from` only (`employee_documents.py:160-178`). `OPEN_STATUSES` is exactly D12's three states (line 18) | **Extend**: one shared predicate | S |
| G11 | Employee upload | Portal posts to `upload_file`, then `attach_my_document` (`portal.js:5229`, `hr_api.py:4199`). `expense_evidence.py` already takes bytes in its own endpoint | **Extend**: copy that pattern | M |
| G12 | D13 pending item | "Pending for you" is built from `inbox_api.parts()`; `_part_policies` is the same shape (employee's own to-do, derived, never stored) (`inbox_api.py:1020-1078`, read) | **Extend**: one new Part. **No `ToDo`, no new page, no stored task** | M |
| G13 | D13 daily email | `expire_documents` + `_notify` (not reusable: all HR Managers). `frappe.sendmail` and the scheduler exist | **Extend**: new job step on its own cron line | M |
| G14 | HR removes an unneeded document | Nothing. In Desk HR can clear the row's Attach field, which leaves the `File` and its bytes behind | **Build new, small** (one endpoint) | S |
| G15 | Block bulk download | `frappe.core.api.file.zip_files` is whitelisted and has no export check (`07` export table, proven there). `override_whitelisted_methods` pattern exists (`alvoraa_portal/hooks.py:1046-1057`, per `07`; I did not re-read it) | **Extend** | S |
| G16 | Joiner's notice sentence | `joining.html:279` string `keeps` | **Configure** (copy) | S |
| G17 | Employee card | `loadMyDocuments` (`portal.js:5169-5204`) | **Extend** | S |

**Summary.** Of 17 rows, **1 is configuration only (G16)**, **14 extend code that exists**, and **2 are small new endpoints (G4, G14)**. **No new DocType, no new app, no new audit table, no cache, no scanner, no `ToDo`.** Two new fields on `Employee Document` (section 7.1) and three to four new settings keys (section 7.2).

**Single source of truth.** Where two things say the same, one wins:

| Question | Source of truth | The other stays in step by |
|---|---|---|
| "Can the employee act on this row?" | **one function** (section 4) | all four call sites call it; a test fails if one writes its own status list (AC-86) |
| "Who is a manager?" | **one count function** (section 7.5) | the Managers dialog line and the warning both call it (AC-50) |
| "Who may open a copied document?" | **one role constant** (SEC-7, AC-25) | every endpoint calls it |
| What a manager / Positions reader may see | the two `DefaultValue` keys | the reader intersects the allow-list again (AC-61, AC-62) |

---

## 4 · One rule, not two lists (D12 and D13)

> **If the employee can do something about a document, we ask them to. If they cannot, we leave them alone.**

D12 (may replace) and D13 (is chased) are the same sentence applied twice. Written as two lists of three statuses they would drift the first time someone adds a fourth status. So **the spec defines one predicate and uses it four times**:

**`employee_can_act(row)` is true when all of these hold:**

1. `row.status` is one of `Pending`, `Rejected`, `Expired` (the existing constant `OPEN_STATUSES`, `employee_documents.py:18`, proven);
2. the document type's `collect_from` is `Employee` (`Employee Document Type.collect_from`, Select `Employee/HR/Store Admin/Manager`, default `Employee`; `attach_document` already refuses otherwise, lines 166-168);
3. the employee's status is `Active` and the employee has a `user_id` (a login). `hr_api._get_employee` already refuses everyone else (`hr_api.py:305-313`, proven).

| Call site | What it does with the answer |
|---|---|
| `attach_document` (server) | refuses the upload when false (AC-87) |
| `get_my_documents` → `can_upload` | draws Upload/Replace only when true. Replaces `status != "Verified"` at `hr_api.py:4192` |
| the "Pending for you" Part | lists the row when true (AC-106) |
| the daily chase job | emails about the row when true (AC-105) |

**Story.** HR asks Priya for her passport: the row is created `Pending`. From the next morning she is chased, and "Passport" sits in her pending list. She uploads a photo. HR marks it `Received` and **both stop at that moment**; her Replace button goes too. HR marks it `Rejected` because the number is unreadable, and **both start again**. She sends a clear scan, HR marks it `Received`, then `Verified`. Three years later the passport's expiry date passes, the 03:00 job sets `Expired`, and both start again by themselves, because once more there is something she can do. A document **HR** collects (`collect_from = HR`) is never chased, because she cannot send it.

**Test (AC-86):** a table of 5 statuses × `collect_from` Employee/HR × employee Active/Left (20 rows) asserts the predicate; a second test fails if any of the four call sites contains its own tuple of status names.

---

## 5 · Process flows

### 5.1 The hire (Part A)

1. Meera saves Priya as an Employee (existing). On the invite she clicks **Link the employee record**, picks the Employee.
2. The dialog shows who she is about to link, **with designation, branch and joining date**, and **every file by name**. *Decision point:* wrong person? She cancels. **Nothing is copied.**
3. She clicks **Link it**. In one request: the link is made; each file is copied (new private `File`, safe home); each checklist row is filled and set `Received`; the photograph becomes the staff picture (existing).
4. The result lists one row per file: **Copied**, **Already there**, or **Could not copy**.
5. *Unhappy:* a file fails. The link still stands (it is terminal, and a photograph "must not block a hire", `joiner_to_employee.py` docstring). The original stays on the invite until its own 45-day date, and the screen says so. Meera adds the file by hand on the Employee record.
6. 45 days after the link (the job's own date) the invite's copies are deleted. **Priya's copies stay**, because they share the bytes through `content_hash` (AC-3).

### 5.2 The choice (Part B)

1. Neha opens "People › What people can see". Two cards.
2. She ticks details on one card. If any tick is a **new private** one, the button reads **"Review and save"** and shows the warning panel. Otherwise the button saves.
3. The panel names each detail, says who sees it and how many, says "This is not a lock", and (for Aadhaar and similar) says nothing is masked.
4. She clicks Save. **The server recounts the audience.** If it differs from what the panel showed, it refuses once and redraws.
5. One `Version` row, with the count and the wording version, is written in the same transaction, **before** the setting changes. If that write fails, nothing changes.
6. Standing line on the card. Priya's card says what is chosen.

### 5.3 The employee's upload and the chase (Part D)

1. HR (or the hire) creates `Pending` rows. The 09:00 job and the "Pending for you" list **only start when the System Manager switches the chase on**.
2. Priya opens the portal. "Pending for you" says "1 document to send". She opens My profile, taps **Upload** on Passport.
3. Our endpoint: owner? status open? size? type? rate? then, and only then, writes the file. Row becomes `Received`.
4. HR looks. *Decision:* `Verified`, or `Rejected` (chase restarts).
5. *Unhappy:* Priya posts straight at the endpoint for a `Verified` row. Refused: "HR already has this document. Ask HR if it needs changing." No file is written.
6. *Unhappy:* her passport expires. 03:00 sets `Expired` and records who/when. The chase restarts next morning. She uploads; the old expiry date is cleared so the row stays `Received`.

### 5.4 The nightly 03:00 and 09:00 jobs

03:00 (existing line): expire rows; **write the change visibly**; log one line of counts; notify **scoped** HR only. 09:00 (new line): if the chase switch is on, one digest email per qualifying employee, each stamped `last_chased_on` as it goes; if off, log the count only.

---

## 6 · Epic and user stories

Sizes in points (1, 2, 3, 5, 8). No 8s. Each story is checked against INVEST in the table's last column: **I**ndependent, **N**egotiable, **V**aluable, **E**stimable, **S**mall, **T**estable. Prototype screens: **S1** hire moment, **S2** Managers card, **S3** Positions card, **S4** employee's own view (names from prototype-v2: "1 Hire moment", "2-3 Settings card", "4 My documents"). "none" = not drawn.

| ID | As a | I want | so that | Pts | Screen | SEC / PRIV / OPS | ACs | INVEST |
|---|---|---|---|---|---|---|---|---|
| **US-1** | Meera, HR Manager | the joiner's files copied onto Priya's record when I link her | nothing is lost at day 45 and I do not chase her again | 5 | S1 | OPS-1, OPS-7, 082 AC-13..17 | AC-1..9, AC-121 | passes; S borderline |
| **US-2** | Meera | to be told exactly which files, for whom, and what happened to each | I catch a wrong link and a failed copy before it costs a person their papers | 3 | S1 | SEC-6, PRIV-2 | AC-10..17, AC-122 | passes |
| **US-3** | Arjun's colleagues' privacy (a "must not" story): *As Priya, I must not have my Aadhaar open to Arjun, a peer, or any other employee* | a copied document with one door | counsel's "zero access for line managers" holds for documents, whatever Employee-read they hold | 5 | none (a control) | SEC-1, SEC-12, SEC-13, OPS-15 | AC-18..24 | passes |
| **US-4** | Meera | to open any copied document in my scope through the portal, one at a time, logged | I can verify and file it without a Desk back door | 3 | S1, S4 (HR drawer, undrawn) | SEC-7, SEC-10, SEC-14 | AC-25..31 | passes |
| **US-5** | Priya, joiner | to be told before I send a card how long it is kept | I decide knowing the truth | 1 | none (joining page string) | PRIV-7 | AC-32 | passes |
| **US-6** | Counsel's reader / HR Manager | bulk download and export closed through the product | no one lifts a whole identity file in one click | 3 | none | SEC-9, OPS-25..27 | AC-33..37 | passes |
| **US-7** | Neha / the product owner | the three held DTC invites copied and their holds lifted one at a time, with a read-back | no joiner's only copy is deleted | 3 | none (procedure) | OPS-28..30 | AC-38..42 | passes |
| **US-8** | Neha, System Manager | to choose what **direct managers** see, with a warning and a record | the customer's choice is informed and provable | 5 | S2 | SEC-4, PRIV-3, PRIV-4, OPS-9 | AC-43..60, AC-123 | passes |
| **US-9** | Neha | to choose what **Positions readers** see, separately | a tick for a team does not publish a field across the branch | 5 | S3 | SEC-4, PRIV-4, OPS-9, OPS-11 | AC-43..60, AC-123 (shared) | passes |
| **US-10** | Arjun, store manager (and a Positions reader) | to see only what was ticked, only for my own reports (or my scope), and every opening of a private detail recorded | the panel's promise is true | 5 | S2, S3 | SEC-2, SEC-3, SEC-5 | AC-61..67 | passes |
| **US-11** | Neha | the screen to stop saying "never offered" | the screen does not lie | 1 | S2, S3 | SEC-5 | AC-68 | passes |
| **US-12** | Priya | to see what is held, how long, and what my manager and Positions readers can see | I am not surprised | 3 | S4 | PRIV-12, PRIV-13 | AC-69..75 | passes |
| **US-13** | the product owner | the clock for 5 years after exit, counting only | the promise has a mechanism before it is due | 3 | none | PRIV-5, PRIV-6 `[IF KEPT]`, OPS-2, OPS-18..22 | AC-76..85 | passes; delete half `[IF KEPT]` |
| **US-14** | Priya | to upload a document HR is waiting for, from my phone, on a patchy network | HR gets it without my visiting | 5 | S4 | SEC-11, SEC-12, OPS-12..14 | AC-86..97 | passes; S borderline |
| **US-15** | Meera | an earlier copy kept when a new one is sent | what was filed is never destroyed | 3 | none (HR drawer line) | PRIV-8 ⚠ | AC-98..100 | passes |
| **US-16** | Meera | the nightly job to record what it unlocks, and to tell **only** HR in scope | I can answer "why can Priya suddenly replace this?" | 3 | none | PRIV-9, PRIV-10, OPS-36 | AC-101..104 | passes |
| **US-17** | Priya | to be reminded daily only while I can act, and see it in "Pending for you" | I send what is needed and am left alone otherwise | 5 | S4 + undrawn item | PRIV-10, OPS-31..37 | AC-105..113 | passes; S borderline |
| **US-18** | Meera | to remove an unneeded or wrongly linked document, with a reason on record | Priya's request to delete an extra paper, and a wrong link, have an answer | 2 | none | PRIV-12, SEC-6 ⚠ | AC-114, AC-115 | passes |
| **US-19** | Priya, after she leaves | not to be promised a screen I cannot open | no false promise | 1 | S4 | PRIV-13 | AC-116 | passes |
| **US-20** | the security reviewer | no new route, role, cache or copy beyond what is specified | surface stays small | 2 | none | SEC-13, PRIV-1, PRIV-11 | AC-117..120 | passes |

**Total: 65 points.** Order of building: US-3 first (it is the door everything stands on), then US-1, US-2, US-4, US-5, US-6, US-14, US-15, US-16, US-17, US-18, US-12, then B (US-8, US-9, US-10, US-11), then US-13, US-7 last (it is a procedure on a live customer and needs the rest).

### YouTrack-ready table (the user imports; I create nothing in YouTrack)

| Summary | Description | Persona | Pts | ACs | Requirements |
|---|---|---|---|---|---|
| Copy joiner files onto the Employee at link | Each file becomes a private File in the safe home, fills its checklist row as Received, shares bytes by hash. Per-file result. | HR Manager | 5 | AC-1..9 | OPS-1, OPS-7 |
| Hire dialog and result tell the truth | Exact words per prototype S1, with the named person, files, deletion date | HR Manager | 3 | AC-10..17 | SEC-6, PRIV-2 |
| Copied documents have one door | Door test, 12 refusals over real HTTP; employee reader; no URLs to the browser; no REST delete | Employee (must-not) | 5 | AC-18..24 | SEC-1, SEC-12 |
| HR opens a copied document through the portal | One role constant; HR path; log row; rate limit | HR Manager | 3 | AC-25..31 | SEC-7, SEC-10, SEC-14 |
| Joining page says the copy is kept 5 years | One string, one test | Joiner | 1 | AC-32 | PRIV-7 |
| Close bulk and export routes | zip_files block; export routes recorded; honest claim | HR / counsel | 3 | AC-33..37 | SEC-9, OPS-25..27 |
| Lift the three DTC holds, one at a time | Read-back checklist per invite | System Manager | 3 | AC-38..42 | OPS-28..30 |
| Managers setting with warning and record | Panel, counts, record in the same transaction | System Manager | 5 | AC-43..60 | SEC-4, PRIV-3/4, OPS-9 |
| Positions-readers setting, separate | Same, own key, own count | System Manager | 5 | AC-43..60 | SEC-4, OPS-9/11 |
| Readers honour the tick and log private reads | Intersect twice, scope, one log row per viewer per day | Store manager | 5 | AC-61..67 | SEC-2/3/5 |
| Replace the two false sentences | Strings and a test | System Manager | 1 | AC-68 | SEC-5 |
| Employee's documents card | Lines, sheet, states | Employee | 3 | AC-69..75 | PRIV-12/13 |
| 5-year clock, count only | Setting, nightly count, no delete | Product owner | 3 | AC-76..85 | PRIV-5/6, OPS-2/18..22 |
| Employee upload through our own endpoint | D12 on the server; size, type, rate; safe home | Employee | 5 | AC-86..97 | SEC-11/12, OPS-12..14 |
| Keep the earlier copy on replace | `earlier_copies`; HR opens both | HR Manager | 3 | AC-98..100 | PRIV-8 |
| Nightly job records and scopes | modified stamp, log line, scoped HR only | HR Manager | 3 | AC-101..104 | PRIV-9/10, OPS-36 |
| Daily chase and "Pending for you" item | Predicate, switch, digest, stamp, derived task | Employee | 5 | AC-105..113 | PRIV-10, OPS-31..37 |
| HR removes an unneeded document | Reason, log row, permanent delete | HR Manager | 2 | AC-114/115 | PRIV-12, SEC-6 |
| Leaver gets no false promise | Drop the leaver line | Employee | 1 | AC-116 | PRIV-13 |
| No new surface | Guard tests | Security reviewer | 2 | AC-117..120 | SEC-13, PRIV-1/11 |

---

## 7 · Data model

### 7.1 New fields (two, both on a doctype we own)

`Employee Document` (child table of `Employee`; JSON read: `istable: 1`, empty `permissions`, fields `document_type, status, attachment, document_number, issue_date, expiry_date, received_on, received_by, verified_on, verified_by, remarks` among others).

| Fieldname (proposed) | Label | Type | Reqd | Default | Notes | Why an existing field cannot carry it |
|---|---|---|---|---|---|---|
| `earlier_copies` | Earlier copies | Long Text, `hidden: 1`, `read_only: 1`, `no_copy: 1` | no | empty | A JSON list. Each item: `{file, replaced_on, status_before, received_on, received_by, verified_on, verified_by}`. `file` is the `File` document name, **never a URL or a document number** | `attachment` holds one file. `remarks` is HR's free text and **the employee already reads it** (`get_my_documents` returns `remarks`, `hr_api.py:4157-4196`). A history inside `remarks` would be shown to her and could be typed over. Needed only if DEC-1 stands |
| `last_chased_on` | Last chased on | Date, `hidden: 1`, `read_only: 1`, `no_copy: 1` | no | empty | Set in the same transaction as the email is queued | `Notification Log` cannot prove it (a muted site queues nothing; `07` D13 §2). Without it a re-run double-sends |

**No other new field on `Employee Document`.** Specifically no `chase_started_on` (DEC-6) and no "superseded" status.

`[IF KEPT]` one Custom Field on `Employee`: **`alvoraa_legal_hold`**, Check, default 0. The name already exists on `Employee Checkin` and in `expense_evidence.py:193` ("so one grep finds every holder"). Created in an `after_migrate` hook like `field_checkin.py:1185`. **The field must also be added to `employee_field_rights.LEVEL_1`**, otherwise the migrate lock puts every unlisted Employee field at level 2, which HR User can write (`employee_field_rights.py` `SELF_EDITABLE` comment: "Every other Employee field that holds a value is put at level 2"; **inferred**, engineer to confirm on a copy).

### 7.2 Settings (all `DefaultValue` keys in `settings.py`, all in `ACCESS_GRANTING`, `RULE_FOR_KEY`, `LABELS`, `DEFAULTS`)

| Key | Status | Value | Who changes | Notes |
|---|---|---|---|---|
| `alvoraa_manager_sees_team_details` | **exists** (`DEFAULTS`, `settings.py:112`; `people_fields.LIST_KEYS`) | comma list of field names | System Manager only | allow-list widens (7.4) |
| `alvoraa_positions_profile_fields` | **exists** (`settings.py:92`) | comma list | System Manager only | allow-list widens (7.4) |
| `alvoraa_positions_document_types` | **exists** | comma list of `Employee Document Type` names | System Manager only | unchanged. Document images stay here only (D11) |
| `alvoraa_employee_document_years` | **new, proposed name** | integer 5 to 8; default **5** | System Manager only | PRIV-5. Range-checked like `_DAYS` (`settings.py:549-568`). Blank and "for ever" refused |
| `alvoraa_document_chase_on` | **new, proposed name** | `0` or `1`; default **0** | System Manager only | One switch for **both** D13 surfaces (AC-109). A typo must not read as "on" (same rule as `alvoraa_joiner_form_on`) |
| `alvoraa_employee_document_delete_on` | `[IF KEPT]` **new, proposed name** | `0` or `1`; default **0** | System Manager only | Cannot be set to 1 while no count has ever been logged (OPS-19) |

Because all are in `ACCESS_GRANTING`, each change gets a `Version` row for free (`settings.py:628-639`, proven). **Rule ids** for refusals and the security log, proposed so one grep finds them: `100-SEC-4` (the two visibility keys, which already carry `078-SEC-5` and `089-SEC-3`: **keep their existing ids**; only the new keys get `100-PRIV-5` and `100-OPS-33`).

### 7.3 The safe home (SEC-1), said exactly

- **A copied document is a `File` row created by our code with `content=`**, `is_private = 1`, and **no `attached_to_doctype` and no `attached_to_name`**. `content=` makes Frappe set `content_hash` and share bytes with the joiner's file (`07` S1, S4, proven there; `file.py` `save_file`, not re-read by me).
- **The row's own pointer** is `Employee Document.attachment` = the new file's `file_url`.
- **Why that is a door of one.** `File.has_permission` for a non-owner who has no share and a file with no parent ends at `return False` (`file.py:989-1022`, read: the only path that returns True for a stranger is the `attached_to` block, which is skipped). The File list query for a user who holds the system user role shows an unattached private file **only to its owner** (`get_permission_query_conditions`, `file.py:1025-1040`, read). **Inferred, not run.** The door test (AC-18) is the proof.
- **The owner must not be the employee.** Frappe lets the file's owner delete it (`has_permission`, owner branch) and role `All` holds `delete` (`file.json`). So after insert the owner is set to `Administrator`. **The mechanism is the engineer's; the oracle is AC-23.** `[ASSUMPTION]` that Frappe keeps a preset `owner` on insert; if not, `frappe.db.set_value("File", name, "owner", "Administrator")` after insert.
- **Same home for the employee's own upload** (answers Q7 and DV15): our endpoint writes the same kind of row. D10's exposure objection then falls away for **new** uploads, because they never sit on `Employee`.
- **Consequence for HR, stated plainly.** The Desk "Attach" link on a copied row will **refuse** a person who is not the owner, including every HR user. HR opens copies through the portal reader (AC-26). The release note says so.
- **If the door test fails**, the fallback is a new DocType whose read is HR only. **That needs the product owner's yes before it is built** (brief kill criterion).
- **Not checked:** whether anything in Frappe or our apps sweeps unattached private files. The engineer greps both for a job that deletes `File` rows with no `attached_to_doctype` and reports the result before build.
- **Not changed by this slice:** files HR already attached in Desk stay on `Employee` (DEC-22).

### 7.4 What a tick can offer (D7, D9, D11): the field list, named from source

The prototype draws exactly **six private fields** and **two private documents**. D7 says every field is tickable; the approved drawing names these. The permission level column is read from `employee_field_rights.py` (`LEVEL_1` line 66; `LEVEL_2` line 52; `SELF_EDITABLE` line 74).

| Screen words (prototype) | Fieldname | Level (who else can already read it) | Real widening? | Offered by default (DEC-2) |
|---|---|---|---|---|
| Personal email | `personal_email` | 0 (everyone who reads the record) | No, new screen only | **Yes** |
| Permanent address | `permanent_address` | 0 | No | **Yes** |
| Date of birth | `date_of_birth` | **2**: every role that reads Employee | No, new screen only | **Yes** |
| PAN number | `pan_number` (India regional custom field; exists only where that pack is installed, `people_fields.py` comment) | **1**: HR Manager alone | **Yes** | **No, withheld** |
| Bank account number | `bank_ac_no` | **1** | **Yes** | **No, withheld** |
| Salary | `ctc` ("Cost to Company (CTC)", Currency; there is **no `salary` field** on Employee, `employee.json` read) | **1** | **Yes** | **No, withheld** |
| Aadhaar card image | a **document type** ticked in `alvoraa_positions_document_types` | file | Yes | Yes, **Positions card only** (D11) |
| PAN card image | same | file | Yes | Yes, Positions card only |

**Not offered, because the approved drawing does not name them** (the engineer must not add them): `bank_name`, `ifsc_code`, `iban`, `micr_code`, `esi_number`, `provident_fund_account`, `salary_mode`, `salary_currency`, `payroll_cost_center`, `employee_advance_account`, `marital_status`, `blood_group`, `relieving_date`, health fields, the second emergency contact set. D7's words "number fields, bank details" will be read by Neha as covering some of these; adding any needs the product owner's yes. **Fail-closed: only the drawn six.**

**The two allow-lists become** (in `people_fields.LIST_KEYS`, proven structure at lines 174-193):

| Key | Offers |
|---|---|
| `alvoraa_manager_sees_team_details` | `MANAGER_SEES_FIELDS` (5 everyday) + the six private |
| `alvoraa_positions_profile_fields` | `POSITIONS_PROFILE_FIELDS` (11 work) + `MANAGER_SEES_FIELDS` (5 everyday) + the six private |

The six move from `NEVER` to a new constant (proposed `PRIVATE_FIELDS`). The test that asserts `NEVER` and the allow-lists do not overlap is **updated, not deleted**. The rest of `NEVER` stays refused by being off-list. `hrms` must not import `alvoraa_portal` for a rule (`settings.py` comment on `LEAVER_WRITERS`), so the "level 1 subset" is a **copy with a pinning test** against `employee_field_rights.LEVEL_1` (AC-56).

### 7.5 R2: what counts as a "manager" (the number in the warning)

The number is shown to a person deciding on everyone's privacy, so it is defined, not approximated.

> **A manager is an Employee M such that all three hold: (1) `M.status = "Active"`; (2) `M.user_id` is set and that User is enabled; (3) at least one other Active Employee E has `E.reports_to = M.name`.**
> **The managers count A** is the number of such M.
> **The reach R** is the number of distinct Active Employees E, E ≠ M, with `E.reports_to` equal to one of those M.
> **"About N each"** is R ÷ A, rounded to the nearest whole number (halves round up), never below 1.

**Why exactly this (proven):** the team-card reader is `leaver_report.is_direct_active_report` (`leaver_report.py:68-74`): `reports_to` equals the caller's Employee, the person is `Active`, and `employee_id != manager_employee`. It deliberately does **not** use the HR-Manager fallback (docstring lines 66-68). The caller's Employee comes from `hr_api._get_employee`, which needs `user_id` match and `status = "Active"` (`hr_api.py:305-313`). An enabled login is needed to sign in at all.

**Example.** DTC-like data. Arjun is Active with a login and five Active people report to him: he is **1 manager reaching 5**. Meera is Active, with her login **disabled**, and two people report to her: **not counted, and her two reports are not in R**. Rahul has **left** (`status = "Left"`) but three people still point to him in `reports_to`: **not counted, and the three are not in R**, because no reader can sign in as him. Priya reports to Arjun; so she is in R once. If 41 such managers cover 312 people, the panel says "41 managers ... about 8 people each, 312 in all" (312 ÷ 41 = 7.6, rounded to 8).

**What it replaces.** Today's `manager_sees_people` counts Active employees with `reports_to` set, ignoring whether that manager is Active or can sign in (`people_settings.py:167`). That count is **larger** than R. **The Managers dialog's "about N people" and the panel both call the one new function**, so the two screens cannot disagree (AC-50).

**Not counted, on purpose:** leave approvers, expense approvers, shift approvers (other Employee fields; the team card does not use them), and any "effective manager" fallback.

**The Positions count.** Positions readers = `position_readers()` as it stands (`people_settings.py:255-270`, proven): enabled Users, minus `Administrator` and `Guest`, who hold a role with `read` on `Alvoraa Position`. The roles line "(HR Manager, System Manager)" is its `roles`. **The reach "all 312 people"** is defined as: the Active headcount of the **widest scope among those readers**, by `access.permitted_employees(user)` (`access.py:347`), because System Manager is "treated as CXO for now" and sees everyone (`access.py` docstring, read). **`[ASSUMPTION]`** that computing it for each reader (about 7 calls) is cheap; **not measured**.

### 7.6 The record of a choice (D8, PRIV-3, OPS-9): no new table

One `Version` row per save, written by `_set_access_setting` **before** `set_default`, in the same transaction (`settings.py:628-639`, proven). Today `Version.data` is `{"changed": [[key, old, new]]}`. **Add three entries to the same JSON** (names proposed):

| Entry | Holds | Example |
|---|---|---|
| `audience` | `{"basis": "managers" or "positions_readers", "readers": n, "reach": m}` read **on the server at Save** | `{"basis":"managers","readers":41,"reach":312}` |
| `private_added` | the private field/document names newly ticked this save | `["bank_ac_no"]` |
| `other_added` | (D39) document types newly ticked this save that are NOT recognised as Aadhaar or PAN; they got the generic warning. Rows written before D39 have no such entry | `["Identity Card"]` |
| `warning_version` | a short string such as `"v1"`, bumped when any panel sentence changes | `"v1"` |

`Version.docname` is the key, so **a row for one setting can never stand for the other** (`settings.py:633`). Who = `owner`; when = `creation`. Only a System Manager can read these rows (the setter docstring says so; **I did not read `Version.json`**).

**Two homes were proposed and they conflict.** `07` OPS-9 extends `Version.data` (no schema change). `01c` PRIV-3 proposes a tenth `source` option and a new text field on `Alvoraa Photo Access Log` and marks it `⚠ DECISION`. **I take OPS-9** (cheaper; one place; no migration), and list it as DEC-4 with that as the default.

**What the record proves, and must never be called.** It proves the System Manager's browser **sent** the current warning's version with the save. It does **not** prove she read it or understood it, and it is **not** employee consent. No screen or document may call it "informed consent" (AC-60).

### 7.7 The access log: three new `source` options on an existing Select

`Alvoraa Photo Access Log.source` is a Select with nine options today, including `Employee document` (JSON read). Adding options is a JSON edit on our own app.

| New option (proposed) | Written when | `reference_name` holds | `document_type` | Never holds |
|---|---|---|---|---|
| `Private detail` | a manager or Positions reader's read returns at least one **private** field (7.4) | the comma list of private **field names** returned | empty | any value |
| `Employee document removed` | HR removes a document (AC-114) | the word `removed` | the document type's name | the file, URL or document number. (The reason has its own HR-only field, `reason`, not the "carries" columns.) |
| `Employee documents purge` `[IF KEPT]` | the delete branch removes a leaver's files | the count | empty | names of files |

The row for "removed" needs a reason on record (PRIV-12). **The reason is stored in a new read-only `reason` field (Small Text) on `Alvoraa Photo Access Log`**, readable only by HR Manager and System Manager, written first by the same call (AC-114). *[Corrected 8 Dec 2026: this paragraph first said the reason was a Comment on the Employee. A Comment is readable by anyone who can read the Employee, so a manager, peer or the employee could read why a document was removed. Counsel, 7 Dec 2026: managers, supervisors and peers have zero access to identity documents.]*

### 7.8 Migration and backfill for existing tenants

**Nothing to convert.** New fields are empty; new keys are unset and read as their defaults; every stored value in the two visibility keys stays valid because the allow-lists only widen (`07` OPS-9a). **The only data operations** are the three held DTC invites (US-7) and, at the chosen time, turning the chase on. **Rollback:** redeploy the previous image (about 7 minutes, measured 22 September per `07`); copied files **stay** (they are only additions); un-tick to undo a visibility choice; the old reader intersects with the closed list, so rollback shows **less**, not more (`settings.py:483-487`, per `07`).

---

## 8 · States and transitions

The only workflow is the existing `Employee Document.status` (Select `Pending / Received / Verified / Rejected / Expired`, default `Pending`; JSON read). **No state is added** (a "superseded" or "filed" state was considered and cut: nothing would read it).

| From | To | Triggered by | Done by | What changes |
|---|---|---|---|---|
| (new row) | `Pending` | `fill_checklist` / `backfill_checklists` (`employee_documents.py:44-83`) | system | row has no file |
| `Pending` | `Received` | hire copy (AC-1); employee upload (AC-96); HR attaches a file in Desk (`validate_documents` line 101-102) | Meera / Priya / HR | `received_on` today, `received_by` the actor |
| `Received` | `Verified` | HR sets it; `check_can_verify` (lines 131-139) needs a verifier role | verifier role | `verified_on`, `verified_by` |
| `Received` / `Verified` | `Rejected` | HR sets it | HR | `verified_*` cleared (lines 111-113) |
| `Rejected` | `Received` | employee upload; HR | Priya / HR | |
| `Received` / `Verified` | `Expired` | 03:00 job (no person) or **any** Employee save (line 114) | system | **today no record on the job path** (AC-101); `verified_*` must be **kept** (AC-100) |
| `Expired` | `Received` | employee upload; HR | Priya / HR | past `expiry_date` is cleared on upload (AC-96) |

**Terminal states: none.** Everything is reversible by HR. **Nothing is ever deleted by the employee** (AC-23, AC-98). The two deletions that exist are the 45-day purge of the **invite's** copy (not Priya's) and HR's removal (AC-114).

**Read-only.** Priya has no write on any row. She changes a row only through the endpoint, and only when `employee_can_act` is true (section 4). While `Received` or `Verified`, even the endpoint refuses.

**Combined with D12 and D13 (one table, not two):**

| Status | `employee_can_act` (replace **and** chased) | Row's file visible to Priya | Notified |
|---|---|---|---|
| `Pending` | **yes** | no file yet | daily digest + "Pending for you" when the switch is on |
| `Rejected` | **yes** | yes (View) | same |
| `Expired` | **yes** | yes | same |
| `Received` | no | yes | none |
| `Verified` | no | yes | none |

---

## 9 · Permission and visibility matrix

Roles named, counts not known at DTC ("not counted") unless a figure is given. **Rows are things; columns are who.** `Y` = may. `-` = may not. `own` = only her own record. `scope` = inside their own companies and branches (`access.employee_in_scope`, `access.py:334`).

| Thing | Guest | Employee (Priya, own) | Employee (any other) | Store / line manager (Arjun) | Positions reader (non-HR) | HR User | HR Manager | System Manager |
|---|---|---|---|---|---|---|---|---|
| Open a **copied** document (portal reader) | - | **own** via employee reader, **not logged** | - | **- (D11: never an image)** | **ticked types only, scope, logged** | `-` by default (DEC-3 option B adds) | **Y, any type, scope, logged** | **Y, any type, scope, logged** |
| Open a copied document by file URL / Desk / `download_file` | - | `-` for a URL she holds (owner is `Administrator`) | - | - | - | - | - | Y (File perms) |
| Open an **existing Desk attachment** (legacy, DEC-22) | - | via employee reader | anyone who reads that Employee, **unchanged by this slice** | same | same | same | Y | Y |
| Upload a document to her own row | - | **Y, only when `employee_can_act`** | - | - | - | - | - | - |
| Delete a document file or row | - | **-, any state** | - | - | - | - | HR removal only (AC-114) | Y (File perms) |
| Mark Received / Verified / Rejected | - | - | - | - | - | per Employee write | Y (verifier roles for Verified) | Y |
| See a private field of a **direct report** | - | - | - | **only if ticked**, direct Active reports | - | - | - | - |
| See a private field of a **colleague** (Positions) | - | - | - | - | **only if ticked**, scope | - | only if ticked | only if ticked |
| Change either visibility setting | - | - | - | - | - | - | **- (refused, logged)** | **Y** |
| Read the standing line / Version record | - | - | - | - | - | - | **- (DEC-17 default)** | **Y** |
| Read `Alvoraa Photo Access Log` | - | - | - | - | - | - | **Y, company scoped** (`hooks.py:688` → `register_notice.photo_log_query_conditions`, per 01c) | **Y** |
| Change retention years / chase switch / delete switch | - | - | - | - | - | - | **-** | **Y** |
| `zip_files` (bulk download) | - | - | - | **-** | **-** | **-** | **-** | **Y (DEC-10)** |
| Legal hold on Employee `[IF KEPT]` | - | - | - | - | - | - | **Y** (level 1) | **Y** |

**Negative cases, stated as sentences that each need a test:**

1. Arjun, signed in, holding `Employee` read, cannot open Priya's copied Aadhaar by the portal, by Desk, or by a pasted `/private/files/...` URL. (AC-18)
2. A peer or another employee cannot open Priya's copy by any route. (AC-18)
3. Arjun does **not** see Priya's `ctc`, `bank_ac_no` or `pan_number` under the **default** (DEC-2). (AC-56, AC-64)
4. Arjun never sees a document **image**, whatever is ticked, because images are on the Positions card only (D11). (AC-28)
5. A Positions reader outside Priya's company or branch gets the same refusal as for a person who does not exist: "You cannot open that document." (AC-27)
6. **Priya cannot replace a `Received` or `Verified` document, cannot delete any, and cannot attach a file to anyone else's record.** (AC-23, AC-87, AC-95)
7. HR Manager of company A is not emailed about company B's employee. (AC-104, AC-108)
8. An HR Manager cannot change either visibility setting. (AC-44)
9. A leaver gets nothing. (AC-116)
10. **Payroll staff are not restricted to PAN and UAN.** At DTC they hold HR Manager (A3, unverified). **We do not meet counsel's rule 5 for payroll and no text may claim we do** (AC-36). This is a recorded gap, not a feature.

---

## 10 · What is on the screens (the exact words)

Taken from the **prototype file** `prototype-v2.html`, read in full for its strings. Where `01b-ux-design.md` words something differently, **the prototype is the approved picture** and I follow it; the difference is listed. `{x}` is a value read live. **No text below is typed in by a person.**

### 10.1 S1: the hire dialog (confirm)

**Title:** "Link this invite to Priya Nair?"
**Check line:** "Check it is the right person: Priya Nair (HR-EMP-00412) · Store Assistant · Noida store · joined 7 December 2026."
**List heading:** "These 4 files are copied onto her record:" then one line per file named as the checklist names it. Lines: "Aadhaar card — Copied exactly as she sent it. Not masked." / "PAN card" / "Bank proof" / "Photograph — becomes her staff picture".
**Door sentence:** either **"Only HR can open them."** or, when any document type is ticked on the Positions card: **"HR can open them. So can the {7} people who can open the Positions page, because your organisation ticked {Aadhaar card and PAN card} there."** Then: "Each time someone opens one, it is recorded. They are kept for {5} years after she leaves. The copies on this invite are deleted on {21 January 2027}."
**Last paragraph:** "This cannot be undone. Everything else she sent becomes part of her record, and her joiner sign-in is closed."
**Buttons:** "Cancel", "Link it".

### 10.2 S1: the result

**Title:** "Priya Nair is now an employee"; **line:** "4 details are now on Priya Nair (HR-EMP-00412), and her joiner sign-in is closed." **"Documents: {3} of {4} copied."** One row per file: "✓ Copied" / "● Already there" / "✗ Could not copy" (icon and word, never colour alone). Second lines: "Copied exactly as she sent it. Not masked." (Aadhaar and other identity files, see 10.8 W6) · "Already on her record, so it was not copied again." · "Not on your checklist, so nothing was ticked off." · "Add it on her employee record." · "Now her staff picture." **Footer, all copied (hint style):** "The copies on this invite are deleted on {21 January 2027}. The ones on Priya's record stay." **Footer, any failed (amber, `role="alert"`):** "⚠ Nothing is lost yet. The original bank proof stays on this invite until {21 January 2027}. Add it on Priya's record before then." with an "Open Priya's record" link.

### 10.3 S2 and S3: the two cards and their dialogs

| Words | Managers card | Positions card |
|---|---|---|
| Page line (above both) | "People › What people can see. Two separate choices. A tick in one does not change the other." | same |
| Card title | "Managers can see" | "Details a Positions reader may see about a colleague" |
| Scope badge | "Who **Direct managers** · Sees **Their own team**" | "Who **Positions readers** · Sees **Everyone in their company and branch**" |
| Scope line | "Each manager sees only the people who report to them, about {5} each." | "Each reader sees all {312} people in their company and branch." |
| Dialog lead | "Tick the details a manager may see about the people who report to them." + " Details marked Private show you who would see them before anything is saved." | "Tick the details a Positions reader may see about any colleague in their company and branch." + same second sentence |
| Groups | Everyday details · Private details | Work details · Everyday details · Private details · **Private documents** |
| Summary line | "Managers will see none of these." / "Managers will see {n} of these about the people who report to them, ..." | "Positions readers will see a name and a job role only." / "... {n} of these about all {312} people in their company and branch." |
| Save, nothing new and private | "Save — managers see {n} details" / "Save — managers see none of these" | "Save — {n} details, seen by {7} people" / "Save — show a name and a job role only" |
| Save, a new private tick | **"Review and save — {n} new private detail(s)"** | same |

Private rows carry the word "Private" and a gloss (prototype): Personal email "Their own email, not the work one." · Permanent address "Where the family home is." · Date of birth "Shows how old each person is." · PAN number "The tax ID used for filing." · Bank account number "The account their pay goes into." · Salary "What each person earns." · Aadhaar card image "A photo of the national ID card." · PAN card image "A photo of the tax ID card."

**Button names** (01b §12.1, not found in the prototype strings I extracted): "Change what managers see" / "Add or remove details".

### 10.4 The warning panel (second step, same dialog)

Heading: "⚠ You are about to show **{managers | Positions readers}** {n} private detail(s)". Per row: "**{Name}** — shows {managers | Positions readers} {what it tells}. *e.g. {fixed example}*". Heading: "Who will be able to see {them | it}". Then:

- **Managers:** "**{41} managers** on their team card, **each for the people who report to them**: about {8} people each, {312} in all."
- **Positions:** "**{7} people** who can open the Positions page ({HR Manager, System Manager}), **each for everyone in their company and branch**: all {312} people. [See who]" and the extra paragraph: "**This shows Positions readers for every person in the branch**, not only for people on one team."
- **Both:** "**This is not a lock.** It only changes what {the team card | the Positions page} shows. A person who can open an employee's record in Desk, or who has a link to a file, is not stopped by a tick here."
- **Only if a ticked document type is an identity image:** "**The Aadhaar image is shown exactly as the person sent it. Nothing is masked.**" (generalised, W6)
- "Each time someone opens one, it is recorded. We also keep a record of this choice: which setting, who made it, when, and what it covers. If someone asked you to tick these, show them this page first."
- Buttons: "Go back" and "**Save — {n} private detail(s) for {41} managers**" / "**... for {7} people**" (same size and weight; focus starts on the heading; Enter does not save).

Example values are **fixed strings**, never read from an Employee: Personal email "priya.n@example.com"; Permanent address "12 Lake Road, Kanpur"; Date of birth "14 March 1996"; PAN number "ABCDE1234F"; Bank account number "0123 4567 8901"; Salary "₹ 28,000 a month" (**but see W9**); the two images "(the image itself)".

### 10.5 The standing lines (read live, each card has its own)

"⚠ **{Managers | Positions readers} can see {n} private detail(s): {names}.**" / "Chosen by {Neha Rao} on {12 January 2027}. Today {41 managers can open them, each for the people who report to them | 7 people can open them, for all 312 people in their company and branch}." / **If grown:** "This has grown since it was chosen: it was {41}, today it is {44}." (Positions: "{7} ... {9}") / "This is not a lock. A person who can open an employee's record in Desk, or who has a link to a file, is not stopped by a tick here, ticked or not."

### 10.6 The refusal that stays (an HR Manager)

The existing server sentence stays: "Only a System Manager can change who may see the org chart. Ask your System Manager to make this change." (`settings.py:473-476`, read). The prototype draws a shorter one ("Only a System Manager can change this. Ask your System Manager to make this change."). **Existing words win** (01b §2: "Its sentence stays"). No Change button for an HR Manager.

### 10.7 S4: the employee's own view

**Card "Your documents."** First line (only when HR copied at least one): "HR added your joining documents on **{12 January 2027}**." Rows: "{Aadhaar card} · From your joining form · added {12 Jan 2027} · [Received] [View]" and, for a row HR asked for: "{Passport} · HR asked you to add this · [Pending] [Upload]" (Replace on a copied row only when `employee_can_act`). **"Kept for at least {5} years after you leave."** (D40.1: it states the floor and promises no deletion, because nothing deletes yet) / "Who can open them: HR. Each opening is recorded.{ Your manager: not shown.}" (see W7). Amber lines, **fields only, never who chose**, shown only when ticked: "**Your manager can see:** {salary, date of birth}. Chosen on {12 January 2027}." and "**Anyone who can open the Positions page can see:** {date of birth, Aadhaar card}, for everyone in their company and branch. Chosen on {12 January 2027}." Button: "Who can open these?". **Paper expiry** is worded "Paper expires {date}", never "expires". **Empty:** "**HR holds no documents for you yet.**" / "Your joining papers and anything HR asks you for will appear here, with how long they are kept."

**Sheet "Who can open your documents":** "**HR** can open all of them. Today that is people with the HR Manager or HR User role. Each opening is recorded." (**changes under DEC-3, W8**) · "**Your manager:** can see your {fields}, for the people who report to them, because your organisation chose that. Not your documents." or "cannot see your private details or your documents. Your organisation has not chosen to show them." · "**People who can open the Positions page:** can see your {fields and ticked documents}, for everyone in their company and branch, because your organisation chose that." or "cannot see your private details or open your documents. Your organisation has not chosen to show them." · "**Not covered by this page.** Your organisation's system administrators can reach records in other ways, and this page cannot show you that." · "**Can you delete them?** Not yourself. The law asks employers to keep identity and tax papers for {5} years after you leave. If a document is here that is not needed, ask HR to remove it." · "Something wrong? Ask HR."

**States.** Loading: skeleton within 300 ms (`nfr-budget.md:56`). Feature off for the tenant: card hidden (`plan_employee_documents === false`, `portal.js:5175`). Failed to load: today the card silently hides (`portal.js:5204`); the design recommends "We could not load your documents. [Try again]" (W12).

### 10.8 Words I wrote that the prototype does not contain (each needs the product owner's yes)

| # | Where | My words | Why prototype cannot carry it |
|---|---|---|---|
| W1 | "Pending for you" item | "{n} document to send" / "{n} documents to send" (mirrors `policies`: "{n} policy to read and accept", `inbox_api.py:1068-1078`) | D13 arrived after the prototype |
| W2 | Daily digest email | section 15, N1 | same |
| W3 | Upload refusals | section 15, N3 | same |
| W4 | `joining.html` notice | AC-32 (counsel should see it) | no joiner page was drawn |
| W5 | Photograph with none on the invite | "No photograph is on this invite." (+ "Files on an invite are deleted after {45} days." when the invite is older than that) | The prototype's "No photograph was sent." vs "no longer on the invite (deleted after 45 days)" cannot be told apart: **nothing records that the clock deleted a file** (the clock's only record, `Joiner purge`, is HR's manual purge: `joiner_invite.py:938`, read) |
| W6 | "Not masked" lines | extended to every file whose type has category `Identity` **or** whose name contains "aadhaar", "adhaar", "aadhar" or "uid" (case-insensitive). The panel sentence reads "The {type} image is shown exactly as the person sent it. Nothing is masked." | tenants spell types their own way (`joining.html` comment: one spells "Adhaar card"). A name guess alone fails open. A false positive says "Not masked" next to a PAN, which is true |
| W7 | "Each opening is recorded" | "Each opening through this portal is recorded." (card and sheet) | Desk and direct-URL reads of legacy attachments are not logged (counsel §3, proven). Default for DEC-22 |
| W8 | Sheet role line | "...people with the HR Manager or System Manager role." (reads the constant) | DEC-3 default A. Prototype draws "HR Manager or HR User" |
| W9 | "Salary" | prototype draws "Salary / What each person earns / ₹ 28,000 a month". The field is **`ctc`, annual Cost to Company**. **Default: ship the drawn word** (parity); **recommendation: "Cost to company (CTC)"** | `01c` §3: a different number from pay; HR will be asked to explain |
| W10 | HR drawer | "Earlier copy · replaced {12 Mar 2030} · [Open]"; HR removal dialog: "Remove this document?" / "Say why (HR only, kept in the HR access record)." `[Corrected 8 Dec 2026: was "kept as a comment on the record", which is untrue and a leak.]` / "Remove" | undrawn HR screens |
| W11 | Manager's team card footer | "Need something not shown here? Ask HR" (brief §6; same line for everyone) | team card not drawn |
| W12 | Failed load | "We could not load your documents. [Try again]" | 01b §7.4 recommends; not in prototype |
| W13 | Refusal of a level-1 tick (default) | "This cannot be shown yet. The page that would show it does not yet respect your own pay locks. Nothing was saved." (01c SEC-3 text) | new refusal |
| W14 | "Review and save" tooltip etc. | none | — |

---

## 11 · Acceptance criteria

Every AC has an oracle: a stored value, a row count, an HTTP status, a string on a screen. Tests are **not yet written** (section 21 says which tests exist today). A test that cannot fail is not a test: ACs marked **BREAK-IT** must be shown red once, by removing the thing they guard, then restored.

### Part A · the copy at hire (US-1, US-2)

**AC-1** (US-1) *Given* Priya's invite is `Submitted` with three files (Aadhaar card, PAN card, Bank proof) and her Employee has a `Pending` row for each type; *When* Meera (HR Manager, in scope) clicks "Link it"; *Then* for each file there is a **new `File` row** (different `name` from the invite's) with `is_private = 1`, no `attached_to_doctype`, `content_hash` non-empty and equal to the invite file's; the matching `Employee Document` row has `attachment` = that row's `file_url`, `status = "Received"`, `received_on` = today, `received_by` = Meera's user.

**AC-2** (US-1) *Given* AC-1; *Then* no copied row has `status = "Verified"` and `verified_on`, `verified_by` are empty. A copy is never a judgement (082 AC-15).

**AC-3** (US-1, OPS-1) *Given* AC-1, *When* `delete_the_documents(<invite>)` runs; *Then* every copy opens through the HR reader and its byte length equals the original's. **BREAK-IT:** empty one copy's `content_hash` before the delete; the test must fail (the bytes are gone). Restore.

**AC-4** (US-1) *Then* every copy has `is_private = 1`; none sits under `/files/` (public); a test inserts one with `is_private = 0` and sees the check fail.

**AC-5** (US-1) *Given* the invite holds a "Driving licence" and Priya's Employee has **no** row of that type, but the type exists; *Then* a row is **appended** for it, `Received`, with the file; the result line says "Not on your checklist, so nothing was ticked off."; the document count rises by one. (Reuses 082 AC-13/14. The row is needed so the file has a status, a clock and a reader.)

**AC-6** (US-1) *Given* Priya's PAN row already has an `attachment`; *Then* it is **not overwritten**, its outcome is "Already there", and the invite's file is untouched.

**AC-7** (US-1) *Given* one file cannot be copied (bytes unreadable, or the file's type cannot be matched to an existing `Employee Document Type`); *Then* the others are copied, **the link still completes**, that file's outcome is "Could not copy", and the log line carries the invite id and the type name **only**: no file name, no URL, no person's name.

**AC-8** (US-1, 082 AC-17) *Then* the "Documents: {x} of {y} copied." counts come from what happened; with one failure the text never says "all"; with zero files it says "They uploaded no documents."

**AC-9** (US-1) *Given* two files of the same type on the invite (a re-upload; Frappe adds six hex characters to the name, `joiner_public.py:244-246`); *Then* the **latest by `creation`** is copied; the earlier shows "Could not copy" with a second line "A newer file of this type was copied." `[ASSUMPTION]` this case occurs; the engineer checks the joiner page for whether a re-upload replaces.

**AC-10** (US-2) *Given* Meera has picked Priya's Employee; *When* the second dialog opens; *Then* it reads exactly as section 10.1: the person's name, id, designation, branch and joining date from the Employee row (one extra read), and **every file on the invite by checklist name**, one per line. The deletion date is computed by the **same function the nightly job uses** (`joiner_housekeeping._days("alvoraa_joiner_document_days", 45)`), not typed. If the invite's `legal_hold` is ticked the sentence is "The copies on this invite are kept while a legal hold is on." (W15, needed for the three DTC invites).

**AC-11** (US-2, D6) *Then* the line "Copied exactly as she sent it. Not masked." appears on every file whose type has category `Identity` or whose name contains "aadhaar", "adhaar", "aadhar" or "uid" (case-insensitive), and on **no** other line; it is absent when no such file is on the invite. (Rule W6.)

**AC-12** (US-2, 01b §11.2) *Given* a document type is ticked in `alvoraa_positions_document_types`; *Then* "Only HR can open them." is replaced by the Positions sentence of 10.1 with N read **live** from `position_readers()["people"]` and the type names read live; a test changes the audience and sees the sentence change. With nothing ticked it reads "Only HR can open them."

**AC-13** (US-2) *Then* the result shows one row per file with exactly three outcomes ("✓ Copied", "● Already there", "✗ Could not copy"), each with its icon **and** word, plus the second lines of 10.2.

**AC-14** (US-2) *Then* when every file copied the footer is "The copies on this invite are deleted on {date}. The ones on {first name}'s record stay."; when any failed the amber note "Nothing is lost yet. The original {type} stays on this invite until {date}. Add it on {first name}'s record before then." with a link to the Employee, `role="alert"`. The date is the same function as AC-10.

**AC-15** (US-2) *Then* the photograph keeps its four existing outcomes (`joiner_to_employee.py` docstring and JS: copied, none held, already has one, could not copy). The "none held" line says "No photograph is on this invite." and, **only when the invite is older than the document period**, adds "Files on an invite are deleted after {45} days." (W5, because nothing records that the clock deleted one).

**AC-16** (US-2, SEC-6) *When* Meera clicks Cancel; *Then* no `File` row and no row change exists. *When* she clicks "Link it"; *Then* the request body carries the same Employee id the dialog named (test the real confirm path and assert the payload, the 28 October rule); the server refuses a name that does not exist with the existing message. **No new dialog is added**: the flow is the same three dialogs ("Their employee record", "Link this invite to {name}?", the result).

**AC-17** (US-2, PRIV-2) *Then* no shipped string **claims our own copy is masked, hidden, protected or secure**, and the unticked items are not described as "hidden", "protected" or "secure". **The rule bans a claim about our copy, not the word.** A string test reads the text a person sees (HTML and Jinja comments are stripped first; nobody sees them) and, for every string that holds "masked", "mask", "hidden", "protected" or "secure", passes it only if it is (a) "Not masked" or "Nothing is masked" (the line saying a copy is shown exactly as sent), (c) **the Positions warning, widened on the product owner's decision D29 of 8 Dec 2026:** a string that tells the reader the whole document image is shown and that it is not a masked number, which today are `portal.js:10107` ("shows {0} the whole document image, not a masked number.") and `portal.js:10650` ("A reader given one of these opens the whole document image, not a masked number. Anyone who can open the Positions page can open it, for everyone in their company and branch."); the test passes a string for (c) only when "masked" appears as "not a masked number" in a sentence saying the image is shown whole, so it still bans any claim that our copy is masked; or (b) **the slice 079 advice, which is explicitly permitted and must not be deleted:** `www/joining.html:226`, "Sending an identity card? Use the masked copy if the issuer offers one. For Aadhaar, download the masked Aadhaar from the UIDAI website. Do not black out the numbers yourself — the code printed on an older card can still carry them." It asks the joiner to send a masked card and says nothing about our copy; it is our only control for getting masked Aadhaar images. **BREAK-IT:** add the string "Your Aadhaar copy is masked." and the test must fail; remove it and it must pass; the 079 sentence must pass untouched. *[Widened 8 Dec 2026 on D29: clause (c) added; break-it unchanged and still required, and now also run with (c) present: "Your Aadhaar copy is masked." must go red while both Positions sentences stay green.]* *[Corrected 8 Dec 2026, see "Corrections". It first banned "masked" everywhere except two phrases, which would have forced deletion of the 079 sentence.]* (Extends the 078 test `test_employee_documents_078`, named in `employee_documents_read.py` and **not read by me**.)

### Part A · the door (US-3, US-4, US-6)

**AC-18** (US-3, SEC-1) *Given* a **fresh site** (not DTC data) and a **real** copied file on Priya; four live sessions: Arjun (Employee read), Priya's `reports_to` manager, a peer, an employee of another branch; *When* each calls the three routes (R1 portal `open_employee_document`; R2 Frappe's own file download method with Priya's file URL; R3 `GET /private/files/<name>`) **over real HTTP**; *Then* all **12** are refused (status asserted, not "no error"), **no response body contains the file's bytes**, and **zero** access-log rows are written. *Given* Meera (HR Manager, scope) on R1; *Then* it succeeds and **one** row is written.

**AC-19** (US-3) **BREAK-IT** *When* the safe home is replaced by attaching the copy to `Employee` (as 082 would have), *Then* AC-18 fails for at least Arjun on R2 and R3. Restore.

**AC-20** (US-3) *Given* Priya (employee); *When* she opens her own copied row through the **employee reader**; *Then* she gets the bytes and **no access-log row** is written (never a person's own, `employee_documents_read.py:239-243`).

**AC-21** (US-3, SEC-1 worry 3) *Then* `get_my_documents` returns, per row, `has_file` (true/false) and **no `attachment` key**; the portal's View opens the file in the page's viewer through the employee reader, never an `<a href>` to a `/private/files/` address. A test greps the response and the row HTML.

**AC-22** (US-3, SEC-9 row 4) *Given* Arjun; *When* he lists `File` (`/api/resource/File`, `frappe.client.get_list` on `File`) and `Employee Document`; *Then* Priya's copied file is **not** in the `File` list, and if an `Employee Document` row is returned its `attachment` value, fetched as Arjun, is refused (AC-18). The test records which of the two Arjun's call returns, as a finding either way.

**AC-23** (US-3, D12 "never delete") *Given* Priya's own upload in each of the five statuses; *When* Priya sends `DELETE /api/resource/File/<name>` and `frappe.client.delete`; *Then* both are refused in all five and the `File` row still exists. The same refusal for Arjun and for an HR Manager (HR deletes only through AC-114). **BREAK-IT:** create the file with the employee as owner; Priya's delete must succeed (proving the test can fail). Restore.

**AC-24** (US-3, DEC-22) *Given* a seeded site with N `File` rows where `attached_to_doctype = "Employee"`; *When* the slice's migration runs; *Then* the count is still N and none changed `attached_to_name`. (This slice moves nothing existing.)

**AC-25** (US-4, SEC-7) *Then* one **named constant** holds the roles that open a copied document, `{"HR Manager", "System Manager"}` (DEC-3 default A), and one function answers "may this caller open copies?". A table test over **every** endpoint that can reach a copied document (HR list, HR open, employee reader, Positions open, Positions list, removal) has one row per role in and out of the set. A test fails if the check is written anywhere outside that module (the `plans.py` SEC-7 pattern, `plans.py:14-16`, per 01c).

**AC-26** (US-4) *Given* Meera (HR Manager) in scope and a copied PAN row on Priya with the PAN type **not** ticked on the Positions card; *When* she opens it; *Then* it opens (today it would be refused, because check 4 ticks apply to everyone, `employee_documents_read.py:185-187`), one file per request, bytes equal the original. *Given* the Desk Attach link on the same row; *When* Meera follows it; *Then* it is refused (the release note says so).

**AC-27** (US-4) *Given* a store HR Manager scoped to Branch X and Priya in Branch Y; *When* they open Priya's copy; *Then* the refusal is "You cannot open that document." with **no document type name and no employee name** (`_refuse`, lines 81-86), identical to the refusal for a row that does not exist.

**AC-28** (US-4, D11, SEC-14) *Given* a Positions reader who is **not** in the HR set and two copied types, only one ticked; *Then* the ticked one opens; the unticked one is refused with the **same words** as AC-27; a store manager (Arjun) is refused both, ticked or not, because manager reads of images do not exist (D11). The five checks keep their order: permission, **scope before ticked**, parent match, ticked type, plan (`employee_documents_read.py:163-192`).

**AC-29** (US-4, SEC-10) *When* Meera opens Priya's PAN; *Then* one `Alvoraa Photo Access Log` row has `employee`, `document_type`, `source = "Employee document"`, `viewed_by`, `viewed_at`, `viewed_on_date`, and **no file, no URL, no document number**. Opened again the same day: still one row. Priya opening her own: none.

**AC-30** (US-4, SEC-10, SEC-9 row 1) *Then* a forced failure of the log insert **does not stop the read** (the existing rule, `employee_documents_read.py:260-264`); the 61st call in an hour by one user is refused (`_limited(..., limit=60)`); and there is **no endpoint that returns more than one file** (a test lists whitelisted functions in the module). The log's "never stop a read" and an export's "refuse if it cannot record" (`joiner_invite.log_an_export`, per 01c) stay opposite on purpose, with a code comment saying so.

**AC-31** (US-4, US-15) *Then* the Positions drawer lists, for a caller in the HR set, **every** row of the employee that has a file; for any other caller, **only** ticked types (as today); and the "Earlier copy" lines of AC-98 are returned **only** to the HR set.

**AC-32** (US-5, PRIV-7) *Then* the rendered `joining.html` contains the new sentence and **not** the old "A photograph of an identity card is deleted sooner — after {1} days." My proposed words (counsel should see them): "If you join, your details become your staff record. The copy of a document you send on this form is deleted from the form after {45} days. If you join, HR keeps a copy on your staff record for {5} years after you leave. We keep a document exactly as you send it: we do not hide any digits. If you do not join, your employer keeps your details for {180} days and then deletes them." {5} reads `alvoraa_employee_document_years`; the other two are existing live values. The Aadhaar advice at line 226 stays.

**AC-33** (US-6, OPS-25) *Given* an HR Manager, Arjun and a Positions reader; *When* each calls `frappe.core.api.file.zip_files`; *Then* all three are refused and the refusal is logged; a System Manager is allowed (DEC-10). **BREAK-IT:** remove the hook entry; the HR Manager call must succeed.

**AC-34** (US-6, SEC-9 row 2) *Given* a login holding `export` on Employee (HR Manager) and Priya's copied row; *When* the `Employee Document.attachment` column is exported; *Then* the value is a URL, and fetching it as that login is refused (AC-18 R3). No bytes leave.

**AC-35** (US-6) *Then* after migrate role `Employee Self Service` holds neither `share` nor `export` on `Employee` (`employee_field_rights.py:173-178`, per 01c; **I read the code in `apply()`** that removes both). A test pins it.

**AC-36** (US-6, SEC-8, OPS-27) *Then* no shipped screen, notice or questionnaire text claims (a) that payroll staff are limited to PAN and UAN, (b) that export or download is "blocked" without the words "one file at a time by its address" and "a System Manager can, and it is logged", or (c) any of "hidden", "protected", "secure" about a copy. The allowed claim, word for word: "No bulk export through the product, and a Desk export by a System Manager leaves an Access Log row."

**AC-37** (US-6, OPS-26) **Release check, not an automated test.** Before sign-off, with the product owner's go, a read-only look at DTC records who holds `export` on `Employee` and whether any custom row grants `export` on `File`. Evidence: a dated note in `docs/slices/100-.../`. Until then the claim in AC-36 is not made to DTC.

### Part A · the three held DTC invites (US-7)

**AC-38** (US-7, OPS-28) **Release check.** For **each** of `0btdcdu5dc`, `k6jgna8d5q`, `3cqilp198f`, **one at a time**: (1) the Employee has a copy for every file on the invite (counts equal); (2) each copy's `content_hash` equals the invite file's and is not empty; (3) one copy per file is opened through the HR reader and its size equals the original; (4) a Comment on the invite records who, when, and the file count; (5) only then is `legal_hold` unticked. The next invite is not lifted until the next nightly line `joiner retention: {...}` (`joiner_housekeeping.py:81-83`) and the copy count have been read.

**AC-39** (US-7, OPS-29, D6) *Given* an invite that holds an Aadhaar; *Then* its hold stays on until counsel's written confirmation that the EPFO/UAN exception covers DTC is saved in `docs/legal/` with a date. Evidence: that file exists.

**AC-40** (US-7, OPS-30) *Then* every hold still on carries a written review date in its Comment.

**AC-41** (US-7) **Why one at a time:** unticking a hold deletes that invite's files **the same night** if the invite is already older than the document period (the clock does not restart: `joiner_housekeeping.py:195-225`, read). The checklist is the only thing between a lift and a loss.

**AC-42** (US-7) *Given* any of the three invites is **already** "Made an employee" (status **not checked**; needs a read-only look at DTC with the product owner's go): `link_the_employee` cannot run again (`_must_be_ready` needs `Submitted`, `joiner_to_employee.py:83-110`). Then the copy is a **one-off, reviewed script** that reuses the same copy function, runs **dry (counts only) first**, and is not a product button. `[ASSUMPTION]` this may be needed for some of the five DTC joiners.

### Part B · the two settings (US-8, US-9, US-11)

**AC-43** (US-8, US-9, SEC-4) *Given* both keys empty; *When* Neha saves `date_of_birth` on the Managers card; *Then* exactly **one** `Version` row has `docname = alvoraa_manager_sees_team_details`, the Positions key's stored value is still `""`, Arjun's team card carries Priya's date of birth, and a Positions reader's profile of Priya does **not**. Then the **reverse**: save on the Positions card; the Managers key is unchanged. (If DEC-2 is answered "override", repeat with `ctc`.)

**AC-44** (US-8, SEC-4) *When* an HR Manager calls `set_cover_setting` for either key; *Then* the refusal in 10.6 is returned, logged under the key's existing rule id, and **no `Version` row and no change** exist. The HR Manager's card shows **no Change button**.

**AC-45** (US-8, US-9, D9, D11, 01b §12.1) *Then* the Managers dialog offers **Everyday details** (`MANAGER_SEES_FIELDS`) and **Private details** (the six); the Positions dialog offers **Work details** (the 11), **Everyday details**, **Private details**, **Private documents**; **no document type is offered on the Managers card**. Each card shows its scope badge and scope line (10.3) and the page line "Two separate choices. A tick in one does not change the other."

**AC-46** (US-8, 01b §2.2) *Then* the dialog's button reads "Review and save — {n} new private detail(s)" when at least one **newly** ticked field or document is private, else the "Save — ..." wording of 10.3.

**AC-47** (US-8, D8) *Then* the panel appears only when a **new** private tick is added; **never** on an un-tick, **never** on an everyday-only change; it lists **all** new private ticks of that save together; Enter does not save; "Go back" returns to the dialog with the ticks kept; focus starts on the heading; "Go back" and "Save" have equal size and weight (a measured check).

**AC-48** (US-8) *Then* the Managers panel reads as 10.4 with A and R from section 7.5 and the "team card" wording, and carries **no** document sentence.

**AC-49** (US-9) *Then* the Positions panel reads as 10.4 with `position_readers()` people, its roles, the reach, the extra paragraph "This shows Positions readers for every person in the branch ...", and, only when a ticked document type matches the W6 rule, the nothing-is-masked sentence. "See who" opens the existing `who_can_open_positions` list (System Manager only).

**AC-50** (US-8, R2, OPS-11) *Given* seeded data: M1 Active, enabled login, 5 Active reports; M2 Active, login **disabled**, 2 reports; M3 `Left`, 3 reports; M4 Active, enabled login, whose only report is `Left`; M5 Active, enabled login, 2 Active reports. *Then* the count function returns **A = 2 and R = 7**, and the panel says "2 managers ... about 4 people each, 7 in all" (7 ÷ 2 = 3.5, rounded up to 4). The Managers dialog's "about N people" line and the panel read the **same** function. Nothing is cached: adding M6 changes the figure on the next call. **BREAK-IT:** replace the function with `count(distinct reports_to)`; the test must fail on M2/M3/M4.

**AC-51** (US-8, US-9, OPS-9d) *When* the audience at Save differs from the figure the panel showed (a second HR Manager role was granted meanwhile); *Then* the server **refuses once**, saves nothing, and the panel redraws with the new figure; the second Save stores the **new** figure.

**AC-52** (US-8, US-9, SEC-4, PRIV-3, OPS-5, OPS-9) *When* a save changes a key; *Then* in the same transaction, **before** `set_default`, one `Version` row has `data` = `{"changed": [[key, old, new]], "audience": {...}, "private_added": [...], "warning_version": "v1"}` with `audience` read **on the server at Save**. **BREAK-IT:** make the `Version` insert raise; `frappe.db.get_default(key)` must be unchanged.

**AC-53** (US-8, PRIV-3 item 3) *Given* a save that adds a private tick; *When* the request carries no `warning_version` equal to the current one; *Then* it is refused with "Nothing was saved." and **no row** is written. A save with no new private tick needs none.

**AC-54** (US-8, 01b §2.3) *When* a private tick is **removed**; *Then* no panel is shown, the setting changes, and the `Version` row is still written (with `private_added` empty).

**AC-55** (US-11, SEC-5) *When* a name not on a key's allow-list is posted; *Then* the refusal reads "These details cannot be chosen here: {0}. Only the details listed on the screen can be chosen." and nothing is written. (Replaces `settings.py:492`, see AC-68.)

**AC-56** (US-8, SEC-2, SEC-3, DEC-2 default) *Then* under the **default**, the pickers do not offer `pan_number`, `bank_ac_no`, `ctc`; the setter refuses each by name with W13's words, logs the refusal with its rule id, and writes nothing to `DefaultValue`. A pinning test ties the copy of the level-1 subset in `people_fields` to `employee_field_rights.LEVEL_1`, so the two cannot drift.

**AC-57** (US-8, DEC-2 option P, `[IF CHOSEN]`) *Given* the product owner answers "a tick overrides the pay lock, knowingly"; *Then* the three level-1 fields are offered; the panel adds a paragraph (words to be agreed, **not drafted by me**) that says the field is hidden from managers in Desk and **will** be shown on this page; the readers show the value to a direct manager / in-scope Positions reader **only** for ticked fields; AC-43 is repeated with `ctc`.

**AC-58** (US-8) *Then* at ship nothing new is ticked on any tenant; every previously stored value still reads as before (no data migration).

**AC-59** (US-8, US-9, DV17, OPS-11) *Then* each card's standing line (10.5) reads "who and when" from **that key's own** latest `Version` row (not `_last_changed`, which takes the latest of 18 keys, `people_settings.py:330-348`), and the live count; when the live count exceeds the stored `audience` it adds the "has grown" line with both figures. A test lowers and raises the audience and asserts the line.

**AC-60** (US-8, US-9, PRIV-3, persona psychology) *Then* a string test finds none of "consent", "informed", "your responsibility", "answer for" in the panels, standing lines and sheet. The wording is neutral: "a record of this choice". **One exception, on the product owner's decision D29 of 8 Dec 2026:** the one fixed text "This is not consent. It is a record of your choice." (two sentences) may appear; **the wording is the product owner's own, shown to her and approved as D29 on 8 Dec 2026, not the analyst's**, because it is true and useful (the record proves the browser sent the warning version, not that anyone read or agreed; 7.6) and a blanket ban on the word stopped us saying it. The exception covers that exact text and nothing else: the test removes that exact text first, then finds none of the four words in what is left. So "informed consent", "your consent" or "consent given" anywhere still fail. **BREAK-IT:** add "Your consent is recorded." and the test must go red; add the allowed text alone and it must stay green.

**AC-68** (US-11, SEC-5, 01b §6) *Then* the two sentences that go false are replaced: the refusal at `settings.py:492-496` (AC-55) and the `lvSeeDialog` lead (10.3); `LABELS` entries `alvoraa_positions_profile_fields` and `alvoraa_manager_sees_team_details` (`settings.py:363-371`) no longer say "can never be chosen" / only "phone, home address and emergency contact". A string test fails if a "never offered" or "can never be chosen" sentence returns while the list is wider. `ocsPaint`'s "No extra details are shown. A reader sees a name and a job role, and nothing else." stays (still true when nothing is ticked) and gains the one line "Private details are chosen in Managers can see."

### Part B · the readers (US-10)

**AC-61** (US-10, SEC-5) *Given* `date_of_birth` ticked on the Managers key; *Then* Arjun's team card carries Priya's date of birth for a direct Active report, and **nothing** for: a person who is not his report, a report whose status is `Left`, and himself. *Given* an **off-list** name and an **on-list but unticked** name written **straight into `DefaultValue`**; *Then* the reader returns nothing for each (the second intersection, `leaver_report.py:85`).

**AC-62** (US-10, SEC-5) *Given* the same for the Positions key; *Then* a Positions reader sees the ticked field only for an employee inside `employee_in_scope`; nothing outside; the unticked/off-list rows are absent.

**AC-63** (US-10, D9) *Given* `date_of_birth` ticked on the Managers key only; *Then* the Positions reader's profile of Priya has **no** date of birth; and the reverse.

**AC-64** (US-10, SEC-2, SEC-3, DEC-2 default) *Given* `ctc` written **straight into `DefaultValue`** on either key; *When* Arjun (no level-1 read) and a Positions reader who is not HR Manager read Priya; *Then* **no `ctc` value** is returned by either reader. **BREAK-IT:** put the readers back on `frappe.db.get_value` with no filter; the test must fail. It must also run on **Frappe v16.35.0**, not only v16.33.1. *(How the reader gets there is the engineer's. Candidates, not choices: `frappe.get_list` with permissions on, or `frappe.qb.get_query(..., ignore_permissions=False)`, or filtering the field list by the caller's permission level.)*

**AC-65** (US-10, panel promise) *When* a manager's or Positions reader's response includes at least one **private** field (7.4); *Then* one `Alvoraa Photo Access Log` row is written with `source = "Private detail"`, `employee`, `reference_name` = the comma list of field **names**, `viewed_by`, `viewed_at`, `viewed_on_date`; at most **one row per viewer, per employee, per day**; **no value**. Everyday fields write nothing (unchanged). A forced failure of the insert does not stop the read.

**AC-66** (US-10, brief §6) *Then* a team card that shows any private detail carries the line "Opening private details is recorded." and **every** team card carries one footer line "Need something not shown here? Ask HR." (same words for every manager; it names no one). Words are W11.

**AC-67** (US-10, scenario CF2) *Given* Arjun moves to another store and `reports_to` of his old reports is changed to Kavita; *Then* Arjun's team card returns nothing for them, Kavita's returns the ticked fields, and nothing was cached.

### Part B · the employee's own view (US-12)

**AC-69** (US-12) *Then* the card shows, when it applies: "HR added your joining documents on {date}." where {date} is the earliest `received_on` among rows whose `received_by` is **not** her own login (`[ASSUMPTION]`: that is what "added by HR" means, since nothing else records it); "Kept for at least {N} years after you leave." (D40.1) with N read from `alvoraa_employee_document_years` (default 5); the two amber lines of 10.7, which name **fields only** (never who chose), with "Chosen on {date}" from the key's latest `Version` row, and which appear **only** for a key that has a private tick; the manager line is **read from the setting every time**, never typed.

**AC-70** (US-12, DV9) *Then* a document's own expiry date is worded "Paper expires {date}", and no screen uses "expires" for it.

**AC-71** (US-12) *Then* the sheet reads as 10.7; the role line names the roles from the AC-25 constant; the years from the setting; the manager and Positions lines from their keys.

**AC-72** (US-12) *Then* the empty state, the loading skeleton (within 300 ms), the feature-off hiding (`plan_employee_documents === false`) and the failed-load message (W12, default adopted) each exist and are tested by forcing that state.

**AC-73** (US-12) *Given* a 390 px viewport; *Then* each row is name and meta on the left, status chip and one button on the right, and every button is at least 44 px high (**measured**, not drawn).

**AC-74** (US-12) *Then* "View" calls the employee reader (AC-20), shows an image in an `<img>` and a PDF in a frame, and shows "Opening…" while the bytes arrive (a 3 MB file on a 1 Mbps link is about 24 s per `07` §2, an estimate).

**AC-75** (US-12, DEC-22) *Then* the card and sheet say "Each opening through this portal is recorded." (W7) and a string test (same rule as AC-17: comments stripped, claims about our copy banned, "Not masked", the 079 sentence and, on the product owner's decision D29 of 8 Dec 2026, the two Positions warnings "... the whole document image, not a masked number" allowed, as in AC-17 clause (c)) finds no string on the card or sheet that says our copy is hidden, protected, secure or masked. *[Corrected 8 Dec 2026: it banned the words; same fault as AC-17.]*

### Part C · the 5-year clock (US-13)

**AC-76** (US-13, PRIV-5) *When* a System Manager saves `alvoraa_employee_document_years`; *Then* 5, 6, 7, 8 are accepted; "4", "9", "", "0", "forever", "5.5" are refused with "Give a number of years between 5 and 8."; a change writes a `Version` row; an HR Manager is refused; it appears on the Org Setup page through `LABELS`/`DEFAULTS` (**inferred**: the page lists every `DEFAULTS` key, `settings.py:~440`).

**AC-77** (US-13, OPS-2, OPS-21) *Given* the job runs; *Then* a new pass, **last** in `run_daily`, with its own try/except, counts Employees who are eligible and logs **one line** with counts only: `employee documents retention: eligible {n}, held {h}, no relieving date skipped {k}`. **No names, no files.** It deletes nothing. A forced exception in it does **not** stop the 45-day pass or the others.

**AC-78** (US-13, OPS-20, PRIV-5) *Then* an Employee is eligible only when `relieving_date` is set, `status` is not `Active`, and `today > relieving_date + N years`. **Example:** Priya leaves on 30 June 2031 with N = 5; she is eligible from 1 July 2036 and **not** on 30 June 2036. An Employee with **no** `relieving_date` is never counted or touched. A rehire clears `relieving_date` (**inferred**; tested) and she drops out the next night.

**AC-79** (US-13, OPS-20) *Given* the key holds garbage, blank, 4 or 0; *Then* the pass does **nothing** and logs `employee documents retention: setting invalid, nothing counted`. It never falls back to a shorter number. (Opposite of `_days`, `joiner_housekeeping.py:53-58`, which falls back to 45; the fallback is right there and wrong here.)

**AC-80** (US-13) *Given* leavers at 5 years + 1 day, 5 years exactly, 4 years 364 days; *Then* counted: first only.

**AC-81** (US-13, PRIV-6, OPS-18) `[IF KEPT]` *Then* `Employee.alvoraa_legal_hold` exists (Check, default 0), is at level 1, and the pass excludes held Employees and counts them under `held`. A test ticks it on an eligible leaver and asserts the line.

**AC-82** (US-13, OPS-19) `[IF KEPT]` *Then* `alvoraa_employee_document_delete_on` ships `0`; it **cannot be set to 1** while no count line has ever been logged; with `1` the pass, in batches of **100**, deletes with `delete_permanently=True` only `File` rows reached through that Employee's `Employee Document.attachment` and `earlier_copies`, never a file attached to anything else, never `Version` rows or access-log rows, never an Employee on hold; writes one `Employee documents purge` log row per Employee; clears `attachment`; leaves `received_*`, `verified_*` and status. A test with 500 eligible Employees on dev proves the batch before the number is chosen (`07` OPS-21).

**AC-83** (US-13) `[IF KEPT]` *Decision:* whether `document_number` is cleared with the file (DEC-20). Default: **kept**, because deletion is the one thing that cannot be undone.

**AC-84** (US-13) *Then* the pass never touches the `Alvoraa Photo Access Log` or `Version` rows (OPS-6, OPS-22).

**AC-85** (US-13, OPS-4, OPS-7, OPS-23, OPS-24, PRIV-7) **Release evidence.** *(D40.1, 8 Dec 2026: the card no longer says "Then deleted." It says "Kept for at least {N} years after you leave." The three facts below are still owed before `main`.)* Before the old "Then deleted." line would reach `main`: the three production backup facts (how long kept, whether `BACKUP_BUCKET` is set, what rotates them) are written in `docs/` by the product owner (DEC-13); a runbook line says "after any restore, re-run the retention passes for everything already past its clock" (sibling of `DEPLOYMENT_RUNBOOK.md` §5.12, per `07`; **I did not read it**); the release notes say four things: (1) the hired invite's leftover typed details are erased **after the invite's own 45-day file clock**, not the night after the copy; (2) a restored backup brings deleted documents back; (3) the Desk Attach link refuses HR users on copied rows; (4) files HR attached before this release are unchanged.

### Part D · the employee's upload (US-14, US-15)

**AC-86** (US-14, D12 + D13) *Then* one function `employee_can_act(row)` (section 4) exists; a 20-row truth table (5 statuses × `collect_from` Employee/HR × Active/Left) pins it; a second test fails if `attach_document`, `get_my_documents`, the inbox Part or the chase job contains its own tuple of status names. **BREAK-IT:** add a sixth status to `STATUSES` without updating the function; the table test must fail.

**AC-87** (US-14, SEC-11, OPS-12) *Given* five rows of Priya's, one per status, all `collect_from = Employee`; *When* the **server endpoint** is called for each (not the button); *Then* `Pending`, `Rejected`, `Expired` are accepted; `Received` and `Verified` are refused with "HR already has this document. Ask HR if it needs changing."; on refusal `attachment`, `status`, `received_*`, `verified_*` are **unchanged** and the refusal is logged. **Example:** Priya's passport is `Received`; she posts by hand; nothing changes.

**AC-88** (US-14) *Given* HR marks the row `Received` between Priya's page load and her upload; *Then* the endpoint re-reads the row's status **under a row lock** (`for_update`) before writing; Priya is refused with the AC-87 words; nothing is written. (Same pattern as `link_the_employee`, `joiner_to_employee.py:187-190`.)

**AC-89** (US-14, OPS-12) *Then* the **bytes arrive in our own endpoint** (a single POST with the row id and the file), which checks, **in this order**: (1) the row is the caller's own; (2) `employee_can_act`; (3) size and type; (4) only then writes the `File`. A refused call writes **no** `File` row: the `File` count is the same before and after for each of: `Verified` row, oversized file, wrong type, foreign row. The portal no longer calls `/api/method/upload_file` for this.

**AC-90** (US-14, OPS-13) *Then* a file larger than **5 MB (5,242,880 bytes)** is refused with "That file is larger than 5 MB. Send a smaller photo or scan." (W3); a 5,242,880-byte file is accepted. Not set site-wide (slice 081 recorded that a site value refuses other uploads).

**AC-91** (US-14, OPS-13) *Then* only JPEG, PNG and PDF are accepted, **read from the first bytes**; an mp4, a Word file, or an mp4 renamed `.jpg` is refused with "Send a JPEG, PNG or PDF."

**AC-92** (US-14, OPS-14) *Then* one user is limited to **10 uploads an hour and 30 a day**, counted **including refusals** (`_limited`, `field_app_limits.py:59`); the 11th in an hour is refused with "Too many uploads. Try again in an hour." `[ASSUMPTION]` the numbers are `07`'s suggested and adjustable.

**AC-93** (US-14, SEC-1, Q7, OPS-15) *Then* the stored file is private (set by the server, **never read from the request**), has no `attached_to_*`, and its owner is `Administrator`. AC-18 and AC-23 are repeated **with a file Priya uploaded**.

**AC-94** (US-14, SEC-11, `07` dangerous item 3) *Then* the new endpoint has **no `file_url` parameter**; the old `attach_my_document` is **removed**; a call that passes a `file_url` of another person's private file cannot point Priya's row at it. A string test finds no `upload_file` in `uploadMyDocument`. `[ASSUMPTION]` a cached old page gets "Could not save the upload" until reload.

**AC-95** (US-14, SEC-12) *Given* Priya; *When* she posts Frappe's generic `/api/method/upload_file` with `docname` = Arjun's employee id; *Then* **no `File` row** has `attached_to_name` = Arjun's id. With her own id, the result is **recorded** (inferred today: depends on a write check that `Employee` role does not hold, `07`/01c SEC-12). The slice's own flow no longer depends on it.

**AC-96** (US-14, scenario AD2) *When* an upload is accepted; *Then* `attachment` = the new file, `status = "Received"`, `received_on` = today, `received_by` = her login, `verified_on`/`verified_by` cleared **after** `earlier_copies` took them (AC-98), and **if `expiry_date` is before today it is cleared**. *Then* the next `expire_documents` run leaves the row `Received`, and her next inbox has no item for it. **Example:** Priya's passport expired on 3 March 2031; she uploads on 4 March; the row says `Received` with no expiry date; HR types the new date when verifying. **BREAK-IT:** restore the old `attach_document`; the 03:00 run must flip it back to `Expired` and the test fails.

**AC-97** (US-14, D12) *Then* `can_upload` is `employee_can_act`; the button reads "Upload" when the row has no file and "Replace" when it has one; `Received` and `Verified` rows show **no** button; no row ever shows Delete. A row HR collects shows "collected by HR" (existing).

**AC-98** (US-15, PRIV-8 ⚠ DEC-1 default) *Given* Priya's passport row: file F1, `Verified` 14 March 2027 by Meera, now `Expired`; *When* Priya replaces it with F2; *Then* `earlier_copies` holds one item `{file: F1, replaced_on: today, status_before: "Expired", received_on, received_by, verified_on: 2027-03-14, verified_by: Meera}`; F1's `File` row and bytes still exist; the row's `attachment` = F2, status `Received`; HR opens F1 through the HR reader with `copy=1` and F2 without it. A first upload on a `Pending` row writes no earlier copy. **The rule has no condition on `received_on` or `verified_on`** (see DEC-1 for why).

**AC-99** (US-15) *Then* Priya sees **only the current** file; `get_my_documents` carries no `earlier_copies`; the employee reader refuses a `copy` parameter.

**AC-100** (US-15, scenario AD1/AD7) *Then* `verified_on` and `verified_by` are **kept** when a row becomes `Expired` by either path (`validate_documents` lines 111-113 are changed so only `Pending`, `Received`, `Rejected` clear them); they are cleared as today when HR sets `Rejected`. **BREAK-IT:** restore the old lines; a test that saves the Employee after the 03:00 run finds `verified_by` empty and fails.

### Part D · the jobs and the chase (US-16, US-17)

**AC-101** (US-16, PRIV-9, OPS-36) *When* `expire_documents` flips a row; *Then* `modified` and `modified_by` on the **child row** are updated (the `update_modified=False` at line 236 is dropped for this write); one log line carries counts only: `employee documents: expired {n}, pre-expiry notices {m}`. **Example:** "In 2031 Meera asks why Priya can suddenly replace a passport HR filed: the row says changed at 03:00 on 14 March 2031 by Administrator."

**AC-102** (US-16, `07` D13 §4) **Release check.** Before the first 03:00 run after release, a **read-only count** at DTC of `Employee Document` rows with `expiry_date` before today and status `Received` or `Verified` (needs the product owner's go). Each will turn `Expired` that night and, once the chase is on, be chased. The number goes to the product owner first.

**AC-103** (US-16) *Then* the "expiring soon" notice (`reminder_days_before_expiry`) goes to HR **in scope only**, not to the employee (the employee cannot act yet: section 4). `[DEC-21]`.

**AC-104** (US-16, PRIV-10, R6) *Given* two companies, an HR Manager in each; an expired document on company B's Priya; *Then* company B's HR Manager gets a bell row (`Notification Log`) **and no email**; **company A's HR Manager gets nothing**; the recipient test is `access.employee_in_scope(employee, user=<that HR>)`. **BREAK-IT:** restore `_notify` as it is (`employee_documents.py:265-266`, every enabled HR Manager); company A must receive it and the test fails.

**AC-105** (US-17, OPS-31) *Given* seven employees: (a) Active, login, `Pending` passport, `collect_from = Employee`; (b) same but `collect_from = HR`; (c) `Left`; (d) Active, **no** `user_id`; (e) `Received`; (f) `Verified`; (g) `Rejected` and (h) `Expired`; *Then* the chase list contains (a), (g), (h) and **not** (b), (c), (d), (e), (f).

**AC-106** (US-17, OPS-35, G12) *Then* `get_inbox` has a part `my_documents`, `route` = My profile, `scope` = "the caller's own checklist rows for which `employee_can_act` is true", **derived on every call, never stored** (no `ToDo`, no `Notification Log`, no cache); `count` equals the length of the list it links to; rows carry only `name`, `document_type`, `status`, `action`, `waiting_since` (never a file, URL, number or remark); labels "{n} document to send" / "{n} documents to send"; the part counts 0 with **no query** for a caller with no Employee or while the switch is off; `PARTS`, `ROW_KEYS` and `parts()` agree (`inbox_api.py` raises `PartDefinitionError` if not); and the nav total adds it (`inbox_api.py:1222` today sums approvals, policies and my requests). *When* HR marks the row `Received`; *Then* the item is gone on the **next** call.

**AC-107** (US-17, PRIV-10, D13) *Then* the daily email is **one digest per employee**, not one per document (OPS-32). Subject: "Documents HR is waiting for". Body names the **type** and the state in words ("not yet sent", "sent back, please send a clearer copy", "needs renewing") and points to My profile. It contains **no** file, URL, `document_number`, expiry date, HR's `remarks`, the employee's manager, or any other person. Example: *"Hello Priya, HR is waiting for 2 documents from you: Passport — not yet sent; PAN card — sent back, please send a clearer copy. Open My profile in the portal to send them."*

**AC-108** (US-17, PRIV-10) *Then* the digest goes **only to the employee**: no HR Manager, no manager, no CXO copy, and `_notify` is **not** used.

**AC-109** (US-17, OPS-33) *Then* `alvoraa_document_chase_on` ships **0** and gates **both** surfaces; at 0 the 09:00 job logs `employee documents chase: counted {e} employees, {d} documents, nothing sent` (no names) and the inbox part counts 0; at 1 it sends and the part lists. A value other than 0 or 1 is refused. **Release check:** the counts are read and `mute_emails` is read back for that site before anyone turns it on (DTC is 1 today; the product owner plans to change it on 8 December 2026).

**AC-110** (US-17, OPS-34) *Given* 30 qualifying employees and a kill after 10; *When* the job is run again; *Then* all 30 have been mailed **exactly once**, `last_chased_on` = today on each, and a third run the same day sends **nothing**. Each employee is committed on their own; a failure for one is logged (id only) and the rest go on.

**AC-111** (US-17, OPS-36) *Then* the chase has **its own cron line** `0 9 * * *` in `hrms/hooks.py` beside the existing `0 3 * * *`; it never runs inside `expire_documents`, so a fault in one cannot stop the other. Server time zone **not checked**; 09:00 is server time.

**AC-112** (US-17, D13) *Given* Priya was mailed today and HR marks her passport `Received` at 11:00; *Then* the next 09:00 run sends her nothing for it and her next `get_inbox` has no item. *When* HR marks it `Rejected`; *Then* both return at the next run and the next call. Example: she is chased on 7 December, sends a scan on 8 December, HR rejects on 9 December: the item is back on 9 December; the mail on 10 December.

**AC-113** (US-17, OPS-33) **Release check.** The first **count-only** run at DTC is read. The lead's expected figure after the 7 December fix is **226 documents, 9 people**. If the run shows anything else, the engineer reports the difference and the product owner decides before the switch goes on. (It may differ because the lead's figure may not apply OPS-31's filter: **not checked**.)

### Part D · HR's removal, leavers, no new surface (US-18, US-19, US-20)

**AC-114** (US-18, PRIV-12, SEC-6 recovery) *Given* Meera (HR set, in scope) and a row with a file; *When* she chooses "Remove" and gives a reason of 1 to 500 characters; *Then* in one transaction: the row's file(s) (current and earlier) are deleted permanently (the bytes go when no other `File` row shares the hash, `07` S4); `attachment`, `document_number`, `earlier_copies`, `received_*`, `verified_*` are cleared; `status` becomes `Pending`; **the log row is written first**, as the first step of the same transaction: one `Alvoraa Photo Access Log` row with `source = "Employee document removed"`, the document type, the remover and the time, and the typed reason (trimmed to 500 characters) in its read-only `reason` field. **If that insert fails, nothing is removed** (no file deleted, no field cleared). The `reason` is readable only by **HR Manager and System Manager** (the log's only two permission rows). **No Comment, ToDo, notification or field on the Employee ever holds the reason**, so Arjun (manager), a peer and Priya (employee) cannot read it by any route. *[Corrected 8 Dec 2026, see "Corrections" below. This criterion first said the reason goes in a Comment on the Employee, which any reader of the Employee could read.]* **Oracles:** (a) `reason` equals the typed text; (b) as manager, peer and employee over real HTTP, the reason text appears in no response from the Employee, its Comments, or the log (log refused); an HR control reads it; (c) with the log insert forced to raise, the file, `attachment` and `status` are unchanged. Proof: `test_slice100_priv12_a_removal_reason_is_not_readable_by_the_manager_the_employee_or_a_peer` (`test_slice_100_proof.py:191`; I read its name, not its body). The invite's own copy is untouched. **Example:** Meera links Priya's invite to the wrong Employee, Priya Nayar; she removes Priya Nair's three copies from Nayar's record, then adds the right ones by hand. The link itself cannot be undone (terminal, `_refuse_a_revival`).

**AC-115** (US-18) *Then* Priya, Arjun, a Positions reader and an HR Manager **out of scope** are refused "You cannot remove that document."

**AC-116** (US-19, PRIV-13) *Given* a person whose status is `Left`; *Then* `get_my_documents`, the employee reader, the upload endpoint and `get_inbox` return nothing for them (`hr_api._get_employee` filters `Active`, `hr_api.py:305-313`); the card has **no** "Due to be deleted on ..." line and no screen promises a leaver anything. The sheet says "After you leave, ask HR."

**AC-117** (US-20, SEC-13) *Then* the repository check that counts whitelisted endpoints and `allow_guest=True` shows **no new guest route**, no new role, no new app, no new self sign-up; every new whitelisted function is POST where it writes and rate limited.

**AC-118** (US-20, PRIV-1) *Then* a test asserts every name in the two allow-lists and every private field is a row of the table in 7.4; and a document type with a blank `category` is treated as sensitive: a test passes `category = ""` and the warning lists it as private (`people_settings.SENSITIVE_CATEGORIES`, line 73: **today a blank category is not in it, so the test fails first**; the fix is to treat blank as sensitive).

**AC-119** (US-20, PRIV-11) *Then* the PII-in-logs scan over the diff is clean; `frappe.logger("alvoraa")` lines about documents carry the row id and the employee id only (existing shape, `employee_documents_read.py:207-212`).

**AC-120** (US-20, PRIV-11) *Then* the diff adds **no cache**, **no thumbnail** of a document, **no second copy of bytes** beyond the hash-sharing row, **no list view**, **no AI call**; the reviewer checks the opposite failure too.

### Late additions (found while tracing; they belong to the parts named)

**AC-121** (US-1, OPS-7, brief Part A item 6) *When* the nightly job deletes a **hired** invite's own copies after their 45-day clock; *Then* HR's bell row reads "The copies on invite {ref} were deleted after {days} days. The copy on the employee record is safe." and **not** "Identity documents on a joiner invite were deleted ... Ask again if you still need them." (`_tell_hr_the_documents_went`, `joiner_housekeeping.py:231-248`, read) whenever that invite's Employee has at least one row with a file; with none, the existing words stand. It still names the **reference**, never the person (existing rule).

**AC-122** (US-2, brief §11) *Then* the existing log line `joiner linked to an employee` (`joiner_to_employee.py:218-221`) carries counts `{copied} copied, {already} already there, {failed} failed` and **no name and no file**. After the first 10 DTC hires, the number of `failed` is read; the target is 0.

**AC-123** (US-8, US-9, brief kill criterion) **Release check, not an automated test.** Five people who are **not** HR specialists, on a laptop, with the task in `01b` §10. Pass: at least 4 of 5 name the right order of magnitude of people who can now see the field **and** say correctly that the tick does not stop someone in Desk. **If 2 of 5 fail the first question, Part B does not ship** (the brief's own kill criterion).

**AC-124** (OPS-8, OPS-10) **Release checks.** (a) AC-3, AC-18, AC-23 and AC-64 are run once in a throwaway container of the **production image (Frappe v16.35.0)**, because every Frappe fact here was read in v16.33.1. (b) `Log Settings` on each stack is read to confirm `Version` rows for the settings keys are not cleared (the `people_settings.py` docstring says so; **`Log Settings` itself was not read**).

**AC-125** (D39.1, D40.2, PRIV-3) *When* a save newly ticks **any** document type in `alvoraa_positions_document_types`, whatever it is called; *Then* the server refuses it without the current `warning_version` and a matching `audience_shown`, exactly as for Aadhaar and PAN, and the `Version` row carries `private_added` (the recognised ones, as before), `other_added` (the rest), `warning_version` and `audience`. An un-tick, or a type that was already ticked, needs no warning. Which types an HR Manager may tick or un-tick is unchanged (D32, still by name). `WARNING_VERSION` is `"100-2"`. **BREAK-IT:** make `other_documents_added` return `[]`; the test that ticks "Passport" with no version must go red.

**AC-126** (D39.1, D40.2) *Then* the panel for a document-picker tick shows, in this order: the named sentence for each recognised type (Aadhaar, PAN), then **one** generic sentence naming every other newly ticked type: "You have not told us what these hold, so check before you turn this on."; then the unchanged "This is not consent. It is a record of your choice." last. A tick of only unrecognised types shows the generic sentence alone. A tick of only recognised types shows no generic sentence. **BREAK-IT:** remove the generic row; the DOM test for a Passport tick must go red.

---

## 12 · Edge cases that actually bite

| # | Case | What must happen | AC |
|---|---|---|---|
| E1 | **Two Priya Nairs.** HR picks the wrong Employee | The confirm shows designation, branch, joining date and every file. After a wrong link, HR removes the copies with a reason and adds the right ones by hand. **The link cannot be undone** | AC-10, AC-114 |
| E2 | **Re-hire.** An old Employee record comes back; `relieving_date` is cleared | Existing rows say "Already there"; the retention clock drops out (cleared date); `Pending` rows are chased again if she is Active with a login | AC-6, AC-78 |
| E3 | **Two HR users press "Link it" at once** | The second is refused by name (existing row lock); no file is copied twice | AC-16 (existing guard `joiner_to_employee.py:187-190`) |
| E4 | **HR marks `Received` while Priya uploads** | Server re-reads status under a lock; one wins; Priya is told | AC-88 |
| E5 | **Priya double-taps Upload, or has two tabs open** | The second call finds the row `Received` and is refused. The rate limit counts both | AC-87, AC-92 |
| E6 | **Expired document uploaded over** | Past `expiry_date` is cleared, so it does not snap back to `Expired` at 03:00 | AC-96 |
| E7 | **A filed document turns `Expired` years later** | Recorded (who/when), `verified_*` kept, an earlier copy kept on replace | AC-98, AC-100, AC-101 |
| E8 | **Mass `Pending` rows.** `fill_checklist` on a bulk import, or `backfill_checklists` for a new document type, creates rows for hundreds at once | Nobody is chased until the switch is on; the first run counts only; staff with no login are never chased; types HR collects are never chased | AC-105, AC-109 |
| E9 | **An employee who left, or has no login** | Not chased, cannot upload, gets nothing | AC-105, AC-116 |
| E10 | **`collect_from` changed from Employee to HR** after rows exist | The predicate reads it live: the row stops being chased and the button goes | AC-86 |
| E11 | **A manager with no manager, or an employee with no manager** | An employee with no `reports_to` is in nobody's team card; counts in neither A nor R | AC-50 |
| E12 | **Circular reporting** (A reports to B and B reports to A) | Each is a "direct report" of the other under the definition; each would see the other's ticked fields. A data fault, **not prevented here** | AC-61 |
| E13 | **Manager moves store** | Old reports vanish from his card the same day; nothing cached | AC-67 |
| E14 | **A manager's login is disabled, or the manager has left** while reports still point at him | Not counted; nobody can read as him | AC-50 |
| E15 | **Neha ticks, then unticks, then ticks again** | Three `Version` rows; the standing line reads the latest of that key | AC-54, AC-59 |
| E16 | **Audience grows after the choice** (a new HR Manager role is granted) | The standing line says it has grown | AC-59 |
| E17 | **A tenant has only 2 HR people** | The panel says "2 people". Fine; nothing special | AC-50 |
| E18 | **Same bytes uploaded for two people, or a legacy file with the same bytes** | Frappe shares the stored file between the two `File` rows (`07` S1). A stranger who could already fetch the older row's URL can fetch the same bytes by it. **No new exposure**, but the door test uses distinct bytes so a shared hash cannot hide a refusal | AC-18 |
| E19 | **A document type is renamed or deleted after being ticked** | Skipped quietly in the list (existing E17 of 078), refused by the endpoint. A joiner file with an unmatched type is "Could not copy" | AC-7 |
| E20 | **Huge file on the invite** (the site ceiling is 25 MB today, `07` OPS-13) | The copy is synchronous in the request. Not measured. A failure is "Could not copy" and the original stays | AC-7 |
| E21 | **Holiday, time zone** | None matter to a date-only rule. "Today" is the server's `today()`; 09:00 is server time; the server's time zone is **not checked** | AC-111 |
| E22 | **Hold lifted on an old invite** | Deletes that invite's files the same night | AC-38, AC-41 |
| E23 | **A restore from backup** | Deleted files return; runbook line re-runs the passes | AC-85 |
| E24 | **The plan switches `employee_documents` off** | Card hidden, endpoints refuse, the job returns early (`feature_enabled`, `employee_documents.py:227`) | AC-72 |
| E25 | **A joiner re-uploads the same type** | Latest copied; the earlier shows a note | AC-9 |
| E26 | **An agency worker who never used the joining form** | Not part of this flow; HR adds documents as today. Q9 open | OQ-9 |
| E27 | **A copied document's Desk Attach link** | Refused for every HR user except the owner (`Administrator`). HR uses the portal reader | AC-26 |

---

## 13 · Non-functional requirements for this slice

Numbers come from `.claude/context/nfr-budget.md` (lines 54-57, read) and `07`. **No row of the budget covers the hire-time copy**, so that line is a proposal and is marked.

| Dimension | Number | Where it comes from |
|---|---|---|
| Employee self-service action, p95 | **≤ 1.5 s** server time after the bytes arrive | `nfr-budget.md:55` |
| Employee-facing card on a 3G phone, p95 | **≤ 2.5 s**, skeleton within **300 ms** | `nfr-budget.md:56`. The card carries no image. Opening a document is on tap, after the card has drawn |
| Whitelisted API call, p95 | **≤ 500 ms** (excludes streaming the file) | `nfr-budget.md:57` |
| Hire-time copy (`link_the_employee`) | **proposal: p95 ≤ 5 s for up to 6 files of up to 3 MB**; runs **in the request**, no queue, because the screen must show the result | no budget row; `[ASSUMPTION]`, **not measured** |
| Warning counts | read live; **no cache**. Cold first call measured 845 ms for `position_readers()`, 6 ms warm, on 411 users; manager count 1.1 ms (`07` §2, measured on the local bench) | A cached count makes the legal record wrong |
| Inbox part | the same two reads `get_my_documents` does today (own rows, all document types); **no row limit needed**; inbox lists are capped at `LIST_CAP = 50` (`inbox_api.py`, read) | `07` D13 §3 |
| Volume at DTC | about 585 logins `[ASSUMPTION]` from a memory note; **9 people and 226 documents** in the first chase (lead's figure) | |
| Chase email volume | one digest per person per day: **9 a day at DTC today**, at most 585 a day if everyone were chased; at an assumed 1 s each, about 10 minutes across a few scheduler ticks (**estimate, not timed**). Scheduler ticks every 4 minutes (memory note, not re-read) | `07` D13 §1 |
| Background work | the chase is its own cron line on the **default** scheduler queue; the retention count is a step in the existing daily job; **nothing goes on the long queue**. The delete pass (if kept) is batches of **100** | `07` OPS-21, D13 §1 |
| Upload | **5 MB** per file; JPEG/PNG/PDF; **10 an hour, 30 a day** per user; the 120 requests a minute nginx zone does not protect disk (`07` OPS-14) | `07` OPS-13, OPS-14 |
| Disk | straight swap frees nothing today either; "keep the earlier copy" adds about 3 MB per replacement: about **300 MB a year per 1,000 employees** if 10% replace one document (`07` OPS-17, assumptions) | |
| Personal / sensitive data | identity images (statutory-id) and bank/pay/date of birth. Never in a cache, log line, error message, notification, PDF or model prompt | PRIV-11 |
| Queries on the hot paths | `get_my_documents`: 2 reads. `get_inbox` part: 2 reads, **no new index**. Readers: 1 read per call. The audience count: 3 reads at open and 3 at Save, about 10 ms each | `07` §2 |
| Retention of the data | section 17 | |

---

## 14 · Data migration and backfill

**Nothing to convert.** See 7.8. Operations that touch live data are: the three DTC invite copies (AC-38 to AC-42), turning the chase on (AC-109), and (if ever) the delete switch. **Rollback** is in 7.8.

---

## 15 · Notifications and messages (exact copy, trigger, recipient, what must never leak)

| # | Message | Trigger | Recipient | Words | Must never contain |
|---|---|---|---|---|---|
| **N1** | Daily digest email | 09:00 job, switch on, `employee_can_act` rows, not yet stamped today | the employee only | Subject "Documents HR is waiting for". Body as AC-107 | file, URL, `document_number`, expiry date, HR's `remarks`, any other person, the manager |
| **N2** | "Pending for you" item | each `get_inbox` call, switch on | the signed-in employee | "{n} document to send" / "{n} documents to send" | file, URL, number, remark |
| **N3** | Upload refusals (inline, in the portal) | AC-87..92 | the employee | status: "HR already has this document. Ask HR if it needs changing." · size: "That file is larger than 5 MB. Send a smaller photo or scan." · type: "Send a JPEG, PNG or PDF." · rate: "Too many uploads. Try again in an hour." · cap of a row: none | the status of other people's rows |
| **N4** | HR bell row: document expired | 03:00 job | HR **in scope of that employee only** | existing subject "Employee document expired: {name}" and the list of types (`employee_documents.py:240, 269-289`). **No email** | document number, URL |
| **N5** | HR bell row: expiring soon | 03:00 job | same | existing "Employee document expiring soon" | same |
| **N6** | Hire result and confirm | section 10 | HR | section 10 | file names beyond the type, contents |
| **N7** | Refusals in settings | AC-44, AC-55, AC-56 | the caller | existing and W13 words | the value |
| **N8** | Release notes | the release | HR and System Manager | AC-85 | |

**Never in any notification:** a leave reason (not touched), another employee's document status, an Aadhaar or PAN number, a file address. **The old `_notify` is not used by the chase** (AC-108).

---

## 16 · Localisation and accessibility

- **Every new string is translatable.** Python: `_()`. Portal JS: the existing `__()` / `drT()` helper (`portal.js` `myDocsShown` uses `drT`). The joining page uses `_()` with `| tojson` (`joining.html:274-279`). **Hindi is deferred to ALV-462**; nobody has `lang` set to Hindi today (memory note, not re-read). Hindi is not drafted here.
- **Dates** use the existing portal date format ("12 January 2027" on screens, "12 Jan 2027" in rows, from the prototype). **Money** in examples uses ₹ with Indian grouping.
- **Frontline phone user.** Priya sees: the card (names, status chip, one button per row), "Pending for you" on Home, and the viewer. Buttons are at least 44 px at 390 px (AC-73). Nothing needs a laptop. A 5 MB photo on 3G takes time: the viewer says "Opening…".
- **Accessibility, WCAG 2.2 AA** (`nfr-budget` §7, quoted by 01b, not re-read): every dialog `role="dialog"`, `aria-modal`, `aria-labelledby`; focus moves in and Escape closes; checkboxes are real inputs with labels; every chip has a word beside its colour; the amber note on the result is `role="alert"`; the panel's colour is never the only signal; the warning's heading takes focus. Amber text contrast was **not measured with a tool** (01b).
- **Screen reader:** the three outcomes are words with icons; "Private" is a word beside each private field, not a colour.

---

## 17 · Audit and traceability (can it be reconstructed a year later?)

| Question | Answer, and where it lives | Kept |
|---|---|---|
| Who chose what managers / Positions readers see, when, with which audience figure and which wording? | `Version` row per save: `owner`, `creation`, key, old, new, `audience`, `private_added`, `warning_version` (7.6) | **never purged** (OPS-6, OPS-10; check `Log Settings` on each stack: **not checked**) |
| Who opened a copied document? | `Alvoraa Photo Access Log`, `source = "Employee document"`, one row per viewer per document per day; Desk and URL reads are **not** logged, so SEC-1 removes those routes rather than watching them | never purged (19 Nov 2026 decision, per 01c §3) |
| Who looked at a private detail? | same table, `source = "Private detail"` (AC-65) | never purged |
| Who removed a document and why? | access-log row with its `reason` field, HR Manager and System Manager only (AC-114). **Not a Comment** (corrected 8 Dec 2026) | never purged |
| What turned a document `Expired`, and when? | child row `modified`/`modified_by` (AC-101), `verified_*` kept (AC-100) | with the row |
| What was replaced? | `earlier_copies` (AC-98) | with the row; files to their own clock |
| Who linked the invite and what was copied? | the invite's `Comment`/`Version` from `doc.save()` plus the log line `joiner linked to an employee` (`joiner_to_employee.py:218-221`, read) with counts | existing |
| What did the retention job count or delete? | the daily log line (counts only); deletion `[IF KEPT]` writes a receipt row per Employee | logs per the host's rotation (not checked) |
| Was the choice "shown"? | `warning_version` present (AC-53). **Proves the browser sent it, not that a person read it** | |

**Retention summary (what is kept, how long, on whose instruction).**

| Data | Kept for | Instruction | Survives an erasure request? |
|---|---|---|---|
| A copied identity or tax document | **5 years after exit** (setting 5 to 8) | counsel, 7 Dec 2026 §1 rows 2 and 3 | **Yes** while the statutory purpose stands; only an unnecessary extra document may be erased on request (§1 row 4) |
| The invite's own copy | **45 days** (setting 30 to 60) | counsel §1 row 3 | n/a |
| `Version` and access-log rows | never purged | 19 Nov 2026 decision (01c) | Decision-bearing, so yes |
| The digest emails | **cannot be recalled** | | n/a |
| `earlier_copies` and its files | same as the document | | same |

---

## 18 · Compliance-impact sub-analysis

I build this on `01c`; I do not re-derive it and I do not contradict it silently. **I am not a lawyer. Nothing below is a statement of what the law requires.** I did **not** re-read `.claude/context/security-compliance-baseline.md` or `compliance-feature-map.md` end to end this session (I grepped the map for documents, retention and purge: items A6 "Retention and purge engine" and C3 "Document vault with expiry and purge" exist as unbuilt P0/P1 features; see the note after table 2).

### 1 · Data touched

| Field / object | Class | Purpose collected for | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Copied Aadhaar, PAN, bank proof, other joiner files | `statutory-id` / `sensitive` | employment and statutory compliance (counsel §1 row 1, DPDP s.7(i)) | per counsel | **No new collection from the person**: the files were already collected on the joining form. **New: they are now kept for years instead of 45 days** |
| `Employee Document.document_number` | `statutory-id` | filing | same | no |
| `personal_email`, `permanent_address`, `date_of_birth` | `sensitive` (level 0 / 0 / 2) | HR record | existing | no. **A new screen can show them** |
| `pan_number`, `bank_ac_no`, `ctc` | `sensitive`, level 1 | payroll / tax | existing | no. **A new screen can show them** (withheld by default, DEC-2) |
| The record of a visibility choice (`Version.data`) | personal data **about an HR or IT user** | proving the controller chose (D5) | legitimate interest `[ASSUMPTION]` | yes, but it holds a user id, a time and field names only |
| `Alvoraa Photo Access Log` new rows (private reads) | personal data about a manager and a viewed person | answering "who looked" | | yes: viewer, employee, field names; **never a value** |
| `earlier_copies` | `statutory-id` (file names only) | keeping what was filed | | yes |
| The chase digest | internal | nudging the person | | no new data; a new use of status data |

**Minimisation.** Nothing new is asked of anyone. The outcome (keep what was filed) is impossible without keeping the file. `earlier_copies` holds **file names and dates, not numbers**.

### 2 · Obligations engaged

| Obligation | Source | What this slice does | Feature |
|---|---|---|---|
| Keep identity and tax papers 5 years after exit | counsel 7 Dec §1 row 2 | copy; clock counts | AC-1, AC-76..80 |
| The 45-day clock stays on the joining-form copy | counsel §1 row 3 | untouched | AC-3 |
| No erasure while the purpose stands | counsel §1 row 4 | the employee cannot delete; HR removes an unneeded extra | AC-23, AC-114 |
| **Zero access for line managers, store managers, supervisors, peers** | counsel §1 row 5 | **Departed from under D5.** Default: nothing offered to managers beyond what is ticked; documents never to managers (D11) | AC-18, AC-28, AC-43..64 |
| **Payroll sees only PAN and UAN** | counsel §1 row 5 | **Not met, and we do not claim it** (A3) | AC-36 |
| **Employee read-only on her own** | counsel §1 row 5 | **Departed from under D10, narrowed by D12** | AC-87 |
| Bulk download and export blocked | counsel §1 row 6 | `zip_files` closed; one file per request | AC-30, AC-33, AC-34 |
| Every HR and Payroll view logged | counsel §1 row 6 | portal reads logged; Desk and URL routes removed | AC-18, AC-29 |
| **Aadhaar stored and displayed masked unless unmasked is strictly needed for EPFO/UAN** | counsel §1 row 6 | **Not met by design (D6).** Says so in four places | AC-11, AC-17, AC-39 |
| Notice at collection states how long it is kept | DPDP (via 01c PRIV-7) | the joining page changes in the same release | AC-32 |

**Check against `compliance-feature-map.md`.** A6 (retention and purge engine with an audit receipt) and C3 (document vault with expiry and purge) cover **the delete branch** and are unbuilt. `[IF KEPT]` AC-82's receipt row is the minimal version of A6's receipt. **I did not re-read those rows' sources.**

### 3 · Visibility delta (who can see something they could not before)

| Who | Newly able to see | Under what condition | Staging |
|---|---|---|---|
| A direct manager | the ticked private fields of **their own direct Active reports** | Neha ticked them and passed the panel | `date_of_birth` is **already** readable by any role with Employee read (level 2): the tick moves it to a screen. `personal_email`, `permanent_address` are level 0: same. **`ctc`, `bank_ac_no`, `pan_number` are level 1 and genuinely closed today: the real widening, withheld by default (DEC-2)** |
| A Positions reader | the ticked fields, and ticked document **images**, for **everyone in their company and branch** | same | same; images are on this card only (D11) |
| HR Manager / System Manager | any copied document in their scope, not only ticked types | by default role | new for HR: today the ticked list applies to everyone (`employee_documents_read.py:185-187`) |
| Priya | what is held, how long, and what each audience can see | always | more information, never less |
| **Must not** (each with an AC) | Arjun opening Priya's copy; a peer; another employee; a store HR in the wrong branch; company A's HR getting company B's mail; a leaver's data; Priya deleting; Priya touching another's row | | AC-18, AC-27, AC-104, AC-116, AC-23, AC-95 |
| **Unchanged exposure, said honestly** | Anyone who can read an Employee can still open files HR **already** attached in Desk | | DEC-22, AC-24 |

### 4 · Decision automation

**The system makes no decision about a person.** The status is set by HR, by the employee's upload, or by a date rule (`Expired`, which `expire_documents` and `validate_documents` already apply). The chase tells a person a document is outstanding; nothing is scored, ranked or blocked. **Accountable human:** HR sets and corrects status. **What the employee is told:** the card and the sheet say what is held and why. **How she contests:** "Something wrong? Ask HR." (the prototype's own line); HR can change a status in Desk. **No AI, no inference, no monitoring of any person's behaviour.** The log of a manager's private-detail reads (AC-65) is an audit trail of access to **employees'** data; it is not a performance measure of the manager and no screen ranks managers by it.

### 5 · Retention and deletion

Section 17's table. **What changes:** identity files are kept years, not days. **What does not:** the 45-day invite clock; the "never purge" rule for audit rows. **What survives an erasure request:** the copied documents (counsel §1 row 4) and the audit rows.

### 6 · ⚠ Open compliance questions

| # | Question | Who must decide | What it blocks |
|---|---|---|---|
| C1 | Does counsel's EPFO/UAN exception cover DTC, in writing? | Counsel, via the product owner | **Lifting the hold on any invite holding an Aadhaar** (AC-39) |
| C2 | Where the customer is the controller and we are the processor, does a dated record that their administrator was shown a specific warning and proceeded discharge our obligation for a line manager's access, given counsel's "zero access"? (01c's wording; I add nothing) | Counsel | **Shipping Part B to any tenant** |
| C3 | **Who accepts the residual risk under D7, by name?** `product-context.md:177` reads `Named compliance owner: TODO` (01c read it; I did not re-read) | The founder | Part B |
| C4 | Is a DPIA required for "employee identity documents and visibility settings"? 01c's view: strongest candidate the product has had; none exists (`docs/security/` holds one file) | the (missing) compliance owner | **Part B, before it ships to a tenant** |
| C5 | A3: do DTC's payroll staff hold HR Manager (so they see everything)? Unverified, from a memory note | Product owner, with a read-only count | the claim "we meet counsel's payroll rule" (never made) |
| C6 | The new joining-page sentence (AC-32) | Counsel (low) | PRIV-7's release |
| C7 | The retention default: counsel's three answers (5 years from the wage month; at least 5, 6 to 8 for tax and PF; 5 to 8 from the last entry/exit) are compatible only as one setting defaulting to 5 that a tenant may raise (§2) | Counsel / product owner | whether 5 is the right default for DTC |
| C8 | Whether a backup that still holds a deleted document breaches the "Then deleted" promise | Counsel + product owner's three backup facts (AC-85) | the words "Then deleted." reaching `main` |
| C9 | A daily email naming a document type (not a number) to the employee's own address: does it need anything in the privacy notice? | Counsel (low) | turning the chase on |

### 7 · AI features

None. No AI is specified, and none may be added (PRIV-11). **Prohibitions:** nothing in this slice asks for AI-set ratings, emotion or voice or facial inference, passive monitoring, or individual surveillance. I checked each requirement against that list.

---

## 19 · ⚠ DECISIONS for the product owner (listed apart; I decide none of them)

Each has a **fail-closed default**: what the engineer builds if no answer arrives, chosen so that **no one is blocked, nothing deletes, nothing sees more, nothing sends**. Decisions already made (D1 to D13) are not re-argued here.

### DEC-1 · What "replace" means when a document may have been filed on a statutory register (the one you have not ruled on)

**In plain words, what I specify.** *Replace* means **Priya adds a new file and the row points to it. The earlier file and its verification record are kept on the same row until their own 5-year clock runs out. HR sees both; Priya sees the current one. Nothing she does ever deletes a file.** (AC-98.)

**Your recommendation** (recorded in `00-decisions.md`) was: keep the old file **if `received_on` or `verified_on` is set**. **I recommend dropping the "if".** The condition cannot tell a rejected scan from a filed document, because (proven) a row's `received_on` is set the moment anything is uploaded (`attach_document` line 170, `validate_documents` lines 103-105), so a `Rejected` row **always** has it; and `verified_on` is wiped on any non-`Verified` status by the next Employee save (`validate_documents` lines 111-113; fixed separately by AC-100). One unconditional rule is smaller than a rule that has to guess, and the extra cost is nothing: the old file already stays on disk today because `attach_document` only changes the pointer.

| Option | What it does | Problem |
|---|---|---|
| **A. Yours, conditional** | keep the old file only if `received_on` or `verified_on` is set | cannot separate rejected from filed (above) |
| **B. Unconditional keep (mine, the default)** | every replace keeps the earlier file and its record | none beyond a field and a drawer line |
| **C. 01c's fail-closed** | the employee cannot replace a row that was ever `Received`/`Verified`, even at `Expired` | **breaks D12's own example** (a `Rejected` passport must be replaceable), unless "ever" means "ever `Verified`", which again needs AC-100 |

**Fail-closed default: B.** It is the most protective of evidence and does not contradict D12.

### The rest

| # | Question | Options | **Fail-closed default** | Blocks |
|---|---|---|---|---|
| **DEC-2** | **Where to stage D7.** A tick on `pan_number`, `bank_ac_no` or `ctc` (all level 1, HR Manager alone) would show a field Desk, REST and report view hide, while DTC believes its own lock holds (`01c` §0.1, proven). **P:** a tick overrides the lock **knowingly** (add one honest paragraph to the panel). **Q:** withhold those three until you say P | P or Q | **Q.** The picker withholds them; the setter refuses by name (AC-56). Date of birth, personal email and permanent address are tickable now: they are already readable by roles that read Employee, so the tick only moves an exposure to a new screen | The three fields in release 1. **Your D7 is fully honoured the day you answer P** (AC-57) |
| **DEC-3** | **Q6: who may open a copied document.** A: `HR Manager`, `System Manager` (reuses `_require_hr`, `hr_api.py:3640-3645`). B: A plus `HR User`. | A or B | **A.** The sheet's drawn words "HR Manager or HR User" become "HR Manager or System Manager" (W8). Choosing B changes one constant | the sheet's words; DTC's HR Users' day-to-day |
| **DEC-4** | **Where the record lives, and the wording-version integer (R3).** Home 1: extend `Version.data` (`07` OPS-9). Home 2: a tenth `source` option and a text field on `Alvoraa Photo Access Log` (`01c` PRIV-3). Keep `warning_version`? | 1 or 2; keep or drop | **Home 1; keep `warning_version`.** One place, no schema change, one string | Part B |
| **DEC-5** | **D13's channel and rhythm.** D13: "reminded every day". 01c recommends a portal item daily and an email **weekly**, because a daily email for years about one identity document is a mailbox we cannot recall | daily digest email / weekly email | **The chase ships OFF (AC-109). When you switch it on it follows D13: one digest email a day**, plus the derived portal item | turning the chase on |
| **DEC-6** | **Should the chase ever stop?** D13 left it open. `07` OPS-37: a daily mail for ever on a document nobody will send trains people to ignore, and it can hurt delivery of sign-in mail from the same sender. A cap needs one more field (`chase_started_on`) and an HR "still missing" view | no cap / cap (e.g. 30 days daily, then weekly) | **No cap (D13 as written), not built.** The count-only first run and the off switch are the brake. **My recommendation: a cap**, in the first slice after the first month of real numbers | nothing now |
| **DEC-7** | **One digest per person per day, or one mail per document** (D13's wording) | digest / per document | **Digest** (a quarter to a third of the volume: `07` OPS-32) | |
| **DEC-8** | **HR can remove an unneeded or wrongly linked document** (PRIV-12, SEC-6 recovery). Without it "ask HR to remove it" sends Priya to someone who cannot act | build the small endpoint / no tool | **Build it** (AC-114): it is a control, not a feature | US-18 |
| **DEC-9** | **The leaver line.** A leaver cannot sign in (`hr_api.py:305-313`), so "Due to be deleted on ..." can never reach the person it is about | drop / let leavers sign in | **Drop** (AC-116) | |
| **DEC-10** | **Is System Manager exempt from the `zip_files` block?** | exempt / not | **Exempt** | AC-33 |
| **DEC-11** | **Part C.** I recommend dropping the **delete branch, its switch and the Employee hold** until a slice dated before 1 January 2031 (section 0). Keep them? | drop / keep | **As you decided: kept**, built with delete **off** and unable to be turned on with no count logged (AC-81..84 marked `[IF KEPT]`). Nothing deletes in this release either way | US-13 size |
| **DEC-12** | **D11 was read from "the rest is good" and flagged back to you:** document images are chosen on the Positions card only; managers get none. Is that right? | as drawn / managers too | **As drawn.** If managers get images, a manager panel line and a reader that does not exist yet are new work | AC-28, AC-45 |
| **DEC-13** | **The three backup facts** (how long, whether `BACKUP_BUCKET` is set, what rotates them: `07` OPS-23; recorded "not set" on 31 Oct 2026, **not re-checked**). The card says "Then deleted." | you find and write them | **The drawn words ship, but "Then deleted." does not reach `main` until the three numbers are written** (AC-85) | the privacy words |
| **DEC-14** | **"Salary" is `ctc`, annual Cost to Company, and the example "₹ 28,000 a month" is monthly** (W9) | "Salary" / "Cost to company (CTC)" | **The drawn word** (parity). **Recommendation: change the label and the example** | the label |
| **DEC-15** | **The words I wrote that the prototype does not contain** (W1 to W15, section 10.8) | approve / change each | **Mine as written**; no screen ships without your yes on its words | the screens that carry them |
| **DEC-16** | **Fields beyond the drawn six** (`bank_name`, `ifsc_code`, `iban`, `micr_code`, `esi_number`, `provident_fund_account`) | add / not | **Only the drawn six** | |
| **DEC-17** | **R1: may an HR Manager or HR User read the card?** The brief says HR User sees it read-only; `get_people_settings` is System Manager only | read / not | **System Manager only (unchanged).** HR gets the existing refusal. Meera then cannot answer "why can't Arjun see X?" herself | |
| **DEC-18** | **The chase on its own cron line, 09:00** (`07` OPS-36) | own line / inside the 03:00 job | **Own line** | |
| **DEC-19** | **Per-employee cap of 10 files** (`07` OPS-15) | keep / drop | **Dropped** (section 0): HR's `Received` lock already bounds it | |
| **DEC-20** | **`document_number` cleared with the file at purge** `[IF KEPT]` | cleared / kept | **Kept** (deletion is irreversible) | |
| **DEC-21** | **The "expiring soon" email to the **employee** is dropped** (she cannot act yet: D12/D13 sentence) | drop / keep | **Dropped;** HR still gets it, scoped (AC-103) | |
| **DEC-22** | **Files HR already attached in Desk stay readable by anyone who can read the Employee.** About 995 at DTC (the lead's figure). The card's "Who can open them: HR" would be false for those | (a) accept and release-note; (b) re-home them in a later, counted, reversible slice; (c) reword | **(c) + (a):** "Each opening through this portal is recorded." (W7), the release note, and a count taken on a copy before release (AC-24, AC-85). **No re-homing in this slice** | the truth of the card |
| **DEC-23** | **Upload limits:** 5 MB; JPEG, PNG, PDF; 10 an hour and 30 a day | adopt / change | **Adopt `07`'s numbers** | |

### ⚠ COMPLIANCE (not product decisions; counsel or the compliance owner): C1 to C9 in section 18 §6.

---

## 20 · Traceability

**Reading this table honestly:** *no test for this slice exists yet.* "AC" means an acceptance criterion specifies it; the test engineer writes the test. The only tests that exist today and bear on this slice are in section 21. A row marked **gap** has no AC, **not adopted** names the decision, **release check** is a human procedure, not an automated test.

### 20.1 Decisions D1 to D13

| Decision | What it needs | AC | Status |
|---|---|---|---|
| D1 hold on three invites | read-back before lifting | AC-38..42 | release check |
| D2 managers get nothing by default | nothing ticked at ship | AC-58 | covered |
| D3'/D4' (System Manager chooses; both doors) | superseded for "one setting" by D9 | AC-43, AC-44 | covered |
| D5 controller chooses | the record exists and is true | AC-52, AC-53, AC-60 | covered |
| D6 Aadhaar as sent, "not masked" | words on every screen; no masker; counsel letter before lifting holds | AC-11, AC-17, AC-39 | covered; C1 open |
| D7 every field tickable | see DEC-2: three fields withheld by default | AC-45, AC-56, AC-57 | covered, **default narrower than D7** |
| D8 a record that it was shown is enough | no typed count, no second approver | AC-47, AC-52, AC-53 | covered |
| D9 two settings | | AC-43..AC-60, AC-61..64 | covered |
| D10 employee may upload | | AC-87..97 | covered |
| D11 images on Positions only | | AC-28, AC-45 | covered; DEC-12 |
| D12 replace only at Pending/Rejected/Expired; never delete | one rule | AC-23, AC-86..88, AC-97, AC-98 | covered |
| D13 chased in the same three | one rule | AC-86, AC-105..112 | covered |

### 20.2 The brief (`01-product-brief.md`)

| Brief line | Story | AC | Status |
|---|---|---|---|
| Part A.1 "A safe home" (Arjun refused on portal, Desk, link; real HTTP; fresh site) | US-3 | AC-18, 19, 22 | covered |
| Part A.2 "The copy keeps its bytes" (`content=`; never raw DB; delete the invite then open the copy) | US-1 | AC-1, 3, 4 | covered |
| Part A.3 "The hire screen tells the truth" (named person + files; per-file outcome; replaces wrong count 098 m-2 and m-1) | US-2 | AC-10, 13, 14, 15 | covered |
| Part A.4 "The joiner's own notice must stay true" (`joining.html:279`) | US-5 | AC-32 | covered |
| Part A.5 "Bulk download and export blocked; list the routes" | US-6 | AC-30, 33..37 | covered |
| Part A.6 "Do not frighten HR" (OPS-7) | US-1 | AC-121 | covered |
| Part A proof step: DTC five copied last, one at a time | US-7 | AC-38..42 | release check |
| Part B.1 "One setting, two doors" | superseded by D9 | AC-43..45 | covered |
| Part B.2 "What is removed" (allow-list widens; two sentences go false) | US-11 | AC-55, 68 | covered |
| Part B.3 the warning in words | US-8/9 | AC-46..49 (**typed number dropped by D8**) | covered |
| Part B.4 the record in the same transaction; a tick with no record does not take effect | US-8 | AC-52, 53 | covered |
| Part B.5 prove DTC's locks on a copy first | US-10 | AC-64 (+ AC-124 on v16.35.0) | covered; **on a copy of DTC data: needs the product owner's go: not done** |
| Part B.6 / Ask 2 (hold DOB, salary, bank back) | | | **not adopted: overridden by D7**; DEC-2 stages it |
| Part C.1 one setting, 5 to 8, no for-ever | US-13 | AC-76 | covered |
| Part C.2 one step in the existing job | | AC-77 | covered |
| Part C.3 first run counts only | | AC-77, 82 | covered |
| Part C.4 never touch an Employee with no `relieving_date` | | AC-78 | covered |
| Part C.5 a hold on Employee | | AC-81 `[IF KEPT]` | covered if kept |
| Part C.6 delete with `delete_permanently=True` | | AC-82 `[IF KEPT]` | covered if kept |
| Out of scope (HR request inbox; payroll PAN/UAN; "who opened my documents"; due-for-deletion list; Hindi; masker; second approver; CXO tile; admin page) | | | **not adopted** (brief gate) |
| §11 success: 0 logins that should not open; 100% of ticks recorded; 0 hold left; first 10 hires 0 failed; 4 of 5 testers | | AC-18, 52/53, 38, 122, 123 | covered / release check |
| §10 WOW "3 documents are now on Priya Nair's record ..." | US-2 | **the prototype's result words win** (AC-13) | covered, words differ from brief |
| Kill criteria | | AC-3 (bytes lost), AC-39 (counsel), AC-123 (testers), AC-64 (lock) | covered |

### 20.3 Prototype screens (`prototype-v2.html`)

| Screen / element | Story | AC | Status |
|---|---|---|---|
| S1 confirm dialog | US-2 | AC-10, 11, 12, 16 | covered |
| S1 result (3 outcomes, footers) | US-2 | AC-13, 14, 15 | covered |
| S2 Managers card + dialog + panel + standing line | US-8 | AC-45..49, 59 | covered |
| S3 Positions card + dialog + panel + standing line | US-9 | AC-45..49, 59 | covered |
| S2/S3 HR Manager refusal | US-8 | AC-44 | covered |
| S4 "Your documents" card, sheet, empty state | US-12 | AC-69..75 | covered |
| S4 Q5 switch (Replace shown / not) | | **answered by D12**: Replace is shown only when `employee_can_act` | AC-97 |
| **Not drawn:** chase item, HR earlier-copy line, HR removal, team-card footer, failed-load, joiner page | | AC-106, 31, 114, 66, 72, 32 | **gap in the design**, words in W1 to W12 await your yes |

### 20.4 `01b` §11 items and §12.6

| 01b | AC | | 01b | AC |
|---|---|---|---|---|
| §11.1 hire warning lists files | AC-10, 11 | | §11.8 two false sentences | AC-68 |
| §11.2 Positions sentence read live | AC-12 | | §11.9 / §12.6-9 employee card | AC-69..71 |
| §11.3 result rows, counts, footer | AC-13, 14 | | §11.10 no "masked"/"hidden" words | AC-17, 75 |
| §11.4 / §12.6-4 panels | AC-47..49 | | §11.11 HR Manager no button | AC-44 |
| §11.5 Enter does not save; Go back | AC-47 | | §12.6-12 a tick in one never changes the other | AC-43, 63 |
| §11.6 / §12.6-6 record | AC-52 | | §12.6-13 scope labels | AC-45 |
| §11.7 / §12.6-7 standing line + grown | AC-59 | | | |

### 20.5 `01c`: every `SEC` and `PRIV`

| ID | AC | Status |
|---|---|---|
| SEC-1 one door | AC-18..24 | covered |
| SEC-2 reader honours levels | AC-64 | covered under DEC-2 default; **P changes it** |
| SEC-3 fail closed on level 1 | AC-56 | covered; `⚠ DECISION` DEC-2 |
| SEC-4 two keys, two records, no tick without record | AC-43, 44, 52 | covered |
| SEC-5 intersect again; two false sentences | AC-55, 61, 62, 68 | covered |
| SEC-6 confirm names person and documents; recovery | AC-10, 16, 114 | covered; DEC-8 |
| SEC-7 one role set | AC-25..28 | covered; DEC-3 |
| SEC-8 no payroll claim | AC-36 | covered |
| SEC-9 export routes | AC-22, 30, 33..35, 37 | covered |
| SEC-10 log every portal read; closed routes | AC-29, 30, 65 | covered |
| SEC-11 D12 on the server | AC-86..88 | covered |
| SEC-12 only to one's own record | AC-93, 95 | covered |
| SEC-13 no new surface | AC-117 | covered |
| SEC-14 five checks in order | AC-28 | covered |
| PRIV-1 class, purpose, retention before shipping | AC-118 | covered |
| PRIV-2 Aadhaar unmasked, said plainly | AC-11, 17, 39 | covered; C1 |
| PRIV-3 the record | AC-52, 53, 60 | covered; DEC-4 |
| PRIV-4 each panel its own audience and number; the sentence about what it does not change | AC-48..50 | covered. **The sentence "It does not change who can open it in Desk or from a file link" is true for fields and, after SEC-1, no longer for documents: the panel's "This is not a lock" paragraph is about fields and the sheet's about documents** |
| PRIV-5 5 years, counts only | AC-76..80 | covered |
| PRIV-6 hold on Employee | AC-81 | covered `[IF KEPT]` |
| PRIV-7 joiner notice | AC-32 | covered; C6 |
| PRIV-8 filed document added alongside | AC-98..100 | covered; **DEC-1** |
| PRIV-9 unlock recorded | AC-100, 101 | covered |
| PRIV-10 the chase is a nudge | AC-104, 107, 108 | covered; DEC-5 |
| PRIV-11 no second copy, cache, export, AI | AC-119, 120 | covered |
| PRIV-12 what we say to a deletion request, and HR can act | AC-71, 114 | covered; DEC-8. AC-114 corrected 8 Dec 2026; proof `test_slice100_priv12_...` (`test_slice_100_proof.py:191`) |
| PRIV-13 no promise to a leaver | AC-116 | covered; DEC-9 |

### 20.6 `07`: every `OPS` (OPS-1 to OPS-37)

| OPS | AC | | OPS | AC |
|---|---|---|---|---|
| 1 copy by `content=` | AC-1, 3, 4 | | 20 fail closed on the period | AC-79 |
| 2 job counts first | AC-77, 82 | | 21 last pass, own try/except, batch 100 | AC-77, 82 |
| 3 / 18 hold on Employee | AC-81 `[IF KEPT]` | | 22 what the job never touches | AC-82, 84 |
| 4 / 23 backup facts | AC-85, DEC-13 | | 23 (above) | AC-85 |
| 5 audit row in the same transaction | AC-52 | | 24 restore re-erase | AC-85 |
| 6 never purge audit/Version | AC-84 | | 25 block `zip_files` | AC-33 |
| 7 "hired but kept" count; release note | AC-85, 121 | | 26 DTC export rows | AC-37 |
| 8 re-read on v16.35.0 | AC-124 | | 27 say what "blocked" means | AC-36 |
| 9 two keys, one record format, recount | AC-43, 51, 52 | | 28 lift one at a time | AC-38, 41 |
| 10 do not purge `Version`; check Log Settings | AC-84, 124 | | 29 Aadhaar holds stay | AC-39 |
| 11 "has grown" from the stored count | AC-59 | | 30 hold review date | AC-40 |
| 12 own endpoint, status first | AC-87..89 | | 31 chase filter | AC-105 |
| 13 5 MB; types by first bytes | AC-90, 91 | | 32 digest | AC-107 (DEC-7) |
| 14 rate limit | AC-92 | | 33 count first, switch | AC-109 |
| 15 where the file lands; cap | AC-93; **cap not adopted (DEC-19)** | | 34 stamp, per-employee commit | AC-110 |
| 16 no scanner | **FYI, no requirement** | | 35 derived task, no cache, no bell row | AC-106 |
| 17 disk growth | NFR table, section 13 | | 36 one log line; own cron | AC-101, 111 |
| 19 delete behind a second switch | AC-82 `[IF KEPT]` | | 37 cap decision | **DEC-6, no AC (default: no cap)** |

### 20.7 Persona scenarios (the brief's 18, then the ones I added)

**Cross-functional impact**

| # | Scenario | Story | AC | Status |
|---|---|---|---|---|
| CF1 | Meera links Priya's invite to the wrong Employee | US-2, US-18 | AC-10, 16, 114 | covered |
| CF2 | Arjun moves to another store | US-10 | AC-67 | covered |
| CF3 | Payroll sees everything, not PAN/UAN only | US-6 | AC-36 | covered as a **banned claim**; the gap is **not adopted**: A3 / C5 |
| CF4 | `relieving_date` blank, or cleared on rehire | US-13 | AC-78, 79 | covered |
| CF5 | A leaver in a dispute, job deletes on schedule | US-13 | AC-81 `[IF KEPT]` | covered if kept; in this release nothing deletes |
| CF6 | IT exports attachments through the File list | US-6 | AC-22, 33, 34, 37 | covered |
| CF7 | A backup is restored | US-13 | AC-85 | **Out** per the brief; a release note and a runbook line |

**Persona usage bias**

| # | Scenario | AC | Status |
|---|---|---|---|
| UB1 | Meera, one-person HR, clicks through the confirm | AC-16 (no new dialog), AC-10 (the lines are inside the existing one) | covered |
| UB2 | Neha ticks "date of birth" without knowing why it matters | AC-47, 49, 123 | covered; Ask 2 overridden by D7 |
| UB3 | Arjun never opens Desk but holds Employee read; a file link is his only door | AC-18, 21 | covered. "Where a link could leak from" (brief: not checked) is answered for the browser by AC-21; **email and logs: not checked** |
| UB4 | Priya, phone, Hindi-first, finds Aadhaar in English | AC-69 (plain lines), AC-73 | covered in English; **Hindi out by decision (ALV-462)** |
| UB5 | Agency worker never uses the joining form | | **gap by decision pending: Q9 / OQ-9**; out of this flow |
| UB6 | CXO looks once a month | | **Out** (brief) |

**Persona psychology**

| # | Scenario | AC | Status |
|---|---|---|---|
| PS1 | Neha and Meera learn to click through the warning | AC-47 (varies with what is ticked; Enter does not save), AC-52, 53, 60, 123 | covered; the record proves **shown**, never **understood** |
| PS2 | Neha: "this tick is yours to answer for" | AC-60 | covered (neutral wording) |
| PS3 | Priya learns managers *may* see PAN | AC-69, 71 | covered |
| PS4 | Arjun: "Ask HR" feels like distrust | AC-66 (same line for every manager) | covered; words undrawn (W11) |
| PS5 | Neha ticks at DTC, nothing appears | AC-56 (refuse with the reason) | covered |

**Added by me**

| # | Scenario | Persona kind | AC | Status |
|---|---|---|---|---|
| AD1 | A filed document turns `Expired` years later with nobody deciding it | cross-functional | AC-98, 100, 101 | covered |
| AD2 | An expired passport is replaced and snaps back to `Expired` that night, chasing for ever | cross-functional | AC-96 | covered |
| AD3 | Priya deletes her own upload with a REST call | usage bias | AC-23 | covered |
| AD4 | HR Manager of company A is mailed about company B | cross-functional | AC-104, 108 | covered |
| AD5 | Staff with no login, or types HR collects, are chased | cross-functional | AC-105 | covered |
| AD6 | The first night chases everyone with any `Pending` row | cross-functional | AC-109, 113 | covered |
| AD7 | Two tabs; HR marks `Received` while Priya uploads | usage bias | AC-88 | covered |
| AD8 | The digest carries HR's rejection note | psychology | AC-107 (no remarks) | covered |
| AD9 | A manager whose login is disabled, or who has left, is counted | cross-functional | AC-50 | covered |
| AD10 | Lifting a hold on an old invite deletes that night | cross-functional | AC-38, 41 | release check |
| AD11 | "Salary" label shows annual CTC | psychology | DEC-14 | **decision**; default drawn word |
| AD12 | A leaver is promised a screen they cannot open | psychology | AC-116 | covered |
| AD13 | The rejected `remarks` are shown to the employee today | usage bias | AC-107 keeps them out of mail; the card still shows them (existing, her own data) | covered |
| AD14 | Priya asks for deletion of an extra paper | psychology | AC-71, 114 | covered |
| AD15 | A hired invite's HR bell says "documents deleted" and alarms Meera | psychology | AC-121 | covered |
| AD16 | A tenant spells "Aadhaar" its own way, so a name match shows no "Not masked" line | cross-functional | AC-11 (category `Identity` also triggers) | covered |

---

## 21 · Tests that exist today, and what I could not check

- **Named in source, not read by me:** `test_employee_documents_078` (bans "hidden", "protected", "secure" about unticked types; named at `employee_documents_read.py:39-41`); `test_alv215_apply_never_lowers_a_field_and_drops_other_level_1_rows` (named in a comment, `employee_field_rights.py`); `test_joiner_098_pins.py:86` (from the 098 review, not opened). **Their assertions are unverified by me.**
- **Everything else in section 11 has no test yet.** A "covered" row means an AC specifies it.
- **Not run:** nothing. I ran no test and no request.
- **Frappe facts are from v16.33.1.** The pinned v16.35.0 was not read (AC-124).

---

## 22 · Definition of Ready: **it does not pass cleanly. Two boxes fail.**

`definition-of-ready-done.md` says more than two failing boxes sends the slice back. Exactly two fail, so the slice may start on the parts marked below, and **must not build the undrawn screens** until a designer round and your words are done.

| Box | Result |
|---|---|
| One named user, one complete outcome | pass |
| Job in the user's words; competitive analysis; Kano; persona enhancements; WOW; out of scope; **brief approved** | pass (brief approved 7 Dec) |
| **A clickable prototype exists and the user reviewed it** | pass for S1 to S4 |
| **Every state is designed** (empty, loading, error, no permission, first-time) | **FAIL.** The approved prototype has no screen for D12's HR side, D13's chase item and email, HR's earlier-copy line and removal, the team-card footer, the failed-load state, the joining-page sentence. Their words are mine (section 10.8) |
| User feedback logged in `ux-learnings.md` | **not checked** by me |
| `01c` written, numbered | pass |
| `07` §1 to §3 written, numbered | pass |
| Gap analysis against what Frappe HR actually ships | pass (section 3) |
| Epic and stories: named personas, INVEST, sized, linked, "must not" stories | pass |
| Every story has a G/W/T AC with an oracle | pass |
| **Traceability complete** | pass, with listed gaps (UB5; the undrawn screens; DEC-6 has no AC) |
| Permission matrix including negatives | pass |
| Edge cases | pass |
| NFR numbers pulled from the budget | pass; the hire-time copy number is a **proposal** |
| Migration/backfill stated | pass ("nothing", written) |
| Compliance sub-analysis present | pass |
| **Every ⚠ COMPLIANCE question names a human who must decide** | **FAIL (partly).** C3's human is "the named compliance owner", who does not exist (`TODO`). It names a role, not a person |
| Nothing requires a prohibited capability | pass |
| New Frappe app checklist | n/a: no app is installed (SEC-13) |
| Open questions have owners; none blocks the first day | pass: every blocking question has a default |

**What can start now:** Part A (copy, door, HR reader, notice), the server side of D12 and D13, the expiry job's record, the retention **count**. **What waits:** the undrawn screens (words W1 to W15); Part B's shipping (C2, C3, C4 and AC-123); lifting any hold (C1).

---

## Open questions (owner, and the decision each blocks)

| # | Question | Owner | Blocks |
|---|---|---|---|
| OQ-1 | **Are any of the three held DTC invites already "Made an employee"?** (Not checked.) If so `link_the_employee` cannot copy them | Product owner (read-only look at DTC) | AC-42: product button or one-off script |
| OQ-2 | How many DTC logins hold read on `Employee`? (Open since 4 Nov.) The safe home makes it not matter for copies; it sizes the legacy exposure | Product owner's go | DEC-22 |
| OQ-3 | Does DTC fill `relieving_date` for leavers? | DTC HR | whether the Part C count is ever above 0 |
| OQ-4 | Is the server's time zone sensible for a 09:00 chase? (Not checked.) | Engineer | AC-111 |
| OQ-5 | Does anything in Frappe or our apps sweep unattached private files? (Not checked.) | Engineer, before build | the safe home |
| OQ-6 | DTC's real document-type spellings (is it "Adhaar card"?) and the longest checklist | Engineer, on a copy | AC-11 |
| OQ-7 | How many legacy attached files exist per tenant? | Engineer, on a copy | DEC-22 |
| OQ-8 | The My-profile route hash for the new inbox part (`panel-my-profile`, `home.html:179`) | Engineer | AC-106 |
| OQ-9 | **Q9** Are agency workers covered by this flow? | Product owner | inclusiveness; default out |
| OQ-10 | Who unticks each hold and who signs the read-back? | Product owner | AC-38 |
| OQ-11 | Is the published artifact identical to the local prototype file? | Designer | every screen AC |

## Assumptions

- `[ASSUMPTION]` Frappe keeps a preset `owner` on `File` insert; otherwise it is set after insert (7.3).
- `[ASSUMPTION]` An unattached private `File` is refused to non-owners by `has_permission`. Read, not run; AC-18 is the proof.
- `[ASSUMPTION]` "HR added your joining documents" is derived from `received_by` not being the employee's own login (AC-69).
- `[ASSUMPTION]` About 585 logins at DTC and 226 documents / 9 people in the first chase: from the lead and a memory note, not re-queried.
- `[ASSUMPTION]` Two joiner files of one type can occur (AC-9).
- `[ASSUMPTION]` 7 ÷ 2 style rounding (halves up) is acceptable in "about N each".
- `[ASSUMPTION]` The proposed key, field and endpoint names are mine; the engineer may rename them but not duplicate them.
- `[ASSUMPTION]` Computing the widest scope among about 7 readers is cheap (7.5).
- `[ASSUMPTION]` The hire-time copy of up to 6 files runs in about 5 s (not measured).

## Subtract pass

I read the spec once more asking only what I could delete. **Removed:** a "superseded" status; a `chase_started_on` field and an HR "still missing" view (DEC-6); a stored task, a `ToDo` and a bell row for the chase; a per-employee file cap; a new audit table; a second copy of the status list; a `Notification Log` for the access-log reason text; the employee's pre-expiry email; a button for HR to retry a failed copy (HR adds it by hand, as the prototype says); a "leaver deletion date" line; a thumbnail; a cache for any count. **Recommended to the product owner for removal:** the delete branch, its switch and the Employee hold (section 0, DEC-11). **Kept after challenge:** `earlier_copies` (without it "HR sees both" has no source); `last_chased_on` (without it a re-run double-sends); the private-read log row (the panel promises "each time someone opens one, it is recorded"; without the row the promise is false); HR removal (without it "ask HR to remove it" is hollow). **Rung climbed:** configuration was rejected for the copy and the chase because nothing in Frappe copies a file between records or emails by child-row status; customisation and new code were used; **no new DocType or app**.

## Handoff note

To the engineer and the test engineer. **Build order:** the door (AC-18, 19) first, on a fresh site with a real file; if it fails, stop and ask before any new DocType. Then the copy (AC-1..9) and the three server rules (AC-86..88, AC-23). **I disagree with three things in the artifacts above me and have said so in the text:** (1) `01c` PRIV-8's fail-closed default breaks D12's own Rejected example, so I restated it as DEC-1 B; (2) `07` OPS-7 says the invite's typed details go "the night after" the copy, but the copy leaves the invite's files in place, so they go after the invite's own 45-day clock (release note, AC-85); (3) `07` OPS-15's cap of 10 files is redundant given HR's `Received` lock (DEC-19). **Three things the earlier documents did not say:** the employee can delete her own file today (AC-23); an expired document replaced by the employee snaps back at 03:00 (AC-96); `verified_by` is wiped on the next Employee save after expiry (AC-100). **SEC-2 and D7 pull against each other**: making the readers honour permission levels hides the very fields D7 wants shown. DEC-2's default (withhold three fields) resolves it safely and the answer "P" restores D7 in full with one more paragraph. **Do not add a field, a status, a table, a cache or an endpoint that is not in section 7.** **Do not write a word of screen text that is not in section 10 without asking**; the words I wrote that the prototype does not contain are W1 to W15 and each needs the product owner's yes. Every test must be shown red once (BREAK-IT). I created no YouTrack issues.
