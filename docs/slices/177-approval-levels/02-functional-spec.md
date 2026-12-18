---
slice: 177-approval-levels
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-14
status: draft
tier: 1 (who may change attendance; attendance drives pay)
inputs: [00-assessment.md, 01-product-brief.md, 01a-ux-opportunities.md, 01b-ux-design.md, prototype-v2.html, 01c-security-privacy-requirements.md, 07-devops-inputs.md]
read_from: worktree `.claude/worktrees/177-approval-levels`, branch `slice/177-approval-levels`, HEAD 955eca5c6. `origin/dev` (b22ddc30a) is an ancestor of HEAD (checked with `git merge-base --is-ancestor`), so every file read matches dev. Nothing was run: no bench, no site, no tenant.
---

# 177 · Approval levels for attendance requests: functional spec

**Labels.** *Proven* = I read it in source, file and line given. *Inferred* = follows from code I read, not run. *Not checked* = I did not look. `[ASSUMPTION]` = my working guess. Prototype means `prototype-v2.html` (agreed at the design gate). "01c" is the security file; "07" is the DevOps file.

## 0 · Bad news first

1. **Decided 14 Dec (OQ-1), replacing my first proposal: in "Manager, then HR" every request the employee raises goes to the manager first, punch fixes and held-day requests included.** Only manager-raised and HR-raised requests skip the manager. HR still gives the final approval, which keeps counsel's "HR approved the punch" basis (21 and 27 Nov, relayed). In "Manager only" a punch fix, held-day requests included, still needs HR (slice 087's door, `punch_fix.before_submit`), so it follows the Manager-then-HR route. In code a request that carries a missing time is a "punch fix" (`punch_fix.py:224-225`) and `not_yours_yet` says "Only HR decides a punch fix" (`attendance_correction.py:2026-2029`); the new manager route must be tested ahead of that clause. The `alvoraa_for_held_day` split is **not needed** and is dropped.
2. **"Raise again" does not work today for an ordinary request.** Stock Frappe HR refuses a new request for a day while *any* request that is not cancelled exists, and a Declined or Withdrawn request is still a draft (`hrms/hrms/hr/doctype/attendance_request/attendance_request.py:109-130`, the check is `docstatus < 2`). Our override loosens this only for punch fixes (`overrides/attendance_request.py:80-95`, docstring lines 8-10), and a test pins that a declined request still blocks (`tests/test_bulk_fix_096.py:176-186`). The prototype promises "Raise again" and the brief says "withdraw and raise again". So the override must change for this slice (US-14). It touches slice 096's decision; **approved 14 Dec (OQ-2)**.
3. **The prototype shows the employee who verified the proof; 01c PRIV-4 forbids it** (same rule as slice 103). I follow 01c: the employee's record has no Proof line. This differs from the prototype; **approved 14 Dec (OQ-3)**.
4. **The prototype uses "her / him" in HR trail lines.** The system holds no pronoun, and guessing from a gender field is wrong. The spec uses neutral words ("this person"). Small difference; **approved 14 Dec (OQ-3)**.
5. **Founder answers, 14 Dec 2026 (relayed; counsel's confirmation is a relay, not a signed letter):** (a) the monthly notice **will** name the manager who cleared the fix and the date (new story US-19, section 6.6); (b) a manager-only approval **is** valid evidence, so the SEC-13 hold is lifted: "Manager only" can be saved and switched on after release. **Catch on (a):** the notice lists only changes that somebody *other than the employee* filed (`register_notice.py:_request_changes`), and a manager can only clear a request the *employee* raised. So with today's notice rule the new line has nothing to print. The spec adds the line (it prints for any notice row that carries a clear) and puts the wider question to her (OQ-11).
6. **Two things in the prototype are not proven to work:** an Employee-role manager opening a report's proof file (OPS-4; not checked), and the approvals counts staying flat with hundreds of requests (the working-day count today costs one or two queries per call: `attendance_correction.py:1505-1560`; a naive loop breaks OPS-16).

**Numbers:** 19 stories, 70 points, 101 acceptance criteria. Every SEC (13), PRIV (6), OPS (23) item and every persona scenario is traced (section 17). Ready check: **PASS**. All eleven open questions were decided by the founder on 14 Dec; two (the "more than one file" sentence and the wait-versus-window rule-save refusal) are built as written in OQ-4.

---

## 1 · Cross-module reach

| App | Touched? | How |
|---|---|---|
| `alvoraa_portal` | **Yes, all of the code** | `attendance_correction.py`, `attendance_proof.py`, `hr_api.py`, `inbox_api.py`, `overrides/attendance_request.py`, `public/js/ess/portal.js`, `templates/includes/ess/parts/org-settings.html`, `translations/hi.csv` |
| `hrms` (vendored in this repo) | Read only | Stock Attendance Request is not edited. `hrms/alvoraa_hr_core/access.py` helpers are called (`permitted_companies`, `permitted_employees`, `refuse`, `refuse_own_decision`) |
| `erpnext` | No | Not touched (grep of the portal files found no ERPNext doctype used for this) |
| `alvoraa_goals` | No | `grep -rl "Attendance Request" alvoraa_goals` returned nothing |
| `alvox_compensation` | No | No such folder in this checkout (`ls` of the repo root) |
| `frappe` | Reads and settings | Global Defaults (the two settings), `Version` (setting changes), `File` and the Alvoraa Photo Access Log (proof), no new DocType |

HRMS domains: **attendance** (the request, the corrected day), **payroll** (a held day is unpaid until HR approves; level 1 never changes attendance, so pay moves only when HR approves), **org structure** (`reports_to` decides who the manager is). Leaves, appraisals, goals, compensation, learning: not touched.

## 2 · The ask, questioned

- **Symptom or cause?** The brief names the cause: DTC wants a manager's word to count, and HR wants fewer, better requests. The brief also cleared its own kill criterion (founder, 14 Dec: DTC will not accept a notification instead of a manager step). Checked; not redone.
- **What decision does each screen drive?** The manager decides "I vouch for this day" or "I do not". HR decides "approve". The system does not act for either. No new report or dashboard exists to look at and ignore.
- **Could the system act instead?** Not without turning a missing manager into a silent approval of pay. The brief rejects auto-approve. Agreed.
- **Automating a good process?** The danger is automating a chaotic one. DTC's `reports_to` data was repaired on 13 Dec (memory; not re-checked) and 3 people had none. The no-manager rule and the HR step-in after N days are what stop a wrong `reports_to` from freezing a request.

## 3 · Gap analysis

| # | Requirement | What exists today (read) | Verdict | Cost |
|---|---|---|---|---|
| G1 | Tenant chooses the rule | Settings are Global Defaults saved by `set_org_setting` against the allow-list `ALLOWED_ORG_SETTINGS` (`hr_api.py:3578-3604`, `3655-3703`); the "Attendance rules" card already holds the filing windows (`org-settings.html:129`) | **Extend**: two new keys, one new group of controls in the same card. No new page, DocType or endpoint | S |
| G2 | HR waits N working days (1 to 10) | One fixed `HR_WAIT_WORKING_DAYS = 2` (`attendance_correction.py:1502`); `hr_may_act_from` reads it (`1567`) | **Extend**: the rule's wait reads the new key; empty-rule rows keep 2 | S |
| G3 | Two levels with Frappe Workflow | The portal **refuses** any tenant Workflow on Attendance Request (`_refuse_if_workflow_governs`, `2174`; it broke Grace for five weeks, ALV-434) | **Drop** (as the brief) | - |
| G4 | An approver field on the request | Stock fields: employee, dates, reason, explanation, shift and a few more; no approver, no levels (`attendance_request.json`, read with Python) | **Extend**: 8 custom fields through `install_review_fields` (`attendance_correction.py:180`) | M |
| G5 | Manager clears or declines | Approving is submitting, and `_may_review` is the submit permission (`303-312`); a line manager with only the Employee role has `read, write, create, delete` but not `submit` (stock permissions) | **Build new**: two POST methods in `attendance_correction.py`, no new DocType. Why not `decide`: it needs submit | M |
| G6 | HR's turn comes after the manager | `not_yours_yet` is a fallback wait that only applies when the manager *can submit* (`2070-2072`); it is not a level | **Extend** `not_yours_yet`, `decide_gates`, plus a `before_submit` hook for Desk, REST and import | M |
| G7 | Manager's list and count | `review_queue_filters` does not narrow a non-HR caller (`1464-1472`: `return filters, False`); `_scope_conditions` ends `return None` for a non-HR caller (`341-372`); the Inbox part only builds for someone with submit (`inbox_api.py:909`) | **Build new** reader, used by list and count (SEC-11) | M |
| G8 | Manager checks the proof | `verify_proof` starts with `_may_review()` (`attendance_proof.py:217`); verified fields are one set of three (`held_day.py:129-137`) | **Extend** `attendance_proof`: a level-1 path and its own three fields | M |
| G9 | Decline reason, shown to the employee | `alvoraa_review_note` ("Note to the Employee", Small Text, `attendance_correction.py:204`) already holds HR's decline reason; `decide` sets status "Declined" and keeps the draft (`2346-2347`) | **Reuse**: no new field, no new status value | - |
| G10 | Status words per step | One sentence `SAY["waiting"] = "Waiting for HR"` (`1175-1180`), copied in `portal.js` at `6276`, `6298`, `6913`, `6916`, and "Waiting to be decided" in `inbox_api.py:~1201` | **Extend**: one wording function on the server, `portal.js` reads it. Five copies removed | S |
| G11 | Trail on the record | `alvoraa_reviewed_by/_on`, `alvoraa_decided_as` exist (`198-230`); `track_changes` is on for the doctype (stock JSON) but `db_set` writes no history | **Extend** `_shape` to build the record lines from stored fields only. No audit table | S |
| G12 | "Raise again" | Blocked for an ordinary request, see 0.2 | **Extend** the existing override | S |
| G13 | Notices to manager and employee | No `sendmail`, Notification Log or `enqueue_create_notification` call in `attendance_correction.py` or `attendance_proof.py` (grep, 0 hits). The bell is a count of what the viewer can press (`inbox_api.py:883-960`) | **Drop** new notices: the count and the status words do the job (section 13) | - |
| G14 | "Manager only" approval by the server | Founder decided (01c, and 14 Dec: counsel confirmed, hold lifted): the server approves for the manager's own direct reports | **Build new**, one narrow function; the mode can be saved | M |
| G16 | Notice names the manager who cleared, and the date | The notice row's "Who filed it" cell is built by `register_notice.sheet_rows` and drawn by `rnSheetHtml` (`portal.js:7499-7509`); no clear exists yet | **Extend**: one extra line in that cell, read from two stored fields. No new DocType, no new page | S |
| G15 | Leave approver as the manager | The module never reads `leave_approver` (0 hits; grep of `attendance_correction.py`) | **Drop**: manager is `reports_to` (decision 3) | - |

**What I recommend dropping from what was asked or drawn** (the founder's decisions stand; these shrink the build):
1. **A new notification for any step** (G13). Nothing like it exists for HR's decision today, and email is muted on production.
2. **A "same person did both steps" field.** It can be read from stored values: the clearer equals the approver. Not stored twice.
3. **A "wait date" stored on the request** (OPS-17): calculated when read.
4. **Showing a "Becomes yours on" date for every request under managers.** Show the first 20 and "and N more" (the prototype already does). The date needs a holiday-list read per row.
5. **Pronouns in sentences** (section 0.4).
Not dropped, but noted: where managers hold only the Employee role, "HR only" behaves like "Unchanged" (HR never waits there today). The one difference is for managers who hold submit rights. Both are in the founder's list; I kept both.

## 4 · Process flow

```mermaid
flowchart TD
  A[Employee raises a request] --> R{Rule in force when raised}
  R -->|Unchanged: empty| U[Today's rule, nothing stamped]
  R -->|HR only| H[With HR now]
  R -->|Manager then HR / Manager only| K{Who raised it, what kind?}
  K -->|Raised by a manager or HR: bulk, held-day send, Desk, punch fix| H
  K -->|Employee, any kind: ordinary, Held day, typed-time punch fix. Manager only: punch fixes take the Manager then HR route| E{Live eligible manager?}
  E -->|No manager, left, login off, is self| H
  E -->|Yes| M[With manager]
  M -->|Manager opens proof, marks verified| M2[Manager check stored]
  M -->|Manager declines, reason 1-140| X[Declined by manager. Final. Employee reads reason, may raise again]
  M2 -->|Manager clears; mode Manager then HR| C[Cleared, with HR]
  M2 -->|Manager approves; mode Manager only| Z[Approved. Day corrected]
  M -->|N working days pass| S[HR may step in. Manager may still act until HR does]
  M -->|Manager changes or leaves| E
  C -->|request or file changes after clear| M
  C -->|HR opens proof, verifies, approves| Z
  C -->|HR declines with reason| Y[Declined by HR. Final]
  S -->|HR approves or declines| Z
  H -->|HR approves| Z
  H -->|HR declines| Y
  M -->|Employee withdraws| W[Withdrawn]
  C -->|Employee withdraws| W
  S -->|HR from Desk before manager acts| D[Skipped. Recorded. Approved by HR]
  M -->|Non-HR from Desk| N[Refused]
```

**Who acts, who waits (one line per step).**

| Step | May act | Must wait | If nobody acts |
|---|---|---|---|
| Raise | The employee, for their own day | - | - |
| With manager | The employee's live `reports_to` only | HR (until clear, no manager, or N working days) | After N working days HR may decide. The manager may still act until HR does |
| Manager clears (Manager then HR) | The live manager | HR | Waits with HR, same as today |
| Manager approves (Manager only) | The live manager (server approves for them) | HR | After N working days HR may decide |
| HR final step | HR User, HR Manager, System Manager in scope, **not the clearer** (unless no other HR person exists) | Nobody else | Waits (today's rule: no new timer) |
| Withdraw | The employee, before any decision | - | - |

## 5 · States

One request, across all four rules. "Empty rule" rows (raised before this ships or while the rule is "Unchanged") stay on today's states: Waiting, then Approved, Declined or Withdrawn.

```mermaid
stateDiagram-v2
  [*] --> WithHR: raised under HR only, or raised by a manager or HR (bulk, held-day send, Desk, punch fix), or no live manager
  [*] --> WithManager: employee raised, rule Manager then HR or Manager only, live manager exists
  WithManager --> ManagerCleared: live manager clears (Manager then HR). Guards G-1, G-2
  WithManager --> Approved: live manager approves (Manager only). Guards G-1, G-2, G-6
  WithManager --> DeclinedByManager: live manager declines with reason. Guard G-1
  WithManager --> HRMayStepIn: N working days pass, or manager lost (derived, no write)
  HRMayStepIn --> ManagerCleared: live manager still clears
  HRMayStepIn --> DeclinedByManager: live manager still declines
  HRMayStepIn --> Approved: HR approves (outcome stamped Not acted or No manager). Guard G-3
  HRMayStepIn --> DeclinedByHR: HR declines with reason. Guard G-3
  ManagerCleared --> WithManager: request saved or file changed after clear (derived). Guard G-4
  ManagerCleared --> Approved: HR approves, not the clearer, own proof check. Guards G-3, G-5
  ManagerCleared --> DeclinedByHR: HR declines with reason. Guard G-3
  WithHR --> Approved: HR approves
  WithHR --> DeclinedByHR: HR declines with reason
  WithManager --> Approved: HR from Desk before manager acted (outcome Skipped). Guard G-7
  WithManager --> Withdrawn: employee withdraws
  ManagerCleared --> Withdrawn: employee withdraws
  HRMayStepIn --> Withdrawn: employee withdraws
  WithHR --> Withdrawn: employee withdraws
  Approved --> [*]
  DeclinedByManager --> [*]
  DeclinedByHR --> [*]
  Withdrawn --> [*]
```

Guards (all on the server; a hidden button is never a guard):

| ID | Guard | Where it sits |
|---|---|---|
| G-1 | Caller is the login of the employee's current `reports_to`, whose Employee is Active and User enabled; caller is not the employee and not the raiser; request is a draft, Waiting, stamped with a manager rule, raised by the employee (any kind, punch fixes included), not yet cleared or declined; row locked | New level-1 methods (SEC-3) |
| G-2 | If a file exists: exactly one private file, opened by the caller through `open_evidence` after it was added, and marked verified by the caller in the manager's own fields. If the request is stamped "proof required" and has no file: refused. More than one file: refused | Level-1 clear and verify (SEC-7) |
| G-3 | Caller holds HR Manager, HR User or System Manager; in scope (`decide_gates`); and one of: valid clear exists, no live manager, or N working days have passed | `not_yours_yet` plus `decide_gates` (SEC-4) |
| G-4 | "Valid clear" = clear fields set, request not saved since the clear, and the file set is the one the manager checked. Derived, never reset by hand | Same function everywhere (SEC-9) |
| G-5 | Clearer may not do the HR step, unless the server finds no other enabled HR Manager or HR User whose scope includes the employee; and on a cleared row with a file, the 103 verified fields must be the approving HR user's own and still valid | `before_submit` hook, so portal, bulk and Desk all meet it (SEC-6, SEC-8) |
| G-6 | Mode is Manager only. One named function submits on the manager's behalf after G-1 and G-2 | SEC-13, founder decision (01c) |
| G-7 | Desk, REST or import submit of a manager-rule request before the manager acted: HR role only; the server writes outcome "Skipped" | `before_submit` (SEC-5) |

What each state refuses (every line is a "must not" test, section 9):

| State | Refused | By |
|---|---|---|
| WithManager | HR approve or decline in the portal, in bulk; a non-HR submit anywhere; a clear by anyone but the live manager; a clear without the manager's own proof check | G-3, G-7, G-1, G-2 |
| ManagerCleared | The clearer's own HR step (if another HR person exists); HR approve without HR's own proof check (file present); a second clear | G-5, G-1 |
| HRMayStepIn | A Shift Supervisor (not HR) deciding | G-3 |
| DeclinedByManager | Any approve, decline, clear, withdraw; HR reopening | existing "already decided" in `decide_gates` (`2263-2267`), `withdraw` (`1409`) |
| DeclinedByHR, Withdrawn, Approved | Same as today | unchanged |

Terminal states: Approved (reversible only by the existing cancel from Desk, which writes "Declined", `on_cancel` `269-281`, unchanged), DeclinedByManager, DeclinedByHR, Withdrawn. Nothing in this slice reverses a decline: the employee raises a new request.

## 6 · Data model

### 6.1 Two tenant settings (Global Defaults, no new DocType)

| Key (proposed; engineer to confirm no clash. A grep of `alvoraa_portal` and `hrms` found none) | Allowed values | Default | Read as |
|---|---|---|---|
| `alvoraa_attendance_approval_rule` | `unchanged`, `hr_only`, `manager_then_hr`, `manager_only` | unset | unset or any other value reads as `unchanged` (OPS-11). Blank is **refused** on save: the rule is always stored explicitly |
| `alvoraa_attendance_hr_wait_days` | whole numbers 1 to 10 | unset | unset reads as 2. **Written so a stored 0 cannot be mistaken for unset** (as `manager_filing_window_days`, `1634-1650`); 0 and blank are refused on save |

Both go in `ALLOWED_ORG_SETTINGS` (OPS-10). Saved only by `set_org_setting`, which already refuses everyone but HR Manager and System Manager and refuses a store's HR person (`hr_api.py:3655-3660`, `_require_hr`). A real change writes one `Version` row (user, time, key, old, new), as `settings.py:712-722` does for access settings (SEC-10). The wait is read live, so that row is the only record of when it moved.

**Cross-checks, on the server, on every save that can break them.** "Window" = `alvoraa_employee_filing_window_days` (blank = no limit).

| Save | Refused when | Sentence (from the prototype) |
|---|---|---|
| Wait | rule is a manager rule and window is set and wait > window | "This can be at most {window}, the number of days an employee can ask about their own day. Raise that first, or choose {window} or fewer." |
| Window | rule is a manager rule and window < wait; or window = 0 | "This cannot be lower than the HR wait, {wait} working days. Lower “Working days before HR can step in” first, or choose {wait} or more." / "With this approval setting, this must be at least 1, so HR’s wait can exist. Use 1 or more." |
| Rule (to a manager rule) | window = 0, or window < the wait that would apply (stored wait or 2) | "Manager approval needs this to be at least 1, so HR’s wait can exist. Raise it first, then choose this setting." The "wait larger than window" case reuses the wait sentence above. **The prototype draws only the window = 0 case; the second case is my extension of design decision 6 and approved 14 Dec (OQ-4)** |
| Rule = `manager_only` | **Allowed** (founder, 14 Dec: counsel confirmed). The rule-save cross-check above applies to it as to `manager_then_hr` | - |

### 6.2 New custom fields on Attendance Request

All created in `install_review_fields()` (`attendance_correction.py:180`) through `create_custom_fields`, **no default, no backfill, no patch**, `read_only=1`, `no_copy=1` (OPS-12, OPS-13: no `hooks.py` entry; it already runs from `after_migrate` and `after_install`, `hooks.py:900`, `1024`). `read_only` protects nothing on save, so a `validate` guard refuses a hand change from every door (SEC-2).

| Fieldname (proposed) | Type | Holds | Why an existing field cannot carry it |
|---|---|---|---|
| `alvoraa_approval_rule` | Select `\nHR only\nManager then HR\nManager only` | The rule in force when raised. Empty = today's rule | `alvoraa_decided_as` records who decided, not what rule applied. Same reasoning as `decided_as` (`attendance_correction.py:214-226`): do not rebuild it from today's setting |
| `alvoraa_mgr_step` | Select `\nCleared\nDeclined\nSkipped\nNot acted\nNo manager` | What happened at the manager step. Empty until something happens | The record view (S6) needs six variants from stored values only (PRIV-6). `alvoraa_review_status` has no word for "cleared but not decided" |
| `alvoraa_mgr_step_by` | Link User | Who cleared, declined or (Manager only) approved. For Skipped, Not acted, No manager: the HR user who decided | `alvoraa_reviewed_by` is the final decider; it would be overwritten by HR's step |
| `alvoraa_mgr_step_on` | Datetime | When | Same |
| `alvoraa_mgr_wait_days` | Int | N working days, stored **only** when outcome is "Not acted" | PRIV-6: the setting may change later |
| `alvoraa_mgr_proof_by` | Link User | The manager who marked the proof verified | 103 stores one verifier; HR's bulk approve trusts it (`approve_verified`, `attendance_proof.py:~307`). Reusing it would let HR bulk-approve what HR never opened (SEC-7, OPS-6) |
| `alvoraa_mgr_proof_on` | Datetime | When | Same |
| `alvoraa_mgr_proof_file` | Data | The File name that was checked | So a swapped file voids the check, as `_still_verified` does (`163-168`) |

**Not new:** the decline reason goes in `alvoraa_review_note`; the decline is `alvoraa_review_status = "Declined"` with `alvoraa_reviewed_by/_on` and `alvoraa_decided_as = "Manager"` (all exist). A decline at the manager step stays a draft, as HR's does (`withdraw` comment `1394-1415`). **Eight fields. Cut from the brief's list:** "same person" (derived), "N" kept.

`request_fields()` (`1121`) must name the new columns only when the column exists (`frappe.db.has_column`), as it does for `alvoraa_decided_as`, so a deploy that skips a migrate degrades to "empty rule" and does not blank every list.

### 6.3 What the server does with them

- **Stamp at insert (`before_insert`, all doors; same shape as `stamp_proof_required`, `attendance_proof.py:66-79`).** Whatever the caller sent in these fields is thrown away.
  - Tenant rule `unchanged` (or unset): **nothing is stamped on anything**, so behaviour is identical to today (SEC-12 last bullet). *Note:* 01c SEC-1 says a manager-raised request "gets HR only". I read that as "when the tenant is on a new rule". Stamping "HR only" while the tenant is "Unchanged" would change today's wait for managers who hold submit.
  - Tenant rule `hr_only`: every request is stamped "HR only".
  - Tenant rule `manager_then_hr`: every request raised by the employee's own login is stamped "Manager then HR", of any kind. Tenant rule `manager_only`: the same, except that an employee-raised request that carries a missing time or sets a punch aside (`is_punch_fix`, readable at `before_insert`; `stamp_proof_required` already reads it there) is stamped "Manager then HR", because slice 087 lets only HR approve a punch fix. Everything else (manager, HR, bulk, held-day send, Desk-created, punch fix raised by a manager or HR) is stamped "HR only".
  - A stored value that is none of the four is treated as `manager_then_hr` (stricter) and writes one security-log line (SEC-1).
- **Live manager (SEC-3).** Read from the database every time: the employee's `reports_to` Employee is Active, has a `user_id`, the User is enabled, and the person is not the employee. Otherwise there is "no manager". Today's `_manager_of` does **not** check Active or enabled (`attendance_correction.py:1903-1920`, proven), so the new check is a new function and `decided_as` is not changed for old rows.
- **HR may act from** = N working days after the request's `creation`, counted on the employee's own holiday list by the existing `_working_days_away` (`1505`). N is the wait setting for rows stamped with a manager rule and 2 for empty-rule rows (OPS-17: computed on read, nothing stored).
- **Capacity.** On a request stamped with a manager rule, the manager's decline and clear are stamped "Manager"; the HR final step is stamped "HR" even when the HR person is also the employee's manager. Today "being the manager wins" (`decided_as`, `1951-1976`); on these rows the capacity is the step that was performed. Old rows are untouched.
- **Outcome stamping, one function.** When HR decides a request stamped with a manager rule and no manager step is recorded, the server writes `alvoraa_mgr_step` = "No manager" (no live manager at that moment), "Not acted" plus N (N days had passed), or "Skipped" (Desk, REST or import before the manager acted and before N days). The same function is called from the portal approve and decline and from `before_submit`, so the portal and the Desk write the same words.

### 6.4 Which requests are "levelled" (OQ-1, decided 14 Dec)

| Request | Today | This spec |
|---|---|---|
| Any request the employee raises: ordinary, for a Held day, typed-time punch fix | any submitter, or HR only for a punch fix | **Manager first** (rule Manager then HR). Rule Manager only: ordinary requests end with the manager; punch fixes and held-day requests are stamped "Manager then HR" and HR approves |
| Raised by a manager, by HR, bulk or held-day send, or created in Desk (a punch fix included) | as today | **HR only** |

An employee cannot set a punch aside on their own request (`punch_fix.py:~540`, refused), so in practice employee-raised punch fixes are typed times. `alvoraa_for_held_day` is not read by this slice. Cost the founder accepted: DTC's managers are now asked to clear held days (about 154 odd-punch days in December, memory 12 Dec; not checked). The brief left bulk-clear out; success is measured by AC-91.

### 6.5 Words the employee reads (one source)

A single server function builds `{pill, line, kind}` and puts it into `_shape` (`1196`). `month`, `my_requests`, the Inbox "my requests" rows and the held-day sheet use it. `portal.js` stops carrying its own copies. Words are the prototype's `empStatus` and `routeSay`, exactly:

| Situation | Pill | Line |
|---|---|---|
| Manager then HR, with manager | With your manager, then HR | {Manager} clears it first. Then HR decides. |
| Manager then HR, cleared | With HR | Your manager cleared it on {date}. HR decides next. |
| Manager only, with manager | With your manager | {Manager} decides this one. |
| Manager only, approved | Approved | Your manager approved it on {date}. Your attendance has been corrected. |
| Declined at manager step | Not cleared by your manager (Manager then HR) / Not approved by your manager (Manager only) | {Manager}, {date}: “{reason}”. Then, on the day panel: Nothing was changed on your day. You can raise it again. [Raise again] |
| No live manager | With HR | No manager is set for you, so this goes straight to HR. |
| Past N working days | With HR | Your manager has not acted in {N} working days. HR can decide it now. |
| HR approved (Manager then HR) | Approved | Your manager cleared it on {date}. HR approved it on {date}. Your attendance has been corrected. |
| Unchanged, HR only | Waiting for HR / Not approved | Today's words, nothing added |

Form (S2): above the Send button a grey box and a button named for the person: Manager then HR: **Send to {Manager}** / "{Manager} clears it first, then HR decides. Nothing changes until HR says yes." Manager only: **Send to {Manager}** / "Nothing changes until {Manager} says yes." No manager: **Send to HR** / "No manager is set for you, so this goes straight to HR. Nothing changes until HR says yes." Unchanged or HR only: **Send to HR** / "Nothing changes until HR says yes." The manager's name is read live from `reports_to`; after a clear or decline it is read from the stored `alvoraa_mgr_step_by` (PRIV-6). The pill is 12 px (the prototype's deliberate difference from today's 11 px `.ac-tag`).

### 6.6 The monthly notice (slice 088), added 14 Dec on the founder's answer

**What it touches (read):** `register_notice.sheet_rows` builds the "Who filed it" cell (filer role, name only for a manager, filing date) and `_request_changes` reads the request columns (`register_notice.py:165-250, 563-595`); `rnSheetHtml` in `portal.js:7499-7509` draws the cell. The notice record (`Alvoraa Register Notice`, its change child table) and the print and sign flow are **not** touched.
**Change:** read `alvoraa_mgr_step`, `alvoraa_mgr_step_by`, `alvoraa_mgr_step_on` (guarded by `has_column`, as `request_fields` does) and, when the step is "Cleared", send `cleared_by` (full name) and `cleared_on` with the row; `rnSheetHtml` draws "Cleared by {name} · {date}" under the filer line. Not added to `CONFIRMED_CONTENT`, so the fingerprint of every notice already printed is unchanged. About 10 lines on the server, 3 in `portal.js`, one string in `hi.csv`, tests added to `test_register_notice_088.py`.
**Limit (OQ-11):** `_request_changes` skips requests the employee raised (`if r.owner == logins.get(r.employee): continue`). A clear exists only on an employee-raised request. So the line prints only if a request carrying a clear also qualifies for the notice, which today it cannot. I built the smallest thing that does what she asked and flagged the gap rather than widen the notice, because widening reverses counsel's 27 Nov line.

## 7 · Permission and visibility matrix

Roles. **Employee**: the person raising. **Line manager**: the employee's live `reports_to`, holding only the Employee role. **HR in scope**: HR User or HR Manager within `permitted_employees` (company, branch). **Store HR**: HR limited by a Branch User Permission. **Shift Supervisor**: a non-HR login a tenant gave submit to. **System Manager / CXO**: System Manager is "treated as CXO for now" and sees every company (`hrms/alvoraa_hr_core/access.py:244`). No other CXO role exists in the code I read. **Colleague / other manager / skip-level**: anyone else. The count of people per role at DTC: not checked.

| Action | Employee | Line manager | HR in scope | Store HR (other branch) | Shift Supervisor | System Manager / CXO | Colleague, other manager, skip-level |
|---|---|---|---|---|---|---|---|
| Raise own request | yes | yes (own) | yes (own) | yes (own) | yes (own) | yes | n/a |
| Read own request, status words | yes | yes (own) | yes (own) | yes | yes | yes | no |
| Read a report's manager-rule request (list) | n/a | **direct reports only** | their scope | their scope only | no (not built for them) | all | **no** |
| Clear or decline at level 1 | no (own: no) | **yes, direct reports, live, Active** | no (unless also the manager) | no | no | no (unless also the manager) | **no** |
| Mark manager proof check | no | yes, direct reports | no | no | no | no | no |
| Open the proof file | own (existing) | direct reports | scope | scope | as today | all | no |
| HR final step | no | no (unless HR too, not the clearer) | **yes**, not the clearer | in their branch | **no** on levelled rows, as today on empty rows | yes, not the clearer | no |
| HR's own proof check | no | no | yes | in scope | no | yes | no |
| Desk submit before manager acted | no | no | **yes, recorded "Skipped"** | their company (R5) | **no** | yes, recorded | no |
| See the decline reason | **yes (own)** | the one who declined; the current manager | **yes, in scope** | in scope only | **no** | yes | **no** |
| See "With managers" and "Declined by manager" | no | no | yes | in scope only | no | yes | no |
| See who verified the proof | **no** | the manager sees own check | yes | in scope | no | yes | no |
| Save the two settings | no | no | **HR Manager with company-wide reach only** | **no** | no | yes | no |
| Read the settings | no | no | HR Manager | HR Manager | no | yes | no |
| Write the 8 new fields by hand (REST, Desk, import) | **no** | **no** | **no** | no | no | no | no |

**Row-level rules.** Own record; direct reports (`reports_to` equals the caller, read live); HR scope = `permitted_employees` (company and branch). A skip-level manager is *not* a direct report even though the month view lets them open that person (`_subject`, `deep=True`, `442`; proven).

**Negative cases (the permission matrix is the feature).** Nobody outside the table reads the decline reason. No list, row, bell, toast or log carries a file name or URL. HR never sees a count, rank or sort by manager. A manager never reads a request of someone who is not their direct report. A Shift Supervisor never makes the final decision on a levelled request. An employee never sees who verified the proof.

## 8 · Epic and stories

**Epic E177.** *As the first client tenant (and any later tenant), HR can choose how an employee's attendance request is approved, so that a manager's word can count before HR decides, and everyone can see where a request stands.*

Personas: **HR Manager** (main), **Line manager**, **Employee**, **CXO** (record only), frontline employee on a 360 px phone.

| US | Story | Pts | Prototype | SEC / PRIV / OPS | ACs |
|---|---|---|---|---|---|
| US-1 | As an **HR Manager** I want to choose the rule and the HR wait in Organisation settings, so that DTC can run Manager then HR without a release | 5 | S1 | SEC-10, SEC-13; OPS-10, 11, 15, 17, 21 | AC-1 to AC-12 |
| US-2 | As **HR** I want the server to stamp the rule on each request when it is raised, from every door, so that a waiting request keeps its rule | 5 | - | SEC-1, SEC-2; OPS-12, 13 | AC-13 to AC-20 |
| US-3 | As an **Employee** I want my request to say who has it and since when, and to raise it again if declined, so that I do not call HR | 5 | S2 | PRIV-4; OPS-1 | AC-21 to AC-28 |
| US-4 | As a **Line manager** I want a list and a count of my direct reports' requests that need me, so that I see only mine | 3 | S3 | SEC-11; PRIV-3; OPS-2, 3 | AC-29 to AC-32 |
| US-5 | As a **Line manager** I want to clear a request for HR, so that HR sees only requests I stand behind | 5 | S3 | SEC-3, SEC-9, SEC-12; OPS-23 | AC-33 to AC-37 |
| US-6 | As a **Line manager** I want to decline with a reason the employee will read, so that they know what to fix | 3 | S3 | SEC-3; PRIV-2, 5 | AC-38 to AC-40 |
| US-7 | As a **Line manager** I want to open and verify the proof before I clear, so that my word means something | 5 | S5 | SEC-7; PRIV-4; OPS-4, 5, 6, 7 | AC-41 to AC-45 |
| US-8 | As an **HR Manager** I want my Approvals page to show only what I may decide, with one trail line each, plus read-only groups for requests with managers and declines | 5 | S4 | SEC-11; PRIV-2, 3; OPS-3, 16 | AC-46 to AC-51 |
| US-9 | As **HR** I want the final step to open only after the manager clears, when no manager exists, or after N working days, so that the manager step is real | 5 | S4 | SEC-4; OPS-17, 23 | AC-52 to AC-57 |
| US-10 | As **HR** I want Desk, REST and import to meet the same rules, with a skip recorded, so that the Desk is not a back door | 3 | S4, S6 | SEC-5; OPS-19 | AC-58 to AC-60 |
| US-11 | As **HR** I want one person never to do both steps, and to verify the proof myself on a cleared row, so that there are two sets of eyes | 5 | S4, S5 | SEC-6, SEC-8; OPS-6, 7 | AC-61 to AC-65 |
| US-12 | As **HR or an auditor (CXO)** I want the request record to say who did what under which rule, a year later | 3 | S6 | PRIV-6 | AC-66 to AC-69 |
| US-13 | As an **HR Manager** I want "Manager only", where the employee's manager decides and the day is corrected, so that a tenant with strong managers can skip the HR step | 5 | S1, S3 | SEC-13 | AC-9, AC-70 to AC-74 |
| US-19 | As an **Employee** with no app I want my printed monthly notice to say which manager cleared the fix and when, so that I can see who vouched for my day | 2 | - (notice sheet, slice 088) | PRIV-4, PRIV-6 | AC-95 to AC-99 |
| US-14 | As an **Employee** I want to raise the same day again after a manager decline or a withdrawal, so that "Raise again" works for every kind of request | 3 | S2 | - | AC-75 to AC-77 |
| US-15 | As an **Employee** I must not have my decline reason or my proof read by a colleague, so that my day stays private | 2 | S2, S3, S4 | PRIV-2, 4, 5; OPS-8 | AC-78 to AC-80 |
| US-16 | As a **Line manager** I must not be ranked or counted as slow, so that I am not judged on delay | 1 | S4 | PRIV-3; OPS-8d | AC-81 |
| US-17 | As **HR** I want an employee's punch fix or held-day request to go to the manager first and then to me, and manager- or HR-raised ones to come straight to me | 2 | S2, S3, S4 | SEC-1, SEC-4; OPS-23 | AC-14, 15, 74, 100, 101 |
| US-18 | As **DevOps / HR** I want the release to change nothing until the rule is switched on, and to be provably safe on a fresh site and a DTC copy | 3 | - | SEC-12; OPS-12, 14, 16, 18, 20, 21, 22 | AC-82 to AC-94 |

Total: **19 stories, 70 points.** No story is an 8. INVEST: US-13 is the least independent (it needs US-5's gates) and is last in order; it can ship alone without changing DTC's path. US-17 is small now that the held-day split is gone: it is the stamp for punch fixes and the order of the checks in `not_yours_yet`. US-15 and US-16 are "must not" stories, each tested.

**YouTrack-ready (import by hand; I created nothing).**

| Summary | Persona | Pts | Linked requirements |
|---|---|---|---|
| 177 settings: approval rule and HR wait, with cross-checks | HR Manager | 5 | SEC-10, SEC-13, OPS-10/11/15/17 |
| 177 stamp rule at raise, guard new fields | HR | 5 | SEC-1, SEC-2, OPS-12/13 |
| 177 employee status words, form routing, no-manager line | Employee | 5 | PRIV-4, OPS-1 |
| 177 manager list and count (scoped reader) | Line manager | 3 | SEC-11, PRIV-3, OPS-2/3 |
| 177 manager clears for HR | Line manager | 5 | SEC-3/9/12, OPS-23 |
| 177 manager declines with reason | Line manager | 3 | SEC-3, PRIV-2/5 |
| 177 manager proof check (own fields, own path) | Line manager | 5 | SEC-7, OPS-4/5/6/7 |
| 177 HR approvals page: decidable rows, trail, two read-only groups | HR Manager | 5 | SEC-11, PRIV-2/3, OPS-3/16 |
| 177 HR final-step gates (clear, no manager, N days) | HR | 5 | SEC-4, OPS-17 |
| 177 Desk/REST/import door and "Skipped" | HR | 3 | SEC-5, OPS-19 |
| 177 same person rule and HR's own proof check | HR | 5 | SEC-6/8, OPS-6/7 |
| 177 request record (six variants) | HR, CXO | 3 | PRIV-6 |
| 177 Manager only (server approval; can be switched on) | HR Manager | 5 | SEC-13 |
| 177 monthly notice names the manager who cleared, and the date | Employee, HR | 2 | PRIV-4, PRIV-6 |
| 177 raise again (overlap rule) | Employee | 3 | - |
| 177 must-not: decline reason and proof privacy | Employee | 2 | PRIV-2/4/5, OPS-8 |
| 177 must-not: no ranking of managers | Line manager | 1 | PRIV-3 |
| 177 punch fix and held-day request: manager first, then HR | HR | 2 | SEC-1, SEC-4 |
| 177 release safety and rehearsal | DevOps | 3 | OPS-12/14/16/18/20-22 |

## 9 · Acceptance criteria

Oracle in every line: a stored value, a document state, a payload text, a security-log line, a count, or the text on the prototype-matched screen. **Every refusal test must also assert that nothing was written** and must be seen to fail once with the gate removed (CLAUDE.md §0.5). Test site needs the people listed in 01c §8, plus the rule set. "Manager" below means the live `reports_to` holding only the Employee role.

### Settings (US-1)
- **AC-1** Given a fresh site with neither key stored, when the rule reader and the wait reader run and an employee raises a request, then the rule reads `unchanged`, the wait reads 2, and the new request's `alvoraa_approval_rule` is empty.
- **AC-2** Given an HR Manager with company-wide reach, when they save the rule as each of `unchanged`, `hr_only`, `manager_then_hr`, then `get_org_setting` returns that value, the response is `{"ok": true}`, and exactly one `Version` row (user, time, key, old, new) exists per real change; saving the same value again adds none.
- **AC-3** Given any caller, when the rule is saved as blank, as the label "Manager, then HR", as `manager-then-hr` or as 5, then it is refused with the SEC-18 sentence, the stored value is unchanged, and one security-log line is written.
- **AC-4** Given an HR User, a store's HR Manager (Branch User Permission) and an Employee, when each saves either key, then each is refused and nothing is stored.
- **AC-5** Given an HR Manager, when the wait is saved as 1 and 10, then both are stored. When saved as 0, 11, 2.5, " 2", -1, blank and "abc", then each is refused and the stored value is unchanged.
- **AC-6** Given rule `manager_then_hr` and employee window 3, when the wait is saved as 4, then it is refused with the sentence naming 3; 3 is accepted. Given window blank, 10 is accepted.
- **AC-7** Given rule `manager_then_hr` and wait 4, when the window is saved as 3, then it is refused naming the wait field and 4; 4 is accepted; 0 is refused with the "at least 1" sentence; blank is accepted. Given rule `unchanged`, window 0 is accepted as today.
- **AC-8** Given window 0, when the rule is saved as `manager_then_hr`, then it is refused with the prototype sentence. Given window 1 and no stored wait (so 2), the same save is refused naming the wait (my extension, OQ-4).
- **AC-9** Given an HR Manager with company-wide reach, when the rule is saved as `manager_only`, then it is stored and read back, one `Version` row is written, and the same cross-checks as `manager_then_hr` apply (AC-6 to AC-8). (Changed 14 Dec: the counsel hold is lifted.)
- **AC-10** Given the Organisation settings page at 360 px and 1280 px, then the card "Attendance rules" shows the legend "Who approves an attendance request an employee raises", four radios in the order Unchanged, HR only, Manager then HR, Manager only, with their descriptions, the two hint lines word for word, the wait field only when "Manager, then HR" or "Manager only" is chosen, and the matching "Saved." line after each save. A user without rights sees the radios disabled and the existing line "Only HR with company-wide access can change these."
- **AC-11** Given a request waiting under a manager rule, when the wait is changed from 2 to 5, then the "Becomes yours on" date for that request moves, and the request row's `modified` is unchanged (nothing was written to any request).
- **AC-12** Given rule `manager_then_hr` and wait 2, when a request is read on a holiday list with a holiday in between, then the date counts working days on the employee's own list (or says calendar days when the person has none), the same as the existing function.

### Stamping and the guard (US-2, US-17)
- **AC-13** Given tenant rule `manager_then_hr`, when an employee raises an ordinary request through `raise_correction`, then `alvoraa_approval_rule` is "Manager then HR" and the other seven new fields are empty.
- **AC-14** Given tenant rule `manager_then_hr` (or `manager_only`), when each of these is created, then each stores "HR only": `raise_for_report` by a manager; `held_team.send_held`; `held_team.send_bulk`; a request created in Desk by HR; a punch fix filed by HR for an employee.
- **AC-15** Given tenant rule `manager_then_hr`, when the employee raises through `raise_correction` or the punch-fix sheet (a) an ordinary request, (b) a request for a Held day with a missing time, (c) a typed-time punch fix on an ordinary day, then each stores "Manager then HR".
- **AC-100** Given tenant rule `manager_only`, when the employee raises the three kinds in AC-15, then (a) stores "Manager only" and (b) and (c) store "Manager then HR".
- **AC-101** Given an employee-raised punch fix or held-day request stamped "Manager then HR", then HR (in scope) cannot approve it before the clear, no live manager, or N working days (the manager route is tested before the "Only HR decides a punch fix" clause, `attendance_correction.py:2026`); a non-HR caller is still refused with that sentence; after the clear HR approves through the card with its `seen` token, `punch_fix.apply` corrects the day, and the clear (written with `db_set` and no change to `modified`) does not make the token stale.
- **AC-16** Given tenant rule `unchanged`, when every request in AC-13 to AC-15 is created, then all eight fields are empty, and `not_yours_yet` and `decide` give the same answers as before (the existing suites in AC-86 pass unedited).
- **AC-17** Given tenant rule `hr_only`, when an employee raises any request, then it stores "HR only".
- **AC-18** Given tenant `manager_then_hr`, when an employee sends REST `POST` for a new request with rule "HR only", `alvoraa_mgr_step` "Cleared" and `alvoraa_mgr_step_by` set to the manager, then the stored rule is the tenant's and all manager-step and manager-proof fields are empty.
- **AC-19** (changed 17 Dec 2026, ALV-699, her decision) Given a draft request, when the employee, the manager and an HR Manager each send REST `PUT` changing any one of the 8 fields, then the save is not refused, the STORED values stay exactly as they were, and one security-log line per attempt exists when the value sent was not empty (assert the line is in the file, not only that `log_refusal` was called; ALV-391). Reason: a form HR opened before the manager acted cannot be told from a hand edit, so the stored value always wins.
- **AC-20** Given the rule key set directly to "banana" in the database, when a request is raised, then it is stamped "Manager then HR" and one security-log line is written.

### Employee (US-3, US-14)
- **AC-21** Given an employee in each of the nine situations in 6.5, when they open the month list, the day panel and the request list, then the pill and the line are exactly the table's text (parametrised; the oracle is the payload text and the rendered text).
- **AC-22** Given one request, then the pill is identical in the `month`, `my_requests`, Inbox "my requests" and held-day sheet payloads, and `portal.js` contains none of the literals "With your manager", "Not cleared by your manager" or "HR decides next" (static check).
- **AC-23** Given rule `unchanged` or `hr_only`, then the employee sees "Waiting for HR" and "Not approved" exactly as today (existing tests unedited).
- **AC-24** Given the four routing cases in 6.5, then the grey box text and button name match the table. For "no manager", the button reads **Send to HR** and the box carries the no-manager sentence.
- **AC-25** Given an employee with no live manager under `manager_then_hr`, when HR opens the request, then HR may decide at once and the record says "None. No manager was recorded for the employee." (the prototype's variant e).
- **AC-26** Given a request with a manager decline, then the day panel shows the reason, "Nothing was changed on your day. You can raise it again." and a **Raise again** button; pressing it opens the form for the same day with the reason above it; sending makes a new request (new name) while the old stays Declined with its reason.
- **AC-27** Given a request with the employee in "With your manager, then HR", when they press "Take it back", then the status is Withdrawn, the row leaves the manager's and HR's lists, and counts fall by one; after a manager decline, `withdraw` is refused with: "Your manager has already declined this one, so it cannot be withdrawn. Raise it again if the day is still wrong." (new sentence; today's says "HR", `attendance_correction.py:1413`).
- **AC-28** Given a 360 px phone, then the pill is at least 12 px, 44 px targets, and the Hindi draft wraps to a second line without clipping (visual check). Colour is never the only signal: every pill has words.

### Manager (US-4 to US-7)
- **AC-29** Given a manager with direct reports A and B and a skip-level person C, each with a waiting request stamped with a manager rule, raised by the employee, when the manager's list is read, then only A's and B's appear, the count equals the list length, and the query count is the same for 1 and for 400 requests.
- **AC-30** Given that list, then each row shows day, now, "Asks to add", the reason note, the proof line, and buttons **Clear for HR** and **Decline** (Manager then HR) or **Approve** and **Decline** (Manager only), with the group note "Clearing sends it to HR. HR makes the final call and corrects the day." or "Approving corrects the day. You cannot take it back here."
- **AC-31** Given a manager who raised a request for a report of their own, then it appears in the group "Not yours to clear" with "You raised this one. Your own manager clears it, so it is not in your number." and is not counted.
- **AC-32** Given rule `unchanged` or `hr_only`, then the manager sees no attendance-fix group and the empty text "In this setting HR decides attendance fixes, as it does today, so none come to you." Given nothing waiting under a manager rule, the text is "Nothing is waiting for you." plus "Attendance fixes from your team that need you will appear here."
- **AC-33** Given a levelled request, when its live manager clears it (with the proof step done or not needed), then `docstatus` is 0, `alvoraa_review_status` is "Waiting", `alvoraa_mgr_step` is "Cleared", `alvoraa_mgr_step_by` is the manager's login, `alvoraa_mgr_step_on` is set, no Attendance row is created or changed, the toast reads "Cleared. It is now with HR.", and the response contains no HR-only data.
- **AC-34** Each of these is refused with a plain sentence, writes nothing, and writes one security-log line (the "name that does not exist" case gets the out-of-scope sentence, so names cannot be walked): a skip-level manager; a colleague; a former manager after `reports_to` moved (and the new manager is allowed); a manager whose Employee is Left with a login still enabled (and the request reads "no manager"); the employee; an HR person who is not the manager; the request's raiser; an unknown name; a request already cleared, declined, approved or withdrawn; a request stamped "HR only" or empty; a GET call; a Workflow-on site (AC-83).
- **AC-35** Given two managers' calls arriving together for one request (the manager's two browser tabs), then one clear is stored, the other gets "already cleared", and `alvoraa_mgr_step_on` is written once.
- **AC-36** Given a cleared request, when the employee (REST), HR in Desk, or a second file attached changes it, then the clear is no longer valid: HR cannot decide it, the employee reads "With your manager, then HR", it returns to the manager's list, and the manager's old proof check no longer counts. The test covers all three triggers.
- **AC-37** Given a manager with an Employee role and no submit permission, when they clear, then `frappe.has_permission("Attendance Request", "submit")` was never needed and no `ignore_permissions` ran (the source test, AC-86).
- **AC-38** Given a levelled request, when the live manager declines with a reason of 1 to 140 characters, then `docstatus` is 0, status is "Declined", `alvoraa_review_note` is the trimmed reason, `alvoraa_reviewed_by/_on` are the manager and the time, `alvoraa_decided_as` is "Manager", `alvoraa_mgr_step` is "Declined", and the toast is "Declined. They will see your reason. HR can read it too."
- **AC-39** Given an empty reason, a reason of 141 characters, or spaces only, then the decline is refused with "Write a short reason first." on the screen and a server sentence, and nothing is written. The decline box asks "Why are you declining? {name} will read this."
- **AC-40** Given a manager decline, when HR tries to approve or decline it, then HR gets the existing "already decided" sentence (`attendance_correction.py:2263-2267`) and nothing changes.
- **AC-41** Given a request with exactly one private file the manager has not opened, then the row shows "Proof attached · View · Open the proof and mark it verified to clear this." with **no Clear for HR button**; "Mark proof verified" without opening is refused ("Open the proof first, then mark it verified."); opening through `open_evidence` writes one view-log row for the manager; verifying writes `alvoraa_mgr_proof_by/_on/_file` and **not** slice 103's three fields; then "✓ Verified by you, {date}" shows and **Clear for HR** appears. The toast after verifying: "Proof marked verified. It is not approved yet."
- **AC-42** Given a file exists and the manager has no valid check, when the clear endpoint is called directly, then it is refused; likewise when the request is stamped "proof required" and has no file ("This request needs proof and has none. Decline it, or ask HR to attach proof first.", Decline stays), and when there is more than one file (new sentence: "This request has more than one file, so it cannot be cleared here. Decline it, or ask HR."; needs her wording).
- **AC-43** Given no file and proof not required, then the row says "No proof asked for this one (optional at this company)." and Clear is available at once.
- **AC-44** Given a fresh site, an Employee-role manager opens their direct report's proof through `open_evidence` (ok), and a colleague opening the same file is refused and logged. If the first step fails, the fix is a scope check for direct reports, never a wider role (OPS-4). **This test settles an unknown; it must be written first.**
- **AC-45** Given a manager who cannot open the proof (refused by permission), then the row shows the refusal sentence, nothing is cleared, and after N working days HR may decide (AC-54).

### HR (US-8 to US-11)
- **AC-46** Given HR in scope, the Approvals page counts and lists only decidable rows: cleared; raised by a manager or HR (punch fixes they raised included); no live manager; past N working days. Rows with a manager are not in the list and not in the menu badge. The badge equals the list, and the query count is equal for 5 and 200 requests.
- **AC-47** Given those rows, each carries one trail line with these exact words: "Cleared by {name}, {date}" · "Punch fix. No manager step." (only for a punch fix HR raised) · "Raised by this person's manager. No manager step." · "No manager is recorded for this person." · (amber) "This person's manager has not acted in {N} working days. You can decide it now."
- **AC-48** Given requests with managers, then "With managers" is collapsed with a count only, and opened shows at most 20 rows, oldest request first, each "With {manager}. Becomes yours on {date}.", then "and {n} more". The note reads "Not in the number on the menu. Each becomes yours if the manager has not acted in {N} working days."
- **AC-49** Given declines at the manager step, then "Declined by manager" shows only those with `alvoraa_mgr_step_on` in the last 14 days, read only with no button, each "Declined by {manager}, {date}: “{reason}”", and the note "Read only. A manager’s decline is final. The employee can raise the day again, and it comes to you only after the manager clears it. Shown for 14 days." On day 15 the row is gone from the list and the record still shows it. A store HR person from another branch, HR of another company and a Shift Supervisor see none.
- **AC-50** Given HR who cleared a request as the employee's manager, with another in-scope HR person set, then the row is in "Not yours to decide" with "You cleared this as the manager. Another HR person decides it." and has no Approve. With no other HR person, the row stays decidable with the amber trail "You cleared this as the manager. No other HR person is set, so you can decide it. The record will say so."
- **AC-51** Given HR approves a row past N working days, then the toast reads "Approved. The record says the manager did not act in {N} working days."
- **AC-52** Given a request with a manager, when HR approves it through `decide`, `approve_verified` or Desk before the clear and before N days, then the portal refuses with the sentence naming the manager and the date, the bulk call leaves the row out as "not yours yet", and nothing is written. (Desk by HR is AC-58.)
- **AC-53** Given a valid clear, when an HR person other than the clearer approves, then `docstatus` is 1, the Attendance row is corrected, `alvoraa_decided_as` is "HR", and the record reads "Approved by {HR}, {date}".
- **AC-54** Given no live manager (no `reports_to`, Left, login disabled, or the employee is their own `reports_to`), HR may approve at once and the server writes `alvoraa_mgr_step` "No manager". Given a live manager and N working days, HR may approve on the day N working days after `creation` and not the day before; with N = 1 and N = 5 the dates differ; "Not acted" and `alvoraa_mgr_wait_days = N` are stored; a later change of N does not alter them.
- **AC-55** Given HR declines a levelled request (same gates as approve), then a reason is required (existing) and the manager step is stamped as in AC-54.
- **AC-56** Given a Shift Supervisor holding submit, when they approve or decline a levelled request in the portal or in Desk, then they are refused; on an empty-rule request they act as today.
- **AC-57** Given HR's approve and the manager's clear or decline sent at the same moment, then one wins and the other gets an "already" sentence; the row is locked.
- **AC-58** Given HR (company in scope) submits a not-yet-cleared levelled request from Desk, REST (`frappe.client.submit`) or Data Import, then it is approved and `alvoraa_mgr_step` is "Skipped"; the record reads "Skipped. HR approved it from the Desk before the manager acted." A Shift Supervisor doing the same is refused and logged.
- **AC-59** Given Desk submit by HR of a request with a valid clear, no manager, or past N days, then the outcome is respectively kept, "No manager", or "Not acted" with N.
- **AC-60** Given a tenant Workflow on Attendance Request, then the existing refusal (ALV-434) stands (AC-83).
- **AC-61** Given a manager who is also HR clears, then tries the HR step with another in-scope HR person: refused in the portal, in bulk and in Desk. With a second HR person only in another company: allowed, and the record line reads "Approved by {name}, {date}. No other HR person was set, so the same person did both steps." With none: the same.
- **AC-62** Given a cleared request with a file, then HR's row says "Proof attached · View · Manager checked: {name}, {date} · Open the proof and mark it verified to approve this." and **has no Approve button and no tick** until HR has opened and verified; the server also refuses (decide, `approve_verified`, Desk).
- **AC-63** Given the manager verified and cleared, when HR runs `approve_verified` on the row without verifying, then it is left out "not marked verified"; after HR verifies, it is approved. The tick box is shown only on rows HR verified itself, and the button reads "Approve {n} verified".
- **AC-64** Given a row with no manager step (no manager, skipped, silent, HR-raised or manager-raised), then proof works exactly as slice 103 today (verify optional).
- **AC-65** Given slice 103's `guard_proof_fields`, then it still runs last in `validate` and its tests pass unedited.

### Record (US-12)
- **AC-66** Given the six prototype variants (cleared then approved; manager declined; Desk skip; manager silent; no manager; same person), then the request block shows these lines, in this order, with the exact words of the prototype: Raised by · Rule when it was raised · Manager step · Proof · HR step · Result.
- **AC-67** Given the employee's own view, then the Proof line is not sent or shown (OQ-3 default). HR's view shows it.
- **AC-68** Given a decided request, when `reports_to`, the rule, the wait and the clearer's role are changed, then the record lines are word for word the same (built from stored fields only).
- **AC-69** Given a request raised before this release, then the record shows "Rule when it was raised: not recorded" and no manager line.

### Manager only (US-13)
- **AC-70** Given the rule saved as `manager_only` through the settings save, when the live manager presses **Approve** on a direct report's levelled request, then `docstatus` is 1, the Attendance row is corrected, `alvoraa_decided_as` is "Manager", `alvoraa_reviewed_by` is the manager, `alvoraa_mgr_step` is "Cleared", and the employee reads "Your manager approved it on {date}. Your attendance has been corrected."
- **AC-71** Given the same, then every refusal in AC-34 applies, plus the proof rule (AC-41, AC-42).
- **AC-72** Given the same, then HR may decide only after N working days (AC-54) and before that is refused.
- **AC-73** The only place in the slice's code that runs with `ignore_permissions` (or sets the system user) is one named function, with SEC-3's gates before it; the source test `test_this_module_never_ignores_permissions` (`tests/test_attendance_correction.py:1063`) is changed on purpose to allow that one name and fails if any other appears.
- **AC-74** Given tenant rule `manager_only`, an employee-raised punch fix or held-day request is stamped "Manager then HR" (AC-100): the manager sees **Clear for HR** (not Approve), the manager's approve is refused on it, and HR approves (OQ-5, decided 14 Dec).

### Raise again (US-14)
- **AC-75** Given an ordinary request declined at the manager step or withdrawn by the employee, when the employee raises the same day again, then it is accepted (overlap rule loosened for these two cases only); and when the earlier request was **declined by HR**, it is still refused (slice 096's decision stands; `test_bulk_fix_096.py:176` passes unedited).
- **AC-76** Given a raise-again outside the employee's filing window, then the existing window sentence appears ("HR can still fix it: tell HR which day it was and why."). Held days are exempt as today (`refuse_own_day_outside_window`, `1716`).
- **AC-77** Given a declined or withdrawn request, then it does not count against the monthly limit (`held_day.py:343-347`, proven) and the new one counts once.

### Privacy and logs (US-15, US-16)
- **AC-78** Over real HTTP, as a colleague, another manager, a skip-level manager, a store HR person of another branch and a Shift Supervisor, every endpoint this slice touches returns no decline-reason text; as the employee and as in-scope HR the reason is present.
- **AC-79** The payloads of `to_review`, the manager list, `my_requests`, `month` and the Inbox contain no `file_name`, `file_url` or `/private/`; as the employee, they contain no verifier name or login at either level.
- **AC-80** Given a refused decline, the captured security log has the rule, endpoint, doctype, name and user only, and none of: the reason, times, a person's name, a file name. No clear, decline or verify creates an Email Queue or Notification Log row (counts equal before and after, as `test_held_team_086.py:~410`).
- **AC-81** The "With managers" and "Declined by manager" responses carry no per-manager count or grouping; rows follow request date; no screen sorts or totals by manager.

### Release and operations (US-18)
- **AC-82** Given a site built the way CI builds it (`install-app`, `after_install`), the 8 fields exist on Attendance Request with no default; a request created before the fields reads as empty rule; the test fails when one field is removed.
- **AC-83** Given a tenant Workflow on Attendance Request, then clear and decline are refused with the ALV-434 sentence and nothing is written.
- **AC-84** Given a DTC copy restored to a throwaway site (OPS-18), after migrate: the 8 columns exist and are empty on every old row; the count of Waiting requests is the same before and after; the approvals counts match; with the rule unset an old waiting request shows the same buttons; migrate time is written down. The 149 November requests filed centrally stay empty-rule and show no "Cleared by" line.
- **AC-85** Given the approvals page, the two HR groups and the manager list, then the query count with 5 requests equals the count with 200 (400 for the manager list), with no cache and no index added. The working-day boundary is computed once per distinct holiday list and raise date, not once per row.
- **AC-86** The existing suites pass with no test edited except the one named in AC-73: `test_decided_as_045`, `test_decline_scope`, `test_decide_now_068`, `test_approvals_099`, `test_approvals_personas_099`, `test_count_matches_list_045`, `test_attendance_proof_103` (a, b, c), `test_punch_fix_087`, `test_bulk_fix_096`, `test_held_team_086`, `test_withdraw_after_decline`, `test_org_settings_allowlist_012`, `test_employee_window_084_independent`, `test_org_setting_scope_030`.
- **AC-87** The manager's Approvals page loads in 2.5 s or less p95 on a 3G profile (one timed run at build); the HR page and the settings save meet the 1.5 s and 500 ms budgets.
- **AC-88** The diff adds no new file, library, image, upload type, size rule or nginx rule, and no new DocType, cache, export, public route or model prompt (PRIV-1, OPS-1, OPS-9).
- **AC-89** No patch, migration step or hook writes either settings key; a grep of the diff for `set_default` on the two keys finds only `set_org_setting`. The release leaves both keys unset (OPS-20).
- **AC-90** Setting the rule back to `unchanged` leaves every stamped request with its own rule and changes no request row (OPS-21).
- **AC-91** The two monitoring counts are `attendance_levels.monitor_waiting` (waiting past N days; the oldest age in calendar days) and `attendance_levels.monitor_hr_without_manager_step` (HR decisions in the last 14 days, by the stored word Skipped, Not acted, No manager), run once on seeded data in `test_levels_177_fixes.Alv702Monitor`. Counts only; neither lists managers or requests (OPS-22). Run with `bench --site <site> execute alvoraa_portal.attendance_levels.<name>`.
- **AC-92** The new code never reads `leave_approver` (grep finds none in `attendance_correction.py` or `attendance_proof.py`).
- **AC-93** Given a levelled request and an identical request with an empty rule, both approved by HR, then **which rows are on the monthly notice is decided exactly as today** (the qualifying rule in `register_notice._request_changes` is not changed), and the only difference on a sheet is the new clear line (AC-95). A request with no clear prints word for word as before.
- **AC-94** Given an employee's waiting request and a manager who tries `raise_for_report` for the same day, then the manager is refused by the existing overlap check ("already has a request waiting"), so no duplicate exists; the reverse order is refused likewise.

### Monthly notice (US-19, founder answer 14 Dec)
- **AC-95** Given a notice row (an approved change filed by somebody other than the employee) whose request carries `alvoraa_mgr_step` "Cleared", `alvoraa_mgr_step_by` and `alvoraa_mgr_step_on`, when `sheet_rows` builds it, then the "Who filed it" cell has a second line "Cleared by {manager full name} · {date}" (date as `rnNice` draws it), after the filer and filing date; the printed sheet shows the same.
- **AC-96** Given a request with no clear, an empty-rule request, a punch-change row, or a site where the new columns do not exist yet, then the sheet is word for word what it is today and `test_register_notice_088.py` passes unedited.
- **AC-97** The new line carries the manager's name and the date only: no decline reason, no proof check, no file name, no HR name. HR stays "HR" with no name (088 decision, `rnSheetHtml`).
- **AC-98** Given a notice printed before the clear fields were filled or before this release, the content fingerprint `_content_hash` of that request is unchanged, so no earlier notice is shown as "changed after printing". (The clear fields are not added to `CONFIRMED_CONTENT`.)
- **AC-99** The string "Cleared by {0}" goes through `rnT` and is in `translations/hi.csv`; the sheet still fits one A4 line per cell at the existing width (visual check on a printed preview).

## 10 · Edge cases

| Case | What happens | AC |
|---|---|---|
| No manager recorded | Goes to HR at once; form and pill say so | AC-24, 25, 54 |
| Manager left, login still on | Counts as no manager (Active and enabled are checked) | AC-34, 54 |
| `reports_to` changes before the clear | New manager clears; old one refused; request enters the new manager's list | AC-34 |
| `reports_to` changes after the clear | The clear stays valid (stored fact). The clearer is kept for the same-person rule | AC-68 |
| `reports_to` set later on a request that had none | Request moves to the new manager's list if nobody acted. Said plainly; rare | AC-34 |
| Employee is their own `reports_to`; two people report to each other | No eligible manager for the self case; the mutual case works (each clears the other's), nobody clears their own | AC-54, AC-34 |
| Manager is also HR | Clears as manager; another HR person decides; if none exists the same person may, and the record says so | AC-61 |
| Only one HR person in the tenant | As above | AC-50, 61 |
| HR acts from Desk, REST, import before the manager | Allowed for HR, recorded "Skipped"; nobody else | AC-58 |
| Bulk and held-day sends by a manager | Stamped "HR only" and go to HR, whatever the rule | AC-14 |
| Punch fix raised by the employee | Manager first, then HR (in Manager only too) | AC-15, 100, 101 |
| Punch fix raised by HR or a manager | HR only | AC-14 |
| Held-day request by the employee | Manager first, then HR | AC-15, 100 |
| In-flight requests at switch-on | Empty rule, today's behaviour, no "Cleared by" lines | AC-16, 84 |
| Rule changes while a request waits | The request keeps its stamped rule | AC-90 |
| Wait changes while a request waits | Date moves (design decision 5); the record keeps the stored N only once HR stepped in | AC-11, 54 |
| Window lowered below the wait, or window 0 under a manager rule | Refused naming the wait field, on every save that could cause it | AC-6 to 8 |
| Proof checked by both | Manager's check in its own fields, HR's in 103's fields; neither counts as the other | AC-41, 62, 63 |
| Withdraw and raise again | Allowed for every kind; HR-declined still blocked | AC-26, 27, 75 |
| Manager silent past N, then acts | Allowed until HR decides; first one wins | AC-57 |
| Cleared request edited | Clear voided; back to the manager | AC-36 |
| Half-day and multi-day requests (up to 7 days) | Levelled the same way; one clear per request | AC-33 |
| Day already on a final slip | HR's existing blocked states stand; the manager can still clear or decline | unchanged |
| Employee leaves while waiting | Request stays on the record; manager list shows only Active employees; HR decides as today | AC-29 |
| Employee with no holiday list | N counts calendar days and says so (existing basis text) | AC-12 |
| Time zone and DST | Dates are working days in the site's date; times in the record are stored datetimes, shown as dates only | AC-66 |
| Re-hired employee | A new Employee record has its own `reports_to`; nothing carries over | not applicable |
| Duplicate or concurrent requests | Existing overlap check and row lock | AC-35, 57, 94 |
| Cancelled after approval from Desk | Existing `on_cancel` writes "Declined"; not changed | unchanged |
| Cross-company manager | Kept as today (01c Q5); count pairs on DTC before switch-on | OQ-6 |

## 11 · Non-functional requirements

| Item | Number for this slice |
|---|---|
| Volume | DTC about 490 active staff (memory, 13 Dec; not checked). A manager has at most their team (design for 400). Approvals page reads at most 100 rows (`to_review` `limit=100`, `portal.js:8121`) |
| List sizes | "With managers" and "Declined by manager": at most 20 rows each plus a count, one grouped query each, the limit inside the query (OPS-3) |
| Query count | Same for 5 and 200 requests on HR groups; same for 1 and 400 on the manager list (AC-85). The existing `_with_decide_flag` memo (`2091`) does not cover a per-row holiday read; the boundary is computed once per holiday list and raise date |
| Response time | HR and manager views p95 ≤ 1.5 s broadband; manager page ≤ 2.5 s on a 3G profile; each endpoint call ≤ 500 ms; settings save ≤ 500 ms (`nfr-budget.md` §2) |
| Background work | None. No job, queue, scheduler entry, cache or index (OPS-3, 16) |
| Retention | Attendance records at least 5 years from the last entry (counsel, 21 Nov 2026, relayed; unsigned). No purge job touches Attendance Request (01c §3). Nothing new is deleted |
| Sensitive data | Decline reason is free text about a person's day and can carry health or family facts: treated as confidential; read only by the people in section 7 |
| Payload | Adds a few strings and one row type to `portal.js` (1,614,680 bytes today, OPS-1); no new asset |

## 12 · Migration and backfill

**Existing tenants: nothing is created, defaulted or recomputed.** Eight columns are added by `after_migrate` (`ALTER TABLE`). Every old row has empty values, and empty means today's rule, for ever (OPS-12). Both settings keys are unset, which reads as "Unchanged" and wait 2. The in-flight rows stay on today's rule even after a tenant switches on.
**Rollback:** set the rule to `unchanged` (one setting, no deploy, no data change, AC-90). Release rollback is "redeploy the previous tag with migrations off"; the extra columns stay and are harmless. Not checked: that the previous tag exists in the registry production pulls from (OPS-21).
**DTC switch-on is a separate step on her word, never in the deploy** (OPS-20). Before it, count on a DTC copy: active employees whose `reports_to` is Left or has no login; how many differ between `reports_to` and `leave_approver`; whether any HR login is also somebody's manager; that the 149 November requests stamp empty. Not reachable from here, so not checked.

## 13 · Notifications and messages

**What exists today (checked):** no code in `attendance_correction.py` or `attendance_proof.py` sends an email or writes a Notification Log (grep, 0 hits). The bell is a count of what the viewer can press (`inbox_api.py:883-960`). Held-day notices go through `held_reminders.py` (type Alert, never emailed) and `punch_fix.ask_hr` sends HR a bell (`punch_fix.py:1396`); neither is changed. Email is muted on production.

**New in this slice: no new notice, no email.** The manager's menu number and Approvals list (SEC-11) are their "bell". The employee reads the status on the Attendance page. This is a recommendation to the founder (a manager decline sends the employee nothing in the bell, as an HR decline sends nothing today; if she wants a bell, PRIV-2 allows a line that says the state, never the reason: "Your manager did not clear your request for {day}").

On-screen messages (English, from the prototype): "Cleared. It is now with HR." · "Declined. They will see your reason. HR can read it too." · "Approved. The day is corrected." (Manager only) · "Approved. The employee is told." · "Approved. The record says the manager did not act in {N} working days." · "Approved. The record says you cleared it and decided it, because no other HR person is set." · "Proof opened. It is logged that you looked." · "Proof marked verified. It is not approved yet." · "Taken back. Nothing was changed on your day." · "Sent. It is with {name}." / "Sent. It is with HR." **Must never leak:** the decline reason to anyone but section 7's people; a file name or URL in a toast, list or log; who verified the proof to the employee; a manager's name in any count.

## 14 · Localisation and accessibility

Every string goes through `__()` on the server and `drT()` in `portal.js` (`portal.js:17687`), and joins `translations/hi.csv`. **Hindi: the prototype's drafts for 31 phrases exist** (machine-drafted, Hindi switch in the prototype) and are listed in `prototype-v2.html` (the `HI` table). The other strings (the settings card text, trail lines, the refusal sentences, the new withdraw sentence) have no Hindi draft yet. **A native reader must check all of it before release.** Today all users are English (ALV-462), so Hindi ships later; Hindi runs about 30 percent longer, and the pill wraps to a second line. Dates read "Wed 9 Dec" (`formatdate "EEE d MMM"`, as `attendance_correction.py:1752`). Times follow the existing 12/24-hour setting. Accessibility: radios and ticks are real inputs with spoken names; the decline box has a label and an alert; 44 px targets on the phone, 34 px on laptop rows; text at least 12 px, field text 16 px; colour never alone; dark theme uses the same tokens. A frontline worker with no laptop does everything on a 360 px phone; no stepper graphic.

## 15 · Audit and traceability of the data

Stored on the request, never rebuilt: rule when raised; manager step (outcome, who, when, N); manager proof check (who, when, which file); decline reason, decider and time (existing fields); HR decider, time and capacity (existing). The record view reads only these (PRIV-6). Refusals go to the security log, which rotates at about 2 MB (`access.py:45-50` per 01c; not re-read), so the durable evidence is the fields. Setting changes: one `Version` row each. **Known gaps:** a clear that is voided and redone overwrites the earlier clear (written with `db_set`, no history row; the Version history of a normal save still exists because `track_changes` is on); a Desk skip is recorded per request but nothing alerts anyone (accepted by the founder, 01c §12).

## 16 · Compliance-impact sub-analysis

I am not a lawyer. Counsel's notes below are relays through the founder, not signed letters.

### 16.1 Data touched

| Field | Class | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Rule in force when raised | internal | Decide who may act | Employer's record of its own process | Yes, one value |
| Manager step (outcome, who, when, N) | internal, about the manager's act | Show who vouched for the day | Employment record; counsel 21 Nov: who asked, who approved, timestamps | Yes |
| Manager proof check (who, when, file name) | internal | Prove the manager looked | Same | Yes |
| Decline reason | **confidential** (free text about the employee's day) | Tell the employee why | Same | No: the existing field `alvoraa_review_note` |
| Verifier name on the employee's screen | - | - | - | **Not sent** (PRIV-4) |

No new data about a new person is collected. The outcome is impossible without the manager's identity and time: the audit answer is the whole point.

### 16.2 Obligations engaged

| Obligation | Source | What this slice must do | Feature that does it |
|---|---|---|---|
| Log who asked, who approved, when, why, before and after | Counsel 21 Nov (relayed) | Keep both steps on the record | Stored fields; record view |
| Second approver "helps where a change triggers overtime" | Counsel 21 Nov (relayed) | Offer it, do not require it | The rule and the manager step |
| HR-changed time goes on the notice; unchanged employee-requested punch stays off | Counsel 27 Nov (relayed) | Which rows are on the notice does not change; a row that carries a clear names the manager and the date (founder, 14 Dec) | AC-93, AC-95 to 99 |
| DPDP 6(1)(b) access control, 6(1)(c) logs of access, 6(1)(e) one year | Baseline §2 (stale: last verified 24 Aug 2026; 01c flagged it) | Limit who reads the reason and proof; log opens | Section 7; `open_evidence` view log |
| Check `compliance-feature-map.md` first | - | Not re-specified | The proof view log is slice 081 and 103; reused |

### 16.3 Visibility delta

New: a line manager (Employee role only) can now read and act on a direct report's request and open the proof file. HR sees decline reasons for 14 days. **Must not:** colleagues, other managers, skip-level managers, other branches' HR, a Shift Supervisor, any log, bell or file name list (section 7).

### 16.4 Decision automation

None. The system decides nothing about a person: every step is a named human. The employee is told in words who has it, can read the decline reason, and contests by raising again; HR sees every decline with its reason. No scoring, no inference, no AI.

### 16.5 Retention and deletion

Nothing changes: five years from the last entry; no purge touches the request. An erasure request cannot remove an attendance record that bears a pay decision.

### 16.6 ⚠ Open compliance questions

| Question | Who decides | What it blocks |
|---|---|---|
| ~~⚠ COMPLIANCE 1~~ **Answered 14 Dec (founder):** the notice names the manager who cleared, and the date. Built as US-19. Remaining question: OQ-11 (employee-raised, cleared requests are not on the notice at all) | Founder with counsel | Whether the line ever prints for DTC's main case |
| ~~⚠ COMPLIANCE 2~~ **Answered 14 Dec (founder, relaying counsel):** a manager's approval alone is valid evidence. The SEC-13 hold is lifted. Not a signed letter; the spec does not restate it as law | - | Nothing. Still open under it: whether such a fix stays off the notice (OQ-11) |
| ⚠ COMPLIANCE 3: baseline DPDP table stale (24 Aug 2026) | Security engineer, next run | Any customer answer quoting the table |
| Counsel's view on a manager's decline costing an employee pay on a held day | Founder with counsel | Nothing in this build; the "Raise again" path and HR's read-only view are the mitigation |

### 16.7 AI features

None. Nothing in this slice needs AI to set a rating, emotion or voice or facial inference, passive monitoring or individual-level surveillance. Nothing prohibited is requested.

## 17 · Traceability

"AC written" means the criterion exists. **No test for this slice exists yet** (the test engineer writes them). A row is marked "covered by existing test" only where I named one I read.

### 17.1 Brief

| Source | Line | Story | AC | Status |
|---|---|---|---|---|
| Brief §1 | Four settings values; DTC gets Manager then HR | US-1 | AC-1 to AC-10 | AC written |
| Brief §6.1 | Setting applies only when the employee raises | US-2 | AC-13, 14 | AC written |
| Brief §6.2 | Punch fixes and HR-raised stay HR only | US-2, US-17 | AC-14, 15, 100, 101 | **Changed by the founder 14 Dec (OQ-1)**: HR-raised and manager-raised stay HR only; employee-raised punch fixes go manager then HR |
| Brief §6.3 | Manager means `reports_to` | US-5 | AC-34, AC-92 | AC written |
| Brief §6.4 | No manager: straight to HR, screen says so | US-3, US-9 | AC-24, 25, 54 | AC written |
| Brief §6.5 | A decline is final; employee sees reason; HR sees read-only | US-6, US-8 | AC-38, 40, 49 | AC written |
| Brief §6.6 | Held days not exempt | US-17 | AC-15, 100 | AC written |
| Brief §6.7 | Same person cannot do both levels | US-11 | AC-61 | AC written |
| Brief §6.8 | Mode stored on each request | US-2 | AC-13, 18, 90 | AC written |
| Brief §7.1 | Setting, default unchanged | US-1 | AC-1 | AC written |
| Brief §7.2 | Manager-cleared mark, endpoint, HR queue, status line | US-5, 8, 3 | AC-33, 46, 21 | AC written |
| Brief §7.3 | HR only and manager only as more values | US-1, US-13 | AC-2, 9, 70 | AC written |
| Brief §7.4 | Manager decline with reason; Raise again | US-6, US-14 | AC-38, 26, 75 | AC written |
| Brief §7.5 | Audit record | US-12 | AC-66 to 69 | AC written |
| Brief §9 | Ten persona enhancements | US-3, 4, 8, 12 | AC-21, 24, 26, 28, 30, 46, 47, 49, 66 | AC written. "Needs you count" is later, not adopted: brief decision |
| Brief §10 | WOW: pill moves to "With HR, your manager cleared it" | US-3 | AC-21 | AC written |
| Brief §11 | Success measures from stored fields | US-18 | AC-91 | AC written |
| Brief gate 1 | HR may submit from Desk, "manager step skipped" | US-10 | AC-58 | AC written |
| Brief gate 2 and 3 | After N days HR may decide, recorded as HR | US-9 | AC-54 | AC written |
| Brief gate 4 | Manager is also HR | US-11 | AC-61 | AC written |
| Brief gate 5 | Held pay waits longer; measure | US-18 | AC-91 | AC written |
| Brief gate 6 | Counsel on the notice | US-19 | AC-93, AC-95 to 99 | Answered 14 Dec: show it. OQ-11 open |
| Brief §16 | Server checks scope; no default; explicit "HR only" in sends; store who cleared; counts treat clear as waiting for HR | US-2, 4, 8 | AC-14, 29, 46, 82 | AC written |

### 17.2 Prototype (prototype-v2)

| Screen / state | Story | AC | Status |
|---|---|---|---|
| S1 settings: radios, hints, saved lines, wait field, disabled | US-1 | AC-10 | AC written |
| S1 wait cross-checks (design decisions 3, 6) | US-1 | AC-5 to 8 | AC written |
| S2 nine status states | US-3 | AC-21 | AC written |
| S2 form: box and button names | US-3 | AC-24 | AC written |
| S2 Raise again, Take it back | US-3, 14 | AC-26, 27 | AC written |
| S2 12 px pill | US-3 | AC-28 | AC written |
| S3 manager rows, buttons by mode, group notes | US-4 | AC-30 | AC written |
| S3 decline box and toast | US-6 | AC-38, 39 | AC written |
| S3 "Not yours to clear"; empty texts | US-4 | AC-31, 32 | AC written |
| S4 decidable rows, trail lines | US-8 | AC-46, 47 | AC written |
| S4 With managers (collapsed) | US-8 | AC-48 | AC written |
| S4 Declined by manager (14 days) | US-8 | AC-49 | AC written |
| S4 manager who is also HR; the only HR person | US-11 | AC-50, 61 | AC written |
| S4 HR before manager (Desk); manager did not act | US-10, 9 | AC-51, 58 | AC written |
| S4 HR sees no slow-manager counts | US-16 | AC-81 | AC written |
| S5 proof: eight rows | US-7, 11 | AC-41 to 45, 62 to 64 | AC written |
| S6 record: six variants | US-12 | AC-66 | AC written |
| States: loading (099 skeleton), network drop (existing "may have gone through" rule), manager on leave, team of 400, Hindi, dark | US-3, 4, 18 | AC-54, 85, 28; skeleton and network rule are unchanged existing behaviour | Existing, not redrawn; dark and Hindi are visual checks |

### 17.3 Security, privacy, DevOps

| Item | AC | Status |
|---|---|---|
| SEC-1 | AC-13 to 18, 20 | AC written |
| SEC-2 | AC-19 | AC written |
| SEC-3 | AC-34, 35 | AC written |
| SEC-4 | AC-52, 56 | AC written |
| SEC-5 | AC-58, 59 | AC written |
| SEC-6 | AC-61 | AC written |
| SEC-7 | AC-41 to 44 | AC written |
| SEC-8 | AC-62, 63 | AC written |
| SEC-9 | AC-36 | AC written |
| SEC-10 | AC-2 to 9 | AC written |
| SEC-11 | AC-29, 46 | AC written |
| SEC-12 | AC-83, 86 | AC written; existing suites named |
| SEC-13 | AC-9, 70 to 74 | AC written; hold lifted 14 Dec; scope and narrow approval kept |
| PRIV-1 | AC-88 | AC written |
| PRIV-2 | AC-49, 78 | AC written |
| PRIV-3 | AC-81 | AC written |
| PRIV-4 | AC-67, 79 | AC written; prototype deviation approved (OQ-3, 14 Dec) |
| PRIV-5 | AC-80 | AC written |
| PRIV-6 | AC-68 | AC written |
| OPS-1 | AC-88 | AC written |
| OPS-2 | AC-87 | AC written |
| OPS-3 | AC-85 | AC written |
| OPS-4 | AC-44, 45 | AC written; unknown to settle first |
| OPS-5 | AC-41 | AC written |
| OPS-6 | AC-41, 62 | AC written |
| OPS-7 | AC-42, 62 | AC written |
| OPS-8 | AC-78 to 81 | AC written |
| OPS-9 | AC-88 | AC written |
| OPS-10 | AC-2 to 9 | AC written |
| OPS-11 | AC-1, 5 | AC written |
| OPS-12 | AC-82 | AC written |
| OPS-13 | AC-82, 88 | AC written |
| OPS-14 | AC-82 | AC written |
| OPS-15 | AC-6 to 8 | AC written |
| OPS-16 | AC-85 | AC written |
| OPS-17 | AC-11, 54 | AC written |
| OPS-18 | AC-84 | AC written; needs a DTC copy from the founder |
| OPS-19 | AC-58 | AC written (decided at the brief gate) |
| OPS-20 | AC-89 | AC written; the deploy steps are the release plan in `07` §5 |
| OPS-21 | AC-90 | AC written |
| OPS-22 | AC-91 | AC written |
| OPS-23 | AC-14, 34, 42, 62 | AC written |

### 17.4 Persona scenarios (carried from the brief, plus mine)

| Scenario | Type | AC | Status |
|---|---|---|---|
| Held day waits on a manager at month end | Cross-functional | AC-54, 91 | AC written; accepted by founder, measure |
| Manager transfers or leaves while level 1 is open | Cross-functional | AC-34, 54 | AC written |
| `reports_to` and `leave_approver` differ | Cross-functional | AC-92; count before switch-on in section 12 | AC written; count not checked |
| 149 November requests filed centrally | Cross-functional | AC-16, 84 | AC written; count not checked |
| Cross-branch manager cannot act | Cross-functional | AC-45, 54 | AC written (falls to HR after N days) |
| Level 1 never changes attendance | Cross-functional | AC-33 | AC written |
| Manager's clear vs HR-changed time on the notice | Cross-functional | AC-93, AC-95 to 99 | AC written; founder said show it; OQ-11 open |
| New state must still count in the bell and approvals page | Cross-functional | AC-29, 46 | AC written |
| Desk submit skips level 1 | Cross-functional | AC-58 | AC written |
| Tenant with its own Workflow | Cross-functional | AC-83 | AC written |
| Manager never opens the portal | Usage bias | AC-54 (HR after N days), AC-29 (the menu number) | AC written |
| Hundreds of near-identical held days; click fatigue | Usage bias | - | **Left out by the founder's decision at the brief gate** (no bulk-clear in this slice); measured by AC-91 |
| Employee on a phone, 360 px | Usage bias | AC-28, 10 | AC written |
| Hindi-first employee | Usage bias | AC-28; section 14 | **Left out by the brief** ("Out"); strings are translatable |
| HR works in bulk | Usage bias | AC-52, 63 | AC written |
| Employee raises, manager later raises "for" them | Usage bias | AC-94 | AC written (existing overlap check decides it; the brief said "ask in design") |
| Employee feels doubted, sees decline as blame | Psychology | AC-21, 26 | AC written |
| Manager feels judged on delay | Psychology | AC-81 | AC written |
| Manager clears everything to be liked | Psychology | AC-62 | **Accepted by the brief**; HR's own proof check is the only guard |
| Employee fears a punitive decline | Psychology | AC-49, 40 | AC written |
| Employee with no manager feels bypassed | Psychology | AC-24 | AC written |
| HR feels the decline overrides them | Psychology | AC-49 | AC written (note says "A manager’s decline is final") |
| *Mine:* held-day request counts as a punch fix in code | Cross-functional | AC-15, 101 | AC written; OQ-1 decided 14 Dec (everything the employee raises goes to the manager first) |
| *Mine:* "Raise again" blocked by the overlap rule | Cross-functional | AC-26, 75 | AC written; OQ-2 decided |
| *Mine:* per-row holiday read breaks flat counts | Cross-functional | AC-85 | AC written |
| *Mine:* withdraw sentence says "HR declined" | Psychology | AC-27 | AC written |
| *Mine:* employee edits a cleared request through REST | Usage bias | AC-36 | AC written |
| *Mine:* manager approves a held-day request in Manager only (087 needs HR) | Cross-functional | AC-74, 100 | AC written; OQ-5 decided |
| *Mine:* decline lands after the employee's filing window | Usage bias | AC-76 | AC written |
| *Mine:* manager who is HR shows "Manager" capacity today | Cross-functional | section 6.3 capacity rule; AC-53 | AC written |
| *Mine:* pronouns in trail lines | Psychology | AC-47 | AC written; OQ-3 decided |

**Gaps (no AC):** none for SEC, PRIV, OPS. Two persona rows are left out by the user's own earlier decision (click fatigue; Hindi-first). The slow-manager list is refused by design (PRIV-3).

## 18 · Subtract pass

Removed from my own first draft: a stored "same person" field; a stored wait date; any new notification; a status value for "cleared" (the outcome field carries it); a "who cleared" copy in the Inbox; a separate Desk-skip flag. Removed from what the prototype draws: pronouns; wait dates for every row under managers (first 20 only). Kept nothing the brief did not ask for. **I removed something: yes (the six items above).**

## 19 · Open questions

| ID | Question | Owner | Status |
|---|---|---|---|
| OQ-1 | How do punch fixes and held-day requests route? | Founder | **Decided 14 Dec, not my proposal:** in Manager then HR every employee-raised request goes to the manager first, punch fixes included; HR approves last. Only manager-raised and HR-raised skip the manager. In Manager only, punch fixes (held-day included) follow Manager then HR. Built in 6.3, 6.4, AC-14, 15, 100, 101 |
| OQ-2 | Loosen the overlap rule so "Raise again" works after a manager decline or a withdrawal; HR-declined still blocks | Founder | **Decided 14 Dec: yes, narrow** (US-14, AC-75) |
| OQ-3 | (a) No Proof line for the employee; (b) HR's proof check by the approving HR person; (c) neutral words, not "her / him" | Founder | **Decided 14 Dec: yes to all three** (AC-47, 62, 67) |
| OQ-4 | Prototype gaps: the "more than one file" sentence; refusing the rule save when the wait is larger than the window (the Manager-only refusal sentence is moot) | Founder | **Decided 14 Dec: as written** (AC-8, AC-42) |
| OQ-5 | Held-day requests in Manager only | Founder | **Decided 14 Dec:** they behave as Manager then HR (AC-74, 100) |
| OQ-6 | Cross-company manager (01c Q5); the DTC counts in section 12 | Founder | **Decided 14 Dec:** keep today's rule; the counts are a before-switch-on task |
| OQ-7 | A bell for a manager decline | Founder | **Decided 14 Dec:** none (section 13) |
| OQ-8 | Native Hindi reader | Founder | **Decided 14 Dec:** English first; reader before the Hindi release |
| OQ-9 | A DTC backup copy for the rehearsal (OPS-18) | Founder | **Decided 14 Dec:** a release task |
| OQ-10 | ⚠ COMPLIANCE 3, stale baseline (1 and 2 answered earlier) | Security engineer | Open, does not block the build |
| OQ-11 | List employee-raised, manager-cleared requests on the monthly notice? | Founder with counsel | **Decided 14 Dec:** add the "Cleared by" line only; keep the notice's rows as today (counsel's 27 Nov line stands); revisit with counsel later. Note: with OQ-1 as decided, almost every cleared request is employee-raised, so the line will print rarely or never until that revisit |

Nothing blocks the first day of work. OQ-10 is the security engineer's and does not block the build.

## 20 · Assumptions

- OQ-1 to OQ-9 and OQ-11 are decided (14 Dec); see section 19.
- `[ASSUMPTION]` The proposed key and field names do not clash (grep found none; the engineer confirms).
- `[ASSUMPTION]` A level-1 mark that is voided by "the request was saved after the clear" can be derived from the request's `modified` against the clear time, since the clear and the proof check use `db_set` without updating `modified` (the 103 pattern, `attendance_proof.py:~236`). The engineer confirms no other writer bumps `modified`; a spurious void only returns the request to the manager, never to HR.
- `[ASSUMPTION]` `open_evidence` works for an Employee-role manager through their User Permission on the report (AC-44 settles it).
- `[ASSUMPTION]` One tenant-wide rule is enough (brief).
- Not checked: DTC data, live portal, Hindi wording, `register_notice` logic, the 2 MB log rotation, the baseline's current text.

## 21 · Ready check (Definition of Ready)

| Box | State |
|---|---|
| Brief approved, flowchart present, out of scope written | Pass (brief gate 14 Dec) |
| Design agreed, prototype reviewed | Pass (design gate 14 Dec) |
| Every state designed | Pass, except the "more than one file" sentence (OQ-4) |
| 01c written with SEC and PRIV | Pass (13 SEC, 6 PRIV, decisions Q1 and Q2 answered; Q3, Q4, Q5 open with defaults) |
| 07 §1-3 written with OPS | Pass (OPS-1 to 23; OPS-19 decided) |
| Gap analysis from source | Pass (section 3) |
| Epic, stories (named personas, INVEST, sized, linked), "must not" stories | Pass (19 stories, 71 points) |
| Every story has Given/When/Then with an oracle | Pass (99 ACs); US-19 added 14 Dec; US-17 shares ACs with US-2 |
| Traceability complete | Pass: no unmapped brief line, screen, SEC, PRIV, OPS or scenario; two scenarios left out by earlier founder decisions |
| Permission matrix with negative cases | Pass |
| State diagram with guards and refused actions | Pass |
| Edge cases | Pass |
| NFR numbers | Pass |
| Migration stated | Pass ("nothing") |
| Compliance sub-analysis; every ⚠ has an owner and what it blocks | Pass |
| No prohibited capability | Pass |
| Open questions have owners and none blocks day one | Pass (all decided 14 Dec; OQ-10 is the security engineer's and does not block) |

**Verdict: PASS.** Every box ticks. Re-run on 14 Dec after the founder decided OQ-1 to OQ-11. If more than two boxes had failed I would say it goes back; none fail. Residual risk, not a failed box: DTC's managers now clear held days, which can make click fatigue (brief scenario, left out by decision), measured by AC-91.

## 22 · Handoff note

**For the engineer.** (1) Read 6.4 first: every employee-raised request is levelled; only in Manager only, `is_punch_fix` decides between "Manager only" and "Manager then HR" at stamp time. In `not_yours_yet` test the manager route before the "Only HR decides a punch fix" clause. (2) The level-1 gate is its own `reports_to` check: `_refuse_outside_scope` narrows nothing for a non-HR caller (`attendance_correction.py:341-404`). (3) `decided_as` makes the manager win over HR (`1951`); on levelled rows the capacity is the step performed. (4) Do all new column reads through `has_column` (`request_fields`, `1121`). (5) The overlap rule lives in the override class (`overrides/attendance_request.py:80`); stock runs before any hook. (6) The stamp needs only the request's own fields (`is_punch_fix` reads the missing time and the set-aside list, as `stamp_proof_required` does at `before_insert`); it does not need `alvoraa_for_held_day`. (7) `_working_days_away` runs one or two queries a call: batch it. (8) Keep `guard_proof_fields` last in `validate`.
**For the test engineer.** Write AC-44 first (it settles whether an Employee-role manager can open the proof). Every refusal test asserts nothing was written and must be seen to fail with the gate removed. The fixtures are in 01c §8. A security-log line must be read from the file, not from a mock.
**I disagree with nothing above me.** The two prototype differences (no Proof line for the employee, neutral words) were approved on 14 Dec.
