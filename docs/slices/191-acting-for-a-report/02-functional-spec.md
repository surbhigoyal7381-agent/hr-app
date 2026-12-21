# 191 Acting for a report: functional spec

**Date:** 21 Dec 2026. **Author:** hrms-business-analyst. **Risk tier:** 1 (a stored claim about a person, on a record that decides pay; who may act for whom).
**Ticket:** ALV-745. **Status:** for Surbhi's gate (step 8 of `/slice-start`).

**Where I looked (proven by reading, not by running):** worktree `.claude/worktrees/191-acting-for-a-report`, branch `slice/191-acting-for-a-report`, `git log -1` = fec82d63 (origin/dev). Code read in that worktree: `alvoraa_portal/alvoraa_portal/attendance_correction.py`, `held_team.py`, `held_reminders.py`, `attendance_proof.py`, `attendance_levels.py`, `attendance_analytics.py`, `punch_fix.py`, `grooming.py`, `hooks.py`, `public/js/ess/portal.js`, `public/css/ess/panels.css`, `hrms/hrms/hr/doctype/attendance_request/attendance_request.json`, `hrms/hrms/alvoraa_hr_core/access.py`. Frappe source read read-only inside container `hrlocal-bench` (frappe at 988e54f). **No site was opened, no test was run, nothing was timed.** Inputs read in full: `01`, `01a`, `01b`, `01c` (with her 21 Dec decisions), `07` §1-3, prototype v1 (script and markup, not rendered), memory file `slice-191-manager-acts-for-report.md`.

## Bad news first

1. **The Whole team row form (`trAskForm`) has no place to show a refusal today, and v1 does not draw it.** `acForm` shows a refusal inside the form (`ac-refusal`, portal.js 8087). `trAskForm` and `trSubmit` (portal.js 20408-20460) show only a toast, which disappears. Her approved addition (tick on `trAskForm`) therefore needs a small new element, not just a line and a box. **I judge it needs one prototype v2 screen before US-4 is built** (section 12, OQ-1). The server work and the other two forms do not wait for it.
2. **Twelve existing test files call `raise_for_report`** (grep in `alvoraa_portal/alvoraa_portal/tests`: `test_attendance_correction.py`, `test_held_team_086.py`, `test_held_team_086_proof.py`, `test_held_day_085.py`, `test_punch_fix_087.py`, `test_punch_fix_release2_qa.py`, `test_bulk_fix_096.py`, `test_bulk_fix_096_qa.py`, `test_bulk_fix_096_edges.py`, `test_attendance_proof_103_c.py`, `test_levels_177_qa.py`, `test_security_alv411_412.py`). Any of them that builds a report with no login will start to be refused once the server rule exists. **I did not run them, so I cannot say which.** The engineer must list them and give those reports a login or a tick. This is expected, not a regression.
3. **A shared button class.** `.ac-acts` (panels.css 2133) is also used by the employee's own "Raise again" and "Withdraw" buttons (portal.js 8235, 8238). Her rule (buttons right-aligned) was agreed for the manager forms. Changing the class for everyone would move the employee's buttons too. The spec scopes it to the three manager forms (AC-47, AC-48).
4. **Two wording gaps in v1.** The HR line in the prototype says "reports to her" and "she told" and "sees it herself". The system holds no pronoun for anybody. The spec uses neutral words (section 10) and asks for her yes (OQ-2).
5. **Not checked:** how many HR portal and Desk users in each tenant would read the new lines; which roles "CXO" holds in `scope_has_permission`; the Desk layout of the new fields; whether `portal.js` bumps its `?v=` automatically (DevOps OPS-10 says line 85 of `hrms-employee.html`; my grep of `*.html` for "portal.js" returned nothing, so **I could not confirm it**; engineer to check).

## 0. Cross-module reach

| App | Touched? | How |
|---|---|---|
| `alvoraa_portal` | **Yes, all of it** | `attendance_correction.py` (`raise_for_report`, `month`, `team_days`, `to_review`, `_shape`, `install_review_fields`), `held_team.py` (two sends), `attendance_proof.py`-style hooks (new), `hooks.py`, `portal.js`, `panels.css` |
| `hrms` | Reads only | The Attendance Request DocType and its permissions are not edited. The two fields are Custom Fields added from `alvoraa_portal`, as every earlier field was (`install_review_fields`, attendance_correction.py 181) |
| `erpnext` | Reads only | `Employee` (`user_id`, `reports_to`, `status`, `employee_name`) |
| `frappe` | Reads only | `User.enabled`; insert order in `Document.insert` |
| `alvoraa_goals`, `alvox_compensation` | No | Nothing read, nothing written |

**HRMS domains:** attendance (the request, held days), payroll (an approved request changes the day that pay reads; **this slice adds no pay logic**), org structure (`reports_to` decides who may act). Leaves, appraisals, goals, compensation, learning: not touched.

**Three personas:** CXO (nothing new; sees what they already see), HR Manager (reads two new labelled facts), Employee (the report: unchanged screens; the line manager: the new line and tick; the frontline person with no login: told in person, now on record).

## 1. Gap analysis

| # | Requirement | What exists today (read) | Verdict | Cost |
|---|---|---|---|---|
| G1 | Page headed by the person ("Acting for Ravi") | Whole team day row opens `acForm` / `trAskForm`; missing-scan day opens `acHeldForm` (portal.js 8039, 8055, 20408). Reason list is `REASONS`, nine rows (attendance_correction.py 97). Her 20 Dec decision: no page | **Drop** (decided) | - |
| G2 | Record who raised it, as data | `owner` is the login (Frappe sets it to the session user on insert: document.py 797-808). Today's only other trace is a sentence appended to `explanation` ("Raised by X (id), their reporting manager...", attendance_correction.py ~3000). `punch_fix._filer` (punch_fix.py 838) works the filer out from `owner` at read time, but only for punch-fix cards and only by asking whether `owner` is HR now | **Extend**: one Custom Field, Link to Employee. **Cheaper rung rejected:** derive from `owner` at read time. It answers differently next year if the person's role changes; the same reason `alvoraa_decided_as` is stored (attendance_correction.py, comment above that field in `install_review_fields`). Her decision 20 Dec: stored field | S |
| G3 | Record "told in person" | `Grooming Mark.told_in_person` is a Check on another DocType (grooming_mark.json 85). Attendance Request has nothing | **Extend**: one Custom Field, **Select** not Check. **Why:** an unticked Check on the Desk form reads as "not told", the very state the design removed. A Select with an explicit "Not needed" cannot | S |
| G4 | "No login" test | `grooming._subject_user` (grooming.py 865) returns the login only if the Employee is Active, has a `user_id`, and the User is enabled. `grooming._decide` line 486 is the same rule | **Reuse the rule.** Engineer: call that helper if the import is clean, else three lines in `attendance_correction`. Either way one meaning of "no login", checked by a test that both agree | S |
| G5 | Refuse a no-login send with no tick, every door | One function inserts a manager's request: `raise_for_report` (the other two inserts of this DocType are the employee's own: attendance_correction.py 1394, punch_fix.py 809 and 1649). `send_held` and `send_bulk` call it per row inside a savepoint and turn a refusal into "Not sent. {sentence}" (held_team.py 230-262, 462-480) | **Extend**: one rule in `raise_for_report`; the several-people doors need only a different sentence | M |
| G6 | Server writes both fields, nobody forges or edits | `attendance_proof.stamp_proof_required` (before_insert) and `guard_proof_fields` (validate) are the exact pattern (attendance_proof.py 66, 97; hooks.py 289-345). Insert order in Frappe: `before_insert` (document.py 480) runs before `validate` (486) | **Extend**: two small hooks, copied pattern | M |
| G7 | HR reads the two facts | HR decides in the portal Approvals page (`to_review` 2196, row drawn by `apRowHtml` portal.js 8565) and in Desk | **Extend**: one line on the portal row; custom fields show on Desk form for free | S |
| G8 | "HR can filter all requests Meena raised" (brief, Current pain) | Desk list view filters on any field flagged `in_standard_filter` (docfield property exists: docfield.json 179) | **Configure**: set that flag on the manager field. No report. **Recommend.** The brief had "filter report by manager" as Later; this meets the stated pain at zero code. Needs her yes (OQ-3) | S |
| G9 | Rate limit (brief, OPS-5, OPS-15) | `field_checkin.py` uses `rate_limit(limit=10, seconds=3600)`; `send_held` and `send_bulk` already carry their own `_limited` (held_team.py 162, 403) | **Drop** (her 21 Dec Q2) | - |
| G10 | New notice to the report (OPS-2 second half) | `held_reminders.tell_employee` already writes a row for a held-day filing (held_reminders.py 220-235). `punch_fix.status_cards` already shows an ordinary manager-filed request on the report's own list, with the filer's name from `owner` (punch_fix.py 1292-1332) | **Drop** a new notice. Design screen B already says the report "will see it in their own list" | - |
| G11 | Hindi wording, HR trust weighting, manager ranking, CXO count, bulk acting, "Told: no" | Not asked or deferred in the brief | **Drop / Later** | - |

