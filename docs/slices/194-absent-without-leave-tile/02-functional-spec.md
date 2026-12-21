---
slice: 194-absent-without-leave-tile
ticket: ALV-750
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-21
status: ready (with the open questions in section 18; each has a default the build can start on)
inputs: [01-product-brief.md, 01a-ux-opportunities.md, 01b-ux-design.md + prototype-v1/index.html, 01c-security-privacy-requirements.md, 07-devops-inputs.md §1-§3]
risk tier: 1 (names people; scoped by reporting line and company; reads attendance)
read at: worktree /Users/mac/hr-app/.claude/worktrees/194-absent-without-leave-tile, branch slice/194-absent-without-leave-tile, HEAD 12ae1531
---

# 02 · Functional spec: "Absent without leave" on Home

**Bad news first.**

1. **No real count exists.** I could not and did not run any query on any site. Nobody knows how many people would be named at DTC, Grace or PPJ. If the answer is "nobody", every control reads zero and proves nothing (01c section 8). Step 0 (AC-60) must run on a copy before this reaches `main`.
2. **The tile can accuse the wrong person if one rule is weak.** DTC had 429 worked days stored as Absent (ALV-573). Every counting rule in section 8 exists to stop a false name. Each needs a test that fails when the rule is taken out.
3. **The "no row for yesterday" gap (Q-B2) can make a name flicker in the morning.** A day with no submitted Attendance row cannot be counted, so it ends a run. If auto-attendance writes yesterday's rows late, a person can be missing from list A until it does. The list errs towards naming nobody. When auto-attendance writes the rows: **not checked**.
4. **I did not open the prototype in a browser.** I read its section headings and 01b's text of it. I did not run the portal, so every "live" claim about Home's layout is not checked.
5. **ERPNext's Employee DocType file is not in this worktree** (it lives in the bench container, which I was told not to touch). `date_of_joining`, `reports_to`, `branch`, `status` are read as used in `home_api.py:110-121`. `relieving_date` is used in `hrms/hrms/alvoraa_org_structure/people_fields.py` but its definition is **not opened**: engineer to confirm.

Labels: **proven** = I read the file and line this session. **inferred** = worked out from what I read. **not checked** = I did not look. `[ASSUMPTION]` = my working guess.

---

## 0. Cross-module reach

| App | Touched? | How |
|---|---|---|
| `alvoraa_portal` | **Yes, the only app with code changes** | One new whitelisted function and the tile code in `next-home.js`; one new key in `get_home` (`home_api.py:64-72`); Home template and CSS for the phone hero |
| `hrms` | Read only | Attendance, Leave Application, Attendance Request, Employee Checkin, Holiday List Assignment, `permitted_employee_filters()` (`hrms/hrms/alvoraa_hr_core/access.py:297-331`) |
| `erpnext` | Read only | Employee fields |
| `frappe` | Read only | User Permission through `permitted_companies()` |
| `alvoraa_goals`, `alvox_compensation` | **No** | Not read, not written |

HRMS domains: **attendance** (read), **leaves** (read; the leave test), **org structure** (reporting line, branch, holiday list). **Payroll: not touched, and the tile must never feed it** (AC-29). Appraisals, goals, compensation, learning: not touched.

Personas: line manager (direct reports), HR Manager / HR User (permitted companies; store HR by branch), CXO (**gets no tile, SEC-3**), employee (own line only), absent employee (same person).

---

## 1. The ask, and whether it is the real need

- **Her words (21 Dec 2026):** a tile on the HR and manager Home that lists employees absent 7 or more days with no leave application; two lists shown separately (in a row, and this month); and a Home where critical information is not buried under the scroll.
- **Symptom or cause?** The brief traces it (pain story: a manager learns at month end, HR when payroll asks). It does not trace it to data. That is a stakeholder statement, not measured. The check is Step 0 (AC-60).
- **What decision does it drive, and could the system act instead?** The manager or HR asks "what happened?" and fixes a wrong day or chases a leave. The system must **not** act: no pay change, no leave created, no email (AC-29, AC-61). A named person decides.
- **Automating a good process?** The process (the fix-the-day and leave routes) already exists. The tile only points at it. It does not automate chaos.

---

## 2. Gap analysis (what Frappe HR and the repo already give)

Rung chosen: **4, new code** (one whitelisted function and one tile), reading existing records. Rungs 1 to 3 rejected below. Rungs 5 and 6 (new DocType, new app) not needed: nothing is stored.

| Requirement | What exists today (read) | Verdict | Cost |
|---|---|---|---|
| List people with Absent days | `attendance_analytics.py:316-376` counts Absent per person for a range: no run length, no leave test (proven). `held_team.bulk_days` (`held_team.py:345-403`) lists a manager's direct reports' Absent days for fixing: no run, no leave test (proven). No Frappe HR report found by grep of `hrms/hrms` (inferred; not every report opened) | **Extend**: new function reading the same records. Configure rejected: no setting yields "7 in a row with no leave" | M |
| "Without a leave application" | `Leave Application.status` options `Open, Approved, Rejected, Cancelled` (`hrms/hrms/hr/doctype/leave_application/leave_application.json`, read by script). Attendance has a `leave_application` link, but only for On Leave rows | **Extend**: read Leave Application by employee and date range (`docstatus < 2`, status Open or Approved, as `leave_rules.lwp_rows_in_month` does, `leave_rules.py:~125-140`) | S |
| Weekly off and holiday, per person | Holiday List Assignment is the only source in Frappe HR (`hrms/hrms/utils/holiday_list.py:96-137`); a many-employees-at-once reader exists: `get_assigned_holiday_lists_to_employee_and_company` (`holiday_list.py:~141-197`). `Holiday.weekly_off` flag read at `time_api.py:~185-190` | **Reuse** the bulk reader. Never one lookup per person (statement count must stay flat) | S |
| Doubtful branch day | The rule exists: 95% absent and under 5% checked in (`data_review.py:34-35`), SQL in `_doubtful_days` (`data_review.py:419-497`, proven) | **Reuse the rule.** Engineer decides call versus a shared helper; no second definition of the percentages | S |
| Who may see whom | `permitted_employee_filters()` (HR); `reports_to` direct reports (`home_api.py:347-354`); **not** `_scope_filters`, whose third branch returns peers (`home_api.py:398-404`) | **Reuse the first two only** | S |
| The employee's own line | Home already builds a closed payload (`HOME_KEYS`, `home_api.py:64-72`) | **Extend**: one new key, same function as the tile, for the caller only | S |
| Tile on Home, sheet, states | `hm-card`, `hm-row`, `hm-chip`, `hm-sheet` styles exist (01b section 12) | **Extend** `next-home.js`; no new component | M |
| Shorter phone hero | Home template `home.html` and `panels.css` (01b section 2) | **Extend**: reorder and hide only | S |
| Email, push, bell entry | Frappe `Notification` could send one. DTC logins cannot receive email (memory, not re-read) | **Drop** (brief section 6; her decision on the brief) | — |
| Stored list, nightly job, cache, index | OPS-1: stale at every reprocess or fix (`hooks.py:237-266`, four Attendance events) | **Drop**. An index only if AC-56 fails | — |
| Report or download | None asked | **Drop** (brief section 10) | — |
| A setting for "7" | She gave 7 | **Drop** | — |
| Needs-attention strip, Policies move up | Strip: she chose After 1 (01b "Her decision"). Policies: already shown inside "Pending for you" (`inbox_api.py:83`, `portal.js:9250`, not seen on screen) | **Dropped by her decision** (Q8, UX-3). Engineer confirms the policy row on screen (AC-48) | — |

**Single source of truth:** Attendance rows are the only record of "absent". The tile and the employee's line call one shared function, so they cannot disagree (PRIV-2).

---

## 3. Process flow

```mermaid
flowchart TD
  A[Home opens] --> B[get_home answers: flag show_tile yes/no, plus the caller's own line]
  B --> C{Flag yes? manager with reports, or HR that is not a System Manager}
  C -- No: plain employee, CXO, leaver --> D[No tile call. Employee sees own line only if on a list]
  C -- Yes --> E[Page shows 'Checking who is absent...' and makes ONE call]
  E --> F{Answer in 10 s, complete, has checked_up_to and two lists?}
  F -- No: error, timeout, partial --> G[Error card: 'Could not check ... not an all-clear' + Try again. Never 'No one']
  F -- Yes --> H{Anyone on A or B?}
  H -- No, manager --> I[Nothing drawn. Home as today]
  H -- No, HR --> J[Card: 'No one ... Checked up to date']
  H -- Yes --> K[Card: List A, List B, first 3 each, See all N]
  K --> L{Tap}
  L -- Name, manager --> M[Existing fix-the-day screen]
  L -- Name, HR --> N[Existing month screen for that person]
  L -- See all --> O[Sheet: 25 per page, Show 25 more]
  L -- How counted --> P[Sheet with the rules]
  M --> Q{Outcome}
  N --> Q
  Q -- Day was wrong, fixed --> R[Next load: day no longer counts. Name leaves]
  Q -- Person files leave, Open or Approved --> R
  Q -- Person came back --> S[Leaves list A at once. List B keeps them till month end]
  Q -- Nothing done --> T[Name stays. No email, no rank, no pay change]
  Q -- Person relieved, Left --> U[Not Active: never listed]
  Q -- Rule-set company, employee cannot file --> V[Employee line says 'Ask HR'. Only HR can clear it]
  Q -- Leave application cancelled or rejected --> W[Days count as absent again]
```

Unhappy paths covered: error, timeout, one list failing, leaver, cancelled leave, the employee who cannot file, and a day fixed by someone else while the tile is open (the tile does not refresh by itself; the next load or Try again does, AC-28).

---

## 4. Epic and user stories

**Epic E-194:** *A manager or HR Manager sees, on first view of Home, who has been marked absent 7 or more working days with no leave application on record, and the person sees the same fact about themselves.* Size: 44 points over 13 stories. The two stories that carry the rules are 5 points each (the rules were split to stay out of an 8).

Persona names: **Ritu** = line manager (18 reports), **Neha** = HR Manager (one company), **Anil** = absent employee. All people made up.

| # | Story | Pts | Prototype screen | Carries | ACs |
|---|---|---|---|---|---|
| US-1 | *As Ritu (line manager)* I want a card above "Pending for you" naming my direct reports who have 7+ absent working days with no leave application, so that I ask what happened before payroll closes | 5 | Home, manager, After 1 | SEC-2, SEC-10, PRIV-1, OPS-8 | AC-1, 30, 31, 33, 34, 35, 36, 38 |
| US-2 | *As Neha (HR Manager)* I want the same card for my permitted companies, with "No one. Checked up to {date}" when clear, so that I know the check ran | 3 | Home, HR, empty HR | SEC-2, R8, Q5 | AC-5, 6, 32, 38 |
| US-3 | *As Ritu or Neha* I want list A to hold only people whose run of absent working days is still going, with weekly offs, holidays and Held days neither counting nor breaking it, so that the list is not wrong about who is gone now | 5 | Cards, list A | PRIV-4, OPS-6 | AC-11, 12, 13, 14, 15, 21, 23, 25, 27 |
| US-4 | *As Ritu or Neha* I want a day left out whenever it is in doubt (leave applied, open fix, punch, doubtful branch day, before joining, after leaving, today, agency staff), and list B to hold the rest with 7+ this month, so that nobody is named wrongly | 5 | Cards, list B; How counted | PRIV-4, PRIV-5, her Q1, Q9 | AC-16 to 20, 22, 24, 26, 28, 29 |
| US-5 | *As Neha* I want "See all N" to open a sheet with 25 per page, so that I can read a long list without a 400-row Home | 3 | See all sheet | SEC-5 | AC-9, 37 |
| US-6 | *As a new manager* I want a "How counted" sheet, so that I can answer "why is this name here?" | 2 | How counted sheet | PRIV-7 | AC-40 |
| US-7 | *As Anil (absent employee)* I want one calm line on my own Home when I am on a list, with "Apply leave" or "Ask HR", so that I hear it from the system first and can answer it | 5 | Employee line (three wordings) | PRIV-2, PRIV-3, her Q2, R9 | AC-42, 43, 44, 45 |
| US-8 | *As Ritu on a 360 px phone* I want a shorter check-in panel, so that the card and Pending are not pushed off the first screen | 3 | Short hero; Today expand | her design decision After 1 | AC-46, 47, 48 |
| US-9 | **Must not:** *As a plain employee, a peer, a CXO, a Guest or a leaver* I must not be able to read any name on this list, **so that** colleagues' absence stays private | 3 | none (server) | SEC-1, 2, 3, 4, 6, A1 to A7 | AC-2, 3, 4, 7, 8 |
| US-10 | **Must not:** *As anyone with a phone or a browser* names must not stay in the browser, a URL, a log, a header or markup after use, **so that** a shared phone or a log file leaks nothing | 3 | none | SEC-7, 8, 9, N1-N9, OPS-13, OPS-14 | AC-10, 49, 50, 51, 52, 53, 54, 61 |
| US-11 | *As the on-call engineer* I want Home to run the same number of statements for 20 and for 1,000 people, the call to stay within 500 ms at 600 people, and Home to load in 2.5 s on slow 4G, so that the tile does not slow everyone | 3 | none | OPS-3, 4, 5, 16, R3, R4, R17-R19 | AC-55 to 59 |
| US-12 | *As a Hindi-first frontline employee or manager* I want every line in Hindi, so that I can read it | 2 | Hindi frames | R-wording | AC-39, 41 |
| US-13 | *As Surbhi (decider)* I want a recorded check of real names on a copy, so that a false-accusation rate is known before `main` | 2 | none | PRIV-6, kill criterion 2 | AC-60 |

