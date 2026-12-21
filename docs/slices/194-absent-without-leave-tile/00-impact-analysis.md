---
slice: 194-absent-without-leave-tile
ticket: ALV-750
artifact: 00-impact-analysis (impact analysis and strategy; no code written)
author: hrms-fullstack-engineer
date: 2026-12-21
status: WAITING FOR HER APPROVAL. Four decisions in section 2 need her word before any file is opened.
inputs: 01-product-brief.md, 01b-ux-design.md + prototype-v1/index.html, 01c-security-privacy-requirements.md, 02-functional-spec.md (with her decisions), 07-devops-inputs.md sections 1-3, and the six context files named in the task
read at: worktree /Users/mac/hr-app/.claude/worktrees/194-absent-without-leave-tile, branch slice/194-absent-without-leave-tile, HEAD e742cd4e
---

# 00 · Impact analysis and strategy: "Absent without leave" on Home

Labels: **proven** = I read the file and line, or ran a read-only command, this session. **inferred** = worked out from what I read. **not checked** = I did not look. `[ASSUMPTION]` = my guess, to be confirmed.

**What I ran:** `git fetch origin dev`, `git rev-parse`, `git log`, `git diff --stat`, `grep`, `docker ps` and `docker inspect` (read only). **What I did not do:** no code, no commit, no push, no bench command, no `docker exec`, no container touched, no site read.

**Did origin/dev move?** No. `git fetch origin dev` gave `8d4f780c`. `git log HEAD..origin/dev` is empty, and the merge base is `8d4f780c`. So nothing came in from anyone else since this branch was cut. (proven)

---

## 1. Bad news first

1. **The spec puts the tile on a page real users never see. (proven)**
   The spec builds the tile on `get_home`, `HOME_KEYS`, `_card` and `next-home.js` (spec sections 0, 5, AC-44, AC-55, AC-59, her R9 and OPS-12 decisions). Those serve **only** the preview page `/hrms-employee-next`.
   - `www/hrms_employee_next.py:45-49,55-56`: the preview page is **404 for everyone** unless the site has `portal_preview` set, and then **System Manager only**. The file's own words: "it does not exist on production at all".
   - `get_home` has **one** browser caller: `public/js/ess/next-home.js:33`. I grepped `get_home` in `public/`, `templates/` and `www/`: no other hit. `portal.js` never calls it.
   - The **live** Home is `templates/includes/ess/parts/home.html` plus `portal.js` (`loadHome`, line 12801). It calls `get_checkin_status`, `get_inbox`, the notices call, `get_employee_dashboard` and the birthdays call. It has the check-in hero (`.checkin-hero`) and the real "Pending for you" card (`#home-pending-card`).
   - The spec also says a System Manager gets **no** tile (SEC-3). So even if the tile were built on the preview page, the only people who can open that page would see nothing.
   - **Consequence:** the tile and the own line must be built on the live Home. That changes where five things live (section 4) and breaks the literal wording of her R9 decision ("inside `get_home`"). **Decision D-1 below.**

2. **Nothing in this slice is measured, and nobody knows whether anyone reaches 7.** Same as spec bad news 1. I found **no DTC or Grace database copy** locally: `/Users/mac/hrlocal-data/backups` holds four folders (`allabouthr-dev-20261121`, `ppj.localhost`, `sargam-dev-20261121`, `test_site`; listed, not opened). Step 0 on DTC and Grace needs a data source she must name (section 9).

3. **Reusing the "doubtful day" rule as it stands cannot work.** `data_review._doubtful_days` looks back a fixed `WINDOW_DAYS = 35` (`data_review.py:33,425`). The tile's window is the start of last month to yesterday, up to about 62 days. Days older than 35 days would never be checked, so a name could appear on a day the branch was down. Fix: one new optional argument on that function (section 4). Callers of `_doubtful_days`: **1 in production code** (`data_review.py:379`) and **1 test call** (`tests/test_punch_feed_alv440.py:115`).

4. **Pushing to `main` turns this on for every tenant at once, but counsel has not answered (Q-C1).** 01c says "do not switch it on for a customer until counsel answers or Surbhi accepts in writing". The spec says there is no setting and no switch (spec section 17). Those two cannot both hold. **Decision D-3 below.**

5. **Slice 191 is changing the same files right now.** It is **29 commits ahead** of `origin/dev` and edits `portal.js` (93 lines, in the `acPf*` and `acHeldForm` blocks), `panels.css` (5 lines), `hooks.py` and `scripts/run_dom_tests.js`. It raises `EXPECTED_BROWSER_TESTS` from 72 to 73. I will raise it too, so the two will collide on that one line. Whoever lands second must make it 74. (proven by `git diff origin/dev...HEAD` in the 191 worktree)

6. **The spec's own rule says "scope stays in the database, never an id list" (`nfr-budget.md` section 2), and my design reads candidate ids into Python.** Section 6 states the exact deviation, why, and the fallback.

---

## 2. Decisions I need from her (each has a default; none blocks reading this)

