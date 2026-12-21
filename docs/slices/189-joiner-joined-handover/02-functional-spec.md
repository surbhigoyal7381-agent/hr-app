---
slice: 189-joiner-joined-handover
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-19
status: draft, for Surbhi
risk tier: 1 (a manager's tap creates a personal record and hands out a live password; HR holds offer letters)
inputs: 01-product-brief, 01a, 01b (v2, v3, her design decision, payroll role), prototype-v3, 01c (her answers Q1-Q3, R1, branch), 07 §1-3 (her OPS decisions)
---

# Slice 189 functional spec: "Joined" hand-over

**I am not a lawyer. Nothing in the compliance section is legal advice.**
**Labels used:** **proven** = I read the line, file named. **inferred** = follows from what I read. **not checked** = I did not look. `[ASSUMPTION]` = my guess. `[UNVERIFIED]` = engineer to confirm.

**What I read (worktree `.claude/worktrees/189-joiner-joined-handover`, branch `slice/189-joiner-joined-handover`, HEAD `22281711`; I did not fetch `origin/dev`):** every file in the slice folder to its end; `prototype-v3/index.html` (text and logic, not rendered); `joiner_to_employee.py` (all), `joiner_login.py` (all), `joiner_public.py` (70-300, 595-800), `joiner_invite.py` (65-230, 575-690, 879-925), `joiner_housekeeping.py` (1-420), the joiner DocType JSON and controller (all), `public/js/alvoraa_joiner_submission.js` (1-130, grep), `home_api.py` (1-140, 690-834), `inbox_api.py` (74-110, 1299-1390), `notices.py` (1-80), `employee_documents_read.py` (1-120, grep), `hrms/.../employee_documents.py` (23-115), `employee_document_type.json`, `alvoraa_org_structure/settings.py` (1-80, 255-345, 730-905), `people_fields.py` (1-140), `people_trends.py` (37, 736), `home_people.py` (55-140), `access.py` (96-138, 238-250, 382-392), Frappe HR `employee_onboarding.json`, `salary_slip.json`. **Not checked:** ERPNext `employee.json` (not in this checkout; I rely on `01c`, which read it in `hrlocal-bench`), the joiner page `joining.html`, tenant data, any running site. **I ran no test and no server command.**

## Bad news first

1. **The username switch is off on every tenant (01c §8, slice 182 notes, not re-checked by me).** `joiner_login.why_not` returns `switch_off` when System Setting `allow_login_using_user_name` is off (`joiner_login.py:121-122`). So today a press would make the Employee and **no password**. The manager's WhatsApp step does nothing until a System Manager turns it on per tenant. Needs a switch-on checklist item (AC-85) and an HR row for "sign-in not ready" (AC-48), which the prototype does not draw.
2. **The joiner's sign-in dies after `alvoraa_joiner_link_days` (default 7) and the row becomes `Expired`, which is terminal.** Proven: `joiner_invite.py:586-590` sets `expires_on = now + days`; `joiner_housekeeping.expire_the_dead_sign_ins` (`:372-395`) moves `Invited` and `Submitted` rows past that date to `Expired`; `_refuse_a_revival` (`alvoraa_joiner_submission.py:171-179`) stops it coming back. The designs allow "Joining soon" up to 14 days ahead. **A joining day more than about 6 days after the sign-in is made means the row is Expired before the manager can press.** Not seen by 01b or 01c. Default in this spec: refuse such a date (AC-4). Surbhi decides (OQ-2).
3. **HR's CV and offer letter would be deleted by the existing clocks if the press is late.** Files on a live row go 45 days after `creation` (`joiner_housekeeping.py:288-302`), and the whole row is erased 90 days after `creation` whatever its state (`:240-253`). A press is blocked by (2) long before 90 days, but a row created early can lose its files before the press. Handled by AC-37.
4. **`_the_message` puts the pressing user's name next to HR's phone number** (`joiner_login.py:286`: `who = f"{get_fullname()}, {reach}"`). Today the session user is HR. Under D3 it is the manager, so the joiner would read "For any help, call: Sakshi Verma, <HR number>". Must be fixed (AC-44).
5. **The optional "Other interview documents" cannot be many files.** The copy keeps one file per document type: `max(held, key=creation)` (`joiner_to_employee.py:334`), and an Employee Document row holds one `attachment` (`record_received_copy`, `employee_documents.py:90-113`). The prototype draws "N files". This spec builds **one optional file** (OQ-3).
6. **`make_the_login` runs `person.check_permission("write")` and `person.save()` as the caller** (`joiner_login.py:~186-205`, proven by reading). Under a manager's session both refuse. The press must reach them through the named bypass of SEC-3, and HR's own endpoints must get no new bypass.
7. **No test for any of this exists yet.** Every traceability row below names a planned test, not a written one.

## 0. Cross-module reach

| Area | Touched? | How |
|---|---|---|
| `alvoraa_portal` | **Yes, main** | joiner DocType (new fields), `joiner_to_employee.py` / `joiner_login.py` (new press), `home_api.py` (`HOME_KEYS`), `inbox_api.py` (bell count), `joiner_public.py` (two joiner fields), `joiner_housekeeping.py` (erase list), Desk JS, ESS `portal.js` (New joiners card, sheets) |
| `hrms` | Yes, our own parts | `Employee Document Type` (new Check "HR only"), `alvoraa_org_structure/settings.py` (payroll-role key), read of `Salary Slip` |
| `erpnext` | Read and write | `Employee` insert (gender, date of birth, designation, branch, reports_to are existing fields), `Branch`, `Designation`, `Gender` links |
| `frappe` | Read | File privacy, `Notification Log` untouched, CSRF, rate limit |
| `alvoraa_goals`, `alvox_compensation` | **No** | |
| New app, queue, worker, DocType | **No** | (07 §3: nothing new to run) |

**HRMS domains:** org structure (reports_to, branch, designation), **attendance** (joining date: a back-dated `date_of_joining` makes Frappe mark Absent for every day since; proven by `joiner_to_employee.py:10-16`), **payroll** (the warning), employee documents. Leaves, appraisals, goals, compensation, learning: not touched. [inferred: the Employee insert may fire hooks in those areas, e.g. leave allocation; **not checked**]

## 1. Does the ask hold? (symptom versus cause)

The brief's problem is real and traced: nobody tells the manager or payroll a person arrived (01a §1.2, proven by grep). What the system does after the tap is act, not just display: it makes the record. The accountable human is the manager who taps (SEC-1), and HR can see and undo nothing (terminal), so the guard is the lock and the audit. I found no decision about a person being made by the system itself (§ compliance 4).

## 2. Gap analysis (first, as required)

| # | Requirement | Standard Frappe HR / ERPNext / installed app today (place read) | Verdict | Cost |
|---|---|---|---|---|
| G1 | HR enters joining date, manager, designation, branch | `Alvoraa Joiner Submission` has 30 fields and none of these (JSON, proven) | **Extend**: 4 fields on our own DocType | S |
| G2 | HR uploads CV, offer letter, one optional file | Only the joiner can upload: `upload_invite_file` starts with `_mine()` (the joiner's own session, `joiner_public.py:129-160, 660`). Caps and magic bytes exist as constants (`:70-101`) | **Extend**: one HR upload endpoint reusing those constants and the `joiner-<row>-<type>` file name so the existing copy finds them | M |
| G3 | Tasks for payroll/HR | Frappe HR `Employee Onboarding` has `job_applicant`, `job_offer`, `date_of_joining`, `boarding_status`, `activities`, `notify_users_by_email` (JSON, proven; child doctype fields **not read**). Needs a Job Applicant or Offer, makes ToDos and e-mail (muted), and HR still makes the Employee | **Drop standard**; rows drawn live from the joiner row. No Notification Log kind (01b §4.7) | n/a |
| G4 | Manager's card, HR card, Leadership line, welcome card | `get_home` returns a fixed `HOME_KEYS` (9 keys, `home_api.py:60-70`); no joiner card exists, on purpose (D-8, `:44-50`) | **Extend**: one new key in `HOME_KEYS`, one new function | M |
| G5 | Manager's press makes the Employee | HR makes it; "there is no endpoint here that creates one" (`joiner_to_employee.py:7-9`) | **Build new**: one narrow whitelisted endpoint. One sentence against cheaper rungs: no setting or permission gives a non-HR login the right to insert an Employee | L |
| G6 | Copy documents to Employee | `_copy_the_documents`, `store_a_copy`, `record_received_copy` already do it, private, owner Administrator (`joiner_to_employee.py:305-364`, `employee_documents.py:43-113`) | **Reuse**; extend the type list with HR's three types | S |
| G7 | Starting password and message | `joiner_login.make_the_login`, `_the_message` (7-day expiry, first-sign-in lock) | **Reuse**; fix the help-line name (Bad news 4) | S |
| G8 | Gender and date of birth | Not on the joiner form (`JOINER_FIELDS`, `alvoraa_joiner_submission.py:44-55`); ERPNext requires them (01c) | **Extend**: 2 fields on the joiner row and form | S |
| G9 | Payroll role per company | `alvoraa_leaver_confirm_role` is the same kind of key (`settings.py:115`, `confirm_role()` `:880`, `ACCESS_GRANTING` `:315`, `RULE_FOR_KEY` `:342`) | **Configure-pattern**: one new key copied from it. Per **site**, not per company (OQ-5) | S |
| G10 | Payroll warning | `Salary Slip` has `company`, `start_date`, `end_date`, `status` (Draft/Submitted/Cancelled), `docstatus` (JSON, proven) | **Extend**: one yes/no read. No setting | S |
| G11 | Did not join | `cancel_invite` with reason "The joiner is not coming" already exists (`joiner_invite.py:644-662`, option in the JSON) | **Reuse** | S |
| G12 | Audit rows | `Alvoraa Photo Access Log.source` is a Select with 16 options; `_write_joiner_row` writes it (`joiner_invite.py:879-905`) | **Extend**: 6 new options | S |
| G13 | CV / offer letter structurally HR-only | `private_document_types()` is a **name pattern for Aadhaar and PAN that only warns** (`settings.py:751-772`); a tick for any type lets a manager read it (`employee_documents_read.py:250`) | **Build new, small**: a Check "HR only" on `Employee Document Type`, honoured by every reader | M |
| G14 | Leadership line | Role `Leadership` exists, no doc rights (`people_trends.py:37, 59-64`) | **Reuse the role**; one new line | S |
| G15 | Welcome Hide | A per-user default is already used (`people_trends.py:736` `frappe.defaults.set_user_default`) | **Reuse the pattern**; stores only the hide | S |
| G16 | Bell count | `get_nav_counts` sums fixed parts (`inbox_api.py:1340-1385`); `get_home` must carry no counts (`home_api.py:19-24`) | **Extend**: count computed in `inbox_api` only; engineer picks new part or a separate key (strategy gate) | M |
| G17 | Rate limit | `_limited(key, "user", limit=...)` (`field_app_limits`) | **Reuse**: 10 an hour per user, per endpoint (her OPS-21 yes) | S |
| G18 | E-mail, realtime, queue, new DocType, notes, colleague card | | **Drop** (slice 190 for the card and notes) | n/a |

**Rung on the cost ladder:** customisation (fields, one Check, one setting key) plus new code (one endpoint, one Home function). Rejected below it: "already there" (G1-G5 not met), "configuration" (no setting lets a non-HR login insert an Employee). Not climbed: new DocType, new app, queue, job.

**Single source of truth:** Employee `designation`, `branch`, `reports_to` are copied **once** at the press from the joiner row; after that the Employee is the truth and the joiner row is not read for them. Before the press, the joiner row is the only place.

## 3. Process flow

```mermaid
flowchart TD
  A[HR opens the joiner row on Desk] --> B[HR fills Joining block: date, manager, designation, branch, CV, offer letter]
  B --> C{All six present, date today or later and inside the sign-in window, manager Active with a sign-in?}
  C -- No --> C1[Dialog lists what is missing. Nothing made]
  C1 --> B
  C -- Yes --> D[HR makes the sign-in. Joiner gets the form link from HR as today]
  D --> E[Joiner sends form incl. gender and date of birth]
  D --> E0[Joiner never sends the form]
  E --> F[Manager Home: Joining soon, no button]
  E0 --> F
  F --> G{Agreed day reached?}
  G -- No --> F
  G -- Yes --> H[Manager Home: joins today / was due, buttons Not here yet and Joined]
  H --> I{Manager taps}
  I -- No tap --> H
  I -- Not here yet, once --> J[HR told with optional reason. Row stays, only Joined left]
  J --> K{HR decides}
  K -- New date --> F
  K -- Did not join --> L[Cancelled. Files erased at 45 days]
  K -- Waits --> H
  I -- Joined --> M{Server: caller is the manager now, row live, due, not already marked}
  M -- No --> M1[One refusal sentence, or Already marked by name and time]
  M -- Yes --> N{Form sent with gender and DOB?}
  N -- No --> N1[Arrival noted. No Employee. HR row: details not sent]
  N1 --> N2[Joiner sends form later. HR Make their employee record then Link]
  N -- Yes --> O[Employee made, linked, login made, first day today]
  O --> P{Username switch on and login made?}
  P -- No --> P1[Manager told sign-in not ready. HR row: Sign-in not ready]
  P -- Yes --> Q[Manager sees message once: Show, Copy, Send on WhatsApp]
  O --> R[Files copied one by one]
  R --> R1{Every file copied?}
  R1 -- No --> R2[HR row: 1 file did not copy. Try again]
  O --> S[Payroll role or HR Managers: task Done. Warning if slips exist]
  O --> T[Leadership line, joiner welcome card 7 days]
  S --> U{Someone ticks Done?}
  U -- No answer --> U1[Row stays on their card]
  U -- Yes --> U2[Closed for all]
```

**Who may act, who must wait:** HR (Desk) fills and makes the sign-in; the joiner fills the form; **only the reporting manager** (or HR when the manager is empty or not Active) presses; payroll/HR tick Done; everyone else waits and sees nothing.

## 4. Data model

### 4.1 `Alvoraa Joiner Submission` (our DocType; read JSON: 30 fields, `autoname hash`, `track_changes 1`)

All new fields sit at permlevel 0 unless stated, so the existing rows give HR Manager, HR User and System Manager read/write (JSON permissions, proven). **Why can't an existing field carry it?** None exists for any of these (G1, G8).

| Fieldname | Label | Type | Reqd | Options / rule | `depends_on` | Why new |
|---|---|---|---|---|---|---|
| `agreed_joining_date` | Agreed joining date | **Date** (Frappe calendar picker, typing allowed) | At "Make the sign-in" | Today or later; not after the day before the sign-in stops (AC-4) | | no field |
| `reporting_manager` | Reporting manager | **Link → Employee** (type-ahead search) | At "Make the sign-in" | Query filter: same company, Active; server check Active + same company + has enabled User (AC-5) | | no field |
| `designation` | Designation | **Link → Designation** | At "Make the sign-in" | | | her Q2 |
| `branch` | Branch | **Link → Branch** (type-ahead search) | At "Make the sign-in" | **Settled by Surbhi 19 Dec: HR enters branch with designation.** Never taken from the manager's record | | feeds SEC-12 scoping and slice 190 |
| `gender` | Gender | Link → Gender `[UNVERIFIED: Employee.gender fieldtype]` | **Required on the joiner page** | joiner's own entry | | her Q1 |
| `date_of_birth` | Date of birth | Date | **Required on the joiner page** | joiner's own entry | | her Q1 |
| `joined_on` | First day | Date, read-only | | server `today()` at the press | | answers "did he arrive" without a new status |
| `joined_by` | Marked by | Link → User, read-only | | | | stale-row message, audit |
| `not_here_on` | Not here yet on | Datetime, read-only | | set once | | single-use rule |
| `not_here_by` | Not here yet by | Link → User, read-only | | | | |
| `not_here_reason` | Reason | Data, length 100, read-only | | escaped on output; HR only | | PRIV-2 |
| `payroll_done_by` | Task done by | Link → User, read-only | | | | "Done closes for all", shows who |
| `payroll_done_on` | Task done on | Datetime, read-only | | | | |

Read-only means no UI edit; the server sets them. A Desk edit of a read-only field is dropped by Frappe (`read_only` is not enforced on the API for non-permlevel fields `[inferred]`), so the controller must also refuse HR changing them by API (AC-23 covers it for the press; engineer adds a validate guard).

**`status` is not changed.** Existing values stay (Invited, Submitted, Made an employee, Expired, Cancelled). The "joining" state is derived from the new fields (§5). No status value nothing reads.

**HR's files:** stored as `File` rows attached to the joiner row, `is_private=1`, named `joiner-<row>-<type>.<ext>` so `_is_the_file_for` and `_copy_the_documents` find them (proven pattern, `joiner_public.py:255-262, 770-780`). Types: `CV`, `Offer letter`, `Other interview documents` `[ASSUMPTION: these three names]`. They count in the same bucket (5 MB a file, 12 files, 20 MB per joiner).

### 4.2 Other doctypes

| Doctype | Change | Why |
|---|---|---|
| `Employee Document Type` (hrms) | New Check `hr_only` "HR only". Migrate creates the three types if missing and sets `hr_only=1` | SEC-10 (G13) |
| `Alvoraa Photo Access Log` | `source` options + "Joiner marked joined", "Joiner not here yet", "Joiner new date set", "Joiner did not join", "Joiner file copy retried", "Joiner payroll task done" | SEC-15 |
| Org settings (Global Defaults) | New key, proposed name `alvoraa_payroll_role`, default blank; in `DEFAULTS`, `ACCESS_GRANTING` (System Manager only, change logged), `RULE_FOR_KEY`. Blank or a broad role (`BROAD_ROLES`, `settings.py:~733`) means HR Managers | her OPS-27 yes |
| Per-user default | `alvoraa_welcome_hidden` `[ASSUMPTION: name]`, written only by the person's own endpoint | OPS-8 |
| `Employee` | **No new field.** The press writes existing fields (map below) | |

### 4.3 What the press writes on the Employee (all values from the row or the server; SEC-2)

| Employee field | Source |
|---|---|
| `first_name` | joiner `full_name` (whole, as `details_for_a_new_employee`, `joiner_to_employee.py:140`) |
| `company` | joiner `company` (blank company refuses Make the sign-in, AC-2) |
| `status` | "Active" |
| `gender`, `date_of_birth` | joiner row (missing → arrival only, AC-41) |
| `date_of_joining` | **server `today()`, site time zone** (D12) |
| `reports_to` | joiner `reporting_manager` |
| `designation`, `branch` | joiner row |
| nine details | `COLUMN_FOR_TICK` (`alvoraa_joiner_submission.py:75-85`) |
| `user_id` | joiner's account via `joiner_login.make_the_login` |

### 4.4 Home payload (`HOME_KEYS`)

One new top-level key, proposed `joining`, always present (null when not applicable): `{"mine": [...], "hr": [...], "lead": {...}|null, "welcome": {...}|null}`. Fixed key sets per SEC-13 (AC-18). `HOME_KEYS` test moves from 9 to 10 keys. `celebrations["joiners"]` stays `[]` (slice 190's D-8).

## 5. States and transitions

Derived from `status` plus the new fields. **Terminal:** Made an employee, Cancelled, Expired (existing rule). Nothing here is reversible except "Not here yet" (cleared by HR's new date).

```mermaid
stateDiagram-v2
  [*] --> BlockEmpty: HR opens row
  BlockEmpty --> BlockFilled: HR saves six items
  BlockFilled --> SignedIn: HR Make the sign-in
  SignedIn --> Due: agreed day reached
  Due --> NotHereYet: manager, once
  NotHereYet --> SignedIn: HR sets new date
  NotHereYet --> Cancelled: HR Mark did not join
  Due --> Cancelled: HR Mark did not join
  Due --> Joined: manager Joined, form complete
  NotHereYet --> Joined: manager Joined
  Due --> ArrivalOnly: manager Joined, no form or no gender or DOB
  ArrivalOnly --> Joined: HR Make their employee record and Link
  SignedIn --> Expired: sign-in date passes
  Due --> Expired: sign-in date passes
  Joined --> [*]
  Cancelled --> [*]
  Expired --> [*]
```

| State | Condition (server reads) | Actor and guard for leaving | Refused while here |
|---|---|---|---|
| BlockEmpty / BlockFilled | status Invited, no `user` | HR (write on the row, company in `permitted_companies`) saves; Make the sign-in refuses until six items present | press (no sign-in) |
| SignedIn (before day) | status Invited/Submitted, `user` set, today < `agreed_joining_date`, `employee`, `joined_on` empty | none; manager sees "Joining soon" | **press and Not here yet refused** (AC-30) |
| Due | same, today >= agreed date, `not_here_on` empty | reporting manager, **Active, same company, enabled User, read fresh** (SEC-1a); or HR when manager empty or not Active (SEC-1b). Row locked `for_update`, `employee` and `joined_on` empty, `erased_on` empty (SEC-4) | Not here yet twice |
| NotHereYet | `not_here_on` set | manager: Joined only. HR: new date (clears `not_here_on` `[ASSUMPTION]`) or did not join | second Not here yet (AC-52) |
| Joined | status Made an employee, `employee` and `joined_on` set | none | any second press ("Already marked by X at T") |
| ArrivalOnly | `joined_on` set, `employee` empty, status Invited/Submitted | HR via existing "Make their employee record" then "Link the employee record" (both gated by SEC-4) | manager second press |
| Cancelled | status Cancelled, reason "The joiner is not coming" | none | everything; stale tap says "HR has marked this person as did not join. Nothing for you to do." |
| Expired | status Expired | none (HR "Invite again", existing) | press refused with the one sentence |

Notified: nobody by stored notice (PRIV-5); every state change is a row on someone's Home card or Desk status.

## 6. Permission and visibility matrix

Row-level rules: manager = Active Employee whose `user_id` is the caller **and** is the row's `reporting_manager`, same company. HR = `permitted_companies()` holds the row's company; once an Employee exists, `employee_in_scope` (so branch-narrowed HR sees only their branch). `permitted_companies` proven at `access.py:238-250`.

| Role / persona | Joiner row (Desk) | Joining block, files | Manager card | Press / Not here yet | HR card rows | Payroll task | Leadership line | Welcome card | Reason text |
|---|---|---|---|---|---|---|---|---|---|
| System Manager | R W C D | R W | no (unless also manager) | yes, scope = all companies | yes | yes | no | no | R |
| HR Manager (in scope) | R W C | R W | no | **only if manager empty or not Active** | exceptions + Done if no payroll role set | **only when no payroll role is set** | no | no | R |
| HR User (in scope) | R W C | R W | no | same as HR Manager | exceptions only | no | no | no | R |
| Holder of the payroll role (DTC: "Payroll team", 2 users, 1 also HR Manager; read on DTC 19 Dec per 01b) | none unless also HR | none | no | no | no | **yes, own company** | no | no | **no** |
| Reporting manager (Active, same company) | none | **none, not even a file name** | own joiners only: name, job, branch, agreed date | **yes, own row, once each** | no | no | no | no | **no (not after sending)** |
| Any other manager / employee | none | none | none | refused | none | none | none | none | no |
| Leadership (own Active Employee's company) | none | none | none | no | none | none | **yes, four facts** | no | no |
| The new joiner | own form (existing) | **not CV, offer letter, interview doc** (Q3) | no | no | no | no | no | **own** | no |
| Guest | none | none | none | refused | | | | | |

**Who must NOT see what:** a manager never sees any file, file name, document type, phone, e-mail, address, emergency contacts, pay, or the reason after sending; the joiner never sees the reason or the HR-only documents; Leadership never sees files, reason, phone; HR of company A never sees company B; a branch-narrowed HR person never sees another branch; the payroll-role holder never sees the reason. Same refusal sentence for "no such row", "not yours" and "erased".

## 7. Epic and user stories

**Epic: "Joined" hand-over.** One outcome for a branch manager: tap Joined on the day and everyone who needs to act is told, with no chasing.

| ID | Story | Pts | INVEST note | Screen (prototype-v3) | Carries |
|---|---|---|---|---|---|
| US-1 | As **HR Manager** I want to fill the Joining block (date picker, manager search, designation, branch, CV, offer letter, one optional file) so that the manager's row can exist | 5 | independent, testable | Desk Joining section, refusal dialog | SEC-11, SEC-12, PRIV-6, OPS-25 |
| US-2 | As **the joiner** I give my gender and date of birth on my form so that my record can be made without HR chasing | 3 | | joiner form (not drawn) | Q1, PRIV-1 |
| US-3 | As **a reporting manager** I want a New joiners card on Home showing who joins soon, today or is late so that I do not miss anyone | 5 | | Manager Home | OPS-5, SEC-13 |
| US-4 | As **a reporting manager** I want to tap Joined on the day so that the Employee record is made and linked | 5 | | Joined sheet, Already, Error | SEC-1..5, 14, OPS-1, 14, 21, 33 |
| US-5 | As **a reporting manager** I want my press to copy HR's files to the record and tell HR if one fails so that nothing is silently lost | 3 | | HR row "file did not copy" | OPS-3, 15, 19, 30 |
| US-6 | As **a reporting manager** whose joiner never sent the form I want Joined to note the arrival so that HR can finish | 2 | | Arrived sheet | brief §13 |
| US-7 | As **a reporting manager** I want to send the joiner his sign-in on WhatsApp once so that he can open the app | 3 | | Login sheet | SEC-6..9, OPS-28, 29 |
| US-8 | As **a reporting manager** I want "Not here yet" so that I do not cancel someone who is merely late | 2 | | Not here yet sheet | PRIV-2, OPS-18 |
| US-9 | As **HR Manager** I want to set a new date or mark did not join so that a stuck row ends | 3 | | Desk status, two dialogs | brief D6 |
| US-10 | As **payroll (or HR Manager)** I want one task per joiner with Done, and a warning when the month's slips exist so that attendance and bank details are set up | 5 | | HR Home card | OPS-2, 27, her payroll answers |
| US-11 | As **Leadership** I want one line "N joined this week" so that I know without a task | 2 | | Leadership Home | PRIV-4 |
| US-12 | As **the joiner** I want a welcome card for 7 days with Hide so that I feel expected | 2 | | Joiner Home | OPS-8 |
| US-13 | **Must not:** As **a reporting manager** I must not read the CV, offer letter or pay, so that fairness in my team is kept | 5 | | | SEC-10, Q3 |
| US-14 | **Must not:** As **any other manager, employee or HR of another company/branch** I must see nothing of someone else's joiner | 2 | | | SEC-1, SEC-12 |
| US-15 | As **the HR Manager** I want the bell and Home to stay fast and the count to be one number so that I trust it | 3 | | | OPS-11, 12, 34 |
| US-16 | As **the company** I want every action recorded in a table so that an audit a year later can answer who and when | 2 | | | SEC-15 |
| US-17 | As **the company** I want the new data erased on the existing clocks so that nothing is kept longer than promised | 2 | | | PRIV-1, 3 |
| US-18 | As **the release owner** I want the migrate rehearsal, timing and outside checks done so that a bad release is caught first | 2 | enabler | | OPS-10, 13, 24-26, 30, 35, 36 |

**Total: 18 stories, 56 points.** No story is an 8. US-4 is the biggest (the narrow endpoint and lock); if the engineer cannot hold it to 5, split the lock and the endpoint. All INVEST checks pass; US-18 is an enabler, not "valuable" alone, kept because OPS-35/36 are P1.

**YouTrack-ready table (not created; your call):**

| Summary | Persona | Pts | ACs | Requirements |
|---|---|---|---|---|
| Joining block on the joiner form | HR Manager | 5 | AC-1..9 | SEC-11, 12; PRIV-6 |
| Joiner gives gender and DOB | Joiner | 3 | AC-10..12 | Q1 |
| New joiners card for the manager | Manager | 5 | AC-13..20 | SEC-13 |
| Joined press makes the Employee | Manager | 5 | AC-21..34 | SEC-1..5, 14 |
| Copy HR files, retry a failed one | Manager/HR | 3 | AC-35..39 | OPS-3, 15, 30 |
| Arrival-only when no form | Manager | 2 | AC-40..42 | |
| Send the sign-in on WhatsApp | Manager | 3 | AC-43..50 | SEC-6..9 |
| Not here yet | Manager | 2 | AC-51..54 | PRIV-2 |
| HR: new date, did not join | HR Manager | 3 | AC-55..57 | |
| Payroll task, warning, role setting | Payroll/HR | 5 | AC-58..62 | OPS-2, 27 |
| Leadership line | Leadership | 2 | AC-63 | PRIV-4 |
| Welcome card | Joiner | 2 | AC-64..66 | OPS-8 |
| HR-only document class | Manager (must not) | 5 | AC-67 | SEC-10 |
| Nothing visible to others | Others (must not) | 2 | AC-68, 69 | SEC-12 |
| Bell count and Home speed | HR/Manager | 3 | AC-70..72 | OPS-11, 12, 34 |
| Audit rows | Company | 2 | AC-73, 74 | SEC-15 |
| Erase on existing clocks | Company | 2 | AC-75, 76 | PRIV-1, 3 |
| Release checks | Release owner | 2 | AC-77..85 | OPS-10, 24-26, 35, 36 |

## 8. Acceptance criteria

**Navigation codes (every AC uses one):**
- **N-DESK** = Desk (`/app`) > search bar at the top > type "Alvoraa Joiner Submission" > Enter > click the row titled with the person's name. Signed in as HR Manager unless stated.
- **N-MGR** = ESS (`/hrms-employee`) signed in as the reporting manager > tab **Home** > card **New joiners** (above **Pending for you**).
- **N-HR** = ESS signed in as HR Manager or payroll-role holder > tab **Home** > card **New joiners**.
- **N-LEAD** = ESS signed in as a Leadership user > **Home**. **N-JOINER** = ESS signed in as the new employee > **Home**.
- Worked person: **Anil Kumar**, Packer, Noida, agreed **Tue 22 Dec**, manager **Sakshi Verma**, HR **Meera Nair** (invented).
- "Planned test" = `alvoraa_portal/tests/test_joiner_joined_189.py::<AC id>`; none written yet.

### US-1 Joining block
| ID | Path | Given / When / Then (oracle) |
|---|---|---|
| AC-1 | N-DESK on a row, status Invited, no sign-in | Given the row, When it opens, Then a section **Joining** shows labels **Agreed joining date** (Date field, calendar opens on click), **Reporting manager** (Link to Employee, typing "Sak" lists matches), **Designation**, **Branch** (both type-to-search), **CV**, **Offer letter**, **Other interview documents (optional)**. Oracle: DocType JSON fieldtypes Date, Link/Employee, Link/Designation, Link/Branch. |
| AC-2 | N-DESK > press **Make the sign-in** (button shown only after "Signs in with" is typed and saved, existing rule `alvoraa_joiner_submission.js:33-37`) | Given any of the six items or Company missing, When pressed, Then a dialog titled **Cannot make the sign-in yet** lists only the missing ones under "Still needed:", ends "Fill these in the Joining section, then press Make the sign-in again. Nothing was made." **OK**. Oracle: User count unchanged; no row in `Alvoraa Photo Access Log` with source "Joiner sign-in made". |
| AC-3 | N-DESK > type yesterday in **Agreed joining date** > Save | Then message **Pick today or a later day.** and the save is refused; same refusal through the API (server check). |
| AC-4 | N-DESK > date = today + 7 (with `alvoraa_joiner_link_days` 7) > Make the sign-in | Then refused: "The sign-in works for 7 days, so the joining day must fall inside them. Make the sign-in nearer the day." `[ASSUMPTION: words]`. Date = today + 6 passes. For a row that already has a sign-in, the date may not be later than the day before `expires_on`. **Default pending OQ-2.** |
| AC-5 | N-DESK > Reporting manager | Given a manager with no User, or Left, or another company's, When saved (also by direct API), Then refused: "{name} has no sign-in, so the Joined row cannot reach them. Pick someone with a sign-in." (no-sign-in case, 01b §4.1). The search lists only Active employees of the row's company. |
| AC-6 | N-DESK > **CV** > Attach file | Then PDF/JPG/PNG up to 5 MB accepted; a renamed `.exe`, a 6 MB file, a 13th file or a 21 MB total are refused; every stored `File` has `is_private=1`; a Desk upload with `is_private=0` is refused or stored private; a manager account's upload is refused. |
| AC-7 | N-DESK > Joining section help line | Exact text: "The manager sees the name, job and date, and gets the starting sign-in to send. The manager never sees the CV, offer letter or pay." (PRIV-6). |
| AC-8 | N-DESK as HR of company A | Reporting manager and Branch search never list company B people (two-company fixture). |
| AC-9 | N-DESK on a row made before this slice (sign-in made, no block) | Then the section is empty with the line "Add the day and the manager so the manager's row appears"; other buttons still work; no manager row appears for it. |

### US-2 Gender and date of birth
| ID | Path | Given / When / Then |
|---|---|---|
| AC-10 | The joiner's page `/joining` after sign-in, signed in as the joiner | Then **Gender** and **Date of birth** are asked and compulsory; sending without them is refused naming each by its label. `[UNVERIFIED: label text on joining.html]` |
| AC-11 | N-DESK > **Purge on their request** (or the nightly erase) | Then `gender` and `date_of_birth` are empty (added to `JOINER_FIELDS`, `alvoraa_joiner_submission.py:44-55`); "Export everything held" lists them. |
| AC-12 | ESS > My profile as an employee | Then gender and date of birth are **not** editable by the employee (not added to `MY_PROFILE_WRITE_FIELDS`). |

### US-3 Manager's card
| ID | Path | Given / When / Then |
|---|---|---|
| AC-13 | N-MGR, today Sat 19 Dec | Given Anil's agreed day is Tue 22 Dec, Then card **New joiners** shows grey heading **Joining soon** with "not your turn yet, nothing to do" and row **Anil Kumar** / "Packer · Noida · joins Tue 22 Dec (in 3 days)", **no button**, bell number unchanged, chip absent. |
| AC-14 | N-MGR, Tue 22 Dec | Then row **Anil Kumar joins today** / "Packer · Noida · agreed Tue 22 Dec" with **Not here yet** (text button) and **Joined** (primary); chip **1 to mark**; bell +1. No e-mail is sent (OPS-5). |
| AC-15 | N-MGR, Thu 24 Dec | Then **Anil Kumar was due on 22 Dec** / "Packer · Noida · 2 days ago"; text colour is the normal text token (no error/red class); still counted. |
| AC-16 | N-MGR with 6 joiners due | Then 5 rows, footer "Showing 5 of 6" and **See all 6**. |
| AC-17 | N-MGR with no joiners | Then no **New joiners** card; **Pending for you** unchanged. |
| AC-18 | HTTP `get_home` as manager | Then the row keys are exactly: reference, full name, designation, branch, agreed date, state, and for a stale row "marked by" name and time. Never mobile, e-mail, address, file, document type, amount. Same for HR, Leadership and welcome key sets (SEC-13). |
| AC-19 | Desk > change Reporting manager on the row, then both users open N-MGR | Then the row moves to the new manager and leaves the old one. |
| AC-20 | N-HR as HR Manager, manager Left or empty, day reached | Then row "Anil Kumar joins today" / "His manager cannot mark him. You can." with **Joined**. `[ASSUMPTION: words; addition beyond prototype, brief §13]` |

### US-4 The press
| ID | Path | Given / When / Then |
|---|---|---|
| AC-21 | N-MGR > **Joined** | Then sheet titled **Anil Kumar started on 22 Dec?** (date = today, **not editable**; D12), "Packer · Noida", "First day: today, 22 Dec. If he started on another day, tell HR.", "Anil joins your team's records. Payroll, HR and leadership are told. Next you can send him his sign-in on WhatsApp.", buttons **Back**, **Yes, he started**. No word "create". *(Prototype shows a picker; D12 removes it.)* |
| AC-22 | N-MGR > Joined > **Yes, he started** | Then exactly one Employee exists with the §4.3 values, `date_of_joining` = site today, `owner` = the manager, status Active; joiner row status **Made an employee**, `employee` set, `joined_on` today, `joined_by` the manager. Employee, link, stamps and login are one all-or-nothing step; file copies come after (OPS-19). |
| AC-23 | HTTP POST of the press with extra keys `date_of_joining=2026-01-01`, `company`, `reports_to`, `branch`, `employee_name`, `ctc` | Then the new Employee carries only row and server values. |
| AC-24 | After AC-22 | Then toast/sheet "Done. Anil Kumar is in your team's records. Payroll, HR and leadership have been told." and, on next Home load, the row is gone. |
| AC-25 | Two presses at once, from **two database connections** | Then exactly one Employee; the loser gets "Already marked" with "Sakshi Verma marked Anil Kumar as joined on 22 Dec at 9:12 am. Nothing new was made." (the same person sees "You marked Anil Kumar ..."); reply keys hold no `message`, `password`, `username`. **Test must be seen failing once with `for_update` removed** (CLAUDE.md §0). |
| AC-26 | Manager presses while HR presses Link the employee record | Then one Employee; HR's "Make their employee record" is refused while a manager row is waiting (`details_for_a_new_employee`). |
| AC-27 | A Desk-made Employee has the same `user_id`, or same company and `cell_number` | Then the press refuses, creates nothing, and says "A person with this mobile number already has an employee record. Tell HR." `[ASSUMPTION: words]` |
| AC-28 | Press as: another manager (same company); manager of company B; reporting manager after HR set them Left (live session); HR User of A on a B row; the joiner's own account; Guest; made-up row id; old manager after the row's manager was changed | Then **every** refusal shows the same sentence "You cannot mark this person as joined." and the Employee count is unchanged; a `security_logger` line exists. |
| AC-29 | Press at 00:30 IST (UTC date is yesterday), and a request carrying a different date | Then `date_of_joining` = the site's date, not UTC and not the request's. |
| AC-30 | POST press for a row whose agreed day is tomorrow | Then refused "This person is not due yet." and nothing changes. |
| AC-31 | 11th POST in an hour; a GET; a POST without `X-Frappe-CSRF-Token` | Then the 11th is refused ("You have pressed this too many times. Try again later." `[ASSUMPTION]`); the GET is refused; the tokenless POST is refused. Same for Not here yet. nginx 429 shows "Try again in a minute", not "Could not save" (OPS-22). |
| AC-32 | Force an error inside the press | Then no Employee, row unchanged, sheet "**Could not save.** Nothing was changed. Check your signal and try again. If it keeps happening, tell HR this code: JN-xxxx." **Back / Try again**; the Error Log holds no password and no name. |
| AC-33 | N-MGR slow server | Then button reads **Saving...**, is disabled, line "Saving. This can take a few seconds. Please do not press again." |
| AC-34 | HR marked did not join, manager taps Joined on the stale card | Then "HR has marked this person as did not join. Nothing for you to do." |

### US-5 Files
| ID | Path | Given / When / Then |
|---|---|---|
| AC-35 | After AC-22, Desk > Employee Anil Kumar > Documents table | Then **CV** and **Offer letter** rows are status Received (never Verified); each `File` is `is_private=1`, attached to nothing, owner Administrator; an unsigned request, and a manager's request, for its `/private/files/` address is refused. |
| AC-36 | Force the Offer letter copy to fail, then N-HR | Then Employee still exists; row **1 file did not copy · Anil Kumar** / "Offer letter. His record is made, the other 2 files are on it." with **Try again**; a good retry removes the row; a bad one says "Still could not copy the Offer letter. Try again, or tell support: JN-xxxx." Row names the type, never a file name. |
| AC-37 | Source file deleted by the 45-day clock before the press | Then the row says "Offer letter is no longer on the invite. Add it on Anil Kumar's record." with no Try again `[ASSUMPTION: words]`. |
| AC-38 | Local bench, presses with 2 files; then 12 files of 5 MB | Then no number is promised to the user (her Q1, 19 Dec): the sheet says "Saving..." and waits. Measured on the local bench, server time only: **1.08 s** median for 2 files (tester, 20 Dec; mine 1.06 s) and **1.44 s** for 12 files of 5 MB, both inside the about 2.5 s she decided on. The earlier target of "p95 under 500 ms" is withdrawn. Only if 12 files goes over 2.5 s, move the copy (not the insert) to the `default` queue with row and Employee names as the only arguments (OPS-20). |
| AC-39 | N-DESK > **Other interview documents (optional)** | Then one file is accepted (build default; OQ-3); a second upload replaces the first; it is copied as type `Other interview documents`. |

### US-6 Arrival only
| ID | Path | Given / When / Then |
|---|---|---|
| AC-40 | N-MGR > Joined where the joiner row is Invited (never sent) | Then the sheet's last paragraph reads "Anil has not sent his details yet. We will note that he started on this day. HR will finish his record. There is no sign-in message to send yet."; after **Yes, he started**: "Done. We noted that Anil Kumar started on 22 Dec. HR has been told." **OK**. No Employee; `joined_on`, `joined_by` set; N-HR row **Anil Kumar started on 22 Dec, details not sent** / "Ask him to send the form, then make his record. Noted by Sakshi Verma." **Open**. |
| AC-41 | Same, status Submitted but gender or DOB empty (a form sent before this slice) | Then arrival only; Desk Joining status says "Gender and date of birth are missing, so no record was made. Add them on this form, then press Make their employee record." `[ASSUMPTION: words]` |
| AC-42 | Manager taps Joined again, then HR links later | Then the second tap says Already marked; after HR's link the Employee exists, the payroll task and welcome card follow (rows with `joined_on` set only). HR's prefill date stays **today** (existing behaviour); the Desk line shows the noted first day. **Differs from prototype text "The first day will be 22 Dec" (OQ-4).** |

### US-7 Sign-in message
| ID | Path | Given / When / Then |
|---|---|---|
| AC-43 | After AC-22 with the username switch on | Then sheet **Send Anil his sign-in**: message (Hindi then English) with password shown as ••••••••, **Show the password**; text "Anil chooses his own password the first time he signs in. This one stops working after 7 days. After you send it, please delete the message from your chat." and "Sent it to the wrong person, or someone else saw it? Tell HR now."; buttons **Done**, **Copy message**, **Send on WhatsApp**. |
| AC-44 | Read the message | Then the help line names the HR person who made the invite (`invited_by`), never the pressing manager. |
| AC-45 | Tap **Send on WhatsApp** | Then the message is copied and WhatsApp opens with **no `text=` in the address** and no number; the reply has no phone key. |
| AC-46 | Tap **Done** having neither sent nor copied | Then inside the sheet: "You have not sent or copied it yet. It will not be shown again. HR can make a new one if you close now." **Go back / Close anyway**. |
| AC-47 | After a press on the test site | Then the plaintext password is in none of `tabVersion`, `tabError Log`, `tabNotification Log`, `tabEmail Queue`, `tabComment`, `tabActivity Log`, `Alvoraa Photo Access Log.reason`, the joiner or Employee row, or the job queues; the reply has `Cache-Control: no-store`; no browser storage holds it after the sheet closes. |
| AC-48 | Press with the username switch off | Then Employee made; manager sees "Done. Anil Kumar is in your team's records. His sign-in is not ready. HR has been told." `[ASSUMPTION]`; N-HR row **Sign-in not ready · Anil Kumar** with **Open** (uses `joiner_login.the_state` kind not_ready). |
| AC-49 | Manager calls `issue_a_new_password` and `sent_to_wrong_number` | Then both refused (HR roles only, `HR_ROLES_WIDE`). |
| AC-50 | Sign in with the press password (test site, username switch on); age `expires_on` 7 days | Then every API call but the change-password page is refused until a new password is chosen; after 7 days sign-in is refused with PASS-EXPIRED; turning on `force_user_to_reset_password` is still refused. |

### US-8 Not here yet
| ID | Path | Given / When / Then |
|---|---|---|
| AC-51 | N-MGR > **Not here yet** | Then sheet **Anil Kumar is not here yet?**, "This does not cancel anything. HR is told. The row stays on your list until he starts.", **Reason (optional)** with "Only HR sees this. Please do not write health or family details. 100 letters at most.", **Back / Tell HR**; toast "HR has been told. The row stays here until he starts." |
| AC-52 | After AC-51 | Then the row reads **Anil Kumar was due on 22 Dec** / "Packer · Noida · you told HR he is not here yet, 23 Dec" with **Joined** only; a second Not here yet POST is refused "You have already told HR." |
| AC-53 | Reason of 101 letters; a reason "wife in hospital" | Then 101 is refused by the server; the text is stored escaped and found in no table of AC-47's list except `not_here_reason`; the manager's next `get_home` has no reason key; not in audit `reason`, log lines, Error Log, nor copied to the Employee. |
| AC-54 | N-HR | Then row **Anil Kumar: manager says not here yet** / "Sakshi Verma · 23 Dec · "called, coming Monday"" with **Open** (to the Desk row). The joiner and Leadership never see it. |

### US-9 HR decides
| ID | Path | Given / When / Then |
|---|---|---|
| AC-55 | N-DESK > Joining status > **Set a new date** | Then dialog **Set a new joining date**, "New date", "The manager's row waits for that day.", **Back / Save the new date**; past date: "Pick today or a later day."; later than the window (AC-4): refused; saved date clears `not_here_on` and the manager's row returns as Joining soon. |
| AC-56 | N-DESK > **Mark did not join** | Then dialog "**Mark Anil Kumar as did not join?** The row leaves the manager's list. His files are erased after 45 days. This cannot be undone." **Back / Yes, he did not join**; result status Cancelled, `cancel_reason` "The joiner is not coming", sign-in closed, row gone from N-MGR; not offered once an Employee exists. HR User may do it (`HR_ROLES_WIDE`). |
| AC-57 | HR of company B or another branch tries both | Then refused. |

### US-10 Payroll task
| ID | Path | Given / When / Then |
|---|---|---|
| AC-58 | N-HR as a "Payroll team" user who is **not** HR Manager, role set | Then row **Set up attendance and bank details · Anil Kumar** / "Packer · Noida · joined 22 Dec · for HR and payroll" with **Done**, counted on the bell; shows no timer, no "days waiting", no per-person figure. An HR Manager without that role does **not** see this row (sees the Desk status line). With no role set, HR Managers of the company see it. Another company's users do not. |
| AC-59 | Tap **Done** | Then closed for all recipients; `payroll_done_by/on` set; Desk status line "Attendance and bank details marked done by {name} on {date}"; one audit row. No undo. |
| AC-60 | Salary Slip (docstatus 0 or 1, same company) with `start_date` <= first day <= `end_date` | Then the task row and the Desk Joining status show an amber box starting "!": "December salary slips are already made. Anil's days from 22 Dec are not in them. Add those days as arrears." With no such slip, no box. Never on the manager's, joiner's or Leadership's screen. No setting. |
| AC-61 | Org setup > set the payroll-role key to "Payroll team" as System Manager; as HR Manager; to "Employee"; to a role that does not exist | Then System Manager saves; HR Manager is refused and logged; "Employee" and the non-existent role fall back to HR Managers. A change writes a Version row. |
| AC-62 | N-HR with nothing due | Then no **New joiners** card (D13); **Pending for you** shows its own empty state; HR joiner rows never appear inside Pending and its chip excludes them. |

### US-11 to US-12
| ID | Path | Given / When / Then |
|---|---|---|
| AC-63 | N-LEAD, 3 joined in the last 7 days | Then line **3 joined this week** / "Noida 2, Ambala 1 · See who ›"; tap opens **Joined this week** "Your company. Name, job, branch and first day only." with rows and **Close**. Zero joiners: no line. Not on the bell. Another company's joiners excluded. A Leadership user with no Active Employee sees no line. No joiner tick needed. |
| AC-64 | N-JOINER on days 1, 7 and 8 after the press | Then days 1 and 7 show **Welcome, Anil** / "We are glad you are here. Your manager is Sakshi Verma." / "Need help? HR: Meera Nair, 98xxxxxx12" (only when the tenant has a phone or e-mail) / "Shows for 7 days. After Hide it does not come back." **Hide**; day 8 shows nothing. English only. |
| AC-65 | Tap **Hide**, reload | Then card absent; only the hide flag is stored. |
| AC-66 | `get_home` for an employee whose `date_of_joining` is older than 7 days | Then `welcome` is null and **no extra query** is run: the welcome card reads the three Employee fields it needs in the same read that finds the caller (`_me`), so the card costs nothing of its own. (Day 1 to 7 costs the card's own reads: boss, inviter, HR contact.) |

### US-13 to US-18
| ID | Path | Given / When / Then |
|---|---|---|
| AC-67 | As the reporting manager, a Positions reader in scope, the new employee, and HR of another company, list and open CV / Offer letter / Other interview documents through `get_employee_documents`, `open_employee_document`, `open_earlier_copy`, `open_my_document`, `get_my_documents`, Desk Employee child table | Then all refused or omitted; in **ESS > My profile > My documents** the new employee sees none of the three; ticking "Offer letter" in the people settings is refused; writing the tick straight into the setting still gives nothing; HR in scope opens them. Engineer re-greps all readers first (`inbox_api.py:1146`, `people_settings.py:274`, `zip_files`). |
| AC-68 | Another manager / ordinary employee, `get_home` | Then `joining.mine/hr/lead/welcome` empty or null; no row; no count change. |
| AC-69 | Two-company, two-branch fixture | Then HR, manager and leader of company B see nothing of A in any row, sheet or count; branch-narrowed HR sees only their branch. |
| AC-70 | Manager with 1 due row | Then nav total +1, Joining soon adds 0, press takes it back to 0. One function computes the number; `get_home` carries no count. |
| AC-71 | `get_home` with 1 and with 50 joiners (manager; HR) and for a person who manages nobody | Then equal query counts; zero new queries for the third; rows inside `get_home`, no second call; no cache; `HOME_KEYS` test passes with the new key. |
| AC-72 | 3G-throttled local bench | Then the difference in `get_home` time with and without the cards is reported. |
| AC-73 | After each of: press, Not here yet, new date, did not join, retry, Done | Then exactly one `Alvoraa Photo Access Log` row each with company, acting user, time; a rolled-back press leaves none; `reason` never holds free text. |
| AC-74 | Read logs after a press | Then lines carry reference, counts, outcome and user id only (OPS-31); never a name, file name, reason, password, phone or pay; `frappe.log_error` text is scrubbed. |
| AC-75 | Age a not-joined row to day 46, and erase a row holding a reason, CV and offer letter | Then CV and offer letter are gone at 46 days; reason, gender, DOB are empty on erase; no Version row remains; legal hold blocks it; a joined row's Employee copies stay (rule stays "as other employee documents"; open C3). |
| AC-76 | Press for a row with a reason | Then the Employee holds no copy of the reason. |
| AC-77 | Migrate rehearsal on a copy (`REHEARSAL.md`, own `COMPOSE_PROJECT_NAME`, read back) | Then joiner row count equal before/after, no `patches.txt` entry, an old joiner row breaks nothing, `scripts/check_app_integrity.py` passes. |
| AC-78 | `git diff` of the slice | Then `deploy/nginx.conf` is unchanged. |
| AC-79 | After a dev deploy, from outside | Then an unsigned and a manager request for a copied file's address are refused; the press reply's headers read back with `curl -si` (stdout and stderr captured) show `no-store` and the `/api/` location adds no cache header; the pin file, `docker top` and the new file in the container are read. |
| AC-80 | Release plan 07 §5 | Then it says whether nightly backups include private files and the rollback is "redeploy the previous image tag, migrations off", never "restore a backup". |
| AC-81 | Each tenant's site config | Then no `ignore_csrf` (DevOps reads it). |
| AC-82 | Before/after a press on the test site | Then row counts in `tabNotification Log`, `tabEmail Queue`, `tabToDo`, `tabComment` are unchanged; DevOps lists each tenant's Notification rules on Employee insert. |
| AC-83 | Ceiling test | Then the new module has its own `CEILINGS` entry (`test_portal_security_010.py:731`) with a comment per `ignore_permissions`; none of them is `frappe.set_user`; HR's existing endpoints gain none. |
| AC-84 | Phone, 390 px and 360 px, and 200% text | Then buttons are 44 px high, fields 16 px, text 12 px or more, no sideways scroll, long names wrap; dialogs have `role="dialog"` and `aria-modal`; Hide-password is a 44 px text button. A keyboard pass is a reviewer task. |
| AC-85 | Switch-on checklist per tenant | Then it lists: username switch on (System Settings `allow_login_using_user_name`), `alvoraa_joiner_form_on`, payroll role chosen, Leadership holders known, HR phone set. |
| AC-86 | After Joined, the confirmation sheet (and the arrival-only sheet) shows "Pressed by mistake? Tell HR" (her answer on R2, 19 Dec) | When the pressing manager taps it | Then HR's card gets one row "Pressed by mistake: <person>" with no reason text. The row is stamped `mistake_told_on`; nothing on the Employee, the login or the files changes. |
| AC-87 | The link works once | When the same manager taps it again | Then the reply is "You have already told HR." and nothing is written twice. |
| AC-88 | Only the manager who pressed can use it | When anyone else (another manager, HR, the joiner, Guest) calls it, or the row is not joined | Then they get the one refusal sentence, a security-log line is written, and nothing changes. |
| AC-89 | A waiting row (form sent, joining date set) is not expired when its 7-day form sign-in ends (her OQ-2 answer) | When the nightly job finds the sign-in past `expires_on` | Then the account is closed, `expires_on` is cleared, and the row stays `Submitted`. A row never sent still expires as today. |
| AC-90 | The 45-day document clock, the 90-day backstop and its 75-day warning count from the joining date for a row that has one | When the nightly job runs | Then a row with a joining date is not touched before that date plus the window. |
| AC-91 | HR may set a joining date up to 120 days ahead and never in the past (replaces AC-4's 6-day refusal) | When HR saves a date beyond 120 days or before today | Then the save is refused and says what to pick. |
| AC-92 | At Joined, a fresh 7-day password is made | When the press succeeds and the sign-in can be made | Then the message carries a new password valid 7 days from the press; the old joiner password is gone. |
| AC-93 | C1: the sign-in message sheet shows "Forward once and delete. Do not sign in as this employee." | When the manager sees the password after Joined | Then the line is on the sheet as a note. |
| AC-94 | C2: the pressing manager can cancel the password at once | When the manager taps "Sent to the wrong person? Cancel password now" while the password is live | Then the password stops working, sessions end, and the reply says it is cancelled. |
| AC-95 | C2: only the manager who pressed can cancel | When anyone else calls it, or the row is not joined | Then the one refusal sentence; nothing changes. |
| AC-96 | C2: a password already chosen or past its date has nothing to cancel | When the manager taps it then | Then the reply is nothing_to_cancel; nothing is written. |
| AC-97 | C2: the cancel is on the audit trail and HR is told | When a cancel succeeds | Then one "wrong number" audit row is written and HR's Home shows a Password cancelled row with Open. |
| AC-98 | C2: the screen names both deadlines | When the manager reads the wrong-person text | Then it names 72 hours (Data Protection Board) and 6 hours (CERT-In) from the moment the manager finds out. Counsel to confirm wording. |
| AC-99 | Types: CV, Offer letter, Other interview documents have recommended clocks | When a System Manager switches a site on | Then the recommended numbers are CV 6 months after exit, Offer letter 60 months after exit, Other interview documents 12 months after joining. They are typed in per site; nothing writes them (AC-132). |
| AC-100 | C3: the clock counts from the Employee's exit or joining date | When the job reads a row | Then Exit date needs status Left and a relieving date in the past; Joining date needs a joining date in the past. |
| AC-101 | C3: Left with no relieving date is kept | When the job meets such an Employee | Then nothing is deleted; the person is counted for HR to fix. |
| AC-102 | C3: the delete is complete | When a document is due | Then the attachment, its earlier copies and the child row go, one audit row "Employee document deleted by retention" is written, and the summary is refreshed. |
| AC-103 | C3: each run is bounded | When more than 200 documents are due | Then 200 go, each in its own savepoint, and the rest wait for the next day. |
| AC-104 | C3: a legal hold keeps the document | When the Employee is on legal hold | Then nothing is deleted. |
| AC-105 | C3: a read-only count comes first | When anyone runs scripts/employee_document_clock_count.py | Then it prints counts and changes nothing. Running it on each real tenant is a switch-on blocker (her decision 7). |
| AC-106 | C4: a no-show's gender, date of birth and reason go at 45 days | When the nightly job passes day 45 from the joining date | Then those three fields are emptied with the history swept; other typed details stay until day 180 (her decision 1). |
| AC-107 | C4: a made employee is never touched by this | When the row is Made an employee | Then the three fields stay. |
| AC-108 | C4: a missed joining date wipes by the machine alone | When the date passes with no press | Then the same wipe runs at day 45, the status does not change, and HR is told (her decision 2). |
| AC-109 | C6: "Not here yet" takes only fixed reasons | When the manager chooses one | Then only Running late, Unreachable, Asked to postpone, Declined, Other - call manager are accepted. |
| AC-110 | C6: free text is refused | When any other text is sent | Then it is refused with "Please choose one of the reasons on the list." |
| AC-111 | C6: the sheet is a pick list | When the manager opens it | Then there is a select and no text box. |
| AC-112 | C6: HR sees the chosen reason | When HR opens the row | Then the reason is shown; Desk shows it translated. |
| AC-113 | C7: "Prefer not to say" is offered | When the joiner picks gender | Then the option shows if the tenant has it. It is never created by this slice; scripts/gender_list_check_189.py only checks (her decision 4). |
| AC-114 | C7: gender and date of birth are wiped at day 45 for a no-show | When the C4 wipe runs | Then both are empty. |
| AC-115 | C8a: the person can see their own CV and Offer letter | When the new employee opens My profile > My documents after the press | Then those two are listed and open; interview notes are not (her decision 5). |
| AC-116 | C8a: the choice is a setting | When HR looks at a document type | Then a tick "Person may see" shows only on HR-only types; CV and Offer letter get it when created. |
| AC-117 | C8a: the open path refuses the rest | When the person opens an HR-only type without the tick | Then it is refused. |
| AC-118 | C8a: the manager still sees none | When the reporting manager lists documents | Then none of the three types appear. |
| AC-119 | C8b: HR can undo a Joined press within 7 days of the joining date | When HR Manager (or System Manager) of that company taps Undo the Joined press | Then the Employee is removed, the row goes back to Submitted, and the audit row "Joiner press undone" is written. |
| AC-120 | C8b: only HR of that company | When anyone else calls it | Then it is refused. |
| AC-121 | C8b: after 7 days it is refused | When called on day 8 | Then it says so; nothing changes. |
| AC-122 | C8b: an Employee with attendance, leave or pay records is not deleted | When the delete is blocked | Then everything rolls back and the error says to mark the person Left instead. |
| AC-123 | C8b: the sign-in is closed | When the undo succeeds | Then the account is closed and any password stops working; if that cannot be done, the whole undo is rolled back. |
| AC-124 | C8b: Payroll and Leadership each get one Home line | When an undo happened in the last 7 days | Then both see "undone" with no buttons; it is not counted. |
| AC-125 | C8b: a second undo does nothing | When repeated | Then the reply is nothing_to_undo. |
| AC-126 | C9: joiner audit rows end 5 years after exit | When the daily job runs | Then rows of Joiner sources for an Employee who is Left with a relieving date more than 5 years back are deleted. |
| AC-127 | C9: never-joined rows end 5 years after the row closed | When closed_on is more than 5 years back | Then they are deleted. |
| AC-128 | C9: only joiner audit rows | When other access-log rows are old | Then they stay. |
| AC-129 | C9: legal hold keeps them | When the Employee is on hold | Then they stay. |
| AC-130 | C9: the same count script reports how many audit trails would end | When it is run | Then it prints the number and changes nothing. |
| AC-131 | OPS-38: a press that fails after copying the files leaves no private bytes behind | When the press rolls back | Then files it wrote that no File row points at are removed from private storage. |
| AC-132 | Deletion ships off: no migrate or install writes a retention clock | When a site is migrated or a new tenant is installed | Then the three types carry no "Keep the file for" and no "Counted from"; the daily job deletes no document and the C9 audit pass deletes no audit row until a System Manager has set at least one clock. |
| AC-133 | Only the three types can carry a clock | When any other type, or one of the three that is not HR only, or one with a blank "Counted from", has a number | Then the job ignores it, and the form refuses to save a number with no "Counted from". |
| AC-134 | Only a System Manager sets the clock | When HR Manager edits "Keep the file for" or "Counted from" | Then they can read both, a save of theirs leaves them as they were, and a System Manager's save sticks. On a site with its own permission rows for this DocType, migrate adds the two level-1 rows. |
| AC-135 | The job deletes only this person's own copy | When a document is due and another record's file has the same bytes (a rehire, a joiner row on hold) | Then only the File row named `empdoc-<employee>-` (private, attached to nothing) or attached to this Employee is deleted, by name; the other rows and the bytes stay. A document row whose file is not this person's is removed and the file is left. |
| AC-136 | Undo removes the copies and the whole Employee | When HR undoes a press | Then the `empdoc-<employee>-` copies are deleted by name after the commit, and the Employee is deleted permanently, so no Deleted Document copy keeps gender, date of birth or mobile. |
| AC-137 | Undo keeps the audit rows, with their company | When HR undoes a press | Then each access-log row of the Employee keeps its text, loses the Employee link, takes the row's company, points at the joiner row and is marked; the C9 pass deletes them 5 years after the joiner row closes, and never an unmarked row. |
| AC-138 | Branch scope | When HR is limited to some branches (User Permission on Branch) | Then on Home and on Desk (list, open and every HR door) they see only the joiner rows of those branches; a row with no branch is outside. A System Manager and HR with no branch limit are unchanged. |
| AC-139 | A rehire with the same mobile is not stuck | When the mobile or sign-in already belongs to an Employee | Then the manager's press is refused with the way out (Link the employee record on the joiner form) and HR's manual path is not blocked by "wait for the manager". |
| AC-140 | A person who arrived is not a no-show | When the manager pressed Joined but HR has not finished the record | Then the 45-day clock deletes none of HR's files and wipes neither gender nor date of birth (a row with no press still does). |
| AC-141 | Every joiner audit row ends | When the 90-day backstop erases a live row | Then it is given a close date, so its audit rows end 5 years later. C9 finds joiner audit rows by an explicit list of sources, not by a name prefix, and a test fails when a new "Joiner" source is added without a decision. |
| AC-142 | An arrived, unfinished row is never erased by the 90-day backstop | When the manager pressed Joined, no Employee exists, and 90 days have passed | Then the backstop leaves the row, its details and its files alone. A row with no press, or one that already has an Employee, is erased as before. |
| AC-143 | HR is reminded once to finish it | When such a row is 90 days past (counted the same way as the backstop) and still has no Employee | Then whoever issued the invite gets one bell message that names the invite reference only, never the person: finish the record or cancel it, it is not deleted while it waits. |
| AC-144 | The reminder is sent once, not every night | When the daily job runs again | Then nothing more is sent. The send is stamped in `warned_on`; a failed send leaves no stamp, so the next night tries again. A `warned_on` older than the arrival (a warning sent before the person came) does not count. |
| AC-145 | An arrived row is not told it will be deleted | When an arrived, unfinished row is 75 days past | Then it does not get the "will be deleted" warning, because it will not be. |
| AC-146 | The four older HR doors obey the company and branch rule | When HR limited to branch A calls export, purge, cancel or make sign-in on a branch-B joiner (or one with no branch) | Then each is refused with a permission error, and nothing is exported, erased, cancelled or made. The own branch still works. |
| AC-147 | The migrate step for the clocks is proven | When a site has its own permission rows for Employee Document Type | Then migrate adds exactly two level-1 rows (System Manager read and write, HR Manager read only), and a second run adds none. |

## 9. Edge cases

| Case | Behaviour |
|---|---|
| Press after the agreed day (late) | Allowed. First day is still today (D12). If a month's slips exist, HR sees the warning (AC-60). Days between are HR's to fix. |
| Press when sign-in already Expired | Refused by the one sentence; HR uses "Invite again" (existing). Known limitation of Bad news 2. |
| Half days, hourly leave, carry-forward | Not touched. |
| Mid-month joiner, probation | Not touched; payroll warning only. |
| Re-hire (an old Employee with the same mobile) | The duplicate guard (AC-27) refuses; HR uses the existing manual path. |
| Reporting manager is the only one and has Left | HR can press (SEC-1b, AC-20). |
| Manager has no reports / no manager on the Employee | Row follows the joiner row's `reporting_manager`, not the Employee chain. |
| Circular reporting line | Not created: the joiner is new, so nobody reports to them. |
| Several joiners, one manager | Cap 5 with See all (AC-16). |
| Bulk week, HR enters 10 | One section per row; no bulk import (not asked). |
| Time zone / DST | `today()` of the site (AC-29). India has no DST. |
| Holidays, branch weekly off (e.g. Ambala Monday) | Not decided here: the first day may be a holiday; HR handles. |
| Two tabs, one manager | Second press: Already marked (AC-25). |
| Network drop after a good save | Sheet says "It may have gone through." The app re-reads the row before another press; the second press gives Already marked "You marked...". The date shown is today, kept in memory only. `[ASSUMPTION]` |
| Cancelled/amended | Terminal states; no amend. |
| Concurrent HR edit of the date while the manager presses | Row lock; later writer reads fresh values. |
| Joiner erased (`erased_on`) | No row for the manager; the press refuses. |
| Legal hold | Blocks erase only. |
| Employee later has no login | `the_state` shows it to HR (existing). |
| `received_by` on copied files | Set to the pressing user by existing `record_received_copy` (`employee_documents.py:93`); visible to HR only. Accepted. |

## 10. Non-functional requirements (from `nfr-budget.md` and 07 §3)

| Item | Number for this slice |
|---|---|
| Volume | Tens of joiners a month per tenant; DTC about 500 staff, five branches (memory, not re-checked). Manager rows capped 5; HR card capped 5 with See all. |
| API budget | Press: p95 under 500 ms (2 files), up to 2 s with "Saving..." (12 files). Home: no more than a flat delta; same query count for 1 and 50 rows. |
| Page | Rows add about 1-2 KB of JSON (07 §2, estimate). 3G budget 2.5 s unchanged and measured as a delta (AC-72). |
| Background | None first. Copy moves to `default` queue only if AC-38 misses; arguments: two names. |
| Rate | 10 presses and 10 Not here yet per user per hour, POST only; nginx 120/min per address stays. |
| Retention | CV, offer letter, interview file: 45 days on the joiner row (`alvoraa_joiner_document_days`); on the Employee as other employee documents (no automatic deletion today). Typed fields of a not-joined row 180 days. Audit rows indefinitely (her 19 Nov 2026 decision). |
| Sensitive data | Offer letter holds pay; gender and DOB personal; reason may hold health words. All HR-only, private, erased on existing clocks. |
| Cache | None. A cached row would show a stale Joined (07 §2). |

## 11. Data migration / backfill

- **Migrate adds columns only.** New fields on the joiner DocType, a Check on `Employee Document Type`, six `source` options. No data patch, nothing in `patches.txt`.
- **Created at migrate:** the three Employee Document Types if missing, `hr_only=1` `[ASSUMPTION: a tenant that already has a type called "CV" or "Offer letter" gets `hr_only` set on it too; confirm]`.
- **Existing joiner rows:** stay as they are, with an empty block; they never show a manager row (AC-9).
- **Existing tenants:** payroll-role key blank = HR Managers. Hide flag absent = card shows.
- **Rollback:** redeploy the previous image tag with migrations off (OPS-26b); the new columns are ignored by older code `[inferred]`. **Do not restore a backup** (restore is broken, ALV-720, not re-checked).
- Rehearsal: AC-77.

## 12. Notifications and messages

**No stored notice, e-mail, ToDo or Comment is written** (01b §4.7, PRIV-5). People are told by the rows above, drawn live. Exact copy is in the ACs. The sign-in message is the existing `_the_message`, shown once. Rows may carry the person's name because they are drawn live for people entitled to see them; no row ever carries a file name, pay, phone or the reason (except HR's own row, AC-54).

## 13. Localisation and accessibility

Every new string is wrapped for translation (`_()` in Python, `__()` in JS) and added to `en.csv`; **English only**. Hindi welcome drafts from 01b §4.9 are **not adopted** until a native reader approves them (ALV-462, the brief's "Later"). Dates in the site's date format. Frontline manager on a phone sees the same card at 390 px; the joiner with no smartphone sees nothing and HR says it aloud (brief, accepted). Accessibility: AC-84; a measured 195 px and keyboard pass are not yet done (01b §8).

## 14. Audit and traceability of change

Six new audit sources in `Alvoraa Photo Access Log` (AC-73), plus the existing `track_changes` Versions on the joiner row for HR edits (swept at erase). A year later you can answer: who pressed, when, which Employee, which files copied; not what the reason said. `joined_by`/`joined_on` live on the shell, which survives erase.

## 15. Compliance-impact sub-analysis (built on 01c; I do not re-derive it)

### 15.1 Data touched
| Field / object | Class | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| CV, offer letter, interview file | sensitive (offer letter holds pay) | hiring and contract record | employment (s.7(i)), **inference, not legal advice** (01c §4) | **Yes**, HR collects before day one. Without them the HR-only record of what was agreed does not exist; her requirement |
| Gender, date of birth | sensitive | Employee requires them (01c) | employment | **Yes** on the joiner form. Employee cannot be saved without them |
| Agreed date, manager, designation, branch | internal | route the row, become Employee fields | employment | Yes, low |
| Not here yet reason | **sensitive, free text** | tell HR | employment | Yes; 100 letters, HR only |
| Starting password | secret | first sign-in | | Not stored by us (hash only) |
| `joined_by`, `joined_on`, `payroll_done_by` | internal, names an employee | audit | | Yes |

### 15.2 Obligations engaged
| Obligation | Source | What the slice does | Feature |
|---|---|---|---|
| Reasonable safeguards, access control, logs | DPDP s.8(5), Rule 6 (01c §4) | structural HR-only, audit rows | AC-67, AC-73 |
| Breach intimation for a password sent wrongly | DPDP Rule 7 (01c §4; sources say in force 13 May 2027, **not checked against the gazette**), CERT-In six hours (baseline verified 24 Aug 2026, **stale**) | manager is told to tell HR now; HR's existing "Sent to wrong number" | AC-43, AC-49 |
| Counsel 16 Dec: unique password, 7 days, lock, delete line | `00-counsel-answers-2026-12-16.md` (01c) | reused unchanged | AC-43, AC-50 |
| No indefinite retention (counsel 18 Sep 2026) | 01c §4 | existing clocks; **Employee copy has no deletion date (R5)** | AC-75 |

`compliance-feature-map.md`: **not read by me this run**; I rely on 01c for the mapping. [not checked]

### 15.3 Visibility delta
**New:** a manager sees name, job, branch, date of a joiner before he is an employee; Leadership sees four facts of this week's joiners (no tick); HR/payroll see the task. **Not new:** any file. **Negative cases** are in the §6 matrix and AC-28, 67, 68, 69.

### 15.4 Decision automation
The tap is a human's decision (the reporting manager's); the system does not rate, rank or decide about a person. No AI. **No prohibited capability** is needed. The employee can contest through HR (new date, did not join, correct the record). Accountable human: the pressing manager, named in `joined_by`.

### 15.5 Retention and deletion
As §10. What survives an erase request: the shell (status, dates, `joined_by`, audit rows, Employee link), none of it personal detail; audit rows kept indefinitely by her 19 Nov 2026 decision. **Employee copies of the offer letter and interview file follow "same as other employee documents", which is no automatic deletion today (R5, C3).**

### 15.6 ⚠ Open compliance questions
| ⚠ Question | Who decides | Blocks |
|---|---|---|
| ⚠ R2: a manager can press for a no-show and make a ghost Employee (D1, D12) | Surbhi | not yet accepted by her; switch-on |
| ⚠ R3: the reason box may still collect health words | Surbhi | not yet accepted; switch-on |
| ⚠ C1: does the manager holding the password change counsel's 16 Dec advice? | Counsel via Surbhi | switch-on |
| ⚠ C2: when does "without delay" start if a manager learns of a wrong send? | Counsel via Surbhi | whether the manager needs a "Sent to wrong number" button |
| ⚠ C3: may an offer letter and interview notes stay on the Employee with no deletion date? | Counsel via Surbhi | switch-on (R5) |
| ⚠ Leadership sees joiner names with no tick (s.7(i) inference) | Surbhi, security engineer | none (her D6 stands) |
| ⚠ OQ-2 option B (longer sign-in life) would be a credential-lifetime decision | Surbhi, counsel | only if she picks B |

R1 (manager can take over the account) is **accepted** by her, 19 Dec (01c, her answers).

### 15.7 AI
None.

## 16. Open questions, assumptions, drops

| # | Question | Owner | Blocks | My default (so build can start) |
|---|---|---|---|---|
| OQ-2 | The joiner sign-in dies at `alvoraa_joiner_link_days` (7) and Expired is terminal, so a joining day more than 6 days away would expire first. (A) refuse such a date; (B) make the sign-in live until the agreed day + days (a longer credential). | Surbhi (B also counsel) | AC-4 wording; "Joining soon" length | **A**. It also makes the 14-day "Joining soon" cap unreachable, so I recommend deleting it |
| OQ-3 | Optional interview documents: one file or many? (copy keeps one per type) | Surbhi | AC-39 | one file; "put several into one PDF" |
| OQ-4 | Arrival-only: HR's prefill date stays today (existing) instead of the prototype's "first day will be 22 Dec" (a back-dated date makes Absent marks) | Surbhi | AC-42 | today; line on Desk shows the noted day |
| OQ-5 | Payroll role: one per **site** (as `alvoraa_leaver_confirm_role`) or per company in a group tenant? | Surbhi | AC-61 | per site |
| OQ-6 | CXO scenario "joined this month" versus the designed "this week" | Surbhi | AC-63 | week |
| OQ-7 | Two HR rows the prototype does not draw: "Sign-in not ready" and "His manager cannot mark him. You can." | Surbhi | AC-20, AC-48 | in |
| OQ-8 | Does "Set a new date" clear the single-use Not here yet? | Surbhi | AC-55 | yes |
| OQ-9 | Which tenants have the username switch on? None per 01c; System Manager must switch each on | Surbhi | AC-85, switch-on | per-tenant checklist |
| OQ-10 | Do HR Managers also see the payroll task when a payroll role is set? | Surbhi | AC-58 | no (her words) |
| C1-C3, R2, R3 | See §15.6 | | | |

**Waiting for her (OPS items):** none are open any more: OPS-21 (10 an hour) accepted, OPS-27 (payroll role) accepted, OPS-32 (weekly counts) not adopted, per her 19 Dec answers. **Branch: settled** (her 19 Dec word); no open question.

**Assumptions:** `[ASSUMPTION]` tags above; plus that HR sees the joiner list on Desk the way they do today; the manager's phone has WhatsApp.

**Prototype deviations that need her yes** (her design word was "go with this design"): picker removed (D12, already hers), Designation and Branch fields added (her answers), gender/DOB on the joiner page, one optional file (OQ-3), arrival-only HR line (OQ-4), two extra HR rows (OQ-7), "Joining soon" 14-day cap dropped (OQ-2).

**Subtract pass, what I removed:** the 14-day "Joining soon" cap (unreachable under A); many optional files; a "Sent to wrong number" button for managers; weekly hand counts (her decision); a queue (unless measured); a per-company role setting; any Notification Log kind; Hindi on new screens; a bulk import. **What I recommend dropping from the design if she agrees:** the 14-day cap, and the multi-file optional upload. Nothing else.

## 17. Traceability

Status key: **spec** = AC written, test planned in `alvoraa_portal/tests/test_joiner_joined_189.py`, **not written** (a gap until the test engineer builds it). Every row is therefore "spec, test pending" unless marked.

**Brief and decisions**
| Source | Line | Story | AC | Status |
|---|---|---|---|---|
| Brief §1 | HR enters agreed date, manager, CV, offer letter (+ her later designation, branch) | US-1 | AC-1..9 | spec |
| Brief §1 | Manager sees "joining soon", presses Joined | US-3, US-4 | AC-13..21 | spec |
| Brief §1 | Employee made, linked, documents copied | US-4, US-5 | AC-22, 35 | spec |
| Brief §1 | Payroll, leadership, HR told | US-10, US-11 | AC-58, 63 | spec |
| Brief §1 | Welcome at least a week | US-12 | AC-64 | spec |
| Brief §1 | "Everyone sees who joined, send a note" | slice 190 | none | **not adopted here**, split decision D10 (her "all ok") |
| Brief §5, §7 | HR "Joined, login not sent" task | US-7 | AC-48 | spec (changed by D3: manager sends) |
| Brief §7 | press-twice lock | US-4 | AC-25 | spec |
| Brief §7 | documents private; manager never sees CV, offer, password(HR-only becomes manager-sent by D3) | US-13 | AC-35, 67 | spec |
| Brief §7 | stale-row message | US-4 | AC-25, 34 | spec |
| Brief §7 | Did not join | US-9 | AC-55, 56 | spec ("Not here yet" replaces it for the manager) |
| D1(b) press creates Employee | | US-4 | AC-22 | spec |
| D2 / D12 first day today only | | US-4 | AC-21, 29 | spec |
| D3 manager sends password; R1 accepted | | US-7 | AC-43..50 | spec |
| D4 Leadership role | | US-11 | AC-63 | spec |
| D5 CV/offer HR only; Q3 | | US-13 | AC-67 | spec |
| D6 "Not here yet" single-use; payroll warning | | US-8, US-10 | AC-52, 60 | spec |
| D7 welcome 7 days from press, Hide | | US-12 | AC-64, 65 | spec |
| D8, D9 opt-in, branch audience | | slice 190 | none | **not adopted here**, slice 190 |
| D10 split | | | | decided |
| D13 HR card of its own | | US-10 | AC-62 | spec |
| Q1 gender, DOB on joiner form | | US-2 | AC-10..12, 41 | spec |
| Q2 designation; branch (settled 19 Dec) | | US-1 | AC-1, 8 | spec |
| Retention "same as other documents" | | US-17 | AC-75 | spec; C3 open |
| Her design asks: date picker, manager search box | | US-1 | AC-1 | spec |
| Her ask: dedicated section for the list | | US-3, US-10 | AC-13..17, 62 | spec |
| Brief success measures (5) | | | none | **gap**: measured by hand, no AC; baselines unknown (brief §9) |

**Prototype v3 screens**
| Screen | AC | Status |
|---|---|---|
| Desk Joining section, refusal dialog | AC-1..9 | spec |
| Desk Joining status, Set a new date, Mark did not join | AC-55, 56, 36, 40, 60 | spec |
| Manager New joiners card | AC-13..17, 19 | spec |
| Joined sheet, Already, Could not save | AC-21, 25, 32, 33 | spec |
| Send the sign-in sheet | AC-43..46 | spec |
| Arrived sheet | AC-40 | spec |
| Not here yet sheet | AC-51..53 | spec |
| HR / payroll card, rows, warning | AC-36, 54, 58, 60, 62 | spec |
| Leadership line and sheet | AC-63 | spec |
| Joiner welcome | AC-64..66 | spec |
| Review-bar controls | n/a | prototype only |

**SEC, PRIV, OPS**
| ID | AC | | ID | AC |
|---|---|---|---|---|
| SEC-1 | 28 | | OPS-1 | 25, 26 |
| SEC-2 | 23 | | OPS-2 | 29, 60 |
| SEC-3 | 83 | | OPS-3 | 35, 67 |
| SEC-4 | 25, 26, 27 | | OPS-4 | 82 |
| SEC-5 | 25 | | OPS-5 | 14 |
| SEC-6 | 47 | | OPS-6 | slice 190, **not adopted here** (D10) |
| SEC-7 | 45 | | OPS-7 | 69 |
| SEC-8 | 50 | | OPS-8 | 64, 66 |
| SEC-9 | 43, 49 | | OPS-9 | 75 (C3 open) |
| SEC-10 | 67 | | OPS-10 | 77 |
| SEC-11 | 6 | | OPS-11 | 72 |
| SEC-12 | 5, 8, 69 | | OPS-12 | 71 |
| SEC-13 | 18 | | OPS-13 | 38 |
| SEC-14 | 31, 81 | | OPS-14 | 25 |
| SEC-15 | 73 | | OPS-15 | 35 |
| PRIV-1 | 75 | | OPS-16 | 47 |
| PRIV-2 | 53 | | OPS-17 | 67 |
| PRIV-3 | 75 | | OPS-18 | 53 |
| PRIV-4 | 63 | | OPS-19 | 22, 38 |
| PRIV-5 | 82 | | OPS-20 | 38 (conditional, built only if it misses) |
| PRIV-6 | 7 | | OPS-21..23 | 31 |
| | | | OPS-24 | 78 |
| | | | OPS-25 | 79 |
| | | | OPS-26 | 80 |
| | | | OPS-27 | 58, 61 |
| | | | OPS-28, 29 | 47, 79, 45 |
| | | | OPS-30 | 38 |
| | | | OPS-31 | 74 |
| | | | OPS-32 | **not adopted**, her decision 19 Dec ("no weekly count") |
| | | | OPS-33 | 25, 26, 29 |
| | | | OPS-34 | 71 |
| | | | OPS-35 | 77 |
| | | | OPS-36 | 79 |

**Persona scenarios (brief §13), plus mine**
| Source | Scenario | AC | Status |
|---|---|---|---|
| Scenario / cross-functional | Manager presses late, payroll month closed | 29, 60 | spec |
| | Reporting manager changed or leaves | 19, 20 | spec |
| | HR and manager both act | 26 | spec |
| | Joiner never submitted | 40, 41 | spec |
| | No-show | 51, 52, 56 | spec |
| | Document copy fails midway | 36, 37 | spec |
| | CV and offer letter after the 45-day erase | 37, 75 | spec; C3 open |
| | Multi-company | 69 | spec |
| Scenario / usage bias | Manager never opens Home on the day | 15, 70 | spec |
| | 40 reports, 6 joiners | 16 | spec |
| | HR enters 10 joiners | 1, 9 | spec (no bulk import) |
| | CXO looks once a month | 63 | **gap**: designed as "this week"; OQ-6 |
| | Joiner has no smartphone | none | accepted in the approved brief ("HR says it aloud") |
| | Hindi-first joiner sees English | none | **not adopted**: "Later" (ALV-462); message already carries Hindi |
| | Payroll marks Done without doing | 59 | accepted in brief; Done shows who |
| Scenario / psychology | Fear that Joined "creates" something | 21 | spec |
| | Manager sees offer letter or pay | 28, 67 | spec |
| | Joiner announced against will | none here | slice 190 (D8); Leadership line AC-63 is a separate decision |
| | Cold welcome | 64 | spec |
| | Notes as popularity test; colleague judged | none | slice 190 |
| | Payroll tasks read as "HR checking me" | 58 | spec (no timer, no per-person figure) |
| Scenario (mine) | Sign-in expires before the joining day | 4 | spec; OQ-2 |
| | HR's files deleted by the 45-day clock | 37 | spec |
| | Manager's name beside HR's phone | 44 | spec |
| | Username switch off | 48, 85 | spec |
| | Many optional files | 39 | spec; OQ-3 |
| | Old form with no gender/DOB | 41 | spec |
| | Re-hire with same mobile | 27 | spec |

**Gaps listed:** the five brief success measures (no AC); the CXO "this month" scenario; the "joiner has no smartphone" and "Hindi" scenarios (accepted/later by the approved brief, her decision cited there); `compliance-feature-map.md` not read; no test yet written for any row.


**Added during the build (19 Dec 2026)**
| Source | Line | Story | AC | Status |
|---|---|---|---|---|
| Her answer on R2 | Pressed by mistake? Tell HR | US-5 | AC-86 to AC-88 | test in `test_joiner_joined_189.py` |
| Her OQ-2 decision | Waiting rows, 120 days, fresh password | US-1, US-5 | AC-89 to AC-92 | test in `test_joiner_joined_189.py` |
| Counsel C1 | Forward once and delete | US-5 | AC-93 | `test_joiner_joined_189.py`, DOM |
| Counsel C2 | Cancel password now, 72 h and 6 h | US-5 | AC-94 to AC-98 | `TestCancelPasswordNow`, DOM |
| Counsel C3, C9, her decisions 3 and 7 | Employee documents on their own clocks; audit rows 5 years | US-13 | AC-99 to AC-105, AC-126 to AC-130 | `test_employee_document_retention_189.py` |
| Counsel C4, C7, her decisions 1, 2, 4 | 45-day wipe of gender, date of birth, reason | US-1 | AC-106 to AC-108, AC-113, AC-114 | `TestTheEarlyFieldsGoAtFortyFiveDays`, `TestGenderAndBirthDate` |
| Counsel C6 | Fixed Not here yet reasons | US-5 | AC-109 to AC-112 | `TestNotHereYet`, DOM |
| Counsel C8a, her decision 5 | Person sees own CV and Offer letter | US-13 | AC-115 to AC-118 | `test_joiner_joined_189.py` |
| Counsel C8b, her decision 6 | HR undo within 7 days | US-5 | AC-119 to AC-125 | `TestUndoThePress`, DOM |
| OPS-38 | No orphan bytes after a failed press | n/a | AC-131 | `TestABrokenPressLeavesNoBytes` |
| Review round and her decisions, 20 Dec | B1, B2, M1, M3, F1 to F4, F7, F9, m2, deletion off | US-13, US-5 | AC-132 to AC-141 | `test_employee_document_retention_189.py`, `test_joiner_joined_189.py` (TestUndoLeavesNothingBehind, TestBranchScope, TestARehireIsNotStuck, TestAnArrivedPersonIsNotANoShow, TestClosedWhenErased) |
| Fix round 3, her word 20 Dec ("protect arrived records with reminder") | F2 (four older doors), F3 second half, n1 | US-13, US-5 | AC-142 to AC-147 | `test_joiner_joined_189.py` (TestAnArrivedRecordIsRemindedNotErased, TestBranchScope), `test_employee_document_retention_189.py` (TestTheMigrateStepThatGivesSystemManagersTheClocks) |

## 18. Definition of Ready check

| Box | Result |
|---|---|
| Brief: one outcome, her words, competitors, Kano, persona decisions, WOW, flowchart, out of scope, approved | **Pass** (approved "build this", 19 Dec) |
| Design: prototype reviewed (v3 agreed) | **Pass** |
| Design: ux-learnings logged | **Not checked** (01b says added) |
| Design: every state designed (empty, loading, error, no permission, first-time) | **Partial**: the new HR rows (OQ-7), arrival-only HR link, and the joiner page's two fields are not drawn |
| 01c and 07 §1-3 written | **Pass** |
| Gap analysis from source | **Pass** (G1-G18, places named) |
| Stories, INVEST, sized, must-not stories | **Pass** (18 stories, 56 points) |
| Every story has Given/When/Then with an oracle | **Pass** (85 ACs) |
| Traceability complete | **Pass with named gaps** above; **no test written yet** |
| Permission matrix with negatives | **Pass** |
| State diagram with actor, guard, refusals | **Pass** |
| Edge cases | **Pass** |
| NFR numbers | **Pass** |
| Migration stated | **Pass** |
| Compliance sub-analysis; every ⚠ has an owner | **Pass** |
| No prohibited capability | **Pass** |
| New-Frappe-app checklist | **n/a** (no app installed) |
| Open questions have owners; none blocks day one | **Pass** (each has a default). OQ-2 changes the wording of one refusal |

**Verdict: READY WITH CONDITIONS.** One box is partial (states not fully drawn). Five items need her yes before the build is accepted (OQ-2, 3, 4, 7, and the prototype deviations list), and four switch-on blockers need her or counsel (R2, R3, C1-C3 and the per-tenant username switch). None blocks the first day of work.

## Her decision on OQ-2 (19 Dec 2026, in chat): it replaces the default in AC-4

Her words: "Joiner record can't expire within 7 days. It should be kept until at least 4 months because that is the highest notice period anyone can have". And then: "yes the new joiner link had to expire in 7 days".

1. HR may set a joining date **up to 4 months ahead** (120 days). AC-4's 6-day refusal is replaced by a refusal beyond 120 days.
2. The joiner's **form sign-in still closes 7 days after the link is made**, as today.
3. A row whose form was sent **stays alive and waiting until its joining date**. When the sign-in closes, the row is not moved to terminal `Expired`. A row whose form was never sent expires as today.
4. The 45-day document clock and the 90-day backstop (with its 75-day warning) count from the **joining date** for a waiting row, not from `creation`. HR's CV and offer letter and the joiner's documents are kept until the press.
5. At Joined, a fresh temporary password is made, valid 7 days from the press (existing `joiner_login.DAYS`).
6. **Added to the counsel list (C4):** may the joiner's ID documents be kept for up to 4 months before joining? Counsel's October range was 30-60 days. Until counsel answers, the setting values are unchanged and only the clock's starting point moves.

Decision 4a (a joiner keeps a working sign-in after sending, until day 7) is unchanged.

## Her answers on the remaining items (19 Dec 2026, in chat)

- **OQ-3, one optional interview file:** no explicit answer. The spec default (one file) stands unless she says otherwise.
- **OQ-5, payroll role per site:** accepted. Her words: "ok as permission can be handled on company permission".
- **OQ-7, "Sign-in not ready":** her words: "Signin not ready because username sign-in is not switched on then the user id can be shared, when manager can't HR can do it from her new joiner form as it works today." So, **where username sign-in is off, the manager's sign-in card shares the existing login id**, the way today's message does, instead of HR getting a "Sign-in not ready" row. **"His manager cannot mark him":** HR acts from the joiner form, as today. The engineer must confirm, in the impact analysis, which login id today's message carries when the username switch is off.
- **R2 (pressed by mistake):** **not accepted as is.** Her fix: after the Joined press, the confirmation shows a link, e.g. "Pressed by mistake? Tell HR". It notifies HR to act. It undoes nothing by itself. New AC needed.
- **R3 (health words in the reason box):** **accepted.**