INVEST check: each story can be built alone after US-3/US-4 (the function). US-1 and US-2 depend on the function; this is a build order, not a hidden coupling. No story is 8.

### YouTrack import table (do not create issues; user's call)

| Summary | Description | Persona | Pts | ACs | Requirements |
|---|---|---|---|---|---|
| Absent-without-leave card for managers | Card above Pending for you, direct reports, two lists, states | Line manager | 5 | AC-1, 30, 31, 33-36, 38 | SEC-2, SEC-10, PRIV-1 |
| Absent-without-leave card for HR | Company scope, branch narrowing, empty card | HR Manager | 3 | AC-5, 6, 32, 38 | SEC-2, R8 |
| List A rules: a run still going | Day classes, run walk, window | Manager, HR | 5 | AC-11-15, 21, 23, 25, 27 | PRIV-4 |
| Leave-out rules and list B | Leave, requests, doubtful days, joiners, agency | Manager, HR | 5 | AC-16-20, 22, 24, 26, 28, 29 | PRIV-4, PRIV-5 |
| See all sheet and paging | 25 per page | HR, manager | 3 | AC-9, 37 | SEC-5 |
| How counted sheet | The rules in plain words | Manager, HR | 2 | AC-40 | PRIV-7 |
| Employee's own line | Same function, inside get_home | Employee | 5 | AC-42-45 | PRIV-2, PRIV-3, R9 |
| Shorter phone hero | 370 to 128 px | Manager, frontline | 3 | AC-46-48 | Design |
| Server refuses non-managers and CXO | SEC-1 to 6 | All | 3 | AC-2, 3, 4, 7, 8 | SEC-1-6 |
| Nothing kept in browser, URL, log | no-store, POST, esc, pagehide | All | 3 | AC-10, 49-54, 61 | SEC-7-9, OPS-13, 14 |
| Flat statement count, timings | 20 vs 1,000; 500 ms; slow 4G | Engineer | 3 | AC-55-59 | OPS-3, 4, 5, 16 |
| Hindi strings | Translatable, native check | Hindi users | 2 | AC-39, 41 | — |
| Step 0 real-data check | Counts and 30 names | Surbhi | 2 | AC-60 | PRIV-6 |

---

## 5. Data model

**No new DocType, no stored table.** ~~No new field, no new setting, no migrate~~ **[Changed by Amendment 1: one Check field on Company, off by default, and one migrate. She said yes on 21 Dec 2026.]**

Everything below is **read only**. "Why can't an existing field carry this?" does not arise: nothing is added.

| DocType | Fields read | Source |
|---|---|---|
| Attendance | `employee`, `attendance_date`, `status` (`Present, Absent, On Leave, Half Day, Work From Home`; **plus `Held`**, a status the repo adds: `held_day.py:20`), `docstatus`, `company`, `alvoraa_branch` | `attendance.json` (read by script); `alvoraa_branch` used at `data_review.py:430`, `branch_scope.py:19-24` |
| Leave Application | `employee`, `from_date`, `to_date`, `status` (`Open, Approved, Rejected, Cancelled`), `docstatus`, `half_day` | `leave_application.json` |
| Attendance Request | `employee`, `from_date`, `to_date`, `docstatus`, `alvoraa_review_status` (open = docstatus 0 and status not in `DONE_STATES = ("Declined","Withdrawn")`) | `held_team.py:362-366`, `attendance_correction.py:1481` |
| Employee Checkin | `employee`, `time`, `shift_start`, `alvoraa_fix_aside_request` (HR set it aside; **see Q-S2: still counted as a punch**) | `employee_checkin.json` (fields read by script); `payroll_rules_apply.py:643-665` |
| Employee | `name`, `employee_name`, `company`, `branch`, `status`, `reports_to`, `date_of_joining`, `user_id`, `employment_agency` (only if the field exists), `relieving_date` (**not opened, see bad news 5**) | `home_api.py:110-121`, `org_label.py:29,44` |
| Holiday List Assignment, Holiday | assignment per employee, then the company; `holiday_date`, `weekly_off` | `holiday_list.py:96-137`, `time_api.py:~185-190` |

### The answer the tile's function returns (the allow-list, PRIV-1)

