---
slice: 103-attendance-fix-proof-setting
ticket: ALV-635 (SEC-9 also tracked as ALV-636)
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-09
tier: 1 (personal data collected; a rule that decides who may approve a pay-moving day; Part B adds a bulk decision path)
inputs: 01-product-brief.md (approved), 01b-ux-design.md + prototype-v1/index.html (agreed 9 Dec 2026), 01c-security-privacy-requirements.md (SEC-1..9, PRIV-1..4), 07-devops-inputs.md section 3 (OPS-15..26)
read_from: worktree /Users/mac/hr-app/.claude/worktrees/103-proof-setting, branch slice/103-proof-setting. Code read only. Nothing run, no bench, no site, no data. Every file:line below was read in this worktree today.
status: draft for Surbhi's review
---

# 103 · Proof on attendance fixes and held-day fixes: functional spec

## Bad news first

1. **Nothing in this spec has been run.** Every behaviour of Frappe (insert order, column default on migrate) is read from code or inferred, and is labelled. The migration rows (AC-5 to AC-9) must be proven on a copy of a real tenant before anyone calls them true.
2. **The release is the switch-on.** Both switches default ON (Surbhi, 9 Dec 2026). On the day this reaches a tenant, every company there asks for proof from every employee who raises a fix for themselves. DTC (about 495 staff) included. The six-month clean-up is **off** (`expense_evidence.py:206, 906`), so these files have no deletion clock from day one. Retention is Open question OQ-1 and blocks the push to `main`, not the build.
3. **A new company may be impossible to create for anyone but a System Manager.** `guard_company_settings` treats "no value before" and "1 now" as a change (`held_day.py:119`, `_norm` at 133). The two new switches default to 1, so this guard would see a change on every new company. Spec fixes it (AC-9).
4. **The brief said there is no portal screen for the hold switch. There is one.** `held_day.held_settings` / `save_settings` (`held_day.py:~152-180`) feed an "org-held-card" on the Org Settings page (`portal.js:28265-28275`). The agreed design puts the two proof switches in Desk only, and I build it as drawn. A portal toggle would be a small extra (OQ-6). Its Save does `doc.save()` on the Company, so it must still work after this slice (AC-4 uses it as the test).
5. **Marking a row verified would break a held-day approval if it touched `modified`.** The held-day card's `seen` token is a hash of the request's `modified` time (`punch_fix.py:426-433`). The verify write must not change `modified` (AC-48, AC-51), or the page's own token goes stale.
6. **The bulk button can approve, in one press, a row HR never opened.** Because of the decision below (a manager's Verified counts), HR may bulk-approve an ordinary fix that only a manager looked at. Surbhi agreed this design. It is recorded as a residual risk, not a defect.

## Decisions applied (not reopened)

| # | Decision | Source |
|---|---|---|
| D-1 | Both Company switches default ON | Surbhi, 9 Dec 2026 (brief section 4; 01b "Change after the design run") |
| D-2 | Prototype v1 built as drawn. A row verified by anyone who may decide it is eligible for bulk approve, provided the HR approver can decide it **today**. This answers 01c Q3. | Surbhi, design agreement 9 Dec 2026 |
| D-3 | 01c Q2 (ship OFF) not adopted: default ON stands | Surbhi, 9 Dec 2026 |
| D-4 | A Desk-made request that needs proof and has none: Approve is hidden, the sentence is shown, the server refuses with the same sentence (01b DECISION 1, taken as recommended) | Surbhi, 9 Dec 2026 |
| D-5 | "Do not attach medical papers here" is added to the optional wording too (01b DECISION 2) | Surbhi, 9 Dec 2026 |
| D-6 | Proof is required only on a request the employee raised for themselves. Manager and HR on-behalf requests (paths 4 to 8 of the brief) are exempt | Brief open question 4, taken as recommended 9 Dec 2026 |
| D-7 | Part A ships first. Part B after Part A | Brief open question 8 |
| D-8 | Hindi: English only until ALV-462 is decided | Brief open question 11 |
| D-9 | SEC-9 (company scope when opening a day-fix file) is in this slice | Coordinator instruction, 9 Dec 2026 |

## Cross-module reach

| App | Touched how |
|---|---|
| `alvoraa_portal` | All the code: `held_day.py` (Company fields, guard), `attendance_correction.py` (`raise_correction`, `decide`, row shape), `punch_fix.py` (`send`, `day_sheet`), `expense_evidence.py` (`open_evidence`, `log_view`), `hooks.py` (Attendance Request hooks), `portal.js` (two forms, Approvals row and group) |
| `hrms` | **No edit.** Attendance Request is a stock submittable doctype (`attendance_request.json`: `is_submittable` 1, `track_changes` 1 at line 210; no attachment, proof or file field among its 16 fields). New fields are Custom Fields |
| `erpnext` | Company gets two Custom Fields. Not edited |
| `frappe` | File, Custom Field, hooks. Not edited |
| `alvoraa_goals`, `alvox_compensation` | **Not touched.** (`can_validate_evidence` belongs to goal evidence, unrelated) |

HRMS domains: attendance (the request and the corrected day), payroll (a held day's pay is released on approval; Held is not a pay cut), org structure (manager versus HR, company scope). Not touched: leave, appraisals, goals, learning, compensation.

Personas: **Employee** (raises, attaches), **Line manager** (decides ordinary fixes for direct reports, may verify), **HR Manager / HR User** (decides all in scope; only they decide a held day), **System Manager**, **CXO** (no change; `[UNVERIFIED]` which role CXO holds on a tenant, so I treat CXO as the HR-in-scope rule applies, no extra right), **frontline employee on a phone** (the escape route is the manager raising it).

## Question the ask

The brief traces the need to Surbhi's own words: held-day fixes are approved on an employee's word. The brief itself says demand is **one request, no customer quote** and asks "how many fixes per month does one approver clear at DTC?" Part B is therefore the part most likely to be unnecessary. It stays in the spec as its own cut (D-7) and can be dropped without touching Part A. I did not re-open it: Surbhi asked for it ("mark verified and then bulk approve").

---

## 1 · Gap analysis (first, as required)

Evidence column = the place I looked.

| # | Requirement | What exists today (read) | Verdict | Cost |
|---|---|---|---|---|
| G1 | A per-company switch to require proof | Three per-company switches already exist as Custom Fields on Company in the "Held Days" section, guarded by `guard_company_settings` (`held_day.py:25-50, 113-130`). No standard Frappe HR / ERPNext field does this (HR Settings and Company searched by the brief; Attendance Request has 16 fields, none about proof) | **Configure/Extend**: 2 Custom Fields + add to `COMPANY_SETTINGS` + a guard fix for new companies | S |
| G2 | Make the day-fix file mandatory | File is optional: `evInit("ac-file","dayfix",{required:false})` (`portal.js:6057`); `raise_correction(..., file_id=None)` (`attendance_correction.py:1252`) | **Extend**: switch-aware server check + form words | S |
| G3 | File on a held-day fix | Held-day panel sends `punch_fix.send(date, time, set_aside, note)`, no file (`punch_fix.py:769`; `pfxPayload` `portal.js:6725`) | **Extend**: add `file_id` to `send`, reuse `reserve`/`attach` and `evInit` | M |
| G4 | Rule must hold on every door (Desk, REST, import) | Pattern exists for bills: `require_bill_before_submit` on `before_submit` (`expense_evidence.py:576-630`). Attendance Request has `before_insert` = `leave_rules.prepare_half_day_correction` and a `before_submit` list (`hooks.py:259-300`) | **Extend**: copy the pattern; one stamp field plus two hooks | M |
| G5 | Approver reads the file | "Evidence attached · View" already on the row (`portal.js:~8143`, `has_evidence`); every view logged once per viewer per request per day (`expense_evidence.py:709-770`) | **Configure** (reuse) | none |
| G6 | "Verified" mark | **Nothing like it for attendance.** Bills have no Verified either. `can_validate_evidence` is for goals | **Build new** (3 Custom Fields + one endpoint). One sentence why: no existing field records "this approver looked at this file", and the audit trail of a bulk approve needs it | M |
| G7 | Bulk approve | None. `send_held` (`held_team.py:154`) and `send_bulk` bulk-**raise**; `decide()` takes one name (`attendance_correction.py:2161`) | **Build new** (one endpoint wrapping `decide()` per row, savepoint pattern from `held_team.py:202, 238`, cap 20 as `BULK_MAX_ROWS` at `held_team.py:34`) | M |
| G8 | A refused row must say why | Row `not_yet` sentence and `can_decide` exist (`not_yours_yet` `attendance_correction.py:1958`, `_with_decide_flag` 2046) | **Reuse** | none |
| G9 | Company scope when opening a day-fix file | `open_evidence` asks only `frappe.has_permission(parent, "read")` (`expense_evidence.py:~676`); `decide` additionally calls `_refuse_outside_scope` (`attendance_correction.py:370`) because HR logins hold no User Permissions | **Extend** (SEC-9): one call in `open_evidence` | S |
| G10 | Portal screen for the switches | Org Settings "Held days" card exists (`portal.js:28265`) | **Drop for now** (design says Desk). Raised as OQ-6 | none |
| G11 | Hindi hint, proof column in export, "send back to add proof", weekly sample of verified rows, proof for leave | Not asked / not adopted (01b section 11, brief out of scope) | **Drop** | none |

**Single source of truth.** The stamp `alvoraa_proof_required` on the request is the only record of "this request needed proof". The Company switch is read once, at insert. Nothing else stores it.

**Rung:** customisation (Custom Fields, hooks, two endpoints, JS in the existing file). No new DocType, page, app, queue or cache. Rejected below it: nothing in Frappe HR or ERPNext can make a file mandatory per company on a request document.

---

## 2 · Process flow

Plain-words flowchart: brief section 6 (it already shows every branch, and I have not changed it). Server-side rules in order, for the employee's own request:

1. Employee opens the day-fix form or the held-day panel. The server tells the page whether proof is required for this kind (ordinary or held) in this employee's company.
2. If required and no file: Send stops with the S2 words. Nothing is created.
3. If the call reaches the server anyway (API), `raise_correction` / `send` refuse with the same sentence. If it is made in Desk or REST (no endpoint), the document is created and **stamped** `alvoraa_proof_required` = 1 by the `before_insert` hook.
4. The request waits. A stamped request cannot be **approved** without a private file; it can always be **declined**.
5. Approver opens the file (View), may press Mark proof verified, then Approve (one at a time) or tick verified rows and press "Approve N verified".
6. Every row goes through `decide()` with the same rules as a single approval.

Unhappy paths: no camera (manager raises it, no proof asked); upload fails (retry message names the manager route); stale page (refused with a sentence); file replaced after verified (mark void); HR switches proof off while a request waits (stamped request still needs proof, or decline).

---

## 3 · Epic and user stories

**Epic E-103: HR can make proof mandatory on an employee's own attendance and held-day fixes, per company, and approvers can clear checked rows together.**

Story points: 1, 2, 3, 5, 8. No 8.

### Part A: the setting and the rule (ships first, stands alone)

| ID | Story | Pts | Screen | SEC / PRIV / OPS | ACs |
|---|---|---|---|---|---|
| US-1 | As an **HR Manager** I want two tick boxes on my Company form (proof on fix requests, proof on held-day fixes) so that my company chooses how strict to be | 2 | S1 | SEC-1 | AC-1 to AC-4 |
| US-2 | As an **HR Manager of an existing tenant** I want old companies to arrive with both boxes ticked, old requests left alone and a new company still creatable, so that release day does not freeze my queue or block onboarding | 3 | S1 | SEC-1, OPS-20, OPS-21 | AC-5 to AC-9 |
| US-3 | As an **Employee** I want the day-fix form to tell me what proof my company needs, what not to attach and who sees it, and to say plainly what to do if I cannot, so that I am never stuck | 3 | S2 | PRIV-1, OPS-10 | AC-10 to AC-14 |
| US-4 | As an **Employee** with a held day I want to attach proof in the held-day panel and have the Send button tell me why it stopped, so that a missing punch can be fixed with the same proof | 5 | S3 | SEC-4, PRIV-1, OPS-8, OPS-11, OPS-17 | AC-15 to AC-21 |
| US-5 | As an **HR Manager** I want the rule to be stamped on the request when the employee raises it and enforced on approval from every door, so that Desk, API or import cannot approve a proof-required day with no proof | 5 | none (server) | SEC-2, SEC-3, OPS-22 | AC-22 to AC-33 |
| US-6 | As an **Approver** (line manager or HR) I want the row to say whether proof is attached, optional or missing, and not to offer Approve where it would fail, so that I do not press a button that refuses | 3 | S4 (Part A states) | PRIV-2 | AC-34 to AC-37 |
| US-7 | As a **Manager or HR person raising a fix for someone** I want no proof asked of me or the employee, so that the frontline worker with no camera has a way out | 2 | S6 | brief D-6 | AC-38 to AC-41 |
| US-8 | As an **HR Manager** I must not be able to open another company's day-fix file by naming the request, so that one company's workers stay private from another's HR | 3 | none | SEC-9 | AC-42 to AC-43 |
| US-9 | As an **Employee** I want my proof file to stay private and out of logs and lists, so that what I attach is seen only by people who decide my day | 2 | none | PRIV-2, PRIV-4, OPS-12, OPS-18 | AC-44 to AC-47 |

### Part B: Verified and bulk approve (after Part A and the 099 Approvals page on `main`)

| ID | Story | Pts | Screen | SEC / PRIV / OPS | ACs |
|---|---|---|---|---|---|
| US-10 | As an **Approver** I want to open the proof, then mark it verified, so that I can show I looked and clear it later in a batch | 5 | S4 | SEC-5, SEC-7 | AC-48 to AC-53 |
| US-11 | As an **Approver** I want to tick verified rows and press "Approve N verified" (up to 20), and be told exactly which rows were left out and why, so that I clear checked work in one go and never wonder what happened | 5 | S5 | SEC-8, OPS-15, OPS-19, PRIV-2 | AC-54 to AC-65 |
| US-12 | As an **Employee** I must not see which HR person verified my proof, and nobody may write the Verified fields except the verify endpoint, so that the mark means what it says | 3 | none | SEC-6, PRIV-3 | AC-66 to AC-69 |

### Release proof (applies to the release of each part)

| ID | Story | Pts | SEC / PRIV / OPS | ACs |
|---|---|---|---|---|
| US-13 | As **Surbhi** I want the migration, rollback, timing and deploy checks done and written down, so that default ON does not surprise a tenant | 3 | OPS-16, OPS-23 to OPS-26 | AC-70 to AC-76 |

**Totals: 13 stories, 44 points** (Part A 28, Part B 13 and release proof 3). The largest are US-4, US-5, US-10 and US-11 at 5 points each; none is 8.

**INVEST check.** Independent: Part A needs nothing from B. US-6 and US-5 depend on US-1 and US-2 (fields exist), as stories always do; negotiable: wording only where marked; valuable: each traces to a brief line; small: none above 5; testable: every story has an AC with an oracle. US-9 is the thinnest (2 points, cross-cutting checks). I kept it because PRIV-2/PRIV-4 would otherwise have no home. US-12 is a "must not" story.

### YouTrack-ready table (do not create issues; Surbhi's call)

| Summary | Persona | Pts | Linked ACs | Requirements | Description (short) |
|---|---|---|---|---|---|
| 103-A1 Two proof switches on Company | HR Manager | 2 | 1-4 | SEC-1 | Two Check fields, default 1, in Held Days, guarded |
| 103-A2 Migration and new-company safe | HR Manager | 3 | 5-9 | SEC-1, OPS-20, OPS-21 | Old companies = 1, stamp 0 on old requests, new company saves |
| 103-A3 Day-fix form: proof required | Employee | 3 | 10-14 | PRIV-1, OPS-10 | Required block, refusal text, optional wording |
| 103-A4 Held-day panel: file + proof | Employee | 5 | 15-21 | SEC-4, PRIV-1, OPS-8/11/17 | New file block, `send(file_id)` |
| 103-A5 Stamp and approve guard on the document | HR Manager | 5 | 22-33 | SEC-2, SEC-3, OPS-22 | before_insert stamp; before_submit refusal |
| 103-A6 Approver row shows proof state | Approver | 3 | 34-37 | PRIV-2 | Row line; Decline-only when needs proof |
| 103-A7 On-behalf requests exempt | Manager / HR | 2 | 38-41 | D-6 | No proof block on manager forms |
| 103-A8 Company scope on opening a file | HR Manager | 3 | 42-43 | SEC-9 (ALV-636) | `_refuse_outside_scope` in `open_evidence` |
| 103-A9 File stays private | Employee | 2 | 44-47 | PRIV-2, PRIV-4, OPS-12/18 | No URL or name in logs or lists |
| 103-B1 Mark proof verified | Approver | 5 | 48-53 | SEC-5, SEC-7 | Verify endpoint, view log check, void on change |
| 103-B2 Approve N verified | Approver | 5 | 54-65 | SEC-8, OPS-15/19 | Bulk endpoint, cap 20, per-row sentences |
| 103-B3 Verified fields protected | Employee | 3 | 66-69 | SEC-6, PRIV-3 | Writes only by the endpoint |
| 103-R1 Release proof | Surbhi | 3 | 70-76 | OPS-16, 23-26 | Migration, rollback, timing, deploy checks |

---

## 4 · Data model

Rule for every new field: why no existing field can carry it.

### Company (ERPNext) · two Custom Fields, created in `held_day.FIELDS[COMPANY]` (`held_day.py:32-47`) after `alvoraa_limit_exempt_roles`

| Fieldname (proposed; grep of the worktree found no clash) | Label | Type | Default | Why not an existing field |
|---|---|---|---|---|
| `alvoraa_require_proof_fix` | Require Proof On Attendance Fix Requests | Check | 1 | No Frappe HR / ERPNext field makes a file mandatory on a request |
| `alvoraa_require_proof_held` | Require Proof On Held-Day Fixes | Check | 1 | The brief wants held and ordinary independently (Surbhi's 3 Nov word) |

Descriptions (exact, from S1): 
- Fix: "When ticked, an employee must attach proof (a photo or PDF) to a fix they raise for themselves. A fix a manager or HR raises for someone does not need proof. Requests already sent are not affected."
- Held: "Same, for the fix an employee sends for a held day (a missing punch). Pay stays held, not cut, while proof is missing."
- One amber line, shown when either is ticked, `depends_on` `eval:doc.alvoraa_require_proof_fix || doc.alvoraa_require_proof_held`, as an HTML Custom Field (no client script): "Both are ticked by default for every company. Untick to make proof optional. Files collected stay until the clean-up is switched on." (Words are the prototype's, line 126; the final sentence belongs to Surbhi and counsel, OQ-1.) `[ASSUMPTION]` an HTML field with `depends_on` renders this; the engineer confirms in Desk.

Both names are added to `COMPANY_SETTINGS` (`held_day.py:28`).

### Attendance Request (stock hrms doctype) · four Custom Fields, in `held_day.FIELDS[REQUEST]`

| Fieldname (proposed) | Type | Flags | Meaning | Why not an existing field |
|---|---|---|---|---|
| `alvoraa_proof_required` | Check | read_only, no_copy, default 0 | Server-written at insert: 1 = this request needed proof | A flag read at decision time cannot know what the rule was at raise time (the 3 Nov lesson). The Company switch can change later |
| `alvoraa_proof_verified_by` | Link User | read_only, no_copy | Who marked the proof verified | `alvoraa_reviewed_by` (`attendance_correction.py:207`) means who **decided**. Verify happens before, by possibly another person |
| `alvoraa_proof_verified_on` | Datetime | read_only, no_copy | When | `alvoraa_reviewed_on` is the decision time |
| `alvoraa_proof_file` | Data | read_only, no_copy | The `File` row name that was verified | Needed to detect a swapped file (SEC-7) |

`read_only` protects nothing on save in Frappe (memory note, and 01c SEC-6). The only protection is the hook in AC-22/AC-27/AC-67. "Verified" is **derived**: the three verified fields are set and the request still has exactly one private file whose name equals `alvoraa_proof_file`.

No new DocType. No child table. No new link. `Alvoraa Photo Access Log` (existing) is read for "has this approver opened the file" (fields read: `reference_name`, `source`, `viewed_by`, `viewed_at`, `viewed_on_date`, `expense_evidence.py:745-770`).

### Endpoints (new or changed)

| Endpoint | Change |
|---|---|
| `attendance_correction.raise_correction` | New check before `reserve`: refuse when proof needed and no `file_id`. Own-name path of `raise_for_report` falls into it (`attendance_correction.py:2670-2674`); it does not forward a file, so it is refused with the sentence. The normal form uses `raise_correction` |
| `punch_fix.send(date, time, set_aside, note, file_id=None)` | `reserve` before insert, `attach` after, same call; same refusal |
| `punch_fix.day_sheet` and the month payload | Add the answer "proof required for ordinary / held for this employee" so the form is drawn right. `[engineer to confirm the exact payload keys]` |
| `expense_evidence.open_evidence` | Add `_refuse_outside_scope` for Attendance Request (SEC-9) |
| `attendance_correction.verify_proof(name)` (new, POST) | Part B |
| `attendance_correction.approve_verified(rows)` (new, POST) | Part B. `rows` = list of `{name, seen}` |
| Approvals row payload | Add `proof` object per row (state, verified-by name, time, `viewed`, `can_verify`). One batched query per page (not per row) |

### Hooks

`hooks.py` Attendance Request: add a stamp function to `before_insert` (list already exists, `hooks.py:~296`), a `validate` guard (stamp immutable, verified fields write-protected), and a proof check to `before_submit` (list at `hooks.py:~285-291`). Order in Frappe insert: `before_insert` runs before `validate` `[ASSUMPTION from reading Frappe's `insert`; engineer confirms]`. `is_punch_fix(doc)` reads only fields the caller supplied (`punch_fix.py:224-225`), so it is valid at `before_insert`.

---

## 5 · States and transitions

The request already has these states. This slice adds **no new request state** and **no new status value**. It adds a guard on one transition and a derived proof line inside "Waiting".

Statuses (read): `alvoraa_review_status` options `Waiting / Approved / Declined / Withdrawn` (`attendance_correction.py:197-201`); `docstatus` 0 = draft, 1 = submitted (approved). Decline leaves the document as a draft with status Declined (`decide`, `attendance_correction.py:2275-2276`).

### 5.1 The request (actor and server guard per transition)

```mermaid
stateDiagram-v2
    [*] --> Waiting : Employee raises own request - guard stamp set at insert, file demanded at filing if stamp is 1
    [*] --> Waiting : Manager or HR raises for employee - guard stamp 0, no file asked, reason required
    Waiting --> Approved : Approver approves - guards decide rules plus stamp 1 needs one private file
    Waiting --> Declined : Approver declines with a reason - guard decide rules only, no proof needed
    Waiting --> Withdrawn : Employee withdraws own request
    Approved --> Cancelled : HR cancels in Desk - existing hooks, unchanged
    Declined --> [*]
    Withdrawn --> [*]
    Approved --> [*]
    Cancelled --> [*]
```

- **Terminal:** Approved (reversible only by HR cancelling in Desk, existing `before_cancel` hooks, `hooks.py:~268-272`, unchanged), Declined, Withdrawn. A declined fix is not reopened; the employee raises a new one.
- **Read-only after Approved:** the stamp and the verified fields are `read_only`; edits after submit are refused by the guard (AC-27, AC-67).
- **Notified:** unchanged. No new notification (section 11).

### 5.2 The proof line inside Waiting (derived, never stored as a status)

```mermaid
stateDiagram-v2
    [*] --> NoProofOptional : stamp 0 and no file
    [*] --> NeedsProofNone : stamp 1 and no private file
    [*] --> FileAttached : one private file
    NeedsProofNone --> FileAttached : File attached - Employee at raise or HR in Desk
    NoProofOptional --> FileAttached : File attached
    FileAttached --> Viewed : Approver opens View - logged once per viewer per day
    Viewed --> Verified : Approver presses Mark proof verified - server checks view log, one private file, decide gates
    Verified --> FileAttached : File changed or second file added - mark is void, three fields kept
    FileAttached --> NeedsProofNone : Private file removed and stamp 1
    Verified --> Approved : Approve or Approve N verified
    FileAttached --> Approved : Approve one at a time
    NoProofOptional --> Approved : Approve one at a time
    NeedsProofNone --> Declined : Decline only
```

### 5.3 What is refused in each state (server side, not only the screen)

| State | Refused action | Who | Sentence | Guard |
|---|---|---|---|---|
| Waiting, stamp 1, no private file (NeedsProofNone) | Approve (single, bulk, Desk submit, REST submit) | anyone | "This request needs proof and has none. Decline it, or attach proof to it in Desk first." | `before_submit` (AC-28) |
| Waiting, stamp 1, NeedsProofNone | Mark verified | anyone | "This request has no proof to verify." `[ASSUMPTION wording]` | `verify_proof` (AC-49) |
| Waiting, file never opened by caller | Mark verified | anyone | "Open the proof first, then mark it verified." `[ASSUMPTION wording]` | view-log check (AC-49) |
| Waiting, any | Mark verified | the employee on own; the raiser; HR of another company; a line manager on a held day; anyone who cannot decide it today | The existing `decide()` sentences | same gates as `decide()` (AC-49) |
| Waiting, Verified but void | Bulk approve of that row | anyone | "the proof was changed after you marked it verified. Open it and check it again." | AC-52, AC-56 |
| Approved / Declined / Withdrawn | Approve, decline, verify, bulk | anyone | "This one has already been decided." (existing) or `already_decided_sentence` (099) | `decide()` (`attendance_correction.py:2217-2224`) |
| Any | Change `alvoraa_proof_required` after insert | anyone | refused or reverted | `validate` (AC-27) |
| Any | Write verified-by / on / file other than through `verify_proof` | anyone | refused | `validate` (AC-67) |
| Any | Open the file of a request outside your company or branch | HR of another company | "You cannot open that file." (existing wording, `expense_evidence.py:~684`) | `open_evidence` (AC-42) |
| Any | Attach a second file to a verified request without voiding | anyone | allowed to attach; mark becomes void | AC-52 |

---

## 6 · Permission and visibility matrix

Roles read from code: HR Manager, HR User, System Manager (`punch_fix.HR_ROLES`, `held_day._may_change_settings`), the Employee role (create on Attendance Request, `punch_fix.send` comment "the Employee role holds create"), line manager (no HR role; the employee's `reports_to` user, `decided_as`). Submit permission is the test for deciding (`_may_review`, `attendance_correction.py:301-309`).

| Action | Employee (own) | Employee (colleague) | Line manager of that employee | HR Manager / HR User in scope | HR other company | System Manager | CXO |
|---|---|---|---|---|---|---|---|
| Change the two Company switches | No | No | No | Yes, own companies (HR Manager only; HR User no) | No | Yes | `[UNVERIFIED]` no new right |
| Raise own request, proof where stamped | Yes | n/a | Yes, for self | Yes, for self | n/a | Yes | n/a |
| Raise for someone, no proof asked | n/a | n/a | Yes, direct reports | Yes, in scope | No | Yes | n/a |
| Open a request's file (View) | Own (not logged) | **No** | Yes, if they can read the request | Yes, in scope. Logged | **No (SEC-9)** | Yes | n/a |
| Mark proof verified | No (own) | No | Ordinary fix of a direct report only. **Not a held day** | Yes, ordinary and held, in scope; not their own or one they raised | No | Yes (scope = all) | n/a |
| Approve one | No (own) | No | Ordinary fix of a direct report | Yes; ordinary after the existing 2-working-day wait where a manager exists; held day at once (`not_yours_yet`) | No | Yes | n/a |
| Approve N verified (max 20) | No | No | Rows they may decide today | Rows they may decide today | No | Yes | n/a |
| Decline (always allowed) | No (own) | No | Yes, same rows | Yes | No | Yes | n/a |
| See who verified | **No (PRIV-3)** | No | Yes | Yes | No | Yes | n/a |

### Negative cases (who must NOT see or do what)

1. An employee must not open, verify or approve another employee's file or request (portal, Desk or `/private/files/`).
2. An HR login of company A must not open, verify or approve a company B request (SEC-5, SEC-8, SEC-9).
3. A line manager must not verify or approve a held-day fix.
4. Whoever raised a request, or whose request it is, must not verify or approve it.
5. The employee must not see HR's name as verifier.
6. No file name, URL or content in any log line, refusal, list response or bulk result.
7. A request stamped 0 (old, or raised by a manager) must never be blocked from approval for missing proof.

Row-level rules: own record (employee), own team (manager: direct reports), own company and branch (HR, via `_refuse_outside_scope` / `permitted_companies`).

---

## 7 · Acceptance criteria

Every AC has an oracle. "Seen failing first" (01c) applies to every test of a refusal: break the guard, watch the test fail, restore. Wording in quotes is exact.

### US-1 · The two switches (S1)

**AC-1** Given a site after migrate, when the Company meta is read, then it has `alvoraa_require_proof_fix` labelled "Require Proof On Attendance Fix Requests" and `alvoraa_require_proof_held` labelled "Require Proof On Held-Day Fixes", both Check, default "1", in the Held Days section after `alvoraa_limit_exempt_roles`, with the descriptions in section 4. Oracle: Custom Field rows.

**AC-2** Given company A and HR Manager of A, HR Manager of B, an HR User of A and a System Manager, when each unticks `alvoraa_require_proof_fix` on A by `PUT /api/resource/Company/A`, then HR Manager of A and the System Manager save (value 0 read back); HR Manager of B and HR User of A are refused with "Only an HR Manager of this company or a System Manager can change the held-day settings." and the value stays 1. (SEC-1)

**AC-3** Given the Company form in Desk, when either box is ticked, then the amber line shows with the words in section 4; when both are unticked it is hidden. Oracle: rendered form.

**AC-4** Given company A with both boxes ticked, when the HR Manager of A saves Org Settings "Held days" card (`held_day.save_settings`) changing only the monthly limit, then the save succeeds and both proof boxes are still 1. Oracle: field values after save. (Guards against the new fields breaking the existing card.)

### US-2 · Existing tenants and a new company

**AC-5** Given a copy of a real tenant database, when migrate runs, then every existing Company row has both switches = 1, counted: `count(Company where both = 1) = count(Company)`. Not spot-checked. (OPS-20a, OPS-21) Oracle: SQL counts written in the test notes with the tenant copy named.

**AC-6** Given a company where HR set `alvoraa_require_proof_fix` to 0, when migrate runs a second time, then it is still 0. Oracle: value. (OPS-21: runs safely twice, never overwrites HR's untick.)

**AC-7** Given the same copy, when migrate has run, then every existing Attendance Request has `alvoraa_proof_required` = 0, and the counts by `alvoraa_review_status` and `docstatus` are equal before and after. (OPS-20b)

**AC-8** Given a request that was Waiting before migrate with no file, when HR approves it through `decide()` and, separately, through Desk submit, then both succeed. (OPS-20c)

**AC-9** Given a user who may create a Company but is not a System Manager (`[engineer picks the role]`), when they insert a new Company with the defaults untouched, then it saves with both = 1; and when they insert one with either switch = 0, then it is refused with the SEC-1 sentence. Oracle: record exists / refusal text. (SEC-1: the default is the baseline; any other value on insert is a change. `held_day._norm` treats "0" as empty, so the guard must compare against the default for these two fields.)

### US-3 · Day-fix form (S2)

**AC-10** Given an employee of a company with `alvoraa_require_proof_fix` = 1, when they open "Ask HR to fix this day", then the block has the title "Proof", a "Required" tag, and the hint *"Your company needs proof for this. Attach a photo of a gate slip, the register or a supervisor's note. **Do not attach medical papers here.** Your manager and HR can see it."* in the DOM **before** the "Take a photo" and "Choose a file" buttons. Oracle: DOM order and text. (PRIV-1)

**AC-11** Given that form with no file, when the employee presses Send, then no request is created (Attendance Request count unchanged); a red box with `role="alert"` shows **"Your company needs proof for this fix."** and "Attach proof above, or ask your manager to raise it for you."; focus is in the box. And a direct call to `raise_correction` with no `file_id` returns the same two sentences and creates nothing.

**AC-12** Given the same form with a photo uploaded, when Send is pressed, then the request exists with `alvoraa_proof_required` = 1 and one `File` row with `attached_to_doctype` "Attendance Request", `attached_to_name` = the request, `is_private` = 1.

**AC-13** Given a company with `alvoraa_require_proof_fix` = 0, when the employee opens the form, then the block reads *"Your manager reads this request, and will see any file you attach. Attaching one is your choice — HR can fix the day without it. Do not attach medical papers here."*; Send with no file works; the request has stamp 0. (D-5)

**AC-14** Given proof is required and the upload fails, when the failure shows, then the existing "We could not send the picture. Nothing was lost." is followed by "Or ask your manager to raise this fix for you." `[ASSUMPTION: second line is mine, plain-words rule from OPS-10; Surbhi may reword]`, and Send stays unavailable until the upload finishes. (OPS-10)

### US-4 · Held-day panel (S3)

**AC-15** Given an employee's held-day panel and `alvoraa_require_proof_held` = 1, then a proof block sits between "Why?" and the "Send to HR" button with the AC-10 hint and a "Required" tag. When = 0, the block reads "Optional. A gate slip or a supervisor's note helps HR. Do not attach medical papers here. Your manager and HR can see it." Oracle: DOM order and text. (PRIV-1)

**AC-16** Given time and reason are filled and proof is required and missing, then `#pfx-send` has no `disabled` attribute; pressing it shows the AC-11 sentences in the existing `#pfx-refusal` box (`portal.js:~6866`) and sends nothing. (PX1: a grey button gives no reason.)

**AC-17** Given a held-day send with a photo, when `punch_fix.send(..., file_id)` runs, then `reserve` happens before the insert and `attach` after, in the same call; the File row is `is_private` = 1 and `attached_to_name` = the request; the request has stamp 1. (SEC-4, OPS-11)

**AC-18** Given `alvoraa_require_proof_held` = 1 and no `file_id`, when `punch_fix.send` is called, then it is refused with the AC-11 sentences and creates nothing.

**AC-19** Given a `file_id` that is another user's upload, or a public file, or already attached to something, when `send` or `raise_correction` is called, then each is refused with "That file could not be attached. Please choose it again." (existing `reserve` sentence, `expense_evidence.py:~521`) and no request is created. (SEC-4, abuse case A8)

**AC-20** Given a held-day request filed through `raise_correction` with `missing_time` (path 3 of the brief), then the **held** switch decides, not the ordinary one: with fix = 0 and held = 1 it needs proof; with fix = 1 and held = 0 it does not. (Brief path 3.)

**AC-21** Given one user who has made 60 uploads in the hour, when they upload a held-day proof, then the same limit stops it as for a bill. No new limit, route or nginx change. (OPS-17) Oracle: the existing limit's refusal on the 61st.

### US-5 · The stamp and the approval guard (the AC that protects pay)

**AC-22** Given an employee whose company has the switch for that kind ticked, when they create an Attendance Request by `POST /api/resource/Attendance Request` with `alvoraa_proof_required` = 0 in the body, then the stored value is 1. (SEC-2)

**AC-23** Given a manager's `raise_for_report`, or an HR person's Desk insert for an employee, when the switches are ticked, then the stored stamp is 0. Rule: stamp = 1 only when the document `owner` equals the employee's own `user_id` (Frappe sets `owner` to the session user on insert, 01c cites `frappe/model/document.py:804-808`). An employee with no `user_id` can never be the raiser, so stamp 0.

**AC-24** Given the four combinations of the two switches, then an own ordinary request is stamped 1 only when `alvoraa_require_proof_fix` = 1 and an own held-day request (`is_punch_fix`) only when `alvoraa_require_proof_held` = 1. Oracle: four inserts, four stamps.

**AC-25** Given a Desk insert for an employee of company A (switch on) with the document's own `company` field set to company B (switch off), then the stamp is 1. The company is read from the Employee record, never from the document (same rule as `attendance_doors.refuse_outside_company`).

**AC-26** Given the switch cannot be read (simulated by making the read throw), then the stamp is 1. (SEC-2, fail closed.) The read at insert is a fresh `db.get_value`, not the cache. `[ASSUMPTION]` one extra query per insert is acceptable.

**AC-27** Given a stamped request, when anyone PUTs `alvoraa_proof_required` to 0 (or an unstamped one to 1), then the stored value does not change (refused or reverted). Same after submit.

**AC-28** Given a request with stamp 1 and **no** private file, when it is approved by `decide()`, by Desk submit and by `POST /api/resource/Attendance Request` submit, then every door refuses with "This request needs proof and has none. Decline it, or attach proof to it in Desk first." and the request stays Waiting. With only a **public** file attached: refused. With one private file: approves. (SEC-3)

**AC-29** Given the same stamp-1 request with no file, when the approver declines with a reason, then it is declined. And a draft can be saved without a file (only approval is blocked).

**AC-30** Given a request with stamp 0 and no file, then approval succeeds. (The old queue is not frozen; the 3 Nov lesson.)

**AC-31** Given a stamped request and the company switch is unticked, then the request is still stamped 1 and still needs proof or a decline. Ticking off then on changes no existing stamp. (OPS-22, OPS-24a)

**AC-32** Given an employee who changes company after raising a stamped request, then the stamp is unchanged and the first company's rule applies.

**AC-33** Given an employee who has left (relieving date set) with a waiting stamped request, then HR can still approve (with proof) or decline. `held` pay stays held, not cut, while proof is missing: the Attendance row for the day is unchanged after a refused approval.

### US-6 · Approver's row (S4, Part A states)

**AC-34** Given five seeded Waiting rows, then the third line reads exactly:

| Row | Words | Buttons |
|---|---|---|
| stamp 0 or 1, one private file, not looked | "Proof attached · View" | Approve, Decline |
| stamp 0, no file | "No proof attached (not required for this request). Approve it one at a time." `[see OQ-3: differs from the prototype's "(optional at this company)", which is false when the company switch is now ticked]` | Approve, Decline |
| stamp 1, no private file | "This request needs proof and has none. Decline it, or attach proof to it in Desk first." (bold) | **Decline only** |

(The "looked at" and "Verified" rows are in US-10.)

**AC-35** Given the stamp-1 no-file row, then there is no Approve button in the DOM, and a call to `decide(approve=1)` on it from a stale page returns the AC-28 sentence. (D-4)

**AC-36** Given the row payload for 50 rows, then it has `has_evidence` and the new `proof` state only; **no file URL, file name or thumbnail** is present, and the number of queries for 50 rows equals the number for 5 (one batched query). (PRIV-2, 081 rule)

**AC-37** Given a line manager, then the row shows controls only where `can_decide` is true today; a "Not yours yet" row has none (existing behaviour kept, `attendance_correction.py:2046`).

### US-7 · Raising for someone (S6)

**AC-38** Given a manager or HR opening the day-fix form for another employee, then there is no `#ac-file` block in the DOM, no `file_id` is sent, and the request is created with stamp 0 even when both switches are ticked. (PX2: today's form draws a block and drops the file, `portal.js:7691, 7769-7775` per 01b.)

**AC-39** Given the held-day panel inside someone's month (`acPf.who` set), then there is no proof block, and `raise_for_report` creates the request with stamp 0 with the held switch ticked.

**AC-40** Given the Team table "Fix", 086 `send_held` and 096 `send_bulk` with switches ticked, then every created request has stamp 0 and no refusal about proof.

**AC-41** Given a manager or HR calling `raise_for_report` for **their own** employee record with switches ticked and no file, then it is refused with the AC-11 sentences (path 9: it falls into `raise_correction`).

### US-8 · SEC-9, opening a file

**AC-42** Given an HR Manager of company A and a day-fix file on a company B request, when they call `open_evidence(kind="dayfix", parent=<B request>)`, then it is refused with "You cannot open that file." and a refusal is logged; **the test is first run on today's code to show what it does** (01c expects the file to be streamed). Same user on a company A request: opens, and a view row is written.

**AC-43** Given a line manager of the employee, an unrelated colleague (same company, Employee role only) and the employee: the manager opens (existing), the colleague is refused, the employee opens their own (no view row, `log_view` skips the employee, `expense_evidence.py:~735`). `[If the colleague is not refused, that is a new finding for the security engineer.]`

### US-9 · Private, no copies, retention

**AC-44** Given raise, verify, bulk approve and every refusal run in a test, when log output and response bodies are captured, then neither contains "/private/files" nor the uploaded file's name. (PRIV-2)

**AC-45** Given a held-day proof raised through the portal, then its `File` row has `is_private` = 1, and an unrelated employee requesting its URL is refused. (OPS-11, OPS-18)

**AC-46** Given a leaver's held-day proof older than six months with the clean-up switched on in the test, then `erase_due_dayfix_files` deletes it; and one on a request with `alvoraa_legal_hold` = 1 survives. (PRIV-4. The clean-up itself stays OFF in production until OQ-1.)

**AC-47** Given the verify and bulk endpoints, then they store and return only the file's row name and request name, never its URL, hash or content. (PRIV-4, PRIV-2)

### US-10 · Mark proof verified (Part B)

**AC-48** Given a Waiting request with exactly one private file, a caller who may decide it today and has a view-log row for it (`Alvoraa Photo Access Log`, `reference_name` = request, `source` "Day-fix evidence", `viewed_by` = caller, `viewed_at` at or after the file's `creation`), when they call `verify_proof(name)`, then `alvoraa_proof_verified_by` = caller, `alvoraa_proof_verified_on` = now, `alvoraa_proof_file` = the File row name (read by the server; no file id from the client), and `modified` is **not** changed. (SEC-5)

**AC-49** Given each of the following, then `verify_proof` refuses and writes nothing: no view row; the employee on their own request; the raiser; an HR login of another company; a line manager on a held day; two files attached; no file; a request that is not Waiting; a caller for whom `not_yours_yet` is set. (SEC-5; abuse cases A2, A6, A7). A stamp-0 request with one file **can** be verified (brief Q2: only "no file" is barred).

**AC-50** Given a row, then "Mark proof verified" shows only after View has been opened on this page or the payload says the caller already viewed it, **and** only when a file exists; it shows for rows the caller may decide today. After it, the line reads "Proof attached · View · ✓ Verified by **you**, 9 Dec, 4:12 pm" to the verifier and "✓ Verified by <name> (manager)" / "<name>" to others; "you" is said only to the person who did it. Time uses the portal's one clock helper so it follows the 12/24-hour setting (recent commit `c9e2b598`). Oracle: rendered text for two viewers.

**AC-51** Given a held-day row, when HR marks it verified and then approves it with the `seen` token the card carried, then the approval succeeds (the verify write did not move `modified`). (Risk 5.)

**AC-52** Given a verified request, when a second file is attached or the file is replaced in Desk, then the row line goes back to "Proof attached · View", no tick is offered, a bulk call leaves the row out with the sentence in AC-56, and the three verified fields still hold their original values. (SEC-7)

**AC-53** Given the file was replaced on the same day as the approver's first view, then `verify_proof` refuses (the existing one-row-per-day view log means no new view row exists) with "Open the proof again tomorrow, or approve this one at a time." `[ASSUMPTION wording; OQ-7: a safe false denial, 01c note. Changing the shared view log to avoid it is a choice, not part of this slice.]`

### US-11 · Approve N verified (Part B)

**AC-54** Given the Approvals page "Attendance fixes" group, then a tick box sits to the left of **verified, decidable rows only** (an invisible slot elsewhere, so rows do not jump); the group header has "Tick all verified (N)" and a button "Approve N verified"; with none ticked the button is replaced by "Tick verified rows to approve them together". "Tick all verified" stops at 20. Each tick has the spoken name "Tick Rahul S. for bulk approval".

**AC-55** Given a call to `approve_verified` with 21 rows, then the whole call is refused ("You can approve up to 20 at a time. Untick some and press again." `[ASSUMPTION wording]`) and **zero** rows are decided; with 0 rows it is refused. Oracle: states of all 21 requests unchanged. (SEC-8, OPS-15)

**AC-56** Given a batch of 8 rows, one of each kind below, when `approve_verified` runs, then only the clean row is approved and each other row is returned with its own sentence, request name and nothing else:

| Row | Sentence (exact) |
|---|---|
| clean verified row | approved |
| proof changed after verify | "the proof was changed after you marked it verified. Open it and check it again." |
| already decided | "this request was already decided." |
| held-day token no longer matches | "it changed after the page loaded; open it and look again." |
| file gone | "this person's file is no longer there." |
| own request / raised by caller / not yours yet / another company | "you cannot approve this one (it is yours, or not yours yet)." (four rows, one sentence; an out-of-scope row is not named differently, so request names cannot be walked, as 099 did) |
| not marked verified (stale tick) | "it is not marked verified. Open it and look." `[ASSUMPTION wording, same shape]` |
| any other fault in one row | "it could not be approved. Open it and look again." `[ASSUMPTION wording]` |

Each row calls `decide()` in its own savepoint. (SEC-8; A1.)

**AC-57** Given a row verified by a line manager on an ordinary fix and an HR approver who can decide it today (the 2-working-day wait is over, or the employee has no manager), then bulk approve by HR **approves** it. Given the same row inside the wait, then it is left out with the "you cannot approve this one" sentence. (D-2: Q3 answered by the design.) A held-day row is verified only by HR, so no manager's mark reaches it.

**AC-58** Given a held-day row, then the bulk call carries that row's own `seen` token from the page; a missing or old token leaves the row out (AC-56 row 4); a good token approves "on exactly what the card showed".

**AC-59** Given the result, then a green block with `role="status"` sits above the list until the page is left: "**Approved 1.** Left out 1, not approved:" and a bullet per row "Divya P. · Fri 4 Dec: <sentence>". With nothing left out it says only "Approved 2." With all left out it says "Approved 0. Left out 2, not approved:" and the ticks clear. The words "failed" or "error" never appear; "not decided and not approved" is the idea. The employee name and day come from the row the page already holds; the server response carries request name and sentence only.

**AC-60** Given one row in the middle of the batch throws, then the other rows are still decided, earlier rows stay committed, and the bad row is returned with the "any other fault" sentence; after a deadlock the plain-rollback fallback of `held_team._undo_row` (`held_team.py:238-244`) is used. Oracle: three rows, middle one forced to throw, rows 1 and 3 Approved.

**AC-61** Given two approvers pressing the bulk button on the same row at once, then it is approved once and the second caller gets the "already decided" sentence for it (row lock in `decide()`, `attendance_correction.py:~2167`). Oracle: one Attendance Request submit, one `alvoraa_reviewed_by`.

**AC-62** Given one bulk call, then exactly one log line is written with: approver role, rows asked, approved, left out, and a count per left-out reason; it contains no employee name, request name, file name or note text. Oracle: grep the line for a known employee name and a request id: none. (OPS-19)

**AC-63** Given the Approvals page with 5 rows and with 50 rows, then the new "has this caller viewed" lookup adds one query in both cases (batched). (Brief risk "10x data".)

**AC-64** Given the bulk call and verify call, then neither takes the employee, company, `decided_as` or `viewed` as an argument; a test that supplies them changes nothing (same rule as `decide`, `attendance_correction.py:2230`).

**AC-65** Accessibility: the group is reachable by keyboard; tick boxes are real inputs in the tab order only on verified rows; Verified and Needs-proof are words, never colour alone; targets 24 px on laptop and 44 px on phone; text 16 px in fields (01b section 8). Oracle: DOM check and a manual pass on a 360 px phone.

### US-12 · Must-not (Part B)

**AC-66** Given an employee, then `my_requests` and `day_sheet` payloads contain no verified-by key or name (not even a manager's, simplest safe rule). (PRIV-3)

**AC-67** Given a REST PUT by the employee setting `alvoraa_proof_verified_by` to an HR user, and an HR Desk save changing `alvoraa_proof_verified_on`, then both are refused and the stored values do not change. `verify_proof` itself still writes them. (SEC-6)

**AC-68** Given an approved request that was verified, then one query on the request returns who verified, when, which file name, who decided and when (`alvoraa_reviewed_by`, `alvoraa_reviewed_on`, `alvoraa_decided_as`), and the view-log row shows who opened the file. Oracle: a year-later reconstruction by reading these. (Audit.)

**AC-69** Given an Administrator or System Manager, then `verify_proof` follows the same gates (they are not exempt from "not your own request"); Administrator is exempt only where `refuse_raiser_submit` already exempts it (`attendance_doors.py:42`).

### US-13 · Release proof

**AC-70** Given a fresh site built the way CI builds one, then the two Company fields and four Attendance Request fields exist after install (not only after migrate), and `scripts/check_app_integrity.py` passes with no Frappe doctype redefined. (OPS-23)

**AC-71** Given both switches unticked at company A, then a new own request has stamp 0 and needs no proof; requests already stamped 1 still need proof or a decline. Written in the release note for Surbhi. (OPS-24a)

**AC-72** Given the rollback plan, then it names the previous image tag, confirms it exists in the package we pull from, and records "migrations off" for a code rollback; the Custom Fields stay and are harmless. Oracle: the release note. (OPS-24b) `[engineer / DevOps fills the tag]`

**AC-73** Given the stack after deploy, then three things are shown: the pin file, the container tag on every app container, and the new code in the file; plus `assets.json` in the sites volume matches the image; plus the count of Companies with both switches = 1 on that stack. (OPS-25)

**AC-74** Given the local bench, then one `decide()` is timed for a held-day row and an ordinary row, five runs each; median and worst are written in the test notes; **pass** if 20 sequential rows take under 10 s at the worst figure. `[ASSUMPTION: 10 s is DevOps' number; nginx and app-server timeouts not read, so read them first.]` If it misses, the cap is lowered. A background queue is not added. (OPS-16)

**AC-75** Given the dev site before switch-on, then free disk and the `File` table row count are written in the test notes. One real 4 MB phone photo is uploaded on a throttled link; time and result recorded. (OPS-26, OPS-2, OPS-9)

**AC-76** Given Part A is released alone, then none of the Part B fields, endpoints or buttons is reachable (no "Mark proof verified" button, no tick column). Given Part B is released, then AC-48 to AC-69 hold. Oracle: feature present or absent on the page.

---

## 8 · Edge cases and boundaries (only ones that can happen here)

| Case | Rule | AC |
|---|---|---|
| Request raised before release | Stamp 0, fully decidable, no date setting | AC-7, AC-8, AC-30 |
| Switch ticked after a request was sent | That request needs no proof | AC-30 |
| Switch unticked while a request waits | Stamped request still needs proof or a decline | AC-31 |
| Employee moves company while waiting | Stamp written at raise, wins | AC-32 |
| Employee leaves with a waiting request | HR can still decide; files live until the (off) clean-up | AC-33 |
| Employee with no manager | HR decides straight away (existing `not_yours_yet`); verify and bulk follow | AC-57 |
| Employee has no login (`user_id` empty) | Cannot be the raiser; any request for them is stamp 0 | AC-23 |
| Manager changes mid-wait | `decided_as` derived at decision time, unchanged | existing |
| Concurrent approvals of the same request | One wins, the other told "already decided" | AC-61 |
| Duplicate name twice in one bulk call | The second occurrence reports "already decided"; no double submit | AC-56 row 3 |
| Amended request (cancel then amend) | Fields are `no_copy`; the amended document is stamped afresh at insert by its owner | AC-22 |
| Half-day / range requests, hourly | Stamp is per request and kind, not per day | AC-24 |
| Held day, ordinary request edited into the other kind in Desk | Stamp is not re-evaluated. `[UNVERIFIED]` whether an employee can edit a Waiting draft in Desk. Engineer to confirm; if they can, OQ-8 | OQ-8 |
| Same-day replaced file | Cannot be re-verified that day | AC-53 |
| A photo of nothing | Accepted. The server cannot judge a picture and must not try (no AI). Residual risk accepted by Surbhi 9 Dec | none, decision recorded |
| Time zone, DST, mid-period joiners, probation, negative balances, regional holidays | Not touched by this slice: no date arithmetic is added | n/a |
| Bulk import (Data Import) of Attendance Requests | Stamped like any other insert; approval guarded | AC-22, AC-28 |

---

## 9 · Non-functional requirements for this slice

Numbers from `nfr-budget.md` (lines read: 56, 57, 68) and `07` section 3.

| Item | Requirement |
|---|---|
| Volume | DevOps estimate (not measured): about 495 staff x 4 fixes a month at DTC. Bulk is at most 20 rows per press. One tenant: a few hundred stamped requests a month |
| Employee form on 3G | Page p95 2.5 s (budget line 56). The upload is the slow part (OPS-9, AC-75) |
| Single verify call | p95 under 500 ms (budget line 57) |
| Bulk approve | In the web request, no job (OPS-15). 20 `decide()` calls. **The budget (line 68) says anything over 2 s is a background job.** AC-74 sets 10 s as DevOps' working number. OQ-4 asks Surbhi and DevOps to accept the exception once measured |
| Queries | Approvals page adds one batched view-log lookup, not one per row (AC-36, AC-63). `has_evidence` already batched (`expense_evidence.py:551`) |
| Upload limits | Reuse: image stored 1 MB, PDF 3 MB, 60 uploads per user per hour (`expense_evidence.py:118-126, 386`). No change |
| Background jobs | None added |
| Retention | Day-fix rule: file deleted 6 months after leaving, pass OFF (`expense_evidence.py:895-925`, `alvoraa_dayfix_erase_enabled`). Request itself stays (attendance record). Legal hold spares it. OQ-1 |
| Personal data | The proof file is **sensitive** (may show health data or other workers' names by accident). Stays private, view-logged, never in a list response |
| Disk | About 1 GB a year (DevOps estimate, not measured). Baseline recorded before switch-on (AC-75) |
| nginx | No change (OPS-13) |

---

## 10 · Data migration and backfill

| What | Action | Rollback |
|---|---|---|
| Company: 2 new Custom Fields, default 1 | Created by `held_day.after_migrate` / `after_install` (`create_custom_fields(FIELDS)`, `held_day.py:~100`). Whether MariaDB fills existing rows with 1 when the column is added is **inferred, not checked on a copy**. AC-5 proves it. If not, a one-off patch (listed in `patches.txt`, safe to run twice, never overwrites a 0) sets 1 | HR unticks per company; or leave the fields (harmless) |
| Attendance Request: 4 new Custom Fields | Defaults: stamp 0, others empty. **No backfill.** Existing requests keep stamp 0 and so are exempt | Leave the fields |
| Existing files | None touched | n/a |

Order for a tenant (Surbhi's call to run): deploy, migrate, run AC-5/7 counts, then tell HR the switches are on.

---

## 11 · Notifications and messages

**No new email, push or in-app notification.** All feedback is on screen or a refusal sentence. Existing "Sent to HR." toast and the existing answer to the employee stay.

| Message | Where | Words | Never carries |
|---|---|---|---|
| Required hint | S2, S3 | AC-10 | n/a |
| Optional hint | S2, S3 | AC-13, AC-15 | n/a |
| Refusal at filing | S2, S3, API | AC-11 | file name, employee name |
| Upload failed | S2, S3 | AC-14 | n/a |
| Approval refusal | Row, API, Desk | AC-28 | n/a |
| Bulk result | Approvals page | AC-59 | file name, URL, the explanation text |
| Left-out sentences | Same | AC-56 | other people's names beyond rows on the page |

---

## 12 · Localisation and accessibility

- Every JS string through `drT(...)` so it can be translated later; every Python string through `_()`. **English only** until ALV-462 (D-8).
- Dates and times: day and clock through the portal's existing helpers, so they follow the 12/24-hour setting (commit `c9e2b598`).
- Frontline on a phone: Send stays pressable and says why it stopped (PX1); buttons 44 px, text 16 px; the escape "ask your manager to raise it" is always on the screen; no sideways scroll expected (not measured, AC-65).
- Screen readers: refusal `role="alert"` with focus; bulk result `role="status"`; every tick has a spoken name; Verified and Needs-proof are words.
- Dark mode and light mode: the prototype checked both; the build reuses the product's classes.

---

## 13 · Audit and traceability of the data

| Question a year later | Where the answer is |
|---|---|
| Did this request need proof? | `alvoraa_proof_required` (stamped at insert) |
| Who looked at the file, when | `Alvoraa Photo Access Log` row (one per viewer per request per day) |
| Who marked it verified, when, which file | The three verified fields |
| Who decided, when, in what capacity | `alvoraa_reviewed_by`, `alvoraa_reviewed_on`, `alvoraa_decided_as` |
| Who changed the switch | Company version history `[UNVERIFIED: Company's `track_changes` could not be read; erpnext is not in this worktree. Engineer to confirm; if off, the switch change is not reconstructable]` |
| Edits to the request | Attendance Request has `track_changes` = 1 (`attendance_request.json:210`) |

Caveat (01c finding 4 / memory ALV-391): `refuse()` writes to a security log that is reported 0 bytes on every site. **Do not tell a customer refusals are logged** until ALV-391 is fixed.

---

## 14 · Compliance-impact sub-analysis

*I am not a lawyer. Nothing below is a legal ruling. Built on 01c; not re-derived.*

### 1 · Data touched

| Object | Class | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Proof file (photo/PDF) on held-day and ordinary fix | sensitive | Let the approver check a day that moves pay | Not recorded in the repo for this file. `[UNVERIFIED]` counsel's basis | **Yes**: new on held days; mandatory where it was optional |
| `alvoraa_proof_required` | internal | Which rule applied at raise time | n/a | Yes (a flag) |
| Verified by / on / file | internal | Defend a bulk approve in a grievance | n/a | Yes |
| Company switches | internal | Company's choice | n/a | Yes |

Why the outcome is impossible without the file: the approver cannot check "what the employee said happened" without something to look at. The file is minimised by words ("a gate slip, the register or a supervisor's note; no medical papers") and by never being shown in a list.

### 2 · Obligations engaged

| Obligation | Source | What this slice does | Feature |
|---|---|---|---|
| Security safeguards, access control, logs | DPDP Act 2023 s.8(5); Rules 2025 Rule 6(1)(b)(c) (01c, re-read 6 Dec 2026) | Company scope on opening a file; per-view log | SEC-9, SEC-5, `log_view` |
| Storage limitation | DPDP (baseline row last verified 24 Aug 2026, **over 90 days, stale**, not re-verified here) | Files follow the day-fix clean-up, which is OFF | PRIV-4; **OQ-1** |
| Notice before collection | DPDP | Hint above the file control | PRIV-1 |
| Wage / attendance records kept | Counsel note 21 Nov 2026 per memory: 5 years from last entry | **Conflicts** with the 6-month clean-up (01c Q1) | OQ-1 |

`compliance-feature-map.md` row A6 (retention and purge engine with legal hold) is the feature that should discharge storage limitation; here it exists for day-fix files (`erase_due_dayfix_files`) but is off. I did not respecify it.

### 3 · Visibility delta

| Who can see something new | What |
|---|---|
| HR and the line manager | A held-day proof file (new kind), through View, view-logged |
| Approvers | "Verified by <name>" and time |
| **Must not**: another company's HR, a colleague, the employee seeing HR's name | AC-42, AC-43, AC-66 |

### 4 · Decision automation

The system **does not decide anything about a person.** It refuses an approval for a missing file (a rule gate) and counts rows. The accountable human is the approver who looks, marks verified and presses Approve. The employee is told on the form what is needed and how to contest or avoid it (ask the manager to raise it; a declined fix can be raised again). A photo of nothing passes by design; no AI image check. **No prohibited capability** is in this slice.

### 5 · Retention and deletion

Nothing changes in code: day-fix file deleted 6 months after the person leaves **if** the pass is switched on; the request stays; legal hold spares the file. The pass is off, so files stay until OQ-1 is answered. Nothing is added that survives an erasure request beyond what already does (the request is decision-bearing).

### 6 · Open compliance questions

| Question | Decides | Blocks |
|---|---|---|
| OQ-1 Six months after leaving, or five years from last entry, for a proof that moved pay? Switch the clean-up on, or write down that files are kept? | Surbhi + counsel | Push to `main` and any tenant switch-on. Not the build |
| OQ-2 01c Q4: "photo of the register" may show other workers' names and times. Say "your own line of the register"? | Surbhi | Nothing. Agreed words stay for now (flag only) |

### 7 · AI features

None. A rating, emotion, voice, face or behaviour inference is **not** in this slice and is not to be added.

---

## 15 · Subtract pass

Removed from this spec or kept out: a separate Verified check field (verified-by being set is the flag); a cutoff-date setting (the stamp does it); a "no proof possible" box; a "send back to add proof" state; a third switch for Part B; a new notification; a portal toggle for the switches; a thumbnail on the list; an `Approve anyway?` confirm; a Hindi string set; a File-delete guard (moved to OQ-5 until the right is checked); a background queue for bulk; a rate limit for bulk; a new audit table (the fields plus the view log do it). I kept two switches on purpose (Surbhi's own 3 Nov word). I tried to remove US-9 and kept it: PRIV-2 and PRIV-4 need a home.

---

## 16 · Traceability

Every row names the AC that proves it. A row with no AC is a **gap** and is listed.

### Brief lines

| Source | Line | Story | ACs | Status |
|---|---|---|---|---|
| Brief section 1 | "make it a setting for an organisation to choose whether proof is mandatory" | US-1, US-5 | AC-1, AC-2, AC-22, AC-28 | covered |
| Brief section 1 | "held days case ... also have a document attachment as proof" | US-4 | AC-15 to AC-21 | covered |
| Brief section 1 | "approver first review the attached proof and mark verified and then bulk approve" | US-10, US-11 | AC-48 to AC-65 | covered |
| Brief section 3 | Paths 1, 2, 3 (own: required) | US-3, US-4 | AC-10 to AC-20 | covered |
| Brief section 3 | Paths 4 to 8 (on behalf: exempt) | US-7 | AC-38 to AC-40 | covered |
| Brief section 3 | Path 9 (own name via raise_for_report) | US-7 | AC-41 | covered |
| Brief section 3 | Path 10 (Desk, API, import by the employee) | US-5 | AC-22, AC-28 | covered |
| Brief section 4 | Two switches, per company, default ON | US-1, US-2 | AC-1, AC-5, AC-24 | covered |
| Brief section 5 Part A 2 | Held-day panel file control and `file_id` | US-4 | AC-15, AC-17 | covered |
| Brief section 5 Part A 3 | Stamp at insert, refuse approval, not decline | US-5 | AC-22 to AC-29 | covered |
| Brief section 5 Part A 4 | Old requests exempt without a date | US-5, US-2 | AC-7, AC-30 | covered |
| Brief section 5 Part A 5 | Raise endpoints refuse a missing file at filing | US-3, US-4 | AC-11, AC-18 | covered |
| Brief section 5 Part A 6 | Words change on the form | US-3 | AC-10, AC-13 | covered |
| Brief section 5 Part B 1 | Mark proof verified, three fields, button only with file | US-10 | AC-48 to AC-50 | covered |
| Brief section 5 Part B 2 | "Approve N verified", up to 20 | US-11 | AC-54, AC-55 | covered |
| Brief section 5 Part B 3 | Each row via `decide()` in a savepoint, `seen` token, row skipped with a sentence | US-11 | AC-56, AC-58, AC-60 | covered |
| Brief section 5 Part B 4 | Verified void if file no longer the verified one | US-10 | AC-52 | covered |
| Brief section 6 | Other cases: leaver, switch on/off mid-wait, no camera, many days by manager, no proof optional, proof changed, company move | US-5, US-7, US-10 | AC-31 to AC-33, AC-38 to AC-40, AC-52 | covered |
| Brief section 7 | Words about who sees it; no medical papers | US-3 | AC-10, AC-13, AC-15 | covered |
| Brief section 7 | COMPLIANCE: clean-up before switch-on | US-13 | none | **decision pending (OQ-1)**, listed as untraced |
| Brief section 11 | Success measures (count files, count manager-raised share, approver time, upload failure rate) | none | none | **not built by design**: they are count queries the PM runs; no story. Listed as gap G-1 |
| Brief section 12 | Risks: server guard on every door; stale page; file deleted after verify; disk | US-5, US-11, US-13 | AC-28, AC-56, AC-75 | covered |
| Brief Kill criteria | Stop signals | none | none | **gap G-2**: watch items for the PM, not buildable |

### Prototype screens (01b)

| Screen | Story | ACs | Status |
|---|---|---|---|
| S1 Desk Company form | US-1 | AC-1 to AC-4 | covered |
| S2 Employee day-fix form (required, no file, switched off) | US-3 | AC-10 to AC-14 | covered |
| S3 Held-day panel | US-4 | AC-15 to AC-21 | covered |
| S4 Approver row (five states) | US-6, US-10 | AC-34, AC-35, AC-50, AC-52 | covered |
| S5 Approvals page bulk and result line | US-11 | AC-54 to AC-59, AC-65 | covered |
| S6 Manager or HR raising | US-7 | AC-38 to AC-41 | covered |
| 01b section 4 states: upload in progress / failed, network drops, empty, 400 rows, bulk nothing/all left out, old request, no permission | US-3, US-11 | AC-14, AC-36, AC-37, AC-59 | covered. "Network drops on Send" is the existing rule (check before re-sending); `[not re-tested here]` |
| 01b "For the BA" items 1 to 7 | all | AC-1 to AC-69 | covered. Item 7 ("each Sample state maps to a test"): AC-34 and AC-50 hold the table |

### Security (01c)

| ID | Story | ACs | Status |
|---|---|---|---|
| SEC-1 | US-1, US-2 | AC-2, AC-4, AC-9 | covered |
| SEC-2 | US-5 | AC-22 to AC-27 | covered |
| SEC-3 | US-5 | AC-28, AC-29 | covered |
| SEC-4 | US-4 | AC-17 to AC-19 | covered |
| SEC-5 | US-10 | AC-48, AC-49 | covered |
| SEC-6 | US-12 | AC-67 | covered |
| SEC-7 | US-10 | AC-52 | covered |
| SEC-8 | US-11 | AC-55 to AC-64 | covered |
| SEC-9 | US-8 | AC-42, AC-43 | covered |
| 01c Q1 (retention) | none | none | open: OQ-1 |
| 01c Q2 (ship OFF) | none | AC-5 | **not adopted: Surbhi's decision, 9 Dec 2026** (D-3) |
| 01c Q3 (manager-verified row) | US-11 | AC-57 | answered by design approval (D-2) |
| 01c Q4 (register photo) | none | AC-10 (words as agreed) | open: OQ-2, flag only |
| 01c worry: employee deletes own proof file | none | none | open: OQ-5, **gap G-3** |

### Privacy (01c)

| ID | Story | ACs | Status |
|---|---|---|---|
| PRIV-1 | US-3, US-4 | AC-10, AC-13, AC-15 | covered |
| PRIV-2 | US-6, US-9, US-11 | AC-36, AC-44, AC-47, AC-59 | covered |
| PRIV-3 | US-12 | AC-66 | covered |
| PRIV-4 | US-9 | AC-46, AC-47 | covered |

### DevOps (`07` section 3 and the earlier OPS items it refers to)

| ID | Story | ACs | Status |
|---|---|---|---|
| OPS-1 (no switch-on before retention answer) | none | none | **decision pending (OQ-1), no AC**: listed as untraced |
| OPS-2 (measure disk first) | US-13 | AC-75 | covered |
| OPS-3 (backups, expected growth) | none | none | **not checked**: nobody has read the backup job. **Gap G-4**, owner DevOps |
| OPS-4 (60 uploads per hour, keep) | US-4 | AC-21 | covered |
| OPS-5 (keep 20-row cap) | US-11 | AC-55 | covered |
| OPS-6 (bulk in the request, no job) | US-11 | AC-55, AC-74 | covered |
| OPS-7, OPS-13, OPS-14 (no new container, nginx or public store) | none | none | FYI statements of "no change"; no AC needed |
| OPS-8 (reuse `evInit` / `upload_evidence`) | US-4 | AC-15, AC-17 | covered |
| OPS-9 (3G photo test) | US-13 | AC-75 | covered |
| OPS-10 (error says what to do) | US-3 | AC-14 | covered |
| OPS-11 (private file, bound, refused URL) | US-4, US-9 | AC-17, AC-45 | covered |
| OPS-12 (no URL in list or error) | US-9, US-11 | AC-36, AC-44, AC-59 | covered |
| OPS-15 (bulk in request, refuse over 20) | US-11 | AC-55 | covered |
| OPS-16 (timing budget) | US-13 | AC-74 | covered |
| OPS-17 (upload limit reused) | US-4 | AC-21 | covered |
| OPS-18 (private files only; no URL in verify/bulk) | US-9 | AC-45, AC-47 | covered |
| OPS-19 (log counts only) | US-11 | AC-62 | covered |
| OPS-20 (migration dry run a to d) | US-2 | AC-5, AC-7, AC-8, AC-24 (d: new own request with no file refused, AC-11) | covered |
| OPS-21 (default 1 reaches old rows; safe twice) | US-2 | AC-5, AC-6 | covered |
| OPS-22 (stamp exempt by absence) | US-5 | AC-31 | covered |
| OPS-23 (fresh site, integrity script) | US-13 | AC-70 | covered |
| OPS-24 (rollback) | US-13 | AC-71, AC-72 | covered |
| OPS-25 (after-deploy proof) | US-13 | AC-73 | covered |
| OPS-26 (disk gate, baseline) | US-13 | AC-75 | covered |

### Persona scenarios (brief section 10) and the ones I added

| Heading | Scenario | Story | ACs | Status |
|---|---|---|---|---|
| Cross-functional | Held-day fix blocked, pay stays held longer | US-5, US-7 | AC-33, AC-38 | covered (the manager route is open; refused approval leaves the day unchanged) |
| Cross-functional | Employee transfers company mid-wait | US-5 | AC-32 | covered |
| Cross-functional | Manager changes mid-wait | none | none | Out in the brief, unchanged (`decided_as` at decision time) |
| Cross-functional | Employee leaves with a pending request | US-5 | AC-33 | covered |
| Cross-functional | 099 Approvals page and bulk approve; both in flight | US-11 | AC-54 | covered by the design approval; build waits for 099 on `main` (D-7). `[ASSUMPTION]` the worktree's `portal.js` row code (`apRowHtml`, `portal.js:8128`) is the 099 version |
| Cross-functional | Monthly request limit: a declined-then-re-raised fix counts again | none | none | **Surbhi's decision missing**: brief says "Ask". Behaviour is unchanged by this slice. OQ-3b below; **gap G-5** |
| Cross-functional | Payroll Final slip warning | none | none | Out in the brief, unchanged |
| Cross-functional | Export of requests | none | none | Out in the brief |
| Usage bias | Frontline worker, cheap phone, bad signal | US-3, US-7 | AC-11, AC-14, AC-38, AC-75 | covered |
| Usage bias | Hindi-first worker | none | none | Surbhi's decision (Q11, D-8): English only; strings go through `drT` |
| Usage bias | HR approves 40 at month end | US-11 | AC-54, AC-55 | covered (two presses of 20) |
| Usage bias | A manager who never opens Desk | US-1 | AC-2 | covered by "it is HR's"; portal toggle OQ-6 |
| Usage bias | Photo of nothing | none | none | Accepted by Surbhi 9 Dec; recorded, no AC |
| Psychology | "My word is not enough" (feels distrusted) | US-3 | AC-10 | covered ("Your company needs proof for this") |
| Psychology | Rubber stamp on Verified | US-10 | AC-48 to AC-50 | covered (server checks the view log); weekly sample not adopted (01b section 11, not in this slice) |
| Psychology | Manager sees a doctor's note | US-3, US-4 | AC-10, AC-13, AC-15 | covered (words) |
| Psychology | Employee asks the manager to raise it to avoid the upload | none | none | Accepted by the brief ("count it"); a count query, gap G-1 |
| Psychology | HR blamed for held pay | US-5 | AC-33 | covered |
| Added | Send button greyed with no reason | US-4 | AC-16 | covered |
| Added | Employee deletes their own proof after approval | none | none | gap G-3, OQ-5 |
| Added | A verify write that voids the held-day token | US-10 | AC-51 | covered |
| Added | New company blocked by the default-1 guard | US-2 | AC-9 | covered |
| Added | Portal Org Settings card still works | US-1 | AC-4 | covered |
| Added | Old request's row wording false when the switch is now on | US-6 | AC-34 | covered with my wording; OQ-3 |
| Added | Same-day replaced file cannot be re-verified | US-10 | AC-53 | covered; OQ-7 |
| Added | Two approvers press bulk at once | US-11 | AC-61 | covered |

### Gaps listed (items with no AC)

| # | Item | Reason | Owner |
|---|---|---|---|
| G-1 | Brief success measures; "employee asks manager to avoid upload" count | Count queries for the PM, not product behaviour | PM |
| G-2 | Brief kill criteria | Watch items | PM |
| G-3 | Employee deletes own proof (01c worry); OQ-5 | File delete rights not checked | security engineer |
| G-4 | OPS-3 backups include private files? | Not checked | DevOps |
| G-5 | Monthly limit and re-raised declined fix | Needs Surbhi's decision | Surbhi |
| G-6 | OPS-1 retention decision | Decision, not a test | Surbhi + counsel |

---

## 17 · Open questions

| # | Question | Owner | Blocks | My default meanwhile |
|---|---|---|---|---|
| OQ-1 | Retention: six months after leaving or five years from the last entry for a proof that moved pay? Switch the clean-up on, or write down that files are kept? (brief Q9, 01c Q1, OPS-1) | Surbhi + counsel | Push to `main`; any tenant switch-on. **Not the build** | Keep files; clean-up stays OFF; the amber line says so |
| OQ-2 | "Photo of the register" may show other workers (01c Q4). Say "your own line of the register"? | Surbhi (counsel) | Nothing | Agreed words stay |
| OQ-3 | The row for a request stamped 0 with no file says "(optional at this company)" in the prototype, which is false if the company has since switched proof on. My sentence is "No proof attached (not required for this request). Approve it one at a time." Yes? | Surbhi | Wording of one line | Use my sentence; prototype parity says any change needs her yes |
| OQ-3b | A declined-then-re-raised fix counts again against the monthly limit (brief "Ask") | Surbhi | Nothing; behaviour unchanged | Leave unchanged |
| OQ-4 | Bulk in the web request breaks the "over 2 s is a background job" budget line. Accept once the timing is measured? | Surbhi + DevOps | Part B sign-off | In the request; lower the cap if it misses 10 s |
| OQ-5 | Can an employee delete their own proof `File` after approval? (01c worry) | security engineer | Review, not build | Check before review |
| OQ-6 | Portal toggle for the two switches, since the Org Settings card already exists | Surbhi | Nothing | Desk only, as agreed |
| OQ-7 | Same-day replaced file cannot be re-verified until tomorrow (shared view log keeps one row per viewer per day) | Surbhi | Nothing | Accept; approve one at a time |
| OQ-8 | Can an employee edit a Waiting request in Desk so that it changes kind (ordinary to held), dodging the stamp? | engineer | Nothing known yet | Stamp stays as inserted |
| OQ-9 | Does Company keep a version history so "who changed the switch" is reconstructable? | engineer | Audit row in section 13 | Unknown |

None of these blocks the first day of work.

## 18 · Assumptions

- `[ASSUMPTION]` Field names are proposals; grep of the worktree found no clash.
- `[ASSUMPTION]` Frappe runs `before_insert` before `validate` and sets `owner` to the session user on insert (01c cites `frappe/model/document.py:804-808` for the second; the first is from my reading of Frappe's insert order, not opened today).
- `[ASSUMPTION]` Adding a Check column with default 1 fills existing Company rows; AC-5 decides.
- `[ASSUMPTION]` The 099 Approvals row code in this worktree is the one Part B builds on.
- `[ASSUMPTION]` Held-day approval is HR-only here (`not_yours_yet` and `punch_fix.before_submit`, both read).
- `[ASSUMPTION]` Wording marked in the ACs is mine and may be reworded by Surbhi; all other wording is from S1 to S6 or from existing code.
- Not read today: the `Alvoraa Photo Access Log` doctype JSON, `leave_rules.prepare_half_day_correction`, hrms hooks for Attendance Request, Company's `track_changes`.

---

## 19 · Definition of Ready check

Read against `.claude/context/definition-of-ready-done.md`. A tick means I can point at the place.

**The brief**

| Item | Result |
|---|---|
| One named user, one complete outcome | PASS (approver clears checked proof; employee attaches; HR switches) |
| Job in the user's own words | PASS (brief section 1) |
| Competitive analysis, labelled | PASS with caveat: search summaries, not trials; Darwinbox not checked |
| Kano class marked survey or proxy | PASS (proxy, brief section 9) |
| Persona enhancements decided | PASS (brief section 5, out of scope list) |
| WOW moment named | NOT CHECKED here (PM's section; not my artifact) |
| Out of scope written | PASS |
| User approved the brief | PASS (9 Dec 2026) |

**The design**

| Item | Result |
|---|---|
| Clickable prototype reviewed | PASS (agreed 9 Dec) |
| Feedback logged in `ux-learnings.md` | NOT CHECKED (UX designer's file) |
| Every state designed | PASS (01b section 4) |

**The requirements**

| Item | Result |
|---|---|
| `01c` written, numbered SEC and PRIV | PASS |
| `07` section 1 to 3 written, numbered OPS | PASS |
| Gap analysis, verified in source | PASS (section 1; files and lines cited; three things not opened are listed in Assumptions) |
| Epic and stories: personas, INVEST, sized, linked, "must not" | PASS (13 stories, 44 points; US-8 and US-12 are must-not) |
| Every story has at least one Given/When/Then AC with an oracle | PASS |
| **Traceability complete** | **FAIL, narrowly**: 6 items have no AC (G-1 to G-6): success measures and kill criteria (PM watch items), OPS-1 retention decision, OPS-3 backups, 01c employee-delete worry, monthly-limit scenario. Each has an owner. None is buildable; none blocks the first day |
| Permission matrix with negative cases | PASS (section 6; CXO row marked UNVERIFIED) |
| Edge cases listed | PASS (section 8) |
| NFR numbers specific | PASS (section 9; budget conflict flagged as OQ-4) |
| Migration stated | PASS (section 10; fill-on-migrate is inferred, proven only by AC-5) |
| Compliance sub-analysis present | PASS (section 14) |
| Every COMPLIANCE question has a human and what it blocks | PASS (OQ-1, OQ-2) |
| No prohibited capability | PASS |
| Existing Frappe app installed | N/A |
| Open questions have owners; none blocks day one | PASS |

**Result: READY to start build, with one honest failure.** The traceability box fails on the six items above. None is a test the build can run; two (OPS-1 retention and the monthly-limit scenario) need Surbhi. If she wants the box ticked, she decides each in one line. **More than two boxes failed? No (one fail, two not-checked that belong to other agents). Part A can start now. Part B waits for Part A and the 099 page on `main`.**

## Decisions after the spec (Surbhi, 9 Dec 2026: "yes use that wording, count it twice")
- OQ-3: the wording on a request with no proof is "No proof attached (not required for this request)." Approved.
- Monthly request limit (G-6): a fix that is declined and raised again counts again against the monthly limit, as it does today. No change to the limit code.

## Volume and review flow (Surbhi, 9 Dec 2026)
Context she gave: DTC has 500+ staff and 1 or 2 approvers, with at least 100 such requests a day.
- Bulk approve stays at **20 per press**, in the web request (her choice over 100-in-background).
- **New: "Verified, next" in the proof viewer** (her yes; changes prototype v1). Inside the viewer, two buttons: "Verified, next" marks this request's proof verified (same server rules as "Mark proof verified": viewed, may decide today, exactly one file) and opens the next request with proof on the Approvals page; "Skip" opens the next without marking. At the end of the list the viewer closes and says how many were marked. The existing "Mark proof verified" on the row stays.

## Decisions on 10 Dec 2026 (Surbhi: "Use \"Replace\", keep DTC switched on")

- **File button wording:** "Replace", not "Choose another". The built code already says "Replace" (`portal.js`, the proof tile), so nothing changes in code. Closes reviewer item m6.
- **DTC on release day (DevOps C1):** DTC's two proof switches stay ON when this reaches `main`, the same as every other company. No hand change after migrate. Staff must be told before the main release.
- Still open before `main`: OQ-1 retention (counsel), ALV-636, ALV-641.
