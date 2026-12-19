---
slice: 186-slip-notes-hidden
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-18
status: draft
inputs: [01-product-brief.md (approved 18 Dec, with "Her decisions on §12" and "Brief gate"), 01a-ux-opportunities.md, 01b-ux-design.md + prototype-v1/index.html (design agreed 18 Dec), 01c-security-privacy-requirements.md, 07-devops-inputs.md §1-3]
---

# Slice 186 — HR notes on a Salary Slip stay HR-only: functional spec (ALV-708)

**Risk tier: 1** (who can see what, pay data, personal data).

**What I read:** worktree `.claude/worktrees/186-slip-notes-hidden`, branch `slice/186-slip-notes-hidden`, HEAD `b4e3fe89b` (contains `origin/dev` `192c14f01`, per 01c). Files read this run: `advance_access.py` (lines 100-215), `hooks.py` (lines 141, 168-185, 679-681, 782-783, 820-821, 1161-1185), `recovery_limit.py` (lines 22, 60-90), `salary_slip_recovery.js` (all 27 lines), `payroll_slip.py` (448-465), `held_day.py` (687-709), `hrms/hrms/alvoraa_hr_core/access.py` (lines 20-30, 238-258), the prototype's HR/employee blocks.
**What I did not read:** Frappe's own source. I may not touch a bench. **Every Frappe 16.35 behaviour below is quoted from 01c**, where the security engineer read it in container `a176-bench` (Frappe 16.35.0, commit `012667b9`). Labels: **proven** = I read it in the repo this run · **per 01c** = proven there in Frappe source, I did not re-read it · **inferred** · **not checked**.
**[PROVE FIRST]** marks an acceptance criterion that rests on Frappe behaviour that 01c labels inferred or "proven in code, not run". The engineer writes that test, shows it **fail** on the unguarded code, then builds the guard. Commit before the first run.

## 1. The answer first

**Bad news first.** An employee can read HR's notes on their own Salary Slip today, through at least seven doors, not the four in the brief (01c §4). Three of the seven were not in the brief: a second timeline reader (`get_activity_timeline`), a live push of the full note text, and the document-follow digest e-mail. Also today, a **Website Manager or a System Manager with no HR role can list every slip note of every employee** by API (per 01c; not run). Production has 0 notes (given, 17 Dec), so nothing has leaked. **The first note will be written on DTC's first payroll or Grace's first held day.** Ship before then.

**What this spec asks for, in one paragraph.** One server rule — "HR access in scope" — decides who may see a Salary Slip's timeline (every row type, change history, the `_comments` copy). Every door calls that one rule. HR in scope sees what they see today plus one grey hint line under the comment box. Everyone else sees the slip's figures and no Activity area at all. No new DocType, field, setting, screen, file or data step.

**Recommendation:** build it as specced. Cost: **M** overall (about 7 doors, one rule, one tested hint). Rung on the cost ladder: **Extend** (existing hook functions, whitelisted-method overrides, one existing JS file). Configuration was rejected because nothing in DocPerm hides one Comment from a person who can read the slip (brief §5, inferred).

## 2. Cross-module reach

| App | Touched? | How |
|---|---|---|
| `alvoraa_portal` | **Yes** | `advance_access.py` (extend the four Comment/Version hook functions), `recovery_limit.py` (new HR-only flag beside `slip_onload`), `salary_slip_recovery.js`, `hooks.py` (extend existing dicts only), new tests |
| `hrms` | Read only | `alvoraa_hr_core/access.py` `HR_ROLES` and `permitted_companies` are reused, not changed |
| `frappe` | Wrapped, not edited | Timeline readers, realtime room check, follow record are wrapped or guarded from our app. No core edit (kill criterion in the brief) |
| `erpnext`, `alvoraa_goals`, `alvox_compensation` | Not expected | Not grepped for callers of the timeline readers; the engineer greps at strategy |

HRMS domains: **payroll** (Salary Slip), **attendance** (the held-day note originates there, `held_day.py`), **loans** (Employee Advance shares the Comment hook functions, `advance_access.py`). Leaves, appraisals, goals, compensation, org structure, learning: not touched.

## 3. Gap analysis

| # | Requirement | What exists today (read) | Verdict | Cost |
|---|---|---|---|---|
| G1 | Slip notes hidden from non-HR on **Desk form** (`getdoc`, `get_docinfo`) | The Employee Advance Comment hook does not govern these: they read comments with `frappe.get_all`, which skips permission hooks (per 01c, `load.py` 139-173, 241-251; **proven in code, not run**). No override exists for these methods in our `hooks.py` `override_whitelisted_methods` (proven: lines 1161-1185 have none) | **Extend**: wrap the methods | M |
| G2 | The second reader `get_activity_timeline` + `get_more_*` | Whitelisted, checks only `read` (per 01c, `activity.py`). No override today (proven) | **Extend**: wrap | S |
| G3 | The `_comments` copy | A column on the slip row, first 97 characters of each Comment (per 01c, `comment.py` 118-150). Nothing in our code touches it (grep `_comments` in `hrms/alvoraa_hr_core` and `hr_api.py`: only `add_comment` calls, proven) | **Extend**: choose mechanism at strategy (§9, D-6) | M |
| G4 | `/api/resource/Comment` and `/Version` lists | `comment_query_conditions`, `comment_has_permission`, `version_query_conditions`, `version_has_permission` exist and narrow **Employee Advance only** (proven, `advance_access.py` 158-200; hook keys at `hooks.py` 782-783, 820-821) | **Extend** the same four functions. Never a second hook key | S |
| G5 | Live push of note text | Per 01c: the whole Comment goes to the doc's room; any `read` holder may join (`comment.py` 84-104, `realtime.py` 119-121). No override today (grep `realtime` in `hooks.py`: none, proven) | **Extend**: refuse the room to non-HR on Salary Slip | S |
| G6 | Document Follow digest | Per 01c `document_follow.py` 62, 207-246. No hook on Document Follow in our `hooks.py` (grep: none, proven) | **Extend**: one `validate` guard | S |
| G7 | HR hint line, Activity absent for others | `salary_slip_recovery.js` draws only the over-limit banner from `frm.doc.__onload.alvoraa_recovery` (proven). `slip_onload` returns early for cancelled and for non-HR, and sets nothing when not over limit (proven, `recovery_limit.py` 76-89). It uses `recovery_limit.HR_ROLES`, which **includes System Manager** (proven, line 22) | **Extend**: a second, separate flag set by the new rule. Do not reuse `slip_onload`'s role check | S |
| G8 | One definition of "HR in scope" | Two exist: `recovery_limit.HR_ROLES` (with System Manager) and `access.HR_ROLES` (HR Manager, HR User only, proven `access.py` 26). `advance_access._hr_companies` accepts **HR Manager only** (proven, lines 103-107) | **Extend**: one new function on `access.HR_ROLES` + `permitted_companies`. Do **not** reuse `_hr_companies` (it would refuse HR User) | S |
| G9 | Clearing patch for old notes | 0 notes in production (given) | **Drop** | n/a |
| G10 | Refuse employee comments on their own slip (UX-5) | `add_comment` needs only `read` (per 01c). The system's own held-day note is written by non-HR sessions (`held_day.refresh_draft_slip`, proven lines 687-701) | **Drop** (R3). A blunt rule would break the held-day note | n/a |
| G11 | Refuse @mentions of non-HR users in a note | HR's deliberate act | **Drop** (R2) | n/a |
| G12 | Hindi hint, `aria-describedby`, rights console, "no comment leaks anywhere" scanner | Not asked | **Drop** | n/a |
| G13 | Employee Advance form-path fix | No leak under Advance's own rule (per 01c §9, inferred) | **Drop** (no ticket) | n/a |