| Level | Keys | Notes |
|---|---|---|
| Answer | `checked_up_to` (date, yesterday on the site's calendar), `a`, `b` | Nothing else |
| Each of `a`, `b` | `total` (whole list, inside the caller's scope), `rows`, `error` (true only when that list failed, R2) | Home call: first 3 rows of each. Sheet call: up to 25 rows from `start` |
| Each row | `employee`, `employee_name`, `days`; list A also `first`, `last` (run dates); HR also `branch`; HR with more than one permitted company also `company` | Never a reason, leave type, leave status, punch time, shift, designation, department, photo, phone, email or manager (N9) |

**Arguments (SEC-4):** `list` (optional; absent = both lists, first 3 each; `"a"` or `"b"` = that list, 25 rows) and `start` (integer). Nothing else is read. `[ASSUMPTION]` "absent = both lists" is my reading of SEC-4; security engineer to confirm, since 01c names only `list` ("a" or "b") and `start`.

### New key in `get_home` (R6, R9, her decision "R9: inside the normal Home load")

One new key added to `HOME_KEYS` (`home_api.py:64-72`). Name for the engineer to choose; shape is fixed:

| Part | Value |
|---|---|
| `tile` | `true` if the caller may call the tile (manager with at least one Active direct report, or HR by `permitted_companies()` and not System Manager/Administrator); else `false`. A hint only; the server re-checks (SEC-1) |
| `mine` | `null`, or the caller's own line: `kind` (`"a"` or `"b"`), `days`, `first`, `last` (A only), `can_apply` (true or false). Computed for the caller's own Employee only |

Neither carries any other person's name or id (OPS-15, AC-44). Built through `_card` with **no default** so a failure returns `{"error": True}`; the page then draws no line and no tile flag (a manager's failure shows in the tile's own call, AC-33).

---

## 6. Permission and visibility matrix

> **Amended (Amendment 1): every row below also needs the caller's people to be in a company whose setting is ON. Off means refused or empty (A.2).**

All access is **read only**. No role gets create, write, submit, cancel or delete on any DocType through this slice. The matrix is about who the function answers, and with whom.

| Caller | May call the tile | Rows returned | Own line | Home flag `tile` |
|---|---|---|---|---|
| Line manager with 1+ Active direct reports | Yes | **Active direct reports only**, one level (`reports_to` = caller) | If on a list | true |
| HR Manager / HR User (not System Manager), Company User Permission | Yes | Active employees of **permitted companies** (`permitted_companies()`, `access.py:238-259`), never the caller's own row | If on a list | true |
| Store HR (Branch User Permission) | Yes | As HR, narrowed to those branches; an employee with no branch is outside (`access.py:297-331`) | If on a list | true |
| HR with no Company permission | Yes | Their own Employee record's company (`access.py:253-258`) | If on a list | true |
| **CXO** (System Manager) or Administrator | **No: refused** | none | If on a list | **false** |
| **HR who also holds System Manager** | **No: refused** (Q-S1: same rule, code cannot tell them apart) | none | If on a list | false |
| Plain employee (no reports) | **No: refused** | none | If on a list | false |
| Peer of a listed person | **No: refused** | none; never told | If they themselves are on a list | false |
| Listed employee | refused (unless they are a manager or HR) | none | Their own line only | per role |
| Manager who is also HR | Yes, **HR scope wins** (as `_scope_filters`, `home_api.py:392-397`); reports outside HR scope are not added (Q-B6) | HR scope | If on a list | true |
| Leaver (Employee status not Active) with a live login, former manager or HR | **No: refused** | none | none | false |
| HR login with no Active Employee record | No: refused | none | none | false (`home_api.py:783-786`) |
| Guest, Vendor User | **No: refused** (`frappe.PermissionError`) | none | none | — |

**Who must NOT see a name, in one list:** any colleague of the person; a manager of another team; a manager's manager (one level only); HR of another company; store HR of another branch or of head-office staff; a CXO; a Guest. **The employee's own line is the only place a person sees anything about themselves.**

Refusal is a `frappe.PermissionError` raised by the server, not an empty answer (SEC-1).

---

## 7. States

### 7.1 Screen states (design 01b section 5)

| State | Manager | HR | Employee |
|---|---|---|---|
| Loading | Slim row "Checking who is absent…", 56 px, no spinner art | same | none (no call) |
| Names | Card, list A and list B, 3 rows each, "See all N" only when N > 3 | same, rows show the store; company when HR covers more than one | — |
| Nobody | **Nothing drawn** | Card: "No one has been absent 7 or more working days without a leave application. Checked up to {date}." | Nothing |
| Could not check | Error card with **Try again** | same | Line not drawn |
| One list failed | That list's heading says "Could not check"; the other draws | same | — |
| Early in the month | List B: "No one yet in {month}. This list starts again on 1 {month}, so it is short early in the month." List A can hold a run from last month | same | — |
| No permission | No call is made; if made by hand the server refuses | — | — |

### 7.2 A person's status on the lists (computed on every call; not stored)

A person's status is not saved anywhere. It is worked out from the records each time. No user "moves" a person; other people's actions on records move them.

```mermaid
stateDiagram-v2
  [*] --> NotListed
  NotListed --> ListB: 7th counted Absent day this month, run broken or not still going
  NotListed --> ListA: 7th counted Absent day in a run that is still going
  ListB --> ListA: absent again with a run of 7 still going
  ListA --> ListB: came back (a non-skipped day is not Absent) and 7+ counted Absent days remain this month
  ListA --> NotListed: came back and fewer than 7 this month, or leave applied, or days fixed
  ListB --> NotListed: leave applied, day fixed, or a new month starts
  ListA --> NotListed: relieved, Left or agency staff
  ListB --> NotListed: relieved, Left or agency staff
  NotListed --> NotListed: Held, half day, leave, any punch, weekly off, holiday
```

| Transition | Who causes it | Server-side guard (checked at every call) | AC |
|---|---|---|---|
| NotListed to A | The system, as days pass with no punch | 7 counted Absent days, most recent non-skipped day is Absent (AC-11, 23) | AC-11, 23 |
| NotListed to B | Same | 7 counted Absent days in the calendar month; not already in A | AC-22 |
| A or B to NotListed (leave) | Employee files; approver decides | Open or Approved covering the day | AC-16 |
| A or B to NotListed (day fixed) | Manager or HR through existing fix screens | Attendance row changed to a present-type status or deleted; request open | AC-17, 28 |
| A to B or NotListed (came back) | Employee checks in | A non-skipped day that is not Absent ends the run | AC-21 |
| B to NotListed (new month) | Calendar | B counts this month only | AC-22 |
| Any to NotListed (leaver, agency) | HR | `status != Active`, or `employment_agency` set | AC-7, 24 |
| Reversible? | Everything is reversible. A cancelled or rejected leave puts the days back (AC-16). **There are no terminal states** | | |

**Refused in each state:** a listed person cannot dismiss the line; nobody can "clear" or "acknowledge" a name from the tile (no write exists). A plain employee in any state is refused the tile.

---

## 8. The counting rules (exact)

**Terms.** *Site date* = `frappe.utils.today()` (as `home_api.py:55,~805` uses). *up_to* = site date minus 1 day (today never counts). *Window* = first day of the previous calendar month through *up_to*. `[ASSUMPTION]` window matches `GAP_MONTHS = 2` (`home_api.py:89`), so a run longer than the window shows only its days inside the window (Q-B3).

**Who is considered at all (a person is dropped before any day is read):**

| ID | Rule | Basis |
|---|---|---|
| CR-1 | Employee `status = Active` | `home_api.py:110-121`; SEC-6 |
| CR-2 | In the caller's scope (section 6) | SEC-2 |
| CR-3 | `employment_agency` not set. If the field does not exist on the site, nobody is agency and the call still answers | PRIV-5; `org_label.py:44` |
| CR-4 | Not the caller's own row (HR tile only; their manager sees it) | brief section 11 |

**What each day is. For each considered person and each calendar day *d* from window start to *up_to*, the first matching row wins:**

| Order | Day class | Test | Effect |
|---|---|---|---|
| 1 | **SKIP** (neither counts nor breaks) | *d* is a weekly off or holiday on the person's **own** holiday list (Holiday List Assignment, then the company's; `holiday_list.py:96-137`) | skipped |
| 2 | SKIP | *d* is before `date_of_joining` or after `relieving_date` | skipped |
| 3 | SKIP | *d* is a **doubtful branch day**: at least 95% of the branch's expected people are Absent and fewer than 5% checked in (`data_review.py:34-35`, `_doubtful_days`); employees with no branch are not checked (`data_review.py:424-425`) | skipped |
| 4 | SKIP | Attendance status `Held` (submitted) | skipped. It stays on its own existing list |
| 5 | **BREAK** (not counted, ends a run) | Any Employee Checkin whose day is *d*, where the day is `shift_start` date if set, else `time` date (`payroll_rules_apply.py:643-651`), **including a punch HR set aside** (Q-S2 default) | breaks |
| 6 | BREAK | A Leave Application of the person, `docstatus < 2`, status `Open` or `Approved`, with `from_date <= d <= to_date` (her Q1) | breaks |
| 7 | BREAK | An Attendance Request of the person, `docstatus = 0`, `alvoraa_review_status` not Declined or Withdrawn, `from_date <= d <= to_date` (`held_team.py:362-366`) (Q-B4) | breaks |
| 8 | BREAK | Attendance (submitted, `docstatus = 1`) status `Present`, `Half Day`, `On Leave`, `Work From Home` | breaks |
| 9 | BREAK | **No submitted Attendance row for *d*** (draft, cancelled or missing) (Q-B2) | breaks |
| 10 | **COUNTED** | Attendance (submitted) status `Absent`, and none of rows 1 to 8 applied | counted |

Rejected and Cancelled leave applications, and `docstatus = 2`, have no effect: the day stays Absent and counts.

**Lists.**

| List | Rule |
|---|---|
| **A** (in a row) | Walk back from *up_to*, skipping SKIP days. The first non-skipped day must be COUNTED. Keep going while days are COUNTED or SKIP; stop at the first BREAK. If the number of COUNTED days is **7 or more**, the person is on A. `days` = that number. `first` and `last` = the earliest and latest COUNTED day of the run |
| **B** (this month) | Not on A. Number of COUNTED days between the 1st of the site month and *up_to*, whether in a row or not. 7 or more puts the person on B. `days` = that number. On the 1st of a month B is empty |
| Order | Longest `days` first, then name (A and B each). No colour scale |
| Once | A person on A is never on B (01a D9, brief section 5) |

**Worked example (made-up, site date Wed 16 Dec 2026, up_to Tue 15 Dec; Mon to Sat working, Sun off).**

| Person | Records | Result |
|---|---|---|
| Anil Kumar | Absent Tue 8 to Sat 12, Sun 13 off, Absent Mon 14 and Tue 15; no punch, no leave | **A**: 7 days, 8 to 15 Dec |
| Suresh Patel | 8 Absent days spread over December, none a punch or leave | **B**: 8 |
| Meena Rao | 7 Absent, leave Approved over 4 of them | 3 counted: not listed |
| Dev Singh | 8 Absent, Open leave over all | none counted: not listed |
| Kavita Das | 7 Absent rows, punches on 5 | not listed |

**Implementation shape (a requirement on cost, not on style).** The person set is narrowed **in the database** first: employees in scope with at least 7 submitted Absent rows in the window. Only that set goes through rows 1 to 10, with one bulk read per source (attendance, check-ins, leave, requests, holiday lists, doubtful days), so the number of statements does not grow with the number of people (AC-55). The scope stays a database condition, never an id list sent from the browser (N8). For the employee's own line the same function runs for one person and **stops after the first statement** when that person has fewer than 7 Absent rows in the window.

---

## 9. Acceptance criteria

Each AC has an oracle (a field, a document state, a response, a header, a text on a screen). "Seen to fail" means: break the rule in the code, watch the test go red, restore it (verify rule 5). Test names are **to be written**; I give the proposed one so the row in section 16 is a claim about a named test, not a hope.

### Who may see whom

| AC | Given / When / Then | Test to write |
|---|---|---|
| **AC-1** | **Given** manager M has Active reports R1 (on list A) and R2 (not listed); R1 has a report S (on A); M's peer P (on A). **When** M calls the tile. **Then** `a.rows` holds R1 only; P and S appear in no row, no total. **And given** R1's `reports_to` is changed to M2, **when** M and M2 call again, **then** M no longer lists R1 and M2 does (run follows the person). Seen to fail with `_scope_filters` swapped in | `test_194_scope.test_manager_sees_direct_reports_only` |
| **AC-2** | **Given** a plain employee, a Guest, a Vendor User. **When** each calls the tile method. **Then** each gets `frappe.PermissionError` (HTTP 403), not an empty list. **And** an employee's `get_home` has `tile: false` and the page makes **zero** tile calls (network count). Seen to fail with the role check removed | `test_194_access.test_refused_callers` |
| **AC-3** | **Given** E and peer P share manager M; P is on A. **When** E calls the tile. **Then** refused. **And** E's `get_home` JSON holds no part of P's name or id | `test_194_access.test_peer_cannot_learn_peer` |
| **AC-4** | **Given** a System Manager with two companies, each with a person on A. **When** they call the tile. **Then** refused; `get_home.tile` is false; the card is not drawn. Seen to fail with the check removed | `test_194_access.test_cxo_gets_no_tile` |
| **AC-5** | **Given** HR user H with Company permission X and a store Branch permission Br1 only, a person in X/Br1, one in X/Br2, one in X with no branch, and one in company Y, all on A. **When** H calls. **Then** only the X/Br1 person is returned, with `branch` set. **Given** HR H2 permitted X and Y **then** both companies' people appear and each row carries `company`; with one permitted company no row carries `company` | `test_194_scope.test_hr_company_and_branch_scope` |
| **AC-6** | **Given** HR user H is on list A. **When** H calls the tile. **Then** H's row is absent. **When** H's manager calls, **then** H is listed | `test_194_scope.test_hr_own_row_hidden` |
| **AC-7** | **Given** HR user whose Employee is `Left` but login enabled and Company permission intact; a manager whose Employee is `Left`; an HR login with no Employee record. **When** each calls. **Then** each is refused. **And given** a report whose status is `Left`, **then** never listed | `test_194_access.test_leaver_and_no_employee_refused` |
| **AC-8** | **Given** manager M of team X. **When** M calls with `employee=<team Y>`, `company=<other>`, `branch=<other>`, `manager=<other>`. **Then** the answer is identical to the call without them. **And** `list="c"` is refused | `test_194_access.test_scope_arguments_ignored` |
| **AC-9** | **Given** 60 people on A. **When** `start=-5`, `start="x"`, `start=10**9`, `page_length=10000`. **Then** none returns more than 25 rows; `-5` and `"x"` act as 0; `10**9` gives `rows = []` and the same `total`; nobody outside scope appears | `test_194_access.test_paging_cannot_widen` |
| **AC-10** | **When** any answer is produced. **Then** the keys of the answer, of `a`/`b`, and of every row are exactly the allow-list in section 5; adding one key fails the test; no key named reason, leave type, status, punch, shift, designation, department, photo, phone, email, manager | `test_194_payload.test_keys_are_the_allow_list` |

### The counting rules (section 8). One fixture each, each seen to fail with its rule removed.

| AC | Given / When / Then | Test to write |
|---|---|---|
| **AC-11** | **Given** the Anil fixture (section 8). **When** the tile is called on 16 Dec. **Then** list A has one row: Anil, `days = 7`, `first = 2026-12-08`, `last = 2026-12-15` | `test_194_rules.test_anil_run_with_a_sunday` |
| **AC-12** | **Given** two employees in one company with different Holiday List Assignments (A: Sunday off; B: Monday off, as Ambala), each with Absent rows on all days including their own off day. **When** called. **Then** the off day counts for neither and breaks neither; the same weekday counts for the other employee. **And given** a company holiday inside a run, **then** the run continues across it | `test_194_rules.test_own_holiday_list_neither_counts_nor_breaks` |
| **AC-13** | **Given** (a) 7 Absent days with a check-in on day 4; (b) a check-in HR set aside (`alvoraa_fix_aside_request` set) on day 4; (c) a night-shift punch at 00:30 on day 5 whose `shift_start` is day 4. **When** called. **Then** (a) day 4 is not counted and ends the run; (b) the same (Q-S2 default); (c) day 4 is the broken day, not day 5. Seen to fail with the punch check removed | `test_194_rules.test_any_punch_removes_the_day` |
| **AC-14** | **Given** Absent 3 days, then one `Held` day, then Absent 4 days. **When** called. **Then** the person is on A with `days = 7` (Held neither counted nor a break). **And given** Absent 6 days and a Held day, **then** not listed (Held is not added) | `test_194_rules.test_held_day_neither_counts_nor_breaks` |
| **AC-15** | **Given** Absent days with one day of `Half Day`, `On Leave`, `Present`, `Work From Home` in the middle (four fixtures). **When** called. **Then** the run ends at that day in each case; only the later part is judged | `test_194_rules.test_present_type_days_end_a_run` |
| **AC-16** | **Given** 7 Absent days and a Leave Application over day 3 in status `Open`, then `Approved`, then `Rejected`, then `Cancelled`, then `docstatus = 2`. **When** called for each. **Then** `Open` and `Approved` take the day out and end the run; `Rejected`, `Cancelled` and `docstatus 2` leave all 7 counting. Meena (4 days Approved) and Dev (all Open) are not listed | `test_194_rules.test_leave_application_statuses` |
| **AC-17** | **Given** 7 Absent days and an Attendance Request over day 3 with `docstatus 0` and review status open; then one Declined; then one Withdrawn. **When** called. **Then** the open request removes the day; Declined and Withdrawn do not | `test_194_rules.test_open_fix_request_removes_the_day` |
| **AC-18** | **Given** a branch of 20 where on day 4 at least 95% are Absent and under 5% checked in. **When** called. **Then** day 4 is SKIP for everyone in that branch. **And** an employee with no branch is unaffected | `test_194_rules.test_doubtful_branch_day_is_skipped` |
| **AC-19** | **Given** a joiner with `date_of_joining` 10 Dec and Absent rows from 1 Dec; a leaver with `relieving_date` 12 Dec still Active and Absent rows from 8 Dec. **When** called on 16 Dec. **Then** days before 10 Dec and after 12 Dec do not count | `test_194_rules.test_before_joining_after_leaving` |
| **AC-20** | **Given** an Absent row dated the site date. **When** called. **Then** it is ignored; `checked_up_to` is the site date minus 1 | `test_194_rules.test_today_excluded` |
| **AC-21** | **Given** Absent for 8 working days, then `Present` yesterday. **When** called. **Then** not on A. **And** if 7 or more of those Absent days fall in this month the person is on B and stays there until the month ends | `test_194_rules.test_came_back_leaves_a_keeps_b` |
| **AC-22** | **Given** 8 non-consecutive Absent days this month; and a person who is on A with 9 days. **When** called. **Then** the first is on B with `days = 8`; the second only on A, not on B. **And given** site date 1 Jan, **then** B is empty and A can still hold a run that began in December | `test_194_rules.test_list_b_once_and_month_turn` |
| **AC-23** | **Given** 6 counted days and 7 counted days in a run. **Then** 6 is not listed; 7 is. **And** 7 Absent days in a month broken by a punch (3 + 4) is on B, not A | `test_194_rules.test_seven_is_the_line` |
| **AC-24** | **Given** an employee with `employment_agency` set, 10 Absent days, no punches. **Then** on neither list and has no own line. **And** on a site where the field does not exist, the call still answers | `test_194_rules.test_agency_staff_excluded` |
| **AC-25** | **Given** a day with no Attendance row, one with a draft row, one with a cancelled row, inside 7 Absent days. **Then** each ends the run and is not counted | `test_194_rules.test_no_row_breaks_the_run` |
| **AC-26** | **Given** several people on a list. **Then** order is `days` descending then name; each person appears once; `total` equals the number of rows when paged to the end | `test_194_rules.test_order_once_and_totals` |
| **AC-27** | **Given** a run that began before the window. **Then** `days` counts only days inside the window (this month and last), and the row still shows | `test_194_rules.test_window_bounds_the_run` |
| **AC-28** | **Given** a person on A. **When** their Absent day is changed to `Present` (or leave filed) and the tile is called again. **Then** the answer reflects it with no wait (nothing cached). Seen to fail if a cache is added | `test_194_rules.test_fix_shows_on_next_call` |
| **AC-29** | **When** the tile function runs. **Then** it performs no write: no row inserted or changed in any table, no Salary Slip, Attendance, Leave or Attendance Request touched; no call into pay code (a patched write method is never hit) | `test_194_rules.test_function_is_read_only` |

### The card and the sheets

| AC | Given / When / Then | Test to write |
|---|---|---|
| **AC-30** | **Given** a manager with 1 person on A and 1 on B. **Then** Home shows, directly above "Pending for you", the title "Absent without leave", the meta line, the A heading with "1 person", the row "Anil Kumar / 7 working days · 8 to 15 Dec", the B heading, the row "Suresh Patel / 8 working days this month". **Given** 5 on A **then** 3 rows and "See all 5"; with 3 or fewer, no "See all". **Given** an HR user **then** rows also show the store | `test_194_home_js.test_card_content_and_see_all`; browser trace |
| **AC-31** | **Given** a manager and nobody on either list. **Then** nothing is drawn; Home is as today (with the short phone hero). No green tick | `test_194_home_js.test_manager_empty_hides_card` |
| **AC-32** | **Given** HR and nobody on either list. **Then** the card says: "No one has been absent 7 or more working days without a leave application. Checked up to Tue 15 Dec." | `test_194_home_js.test_hr_empty_says_checked_up_to` |
| **AC-33** | **Given** the tile's query is made to throw. **Then** the manager sees the error card ("Could not check who is absent just now. This is not an all-clear." + Try again), **never nothing and never "No one"**. "No one" is drawn only from an answer holding `checked_up_to` and both lists. Seen to fail with a `default=[]` put back | `test_194_failure.test_throw_shows_error_card_not_nothing` |
| **AC-34** | **Given** list B's query fails and A's works. **Then** A draws; B's heading says "Could not check" | `test_194_failure.test_one_list_fails_alone` |
| **AC-35** | **Given** the request is blocked. **Then** after 10 s the error card shows. **And** Try again pressed 5 times quickly sends one request | `test_194_home_js.test_timeout_and_single_retry` |
| **AC-36** | **Given** site date 4 Jan. **Then** B says "No one yet in January. This list starts again on 1 January, so it is short early in the month." | `test_194_home_js.test_early_month_wording` |
| **AC-37** | **When** "See all N" is opened. **Then** a dialog titled "Absent without leave" opens with up to 25 rows per list, "Showing 25 of 49 · Show 25 more (24 left)"; Escape and Close close it; focus returns to the button that opened it; on a phone it is a bottom sheet up to 92% high | `test_194_home_js.test_sheet_paging_and_focus`; browser trace |
| **AC-38** | **When** a manager taps a name. **Then** the existing fix-the-day screen for that person opens [UNVERIFIED: the route; engineer to confirm]. **When** HR taps. **Then** that person's existing month opens. **And** neither screen is changed by this slice (diff shows no change to `held_team.py` or those pages); a tap cannot open a person out of the caller's scope | `test_194_home_js.test_taps_land_on_existing_screens`; diff review |
| **AC-39** | **When** the tile, sheets and own line are scanned in English and Hindi. **Then** none contains "AWOL", "absconding", "unauthorised", a reason, a rank, or a red colour value; every row says only what the records say | `test_194_words.test_word_list` |
| **AC-40** | **When** "How counted" is opened. **Then** the sheet titled "How this is counted" shows eight lines matching section 8: only Absent counts; weekly offs and holidays on the person's own list neither count nor break; a leave application counts even while waiting, rejected or cancelled does not; any check-in removes the day; held and half days do not count; before joining, after leaving, and today do not count; a day when almost a whole branch is absent is left out; each person once; nothing shown is a reason | `test_194_home_js.test_how_counted_matches_rules` |
| **AC-41** | **Then** every string in the tile, sheets, error and empty states and the own line is translatable (goes through the portal's existing translation route [UNVERIFIED: engineer to confirm the route]); with the user language Hindi, the draft Hindi of section 12 is drawn; names and dates stay as is | `test_194_words.test_strings_are_translatable` |

### The employee's own line

| AC | Given / When / Then | Test to write |
|---|---|---|
| **AC-42** | **Given** Anil is on A (7 days, 8 to 15 Dec) at a company where he can apply. **Then** his Home shows above "Pending for you": "You were marked absent 7 working days (8 to 15 Dec). No leave application on record. If you were on leave, apply here." and an "Apply leave" button that opens the existing form. **On B**: "You were marked absent 8 working days this month. …" **When** he is dropped (leave filed, day fixed, back at work for A) **then** the line is gone on the next load. **Given** not on a list, **then** no line | `test_194_own_line.test_line_appears_and_disappears` |
| **AC-43** | **Given** a company with an enabled Payroll Rule Set (`rule_set_for(company)`, `payroll_rules_apply.py:76`) **and** (a counted day is before the 1st of the site month, **or** `days` is more than 5, `LWP_MONTH_LIMIT`, `leave_rules.py:38`). **Then** `can_apply` is false; the line reads "You were marked absent 8 working days this month. No leave application on record. You cannot apply for these days yourself. Ask HR." with **no button**. **Given** no rule set, **then** `can_apply` is true. `[ASSUMPTION]` this reading of her Q2 (Q-B1) | `test_194_own_line.test_ask_hr_when_employee_cannot_file` |
| **AC-44** | **Given** `get_home` for an employee, a manager, an HR and a CXO. **Then** the one new key exists; `tile` is true only for manager and HR; `mine` holds the caller's own facts only; **no other person's name or id appears in the JSON** (compare with seeded names). **And** an employee not on a list triggers no extra network request, and the own-line work is one statement when the caller has fewer than 7 Absent rows in the window | `test_194_own_line.test_get_home_names_nobody_else` |
| **AC-45** | **Given** Anil is on a list for his manager. **Then** his own line shows the same `days` and dates as the manager's row on the same day. **And** an HR user on A has their own line though their row is hidden from their own tile | `test_194_own_line.test_line_equals_managers_row` |

### Home design (her decision: After 1)

| AC | Given / When / Then | Test to write |
|---|---|---|
| **AC-46** | **Given** width 768 px or less. **Then** the check-in hero is: one status line ("Not checked in yet", with a dot and words), a "Today" control, and one full-width Check In button of 52 px; "Today" opens the existing day strip inside the hero; check-in behaviour is unchanged. At 769 px or more the hero is unchanged | browser trace; `test_home_076` still passes |
| **AC-47** | **Given** the live Home. **Then** measured and **recorded in the test report** (numbers, device sizes, date): at 390 x 844 a manager with 1 + 1 people sees the card and Pending's first row; at 360 x 780 the card fully and Pending's heading with its count; at 1440 x 900 an HR user with 3 + 3 sees the card and Pending's first row. The drawn numbers in 01b are **not** requirements. Accepted trade-off (01c section 10): at 360 px Pending's first row may be cut | measurement record in `04-test-report.md` |
| **AC-48** | **When** the engineer opens a login with a policy to accept. **Then** the policy row is shown in "Pending for you" on the real page, and Home has no new "Policies" move. If it is **not** shown, the engineer reports back and the Policies move returns to scope (her UX-3 decision) | engineer's note in `03-implementation-notes.md` |

### Security, privacy, run

| AC | Given / When / Then | Test to write |
|---|---|---|
| **AC-49** | **[Amended: one Custom Field on Company and one Company validate hook entry are allowed; nothing else new.]** **When** the slice is built. **Then** no DocType, field (except `alvoraa_absence_follow_up_on` on Company), setting, scheduled job, queue entry, Redis key, Notification Log or Email Queue row is added; `git diff --stat origin/dev` shows none of `deploy/nginx.conf`, `deploy/compose/*.yml`, the Dockerfile or the pin files; no patch is added | `test_194_footprint.test_nothing_is_stored`; diff check |
| **AC-50** | **When** the tile is called. **Then** the request is a POST; no name, id or date is in the URL; the response header is `Cache-Control: no-store`; the method is `@frappe.whitelist()` without `allow_guest` | `test_194_footprint.test_headers_and_method` |
| **AC-51** | **When** the tile and sheet JS is searched. **Then** it writes to neither `localStorage` nor `sessionStorage` (the theme key stays the only one) | `test_194_footprint.test_no_browser_storage` |
| **AC-52** | **Given** a manager with a name showing on one real Android phone in Chrome and on desktop Chrome. **When** they log out and press Back. **Then** no name is visible: the tile and sheet are emptied on `pagehide`, and on `pageshow` with `persisted` they are emptied and the server is asked again (refuses). Phone model and browser version are written down. Done **before dev** | manual record in `04-test-report.md` |
| **AC-53** | **Given** an employee named `<img src=x onerror=alert(1)>` on list A. **Then** the tile and the sheet draw it as text (through `esc`, `next-home.js:14-19`); nothing runs | `test_194_home_js.test_name_with_markup_is_text` |
| **AC-54** | **When** the query is made to throw. **Then** the Error Log row has the card name and the traceback only; no fixture name or employee id is in it. **And** the grep for `log_error` and logger calls in the new code finds no name or id argument | `test_194_failure.test_error_log_holds_no_name` |
| **AC-55** | **Given** 20 and then 1,000 people. **Then** the number of statements `get_home` runs is the same for a manager, an HR and a CXO login (CXO with several companies), and the tile's own call runs the same number for 20 and 1,000 people, within a fixed number for the **companies** an HR covers. The number is written into the test. **And** `test_inbox_parts_042` (`BUDGET = 25`) and `test_approvals_099` (`PAGE_BUDGET = 65`) pass with **no number raised**; the tile adds nothing to the Inbox, the bell or `get_nav_counts` | `test_194_budget.test_statement_count_is_flat` |
| **AC-56** | **Given** a 600-person fixture on the local bench, then dev (read-only). **When** the tile's call is run 20 times. **Then** median and p95 are written down, p95 within 500 ms (`nfr-budget.md`). If it misses, the measured fix is one index on Attendance `(attendance_date, status)` with a migrate rehearsal per `REHEARSAL.md`; no index and no job without this number | measurement record |
| **AC-57** | **When** Home with the tile is loaded on slow 4G throttle, 360 px, local bench. **Then** time to useful Home is within 2.5 s (employee-facing budget); profile, figure and date are written down | measurement record |
| **AC-58** | **When** a manager opens Home. **Then** the number of API calls before and after this slice is written down; the tile adds at most one per Home open, one per Try again and one per "Show 25 more" | measurement record |
| **AC-59** | **When** built. **Then** the tile code is in `next-home.js`, not a new script file; raw and gzipped size before and after are written in the review | measurement record |
| **AC-60** | **Given** a copy of each tenant with data (DTC, Grace, PPJ). **When** the function is run read-only. **Then** counts per list are recorded (no names), 30 names (or all if fewer) are hand-checked against punches and leave, with site, date and checker. **Pass:** 0 wrong; more than 3 in 30 wrong stops the slice (brief kill criterion 2). If nobody reaches 7 anywhere, the record says so and the controls are marked "not proven on real data" | recorded check in the slice folder |
| **AC-61** | **When** the tile is called or Home loads. **Then** no Notification Log, Email Queue or bell entry is created; `get_nav_counts` returns what it did before | `test_194_footprint.test_no_notification_is_created` |

---

## 10. Edge cases and boundaries (only ones that can happen here)

| Case | What happens | AC |
|---|---|---|
| Mid-period joiner | Absent rows before `date_of_joining` do not count | AC-19 |
| Leaver still Active after `relieving_date` | Days after do not count; once HR sets `Left` they are never listed | AC-19, 7 |
| Transfer or new manager mid-run | Run follows the person; new manager sees it, old stops (computed on read) | AC-1 |
| Half-day leave application | A Leave Application over the day, any type, takes the day out; a `Half Day` Attendance row ends a run | AC-15, 16 |
| Back-dated leave or fix after the list showed | Next load drops the person; the tile never refreshes by itself | AC-28 |
| Leave rejected or cancelled later | Days count again; the name can return | AC-16 |
| Rule-set company, last month or over 5 unpaid days | Employee cannot clear it; line says "Ask HR" | AC-43 |
| Different weekly off per branch (Ambala Monday) | Each person's own list decides | AC-12 |
| Branch machine down (95% rule) | Day skipped for the branch | AC-18 |
| Night shift punch after midnight | Belongs to its shift day | AC-13 |
| DTC unknown device id (punches lost silently, memory) | Absent rows with no punch can be wrong; the tile cannot fix this. Step 0 measures it | AC-60 |
| Multi-company HR | Only permitted companies; company shown on rows | AC-5 |
| Manager with 400 reports | 3 per list, "See all N", 25 per page | AC-9, 30, 37 |
| Employee with no manager | Only the HR tile can show them | AC-5 |
| Circular reporting line | Direct reports only, one level: no walk, so no loop | AC-1 |
| Re-hired employee | New Employee record or same one: `date_of_joining` and Attendance decide; no special rule `[ASSUMPTION]` | AC-19 |
| Duplicate Attendance rows for a day | `[ASSUMPTION]` Frappe HR forbids two submitted rows per employee and day; **not checked**. If two exist and differ, either a non-Absent row breaks (row order 8 before 10) | AC-15 |
| Cancelled and amended Attendance | Cancelled is "no row" and breaks; the amended row is what is read | AC-25 |
| Concurrent fix while the tile is open | Tile is stale until next load or Try again; no write happens from the tile, so nothing conflicts | AC-28 |
| Manager and HR at once | HR scope wins | section 6 |
| "Manager on behalf" switch is `"0"` at a tenant (`attendance_correction.py:1679-1694`) | The tile still lists (it is information); the fix screen may offer nothing. Q-B5 | — |
| Time zone / DST | Dates are the site's calendar dates; India has no DST; punch day is the shift date | AC-13, 20 |
| Run longer than the window | Counted inside the window only (understated) | AC-27 |
| Yesterday's row not written yet | Run ends earlier; person absent from A until it is (Q-B2) | AC-25 |
| Bulk import of Attendance | The tile reads whatever is submitted; no hook | AC-28 |
| Employee named with markup | Drawn as text | AC-53 |

---

## 11. Non-functional requirements for this slice

| Item | Figure | Source |
|---|---|---|
| Volume | DTC about 600 people; window up to about 62 days; scanned rows are at most about 37,000 Attendance rows for an HR view `[estimate, not measured]` | brief; 07 §1 |
| Page size | Home: 3 rows per list. Sheet: 25 per page, fixed on the server | SEC-5; her UX-7 |
| Time | Tile's call p95 within **500 ms** at 600 people; Home p95 within 1.5 s core manager/HR view; employee-facing Home within **2.5 s** on slow 4G | `nfr-budget.md` via 07 R4, R19 (her decision: slow 4G) |
| Statements | Same count for 20 and 1,000 people | AC-55 |
| Background jobs | **None.** No queue, no scheduler line | OPS-1 |
| Timeout | Client aborts at 10 s `[estimate, not measured]` | OPS-9 |
| Rate limit | `/api/` 120 a minute per IP, burst 30 (`nginx.conf:111,347-348`); no change | R17 |
| Weight | Tile code about 3 to 5 KB raw `[estimate]`; Home answer about 1 KB; sheet page 4 to 8 KB raw | 07 §2 |
| Retention | None: nothing is stored | section 15 |
| Sensitive data | Name, id, attendance counts are Confidential; protected by SEC-1 to 10; never logged | 01c section 2 |
| Accessibility | WCAG 2.2 AA; every row and button at least 44 px (rows at least 56 px); status never by colour alone; dialogs have title, Close with focus, Escape; reduced motion stops the loading pulse. **200% text: not checked** | 01b section 7 |
| Frontline phone | 360 px, 3 rows per list; Hindi; shared handset: names cleared on hide | AC-46, 52 |

---

## 12. Notifications, messages and exact copy

**No email, no push, no bell, no Notification Log entry** (AC-61; her decision on the brief). The tile is the notice. English is from 01b section 6; Hindi is **machine-drafted and needs a native check** before Hindi users see it.

| Where | English | Hindi (draft) |
|---|---|---|
| Card title | Absent without leave | बिना छुट्टी के अनुपस्थित |
| "How counted" button | How counted › | कैसे गिना › |
| Meta, manager | Up to Tue 15 Dec. Your direct reports. No leave application on record. | 15 Dec तक। आपके सीधे रिपोर्ट करने वाले। छुट्टी का कोई आवेदन दर्ज नहीं। |
| Meta, HR | Up to Tue 15 Dec. Everyone in {company}. No leave application on record. | {company} के सभी कर्मचारी… |
| List A heading | 7 or more working days in a row · 4 people | लगातार 7 या अधिक कार्य दिवस · 4 व्यक्ति |
| List B heading | 7 or more working days this month · 7 people | इस महीने 7 या अधिक कार्य दिवस · 7 व्यक्ति |
| Empty list | No one | कोई नहीं |
| Row A | **Anil Kumar** / 7 working days · 8 to 15 Dec | 7 कार्य दिवस · 8 to 15 Dec |
| Row B | **Suresh Patel** / 8 working days this month | इस महीने 8 कार्य दिवस |
| See all | See all 4 › | सभी 4 देखें › |
| HR nobody | No one has been absent 7 or more working days without a leave application. Checked up to Tue 15 Dec. | किसी को भी… {date} तक जाँचा गया। |
| Loading | Checking who is absent… | जाँच हो रही है कि कौन अनुपस्थित है… |
| Error | Could not check who is absent just now. This is not an all-clear. [Try again] | अभी जाँच नहीं हो सकी… [फिर कोशिश करें] |
| Early month, list B | No one yet in January. This list starts again on 1 January, so it is short early in the month. | (not drafted by design; **gap** for the Hindi pass) |
| Employee line, can apply, A | You were marked absent 7 working days (8 to 15 Dec). No leave application on record. If you were on leave, apply here. [Apply leave] | आप 7 कार्य दिवस (8 to 15 Dec) अनुपस्थित दर्ज हैं। छुट्टी का कोई आवेदन दर्ज नहीं है। यदि आप छुट्टी पर थे, तो यहाँ आवेदन करें। |
| Employee line, can apply, B | You were marked absent 8 working days this month. No leave application on record. If you were on leave, apply here. [Apply leave] | (same pattern; **to be drafted**) |
| Employee line, cannot apply | You were marked absent 8 working days this month. No leave application on record. You cannot apply for these days yourself. Ask HR. | … कृपया HR से पूछें। |
| Phone hero | Not checked in yet · Today · Check In | अभी चेक इन नहीं · आज · चेक इन |

**Must never appear in any of these:** a reason, a leave type, a leave status, a punch time, "AWOL", "absconding", "unauthorised", a rank, a number in red (AC-39).

Numbers and dates use the site's format. Two Hindi lines are not drafted yet (listed above); that is an input for the Hindi pass, not a requirement I can invent.

---

## 13. Audit and traceability

- **The tile is not logged.** No store of who viewed whom. DPDP Rule 6(1)(c) logs of access are **not met** here and not met by Home today (01c section 6, residual risk, owner Surbhi, "Not yet" accepted). A product-wide access log is a separate slice.
- **What is auditable a year later:** every change that makes a name appear or leave is already recorded by Frappe on the source record: an Attendance row's version history, a Leave Application's creation and approval, an Attendance Request. Nothing new records "the tile showed X on date Y". A wrong name can be explained only from the records as they stood; the tile can be re-run on a restored copy, and the rules in section 8 reproduce it (replayable, no hidden state).
- **Error Log:** card name and traceback only, never a name or id (AC-54).
- **Monitoring after release (07 §3):** count Error Log rows for this method for one week; no new alert.

---

## 14. Migration and backfill

**Changed by Amendment 1: one Custom Field on Company and one migrate (Amendment 1, A.6).** No DocType, no patch. No data is created or recomputed; every company starts OFF. **Rollback is code only:** deploy the previous image tag with migrations off (07 §3; the previous tag existing in the registry is **not checked**). If AC-56 forces an index, that would add a migrate and this section is reopened and goes back to her.

---

## 15. Compliance-impact sub-analysis

I am not a lawyer. Built on 01c; nothing re-derived or contradicted.

### 15.1 Data touched

| Field / object | Class | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Name, employee id | Confidential | Find the person; the tap needs the id | None recorded in product; 01c reads DPDP s.7(i) as the likely basis, **counsel to confirm (Q-C1)** | **No** |
| Count and run dates of absent days | Confidential (attendance) | Show a gap in the record | same | No (derived, not stored) |
| Branch, company | Internal | HR sees where | same | No |
| "Checked up to" date | Not personal | Freshness | — | No |
| Own line | Confidential, own data | Tell the person what their manager sees | same | No |

Nothing new is collected. Data minimisation: no reason, leave type or punch time leaves the server (N9, PRIV-1). The name list is impossible to read without names; counts only would not meet her ask (brief section 14).

### 15.2 Obligations engaged

| Obligation | Source | What this slice must do | Feature that does it |
|---|---|---|---|
| Accuracy where a decision may follow | DPDP s.8(3) (01c section 6) | Do not name a person on doubtful data | AC-12 to AC-20, 24, 25; Step 0 AC-60 |
| Reasonable security safeguards | DPDP s.8(5) | Scope, refusal, no storage | AC-1 to 10, 49 to 54 |
| Purpose and notice | DPDP s.5, s.7(i) | Counsel to say whether staff must be told | Q-C1; tenant adds a sentence to its own notice (switch-on checklist, not code) |
| Visibility on access, via logs | DPDP Rule 6(1)(c), from 13 May 2027 | **Not met** (section 13) | none in this slice; checked `compliance-feature-map.md` was **not re-read by me this session** (not checked); 01c treats it as a programme gap |
| The one-way rule | product-context section 2 (read via 01b) | The person sees what the manager sees | AC-42, 45 |

### 15.3 Visibility delta

| Who sees what they could not before | Negative cases |
|---|---|
| **Managers:** a named list of their direct reports on first view | Not their peers, not their reports' reports, not other teams, not a CXO, not a Guest (AC-1 to 4) |
| **HR:** a named list of their permitted companies (store HR: their branch) on first view | Not other companies, other branches, head-office people for store HR, their own row (AC-5, 6) |
| **The absent person:** a line about themselves | No colleague, no count about colleagues (AC-3, 44) |
| **CXO:** nothing | Gets no tile (AC-4; Q-S1) |

Today the same facts exist, spread over Time and team screens, without the leave test or the run count. The new thing is the first-view naming.

### 15.4 Decision automation

The system **does not decide anything**. It lists. The accountable humans are the manager and HR; they intervene when they tap a name and fix a day or ask the person. The employee is told by the line on their own Home and contests it by applying leave, or by asking HR where they cannot (AC-42, 43), or by having the day fixed. No pay, leave, score or discipline is changed or triggered (AC-29). Residual risk: a manager or HR uses the list to rank or punish without checking. This is not a code control; it is the wording rule (AC-39) and kill criterion 5.

### 15.5 Retention and deletion

Nothing is kept. Nothing to purge. An erasure request changes nothing for this slice, because the tile only reads records that other features hold and decide the retention of. "Nothing changes" is the answer.

### 15.6 Open compliance questions

| Question | Who decides | What it blocks |
|---|---|---|
| Q-C1: is a named list on Home covered by DPDP s.7(i) without consent; must the employer tell staff, and where (employee notice, joiner notice); does s.8(3) need more than the accuracy rules? | Counsel, then Surbhi | **Switch-on for a customer, not the build** (01c default: do not switch on until answered or Surbhi accepts in writing) |
| Q-S1: CXO and any HR person who also holds System Manager get no tile | Surbhi | SEC-3 (fail-closed default applies) |
| Q-S2: a punch HR set aside still removes the day | Surbhi | One counting rule (AC-13b) |

### 15.7 AI features

None. No AI, no scoring, no emotion or voice or facial inference, no passive behavioural monitoring. The list is deterministic from existing records. **Prohibitions check:** the tile is not "individual surveillance dressed as transparency" because the person sees the same line and no behaviour is inferred; this is my reading and is the one most open to challenge (kill criterion 5).

---

## 16. Traceability

"Covered" means an AC with a proposed test name exists in section 9. **No test exists yet** (spec stage). A row is a claim that the test will be written; the Definition of Done checks it.

### 16.1 Brief

> **Amendment 1 adds its own traceability table (A.8). Rows for D-3, Q-C1 and OPS-22 in this section are replaced by it.**

| Source | Line | Story | AC | Status |
|---|---|---|---|---|
| Brief §1 | Job to be done: see who is away 7+ days with no leave without scrolling | US-1, 2, 8 | AC-30, 32, 47 | covered |
| Brief §1 | List A: 7+ working days in a row | US-3 | AC-11, 21, 23 | covered |
| Brief §1 | List B: 7+ working days this month | US-4 | AC-22 | covered |
| Brief §1 | Shown separately | US-1 | AC-30 | covered |
| Brief §2 | Anil, Suresh, Meena, Dev, Kavita examples | US-3, 4 | AC-11, 22, 16, 13 | covered |
| Brief §2 | Anil's own line | US-7 | AC-42 | covered |
| Brief §3 | Flowchart branches (no / could not check / yes; fixed, leave, came back, still absent) | US-1 | AC-31, 32, 33, 21, 28 | covered |
| Brief §3 | Q2 branch: employee cannot clear it | US-7 | AC-43 | covered (Q-B1) |
| Brief §5 | Stored Absent counts | US-3 | AC-11 | covered |
| Brief §5 | Held, Half Day, On Leave never count; Held does not break | US-3 | AC-14, 15 | covered |
| Brief §5 | Any punch removes the day | US-4 | AC-13 | covered |
| Brief §5 | Open or Approved leave counts as applied; Rejected, Cancelled absent | US-4 | AC-16 | covered |
| Brief §5 | Open request or punch fix does not count | US-4 | AC-17 | covered (Q-B4) |
| Brief §5 | Weekly off, holiday: own list | US-3 | AC-12 | covered |
| Brief §5 | Doubtful day | US-4 | AC-18 | covered |
| Brief §5 | Before joining, after relieving | US-4 | AC-19 | covered |
| Brief §5 | Today excluded; up to yesterday | US-4 | AC-20 | covered |
| Brief §5 | "In a row" = working days | US-3 | AC-11, 12 | covered |
| Brief §5 | List A still going, came back leaves A | US-3 | AC-21 | covered |
| Brief §5 | A person not repeated in B | US-4 | AC-22, 26 | covered |
| Brief §5 | No reason, no "AWOL", no ranking, sort longest then name | US-12 | AC-39, 26 | covered |
| Brief §6 | Not copying: auto-convert, offs to Absent, daily email, ranking, setting for 7 | — | AC-29, 61 | covered |
| Brief §8 | Persona enhancements in this slice (HR tile, row opens month, manager tile, employee line, Hindi wording, nothing stored) | US-1, 2, 7, 12 | AC-30, 38, 42, 41, 49 | covered |
| Brief §8 | Held-days chip; day-3 nudge; CXO count | — | — | **not adopted: brief says Out/Later; her decision approves the brief** |
| Brief §9 | WOW: tile before the first scroll on a phone | US-8 | AC-46, 47 | covered |
| Brief §10 | Thin slice items 1 to 5 | US-1 to 8, 11 | AC-1 to 61 | covered |
| Brief §10 | "Not doing": nightly job, DocType, setting, bell, report, "handling" mark, per-user order, ranking | — | AC-49, 61 | covered |
| Brief §12 | Success measure: wrong names 0 of 30 | US-13 | AC-60 | covered |
| Brief §12 | Success measure: days from 7th absent day to leaving the list | — | — | **gap: no instrument is built; the brief says "read from Attendance and leave created dates, no new tracking". No AC because it is a post-release read, not a feature. For Surbhi to accept** |
| Brief §12 | Success measure: critical item on the first phone screen | US-8 | AC-47 | covered |
| Brief §12 | Success measure: Home call time | US-11 | AC-55, 56 | covered |
| Brief | Kill criteria 1 to 5 | US-13 | AC-60 (1, 2); AC-56 (3); Q7 yes (4); post-release (5) | 1, 2, 3 covered; 4 decided yes; 5 is a post-release watch with no AC (**gap, owner Surbhi**) |
| Brief §15 | Own call; first paint names-free | US-1, 10 | AC-44, 30 | covered |
| Brief Q1 / Q2 / Q7 | Her yes | — | AC-16 / AC-43 / AC-30 | covered |
| 01b her decision | Q3 yes | US-3 | AC-21 | covered |
| 01b her decision | Q4 yes: Location Manager direct reports only | US-1 | AC-1 | covered |
| 01b her decision | Q9 yes: agency off | US-4 | AC-24 | covered |
| 01b her decision | UX-7: 3 rows per list on phone | US-1 | AC-30 | covered |
| 01b her decision | UX-3: Policies stay | US-8 | AC-48 | covered |
| 01b her decision | Q8: After 1; no strip | US-8 | AC-46, 47 | covered; strip **not adopted: her decision** |
| 01b / brief | Q5 multi-company: permitted companies only (her 07 §3 answer) | US-2 | AC-5 | covered |
| 01b / brief | Q6: no "HR is handling this" mark | — | — | **not adopted: kept at default, no unanswered decision from her recorded; Q-B8 asks her to confirm** |

### 16.2 Prototype screens (prototype-v1/index.html; modes Before, After 1, After 2)

| Screen | Story | AC | Status |
|---|---|---|---|
| Home, manager card with names | US-1 | AC-30 | covered |
| Home, HR card, rows with store | US-2 | AC-30, 5 | covered |
| HR empty card | US-2 | AC-32 | covered |
| Manager empty (nothing) | US-1 | AC-31 | covered |
| Loading row | US-1 | AC-33 | covered |
| Error card + Try again | US-1 | AC-33, 35 | covered |
| One list failed | US-1 | AC-34 | covered |
| Early-month wording | US-1 | AC-36 | covered |
| "How counted" sheet | US-6 | AC-40 | covered |
| "See all" sheet, Show 25 more | US-5 | AC-37 | covered |
| Employee line (A, B, Ask HR) | US-7 | AC-42, 43 | covered |
| Short phone hero; "Today" expand | US-8 | AC-46 | covered |
| "Many" case (12 and 49 people) | US-5 | AC-37 | covered |
| "Phone rows per list" control | — | AC-30 | covered (3, her decision) |
| After 2 (strip) | — | — | **not adopted: her decision (After 1)** |
| Hindi frames; dark theme | US-12 | AC-41 | covered (Hindi); dark: tokens only, **no AC** (uses design-system dark tokens; **gap, accepted** low risk) |
| Stand-in destination screens | US-1 | AC-38 | covered (existing screens) |
| 200% text | — | — | **gap: not checked in design; not testable now. Needs a decision** |

### 16.3 Security (01c) and privacy

| ID | Story | AC | Status |
|---|---|---|---|
| SEC-1 | US-9 | AC-2, 7 | covered |
| SEC-2 | US-9, 1 | AC-1, 3 | covered |
| SEC-3 | US-9 | AC-4 | covered |
| SEC-4 | US-9 | AC-8 | covered |
| SEC-5 | US-5 | AC-9 | covered |
| SEC-6 | US-9 | AC-7 | covered |
| SEC-7 | US-10 | AC-49, 50, 51, 61 | covered |
| SEC-8 | US-10 | AC-52 | covered |
| SEC-9 | US-10 | AC-53 | covered |
| SEC-10 | US-1, 10 | AC-33, 54 | covered |
| PRIV-1 | US-10 | AC-10 | covered |
| PRIV-2 | US-7 | AC-44, 45 | covered |
| PRIV-3 | US-7 | AC-42, 45 | covered |
| PRIV-4 | US-4 | AC-12 to 20 (one per rule) | covered (Q-S2) |
| PRIV-5 | US-4 | AC-24 | covered |
| PRIV-6 | US-13 | AC-60 | covered (recorded check, not code) |
| PRIV-7 | US-12 | AC-39 | covered |
| A1 to A11 abuse cases | US-9, 10 | A1 AC-2; A2 AC-8; A3 AC-9; A4 AC-1, 8; A5 AC-52; A6 AC-7; A7 AC-4; A8 AC-60; A9 AC-53; A10 AC-33; A11 AC-39 | covered |

### 16.4 DevOps (07)

| ID | Story | AC | Status |
|---|---|---|---|
| OPS-1 live compute, nothing stored | US-10 | AC-49 | covered |
| OPS-2 count and link on Home, names behind | — | — | **not adopted: her Q7 yes (names on the tile, own call)** |
| OPS-3 flat statement count | US-11 | AC-55 | covered |
| OPS-4 time on 600 people | US-11 | AC-56 | covered |
| OPS-5 not in Inbox or bell | US-11 | AC-55, 61 | covered |
| OPS-6 settle "in a row" first | US-3 | AC-11 to 27 (section 8) | covered |
| OPS-7 job only as fallback | — | AC-56 | contingent: no job built; reopens if AC-56 fails |
| OPS-8 no default to `_card` | US-1 | AC-33 | covered |
| OPS-9 10 s limit, one retry | US-1 | AC-35 | covered |
| OPS-10, OPS-11 own line in `get_home`; call only when flag | US-7 | AC-44, 2 | covered |
| OPS-12 code in `next-home.js` | US-11 | AC-59 | covered |
| OPS-13 `no-store`, POST | US-10 | AC-50 | covered |
| OPS-14 back after logout | US-10 | AC-52 | covered |
| OPS-15 first paint names-free | US-7 | AC-44 | covered |
| OPS-16 3G profile | US-11 | AC-57 | covered |
| R1 to R20 | as 07 §3 | R1 AC-33; R2 AC-34; R3 AC-55; R4 AC-56; R5 AC-55; R6 AC-2, 44; R7 AC-44; R8 AC-1, 5, 24; R9 AC-44; R10 AC-2, 50; R11 AC-50, 54; R12 AC-50, 51; R13 AC-53; R14 AC-10; R15 AC-52; R16 AC-35; R17 AC-58; R18 AC-59; R19 AC-57; R20 AC-49 | covered |
| N1 to N9 | US-10 | N1 AC-50; N2 AC-50; N3 AC-50; N4 AC-54; N5 AC-49; N6 AC-51; N7 AC-53; N8 AC-8; N9 AC-10 | covered |
| 07 monitoring after release | — | — | **gap: not an AC (post-release, engineer reads Error Log for a week); listed in the release plan `07` §5** |

### 16.5 Persona scenarios (brief section 11, plus mine). Each has an AC or her decision.

| Scenario | Heading | AC | Status |
|---|---|---|---|
| CF-1 Transfer or manager change mid-run | Cross-functional | AC-1 | covered |
| CF-2 Leaver or relieved but Active | Cross-functional | AC-19, 7 | covered |
| CF-3 New joiner with Absent rows before joining | Cross-functional | AC-19 | covered |
| CF-4 Branch-wide bad day | Cross-functional | AC-18 | covered |
| CF-5 Absent rows on a weekly off (Ambala Monday) | Cross-functional | AC-12 | covered |
| CF-6 Payroll: tile never feeds a deduction | Cross-functional | AC-29, 61 | covered |
| CF-7 Rule-set company, employee cannot clear list B | Cross-functional | AC-43 | covered (Q-B1) |
| CF-8 Held days stay on their own list | Cross-functional | AC-14 | covered |
| CF-9 Reports, exports | Cross-functional | — | **not adopted: Out in brief; her approval of the brief** |
| UB-1 Manager with 400 reports | Usage bias | AC-9, 30, 37 | covered |
| UB-2 DTC Location Manager | Usage bias | AC-1 | covered (her Q4 yes) |
| UB-3 Phone only, 360 px, shared handset | Usage bias | AC-47, 51, 52 | covered |
| UB-4 HR bulk wants full list, no export | Usage bias | AC-37 | covered |
| UB-5 Month turn | Usage bias | AC-22, 36 | covered |
| UB-6 Multi-company HR | Usage bias | AC-5 | covered |
| UB-7 Nobody opens Desk (portal only) | Usage bias | AC-30 | covered (the tile exists only on portal Home; no Desk change in AC-49 diff) |
| UB-8 CXO who looks once a month | Usage bias | AC-4 | **not adopted: Out; accepted in brief; Q-S1** |
| PS-1 Name on a front page feels like a verdict | Psychology | AC-39, 42, 45 | covered |
| PS-2 Manager games it with a keyed fix | Psychology | — | **Accepted in brief; no AC. A fix already needs a reason and an approver (existing rules); not re-tested here** |
| PS-3 Employee files leave only to leave the list | Psychology | AC-16 | covered (Open leave counts; the approver's Pending list decides) |
| PS-4 HR on the list cannot act on own row | Psychology | AC-6, 45 | covered |
| PS-5 Manager blamed for "not acting" | Psychology | AC-61 | covered (no bell, no badge) |
| PS-6 All-clear read as a promise | Psychology | AC-32, 33 | covered |
| PS-7 Known long sickness shows as absent | Psychology | — | **not adopted: "handling" mark Out; Q6 default no; Q-B8 asks her to confirm** |
| ME-1 Yesterday's row not written yet, name flickers | Mine, cross-functional | AC-25 | covered; **Q-B2** |
| ME-2 Manager who is also HR | Mine, usage bias | section 6 (no AC) | **gap: no AC; Q-B6 for her. Default HR scope wins** |
| ME-3 HR who holds System Manager | Mine, usage bias | AC-4 | covered; Q-S1 |
| ME-4 Stale tile after someone fixes a day | Mine, usage bias | AC-28, 35 | covered |
| ME-5 Employee presses "Apply leave", is refused | Mine, psychology | AC-43 | covered (no button where refused) |

Gaps are listed as **gap** rows above, not passed over: (1) days-to-leave-list measure; (2) kill criterion 5 watch; (3) dark theme; (4) 200% text; (5) monitoring after release; (6) manager who is also HR.

---

## 17. Subtract pass

Read once more asking only "what can I delete and still meet the requirement?". **Deleted from my draft:** a separate AC for each of dark, 200%, and Hindi layout (left as listed gaps); an AC for "first-time state" (01b says no special state; the "How counted" sheet is it); ~~a per-company switch for the tile~~ (put back by Amendment 1, on counsel's answer); a stored "acknowledged" mark; a second function for the employee's line (one shared function); a generic "rules engine" shape for the day classes (a plain ordered list in one function is enough); a count in the HR tile for held days; a `Cache-Control` rule in nginx (belongs in the tile's own response). **Kept** though tempting to cut: "How counted" (the one answer to "why am I here"). **Not removed:** nothing needed removing from the approved stories.

---

## 18. Open questions

| # | Question | Owner | Default if no answer | Blocks |
|---|---|---|---|---|
| **Q-S1** | A CXO (System Manager) gets no tile, and so does any HR person who also holds System Manager (the code cannot tell them apart). Right? 01c believes DTC's HR users do not hold System Manager (**not checked on data**) | Surbhi | No tile for both (fail-closed) | AC-4 |
| **Q-S2** | A punch HR set aside still removes the day from the list? | Surbhi | Yes, removes it (fail-closed for naming) | AC-13(b) |
| Q-C1 | Counsel: s.7(i), notice, s.8(3) (section 15.6) | Counsel, then Surbhi | **ANSWERED 21 Dec 2026** (`09-counsel-answers.md` part C): allowed as an opt-in company setting, off by default. No longer blocks `main`; her word still does | none |
| Q-B1 | "Ask HR" rule: at a rule-set company, no button when any counted day is before the 1st of this month, or `days` is above 5. Right? This is my reading of her Q2; a person with 8 days and a paid-leave balance might in fact be able to apply | Surbhi | As written | AC-43 only |
| Q-B2 | A day with no submitted Attendance row ends a run. When yesterday's rows are written late, a person can be missing from A until they are. Accept, or treat a missing row at the end of the run as "not yet known"? | Surbhi; engineer to read when auto-attendance runs (**not checked**) | Ends the run (fewer names, never a wrong one) | AC-25 |
| Q-B3 | The window is this month and last. A run older than that shows only the days inside it. Accept? | Surbhi | Accept | AC-27 |
| Q-B4 | An open Attendance Request removes the day **and ends the run** (brief says "does not count while open"). Right? | Surbhi | Ends the run | AC-17 |
| Q-B5 | The manager-on-behalf switch can be `"0"` at a tenant, so the manager's fix screen offers nothing. Should the tile still list? | Surbhi | List anyway (information) | none; edge only |
| Q-B6 | A person who is HR and also manages a team: HR scope wins, so a report outside their branch is not shown | Surbhi | HR scope only | ME-2 |
| Q-B7 | D5's minimum group size when reusing the doubtful-day rule (`data_review.py:419`): which number to pass | Engineer reads `PRIV-10` of that slice | Same number the data-review job uses | AC-18 |
| Q-B8 | Q6 ("HR is already handling this" mark): confirm no | Surbhi | No | none |
| Q-B9 | `list` argument absent = both lists (my reading of SEC-4) | Security engineer | As written | AC-8 |
| Hindi | Native review of every Hindi line; two lines not drafted yet | Surbhi or native reviewer | English only until reviewed | Shipping Hindi |

None blocks the first day of work. Q-S1 and Q-S2 have defaults that change nothing already specified; Q-C1 blocks switch-on only.

## 19. Assumptions

- `[ASSUMPTION]` Window = this month and last (matches `GAP_MONTHS = 2`).
- `[ASSUMPTION]` Absent rows are written only for working days (07 §1, `shift_type.py:302-314`, read by DevOps; I did not re-read).
- `[ASSUMPTION]` Frappe HR does not allow two submitted Attendance rows for one employee and day (not checked).
- `[ASSUMPTION]` Holiday List Assignment covers every employee, directly or through the company; with none, the person has no off days and every day counts as working (`get_holiday_list_for_employee(raise_exception=False)`, `call_cache.py:67-80`).
- `[ASSUMPTION]` `list` absent returns both lists (Q-B9).
- `[ASSUMPTION]` The translation route in the portal is the existing one; not opened.
- `[ASSUMPTION]` Re-hired employees need no special rule.
- `[ASSUMPTION]` Each tenant is its own database (01c, not re-checked).

## 20. Definition of Ready check

Against `.claude/context/definition-of-ready-done.md`.

| Box | Ticked? | Reason |
|---|---|---|
| Brief: one named user, one outcome | Yes | 01 section 1 |
| Job to be done in her words | Yes | 01 section 1 |
| Competitive analysis, labelled, "what we will NOT copy" | Yes | 01 section 6 (Workday, Darwinbox and others marked `[recall — verify]`) |
| Kano class, survey or proxy | Yes | Proxy (01 section 7) |
| Persona enhancements decided | Yes | 01 section 8 |
| WOW named | Yes | 01 section 9 |
| Workflow flowchart in brief with every branch | **Partly** | No leaver or cancelled-leave branch in the brief's chart; section 3 here adds them |
| Out of scope written | Yes | 01 section 10 |
| User approved the brief | Yes | "build this, yes to Q1, Q2 and Q7" |
| Prototype reviewed at the design check | Yes | "go with this design, yes to all five"; prototype itself **not opened by me** |
| Feedback logged in `ux-learnings.md` | Yes (not re-read) | commit `dcc720af` says so |
| Every state designed | Yes | 01b section 5; 200% text not checked |
| `01c` with SEC and PRIV | Yes | 10 SEC, 7 PRIV |
| `07` §1 to §3 with OPS items | Yes | OPS-1 to 16, R1 to R20 |
| Gap analysis | Yes | section 2 |
| Epic and stories INVEST, sized, with "must not" stories | Yes | section 4: US-9, US-10 |
| Every story has a Given/When/Then with an oracle | Yes | section 9 |
| Traceability complete | **Yes, with six named gaps** | section 16 lists each gap and who decides; none is hidden |
| Permission matrix with negative cases | Yes | section 6 |
| State diagram, with actor and guard per transition | Yes | section 7.2 |
| Edge cases | Yes | section 10 |
| NFR numbers | Yes | section 11 |
| Migration stated | Yes | "Nothing" (section 14) |
| Compliance sub-analysis | Yes | section 15 |
| Each ⚠ COMPLIANCE question names a human | Yes | section 15.6 |
| Nothing prohibited | Yes | section 15.7; challengeable on "surveillance as transparency", see kill criterion 5 |
| New Frappe app checklist | n/a | No app installed |
| Open questions have owners; none blocks day one | Yes | section 18 |

**Verdict: PASS, with conditions.** The checklist passes. Fewer than three boxes are partial (flowchart branches, which this spec fills). Three things are not checklist items but must not be forgotten: (1) **Step 0 (AC-60)** is the real gate before `main`, and the brief wanted it before any build; run it on a local copy early, because a result of "nobody" stops the slice; (2) **Q-C1** was answered 21 Dec 2026 and gates nothing now (Amendment 1); (3) the **real-phone Back test (AC-52)** gates dev.

## Handoff note

For the engineer: read 01c bad news 1 and 2 before choosing a scope helper. Do not call `_scope_filters`; do not pass a default to `_card` for the tile; build one shared function for the tile and the own line, and narrow the person set in the database before reading any day. Reuse `data_review._doubtful_days` and the bulk holiday-list reader; do not copy the percentages. Confirm four things the spec could not: the manager's fix-screen route, the translation route, `relieving_date`'s definition, and that Pending shows a policy row. Measure the live Home before trusting 01b's drawn numbers. **I disagree with nothing in 01, 01b or 01c; I added three rules they left open (a missing Attendance row ends a run, an open Attendance Request ends a run, a person with no branch is not checked for doubtful days) and flagged each as a question.** For the test engineer: every counting rule needs a fixture that would name the person without the rule, and a test seen to fail with the rule removed. For Surbhi: the open questions in section 18 each have a default; none stops the first day of build. Nothing was built, committed, pushed or deployed; no container was touched.

---

## Her decisions on the open questions (21 Dec 2026)

Her words: "yes to all five defaults, start the build".

- **Q-S1 yes.** A CXO, and any HR person who also holds System Manager, gets no tile.
- **Q-S2 yes.** A day with any punch is left out, even a punch HR set aside.
- **Q-B1 yes.** At a payroll-rule company, "Ask HR" shows when any counted day is before the 1st of this month, or the count is above 5.
- **Q-B2 yes.** A day with no submitted Attendance row ends a run.
- **Q-B4 yes.** An open fix request (Attendance Request) ends a run.


---

## Amendment 1 (21 Dec 2026): a per-company setting, and a way to say "this day is wrong"

**Why.** Counsel answered (`09-counsel-answers.md` part C) and she said "yes to all three"; then "simplify" and "go ahead" (end of `00-impact-analysis.md`). This replaces D-3 "no switch". **Lines it overrides:** D-3; section 5 and 14 ("no field, no migrate"); AC-49; Q-C1 as a gate; the OPS-22 "no push to main until counsel" condition; the "no per-company switch" line in the subtract pass; sections 6, 7 and 20 (notes added where each sits). Where this section and an older line disagree, **this section wins.**

**Tier 1** (who sees whose absence; personal data). **Not a lawyer.** Counsel's words are quoted, not re-ruled.

### A.1 The setting (one tick box)

| Part | Decision | Label |
|---|---|---|
| What | One Custom Field on **Company**: `alvoraa_absence_follow_up_on`, Check, default 0, label **"Absence Follow-up"**, in its own collapsible section **"Absence Follow-up"** placed after `default_holiday_list` | Recommendation |
| Name | Covers both this slice and slice 197 ("mark as left", ALV-756), which will switch on the same box and extend the help text | Her word, via coordinator |
| Stored positive, so a blank on every existing company reads OFF | Same shape as `held_day.SWITCH` (`held_day.py:27`, field at `held_day.py:70-75`), not the negative store of `payslip_sharing.KEY` (`payslip_sharing.py:57-61`), which exists because that feature is on by default | Proven (read) |
| Where it lives, how created | Custom Field through `create_custom_fields` in an `after_migrate`, listed in **both** hook lists (`hooks.py:1023` and `:1161`, the held-day pattern) | Proven (read) |
| Where it is read | `frappe.get_cached_value("Company", company, field)`, and false when the column is missing: `held_day._switch_on`, `held_day.py:197-203` | Proven (read) |
| Where it is changed | The **Company form on Desk**, the one existing place both held-day and payslip switches also live. **No new portal card, no new endpoint** (a card costs a new whitelisted pair, HTML and JS, as `payslip_sharing.py:171-196` shows; cut). `[ASSUMPTION]` the roles that can open Company on Desk at a tenant: **not checked** (Q-A1) | Recommendation |
| Who may change it | System Manager, Administrator, or an HR Manager of **that** company, by a Company `validate` hook: copy `payslip_sharing.guard_company_settings` (`payslip_sharing.py:150-166`), added to the Company validate list (`hooks.py:573-582`). Anyone else is refused on every door (Desk, REST, import) | Proven (pattern read) |
| **Help text** (the reminder; no pop-up) | See below | Counsel's wording |

**Help text on the field (exact English):** "Turn this on to show managers and HR who has been absent for 7 or more working days with no leave application, and to tell each of those people on their own Home. Before you turn it on, add a line to your employee privacy notice. Sample line: 'Unapproved absence counts (7 or more days) are visible to the employee, their direct manager and HR, for attendance follow-up.' Leave it off and none of this appears. Doubtful days are never counted."

Counsel's source: item 9 ("the employer's privacy notice must briefly say that unapproved absence counts (7+ days) are visible to the employee, their direct manager and HR, for attendance follow-up"). **Slice 197 will extend this text; today it says only what this slice ships.**

**Who turned it on, and when.** Frappe's own change history (a Version row: user, time, old and new value) if Company keeps one. Proven for the pattern only: `field_app_settings.py:443-470` reads Version rows for HR Settings, and `org_job_link.py:50-58` switches `track_changes` on for Job Opening with one Property Setter. **Whether Company already has `track_changes` is not checked** (ERPNext's `company.json` is not in this worktree; I searched for it). The engineer reads `frappe.get_meta("Company").track_changes` on the bench. If 0: add that one Property Setter, copying `org_job_link.py:55-58`, in the same `after_migrate`. No new log table.

### A.2 What OFF means (on the server, not only hidden)

| Surface | Off |
|---|---|
| Tile call `absent_without_leave` | The person set is cut to companies that are ON. **HR:** permitted companies that are ON; none left, **refused** with "The Absent without leave list is switched off for your company." **Manager:** reports whose company is ON are the only ones read; none left, empty answer and no card. **Manager with reports in two companies, or HR in two:** only the ON company's people appear |
| See-all sheet (same function, `list` and `start`) | Same cut; a page past the end of the cut is empty |
| Own line (`own_line`, `absent_without_leave.py:348`) | The person's company is read first (a cached read). Off: `None`, no Attendance statement, no line. Cheaper than today for off companies |
| Home hint `tile` | False when no company in scope is ON |
| HR "No one has been absent..." line | Only drawn when at least one company in scope is ON (otherwise it would say a check ran that did not) |

Build point: `_who` (`absent_without_leave.py:45-65`) gets one extra condition `["company", "in", on_companies]` on the Employee filter that `_candidates` already uses (`:96-112`). One extra read of Company, not per person.

### A.3 Dispute route (reuse; nothing new built)

**Proven by reading:** the employee's own day card already offers a fix request for a day marked Absent: the reason "Marked Absent by Mistake" ("The day shows as absent but you worked it.") is in the reason list (`attendance_correction.py:101`); an Absent day with no punches is classed `absent` (`:2513-2515`); the person's own old days beyond the employee window show a sentence naming who can fix them, with **no button** (`portal.js:6660-6667`, `ownOldText`); that window is the site key `alvoraa_employee_filing_window_days`, blank meaning no limit (`attendance_correction.py:1728-1738`); the company's monthly request limit also refuses a request past the limit (`held_day.py:344-363`). **Who approves** it: HR decides every request (comment at `attendance_correction.py:725-735`; the route words come from `attendance_levels.route_words`, not opened). **Not checked:** that the day card offers the form for an Absent day that has no punches, in the browser (engineer traces it, AC-65).

**What changes:** the employee's own line gets one link, **"A day wrong? Check your attendance"**, that opens the employee's own attendance month (`acOpen`, `portal.js:5849`) on the month of the first counted day (list A) or this month (list B). The existing day card is the dispute form, and its existing "outside the window" sentence is the **"Ask HR"** fallback. No new screen, form, record or server function.

**Which days were counted (simplest existing way):** the same month screen. The employee sees each day's status there. `[ASSUMPTION]` Absent days show as Absent; **the total on the line can be lower than the Absent days shown**, because doubtful days are left out (a day with a punch, an open fix request, a leave). The line says so in one sentence (copy below).

**Open fix request ends a run** (Q-B4, her yes): once the employee sends the dispute, the day stops counting and may drop them from the list on the next load. That is the intended effect; the person is not penalised for disputing.

### A.4 Wording (exact English; Hindi added after a native check, as D-4)

| Where | Words |
|---|---|
| Line, new link | A day wrong? Check your attendance |
| Line, new sentence after the existing text | The days shown as Absent in your attendance month are the ones counted, except days where there is a punch, an open fix request or a leave. |
| Server refusal, HR | The Absent without leave list is switched off for your company. |
| Field label / section | Absence Follow-up |

The own line's existing three wordings (section 12) are unchanged. "Apply leave" and "Ask HR" stay as they are.

### A.5 Left out (so nobody builds it)

A portal settings card; a pop-up on switch-on; a new log table; a new "dispute" document, status or button; a per-person or per-branch setting; an HR screen of disputes; any email or bell; a count of disputes. Each can come back only on her word.

### A.6 Deploy effect

| Item | Effect |
|---|---|
| New field | One Custom Field on Company (plus its section break). **A migrate is needed.** Rollback: leave the column; code treats missing/0 as OFF (`_switch_on` shape) |
| Custom DocPerm | **None.** The field sits at permlevel 0; the Company validate hook is the rule, as for held-day and slips (`held_day.py:230-236`) |
| Hooks | One line in the Company validate list; one `after_migrate` in both lists (`hooks.py:1023`, `:1161`) |
| Property Setter | Only if Company has no change history (A.1) |
| New DocType registrations (`en.csv` row, `subscription.py` class) | **Not needed:** no new DocType |
| Existing tenants | Every company reads OFF after migrate. **The tile and own line disappear for DTC, Grace and PPJ until someone ticks the box.** Release note: say so, and who ticks it |
| Step 0 (AC-60) | Unchanged: the check runs the function directly on a restored copy; it must set the field to 1 in the copy first |

### A.7 Acceptance criteria (numbered on from AC-61; 10 of them)

| AC | Given / When / Then | Test to write |
|---|---|---|
| **AC-62** | **Given** a Company just migrated, with the field never touched. **Then** `alvoraa_absence_follow_up_on` reads 0. **And** the tile call, as a manager with 7 counted days on a report, returns no rows; as HR it is refused with "The Absent without leave list is switched off for your company."; the See-all call for the same caller answers the same | `test_194_setting.test_off_by_default_refused_or_empty` |
| **AC-63** | **Given** setting OFF and an employee on list A. **When** `get_home` runs for that employee. **Then** `mine` is null, no line is drawn, and no Attendance statement ran for them | `test_194_setting.test_off_means_no_own_line` |
| **AC-64** | **Given** HR permitted for company X (ON) and Y (OFF), each with an employee on a list. **Then** the tile and sheet name X's person only; Y's person appears in no row, count or `total`. **Given** a manager with one report in X (ON) and one in Y (OFF): only X's report appears. Same with ON/ON: both appear. Fails if the company cut is removed | `test_194_setting.test_only_companies_that_are_on` |
| **AC-65** | **Given** setting ON and Anil on list A with Absent days in last month and this month, on a company with no employee window. **When** he taps "A day wrong? Check your attendance". **Then** his own attendance month opens on the month of his first counted day, and tapping an Absent day offers the "Marked Absent by Mistake" fix request (browser trace, written down). **Given** list B: it opens this month | browser trace in `04-test-report.md`; `test_194_home_js.test_link_opens_own_month` for the month chosen |
| **AC-66** | **Given** the site's employee window is set to 3 working days and Anil's first counted day is older. **When** he opens that day. **Then** the existing sentence naming who can fix it shows and there is **no** fix button (the "Ask HR" case); the line itself still shows the link | browser trace; reads existing slice 084 behaviour, no new code |
| **AC-67** | **Given** Anil sends the fix request for one counted day. **When** Home reloads. **Then** that day no longer counts (open request ends a run, Q-B4) and his line and his manager's row show the same new number (AC-45 still holds) | `test_194_own_line.test_disputed_day_drops_off_both` |
| **AC-68** | **Given** a user who is not System Manager, Administrator or an HR Manager of company X. **When** they save Company X with the field changed (Desk, REST or import). **Then** the save is refused ("Only an HR Manager of this company or a System Manager can change whether the Absence Follow-up list is shown."). **Given** an HR Manager of X changes it: allowed. HR Manager of Y changing X: refused | `test_194_setting.test_only_hr_of_that_company_may_change` |
| **AC-69** | **Given** a System Manager ticks the box on company X. **Then** a Version row exists for Company X holding the field change, the user and the time. **Given** a save that does not touch the field: no change to this field in the row | `test_194_setting.test_who_and_when_is_recorded` |
| **AC-70** | **Given** the Company form on Desk. **Then** the field's help text is exactly the text in A.1, including the sample sentence. **And** the line in A.4 shows on the own line | `test_194_setting.test_help_text_words`; `test_194_home_js.test_own_line_words` |
| **AC-71** | **When** built. **Then** the diff adds one Custom Field (and section), one Company validate hook entry, one `after_migrate` in both lists, the company cut in `_who`, and the own-line link; no new DocType, whitelisted function, JS file, log table or Custom DocPerm. `get_home` statement counts for an OFF company's employee are lower than or equal to today's (AC-55 still passes, no number raised) | `test_194_footprint.test_amendment_adds_only_the_field`; AC-55 test |

### A.8 Traceability for this amendment

| Source | Line | Story / AC | Status |
|---|---|---|---|
| Counsel, part C | Item 8: allowed, opt-in, off by default | AC-62 | covered |
| Counsel | Item 9: notice must say 7+ visible to employee, manager, HR | AC-70 (help text and sample line) | covered |
| Counsel | Item 10: employee can see and dispute a wrong day, before any pay or exit step | AC-65, 66, 67, A.4 sentence | covered; **the "before any pay deduction" half is not built here**: this slice takes no pay or exit step, so nothing is gated |
| Counsel | "log who switched it on and when" | AC-69 | covered, if Company keeps history (Q-A2) |
| Her decision | Setting covers tile, sheet and own line, checked on the server | AC-62, 63, 64 | covered |
| Her decision | Multi-company HR and manager: only companies that are on | AC-64 | covered |
| Her decision (simplify) | Tick box with help text, no pop-up | AC-70, A.5 | covered |
| Her decision | One name for slice 197 | A.1 | covered by naming; slice 197 owns its own ACs |
| 01c SEC-1 to 6 | Refusal on the server | AC-62, 64, 68 | covered |
| 01c / Q-C1 | Gate before switch-on | answered; AC-62 (off by default) | closed |
| Persona usage bias | An employee who disputes is not punished | AC-67 | covered |
| Persona psychology | Employee told by the system before the manager asks | AC-65, 70 | covered |

**Compliance sub-analysis delta.** Data touched: no new personal data; one setting row per company. Obligation engaged: DPDP s.5 (notice) is now met by the employer's own privacy-notice line, prompted by the help text; s.8(3) accuracy by "doubtful days left out" plus the dispute route. Visibility delta: **fewer** people can see names than before (only ON companies). Decision automation: none; the list informs a human, no pay or exit step is taken (A.7, AC-71 adds none). Retention: Version rows follow Frappe's own retention; nothing else new. **Open compliance question:** none new; I am not a lawyer.

### A.9 Open questions (three, each with a recommendation)

| # | Question | Owner | Recommendation | Blocks |
|---|---|---|---|---|
| **Q-A1** | Can an HR Manager open and save the Company form on Desk at DTC, Grace and PPJ? If not, only System Manager (the Alvoraa team) can tick the box, on the customer's written request. Is that acceptable? | Surbhi; engineer reads Company's DocPerm on a tenant (not checked) | Accept it: no portal card now. If HR must tick it themselves, reopen and add the card (the held-day card is the pattern) | AC-68 only |
| **Q-A2** | Does Company keep a change history today? | Engineer, one read on the bench | If not, add one Property Setter (`track_changes`) | AC-69 |
| **Q-A3** | The line says the Absent days in the month are "the ones counted, except..." Is the total allowed to differ from the Absent days shown, or should the month screen mark the counted days? | Surbhi | Allow the difference and say so in the one sentence (A.4); marking days is new code | none |

### A.10 Subtract pass

**Deleted from my first draft:** a portal settings card and its two endpoints; a pop-up and an "I have updated my notice" tick; a log table; a dispute form, status and HR queue; a function that checks the filing window for the line (the day card already does); a per-day "counted" marker on the month screen; a Custom DocPerm. **Kept:** the company cut in `_who`, because without it "off" would only be hidden. **Ready check:** Amendment 1 is ready for build once Q-A1 and Q-A2 are read; neither stops the first day of work. Definition of Ready rows "Migration stated" and "Compliance sub-analysis" now read A.6 and A.8.