| # | Question | Why it matters | My recommendation / default |
|---|---|---|---|
| **D-1** | The live Home does not use `get_home` (bad news 1). Build on the live Home instead: the card in `home.html`, the code as its own block in `portal.js`, **one new whitelisted function in a new file**, and the own line carried as one extra key in `get_employee_dashboard` (a call every Home load already makes)? Nothing in `get_home`, `HOME_KEYS` or `next-home.js` changes. | Her R9 decision said "inside `get_home`". Its **intent** (no second round trip for employees) is kept; its **place** cannot be. Without a yes I cannot honour it literally. | **Yes.** Other choices: (b) a separate call for every employee (the option she rejected), (c) drop the own line, (d) build on the preview page (nobody sees it). |
| **D-2** | Phones: build the shorter hero (370 px down to about 128 px) on the **live** hero in `home.html` and `panels.css`. | Same reason: the approved design measured the live hero's CSS; I must edit the live hero. Not a design change. | **Yes.** No answer needed unless she objects. |
| **D-3** | **Ship with no switch (as the spec says) and she accepts the Q-C1 risk in writing before `main`,** or add one small per-company "show this tile" setting that ships **off**? | Without a switch, `main` = live at DTC, Grace and every tenant on the same day. A setting is a new DocType field, a migrate, and a test set. It is also what slice 177 did ("ships off"). | **Default: no switch, as specified.** I am flagging that "do not switch on" is then only a process promise, not a control. Her call; I will build to the spec unless told. |
| **D-4** | Hindi: ship the **machine-drafted Hindi** lines in `hi.csv` (AC-41 says the Hindi draft is drawn when the user's language is Hindi) or keep English only until a native check (spec section 18 "Hindi" row)? The two rules disagree. | Hindi users would read unreviewed text about being absent. | **English only; Hindi rows added after the native check.** AC-41's Hindi half is then deferred. Tests cover "every string goes through the translation route" now. |

Also for her (small): the tap on a name opens an **existing** screen. I did not find a ready "open this person" link for the manager's fix-the-day screen or HR's month (spec AC-38 marks it unverified). The Time page does pick one person through `acState.employee` (`portal.js:5849-5880`). I will reuse that and add **no** new route. If that is not enough, I stop and ask. (inferred; not run)

---

## 3. What she sees: plain steps and one worked example

**The steps (no code names).**

```mermaid
flowchart TD
  A[Ritu opens Home] --> B{Is Ritu a manager with a team, or HR?}
  B -- No --> C[Nothing extra is asked. Home as today]
  B -- Yes --> D[Home asks once: who in my group has been absent 7 or more working days with no leave application?]
  D --> E{Did the check finish properly?}
  E -- No --> F[Card says: Could not check. This is not an all-clear. Try again]
  E -- Yes --> G{Is anyone on a list?}
  G -- No, and Ritu is a manager --> H[Nothing drawn. Home as today]
  G -- No, and this is HR --> I[Card says: No one. Checked up to yesterday]
  G -- Yes --> J[Card above Pending for you: list in a row, list this month, first 3 names each, See all]
  J --> K[Ritu taps a name: the screen she already uses to fix a day opens]
  K --> L{What happens next}
  L -- Day was wrong and gets fixed --> M[Next time Home opens, the name is gone]
  L -- Anil files a leave application --> M
  L -- Anil comes back to work --> N[Leaves the in-a-row list at once. Stays on the this-month list until month end]
  L -- Nobody does anything --> O[Name stays. No email, no bell, no pay change]
```

**The worked example (made-up people, today is Wed 16 Dec, Mon to Sat working, Sunday off).**

1. **Anil Kumar** was marked absent Tue 8 to Sat 12, and Mon 14 and Tue 15 Dec. Sunday 13th is his weekly off, so it neither counts nor breaks the run. He has no punch and no leave application. That is **7 working days in a row**.
2. **Ritu**, his manager, opens Home on her phone. The short check-in panel leaves room. Above "Pending for you" she reads: *Absent without leave. Up to Tue 15 Dec. In a row: Anil Kumar, 7 working days, 8 to 15 Dec. This month: Suresh Patel, 8 working days.* She taps Anil. The day-fix screen she already knows opens.
3. **Anil** opens his own Home and reads: *You were marked absent 7 working days (8 to 15 Dec). No leave application on record. If you were on leave, apply here.* He is told by the system first.
4. Anil says he was ill. He files a leave application. It is still waiting for approval, and that is enough. On Home's next open he is gone from Ritu's list and from his own line.
5. **Meena Rao** (7 absent, 4 covered by approved leave) and **Kavita Das** (7 absent, punches on 5) never appear. A wrong name is worse than a missing one.
6. **Neha** (HR) sees the same card for her whole company, with the store on each row. If nobody qualifies she sees "No one... Checked up to Tue 15 Dec", so she knows the check ran.
7. A **CXO** sees no card. A **colleague** of Anil sees nothing about him.

**The same thing for engineers (not for her; code names).**

```mermaid
flowchart LR
  subgraph Browser[portal.js, Home panel]
    R[loadPortalContext sets window._roles] --> H{is_manager or is_hr, and not is_system_manager?}
    H -- yes --> T[awLoad: gpFetch POST absent_without_leave with which, start]
    D[get_employee_dashboard answer] --> L[own line: key absent_line]
  end
  T --> S[absent_without_leave.py whitelisted]
  S --> G[guards: not Guest, Active Employee, not SM/Administrator, manager has reports or HR has permitted_companies]
  G --> Q[one shared function: lists_for scope_condition]
  Q --> C1[candidates: Employee scope subquery + at least 7 submitted Absent rows in window]
  C1 --> C2[bulk reads: Attendance, Checkin days, Leave Application, Attendance Request, Holiday List map, data_review._doubtful_days with start]
  C2 --> W[per person day walk: SKIP / BREAK / COUNTED, then list A and B]
  W --> S
  D2[hr_api.get_employee_dashboard] --> Q2[same function, scope = caller only, stops after 1 statement under 7 rows]
  Q2 --> D
```

---

## 4. Rung of the ladder, and why each cheaper rung is rejected

**Rung 4: new code.** One new whitelisted function (new file), one card and sheet block in `portal.js`, one card in `home.html`, a few CSS rules, one extra key in `get_employee_dashboard`, one optional argument in `_doubtful_days`. No new DocType, field, setting, job, cache or index.

| Rung | Verdict |
|---|---|
| 1 Already there | No. `attendance_analytics.py` counts Absent days with no run length and no leave test. `held_team.bulk_days` lists a manager's reports' Absent days with no run and no leave test (spec section 2, read by the analyst; I re-read neither in full). Neither answers "7 in a row, no leave". |
| 2 Configuration | No. No setting in Frappe HR gives "7 in a row with no leave". |
| 3 Customisation (Custom Field, Property Setter, doc_event) | No. A doc_event would store a result; stored results go stale at every reprocess (OPS-1; `hooks.py:237-266` has four Attendance events). |
| 5 New DocType | Not needed. Nothing is stored. |
| 6 New app | No. |

**Where each part lives (live Home, per D-1).**

| Part | File | Change |
|---|---|---|
| The two lists, both scopes, the own-line maths | **new** `alvoraa_portal/alvoraa_portal/absent_without_leave.py` (name is mine to choose; no file of that name exists, `ls | grep` found none) | One whitelisted function `absent_without_leave(which=None, start=0)`; one plain function `own_line()`; one shared internal function both call. The function's second argument is named `which`, not `list`, because `list` would hide Python's own `list` inside it. 01c SEC-4 names it `list`: **the security engineer should nod to the rename**, it carries the same two values |
| Own line | `hr_api.py` `get_employee_dashboard` (line 420) | One new key `absent_line`, built through a try/except so a failure draws no line and breaks nothing else. **0** new `ignore_permissions` |
| Optional start day | `data_review.py` `_doubtful_days` (line 419) | One new keyword `start=None`; when `None` it keeps today's 35 days. 1 production caller and 1 test caller, grepped above |
| Card markup | `templates/includes/ess/parts/home.html` | A new `<section>` before `home-pending-card`, hidden until the answer arrives. Balanced tags, so the pinned depth for `home.html` stays 0 |
| Card and sheet code | `public/js/ess/portal.js` | An own block with prefix `aw`, as slice 189 did with `jn` (`portal.js:12100-12130`). Reuses `hmOpenSheet`, `hmEl`, `hmChip`, `esc`, `drT`, `gpFetch`. No new `position:fixed` element |
| Phone hero | `home.html`, `public/css/ess/panels.css` (hero rules at lines 35-50 and 367-368) | CSS at 768 px and below, plus a "Today" control |
| Tests and the pinned lists | section 8 | |
| `get_home`, `HOME_KEYS`, `_card`, `next-home.js`, `get_portal_context`, `inbox_api`, `hooks.py`, `deploy/` | **not touched** | The preview page does **not** get the tile. If she wants the preview kept in step, that is a separate decision |

**Impact on callers I would change (grep counts, proven).**

| Function | Callers | What happens |
|---|---|---|
| `hr_api.get_employee_dashboard` (adds a key) | Python: **11 lines in 5 test/measure files** under `alvoraa_portal/` (`test_leave_ledger_035`, `measure_076`, `test_numbers_match_035`, `test_payslips_payload_043`, `test_home_holidays_035`). JS: **1** (`portal.js:12861`). **20 DOM test files** stub it, and `scripts/browser_check_home_076.js` stubs it. `hrms.pms.api.get_employee_dashboard` is a different function | Additive key. None of the Python tests was read for a whole-dict compare: **not checked**; whole suite runs will show it. JS tolerates an absent key |
| `data_review._doubtful_days` (adds an optional keyword) | 1 production, 1 test | Default unchanged |
| `home_api.get_home`, `HOME_KEYS` | **unchanged** | `HOME_KEYS` is read by `test_home_api_042.py` at 2 places and one comment in `next_panels_test.js`; none moves |
| `permitted_employee_filters`, `permitted_companies`, `held_team._team`, `_scope_filters`, `leave_rules`, `rule_set_for` | **read only** | `permitted_employee_filters(` has **33** non-test call sites; I add none to the "changed" list. I do **not** use `_scope_filters` (its third branch returns peers, `home_api.py:398-404`) and do **not** use `held_team._team` (it returns nobody when the tenant's "manager on behalf" switch is "0", `held_team.py:49`). The manager scope is the direct-report condition on Employee itself |

---

## 5. Cross-module reach, personas, HRMS domains

| App | Reach |
|---|---|
| `alvoraa_portal` | The only app with code changes: 1 new `.py`, `hr_api.py` (+1 key), `data_review.py` (+1 optional keyword), `portal.js`, `home.html`, `panels.css`, one new DOM test file, `run_dom_tests.js`, new Python tests, translation files |
| `hrms` | Read only: Attendance, Leave Application, Attendance Request, Employee Checkin, Holiday List Assignment (`hrms/hrms/utils/holiday_list.py:96-137,142-161`), `access.py` |
| `erpnext` | Read only: Employee. The Employee DocType file is not in this worktree (bench-only): `date_of_joining`, `reports_to`, `branch`, `status` are read as `home_api.py:110-121` and `_employee_for` use them; **`relieving_date`'s definition is not opened here, but `hrms/.../people_fields.py:162` and `advance_change.py:236` read it, so the field exists** (inferred) |
| `alvoraa_goals`, `alvox_compensation` | **None.** Not read, not written |
| `frappe` | Read only: User Permission through `permitted_companies()` |

**Personas.**

| Persona | What changes |
|---|---|
| **Line manager (Ritu)** | New card, direct reports only, above Pending for you. A short phone hero. One extra call per Home open |
| **HR Manager (Neha)** | Same card for permitted companies (store HR: their branches, no no-branch people). Never sees her own row. "No one" card when clear |
| **CXO** | **No tile.** One refusal if the call is made by hand. No change to what they have |
| **Employee / absent employee (Anil)** | Nothing unless on a list; then one calm line about himself |
| **A colleague, a peer, a manager of another team, Guest** | Nothing. Refused by the server |
| **Leaver with a live login** | Refused |

**HRMS domains.** Attendance (read), Leaves (read: the Open/Approved test), Org structure (reporting line, branch, holiday list). **Payroll is not touched and the function never calls pay code.** Appraisals, goals, compensation, loans: not touched.

---

## 6. The approach, step by step

**One shared function** `lists_for(scope)`; the tile and the own line both call it (PRIV-2). Steps (spec section 8 is the rule; I do not restate every row):

1. **Who is in scope, as a database condition, never a list sent from the browser.**
   - Manager: `Employee.reports_to = caller AND status = Active` (direct reports only).
   - HR: `permitted_employee_filters()` + `status = Active`, caller's own row excluded. Manager who is also HR: HR scope only (Q-B6 default).
   - Own line: `name = caller`.
   - Drop agency staff (`employment_agency` set) **only if the field exists** (`org_label.py:29,44` checks `has_field` first; I copy that).
2. **Narrow in the database:** employees in scope with **at least 7 submitted Absent rows** in the window. This is a safe superset: every counted day is one of those rows, so nobody who belongs on a list is lost. For the own line this is the first statement, and the function **stops there** if the count is under 7.
3. **Bulk reads for the candidates only, one statement per source, never one per person:** their Attendance rows for the window (with `alvoraa_branch`), their Employee Checkin **days** (grouped in SQL by employee and shift day, `shift_start` date if set else `time` date, as `payroll_rules_apply.shift_day` does, `payroll_rules_apply.py:638-645`; the window is widened by a day each way for night shifts), their Open/Approved Leave Applications with `docstatus < 2`, their open Attendance Requests, the Holiday List map (`get_assigned_holiday_lists_to_employee_and_company`, one query), the Holiday rows for those lists, and the doubtful branch days (per company, with the new `start`).
4. **Walk each candidate's days in Python** with the ordered day classes of spec section 8 (SKIP / BREAK / COUNTED). A plain ordered list in one function; no rules engine.
5. **Lists:** A = run still going at yesterday with 7 or more counted days; B = not on A and 7 or more counted days this month. Order: days descending, then name. Page 25. Home asks for the first 3 of each.
6. **Answer:** only the allow-list keys (`checked_up_to`, `a`, `b`, each `total/rows/error`, each row id, name, days, A's `first/last`, HR's `branch` and `company` where more than one). `Cache-Control: no-store` set on the response with `frappe.local.response_headers.set(...)`, the same call `advance_loans.py:388` and `data_review.py:1171` already use. POST only (`gpFetch` posts when it is given an arguments object; I pass `{}` at least).
7. **A failure raises.** The function has no `try` that returns an empty list. The page turns any non-refusal failure into the error card. A refusal (HTTP 403 `kind: "refused"`, `portal.js:113`) means "this person is not eligible" and draws **nothing**, which is correct because eligibility is decided by the server. Only a complete answer with `checked_up_to` and both lists can draw "No one".
8. **List A and B fail separately** (R2): each is computed in its own `try` and a failure sets `error: true` on that list only. The scope lookup is outside those `try`s: if it fails the whole call raises.

**Who calls it, on the live Home.** `loadPortalContext` already delivers `is_manager`, `is_hr`, `is_system_manager` (`portal.js:15507-15520`). When that answer lands, the tile call is made if `(is_manager || is_hr) && !is_system_manager`. That is the "flag" the spec wanted, **with no new field and no change to `get_portal_context`** (which is cached for an hour per user, `hr_api.py:326-331`). It is only a hint. The server checks again (SEC-1). **Subtract:** the spec's `tile` flag in `get_home` is deleted.

**The own line.** `get_employee_dashboard` already runs on every Home load for every employee. It gets one more key, `absent_line`, from `own_line()`; `portal.js` draws the line above Pending for you from it. A caller with fewer than 7 Absent rows in the window costs **one** statement.

**Timeouts.** `gpFetch` gives up at 15 s (`CALL_LIMIT_MS = 15000`, `portal.js:14`; her design says 10 s). My block races its own 10 s timer, so the error card shows at 10 s and a late answer is ignored. Try again is single-flight (a flag). The method name must not start with a "write" verb, or `gpFetch` drops its timeout (`WRITE_CALL`, `portal.js:21926`); `absent_without_leave` does not match (read, not run).

**Back after logout (SEC-8).** On `pagehide` the card and sheet are emptied. On `pageshow` with `persisted` they are emptied and the call is made again (the server then refuses). No `localStorage` or `sessionStorage` key. **Real-phone test before dev** (AC-52).

**The card on a laptop.** `.home-grid` is two columns at 1024 px and up (`panels.css:660-663`). A card placed before Pending would land in column 1 beside it, not above it as the prototype draws. And `homeReflow` **removes** `hm-span2` from every card on every pass (`portal.js:9314-9318`), so I cannot reuse that class to make the tile full-width. I add a class of my own (full row) so the prototype's "tile above Pending" is what is built. (proven by reading both)

**The phone hero.** At 768 px and below: one status line, a "Today" control, one full-width 52 px Check In button. The name, department, clock, marks and day strip stay in the page but behind "Today" (they are not deleted: `loadHome` writes into them by id, `portal.js:12801-12830`). Above 768 px nothing changes. **Not checked:** how the field-phone WebView (`ciHideForApp`) and the "My HR" view that hides Check In (slice 187 test) react; the DOM tests for those will show it.

**Strategy for the "ids in Python" deviation.** After step 2 the candidates are only people with 7 or more Absent rows, so they are a small subset in a normal month. In a bad month (a machine down, a branch absent) they could reach the headcount (about 600 at DTC; 1,000 by design). I pass them as an `IN (...)` list to the bulk reads. `nfr-budget.md` forbids this **for a scope list**, because 044 found a silently capped list. Mine is **uncapped, derived by the database, never from the browser, and chunked only above 1,000 ids** (one chunk for every real tenant). The statement count is the same at 20 and at 1,000 people (AC-55). Fallback if AC-56 misses 500 ms: make the bulk reads join to the narrowing subquery instead of an id list. That is a code change inside the function, not a new moving part.

---

## 7. Verdict on the seven non-functional dimensions

| Dimension | Verdict | Why (and what is still unmeasured) |
|---|---|---|
| **Performance** | **Degrades slightly, bounded** | One more call for managers and HR per Home open; one extra statement for every employee in the dashboard call (a single statement when under 7 Absent rows). Estimates only: p95 of the tile call at 600 people within 500 ms is **not measured** (AC-56); slow-4G Home within 2.5 s **not measured** (AC-57). Reads up to about 37,000 Attendance rows for HR at DTC (spec estimate) |
| **Security** | **Degrades the surface, controls designed to hold** | A new endpoint that names people. SEC-1 to SEC-10 and the abuse cases are met in section 10. Server refuses by role, scope is in the database, no scope argument is read, the answer is allow-listed, `no-store`, no browser storage |
| **Reliability** | **Neutral** | The tile cannot break Home (its own call and its own error card). "Could not check" never reads as "No one". The own line sits inside one `try`, so a failure cannot break the dashboard call. Risk: if auto-attendance writes yesterday's rows late, a name can be missing in the morning (Q-B2, her yes: errs towards naming nobody) |
| **Scalability** | **Neutral, to be proven** | Statement count flat for 20 and 1,000 people; HR with several companies adds a fixed number per company (the doubtful-day rule is per company). Month-end and a branch-wide bad day are the load case: AC-56 uses a 600-person fixture with a bad day |
| **Maintainability** | **Degrades slightly** | `portal.js` grows by one block (about a few hundred lines, estimate); one new Python file; the rule order lives in one function with a test per rule. Reuses `hmOpenSheet`, `esc`, `drT`, the bulk holiday reader and the doubtful-day rule instead of copying them |
| **Data integrity** | **Neutral** | Read only. Nothing stored, so no stale copy and no invalidation to define. Stale only for as long as the page stays open (next load or Try again refreshes it). The function cannot write: a test patches the write path and asserts it is never hit (AC-29) |
| **Compliance / privacy** | **Degrades visibility, accuracy rules added; two gaps unchanged** | Managers and HR see names on first view. The person sees the same line (one-way rule). Accuracy: every doubtful-day rule plus Step 0. **Not met, same as Home today:** DPDP Rule 6(1)(c) logs of access. **Open:** counsel's answer Q-C1 and my D-3 |

---

## 8. Test plan

### New tests (each seen to fail with its rule removed; commit first, then break and restore)

| File | What it proves | Spec ACs |
|---|---|---|
| `tests/test_absent_194_rules.py` | One fixture per counting rule and a break-test for each: the Anil run across a Sunday, own holiday list, any punch (including set-aside and a night-shift punch at 00:30), Held, present-type days, Open/Approved/Rejected/Cancelled/`docstatus 2` leave, open request, doubtful branch day (needs a branch of at least `minimum` people), before joining and after leaving, today excluded, came back, list B once and month turn, 6 vs 7, agency off (with and without the field), a missing, draft or cancelled row, order and totals, window bound, fix shows on the next call, read-only | AC-11 to 29 |
| `tests/test_absent_194_access.py` | Refusals: plain employee, Guest, Vendor User, peer, CXO, Administrator, leaver, HR with no employee record, no-reports manager. Scope: direct reports only, change of manager, HR company and store branch, own row hidden, manager who is also HR. Arguments ignored. Paging cannot widen. Allow-list keys. Error card path: query made to throw. One list fails alone. Error Log row holds no name. `no-store`, POST, no notification created, nothing stored | AC-1 to 10, 33, 34, 50, 54, 49, 61 |
| `tests/test_absent_194_own_line_and_budget.py` | `get_employee_dashboard` carries `absent_line` for the caller only and no other name; line equals the manager's row; "Ask HR" rule at a rule-set company (`rule_set_for`, `LWP_MONTH_LIMIT = 5`); statement count the same at 20 and 1,000 people; the own-line work is 1 statement under 7 rows. Timing is a recorded measurement, not an assertion | AC-42 to 45, 55 |
| `alvoraa_portal/tests/portal_absent_194_test.js` | Card content, "See all" and paging, "How counted", error and timeout and single retry, early-month wording, empty HR and empty manager, name with markup is text, no storage, clear on `pagehide`, refused draws nothing, own line wordings, "Today" control on the phone hero, no forbidden words | AC-30 to 41, 46, 51, 53 |
| Registry row in `test_frame_endpoint_registry_034.py` | Add the new file to `MODULES` and one `ENDPOINT_REGISTRY` row (Guest, persona, scope tests named above). This also puts the new file under the "no module-level state" and "no `ignore_permissions`" rules | spec AC-2, SEC-1 |

New tests move CI's group cuts (`scripts/ci_test_part.py`); an untimed new file counts as the median. Run the whole thing the way CI does.

### Existing tests and pinned lists this slice touches (the slice-189 lesson: run every one locally)

| Gate | Where | Why it can go red | Action |
|---|---|---|---|
| `EXPECTED_BROWSER_TESTS` | `scripts/run_dom_tests.js:268` (72 now) and `RUN` (line 56) | One new JS test file. **Slice 191 also moves it to 73** | Register my file; set to 73, and **74 if 191 lands first**. Say so in the commit |
| ENDPOINT_REGISTRY and `MODULES` | `tests/test_frame_endpoint_registry_034.py` | New whitelisted file | Add it, with a row |
| `ignore_permissions` ceilings | `tests/test_portal_security_010.py` `CEILINGS` (line 731); counts the word in each named file | `hr_api.py` and `data_review.py` have ceilings; I add **0** to either. The new file has no ceiling and holds none (it reads with the query builder, as `_presence_counts` does, `home_api.py:408-454`) | Run it; no number moves |
| Browser call arguments | `tests/test_browser_call_args_045.py` | Reads `public/js/ess/*.js`, matches each call's argument names to the Python signature, and fails if a named endpoint has no recognised call site | Write the call as `gpFetch("alvoraa_portal.absent_without_leave.absent_without_leave", {which:…, start:…})` so it is read. Python parameters `which`, `start` |
| Call paths and API paths | `tests/test_portal_call_paths` and CI step `scripts/check_api_paths.py --max 0` | The new method path must resolve and be whitelisted | Run both |
| Scope trap | CI step `scripts/check_scope_traps.py` (`dict(permitted_employee_filters(...), name=...)` and `{**...}`) | I combine the HR scope with `status` and "not my row" | Use list conditions as `_filter_list` does; **never** `dict(...)` or `{**...}`. Run the script; the Mac's Python 3.9 cannot parse some hrms files, so run it in a container with a newer Python (memory: ci-traps) |
| Budgets | `tests/test_inbox_parts_042.py` `BUDGET = 25`, `tests/test_approvals_099.py` `PAGE_BUDGET = 65` | The tile is not in the Inbox, the bell or `get_nav_counts` | Must pass with **no number raised** |
| Home payload | `tests/test_home_api_042.py` (2 `HOME_KEYS` checks), `test_no_repeat_queries_044.py`, `test_scale_flatness_044.py` | `get_home` is untouched | Run; should be unchanged |
| Inbox part order | `tests/test_home_076.py` (pins `inbox_api.PARTS`) | No part added | Run |
| Dashboard callers | `test_leave_ledger_035`, `test_numbers_match_035`, `test_payslips_payload_043`, `test_home_holidays_035`, `measure_076` | An extra key | Run |
| DOM tests that boot Home | 20 files stub `get_employee_dashboard`; those with managers or HR (for example `portal_home_076_test.js`, `portal_joiners_189_test.js`, `portal_my_hr_187_test.js`, `portal_approvals_099_test.js`) will now make the tile call. **The harness answers an unstubbed method with `{}`**, and `{}` is an incomplete answer, so my block would draw the error card there | Run all of the DOM runner; fix stubs only where a test genuinely sees the card. Make "an incomplete answer is an error card" deliberate, not a surprise |
| Static portal checks | `check_design_system.py` (limits on colours, radii, shadows, emoji), `check_portal_handlers.js`, `check_portal_trays.js --static` (`INVENTORY` of `position:fixed`), `check_undefined_js.js`, `check_tag_balance.py` (`PINNED_DEPTH`, `home.html` = 0), the "deploy checks every file the portal loads" step, `check_app_integrity.py`, `ruff check` | New CSS, a new section, a new global function | Use design tokens only (no new hand-typed radius or colour: the limit was hit in slice 096). Reuse the existing sheet, so no new fixed element. No new static file |
| Hero | `portal_home_076_test.js`, `scripts/browser_check_home_076.js`, `check_day_widget.js` and the 187 "My HR" test all read the check-in hero ids | The hero markup moves behind "Today" | Keep every id; run all four |
| Slice 194's own other lists | `test_desk_tiles_alv480` (Desk sidebar), `test_portal_split_034` (static files) | No DocType and no static file is added, so neither moves | Run |
| Python 3.14 / CI order | all CI groups, on an empty site, with `mute_emails 1` | memory: slice 188 and 189 | Run every group before I ask to push; do not trust "own tests plus neighbours" |

### Measurements the build must record (spec AC-47, 52, 56 to 60)

First-screen heights on the **live** Home at 390, 360 and 1440 (not the prototype's drawn numbers); real-phone Back-after-logout; p95 at 600 people on the local stack, then dev read-only (needs her word); slow-4G Home time; calls per Home open before and after; `portal.js` raw and gzipped size before and after; Step 0 counts and the hand check.

---

## 9. Build order, with Step 0 inside it

Thin vertical slice: the function first, then the manager card, then the rest.

| # | Step | Stops if |
|---|---|---|
| 0 | Fetch `origin/dev` again; read what came in; confirm nothing in the files I touch moved. Claim a row on the work board (**the board's newest rows are Dec 11 to 19; it has no 190, 191 or 194 row, so it is not trustworthy as the only check**; I compared 4 worktrees by `git diff`, out of the 163 listed) | Someone changed the same lines |
| 1 | Local stack (below) | Memory or the stack cannot start |
| 2 | **The function and its rule tests only.** No UI. Tests first for every counting rule, each seen to fail | A rule cannot be tested |
| 3 | **Step 0 (read-only count on a copy).** Run the function on a copy of a tenant. Record counts per list and per tenant (no names) and hand-check 30 names against punches and leave. If nobody on any tenant reaches 7, say so and mark every control "not proven on real data". **Stop the slice** if more than 3 of 30 are wrong | Result is 0, or more than 3 wrong |
| 4 | Whitelisted method, guards, allow-list, headers, failure paths | |
| 5 | Manager card, sheets, error and loading states, tap-through (existing screens only) | |
| 6 | HR card and empty state; own line through the dashboard | |
| 7 | Hero on phones | |
| 8 | Whole CI, locally; measurements; `03-implementation-notes.md` | |

**Step 0 data source (needs her).** What I know: a restore of any Alvoraa backup works only with the workaround in memory (`gzip -dc … | grep -v NOTE_VERBOSITY | mariadb …`, run from the backend container). I found no DTC or Grace copy locally (section 1, point 2). Options: (a) restore a tenant dump she names into my own database, read only; (b) run the same read-only query on dev. (b) needs the code on dev, which is her word, so I prefer (a). **PPJ is a demo and cannot prove anything about real attendance** (memory). Until she names a source I do steps 2 and 4 to 8 and mark step 3 "blocked, waiting for a copy". The spec calls Step 0 the real gate before `main`.

**Local stack for the build.**
- **Not `a189-bench`.** I read its mounts: it mounts the **189** worktree (`/host_mnt/Users/mac/hr-app/.claude/worktrees/189-joiner-joined-handover/...`) and the `a176-sites` volume. I cannot make it run mine without recreating a container that is not mine, and parallel-work.md forbids touching other sessions' containers. It would run 189's code, not 194's.
- **Not** `hrlocal-*` (shared), `alv642-*`, `vid100-*`, `e2e603-*`, `a176-*` (`a176-bench` is stopped on purpose; `a176-db` and `a176-redis` are still up and belong to that stack). **Not** `190-*`, `a187*`, `a188*`, `a191*`, `a182*`: none is mine.
- **Create my own: `a194-bench`, `a194-db`, `a194-redis`, own sites volume `a194-sites`, site `test_site`,** modelled on what `docker inspect a191-bench` shows: image `ghcr.io/surbhigoyal7381-agent/alvoraa-app:dev-52f54cf` (a191's tag; **I will check the tag against what the 194 branch needs**), `mariadb:10.8`, its own redis, the three app folders (`alvoraa_goals`, `alvoraa_portal`, `hrms`) bind-mounted from **this** worktree. I found no script in the repo that builds these stacks (grep of `a189|a191|a187` outside `docs/slices` found one unrelated script), so the exact `docker run` lines are **not found**; I will read them from `docker inspect a191-bench` at build time. Starting these containers is a local action I will list for her before running.
- **Memory warning (proven by `docker ps` today):** about 8 stacks are running (`a191`, `190`, `a187`, `a187t`, `a188`, `a189`, `a182`, `hrlocal`, plus `a176-db/redis`). `parallel-work.md` section 9 says about 8 stacks exhaust the machine. Slices 188 and 189 are on dev, so those two may be finished, but I will **not** stop them; she should ask their owners. If memory is short, I stop and say so.
- Safety checks before any `rm`: this repo's worktrees are bind-mounted into benches. I will read what a path is before deleting anything.

---

## 10. How each SEC, PRIV and OPS/R requirement will be met

"Test" names are in section 8. IDs are from 01c and 07.

| ID | How it is met | Where |
|---|---|---|
| SEC-1 | Whitelisted, no `allow_guest`; explicit Guest refusal; refusal is a `frappe.PermissionError`, not an empty list. Caller must be manager with 1+ Active reports, or HR by `permitted_companies()` and not System Manager. Browser hint is advisory | new file |
| SEC-2 | Never `_scope_filters`. Manager: `reports_to = caller` condition. HR: `permitted_employee_filters()` as list conditions. No peers branch exists in the code | new file |
| SEC-3 | System Manager or Administrator refused; the browser does not call (`!is_system_manager`) | new file; `portal.js` |
| SEC-4 | Only `which` and `start` are parameters; Frappe drops undeclared ones (`frappe.get_newargs`, as the 045 test documents). Anything but `a`, `b`, absent is refused | new file |
| SEC-5 | Page size 25 fixed on the server; `start` coerced; past the end gives an empty page with the same total | new file |
| SEC-6 | Active Employee behind the login, read as `_me`/`_employee_for` do; listed people Active only | new file |
| SEC-7 | Nothing stored; `no-store`; POST; no URL data; no browser storage | new file; `portal.js` |
| SEC-8 | `pagehide` empties; `pageshow` persisted re-asks; real-phone test before dev | `portal.js`; manual record |
| SEC-9 | Every name, branch, company through `esc` | `portal.js` |
| SEC-10 | No default and no swallow in the new function; error card; "No one" only from a complete answer; `frappe.log_error` carries a card title and traceback only | new file; `portal.js` |
| PRIV-1 | Row and answer keys equal a fixed list; a test fails if one is added | new file; test |
| PRIV-2 | One shared function for tile and own line | new file; `hr_api.py` |
| PRIV-3 | Anyone on a list sees the line (dashboard key); anyone not does not | `hr_api.py`; `portal.js` |
| PRIV-4 | Spec section 8 day classes, one test per rule, plus the doubtful-day rule through `_doubtful_days` with the new `start` | new file; `data_review.py` |
| PRIV-5 | Agency staff off both lists and get no own line; checks the field exists | new file |
| PRIV-6 | Step 0 (section 9) | recorded check |
| PRIV-7 | Word-list test; the "How counted" sheet; no "AWOL", no red | `portal.js`; test |
| OPS-1 live compute, nothing stored | Section 4 and AC-49 test | all |
| OPS-2 | Not adopted (her Q7 yes: names on the tile) | — |
| OPS-3 / R3 flat statements | Candidates narrowed in the database, one read per source, count asserted at 20 and 1,000 | test |
| OPS-4 / R4 time | Measured on 600 people before any index; index `(attendance_date, status)` only if the number misses, with a migrate rehearsal | measurement |
| OPS-5 / R5 not in Inbox, bell, nav counts | Own endpoint, no `PARTS` entry; budget tests unchanged | tests |
| OPS-6 | The rule is settled in spec section 8 | spec |
| OPS-7 | No job unless AC-56 fails; then this document reopens | — |
| OPS-8 / R1 / R2 | No default; per-list errors; the error-card test | new file; `portal.js` |
| OPS-9 / R16 | 10 s own timer, single-flight Try again | `portal.js` |
| OPS-10 / R9, OPS-15 / R7 | **Re-mapped by D-1:** the own line is a key in `get_employee_dashboard`, caller's own facts only; the first paint holds no other person's name because the tile is a separate call | `hr_api.py` |
| OPS-11 / R6 | **Re-mapped:** the page's role hint plus the server refusal; employees make zero tile calls | `portal.js` |
| OPS-12 / R18 | **Re-mapped:** the code lives in `portal.js` (the live page's one script), not a new file and not `next-home.js`. Size before and after recorded | `portal.js` |
| OPS-13 / R12, OPS-14 / R15 | `no-store`; POST; `pagehide` and `pageshow` | new file; `portal.js` |
| OPS-16 / R19 | Slow 4G, 360 px, local stack | measurement |
| R8 | Scope in the database from the session; agency off; no company or employee argument | new file |
| R10 | No `allow_guest` | new file |
| R11 | No name or id in a URL, log line or job; Error Log row test | new file; test |
| R13 | `esc` | `portal.js` |
| R14 | Allow-list test | test |
| R17 | At most one call per Home open, one per Try again, one per "Show 25 more"; calls counted before and after | measurement |
| R20 | `git diff --stat origin/dev` must show none of `deploy/nginx.conf`, `deploy/compose/*.yml`, the Dockerfile or the pin files | diff check |
| Monitoring after release | One week of Error Log reads; no alert | release plan |

---

## 11. Parallel-work check

| File | Who else is in it (proven by `git diff origin/dev...HEAD` in each worktree) | Plan |
|---|---|---|
| `public/js/ess/portal.js` | **Slice 191**: 93 lines in the `acPf*`/`acHeldForm` regions. **189, 190, 188**: 0 commits ahead of `origin/dev`. My edits: one new block `aw*`, one small edit in `loadHome`/`loadPortalContext`, one in the dashboard handler | **Split.** My block is separate and has its own prefix. Rebase on `origin/dev` before every commit; re-read 191's hunks if it lands first. The other 159 worktrees I did not compare: **not checked** |
| `scripts/run_dom_tests.js` | **Slice 191** adds a file and sets the count to 73 | **Sequence.** Final count = 72 + every new file that has landed. If 191 lands first I set 74 |
| `public/css/ess/panels.css` | **191**: 5 lines | Split; my rules are a new block at the end of the home section plus the hero media rule |
| `templates/includes/ess/parts/home.html` | none found | Own edit |
| `hr_api.py` | none found in the four worktrees; shared and hot (`parallel-work.md` section 6: "add a new function rather than change a signature") | I add a key, not a signature |
| `data_review.py`, `held_team.py` | none found | `held_team.py` is read only |
| `tests/test_frame_endpoint_registry_034.py` | none found | One tuple entry, one row |
| `hooks.py`, `patches.txt`, DocType JSON, `deploy/` | **not touched** | — |

Work board row to add when she approves: "194 absent-without-leave tile | `.claude/worktrees/194-absent-without-leave-tile` · `slice/194-absent-without-leave-tile` | new `absent_without_leave.py`, `hr_api.py` (get_employee_dashboard +1 key), `data_review.py` (`_doubtful_days` +1 keyword), `portal.js` (aw block), `home.html`, `panels.css`, `run_dom_tests.js`, tests | own stack a194-* | …". The board lives in the main checkout and is git-ignored; I did not edit it (I was told to write one file).

---

## 12. Risks and what I am not claiming

- **Biggest:** the tile names real people. Step 0 on real data is the control; until it runs, every counting rule is proven on fixtures only.
- **Duplicate Attendance rows for one day** (spec section 10): not checked. The rule order (a non-Absent row breaks) errs towards naming nobody.
- **Holiday data:** the bulk reader uses Holiday List Assignment. I did not check whether DTC, Grace or PPJ still rely on the older `Employee.holiday_list` field (`_employee_for` selects it, `attendance_correction.py:293-295`). If a tenant has no assignment, "no off days" means a weekly off with an Absent row would count. Step 0 reads both and reports how many candidates have no assignment.
- **The field-phone WebView and slice 187's "My HR" view** share the hero. Not checked.
- **Indexes on Employee Checkin and Leave Application for the bulk reads:** not checked (07 also lists this). The 500 ms measurement decides.
- **Hindi:** D-4.
- **200% text zoom and dark theme:** the spec lists both as accepted gaps. I will check them by eye on the live page and say what I saw.
- **`01c` and spec say "I disagree with nothing"; I disagree with two things above:** the surface (bad news 1) and the "no switch" vs "do not switch on" clash (D-3). In writing, as asked.

---

## 13. Subtract pass

Removed from my own first plan: a `tile` flag in `get_home` or `get_portal_context` (the page already has the roles); a new sheet component (reuse `hmOpenSheet`); a shared "day rules" helper module (one ordered list in one function); an Attendance index (only if the 500 ms number fails); a `Cache-Control` rule in nginx (set on the response); a second function for the own line (one shared function); a new CSS file; a per-company setting (D-3 default); next-home.js parity (not built); the Hindi lines (D-4). **Kept although tempting to cut:** the new `start` keyword on `_doubtful_days`, because without it the rule silently does not cover days 36 to 62; the registry row, because it puts the new file under the two whole-file rules for free. If any of these is not wanted, say so and I take it out.

---

## What I am waiting for

Her yes or change on **D-1, D-2, D-3, D-4**, and a **data source for Step 0**. Until then I open no file.

---

## Her decision on the strategy (21 Dec 2026)

Her words: "approve, go with your recommendations".

- **Strategy approved**, built on the live Home (D-1 yes) with the short hero on the live hero (D-2 yes).
- **D-3:** no switch. No push to `main` until counsel answers Q-C1 or she accepts the risk in writing (OPS-22).
- **D-4:** English only. Hindi rows are added after a native check.
- **Local stack:** own a194 stack approved.
- **Step 0:** a DTC backup restored read-only on the a194 stack. Which backup, and copying it off the server, still needs her explicit word (real employee data leaves the server). Until then the build uses made-up people only.
- **OPS-21:** ALV-720 (already on `origin/dev`) should be deployed on its own before slice 194 is pushed.
- **Step 0 on real data approved, 21 Dec 2026** ("yes"). The latest DTC production database dump was copied to a private folder on this Mac outside the repository, checksum matched. Database only: no private files, no site settings. It is restored read-only on the a194 stack with emails muted and no scheduler, and deleted after the check, on her word.
- **OPS-21 update:** dev already runs image dev-1869144, which includes ALV-720 (proven by `docker ps`). Production runs prod-d1f88de, which does not.

## Her decision after counsel answered (21 Dec 2026)

Her words: "yes to all three, go with your recommendations". Counsel's answers are in `09-counsel-answers.md`, part C.

- **D-3 is replaced.** The tile ships with a per-company setting, OFF by default. Switching it on shows a reminder to update the employee privacy notice, and records who and when. This adds a field and a migrate. The setting covers the tile, the See-all sheet and the employee's own line, checked on the server.
- **"This day is wrong" route.** The employee's own line leads to a simple way to tell HR a day is wrong, reusing the existing fix-a-day request if it fits.
- **Q-C1 is answered.** It no longer blocks `main`. Her word still does.

## Simplified scope approved (21 Dec 2026)

She asked "simplify what is proposed to be built", was shown the short version, and said "go ahead".

- One tick box per company, off by default, turns on the absent tile, and later "mark as left" (slice 197) too.
- The privacy-notice reminder is a sentence beside the tick box. No pop-up.
- Who changed it and when comes from the built-in change history. No new log.
- The employee's line links to the existing fix-a-day request, or says "Ask HR" where that cannot be used. No new form.
- Local build only. No push.