**Single source of truth.** The Comment and Version rows are the record. `_comments` is a copy and must never be more visible than the rows.

## 4. Personas and who the spec is written for

CXO (all companies; sees notes only if the login also has HR role and scope), HR Manager / HR User (their companies), Employee (own slip, no notes). Also: line manager (no slip read today), frontline employee on a phone (uses the ESS Pay screen only), System Manager without HR role (support/IT), Website Manager, and a tenant-made payroll role.

## 5. Process flow

Plain words, first.

1. HR opens a draft slip for Meera Nair, writes a note on a held day, presses Comment. The note is saved on the slip (as today).
2. When a slip is saved with a held day, the system also writes its own note ("N day(s) are held ... neither paid nor deducted until ... HR approves it", `payroll_slip.py` 448-465). This can happen from a non-HR session (machine account).
3. Anyone opens that slip, or calls an API that returns its notes or history.
4. The server asks one question: **may this person read this slip's notes? (HR access in scope)**.
5. Yes: they get the notes, history, hint line and comment box as today. No: they get the slip's figures and an **empty** timeline. No hint. No error. No wording that says anything was hidden.
6. If anything goes wrong while the server decides (no employee on the slip, an error): the answer is **no**, and nobody sees an error page.
7. An advance request instead of a slip: works exactly as before.

```mermaid
flowchart TD
  A[Someone asks for a Salary Slip's notes, history, comment count, live updates or follow] --> B{Can they read the slip itself? Frappe's own check}
  B -->|No| C[Refused as today, names no person or amount]
  B -->|Yes| D{Administrator?}
  D -->|Yes| H[Notes and history shown]
  D -->|No| E{Holds HR Manager or HR User, and the slip's company is theirs?}
  E -->|No: System Manager with no HR role, Website Manager, payroll role, manager, employee| N[Empty timeline, no hint, no Activity area]
  E -->|Yes| F{Is it their own slip? Or are they a leaver: no Active Employee record?}
  F -->|Yes| N
  F -->|No| H
  A -.->|any error or missing data| N
```

## 6. Epic and user stories

**Epic E186: a Salary Slip's notes and history are readable only by HR in scope.** Size total: **31 points** (5+5+3+3+2+2+3+2+2+2+2).

Seen from the stories, "must not" stories are US-2 to US-6 and US-9.

| ID | Story | Pts | INVEST note |
|---|---|---|---|
| **US-1** | *As the* **HR Manager** *I want* one rule to decide who is "HR in scope" *so that* every door and the hint agree. | 5 | Foundation; each door story tests it through its own door. Valuable only with US-2 to 6, accepted as a foundation |
| **US-2** | *As an* **Employee** *I must not* receive notes, change history, e-mails, assignments, shares, views or milestones of my own slip from the Desk form or the activity readers *so that* HR's working words never reach me. | 5 | |
| **US-3** | *As an* **Employee** *I must not* receive the `_comments` copy of a note in any slip read *so that* the first 97 characters do not leak. | 3 | |
| **US-4** | *As* **System Manager (no HR role) or Website Manager** *I must not* list slip notes or slip change history by API *so that* an over-scoped colleague cannot read every employee's notes. And *as an* **Employee Advance owner** *I want* the advance rule unchanged. | 3 | |
| **US-5** | *As an* **Employee** with my slip open in Desk *I must not* receive HR's note the moment it is written (live push). | 2 | |
| **US-6** | *As an* **Employee** with Desk access *I must not* be able to follow my own slip *so that* no digest e-mails me a note. | 2 | |
| **US-7** | *As an* **HR Manager** *I want to read, on the slip, who can see my note* so that I write what is true; *as an* **Employee** *I want* no empty Activity box *so that* I am not told hidden notes exist. | 3 | Server decides, browser draws |
| **US-8** | *As an* **HR Manager / HR User in scope** *I want* to read and write notes exactly as now, and the system's held-day note still posted *so that* the record stays whole. | 2 | The main regression risk |
| **US-9** | *As an* **Employee** *I want* my slip figures, the ESS Pay screen and payslip PDF unchanged; *as a* **line manager** *I must not* gain or lose anything. | 2 | |
| **US-10** | *As the* **HR Manager** *I want* a guard fault to hide, never to break the Desk timeline; *as the* **security engineer** *I want* refusals to name nothing. | 2 | |
| **US-11** | *As* **Surbhi** *I want* the release checks (read-only counts, read-back on dev as an employee, rollback tag) done and written down, *so that* a green run is not mistaken for a landing. | 2 | Release work, not code; keep as one story |

No story is above 5.

### YouTrack-ready table (not created by me)

| Summary | Description | Persona | Pts | ACs | Requirements |
|---|---|---|---|---|---|
| One "HR in scope" rule | Server function; fail closed; uses `access.HR_ROLES` and `permitted_companies`; refuses own slip and leavers | HR Manager | 5 | AC-1 to AC-10 | SEC-1 |
| Timeline doors return nothing to non-HR | Wrap `getdoc`, `get_docinfo`, `get_activity_timeline`, `get_more_email_activities`, `get_more_milestone_activities` for Salary Slip | Employee | 5 | AC-11 to AC-18 | SEC-2, OPS-1, OPS-10, OPS-12 |
| `_comments` never reaches non-HR | Mechanism per D-6 | Employee | 3 | AC-19 to AC-22 | SEC-3, OPS-2, OPS-15 |
| Comment and Version list guard for slips | Extend the four existing functions; Advance unchanged | System Manager / Website Manager | 3 | AC-23 to AC-29 | SEC-4, OPS-3, OPS-14 |
| No live push to non-HR | Realtime room check | Employee | 2 | AC-30 to AC-32 | SEC-5 |
| No follow of a slip by non-HR | Guard on Document Follow | Employee | 2 | AC-33 to AC-35 | SEC-6 |
| HR hint and absent Activity | Server flag in `onload`; JS draws | HR Manager, Employee | 3 | AC-36 to AC-41 | SEC-8, OPS-7, OPS-8, OPS-9, OPS-25 |
| HR unchanged | Read, write, held-day note posted | HR Manager | 2 | AC-42 to AC-44 | OPS-13 |
| Employee unchanged | Figures, ESS Pay, PDF, refusals | Employee, Line manager | 2 | AC-45 to AC-48 | PRIV-2, OPS-19 |
| Fail closed and quiet | Guard faults and log content | HR Manager | 2 | AC-49 to AC-51 | OPS-24, PRIV-1 |
| Release checks | Counts, read-back, tag, rollback | Surbhi | 2 | AC-52 to AC-57 | OPS-11, OPS-16 to OPS-22, SEC-7 |