**What I recommend dropping, in one list:** the page (G1), the rate limit (G9), a new notice (G10), the "Told: no" state, a manager filter *report* (use the Desk filter, G8), and any copy of the old "Raised by..." sentence into the field.

**Source of truth for who raised it:** the new field `alvoraa_raised_by_manager`. The sentence in `explanation` stays as it is (HR already reads it; the 088 notice cuts it off after the blank line). No code reads the sentence to fill the field (PRIV-3).

## 2. Process flow

**Actors:** Meena Sharma (line manager, phone), Ravi Kumar (report, no login), Priya Nair (report, has login), HR Manager.

1. Meena opens Whole team (or a report's month). Server marks each day that Meena may raise (`can_raise` / `can_request`) and, **for those people only**, whether the box is needed (`needs_tick`).
2. Meena taps "Ask HR to fix" on Ravi's 14 Dec. A form opens with the reason list and a **required written reason**. Under it: the line "You are asking HR to count Ravi's 14 Dec. HR decides. Your name, Meena Sharma, is on this." and, because Ravi has no login, an **unticked** box "I told Ravi in person."
3. Meena picks a reason, types why, ticks the box, presses the button.
4. Server checks, in this order (the existing order is kept; the new check is last): incomplete call, own record, **direct report**, dates, reason, **organisation switch**, filing window and range rules, **written reason (ALV-418)**, then **the new tick rule**.
5. Server writes the request in "Waiting" with `alvoraa_raised_by_manager` = Meena and `alvoraa_told_in_person` = "Told in person" (Ravi) or "Not needed" (Priya).
6. HR opens the request and reads "Raised by: Meena Sharma (their manager)" and "Told in person: Yes · Meena says they told Ravi in person (a claim, not a check)". HR may ask Ravi or Meena. HR approves or declines. Meena cannot decide it (`attendance_doors.refuse_raiser_submit`, hooks.py).
7. Approved: the existing path corrects the day. Declined: the day stays as it was; Meena sees the answer. **The two fields never change after step 5.**

**Unhappy paths (each is an AC):**

| Where | What happens | Nothing stored? |
|---|---|---|
| Not a direct report, skip-level, leaver, or self | Existing sentences / own-record path. Fields stay empty on the own path | Yes |
| Organisation switch off (`manager_on_behalf_on`) | Existing sentence | Yes |
| No written reason | Existing sentence (ALV-418) | Yes |
| **No login and box not ticked** | New sentence, form stays open, typed text stays | Yes |
| Held-team or bulk send, a no-login row | Row refused with a sentence pointing to that person's own form; other rows go | Yes, for that row |
| Report has a login but Meena posts "told" by hand | Stored as "Not needed" | Row saved |
| Two sends for one person at once | Existing person lock; the second sees the first (attendance_correction.py, lock before `_subject`) | Second refused |
| Login disabled between page load and Send | Server refuses (box was hidden). Accepted limit, OQ-5 | Yes |

```mermaid
flowchart TD
  A[Meena opens a day of Ravi, her direct report] --> B{Server: is Ravi an Active direct report?}
  B -- No --> B1[Refused: not your direct report. Nothing stored]
  B -- Yes --> C{Organisation switch on?}
  C -- No --> C1[Refused: ask HR. Nothing stored]
  C -- Yes --> D{Written reason typed?}
  D -- No --> D1[Refused: say why. Nothing stored]
  D -- Yes --> E{Ravi has no user_id, or a disabled User?}
  E -- No, has a login --> F[Store Raised by Meena. Told = Not needed]
  E -- Yes --> G{Box ticked?}
  G -- No --> G1[Refused: tell Ravi in person, then tick. Nothing stored]
  G -- Yes --> H[Store Raised by Meena. Told = Told in person]
  F --> I{HR decides}
  H --> I
  I -- Approve --> I1[Day corrected by the existing path]
  I -- Decline --> I2[Day stays. Meena sees the answer]
  I -- No answer --> I3[Stays Waiting. A held day stays held]
```

## 3. States and transitions

There is **no new workflow and no new state**. The request keeps today's four states (`_state`, attendance_correction.py ~1190: waiting, approved, declined, withdrawn). The two fields are set once, at insert, and then frozen in every state.

```mermaid
stateDiagram-v2
  [*] --> Waiting: raise_for_report (manager, server stamps both fields)
  [*] --> WaitingOwn: employee's own request (both fields empty)
  Waiting --> Approved: HR submit
  Waiting --> Declined: HR decline
  WaitingOwn --> Approved: HR submit
  Approved --> Declined: HR cancel (on_cancel)
  Waiting --> Withdrawn: employee withdraws
  note right of Waiting: fields frozen from here to the end
```

| Transition | Actor | Server guard | Fields | AC |
|---|---|---|---|---|
| (none) -> Waiting, manager door | Line manager of an Active direct report | `raise_for_report`: `_reports_to(deep=False)`; switch; written reason; **tick rule** | Both set by the server only | AC-1 to AC-11 |
| (none) -> any, any other door (REST, Desk, import, amend, duplicate, own request, HR filing) | Anyone | `before_insert` clears both | Empty | AC-4, AC-31, AC-33 |
| Waiting -> Approved / Declined | HR in scope; **not** the raiser | existing `decide`, `refuse_raiser_submit`, `refuse_own_submit` | Unchanged; `guard` must not trip on a normal approve | AC-36, AC-41 |
| Any -> any, with a changed field | Anyone, any role including System Manager | `validate` guard refuses, one `SEC-2` log line | Unchanged | AC-32 |
| Approved -> Declined (cancel) | HR | existing `before_cancel` chain | Unchanged | AC-36 |

**Terminal states:** Approved (until cancelled), Declined, Withdrawn. Nothing about the fields is reversible: there is no edit.

## 4. Data model

**One DocType touched: `Attendance Request`** (standard, `hrms`, submittable, naming `HR-ARQ-.YY.-.MM.-.#####`; permissions in section 5). **Two Custom Fields**, created in `install_review_fields` (called by `after_migrate` and `after_install`, so a site built by `bench install-app` gets them, attendance_correction.py 181 and 241-251). Fieldnames are my proposals; I read the repo and neither exists anywhere (grep for both names returns only `01c`).

| Fieldname | Label | Type | Options / default | Flags | `depends_on` | Why an existing field cannot carry it |
|---|---|---|---|---|---|---|
| `alvoraa_raised_by_manager` | Raised By (Manager) | Link | Employee; no default | `read_only` 1, `no_copy` 1, `in_standard_filter` 1 (G8). `insert_after`: `alvoraa_decided_as` | none | `owner` is a User and is set for every raiser including HR and the employee; the `explanation` sentence is text. See G2 |
| `alvoraa_told_in_person` | Told in Person (a claim) | Select | `\nTold in person\nNot needed`; no default (empty) | `read_only` 1, `no_copy` 1, `insert_after`: `alvoraa_raised_by_manager` | `eval:doc.alvoraa_raised_by_manager` | A claim by the manager. Nothing on the DocType stores one. See G3 |

**Values:** empty means "no claim recorded" (own request, HR filing, or a request made before this release). "Told in person" means: report had no login and the manager ticked. "Not needed" means: report had a login (stored at send time, never updated). **There is no "Told: no".** A Check was rejected (G3).

**`read_only` is for the Desk screen only.** Frappe does not enforce it on save (01c, which searched `document.py` and `base_document.py`; I did not repeat the search). The server rules are SEC-4 and SEC-5 below.

**No new DocType, no child table, no setting.** The existing setting `manager_on_behalf_on` (attendance_correction.py 1679, unset means on) stays the only switch.

**What the server tells the browser (not stored):**

| Where | New key | Value | When |
|---|---|---|---|
| `month()` answer (attendance_correction.py ~760-800) | `needs_tick` | boolean | Only when `can_request` is true and `is_self` is false (the caller is the Active direct manager). Absent otherwise |
| `month()` answer | `asker_name` | the caller's own `employee_name` | Same condition. The line needs the manager's name; the page may already hold it elsewhere `[UNVERIFIED — engineer to confirm; use that source if so]` |
| `team_days()` row (attendance_correction.py ~2810) | `needs_tick` | boolean | Only on rows where `can_raise` is true |
| `team_days()` answer | `asker_name` | as above | Once per answer |
| `to_review()` row (HR) | `acting` | `{by: <manager name>, told: "Told in person" \| "Not needed"}` or absent | Built from the raw rows **before** `_shape`, as `attendance_proof.proof_rows(rows)` is (attendance_correction.py ~2230: "read from the raw rows, because `_shape` drops the proof columns") |
| `_shape()` (every list) | none | the two raw columns are removed, like the proof columns | So an employee's own list never carries them |
| `request_fields()` | adds the two columns behind `has_column` | | SEC-7 |

`needs_tick` is true when the report has no `user_id`, or the User does not exist, or `User.enabled` is 0. It never says which (PRIV-1). Computed per request, never cached (OPS-11).

## 5. Permission and visibility matrix

**Existing permissions on Attendance Request (read, attendance_request.json):** System Manager, HR Manager, HR User: read, write, create, submit, cancel, delete. Employee: read, write, create, delete (no submit, no cancel). **This slice changes none of them.** Row rules stay as they are: `scope_has_permission` and the row filter `scope_query_conditions` (hooks.py 806, 850), the manager's User Permission per report (`manager_scope`), and `review_queue_filters` for the portal queue.

| Who | Create the two fields | Read the two fields | Write after insert | Notes |
|---|---|---|---|---|
| **Server, manager path only** (`raise_for_report`, from the session) | Yes, at insert | n/a | n/a | The only writer |
| HR Manager / HR User in scope | No (cleared at insert) | **Yes**, on the request, in the portal queue and on the Desk form | **Refused** | Scope as today (company, branch) |
| System Manager | No | Yes | **Refused. Not exempt** | |
| The raising manager | Only through the form | Yes (their own raised requests; shown in the month they already see) | Refused | Cannot decide it (`refuse_raiser_submit`) |
| The report (Employee role, own record) | **No** (a POST with both fields set stores them empty) | **No** screen shows them; a data-access request would include them | Refused | The employee's lists drop the columns in `_shape` |
| Another manager, a peer, a colleague | No | **No.** They cannot see the request | No | Existing record permission |
| HR outside the branch or company | No | **No** | No | `scope_has_permission` |
| DTC Location Manager with review right | No | Yes **only** where the existing queue already shows them the request (visibility = visibility of the request, PRIV-5) | Refused | Memory note `dtc-location-manager-branch-access`; not re-read in code |
| CXO | No | As the request, if their login may already read it | Refused | **Not checked** which role carries CXO in `scope_has_permission` |
| Guest, public pages, `/assets/` | No | **No** | No | |
| Logs, notifications, exports, print formats, job arguments | **Must hold neither field's value nor the reason text** | | | PRIV-4, OPS-12 |

**The reach rule, for the avoidance of doubt (SEC-1):** "my Active direct reports", from `_reports_to(me_now.name, deep=False)` with the caller from `_employee_for` (Active only). **`access.employee_in_scope` is not used.** DevOps OPS-4 and OPS-17 say to reuse it; 01c SEC-1 shows why that is wrong (it answers "nobody" for a plain manager and "every person in my companies" for HR: access.py ~314, as 01c read it). I confirmed the current check in code: attendance_correction.py ~2938-2945. **OPS-4/OPS-17's wording is superseded by SEC-1.**

## 6. Epic and user stories

**Epic: a manager who speaks for a report leaves a record HR can read.** 25 points, 11 stories, none above 3.

INVEST check: each story stands alone except US-3 and US-4, which need US-1 and US-2 for the server answer (a dependency, not a blocker to starting). US-4 waits on one design screen (OQ-1). All are testable (ACs below). US-8, US-9 and US-11 are small on purpose: they are "must not" and "must stay true" stories, valuable because a regression there is a real-world harm.

| ID | Story | Pts | Screen | SEC / PRIV / OPS | ACs |
|---|---|---|---|---|---|
| US-1 | *As the HR Manager* I want the server to record which manager raised a request and what they claimed, set by the server alone, *so that* I read a fact and not a sentence | 3 | none (data) | SEC-2, SEC-3, SEC-4, SEC-7, OPS-2 | AC-1 to AC-6 |
| US-2 | *As the HR Manager* I want a request for a report with no login refused unless the manager says they told them, on every way in, *so that* nobody skips the tick | 3 | D | SEC-3, SEC-6, OPS-17 | AC-7 to AC-11 |
| US-3 | *As Meena (line manager, phone)* I want the line and, for a report with no login, the box on the day form and the missing-scan form, *so that* I know my name is on it and I say whether I told them | 3 | A, B, C, D | PRIV-1, PRIV-2, OPS-3, OPS-8, OPS-11 | AC-12 to AC-19 |
| US-4 | *As Meena* I want the same line and box on the Whole team row form, *so that* the third way in does not skip it | 2 | **new (v2)**, pattern of A | PRIV-2, SEC-3 | AC-20 to AC-22 |
| US-5 | *As Meena sending for several people at once* I want a no-login row refused with a pointer to that person's own form while the others still go, *so that* one tick cannot cover ten people | 2 | D (new sentence) | SEC-3 | AC-23 to AC-25 |
| US-6 | *As the HR Manager* I want "Raised by" and "Told in person" on the request I decide, *so that* I can judge and, if I doubt it, ask the person | 3 | E | PRIV-2, PRIV-5, SEC-7 | AC-26 to AC-30 |
| US-7 | ***Must not:*** *As the HR Manager* I must not be misled by a forged or edited field. Nobody (report, manager, HR, System Manager) can set the fields by REST, Desk, import, amend or duplicate, or change them later | 3 | none | SEC-4, SEC-5 | AC-31 to AC-36 |
| US-8 | ***Must not:*** *As an HR Manager* I must not receive a request from a manager for somebody who is not their Active direct report, for themselves as a report, or from a leaver | 1 | D (existing sentences) | SEC-1, SEC-2, SEC-6, A1-A4, A11 | AC-37 to AC-42 |
| US-9 | *As an HR Manager on an existing tenant* I want old requests left exactly as they are and a deploy that skips migrate not to blank my queue | 2 | none | SEC-7, PRIV-3, OPS-18, OPS-20 | AC-43 to AC-46 |
| US-10 | *As Meena (phone)* I want the buttons on these three forms on the right, *so that* my thumb finds them | 1 | A, B, C | OPS-14 | AC-47, AC-48 |
| US-11 | ***Must not:*** *As Ravi (no login)* my record must not leak: the login flag, the claim and the reason must not appear in logs, notices, caches or to anyone outside the request's readers | 2 | none | PRIV-1, PRIV-4, PRIV-5, OPS-11, OPS-12, W2 | AC-49 to AC-53 |

**YouTrack-ready table** (not created by me; Surbhi decides):

| Summary | Persona | Pts | Description (one line) | Links |
|---|---|---|---|---|
| ALV-745a Server stamps who raised and the claim | HR Manager | 3 | Two Custom Fields, before_insert stamp, session-only manager id | US-1, AC-1..6 |
| ALV-745b Refuse no-login send without tick, any door | HR Manager | 3 | Rule in `raise_for_report`, order kept | US-2, AC-7..11 |
| ALV-745c Line and box on day form and missing-scan form | Line manager | 3 | portal.js `acForm`, `acHeldForm`, flag from server | US-3, AC-12..19 |
| ALV-745d Line and box on Whole team row form | Line manager | 2 | `trAskForm`, inline refusal. **Needs prototype v2 screen first** | US-4, AC-20..22 |
| ALV-745e Several-people sends refuse no-login rows | Line manager | 2 | `send_held`, `send_bulk` sentence | US-5, AC-23..25 |
| ALV-745f HR sees Raised by and Told in person | HR Manager | 3 | `to_review` + `apRowHtml` + Desk form + standard filter | US-6, AC-26..30 |
| ALV-745g Nobody forges or edits the two fields | HR Manager | 3 | validate guard, `SEC-2` log line | US-7, AC-31..36 |
| ALV-745h Reach stays direct reports | HR Manager | 1 | regression tests, break-and-restore | US-8, AC-37..42 |
| ALV-745i Old rows untouched, deploy-safe | HR Manager | 2 | `has_column` guard, no backfill | US-9, AC-43..46 |
| ALV-745j Right-aligned buttons on three forms | Line manager | 1 | scoped CSS | US-10, AC-47..48 |
| ALV-745k No leaks | Frontline report | 2 | logs, notices, cache, flags | US-11, AC-49..53 |

## 7. Acceptance criteria

**Test data on an empty site (rule: a test builds its own data).** Company C1; manager **Meena** (Active, enabled User); her direct reports **Ravi** (no `user_id`), **Dev** (`user_id` set to a User with `enabled` = 0), **Priya** (enabled User), **Gita** (`user_id` set to a User name that does not exist, if the link allows it; else skip AC-9); **Sunil** (reports to another manager); **Anil** (reports to Meena, status Left); a skip-level **Tara** (reports to Ravi); **Kiran** (HR Manager, same company); **Omar** (HR User of a different company). Exact copy is in section 10.

### US-1 · The server records who raised it and the claim

- **AC-1** *Given* Meena raises for Priya (reason "Forgot to Punch In", written reason present, `told_in_person` not sent) *When* `raise_for_report` returns *Then* the new request has `alvoraa_raised_by_manager` = Meena's Employee id, `alvoraa_told_in_person` = "Not needed", and `Employee(alvoraa_raised_by_manager).user_id` equals the request's `owner`.
- **AC-2** *Given* Meena raises for Ravi with `told_in_person` = 1 *Then* `alvoraa_told_in_person` = "Told in person" and the manager field = Meena.
- **AC-3** *Given* the same for Dev (disabled User) with the tick *Then* stored "Told in person". With no tick the call is refused (AC-8).
- **AC-4** *Given* Meena passes **her own** Employee id *Then* the call goes down the own-request path (`_subject` returns `is_self`); both fields are empty on the new request; a `told_in_person` = 1 sent with it is ignored.
- **AC-5** *Given* a call carrying an extra argument named `alvoraa_raised_by_manager` set to another employee *Then* the stored value is Meena's, taken from the session (Frappe drops arguments the function does not declare; the test proves the outcome, not the mechanism).
- **AC-6** *Given* Meena posts `told_in_person` = 1 for Priya (has a login) *Then* the stored value is "Not needed". The server never stores a claim the form did not offer.

### US-2 · The no-login rule, on the server

- **AC-7** *Given* Ravi and a missing tick (0, missing, or any value that is not 1) *When* Meena sends with a valid reason and written reason *Then* the call fails with HTTP 417 and the exact sentence S3 (section 10); **no Attendance Request exists for Ravi afterwards** (row count unchanged).
- **AC-8** *Given* Dev (disabled User) and no tick *Then* AC-7's result, with Dev's first name.
- **AC-9** *Given* a report whose `user_id` points at no User *Then* treated as no login (refused without tick). `[skip if Frappe's link check forbids creating the data; then assert the helper alone with a mock]`.
- **AC-10** *Order of sentences is unchanged.* With no tick **and** (a) a non-direct report → the direct-report sentence; (b) the organisation switch off → the switch sentence; (c) no written reason → "Say why, so HR can decide. A reason is needed on every request." Each appears first; the tick sentence only when all of those pass.
- **AC-11** *Given* the tick rule is broken (the check commented out) *Then* AC-7 fails. (Test engineer: break it, watch it fail, restore it.)

### US-3 · The line and box on the day form and the missing-scan form

- **AC-12** *Given* Meena opens `acForm` for Ravi's 14 Dec *Then* under the written reason and above the buttons the page shows line S1 with Ravi's first name and "Meena Sharma", then an **unticked** box labelled S2 with the word "Required" in text, then the help S2b. The old line "HR decides this. Your name goes on the request, so they know you are standing behind it." is **gone** from that form (replaced, not added to).
- **AC-13** *Given* the same for Priya *Then* only the line S1 shows; no box, no help text. After a successful send the toast reads S6.
- **AC-14** *Given* Meena opens the missing-scan panel (`acHeldForm`) for Ravi's held day *Then* the same line and box show above "Send to HR for Ravi". The payload of `raise_for_report` carries `told_in_person` = 1 only if ticked, otherwise 0. After a successful send the toast reads "Sent to HR. HR decides." (as drawn); for a no-login report: S5.
- **AC-15** *Never pre-ticked.* Open the form, tick, press Cancel, open again → unticked. Open, send, get a refusal → box state is what the manager left, but a **new** open is unticked. (DOM test; ties to brief U1.)
- **AC-16** *Given* the refusal S3 *Then* it shows **inside the form, above the buttons**, with `role="alert"`, and the picked reason and the typed written reason are still there.
- **AC-17** *Given* `month()` for Meena opening Ravi, Dev, Priya *Then* `needs_tick` is true, true, false (same shape for Ravi and Dev, no hint which kind). For Sunil (not a direct report) and for Meena opening her own month: **no** `needs_tick` key.
- **AC-18** *Given* a phone at 390 px wide *Then* no sideways scroll; buttons and the tick row at least 44 px tall; field text 16 px; the tick box 24 px inside a 44 px row. (Browser test; **the prototype was drawn to these numbers, not measured on a device**.)
- **AC-19** *Given* Meena has chosen a run of 3 days (the "last day" box, `bkLastBox`) *Then* the line reads S1m, and the box and rules are unchanged. (**S1m is new wording; OQ-2.**)

### US-4 · The Whole team row form

- **AC-20** *Given* Meena opens "Ask HR to fix" on Ravi's row in Whole team *Then* `trAskForm` shows the line and the unticked box as AC-12; for Priya the line only.
- **AC-21** *Given* `team_days` for a page of 5 rows and a page of 50 rows *Then* `needs_tick` is present only on rows where `can_raise` is true, and the number of added database reads is the **same** (at most 2) for both (query-count test).
- **AC-22** *Given* the refusal S3 on that form *Then* it shows **inside the form** (new element, `role="alert"`) and as a toast, and the typed text stays. After success the toast reads S5 or S6.

### US-5 · Several-people sends

- **AC-23** *Given* `send_held` with three rows, Ravi, Dev and Priya, each a valid held day *Then* Priya's row is sent (`ok` true) and Ravi's and Dev's rows are `ok` false with sentence "Not sent. " + S4; `sent` = 1, `not_sent` = 2; no request exists for Ravi or Dev.
- **AC-24** *Given* `send_bulk` with the same three people *Then* the same result.
- **AC-25** *Given* a row naming Sunil (not a direct report) *Then* the existing fixed sentence `NOT_YOURS` and the `SEC-1` log line are unchanged, and the answer says nothing about logins.

### US-6 · HR reads it

- **AC-26** *Given* Kiran (HR Manager of C1) opens Approvals → "Attendance fixes" *Then* Ravi's waiting request shows "Raised by: Meena Sharma (their manager)" and "Told in person: Yes · Meena says they told Ravi in person (a claim, not a check)"; Priya's shows "Not needed · Priya has a login" (S7; shortened on 21 Dec, security F2).
- **AC-27** *Given* a request with both fields empty (own request, HR-made, or made before release) *Then* neither line shows and nothing else on the row moves.
- **AC-28** *Given* a `to_review` page of 50 rows *Then* `acting.by` carries the manager's **name**, found with **one** added read for the page (query-count test).
- **AC-29** *Given* Kiran opens the request in Desk *Then* both fields are visible and read-only, the second only when the first is set; in the Desk list the sidebar filter "Raised By (Manager)" returns Meena's requests.
- **AC-30** *Words test:* none of the new strings, labels or refusals contains "consent", "agreed", "confirmed by employee", or any word describing a person by a trait ("illiterate", "uneducated"). They describe the account ("has no login").

### US-7 · Must not: forged or edited

- **AC-31** *Given* Priya (Employee role, own record) POSTs `/api/resource/Attendance Request` with both fields set *Then* the stored row has both empty. Same through the Desk "New" form and a Data Import row.
- **AC-32** *Given* a saved manager-raised request *When* Kiran (HR Manager), Meena, Priya and a System Manager each try to PUT a **different** value into either field *Then* each is refused with a sentence, the stored values are unchanged, and exactly one `SEC-2` line is written per attempt, containing the doctype and request name and **no** employee name or reason text.
- **AC-33** *Given* a manager-raised request that is cancelled and amended, or duplicated *Then* the new draft has both fields empty.
- **AC-34** *Static test:* no `db_set`, `set_value` or `update` call in `alvoraa_portal` (other than the insert path and the test files) names either field.
- **AC-35** *Given* Priya's stale form (loaded before, carrying the same two values) is saved without changing them *Then* no refusal and no log line. (The guard refuses a **change**, not a save.)
- **AC-36** *Given* HR approves, declines, or cancels a manager-raised request through `decide` and through Desk *Then* it succeeds and both fields are unchanged afterwards.

### US-8 · Must not: reach

- **AC-37** *Given* Meena for Sunil *Then* PermissionError with "Sunil Rao does not report directly to you, so this is their own manager's to raise. You can still open their attendance to see what happened." (pattern unchanged); no row.
- **AC-38** *Given* Meena for Tara (skip-level) *Then* the same sentence; no row.
- **AC-39** *Given* Meena's own Employee status is Left but her session is open *Then* refused (no Active Employee for the login); and *given* Meena for Anil (Left) *Then* refused.
- **AC-40** *Given* Meena, when she is also an HR user who raised the request *Then* she cannot approve it (existing `refuse_raiser_submit`).
- **AC-41** *Given* the existing tests for AC-37 to AC-40 and the existing refusals (switch, written reason, filing window) *Then* they pass unchanged, **except** that a test whose report has no login now needs the tick or a login (OQ-6).
- **AC-42** *Break-and-restore:* swap `_reports_to(me_now.name, deep=False)` for any wider check and AC-37 and AC-38 fail.

### US-9 · Old requests, deploy safety

- **AC-43** *Given* a site with old requests *When* `after_migrate` runs (twice) *Then* both columns exist, the Custom Field rows exist once, and the count of old requests with a non-empty value in either column is 0.
- **AC-44** *Given* `has_column` returns false for both (a deploy that skipped migrate) *Then* `to_review`, `my_requests`, `month` and `team_days` return rows with no error, and the HR row shows no new lines.
- **AC-45** *Given* a fresh site built by `bench install-app` with no migrate *Then* the columns exist (install hook).
- **AC-46** *Rollback (untested control, listed as such):* the previous image tag runs against a database that keeps the two empty columns. Restoring from backup is **not** offered as the rollback (ALV-720).

### US-10 · Buttons

- **AC-47** *Given* `acForm`, `acHeldForm`'s send button, and `trAskForm` *Then* the button row's computed `justify-content` is `flex-end`, at 390 px and at laptop width.
- **AC-48** *Given* the employee's own "Raise again" and "Withdraw" buttons (portal.js 8235, 8238) *Then* their alignment is unchanged.

### US-11 · No leaks

- **AC-49** *Given* the flag `needs_tick` *Then* it is a plain boolean; its absence/presence follows AC-17; no `frappe.cache` key and no template carries it (grep); the API answer carries no public cache header.
- **AC-50** *Given* one full raise for Ravi *Then* the security log, the error log, the job queue arguments and the Notification Log hold neither field's value nor the written reason.
- **AC-51** *(W2)* *Given* a held-day filing for Dev (disabled User) *Then* `tell_employee` writes exactly one Notification Log row for Dev (type Alert, `document_type` "Attendance"), no email is queued (Alert never emails: frappe `hooks.py` 82 `notification_skip_email_types = ["Alert"]`), and its body contains neither new field's value. For Ravi (no `user_id`) no row is written.
- **AC-52** *Given* Omar (HR User of another company) *Then* PermissionError on Ravi's request, and it is not in his `to_review`.
- **AC-53** *Given* the whole change *Then* no new `ignore_permissions` appears and `NoQuietBypass.test_this_module_never_ignores_permissions` (test_attendance_correction.py) passes; no new `rate_limit` decorator is added to `raise_for_report`.

**Non-automated checks (named, not hidden):** the usability test (five managers, phone: done under two minutes, nobody ticks without having told the person; change the design if two of five tick without reading); a keyboard and screen-reader pass on the three forms (WCAG 2.2 AA for these screens only); a measured gzip size of `portal.js` before and after (**OPS-8: added JS under 1 KB gzipped**; no new `<img>`, `url()`, static file or CSS file: OPS-9); a check that the page's script version changes so managers get the new form (OPS-10).

## 8. Edge cases

| Case | What happens | Where decided |
|---|---|---|
| Report moves branch or changes manager after the request | The stored manager stays as who raised it; HR still reads the name | AC-54 below |
| Manager has left before HR decides | `alvoraa_raised_by_manager` is a Link to an Employee that still exists with status Left; HR still reads the name | AC-55 |
| Report is given a login later | Value stays as stored at send time ("Told in person"). Not updated. It is a claim about the time of sending | By design (SEC-3: stored at send time) |
| Report's login disabled, then re-enabled | Judged at each send, never remembered | AC-8 |
| Manager and report in different companies | Existing: request `company` = the report's company; HR of that company reads it | Unchanged |
| Circular reporting line (A reports to B, B to A) | Each is the other's direct report; `refuse_raiser_submit` stops the raiser deciding | Unchanged |
| Back-dated day | Existing filing window (`_refuse_outside_filing_window`); a held day is never outside it | Unchanged |
| Mid-period joiner, probation, half day | Existing rules; the new rule asks only about the login | Unchanged |
| Two requests for one day | Existing overlap rule (`validate_request_overlap`) and the person lock | Unchanged |
| Two managers send for one person at once | Existing lock; second sees the first | Unchanged |
| Re-hired employee (new Employee record) | Treated as any Employee | n/a |
| Manager ticks every time | Cannot be prevented by software. Name is on every claim, HR may ask. **Residual risk accepted by Surbhi 20 Dec ("go with the design")** | 01c section 9 |
| Login disabled between page load and Send | Server refuses with S3 while the box is hidden. Reload shows the box. **Accepted limit** (rare: needs HR to disable a login in those minutes). If she wants the box to appear on that refusal, it is a small extra | OQ-5 |
| HR files a request for someone in Desk | Both fields empty; HR sees nothing new | AC-27 |
| Employee withdraws a manager-filed request | Existing; fields unchanged | AC-36 |

Added ACs for the two rows above:
- **AC-54** *Given* Ravi's `reports_to` is changed from Meena to Sunil after Meena filed *Then* HR's row still reads "Raised by: Meena Sharma".
- **AC-55** *Given* Meena's status becomes Left after she filed *Then* HR's row still reads "Raised by: Meena Sharma" (name found from the Employee record, whatever its status).

## 9. Notifications and messages

**No new notification, email, SMS, bell or toast other than the copy in section 10.** Email is muted bench-wide and DTC logins have no mailbox (memory notes); nothing here depends on email.

| Existing notice | Trigger | Recipient | Change |
|---|---|---|---|
| `held_reminders.tell_employee` row (D3) | A manager files a held-day request | The report, if the Employee has a `user_id` (held_reminders.py 225) | **None.** Body names the manager and the time; contains neither new field (AC-51) |
| 088 monthly notice | Existing | Report | None. The "Raised by" sentence stays after a blank line so it is not printed |

**W2 answered (proven by reading `held_reminders.py` 208-235 and frappe `notification_log.py` 61-68, `hooks.py` 82):** for a report with a **disabled** login, `tell_employee` still writes one in-app Notification Log row, because it checks only that `user_id` is set. The row is type Alert, so **no email is ever sent**. The disabled person cannot sign in to read it. If HR re-enables the login later, the person sees "{Manager} added {time} for {day}...", which is accurate. **For a report with no `user_id`: no row.** **Recommendation: leave it unchanged.** It leaks nothing new. Not run on a live site.

**What must never leak:** the reason text and the claim must not appear in any of the above, in a log line, or in a job argument (PRIV-4, OPS-12).

## 10. Exact copy (every string translatable, `_()` on the server and `drT()` in the portal)

| ID | Where | Words | Source |
|---|---|---|---|
| S1 | Line, one day | "You are asking HR to count {First}'s {day}. HR decides. Your name, {Manager name}, is on this." Day as "14 Dec" | prototype v1 `you()` |
| S1m | Line, a run of days | "You are asking HR to count {First}'s {n} days, {first day} to {last day}. HR decides once, for all {n} days. Your name, {Manager name}, is on this." | **New, needs her yes.** Replaces today's "HR decides once, for all {n} days. Your name goes on the request." (portal.js ~20919) |
| S2 | Box | "I told {First} in person." with "Required" beside it | v1; her decision 20 Dec |
| S2b | Help under the box | "{First} has no login, so the portal cannot show them this request." | v1 |
| S3 | Refusal, no login, no tick | "{First} has no login, so HR cannot show them this request. Tell {First} in person, then tick the box. Nothing was sent." | v1 refusals screen |
| S4 | Several-people refusal | "{First} has no login, so this one cannot be sent with others. Open {First}'s own day, tick that you told them, and send it from there." Shown as "Not sent. " + S4 | **New, needs her yes** (her 21 Dec decision asked for "a sentence pointing to that person's own form") |
| S5 | Success, no login | "Sent to HR. HR decides. It is recorded that you told {First} in person." | v1 |
| S6 | Success, has login | "Sent to HR. HR decides. {First} will see it in their own list." | v1 |
| S7a | HR line 1 | "Raised by: {Manager name} (their manager)" | v1 said "reports to her": **pronoun removed, needs her yes** |
| S7b | HR line 2, ticked | "Told in person: Yes · {Manager name} says they told {First} in person (a claim, not a check)" | 01c PRIV-2; v1 said "she told" |
| S7c | HR line 2, login | "Told in person: Not needed · {First} has a login" | 01c said "sees it herself"; shortened on 21 Dec (security F2) because an enabled login never used still counts as a login |
| (kept) | Existing refusals | Direct-report sentence; "Your organisation does not let a manager ask for somebody else's attendance to be fixed. Ask HR to correct this day."; "Say why, so HR can decide. A reason is needed on every request." | attendance_correction.py, unchanged |

`{First}` = the first word of `employee_name`, the same rule the held form uses (portal.js 8041); if empty, "them". The server builds S3 and S4; the browser builds S1, S2, S5-S7. The word "consent" appears nowhere (AC-30).

## 11. Localisation, accessibility, frontline phone

- Every string above in `_()` / `drT()`. No Hindi in this slice (needs a native reader; slice 180 rule; brief "Later", and her 20 Dec "yes to all recommendations").
- Dates "14 Dec" as the portal already prints them. No times, so no time-zone or DST question.
- Box has a visible label, is keyboard reachable, focus visible; "Required" is words not colour; refusals `role="alert"` (01b).
- **The frontline person with no login sees nothing on any screen.** That is the point. The only message to them is the one the manager says aloud. The manager's phone is the screen.

## 12. Prototype parity: what v1 does and does not draw

| Item | In v1? | Spec | Action |
|---|---|---|---|
| A day form, B has-login, C missing-scan, D refusals (4), E HR view | Yes | As drawn, with the words changed in S7 | Her yes on S7 pronouns |
| Right-aligned buttons | Yes (agreed 20 Dec) | AC-47 | Scoped, not class-wide |
| **Whole team row form (`trAskForm`) with line, box and inline refusal** | **No** | AC-20 to AC-22 | **Needs a prototype v2 screen: one screen (laptop and phone), same pattern as A, plus the inline refusal that this form lacks today.** I judge yes, because the refusal element is new and the form has no Cancel button inside it. If she prefers to skip, the build follows screen A and the reviewer checks parity (her call) |
| Several-days wording S1m | No | AC-19 | Her yes |
| S4 sentence in the several-people pages | No | AC-23, AC-24 | Her yes; it appears where those pages already show a per-row sentence |
| Desk list filter and Desk form fields | No | AC-29 | Her yes (OQ-3) |

## 13. Non-functional requirements

| Item | Number for this slice | Basis |
|---|---|---|
| Volume | DTC 498 active, Grace 104 active employees (20 Dec read, memory note; not re-run). People who would see the box: **about 78** (DTC 7, Grace 1 by the stored rule, plus 70 Grace disabled logins; the 8 and the 70 may overlap) | 01b, 07 OPS-23 (estimates) |
| Added reads in `raise_for_report` | At most 2 (Employee `user_id`, User `enabled`), only on the manager path. Writes: the same single insert, two more columns | Inferred from design; not measured |
| Added reads in `month()` | At most 2, only for a direct manager viewing a report | Inferred |
| Added reads in `team_days()` | At most 2 for the **whole page**, not per row | AC-21 |
| Added reads in `to_review()` | 1 for the page (manager names) | AC-28 |
| Response budget | Whitelisted call p95 ≤ 500 ms; manager view p95 ≤ 1.5 s; 3G phone ≤ 2.5 s (nfr-budget §2). **Not measured; test engineer to time at Typical volume (250 employees)** | nfr-budget |
| Page size | `team_days` default 50 (attendance_correction.py ~2770); `to_review` cap 50 (portal asks 100) | Read |
| JS weight | Under 1 KB gzipped added (OPS-8) | Measurable |
| Background work | **None.** No job, no queue, no new worker, no nginx change (OPS-13, OPS-19) | |
| Retention | Same as the request row (section 15) | |
| Sensitive data | Internal personal data. The manager's id and an unverified claim. No statutory ID, no health, no pay figure | 01c section 2 |
| Cache | None. The login answer is read fresh per request (OPS-11) | |
| Observability | One existing log line per refusal (`access.log_refusal`, access.py 71: user, endpoint, doctype, name, rule). No reason, no name. Count after release: refusals for "no tick", sends per day (OPS-21). **Note:** 01c says the sink of that logger may write nowhere; I did not check | OPS-21 |

## 14. Migration and backfill

- **Create:** two Custom Fields via `install_review_fields` on `after_migrate` and `after_install`. Runs safely twice (`create_custom_fields`).
- **Backfill: nothing.** Old requests keep both fields empty and show nothing new (PRIV-3). The old "Raised by ..." sentence is **not** read or parsed.
- **Default or recompute:** nothing.
- **Rehearsal (OPS-18):** run the migration on a copy per `REHEARSAL.md` (repo root) before any deploy. **Given ALV-720, the copy must come from a working dump or a live clone; say which.** Attendance Request row counts per tenant: **not checked**.
- **Rollback (OPS-20):** redeploy the previous image tag with migrations off; the two columns stay, unused, harmless. Whether the previous tag exists in the package: **not checked**. **Do not write "restore from backup" in the release plan** (ALV-720).
- **Existing tests:** see Bad news 2.

## 15. Audit and traceability of the record

| Question a year later | Answer from the record |
|---|---|
| Who raised it? | `alvoraa_raised_by_manager` (Employee id) and `owner` (login). They agree (AC-1) |
| Did they claim to have told the person? | `alvoraa_told_in_person`: "Told in person" or "Not needed". Never "no" |
| When? | `creation` |
| Was it changed? | It cannot be. An attempt leaves one `SEC-2` log line (AC-32). The DocType has `track_changes` = 1 (attendance_request.json 210), so an update would also write a Version row. Insert writes none; **the stored fields are the record** |
| What did the report's login look like? | Encoded in the value: "Told in person" means no login or a disabled one at send time; "Not needed" means a login |
| Who decided? | Existing `alvoraa_reviewed_by`, `alvoraa_reviewed_on`, `alvoraa_decided_as` |

No new audit table (the stored fields and `owner` are the record).

## 16. Compliance-impact sub-analysis

*I am not a lawyer. Nothing below is a legal ruling. Built on `01c`; not re-derived.*

### 1 · Data touched

| Field / object | Class | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| `alvoraa_raised_by_manager` | internal (identity of the manager; a fact on the report's record) | Show HR who vouched for the day; let HR filter | Employment record-keeping; basis not ruled by counsel (baseline open item) | **Yes**, one fact. Without it HR cannot filter or prove who acted, which is the brief's stated pain |
| `alvoraa_told_in_person` | internal; an **unverified claim** | Show whether the person was told when the portal cannot tell them | Same | **Yes**, one claim. Without it nobody can show Ravi was told |
| `needs_tick` (browser flag) | internal (account status of a direct report) | Show or hide the box | n/a, not stored | No |
| Written reason (`explanation`) | unchanged | ALV-418 | unchanged | No |

### 2 · Obligations engaged

| Obligation | Source | What this slice must do | Feature that does it |
|---|---|---|---|
| Accuracy of data used for a decision about a person | DPDP s.8(3), read by 01c on 20 Dec 2026 from a mirror, not the gazette | Show who supplied the correction; label the claim as unverified | The stored manager field; "a claim, not a check" words (S7b) |
| A notice or consent is a different thing from this tick | DPDP s.5(1) and s.6, as read by 01c | Never call the tick consent or a notice | AC-30 words test |
| Legitimate use for employment | DPDP s.7(i), baseline §2 | Record only what the purpose needs | Two fields, no more |
| Logs of access, kept one year | DPDP Rule 6(1)(c),(e), baseline | Refusals are logged | `SEC-2` and `SEC-17` lines; sink may write nowhere (not checked) |
| Duties start 13 May 2027 in most sources; the employer is the Data Fiduciary | baseline §2 | None now | n/a |

`compliance-feature-map.md`: every status there is "?"; **A6 (retention and purge engine) is not built**, so nothing here can discharge a retention duty.

### 3 · Visibility delta

**Who can see something after this slice that they could not see before:** HR in scope (and any reviewer who can already open the request) sees two new labelled facts on a request they could already read. The raising manager sees the same on their own requests. **Nobody else.**
**Negative cases (each has an AC):** a peer or another manager (no request visible), HR of another company or branch (AC-52), the report's own screens (columns dropped in `_shape`), guests, `/assets/`, logs, notices, exports, job arguments (AC-49, AC-50, AC-51).

### 4 · Decision automation

**None.** The system decides nothing. HR decides every request, as today. The tick is not weighed, scored or used to approve (brief: "no HR trust weighting"). Accountable human: the HR Manager who decides; the manager whose name is on it. How the person contests: a person with a login sees the request in their own list and the existing "tell HR" route; **a person with no login cannot contest in the system.** That is the gap the tick exists for, and HR can ask them. Nothing here removes the existing grievance route.

### 5 · Retention and deletion

Both fields live and die with the request row. Nothing deletes the request row itself today: only `erase_due_dayfix_files` deletes the attached **files**, six months after the person left, and only when site config switches it on (expense_evidence.py ~1030-1058, as read by 01c). The request's legal-hold flag (`alvoraa_legal_hold`, expense_evidence.py 195) covers both fields. On an erasure request the request row is decision-bearing (it is the attendance record) and stays; nothing here changes that.

### 6 · ⚠ Open compliance questions

| Question | Who must decide | What it blocks |
|---|---|---|
| ⚠ **Retention:** the two fields are kept as long as the request, end date open. **Surbhi accepted this on 21 Dec 2026 (Q3) as an interim position. Counsel has not ruled** on how long an Attendance Request is kept. | Counsel, via Surbhi (interim owner) | Nothing in this slice. Adds one more personal fact to an unresolved retention question |
| ⚠ **Wording** of the tick and the HR line ("a claim, not a check") was chosen without counsel, by her choice on 20 Dec | Surbhi, interim | Nothing; text is final unless she says so |
| Which DPDP basis covers attendance processing | Counsel | Nothing here (baseline open item) |

### 7 · AI features

None. No AI sets, suggests or checks anything. No prohibited capability is engaged (no AI rating, no voice or face inference, no passive monitoring, no individual surveillance dressed as transparency). The tick is a statement by a named manager, not a measurement of anybody.

## 17. Persona scenarios, and what is left over from the brief

| # | Scenario | AC or decision |
|---|---|---|
| C1 | Report moves or changes manager | AC-54 |
| C2 | Manager leaves before HR decides | AC-55 |
| C3 | Approved fix feeds held days and pay | AC-36 and the existing approval tests; the fields add no pay logic |
| C4 | Report gets a login after the request | By design: stored at send time (section 8). Residual wording: S7c says "has a login" about the time of sending. **Nice to know for Surbhi, not blocking** |
| C5 | Organisation switch off | AC-10(b) |
| U1 | Manager ticks every time | AC-15 (never pre-ticked), the "Required only for a no-login report" decision (her 20 Dec Q4); residual risk accepted 20 Dec |
| U2 | Slow typist, many reports | **Not adopted:** the written reason stays (her 20 Dec "keep ALV-418"); AC-10(c) |
| U3 | HR reads a list, needs the fields | AC-26, AC-29 (Desk filter); a manager filter *report* is **Later** (brief) |
| U4 | Hindi-first manager | **Not adopted: Later** (brief, her 20 Dec "yes to all recommendations") |
| P1 | Ravi feels spoken about | AC-26 (HR line says "told in person"); HR may ask |
| P2 | Kind manager files for all; harsh one for none | **Not adopted:** the brief recommended Out (a check on managers is a ranking risk); her 20 Dec "yes to all recommendations" |
| P3 | HR trusts the tick as proof | AC-26, AC-30 ("a claim, not a check"; no weighting) |
| P4 | Words describe Ravi by what he cannot do | AC-30 |
| X1 *(mine)* | Login disabled between page load and Send | Section 8, accepted limit, OQ-5 |
| X2 *(mine)* | Several-people send hits a no-login row | AC-23, AC-24 (her 21 Dec Q1) |
| X3 *(mine)* | A tenant reviewer (e.g. DTC Location Manager) reads the lines | Section 5, visibility = visibility of the request |
| X4 *(mine)* | HR files in Desk for someone | AC-27 |
| X5 *(mine)* | The report with a login edits the written reason through REST (01c W1) | **Not this slice.** Separate ticket; test engineer to try it once on a local site (OQ-7) |

## 18. Traceability

No tests exist yet (build has not started). "Covered" below means **an AC is written and a test must be written for it; the test is not yet written**. Tests that already exist and must keep passing are in the twelve files named under Bad news 2 and `NoQuietBypass` (test_attendance_correction.py).

| Source | ID or line | Story | AC | Status |
|---|---|---|---|---|
| Brief | Job to be done: manager asks HR, name and "told" recorded | US-1, US-3 | AC-1, AC-2, AC-12 | covered |
| Brief | Thin slice: stored manager field | US-1 | AC-1 | covered |
| Brief | Thin slice: "told" field and a never-pre-ticked required box | US-1, US-3 | AC-2, AC-12, AC-15 | covered |
| Brief | Thin slice: shown on the request for HR | US-6 | AC-26 | covered |
| Brief | Before ship: server check of reach on every call | US-8 | AC-37 to AC-42 | covered |
| Brief | Before ship: a test for each | all | each AC is a test | covered |
| Brief | Before ship: rate limit | none | none | **Not adopted: Surbhi 21 Dec, Q2** |
| Brief | Before ship: field on the retention list | section 16.5 | none (no retention engine exists, A6) | **Gap, named: no code or test can add it to a list that does not exist.** Interim acceptance Q3 |
| Brief | Before ship: wording decision | US-3 | AC-12, AC-30 | covered (her 20 Dec Q3) |
| Brief | Her 20 Dec: small version, no page | G1 | none | Not adopted (page): her decision |
| Brief | Her 20 Dec Q1 count on production | section 13 | none | done (78 estimate) |
| Brief | Her 20 Dec Q2 keep written reason | US-2 | AC-10(c) | covered |
| Brief | Her 20 Dec Q3 tick wording "I told {first name} in person." | US-3 | AC-12 | covered |
| Brief | Her 20 Dec Q4 tick only for no-login | US-2 | AC-6, AC-7 | covered |
| Brief | Flowchart branches | section 2 | AC-7, AC-10, AC-37 | covered |
| Brief | Open question 5 (scope check) | G / section 5 | AC-37, AC-42 | covered: stays `_reports_to(deep=False)` |
| Brief | Kill criteria 12: a manager reaches a non-report | US-8 | AC-37, AC-38 | covered |
| Brief | Success table measures | section 13 | none | **Not automated:** counts after release (OPS-21); timed walk-through is a manual check |
| `01a` | Scan items (page, banner, presets, Hindi, CXO count, bulk acting) | G1, G11 | none | Not adopted: brief decisions |
| `01b` | Screen A | US-3 | AC-12 | covered |
| `01b` | Screen B | US-3 | AC-13 | covered |
| `01b` | Screen C | US-3 | AC-14 | covered |
| `01b` | Screen D (4 refusals) | US-2, US-3, US-8 | AC-7, AC-10, AC-16, AC-37 | covered |
| `01b` | Screen E (HR) | US-6 | AC-26, AC-27 | covered (pronouns changed, her yes needed) |
| `01b` | AC-to-write 1 line on both forms | US-3 | AC-12, AC-14 | covered |
| `01b` | AC-to-write 2 box only for no-login, unticked, refusal text | US-3 | AC-12, AC-13, AC-15, AC-16 | covered |
| `01b` | AC-to-write 3 server refuses without tick | US-2 | AC-7 to AC-9 | covered |
| `01b` | AC-to-write 4 HR sees; old requests show nothing | US-6, US-9 | AC-26, AC-27, AC-43 | covered |
| `01b` | AC-to-write 5 existing refusals unchanged; right-align | US-8, US-10 | AC-10, AC-41, AC-47 | covered |
| `01b` | AC-to-write 6 phone 390 px | US-3 | AC-18 | covered (browser test; not measured on a device) |
| `01b` | Usability test | none | none | **Non-automated check, named in section 7** |
| `01b` | Her 20 Dec: design agreed; no-login = no `user_id` or disabled User | US-2 | AC-3, AC-8, AC-17 | covered |
| `01b` | "Told: no" removed | section 4 | AC-1 to AC-6 (values) | covered: no such value exists |
| Her 21 Dec | Q1 tick on `trAskForm` | US-4 | AC-20 to AC-22 | covered; **needs prototype v2** |
| Her 21 Dec | Q1 bulk sends refuse a no-login row | US-5 | AC-23 to AC-25 | covered |
| Her 21 Dec | Q1 rule in `raise_for_report`, all entry points | US-2 | AC-7, AC-23, AC-24 | covered |
| Her 21 Dec | Q2 no rate limit | G9 | AC-53 | covered |
| Her 21 Dec | Q3 retention, interim | section 16.5 | none | ⚠ COMPLIANCE, interim; counsel has not ruled |
| Security | SEC-1 reach | US-8 | AC-37 to AC-42 | covered |
| Security | SEC-2 manager field from the session | US-1 | AC-1, AC-4, AC-5 | covered |
| Security | SEC-3 server judges no-login and tick | US-2 | AC-6 to AC-9 | covered |
| Security | SEC-4 stamped at insert | US-7 | AC-31, AC-33 | covered |
| Security | SEC-5 no later edits | US-7 | AC-32, AC-34, AC-35, AC-36 | covered |
| Security | SEC-6 existing refusals stay | US-2, US-8 | AC-10, AC-41 | covered |
| Security | SEC-7 columns read behind `has_column` | US-9 | AC-44, AC-45 | covered |
| Security | SEC-8 no new door, no `ignore_permissions`, no limit | US-11 | AC-53 | covered |
| Security | A1-A4 | US-8 | AC-37 to AC-39 | covered |
| Security | A5, A8 | US-2, US-1 | AC-7, AC-6 | covered |
| Security | A6, A7 | US-7 | AC-31, AC-32, AC-33 | covered |
| Security | A9 mass filing | none | none | Bounded by the existing one-request-per-person-per-day rule; no new AC (existing tests) |
| Security | A10 false tick | none | none | **Residual risk, accepted by Surbhi 20 Dec** |
| Security | A11 raiser cannot approve | US-8 | AC-40 | covered |
| Security | Q1, Q2, Q3 | see above | | decided 21 Dec |
| Security | Q4 confirm wording for the HR line | US-6 | AC-26, AC-30 | covered under her "yes to all recommendations"; she did not list it separately. OQ-4 |
| Security | W1 report edits `explanation` by REST | none | none | **Gap, not this slice** (OQ-7) |
| Security | W2 `tell_employee` for disabled login | US-11 | AC-51 | covered; answered in section 9 |
| Privacy | PRIV-1 one boolean | US-3, US-11 | AC-17, AC-49 | covered |
| Privacy | PRIV-2 words | US-3, US-6 | AC-12, AC-15, AC-26, AC-30 | covered |
| Privacy | PRIV-3 no backfill | US-9 | AC-43 | covered |
| Privacy | PRIV-4 nothing leaves the record | US-11 | AC-50, AC-51 | covered |
| Privacy | PRIV-5 visibility = request | US-6, US-11 | AC-52 | covered |
| DevOps | OPS-1 no new container, DocType; one thin function | G1 | AC-53 | covered (small version) |
| DevOps | OPS-2 audit as a stored field | US-1 | AC-1, AC-2 | covered |
| DevOps | OPS-2 bell to the report | G10 | none | **Not adopted:** design screen B says the report sees it in their own list; Surbhi agreed the design 20 Dec. **I flag it so she can confirm** (OQ-8) |
| DevOps | OPS-3 claim, not consent | US-3, US-6 | AC-30 | covered |
| DevOps | OPS-4 reach, "reuse `employee_in_scope`" | US-8 | AC-42 | **Superseded by SEC-1** (reuse would refuse every plain manager) |
| DevOps | OPS-5, OPS-15, OPS-16 rate limit and its message | G9 | AC-53 | **Not adopted: Surbhi 21 Dec Q2** (OPS-16's message therefore moot) |
| DevOps | OPS-6, OPS-8 page weight | US-3 | section 7 non-automated | named check |
| DevOps | OPS-7, OPS-13, OPS-20 retention list, no new store, rollback | US-9 | AC-46 | rollback named untested; retention list: gap above |
| DevOps | OPS-9 no media | US-3 | section 7 non-automated | named check |
| DevOps | OPS-10 caching and script version | US-3 | section 7 non-automated | named check; **could not confirm the `?v=` mechanism** |
| DevOps | OPS-11 login answer fresh, uncached | US-11 | AC-49 | covered |
| DevOps | OPS-12 nothing public, no personal text in logs | US-11 | AC-50 | covered |
| DevOps | OPS-14 right-align | US-10 | AC-47, AC-48 | covered |
| DevOps | OPS-17 server enforces tick on both paths | US-2 | AC-7, AC-14 | covered ("both paths" now five doors) |
| DevOps | OPS-18 old requests unchanged, rehearsal | US-9 | AC-43 | covered; rehearsal is a release step |
| DevOps | OPS-19 no nginx change | none | section 7 non-automated | named: diff must not touch `deploy/nginx.conf` |
| DevOps | OPS-21 monitoring, no new alert | none | section 13 | release step |
| DevOps | OPS-22 no secrets | none | none | nothing to build |
| DevOps | OPS-23 volume | section 13 | none | informational |
| Scenario | C1, C2, C4, C5, U1-U4, P1-P4, X1-X5 | see section 17 | see section 17 | covered or Not adopted with her decision |

**Gaps listed plainly:** (1) retention list entry: no list exists; (2) W1; (3) usability test and device measurement are manual; (4) AC-9 may be impossible to set up (Frappe link check); (5) all tests are unwritten.

## 19. Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| OQ-1 | Draw prototype v2: one screen for the Whole team row form (tick, line, inline refusal), laptop and phone. **Recommend yes** | Surbhi (yes/no); UX designer draws | US-4 only. Server and the other two forms proceed |
| OQ-2 | Confirm new words: S1m (several days), S4 (several-people refusal), S7a-c without pronouns, S5/S6 on the row form | Surbhi | Copy only |
| OQ-3 | Set `in_standard_filter` on the manager field so HR can filter in Desk (brief said "report: Later"; this is a field flag, no code). **Recommend yes** | Surbhi | AC-29 second half |
| OQ-4 | Q4 of 01c (wording of HR line without counsel) was not listed in her 21 Dec reply. I treated "yes to all recommendations" as a yes. Confirm | Surbhi | Nothing |
| OQ-5 | Accept that a login disabled between page load and Send gives the refusal with the box hidden (reload fixes it), or have the form show the box on that refusal | Surbhi (recommend accept) | Nothing |
| OQ-6 | Engineer lists which of the twelve test files build a no-login report and gives them a login or tick | Engineer | Green suite |
| OQ-7 | W1: test once whether a report with a login can edit a waiting request's written reason through REST; ticket separately | Test engineer | Not this slice |
| OQ-8 | Confirm no new bell to a report with a login (design B says they see it in their own list) | Surbhi | Nothing |
| OQ-9 | ⚠ COMPLIANCE retention: counsel has not ruled; interim acceptance stands | Counsel via Surbhi | Nothing in this slice |

**None of these blocks the first day of work.**

## 20. Assumptions

- `[ASSUMPTION]` Fieldnames `alvoraa_raised_by_manager`, `alvoraa_told_in_person`, key names `needs_tick`, `asker_name`, `acting`, and the parameter `told_in_person` are my proposals (01c proposed the first two). **No existing code uses them (grep).**
- `[ASSUMPTION]` `send_held` can mark itself as a several-people call the way `send_bulk` does with `bulk_row()` (`alvoraa_bulk_row`, attendance_correction.py 1837). I read that `alvoraa_bulk_row` is tested only at attendance_correction.py 2981 (`if not held and (...)`), so reusing it in `send_held` should switch nothing else on, because a held row skips that block. **Engineer to confirm.** The server picks sentence S4 when the flag is on, else S3.
- `[ASSUMPTION]` `frappe.throw` with the default exception is right for S3 and S4 (HTTP 417, caught per row by the two sends: held_team.py 241-262). The direct-report sentence uses `PermissionError`; the tick is a form problem, not a permission one.
- `[ASSUMPTION]` Frappe drops call arguments a function does not declare (AC-5). The test proves the outcome only.
- `[ASSUMPTION]` Counts (7 / 1 / 70) are as 01b and memory state; I did not re-run them.

## 21. Subtract pass

**Removed from my own first pass:** a separate `has_login` helper module (reuse `grooming._subject_user` or three lines); a new audit table; a Check field (replaced by Select, the smaller of the two honest options is the Select because of the Desk reading); a story for HR filter report (replaced by a field flag); a story for a rate-limit message; a state for "told: no"; a story for Hindi; an AC for A9 (the existing rule already bounds it). **Added back nothing.** Kept: 11 stories because each maps to a numbered requirement or a "must not".

## 22. Definition of Ready check (against `definition-of-ready-done.md`)

**The brief**

- [x] One named user, one complete outcome (Meena raises for Ravi, HR reads who vouched)
- [x] Job to be done in her words (brief §1)
- [x] Competitive analysis labelled, with what we will not copy (brief §3)
- [x] Kano stated as proxy, with demand evidence (brief §4)
- [x] Persona enhancements decided (brief §5)
- [x] WOW named (brief §6)
- [~] Workflow flowchart in the brief: present; the brief's version has no leaver, timeout or cancelled branches. **Section 2 here adds the unhappy paths and the leaver/withdrawn rows.** Not edited in the brief
- [x] Out of scope written (brief thin slice "Not doing")
- [x] Brief approved (20 Dec decisions)

**The design**

- [x] Clickable prototype exists, reviewed, agreed 20 Dec
- [ ] Feedback logged in `ux-learnings.md`: **not checked**
- [ ] **Every state designed: no.** The Whole team row form with inline refusal is not drawn (OQ-1). Failing box 1

**The requirements**

- [x] `01c` written with numbered SEC and PRIV
- [x] `07` §1-3 written with numbered OPS
- [x] Gap analysis, verified in source (section 1)
- [x] Epic, stories, sized, INVEST-checked, must-not stories (section 6)
- [x] Every story has at least one Given/When/Then with an observable oracle
- [~] Traceability complete: every line maps to an AC or to "not adopted" with her decision. **Named gaps:** retention list (no list exists), W1, manual checks. Failing box 2 (only in the sense that gaps are named, not closed)
- [x] Permission matrix with negative cases (section 5)
- [x] State diagram with actor and guard per transition and an AC each (section 3)
- [x] Edge cases (section 8)
- [x] NFR numbers specific (section 13); **measurements not taken**
- [x] Migration stated (section 14)
- [x] Compliance-impact sub-analysis (section 16)
- [x] Every ⚠ COMPLIANCE question names a human and what it blocks (16.6, OQ-9)
- [x] No prohibited capability
- [x] N/A: no existing Frappe app is installed
- [x] Open questions have owners; none blocks day one

**Verdict:** two boxes fail (state design for `trAskForm`; named traceability gaps). That is within the "more than two goes back" rule. **Ready to start the server side and the two drawn forms now. US-4 (Whole team row form) waits for the prototype v2 screen or her word to build to the pattern of screen A.**

---

## What Surbhi decided, 21 Dec 2026

Her words: "yes to all recommendations for 191".

- **OQ-1:** draw a prototype v2 screen for the Whole team row form (`trAskForm`) before US-4 is built.
- **OQ-2:** the new wordings are accepted as the spec recommends: the several-days line, the several-people refusal sentence, the HR lines with neutral words (no her or she), and the row-form toasts. They will be shown in prototype v2.
- **OQ-3:** set `in_standard_filter` on the manager field.
- **OQ-4:** the HR line is worded as recommended, without counsel.
- **OQ-5:** accepted. If a login is disabled between page load and Send, the server refuses and a reload fixes it.
- **OQ-8:** no new bell to a report who has a login.
- **W2:** `tell_employee` stays unchanged.
- **OQ-9 (⚠ COMPLIANCE):** retention stays her interim acceptance. Counsel has not ruled.

This approves the spec. Build still follows /slice-build, with its strategy gate.