## 7. Data model

**No new DocType, field, child table, setting or fixture. No `depends_on`.** Why no field: the slice removes sight; the decision is derived from fields that exist.

Existing fields the rule reads (to be confirmed by the engineer against the 16.35 site; I read none of these in a DocType JSON this run — **not checked**): `Salary Slip.employee`, `Salary Slip.company`, `Employee.user_id`, `Employee.status`, `Comment.reference_doctype`, `Comment.reference_name`, `Version.ref_doctype`, `Version.docname` (the last two proven as used in `advance_access.py` 158-200).

Existing hooks the work extends (proven by grep this run): `hooks.py` `permission_query_conditions` and `has_permission` keys `"Comment"` and `"Version"` (lines 782-783, 820-821); `doc_events["Salary Slip"]["onload"]` (a single string today, line 177; becomes a list if the new flag is a second function — engineer's call); `override_whitelisted_methods` (one dict, line 1161). `doc_events["Comment"]["validate"]` stays `alvoraa_portal.grooming.refuse_side_record` (line 679-681).

## 8. States and transitions

**No workflow, no new status, nothing reversible to describe.** A note is created, lives and dies with the slip as today. What changes is only who can see it, decided at read time. Nothing is stored. (Terminal state: deletion of the slip deletes notes and Versions, per 01c.)

## 9. Permission and visibility matrix

"In scope" means the SEC-1 rule (§10). Rows are the people; columns are what each may see or do for **a slip whose company is theirs and which is not their own**, unless the row says otherwise.

| Person | Open the slip | Notes, history, other timeline rows (all types) | `_comments` value | Hint line | Activity area drawn | Join live room | Follow | Write a note |
|---|---|---|---|---|---|---|---|---|
| Administrator | Yes | **Yes** | Yes | Yes | Yes | Yes | Yes | Yes |
| HR Manager, in scope | Yes | **Yes** | Yes (or no copy, D-6) | **Yes** | Yes | Yes | Yes | Yes |
| HR User, in scope | Yes | **Yes** | same | **Yes** | Yes | Yes | Yes | Yes |
| HR person, branch-limited, another branch's slip | Refused by Frappe (inferred; test) | No | No | No | n/a | No | No | No |
| HR person on **their own** slip (default D-5) | Yes (own) | **No** | No | No | **No** | No | No | API only (R3) |
| HR person whose Employee record is Left (login still on) | Frappe's own rule (W1) | **No** | No | No | No | No | No | n/a |
| System Manager **with** an HR role, company in scope | Yes | **Yes** | Yes | Yes | Yes | Yes | Yes | Yes |
| System Manager **without** an HR role | Own slip only | **No (change for admins/support, D-3)** | No | No | No | No | No | n/a |
| Website Manager | Not by stock rights | **No** | No | No | n/a | No | No | n/a |
| Tenant-made payroll role with slip read (not HR) | Yes | **No** (D-4 / Q4) | No | No | No | No | No | n/a |
| Employee, own slip | Yes | **No** | **No** | **No** | **No (absent)** | **No** | **No** | API only (R3, unchanged, not blocked) |
| Employee, another employee's slip | Refused as today; names no person or amount | No | No | n/a | n/a | No | No | No |
| Line manager (no HR role) | No (inferred; `manager_scope.py` docstring; test) | No | No | n/a | n/a | No | No | No |
| Loan Approver on an **advance** | Unchanged (D-7) | Unchanged | n/a | n/a | n/a | Unchanged | Unchanged | Unchanged |
| Guest | No | No | No | n/a | n/a | No | No | No |

**Row-level rules:** own record (employee), own company (HR), own branch (Frappe's Branch User Permission, unchanged). **CXO** is covered by the System Manager and Administrator rows: a CXO sees notes only if their login also holds HR Manager or HR User (a scope change from today for any CXO who is System Manager only; part of D-3).

**Negative cases, stated plainly: who must NOT see a slip's notes or history.** The employee the slip is about. A line manager. A colleague. Another company's HR. A System Manager or Website Manager with no HR role. A tenant-made payroll role. An HR person on their own slip. A leaver. A branch-limited HR person on another branch. Guests.

**Who can write.** HR in scope, as today. The system writes the held-day note as the machine account with `ignore_permissions`; that must keep working (AC-43).

## 10. The rule: "HR access in scope" (SEC-1)

A user may read a slip's notes and history only if **all** hold. Missing information means no.

1. They can read the slip itself (Frappe's own check).
2. They are **Administrator**, **or** they hold **HR Manager or HR User** (`access.HR_ROLES`, proven) **and** the slip's company is in `access.permitted_companies(user)` (proven, lines 238-258: System Manager gets every company, HR gets their User Permission companies or their own Employee's company).
3. The slip's `employee` is not an Employee whose `user_id` is theirs.
4. If the user has any Employee record, at least one is **Active**.

Not reused: `recovery_limit.HR_ROLES` (includes System Manager) and `advance_access._hr_companies` (HR Manager only).

## 11. Acceptance criteria

Every AC is a real request and a real read of the raw reply, not a look at a page, unless marked **Manual**. Each is shown failing on unguarded code first (SEC-7, OPS-10, OPS-12). **Fixture:** a slip that really carries (a) the system's held-day note written by `post_slip_notes`, (b) one note typed by an HR user, (c) one Version row from an after-submit edit (ALV-487, change tracking on), (d) one assignment and one share. Used by AC-11 onward. Test users: an employee who owns the slip, HR Manager in scope, HR User in scope, HR out of company, branch-limited HR, System Manager with and without an HR role, Website Manager, a line manager, a Left-HR person.

### US-1 The rule

| AC | Given / When / Then |
|---|---|
| AC-1 | **Given** an HR Manager in scope **when** the rule is asked about another employee's slip **then** yes. |
| AC-2 | **Given** an HR User in scope **then** yes. (Advance's own check would say no; the slip rule must not reuse it.) |
| AC-3 | **Given** Administrator **then** yes. |
| AC-4 | **Given** a System Manager who also holds HR Manager **then** yes; **given** a System Manager with no HR role **then** no. |
| AC-5 | **Given** the employee the slip is about **then** no. |
| AC-6 | **Given** an HR Manager asking about the slip whose `employee` has `user_id` equal to theirs **then** no. |
| AC-7 | **Given** an HR person whose every Employee record has status Left **then** no. **Given** an HR person with no Employee record at all **then** the answer follows points 1-3 (yes if in scope). |
| AC-8 | **Given** an HR person whose company permission does not include the slip's company, or branch-limited away from the slip **then** no. [PROVE FIRST — that Frappe refuses the branch case is inferred in 01c.] |
| AC-9 | **Given** a Website Manager, or a tenant-made role with read on Salary Slip, **then** no. |
| AC-10 | **Given** a slip with no employee or no company, or the lookup raising an exception **then** no, and nothing is raised to the caller. |

### US-2 Timeline doors (SEC-2)

| AC | Given / When / Then |
|---|---|
| AC-11 | **Given** the fixture **when** the employee calls `frappe.desk.form.load.getdoc` for their own slip **then** the reply has the slip's figures, `docinfo.comments` has no row, `docinfo.versions` has no row, and the strings of both notes and the Version `data` appear nowhere in the raw body. |
| AC-12 | **When** the employee calls `get_docinfo` with `doctype` and `name` **then** no timeline row of any type comes back. |
| AC-13 | **When** the employee calls `get_docinfo` with `doc` sent as a JSON object instead **then** no timeline comes back. [PROVE FIRST] |
| AC-14 | **When** the employee calls `get_activity_timeline`, `get_more_email_activities` and `get_more_milestone_activities` for the slip **then** none returns a note, Version, e-mail, assignment, share, view or milestone. [PROVE FIRST: 01c proved the code path, not a run.] |
| AC-15 | **Positive control.** **When** HR Manager in scope makes the same calls **then** both notes and the Version row are present. |
| AC-16 | **Other doctypes unchanged.** **Given** a Leave Application the employee owns, with a comment **then** getdoc still returns that comment. |
| AC-17 | **Positive control for "empty set".** **Given** a fresh slip saved with a held day **then** the held-day note exists as a Comment row (so AC-11 is not hiding an empty set). |
| AC-18 | **Given** the assignment and the share in the fixture **then** the employee's reply carries neither (all row types, D-4). [PROVE FIRST] |

### US-3 `_comments` (SEC-3)

| AC | Given / When / Then |
|---|---|
| AC-19 | **Given** the fixture **when** the employee requests the slip through `/api/resource/Salary Slip/<own>`, `frappe.client.get`, `frappe.client.get_list` with `fields=["_comments"]`, reportview `get` and the export **then** the first words of both notes appear in none of them. |
| AC-20 | **Positive control.** **Then** HR in scope still reads both notes in the Activity reply (AC-15). If D-6 keeps the copy (blank on read) **then** HR also gets `_comments` in the list; if D-6 stops keeping it **then** the engineer records at the strategy gate that the HR list loses its comment count, and Surbhi has accepted that. |
| AC-21 | **Query count.** **Given** 20 and then 200 slips **then** `getdoc` and the slip list run the same number of queries for an employee and for HR (no query inside a loop). Record the number in the test. |
| AC-22 | **Only if D-6 stops keeping the copy.** **Given** a draft slip with a note **when** it is deleted **then** the Deleted Document row's `data` holds no note text. And: a Comment or Communication written on a slip leaves `_comments` empty after the whole save, not just before Frappe's own write. [PROVE FIRST — the order of the two writes is not checked.] |

### US-4 Lists and the Advance rule (SEC-4)

| AC | Given / When / Then |
|---|---|
| AC-23 | **When** a Website Manager lists `/api/resource/Comment` and `/api/resource/Version` filtered to Salary Slip **then** 0 rows. |
| AC-24 | Same as a System Manager with no HR role **then** 0 rows. |
| AC-25 | Same as a System Manager with HR Manager, slip in scope **then** the note rows come back. |
| AC-26 | **Advance unchanged.** `test_advance_access_095.py` passes with no edit. Plus one new case: a slip note never appears in a user's advance listing, and an Employee Advance comment is not made visible or hidden differently by the slip rule. |
| AC-27 | **Hooks.** The loaded `hooks` module has exactly one value each for `permission_query_conditions["Comment"]`, `permission_query_conditions["Version"]`, `has_permission["Comment"]`, `has_permission["Version"]`; `doc_events["Comment"]["validate"]` is still `alvoraa_portal.grooming.refuse_side_record`; a short AST count finds no second `"Comment"` literal key in the same dict. (Our integrity script has no duplicate-key check, proven by grep in `07` §3.) |
| AC-28 | **One row by name.** **When** the employee opens `/api/resource/Comment/<the note's name>` or `/api/resource/Version/<name>` **then** a plain refusal that names no person or amount. |
| AC-29 | **Comments on other doctypes unaffected.** A Website Manager still lists comments on a ToDo exactly as before. |

### US-5 Live push (SEC-5)

| AC | Given / When / Then |
|---|---|
| AC-30 | **When** the employee calls `frappe.realtime.has_permission` for their own slip **then** refused or false. [PROVE FIRST: 01c: "proven in code, not run".] |
| AC-31 | **Positive control.** Same call as HR in scope **then** true. |
| AC-32 | Same call as the owner of an Employee Advance, for that advance **then** true, as today. |

A full socket test is not required (01c). The room check is the control. The push when a note is written is **not tested end to end**; labelled not checked.

### US-6 Follow (SEC-6)

| AC | Given / When / Then |
|---|---|
| AC-33 | **Given** an employee with the Desk User role **when** they follow their own slip **then** no Document Follow row exists afterwards and any message names no person or amount. [PROVE FIRST: that a `validate` rule still runs when Frappe saves with `ignore_permissions` is inferred.] |
| AC-34 | **Positive control.** HR in scope follows the slip **then** a row exists. |
| AC-35 | **Pre-release.** The count of Document Follow rows on Salary Slip is 0 on every site. If not, back to Surbhi before deploy; no data step without her word. |

### US-7 Hint and absent Activity (SEC-8, UX §12)

| AC | Given / When / Then |
|---|---|
| AC-36 | **Given** HR in scope **when** they open a draft, a submitted and a cancelled slip **then** `docs[0].__onload` carries the flag and the wording "Notes here are visible to HR only. The employee cannot see them." on all three. |
| AC-37 | **Manual (dev, as HR).** The same line shows on the slip directly under the comment box, grey, 12 px, in the same view, once, on all three statuses. Prototype screen A. |
| AC-38 | **Given** the employee, or any person failing the rule **then** the `getdoc` reply has neither the flag nor the wording; and a text search for "visible to HR only" in `salary_slip_recovery.js` finds nothing. |
| AC-39 | **Manual (dev, as the employee, own slip).** No Activity heading, no comment box, no entries, no hint; slip figures are as before. Prototype screen B. **No frame, even briefly**, shows the heading or an empty box (record by screen capture during load, throttled). [PROVE FIRST on the running 16.35 form: UX-3 says "absent" costs extra JS and is inferred. **If it is not cheap, stop at the strategy gate and return to Surbhi with the fallback (heading plus "Nothing to show here.")**; do not take it silently.] |
| AC-40 | **Default is hidden.** **Given** a missing flag **then** the JS hides the Activity area. |
| AC-41 | **Slice 181 still works.** **Given** an over-limit slip **when** HR opens it **then** the orange banner shows as before and the hint shows too; the existing recovery-limit test passes unchanged. The JS holds no role rule of its own. |

### US-8 HR unchanged

| AC | Given / When / Then |
|---|---|
| AC-42 | **When** HR in scope types a note and presses Comment **then** it is saved and shown in the timeline. |
| AC-43 | **When** a non-HR session (machine account) re-saves a draft slip with a held day through `held_day.refresh_draft_slip` **then** the held-day note is still posted as a Comment row. |
| AC-44 | **Given** a branch-limited HR User **then** they read the note on an in-branch slip. |

### US-9 Employee and manager unchanged

| AC | Given / When / Then |
|---|---|
| AC-45 | **Given** a slip with a note **when** the employee opens it in Desk **then** gross, deductions and net pay match the figures captured **before** the change. |
| AC-46 | `hr_api.get_payslip` and the payslip PDF for that slip return the same body before and after (note text absent in both, figures equal). |
| AC-47 | **When** the employee opens another employee's slip by URL or `frappe.client.get` **then** a plain not-permitted or not-found reply naming no person or amount. |
| AC-48 | **When** a line manager (no HR role) requests their report's slip, its timeline, and `/api/resource/Comment` for it **then** refused or empty on each. [PROVE FIRST — inferred.] |

### US-10 Fail closed and quiet

| AC | Given / When / Then |
|---|---|
| AC-49 | **Given** the rule's employee lookup raises **when** a non-HR user loads the slip **then** the timeline is empty and no error shows. |
| AC-50 | **Given** the same fault **when** HR loads the slip **then** no exception reaches the browser; the timeline is empty (fail closed); an Error Log row names the slip only. Desk timelines on other doctypes still load (OPS-24). |
| AC-51 | Any new log call carries no `content`, `data` or `employee_name` argument (a grep test). No new field, table, cache or log holds a note. |

### US-11 Release checks

| AC | Given / When / Then |
|---|---|
| AC-52 | **Before release, read-only, per production site, with Surbhi's go-ahead:** (a) slips with non-empty `_comments`; (b) Document Follow rows on Salary Slip; (c) holders of Website Manager and of System Manager with no HR role; (d) every role with read on Salary Slip, Comment or Version; (e) tenant-made Print Formats for Salary Slip [added by me, from W2 and brief Q5]. Results written in the release note. If (a) or (b) is not 0, back to Surbhi. |
| AC-53 | **After the dev deploy, as a real employee** on a slip holding a note, the raw `getdoc` reply: `comments` empty, `versions` holds none of HR's edits, `_comments` empty, no hint wording or flag, note's first words absent. As HR: all present. Tenant, image tag and time written down (OPS-17). |
| AC-54 | On dev, as that employee, another employee's slip and an own Employee Advance comment behave as before (OPS-19). |
| AC-55 | Every app container reports the same image tag; the new lines are in the container's `salary_slip_recovery.js` and `advance_access.py`; AC-53 passes (OPS-18). |
| AC-56 | `getdoc` timed on the local bench before and after as HR, both numbers recorded with date and bench name. Budget to quote: Desk HR view p95 <= 1.5 s, API p95 <= 500 ms (`nfr-budget.md`, per 07). |
| AC-57 | The release note names the previous image tag and confirms it exists in the package the stack pulls from; confirms no payroll run or Deploy was in progress (`gh run list`); and that this ships **before** DTC's first payroll or Grace's held days. Deploy steps (restart then `clear-cache`) are for Surbhi to approve; none is run by the spec. |

## 12. Edge cases that can happen

| Case | Expected |
|---|---|
| Employee moves manager or leaves mid-month | Rule uses "own slip" and HR scope, not manager. A leaver's old slip stays hidden (AC-5). |
| Person is manager and HR | HR rule applies; sees notes (AC-1). |
| Person is HR and has a second, Active Employee record | Point 3 refuses only if the slip's employee is one of their records; point 4 needs one Active record. |
| HR User, not HR Manager | Sees notes (AC-2). |
| Branch-limited HR | Sees only their branch's slips (AC-44), no others (AC-8). |
| Slip cancelled, amended | Hint shows for HR on cancelled (AC-36). An amended slip is a new slip and carries its own notes; nothing copies a note. |
| Slip with no employee | Hidden for everyone but Administrator (AC-10). |
| Slip row already holds a `_comments` value | Production: 0 (AC-52a). Dev/demo may hold some; D-6 mechanism must cover or the count must be 0. |
| Draft slip deleted | Notes and Versions go with it. The Deleted Document copy of `_comments`: AC-22 if D-6 stops the copy; otherwise W3 (not checked on dev/demo). |
| Two HR users comment at once | Frappe's own behaviour; unchanged. |
| Bulk: payroll register of about 2,000 slips | No per-row query (AC-21). |
| Employee posts a comment on own slip by API | Allowed today, not blocked (R3). HR sees a line under the employee's real user id. Not an AC on purpose. |
| HR @mentions a non-HR System User in a note | That person is e-mailed the text by Frappe (R2). Accepted; the hint is then not true for that note. |
| Time zones, DST, half-days, holidays, carry-forward, multi-company beyond HR scope | Not relevant: nothing here reads a date or a number. |

## 13. Non-functional

| Item | Number |
|---|---|
| Record volume | One lookup per request; up to 2,000 slips on the largest register (estimate) |
| List/page | Slip list unchanged. No new page size |
| Worst-case query | A slip list as HR: **same query count for 20 and 200 slips** (AC-21) |
| Response time | Whitelisted API p95 <= 500 ms; Desk HR view p95 <= 1.5 s (per 07 §3 from `nfr-budget.md`; **not measured**, AC-56 measures once) |
| Background jobs | None. No queue, no worker |
| Retention | Unchanged: notes and Versions die with the slip. `_comments` copy lives on the slip row (and in a Deleted Document row, W3) |
| Personal/sensitive data | Notes, Versions, `_comments` are pay-related personal data (01c §2). No new store |
| Security | Server-side only; hiding in JS is cosmetic (OPS-9) |

## 14. Data migration / backfill

**Nothing.** No migrate, no patch, no field, no fixture. No clearing patch (OPS-4). Rollback: redeploy the previous image tag (AC-57); nothing to undo. If AC-52 (a) or (b) is not 0 on a site, that is a stop, not a patch: Surbhi decides.

## 15. Notifications and messages

| Message | Trigger | Recipient | Copy | Must never leak |
|---|---|---|---|---|
| HR hint line | HR in scope opens a slip | HR (browser) | "Notes here are visible to HR only. The employee cannot see them." (agreed, 01b §3) | Never in the shared JS and never in a non-HR reply (AC-38) |
| Follow refused | Non-HR follows a slip | That person | Frappe's plain not-permitted wording; names no person or amount | Slip owner, amount, note |
| Refusal of another's slip | Opening someone else's slip | That person | Frappe's own page | Same |
| Any new e-mail or notification | None | n/a | n/a | n/a |

Employee side "Activity absent": no copy at all (D-B). The "Nothing to show here." fallback is **not specced**; it comes back to Surbhi only if AC-39 shows "absent" is not cheap.

## 16. Localisation and accessibility

The hint is sent by the server and wrapped in `_()` so it can be translated; Hindi wording is machine-drafted in 01b and **not part of this slice**. No date or number formats are added. The hint is plain text in the page flow (readable by a screen reader, 12 px, words not colour). Frontline phone user: nothing changes on the ESS Pay screen (AC-46).

## 17. Audit and traceability of the system

Nothing new is recorded. Notes and Versions remain the audit of what HR did and what changed. Read refusals on empty-timeline reads are **not** logged (01c PRIV-1), and Frappe logs no timeline reads, so a year later it cannot be shown who read a note: that is why proof is by test, not by log. Any log call added carries user id, slip name and rule only (AC-51).

## 18. Compliance-impact sub-analysis

*I am not a lawyer. Nothing here is a legal ruling.*

**1 · Data touched**

| Object | Class | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Comment rows on a slip (HR note, system held-day note) | sensitive (pay-related) | HR's working record | Not recorded in 01c; employment processing (maybe s.7(i)), open | No |
| Version rows on a slip | sensitive | Audit of after-submit edits | Same | No |
| `_comments` copy | sensitive | List comment count | Same | No |
| Communication on a slip | internal/sensitive | Correspondence | Same | No |
| Hint wording | public | Tell HR who reads the note | n/a | No |

**2 · Obligations engaged**

| Obligation | Source | What the slice must do | Feature |
|---|---|---|---|
| Reasonable security safeguards (DPDP s.8(5)); access controls (Rules 2025, Rule 6(1)(b)) | `security-compliance-baseline.md` §2 via 01c §6 (mirror site, not gazette; in force 13 May 2027 in most sources) | Limit HR's notes to those who need them | US-1 to US-6 |
| Right to a summary of data (s.11) | 01c §6, counsel question C1 | Hiding is not refusing a request; open | None (C1 blocks nothing here) |
| Breach if staff logins can read it even unlogged (counsel, relayed 1 Nov, not in writing) | Memory via 01c | Ship before the first note | AC-57 |

`compliance-feature-map.md`: **not read this run** (brief and 01c cite no entry for this slice). The engineer or reviewer should check that no existing entry already covers it.

**3 · Visibility delta.** **More visible: nobody.** **Less visible:** the employee (own slip); line manager (none today); System Manager and Website Manager with no HR role (notes today, none after, D-3); the HR person on their own slip (D-5); leaver HR (point 4). **Negative cases** are the list in §9.

**4 · Decision automation.** None. The rule decides who may read, not any decision about a person. The held-day note is existing text, not a decision.

**5 · Retention and deletion.** Nothing changes. Notes, Versions and `_comments` live and die with the slip. Whether an erasure request would delete them is not decided here (C1 and the slip-purge gap, 01c §2).

**6 · Open compliance questions**

| Question | Who decides | Blocks |
|---|---|---|
| C1: must a formal data request include HR's notes and the edit history? Does s.11 apply where the basis is s.7(i)? | Counsel via Surbhi | Nothing here; shapes a future rights console |
| Is a pre-release leak of a note reportable by the employer? | Counsel | Release timing only |

**7 · AI.** None. No prohibition triggered.

## 19. Decisions for Surbhi

Each is **in by default** as shown. Flip any before build; reply with the row number.

| # | Decision | Default used in this spec | If you flip it | Cost of flipping |
|---|---|---|---|---|
| D-1 | **SEC-5, live push** of new note text (the brief had put realtime out) | **In** (US-5) | The employee with their slip open in Desk keeps receiving HR's note the moment it is written | Drop US-5 (2 pts); a named, dated acceptance of the gap is required |
| D-2 | **SEC-6, document-follow digest e-mails** | **In** (US-6) | An employee who follows their own slip is e-mailed note text and Version changes (e-mail muted on production, **not checked today**) | Drop US-6 (2 pts); written acceptance needed |
| D-3 | **"HR access in scope" refuses a System Manager or Website Manager who holds no HR role.** This changes things for admins and support | **In** (AC-4, AC-9, AC-24) | Those roles keep listing every slip note by API | A looser rule; the hint then says "HR only" while IT can also read |
| D-4 | **All timeline row types on Salary Slip become HR-only** (comments of every type, versions, e-mails, assignments, views, shares, milestones). Attachments unchanged | **In** (AC-18) | A list of allowed row types for the employee has to be built and tested | Bigger rule, more tests |
| D-5 (Q1) | An HR person does **not** see notes on **their own** slip | **Hidden** (AC-6) | HR sees notes about themselves | Remove point 3 of the rule |
| D-6 | **`_comments` mechanism (engineer's call at the strategy gate, with this trade-off):** **(a)** stop keeping the copy on Salary Slip: one write path, also stops the Deleted Document copy; **HR's list loses its comment count**; old values stay unless the pre-release count (AC-52a) is 0. **(b)** blank it on each read path: HR keeps the count; **seven read paths** to guard and keep guarded, and old values are covered | Not chosen; spec is written to hold for either (AC-19, AC-20, AC-22) | n/a | n/a |
| D-7 (Q3) | Loan Approver comments on an advance stay visible to the employee (the Advance rule) | **Unchanged** | A separate rule and slice | New slice |
| D-8 | **The read-only production checks** of AC-52 (a to e) need your go-ahead; I and the engineer may not run them without it | **Waiting** | No release readiness | Blocks AC-52, AC-57 |
| D-9 | Accept residual risks R2 (@mention e-mails a non-HR user the note) and R3 (employee can comment on own slip by API) | **Accepted by default**, not blocked | Each needs its own rule | S each |
| D-10 | Tenant payroll role that reads slips but is not HR gets **no** notes (01c Q4) | **No notes** | Give that role HR Manager or HR User on the tenant | Support ticket per tenant |
| D-11 | D-B fallback: if "absent" is not cheap on 16.35 (AC-39) the "Nothing to show here." version returns to you | **Absent**; return if not cheap | | |

## 20. Traceability

### Brief and approvals

| Source | Item | Story | AC | Status |
|---|---|---|---|---|
| Brief §1 | Four server paths return notes | US-2, US-3, US-4 | AC-11 to AC-14, AC-19, AC-23 to AC-28 | covered (seven doors per 01c) |
| Brief §1 | Guard before first note | US-11 | AC-57 | covered |
| Brief §2 | HR candid; employee never reads | US-2, US-8 | AC-11, AC-42 | covered |
| Brief §9 needed 1 | No note from loader, `_comments`, `/api/resource/Comment`, `frappe.client.get` | US-2 to 4 | AC-11 to AC-14, AC-19, AC-23 | covered |
| Brief §9 needed 2 | HR in scope still sees and writes | US-8 | AC-15, AC-42, AC-44 | covered |
| Brief §9 needed 3 | Advance rule exactly as before; one function per hook key | US-4 | AC-26, AC-27 | covered |
| Brief §9 before ship | One real-HTTP test per path, failing first | all | every AC; US-11 note | covered by the fixture rule in §11 |
| Brief §9 before ship | Fresh slip really gets the held-day note | US-2 | AC-17 | covered |
| Brief §9 not doing | Clearing patch, new screen, scanner | n/a | none (dropped, G9, G12) | **Surbhi's approval of the brief is the decision**; stated |
| Brief §9 not doing | Realtime filtering "not doing" | US-5 | AC-30 to 32 | **Widened by 01c; D-1 is Surbhi's to flip** |
| Brief §11 | 4 paths to 0 | US-2 to 4 | AC-11 to AC-14, AC-19, AC-23 | covered |
| Brief §11 | HR can read and write | US-8 | AC-42, AC-44 | covered |
| Brief §11 | Employee reads slip, ESS Pay unchanged | US-9 | AC-45, AC-46 | covered |
| Brief §11 | Ticket count "employee saw an HR note" | none | none | **gap**: a ticket tag, no AC; measurement after release, owner Surbhi |
| Brief D1 | Version history hidden | US-2, US-4 | AC-11, AC-23 to AC-25, AC-28 | covered |
| Brief D2 | HR hint in `salary_slip_recovery.js` | US-7 | AC-36, AC-37, AC-38 | covered |
| Brief Q3 | Employee timeline absent | US-7 | AC-39, AC-40 | covered |
| Brief Q4 | Advance form-path gap | none | none | answered by 01c §9 (no leak, inferred); dropped G13, no ticket |
| Brief Q5 | Print formats and portal slip view | US-9, US-11 | AC-46, AC-52e | covered |
| Brief Q6 | `hr_api.py` comment says Employee no longer reads Salary Slip | none | none | **gap, not in this slice**; Surbhi decides if a follow-up slice is wanted |
| Brief kill: guard slows register | NFR | US-3 | AC-21, AC-56 | covered |
| Brief kill: HR cannot read | | US-8 | AC-42, AC-44 | covered |
| Brief kill: Employee lacks read on production | | US-11 | AC-52d | covered (role list read) |
| Brief §16 | Slip without employee defaults hide | US-1 | AC-10 | covered |
| Brief §16 | Branch-scoped HR | US-8 | AC-44, AC-8 | covered |

### Prototype and design

| Source | Item | Story | AC | Status |
|---|---|---|---|---|
| Prototype screen A | HR view with hint under comment box | US-7 | AC-36, AC-37 | covered |
| Prototype screen B | Employee view, no Activity | US-7 | AC-39 | covered |
| 01b §12.1 | Hint on draft, submitted, cancelled | US-7 | AC-36, AC-37 | covered |
| 01b §12.2 | Hint in `salary_slip_recovery.js`, no new file | US-7 | AC-38 | covered (wording is in the server; JS holds none) |
| 01b §12.3 | Non-HR sees no hint | US-7 | AC-38 | covered |
| 01b §12.4 | Employee: no heading, box, notes, history | US-7 | AC-39 | covered |
| 01b §12.5 | Figures and ESS Pay unchanged | US-9 | AC-45, AC-46 | covered |
| 01b §12.6 | Server decides, browser draws | US-7 | AC-36, AC-40 | covered |
| 01b §12.7 | Over-limit banner still works | US-7 | AC-41 | covered |
| 01b UX-3 / D-B | "Absent" cost | US-7 | AC-39, D-11 | covered |
| 01b UX-5 | Employee comment box | US-7 | AC-39 | covered; API right left as is (R3) |
| 01b §4 | "No flash of hint or empty box" | US-7 | AC-39 | covered (Manual) |

### Security, privacy, DevOps

| Source | Item | Story | AC | Status |
|---|---|---|---|---|
| 01c SEC-1 | One rule | US-1 | AC-1 to AC-10 | covered |
| 01c SEC-2 | Timeline doors | US-2 | AC-11 to AC-18 | covered |
| 01c SEC-3 | `_comments` | US-3 | AC-19 to AC-22 | covered |
| 01c SEC-4 | Comment/Version lists | US-4 | AC-23 to AC-29 | covered |
| 01c SEC-5 | Live push | US-5 | AC-30 to AC-32 | covered |
| 01c SEC-6 | Follow | US-6 | AC-33 to AC-35 | covered |
| 01c SEC-7 | Real HTTP, fail first, real note | all | §11 preface, AC-17 | covered |
| 01c SEC-8 | Screen follows server | US-7 | AC-36 to AC-40 | covered |
| 01c PRIV-1 | No new copy; log shape | US-10 | AC-51 | covered |
| 01c PRIV-2 | Employee keeps what is theirs | US-9 | AC-45, AC-46 | covered |
| 01c §8 | Slip with a real note and Version; track changes on | all | §11 fixture | covered |
| 01c §8 | Read-only production checks a to d | US-11 | AC-52 | covered; **D-8 waiting** |
| 01c W1 | Left HR keeps slip figures | none | AC-7 hides notes only | **gap, wider than this slice** (stated) |
| 01c W2 | Tenant print formats | US-11 | AC-52e | covered |
| 01c W3 | Deleted Document copies | US-3 | AC-22 | covered only if D-6(a); else **gap, not checked on dev/demo** |
| 01c W4 | Which timeline Desk calls | US-2 | AC-12, AC-14 | covered (both doors) |
| 01c R1 to R4 | Residual risks | US-11 | R4: AC-57; R2, R3: D-9 | R1: **accepted gap, Surbhi's open item** |
| 07 OPS-1, OPS-10, OPS-12 | Prove form path, raw reply, fail first | US-2 | AC-11 to AC-14 | covered |
| 07 OPS-2 | `_comments` | US-3 | AC-19 | covered |
| 07 OPS-3, OPS-14 | One hook entry; hooks test | US-4 | AC-27 | covered |
| 07 OPS-4 | No clearing patch | n/a | §14 | covered (dropped) |
| 07 OPS-5 | Info/Edit rows | US-2 | AC-18, D-4 | covered |
| 07 OPS-6 | Advance form path | n/a | G13 | answered by 01c, dropped |
| 07 OPS-7 | Hint from server | US-7 | AC-36, AC-38 | covered |
| 07 OPS-8 | Flag on every status | US-7 | AC-36 | covered |
| 07 OPS-9 | JS hiding cosmetic only | US-2, US-7 | AC-11, AC-39 | covered |
| 07 OPS-11, OPS-17 | Dev read-back as employee | US-11 | AC-53 | covered |
| 07 OPS-13 | Positive control | US-8 | AC-15, AC-17, AC-44 | covered |
| 07 OPS-15 | Query count | US-3 | AC-21 | covered |
| 07 OPS-16 | Timing | US-11 | AC-56 | covered |
| 07 OPS-18 | Image tag, file in container | US-11 | AC-55 | covered |
| 07 OPS-19 | Other's slip; Advance read-back | US-11 | AC-47, AC-54 | covered |
| 07 OPS-20 | Restart then `clear-cache` | US-11 | AC-57 | covered (steps need approval; not run) |
| 07 OPS-21 | Rollback tag | US-11 | AC-57 | covered |
| 07 OPS-22 | Ship before first payroll; no Deploy in progress | US-11 | AC-57 | covered |
| 07 OPS-23 | One week of log reading, ticket tag | US-11 | none | **gap**: post-release routine, no AC; owner the releaser |
| 07 OPS-24 | Fail closed, HR never raises | US-10 | AC-49, AC-50 | covered |
| 07 OPS-25 | Wording absent from reply and JS | US-7 | AC-38 | covered |

### Persona scenarios

| Source | Scenario | Story | AC | Status |
|---|---|---|---|---|
| Scenario (cross-functional) | Employee Advance shares the hook; joining drops its guard | US-4 | AC-26, AC-27 | covered |
| Scenario (x-f) | `grooming.refuse_side_record` validate hook | US-4 | AC-27 | covered |
| Scenario (x-f) | Payroll register and export include `_comments` | US-3 | AC-19, AC-20, AC-21 | covered |
| Scenario (x-f) | Employee moves manager or leaves | US-1 | AC-5, AC-7 | covered |
| Scenario (x-f) | Print, PDF, e-mail of slip | US-9, US-11 | AC-46, AC-52e | covered; custom formats **not checked** |
| Scenario (x-f) | Manager who is also HR | US-1 | AC-1 | covered |
| Scenario (x-f) | Realtime ping | US-5 | AC-30 to AC-32 | covered (widened by 01c, D-1) |
| Scenario (x-f) | Held-day note wording | none | none | **Out by the brief's decision** (plain-words employee message is a later slice) |
| Scenario (bias) | HR works in bulk, 2,000 slips | US-3 | AC-21 | covered |
| Scenario (bias) | Phone-only employee hits the API | US-2 | AC-11 to AC-14 | covered |
| Scenario (bias) | Employee refreshes after note: absent or empty? | US-7 | AC-39, D-11 | covered (default absent) |
| Scenario (bias) | CXO once a month | US-1 | AC-4, D-3 | covered |
| Scenario (psych) | Employee reads "neither paid nor deducted" | US-2 | AC-11 | covered |
| Scenario (psych) | HR does not know notes are private | US-7 | AC-36, AC-37 | covered |
| Scenario (psych) | Refusal that names a person or amount | US-10 | AC-28, AC-33, AC-47 | covered |
| Scenario (psych) | Employee suspects HR hides something | none | none | **Out by the brief's decision** (price of privacy) |
| Scenario (psych) | HR blamed if a note ever leaked | US-2 | fail-first tests, AC-11 to AC-14 | covered |
| Scenario (mine) | HR person on own slip | US-1 | AC-6 | covered (D-5) |
| Scenario (mine) | System Manager with no HR role lists all notes | US-4 | AC-24 | covered (D-3) |
| Scenario (mine) | Machine account re-saves a slip: held-day note must still post | US-8 | AC-43 | covered |
| Scenario (mine) | Left HR person | US-1 | AC-7 | covered |
| Scenario (mine) | Tenant payroll role (non-HR) | US-1 | AC-9, AC-52d | covered (D-10) |
| Scenario (mine) | Employee follows own slip | US-6 | AC-33 | covered |

**Gaps listed:** brief §11 ticket-count measure; brief Q6 (`hr_api.py` comment); 01c W1; W3 if D-6(b); R1; OPS-23. Each is a stated gap with an owner above, none is silent. **Deliberate non-adoptions** (brief §9 "not doing" list, held-day wording, "employee suspects") rest on Surbhi's approval of the brief, 18 Dec.

## 21. Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| D-1 to D-11 | See §19 | Surbhi | Build (D-6 and D-11 at the strategy gate) |
| O-1 | Is "absent" cheap on the running 16.35 form? | Engineer | AC-39, D-11 |
| O-2 | Does `validate` on Document Follow still run under `ignore_permissions`? | Engineer | AC-33 |
| O-3 | Order of Frappe's own `_comments` write against our clear | Engineer | AC-22 (if D-6a) |
| O-4 | Counsel C1 | Surbhi to counsel | Nothing in this slice |
| O-5 | I did not open a DocType JSON for the fields in §7 | Engineer | Field names in the rule |

## 22. Assumptions

- `[ASSUMPTION]` 01c's reading of Frappe 16.35 (container `a176-bench`) is right and equals what runs on every tenant; I did not re-read it.
- `[ASSUMPTION]` Production facts (7 sites, 0 notes, Employee read on Salary Slip) from the brief, 17 Dec; not rechecked.
- `[ASSUMPTION]` Desk is the only screen where HR writes slip notes (01b).
- `[ASSUMPTION]` The new flag may be a second `onload` function (list) or a change inside `slip_onload`; engineer's choice; the early returns of `slip_onload` must not gate it.
- `[ASSUMPTION]` `compliance-feature-map.md` holds no entry that already covers this; **not checked**.

## 23. Subtract pass

Removed from my own draft: a story for "employee cannot comment on own slip" (G10); a rule for @mentions (G11); an allow-list of row types (replaced by "all types", D-4); a story for the Hindi hint; a socket test; a per-door log; a separate story for the Deleted Document copy (folded into AC-22); a story for the OPS-23 weekly log read (listed as a gap). **Kept:** all seven doors, because each carries the note text to someone who must not have it.

## 24. Definition of Ready check

| Box | Status |
|---|---|
| Brief approved (18 Dec), design agreed (18 Dec), 01c and 07 §3 present | Ticked |
| Gap analysis done; each "does not exist" names the place looked | Ticked (§3) |
| Stories sized, none above 5, INVEST noted | Ticked |
| Every AC has a Given/When/Then and an observable oracle | Ticked |
| Permission matrix with negative cases | Ticked (§9) |
| Compliance sub-analysis | Ticked (§18); **not a legal ruling** |
| Traceability: every brief line, prototype screen, SEC, PRIV, OPS and scenario mapped | Ticked, with six **named gaps** (§20) |
| Frappe behaviour labelled; unproven ACs marked [PROVE FIRST] | Ticked: AC-8, 13, 14, 18, 22, 30, 33, 39, 48 |
| No unresolved question that changes what gets built | **Not ticked.** D-6 is open by design (engineer, strategy gate). D-8 waits on Surbhi. AC-39 may send "absent" back to Surbhi. None blocks the strategy gate; D-6 and AC-39 must be settled **at** it. |
| Fields and doctypes read from source with file and line | **Partly.** Hook keys, functions, files and lines read this run (§3, §7). **Field names in DocType JSON not read** (O-5), and all Frappe 16.35 behaviour is quoted from 01c, not re-read |

**Verdict:** ready for the strategy gate, **not** ready to code until D-6, D-8 and the "absent" question are answered there.
