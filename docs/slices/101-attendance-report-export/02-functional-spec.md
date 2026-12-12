---
slice: 101-attendance-report-export
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-08
status: draft for Surbhi, AMENDED 8 Dec 2026 after her spec-gate answers (Q-3, Q-5, Q-6, and Q-1 reversed). Recommendations only. Nothing is approved, built, pushed or deployed.
risk tier: 1 (a file of staff attendance leaves our controls; who may make it is a permission question). Strong engineer, independent review, separate security verification (usage-discipline §1).
inputs: 00-decisions.md (brief gate, design gate, requirements gate; the requirements gate REPLACES the brief gate's role list), 00-idea.md, 01-product-brief.md, 01b-ux-design.md, prototype-v1/index.html, 01c (SEC-1..12, PRIV-1..6), 07-devops-inputs.md §1-§3 (OPS-1..17), the requester's AR1 browser finding (ALV-619).
code read: `origin/dev` at 213da2b1 via `git show` (fetched 8 Dec 2026). The shared checkout is ~80 commits behind, so nothing below was read from the working tree. Function names are cited, never line numbers.
---

> **Renumbered 9 Dec 2026: this is slice 101, not 100.** Slice 100 was already taken by `100-employee-documents-and-visibility`, whose tests are the `test_slice_100_*` modules. Those tests do not belong to this feature; this feature's tests are named `test_attendance_export*`. The folder is `docs/slices/101-attendance-report-export` — "and-filters" was dropped on Surbhi's instruction because no new filter shipped here. The held-days filter and the branch group-by are **slice 102**.

# 101 · Functional spec: download the Attendance team view as a CSV, and fix the stuck filter (AR1)

## 0 · The short version

One person (an HR Manager, an HR User or a System Manager) presses one button on the Attendance Record team view. They get a CSV of exactly the days the screen's filters select. The rows come from the same server call the screen uses. The file is built in memory, sent in the reply, never saved on our side. A durable audit row is written before the file is built, and the export refuses if that row cannot be written. The held filter and the branch group-by are **slice 102** and are not in this spec.

**Rung: 4 (one new endpoint, in code), plus four small additions to the reply of an existing endpoint, plus one option in an existing Select, plus a screen change.** No new DocType, field, setting, patch, queue, job, file, dependency or app. Rungs 1-3 were rejected in section 3.

**Counts (amended 8 Dec):** 8 stories, 29 points (US-3 re-sized 3 to 5 for the central-login rule; my estimate), 86 acceptance criteria (AC-1 to AC-77 kept their numbers, AC-78 to AC-86 are new). Every one of the 12 SEC, 6 PRIV and 17 OPS items, every brief line, every prototype state and 29 persona scenarios (18 from the brief, 11 added) is traced in section 16. **Six items cannot be traced to a criterion and are named there (G-1 to G-6).** The file is now **17 columns** (amended 12 Dec 2026 by ALV-649, which added `Counted`; it was 16 from 8 Dec, 15 before).

### Amendments at the spec gate, 8 Dec 2026 (Surbhi's answers in `00-decisions.md`)

Read this block first. It changes the spec in four places and closes four questions. Where a section below still says the old thing, this block wins and the section has been edited to match.

| Her answer | What changed | Where |
|---|---|---|
| **Q-5: a central HR login must NOT get the download.** "Central" = `permitted_companies()` is empty. Rule: nobody downloads more than they can open person by person | The role gate has a **third check**. AC-12 reverses (central HR is now refused). AC-6, AC-10, AC-16, AC-19 edited. **New AC-78 to AC-81.** Risk R2 is closed by this decision. Release gate **G-R9** added | 6.2, 8, 9, 14, 15, 17 |
| **Q-1 reversed: keep the no-download sentence**, with her approved words | New AC-82. AC-47 edited. Section 13 row for the persona with no button edited | 7, 9, 13 |
| **Q-6: the file carries BOTH identifiers.** 16 columns | New columns 1 and 2 (6.4). AC-35, 36, 39, 40, 60 edited. **New AC-83 to AC-86** | 6.2, 6.4, 9 |
| **Q-3: all six departures accepted;** the prototype is being updated to match | Nothing in the spec changes. Section 13 and 16.3 now say the prototype carries them. "Pending Q-3" marks removed | 13, 16 |
| AR1 is **CONFIRMED** (reproduced in a browser as an HR Manager on the local bench, 8 Dec) | Wording that hedged it as code-read only is corrected | US-8, assumptions |

**Closed by these answers:** Q-1, Q-3, Q-5, Q-6. **Still open, unchanged:** Q-2, Q-4, Q-7 to Q-14. **New:** Q-15 (a side effect of Q-5 on the leaver-trap caller; section 17).

**Why the sentence matters (the reasoning, so it is not "tidied" away later).** A central HR login now sees the whole team screen and gets no button. A deliberate absence that looks like a fault is the same failure as ALV-619: a person sees something missing, cannot tell why, and either distrusts the screen or raises a ticket. On 8 Dec Surbhi reported the button as "not appearing" on the phone design, when it was working as drawn, because the replacement sentence was quiet grey text. So the sentence is not decoration. **Approved words, exactly: "Downloading is not available for a login that is not limited to a company. Ask your administrator."**

**What it costs, measured (the requester, `hrlocal-bench`, site `ppj.localhost`, 8 Dec 2026): ** 15 enabled accounts hold HR Manager, HR User or System Manager. **13 are unaffected** (company-restricted, they keep the button). **2 lose it:** `hr@ppj.dev.alvoraa.co` and `neha.kapoor@ppjewellers.demo`. **The risk shape:** on a tenant where company User Permissions were never set up, **every** HR account is "central" and every one is blocked. **Whether DTC is such a tenant is not checked.** It is release gate G-R9.

### Bad news first

1. **DevOps' recipe for the 15-second problem (OPS-10) would not work. I read `gpFetch` and it does the opposite.** It says to pass `{lostAnswerHandled: true}`. In `gpFetch` that flag is only read in the line that exempts a **write-named** call from the timeout: `if (WRITE_CALL.test(name) && !(opts && opts.lostAnswerHandled)) return call;`. For a method whose last name segment is not a write verb (`export_...`, `download_...`) the call **always** gets the 15-second timer, flag or no flag. The flag would do nothing. The fix in this spec uses what the code already offers: on a timeout, `gpFetch` rejects with `kind: "timeout"` and an `e.late` promise of the real answer; the button stays in its Working state and waits on `e.late`. That pattern is already used elsewhere in `portal.js`. It needs no change to `gpFetch`, `CALL_LIMIT_MS` or `WRITE_CALL`, so no other panel's timing moves (AC-57 to AC-62). **Both the DevOps and security agents wrote OPS-10 the same way; neither could have seen it without reading the flag's single use.**
2. **`01c` SEC-2 contradicts itself for central HR. RESOLVED by Surbhi's Q-5 answer, 8 Dec: central HR gets no download.** The contradiction was real: `01c` asked for "exported is a subset of `permitted_employees()` for every caller" and also said central HR gets everybody, while for that caller `permitted_employee_filters()` returns `NO_EMPLOYEES` (read in `access.py`), so `permitted_employees()` is empty and `team_days` gives them every active employee. Her rule removes the contradiction: **the subset rule now holds for every caller who can download**, because a caller whose `permitted_companies()` is empty is refused (AC-78). The screen is not changed: a central HR login can still open the team page and still cannot open one person's month (slice 085); this slice only declines to add a bulk file on top.
3. **The "Company" and "Employee number" columns, the "Your branches only" text, and the button need data `team_days` does not return.** Its people list has no `company` and no `employee_number` (the read lists `name`, `employee_name`, `designation`, `department`, `branch` and others; I read the head of that list, engineer to confirm the rest), and nothing in its reply says the caller is branch-limited, may download, or is blocked for being central. With "no `get_all` of our own" (SEC-1) the only legal way is **four** small additions to `team_days`' reply (section 6.2). Without them the agreed prototype cannot be built as drawn. (`employee_number` is a real Employee field: `register_notice.py` reads it in two places.)
4. **The `01c` PRIV-6 paragraph points at `docs/security/questionnaire-answers.md`, which does not exist on `origin/dev`.** I listed `docs/security/`: only `whitelisted-endpoint-review.md` is there. The file must be created, or the paragraph goes elsewhere (AC-73, Q-9).
5. **The audit row has a 140-character limit that a long branch name can break.** `reference_name` is a `Data` field. Frappe's Data fields default to 140 characters (my recollection of Frappe; engineer to confirm on the bench). Because a failed audit write refuses the export, a long Hindi branch name in the filter could turn the button into a refusal for that branch. AC-31 pins it.
6. **A release that ships the code before `bench migrate` turns the button into a refusal for everybody.** The new `source` option only exists after migrate. DevOps §3 OPS-17 (c) and (e) say "nothing special" and "no migrate-dependent change". That was written before PRIV-1 was decided and is now wrong (section 15, gate G-R3).
7. **The spec departs from the prototype in six places** (section 13), after the requirements gate and the cap decision. **Surbhi accepted all six on 8 Dec and the prototype is being updated to match** (Q-3 closed). The main ones: the HR User persona in it has no button; the "period too long" state and the 31-day cap switch are not built; the refusal copy promises "about 4 minutes" that the client cannot know. Per prototype parity, changes need Surbhi's yes (listed in Q-3).

## 1 · Cross-module reach

| Touches | How |
|---|---|
| `alvoraa_portal` | Everything: a new endpoint (recommended in its own small module so the structural tests in SEC-1, 7, 8, 12 can read it whole); four added keys in the reply of `attendance_correction.team_days`; one shared role helper beside `_may_review`; `public/js/ess/portal.js` (button, states, honesty line, AR1 fix); `translations/hi.csv`; one option on the `source` field of `Alvoraa Photo Access Log` (JSON in `alvoraa_portal/alvoraa_portal/doctype/alvoraa_photo_access_log/`) |
| `hrms` | Read only through existing helpers (`hrms.alvoraa_hr_core.access`: `permitted_companies`, `permitted_branches`, `permitted_employee_filters`, `HR_ROLES`, `refuse`/`log_refusal`). **No change to hrms code** |
| `frappe` | `@frappe.whitelist(methods=["POST"])`, `rate_limit` (through `_limited`), User Permissions (scope), `frappe.get_roles` |
| `erpnext` | `Employee` read only (through `team_days`) |
| Not touched | `alvoraa_goals`, `alvox_compensation`, `alvoraa_portal` payroll or leave modules, nginx, compose, Dockerfile |
| HRMS domains | Attendance (the rows), org structure (branch, department, company scope), payroll **by reading only** (the file is used for payroll checks; it carries no money). Not leaves, appraisals, goals, compensation, learning |

**Personas.** HR Manager (central, company-limited, or store-limited), HR User (the role a store's HR person actually holds), System Manager (treated as CXO, `permitted_companies` docstring), line manager and plain employee (must not), customer-defined roles (must not, see Q-2). The frontline employee has nothing on their screen.

## 2 · Questioning the ask

- **Symptom or cause.** The brief names the cause: at month end HR copies rows by hand or asks someone with Desk access. Demand evidence is two messages from Surbhi; whether DTC HR does this by hand today is **unanswered** (decisions file, brief §7: Kano class "proxy"). Accepted by Surbhi at the brief gate. Not reopened.
- **What decision does the file drive, and could the system act instead?** HR sorts it by store and sends each store head their own list. That is a human conversation; the system should not act. The "Reimagined" option (answer "held days by branch" on screen) is the real fix for the analytics gap and is bigger. It is slice 102's territory. The file is a stopgap, said once here.
- **Automating chaos?** No decision about a person is automated or influenced (section 14, row 4). The one real risk is a good-looking file that is wrong or incomplete being used for payroll. That is why AC-2 to AC-4 (rows equal the screen), AC-60 (a cut file never looks like success) and the honesty line exist.
- **Not the same as Desk export.** DTC's Payroll team can already export Attendance from Desk (memory, 7 Dec 2026). Surbhi decided on 7 Dec to leave Desk as is. Not reopened; R5 in `01c`.

## 3 · Gap analysis (comes first)

| # | Requirement | What exists today (read on `origin/dev` 213da2b1) | Verdict | Cost |
|---|---|---|---|---|
| G1 | Rows for the file, scoped to the caller | `attendance_correction.team_days(from_date, to_date, employee, only, depth, department, branch, start, page_length, limit)` already settles scope (`permitted_companies`, `permitted_branches`, `permitted_employee_filters`, the leaver arm), the 92-day refusal ("Please choose a period of three months or less."), Active-only, the flag per day, `late` and `early`. It reads everything and slices afterwards, so asking for every row costs one page click (DevOps measured 2.5-3.6 s at 24,259 rows) | **Reuse** (call it). **Extend** its reply by three keys (6.2) | S |
| G2 | Which people may press the button | `_may_review()` = `frappe.has_permission("Attendance Request", "submit")`. `attendance_request.json` grants `submit` to System Manager, HR Manager and HR User (read from the file). `access.HR_ROLES = {"HR Manager", "HR User"}` | **Extend**: one helper (`_may_export`: a role in the three AND `_may_review()`), defined once beside `_may_review`, used by the endpoint and by the reply flag | S |
| G3 | Excel-safe cells | Frappe's `frappe.utils.csvutils.escape_formula_injection` (D-5, 8 Dec; triggers `=`, `+`, `-`, `@`, tab, CR, per `01c` amendment 2). `performance_api._csv_cell` is **not** used: importing it drags in `alvoraa_goals` | **Reuse** Frappe's (import by name) | S |
| G4 | Rate limit | `field_app_limits._limited(field, source, limit, window)` with `wrapper.__alvoraa_limit__`; used under `@frappe.whitelist(methods=["POST"])` in `held_team.send_bulk` and `register_notice.my_changes` | **Reuse** | S |
| G5 | Durable audit row | `Alvoraa Photo Access Log` already carries non-photo events (`Joiner export (masked)`, `Joiner export (not masked)`, `Joiner purge`, ...). `joiner_invite._write_joiner_row` is the row-first insert (raises on failure; `insert(ignore_permissions=True)` then `frappe.db.commit()`). Frappe's own `Access Log` was rejected in `01c` (no fields for our filters) | **Extend**: one option, `Attendance export`, on `source`; write the row in the same shape (calling `_write_joiner_row` directly is allowed) | S |
| G6 | A CSV returned in the reply, saved by the browser | `performance_api.export_cycle_kpis_csv` returns `{"csv": ...}`; `portal.js` `pfExportCycleCsv` saves it with a Blob and an anchor; `mpfSaveDoc(blob, name)` is a file-level save helper | **Reuse the pattern**. New endpoint (rung 4). `pfExportCycleCsv` has none of the checks AC-60 needs, so do not copy it as is | M |
| G7 | Button, states, honesty line | The chips row already holds a `btn btn-outline btn-sm` ("Fix for several people", in `trChips`). `drT` for strings | **Extend** `portal.js` | M |
| G8 | Long wait without a false failure | `gpFetch` rejects with `kind: "timeout"` and `e.late` after `CALL_LIMIT_MS` (15,000). Existing panels already wait on `e.late` | **Reuse** (no change to shared code) | S |
| G9 | AR1: a chosen Branch or Department box vanishes | `trBar` draws each box only when the list built from `d.people` holds more than one value; after choosing, the server returns one branch, so the box is not drawn while `trState.branch` stays set. Reproduced in a browser by the requester (8 Dec, local bench, HR Manager, "PPJ Ambala City") | **Extend** `trBar` (agreed fix in design 4.4) | S |
| G10 | Held filter, branch group-by | Out of scope by Surbhi's brief-gate decision 1 | **Drop** from this slice (slice 102) | , |
| G11 | `.xlsx`, provenance sheet | Out by decision 2 | **Drop** | , |

**Where two things describe the same fact.** The words for "Needs a look" live in `portal.js` (`TR_FLAGS`) and the server only sends keys. The file needs words. Single source of truth: `TR_FLAGS` on the screen. The server keeps a five-entry map for the file, and a drift test (AC-44) fails if the two differ, so the "file is the screen" promise cannot quietly break.

## 4 · Process flow

1. HR opens Attendance, "Whole team". The page loads with `team_days` (as today). The reply now also says whether this caller may download (`can_export`), which branches limit them (`branches_limited_to`), and carries each person's company.
2. HR picks period, branch, department, a chip, a person, a Group by. (Unhappy: a period over 92 days gets the page's own sentence and **no** button.)
3. If there is at least one matching day, a button reads "Download N days", N being the pager's total. If none: the words "No days to download for these filters." (Unhappy: caller may not export, or is looking at the manager's Held or bulk view: nothing is drawn.)
4. HR presses it. The button becomes Working at once and cannot be pressed again.
5. Server: role and `_may_export` check; rate limit; `team_days` with every row asked for; if it returned fewer rows than its own `total`, refuse; **write the audit row (refuse if that fails)**; build the CSV text in memory; reply `{csv, rows, filename}`.
6. Browser: waits for the real answer however long it takes (up to the server's own 120 s limit); checks the reply (AC-60); saves it; shows Done with the count and file name.
7. Unhappy paths: refused for scope, role, cap or too many downloads (server's own sentence shown, one audit row); network drop or 502/504 (Failed with the time, nothing saved); a reply that fails the checks (Failed, nothing saved).
8. HR opens the CSV in Excel; Hindi and Punjabi names read correctly because of the BOM.

## 5 · Epic and user stories

**Epic E-100: HR can take exactly the days they are looking at into a spreadsheet, and cannot take anything they may not see.**

| ID | Story | Pts | Carries | Prototype |
|---|---|---|---|---|
| **US-1** | *As an* **HR Manager at month end** *I want* the file to hold exactly the days my filters select, sorted by my Group by, never clipped *so that* I can send each store head their own list and trust the count | 5 | SEC-1, OPS-1, OPS-13 | The screen, "The file it makes" |
| **US-2** | *As a* **store HR person (HR User with a Branch permission)** *I want* my file to hold only my store and *as a* **System Manager** *I want* the widest file, labelled *so that* nobody gets another store's or company's attendance through a file | 3 | SEC-2, SEC-3, SEC-4 | persona switch: store, hr |
| **US-3** | *As the **customer's security owner*** *I want* a line manager, an employee, a guest, a GET link, a hand-built call and **a login that is not limited to a company** all refused, and heavy use limited *so that* removing the button is not the only control and nobody downloads more than they can open person by person | 5 | SEC-5, SEC-6, SEC-8, SEC-9, SEC-10, OPS-12, OPS-14, Q-5 | persona: mgr; state: rate; the no-download sentence |
| **US-4** | *As the **tenant's System Manager*** *I want* one durable row per download, written first, naming the HR user and the filters but no employee *so that* I can answer "who took what, when" six months later | 3 | PRIV-1, PRIV-2, PRIV-5, OPS-16 | honesty line "downloads are logged" |
| **US-5** | *As an **HR Manager*** *I want* a file with exactly 17 columns, carrying both the record ID and the payroll employee number, in Excel-safe text, with my staff's Hindi and Punjabi names readable, and no pay, reason, GPS or photo *so that* I can open it by double-click, match it to payroll, and nobody is exposed by it | 3 | SEC-11, SEC-12, PRIV-4, Q-6 | view: The file it makes |
| **US-6** | *As an **HR Manager, on a laptop or a phone*** *I want* a quiet button, one honest line before I press it, and clear words for working, done, failed and refused; *and as a central HR login* I want a sentence in the button's place saying why there is no download *so that* I know what is and is not in the file, and an absence never looks like a fault | 5 | PRIV-3, D-A, D-D, Q-5 | all states; device phone |
| **US-7** | *As an **HR Manager on a slow connection** (and as DevOps)* *I want* a slow download to keep waiting instead of showing a false failure, and a cut reply never to look like a finished file *so that* nobody presses twice or sends payroll half a file | 3 | OPS-9, OPS-10, OPS-15 | state: working, failed |
| **US-8** | *As an **HR Manager*** *I want* a chosen Branch or Department to stay visible and clearable *so that* I know why the list, and my file, is short | 2 | AR1 (ALV-619) | "AR1 fixed" |
| | **Total** | **29** | | |

INVEST: each is separable (US-8 and US-4 can ship alone; US-3 and US-2 are tests over US-1's endpoint, so they cannot ship without it, which is a stated dependency not a defect). US-1, US-3 and US-6 are 5, 5 and 5, US-7 is 3: none is 8. The "must not" stories are US-2 (negative half), US-3 and the negative ACs in US-5.

### YouTrack-ready table (not created. Surbhi's call.)

| Summary | Description | Persona | Pts | ACs | Requirements |
|---|---|---|---|---|---|
| Export endpoint returns the screen's rows | Endpoint calls `team_days` for every row; sorted by Group by; never clipped | HR Manager | 5 | AC-1..AC-7 | SEC-1, OPS-1, OPS-13 |
| File never wider than the caller | Own store, other store, empty branch, other company, leaver; each proved non-empty | Store HR, System Manager | 3 | AC-8..AC-15 | SEC-2, SEC-3, SEC-4 |
| Who may call, how often, how far | Role gate, central-login refusal, guest, GET, rate limit 10/10 min, 92-day inheritance | Security owner | 5 | AC-16..AC-25, AC-75, AC-76, AC-77, AC-78..AC-81 | SEC-5, 6, 7, 8, 9, 10, OPS-5, 11, 12, 14, 17 |
| Audit row first | One row per call, refuses if not written, no names, System Manager reads | System Manager | 3 | AC-26..AC-34 | PRIV-1, 2, 5, OPS-16 |
| The 17-column file | Header, record ID and employee number, formats, guards, BOM, file name | HR Manager | 3 | AC-35..AC-44, AC-83..AC-86 | SEC-11, SEC-12, PRIV-4 |
| Download button and states | Button, honesty line, no-download sentence, working/done/failed/refused, phone, Hindi, a11y | HR Manager | 5 | AC-45..AC-56, AC-70..AC-72, AC-74, AC-82 | PRIV-3, D-A, D-D |
| Long waits and cut replies | No false failure at 15 s; reply checks | HR Manager | 3 | AC-57..AC-62 | OPS-9, 10, 15 |
| AR1 stuck filter | Branch/Department stay visible and clearable | HR Manager | 2 | AC-63..AC-69 | ALV-619 |
| Customer paragraph | One paragraph for the customer's own notice | Security owner | (doc) | AC-73 | PRIV-6 |

## 6 · Data model

### 6.1 DocTypes touched

| DocType | Change | Why an existing field cannot carry it |
|---|---|---|
| `Alvoraa Photo Access Log` | **One new option, `Attendance export`, appended to the `source` Select** (currently nine options, read from the JSON). No new field. | Nothing else says which kind of event a row is. `reference_name` (Data, read-only) carries the compact string in 6.3. `viewed_by`, `viewed_at`, `viewed_on_date` carry who and when. `employee` stays empty (PRIV-2). The existing description says "Seven kinds"; update the sentence while the line is open |
| `Attendance`, `Employee`, `Employee Checkin`, `Shift Type` | **Read only**, and only through `team_days` | |

No new DocType, so the "two registrations" trap (en.csv row, `subscription.py` class) does **not** apply. Only the existing option list changes.

### 6.2 Four additions to the reply of `attendance_correction.team_days`

Adding keys only. Existing keys, ordering and the paging rule do not change.

| Key | Value | Used by |
|---|---|---|
| `people[].company` | add `"company"` to the `fields` list of the one existing `Employee` read inside `team_days` | The file's Company column |
| `people[].employee_number` | add `"employee_number"` to the same `fields` list (Employee field, read elsewhere in `register_notice.py`) | The file's Employee number column (Q-6) |
| `can_export` | the result of the shared helper `_may_export()`. **True only if all three hold: an HR or System Manager role, `_may_review()`, and `permitted_companies()` is not empty** | The button's presence. The server gate uses the **same** helper, so the two cannot differ (AC-24) |
| `export_blocked` | True only for a caller who holds the role and `_may_review()` but whose `permitted_companies()` is empty (a central login); false for everyone else, including a line manager | Draws the no-download sentence (AC-82). It is false for a line manager, so they see nothing |
| `branches_limited_to` | **As built (corrected 9 Dec): the branch list the people-scope actually narrowed the query by**, `(scope.get("branch") or [None, None])[1]` in `team_days` (`attendance_correction.py` lines 2464 and 2614), and only for a caller who may export. **Not `permitted_branches()`**, which this row first said | The honesty line's "Your branches only (...)" and the audit row's `scope`. `None` for everyone else |

**Why that row must not be reverted to `permitted_branches()` (defect M1).** `permitted_branches()` is read with no role test, but the people-scope (`permitted_employee_filters`) returns every employee for a System Manager before it ever asks about branches. Following the old row, a System Manager who also held a Branch permission saw "Your branches only (Riverside Store)" on a file that held every employee in every company, and the audit row's `scope` was wrong the same way. The value must come from the scope that really narrowed the query (`attendance_correction.py` around lines 2455-2464, with a comment saying so). An earlier version of this spec said otherwise; the spec was wrong, the code is right.


### 6.3 The audit row

| Field | Value |
|---|---|
| `source` | `Attendance export` |
| `viewed_by` | `frappe.session.user` |
| `viewed_at` / `viewed_on_date` | now / today |
| `employee`, `checkin`, `document_type`, `employee_name` | empty |
| `reference_name` | one compact string, **never longer than 140 characters**: outcome, period, row count, each filter present in words (branch, department, chip), "person named" without who, the scope in words (all, N companies, N branches), and read time in milliseconds. Example: `made; 2026-11-01..2026-11-30; 412 rows; branch=Ambala City; dept=-; chip=-; person=no; scope=all; read=3200ms`. Free-text parts (branch, department) are cut to fit; the writer never fails because of length (AC-31) |

Outcome words (from `01c`, plus one added 8 Dec): `made`, `refused: no permission` (also covers a person named outside the scope), `refused: too long`, ~~`refused: too many`~~ (**never written: D-3, 8 Dec 2026**), **`refused: not company-limited`** (a central login; lets a System Manager tell this cause from a missing role when answering "who tried"; it is a word inside `reference_name`, not a new field or option). **`made` means the file was prepared and released to the caller's request. We cannot prove it arrived.** Say so in the customer paragraph.

**One resolved conflict.** DevOps OPS-16 asks for "one log line" with rows and elapsed milliseconds. `01c` (subtract pass) asks for the durable row **only**, and no `security_logger()` line, because two records of one event drift. This spec follows `01c`: rows and read time go inside the audit row. No separate line. If Surbhi wants both, it is one more call, and the test in `01c` PRIV-1 item 5 applies to it.

### 6.4 The file (contract)

CSV (**17 columns since 12 Dec 2026**, ALV-649; 16 before). UTF-8. One U+FEFF byte-order mark as the very first character, once. One header row, then one row per person per day. Records end in CRLF, **including the last**. Values with a comma or quote are quoted (standard CSV quoting). A cell never contains a CR or LF (they are replaced by a space after the formula guard). No title rows, blank rows, totals, merged cells or sheets. **Group by changes the order of rows only; the columns never move.**

| # | Header (exact, English, in this order) | Source in the `team_days` reply | Written as |
|---|---|---|---|
| 1 | **Record ID** | `rows[].employee` (the Employee's `name`, e.g. `PPJ-0010`) | text. The system's own unique key for the person. Never blank, never repeated across two people |
| 2 | **Employee number** | `people[].employee_number` joined by employee (the Employee's `employee_number`; the payroll number) | text, **exactly as stored**, passed through the formula guard. **Can be blank (empty cell) or the same for two people**; the file never fills, repairs, de-duplicates or sorts by it (AC-84, AC-85). Leading zeros are kept in the file; Excel may drop them on double-click (known, not fixed) |
| 3 | Name | `rows[].employee_name` | text |
| 4 | Company | `people[].company` joined by employee | text, always present even with one company |
| 5 | Branch | `rows[].branch` | text; **`No branch set`** when empty |
| 6 | Department | `rows[].department` | text; empty if none |
| 7 | Date | `rows[].date` | `2026-11-16` |
| 8 | Status | `rows[].status` | the stored word: Present, Absent, Half Day, On Leave, Work From Home, Held |
| 9 | Shift | `rows[].shift` | text; empty if none |
| 10 | First in | `rows[].in_time` | `09:07`, 24-hour; empty if none; never `--:--` |
| 11 | Last out | `rows[].out_time` | same |
| 12 | Hours | `rows[].hours` | a number with at most two decimals, no unit; empty when 0 |
| 13 | Punches | `rows[].punches` | a whole number. Every scan the machine SAVED |
| 14 | **Counted** | `rows[].counted` | a whole number. How many of those scans the system COUNTS, repeat scans folded (**added 12 Dec, ALV-649**). Smaller than Punches when a reader read one card twice; equal on an ordinary day. An odd number here is why a day is Held |
| 15 | Late in | `rows[].late` | `Yes` / `No`; **empty when Punches is 0** |
| 16 | Left early | `rows[].early` | `Yes` / `No`; **empty when Punches is 0** |
| 17 | Needs a look | `rows[].flag` mapped to words | `no_clock_out` "No clock-out"; `absent_not_counted` "Absent: check-out not counted"; `absent_short` "Absent: too few hours"; `absent` "Absent"; `short` "Short hours"; `ok` empty. **Empty for any row whose Status is Held** (agreed design; see 10.9) |

**The two identifiers, said once so they are not confused.** `Record ID` is the system's key (`PPJ-0010`); it is what the portal, the audit and every other screen use, and it is the only column that is unique per person. `Employee number` is the company's payroll number; it is what the customer's payroll sheet is likely to match on, and it can be blank or shared. These header names were chosen so neither can be read as "the ID". If DTC payroll turns out to match on neither, that is a new question, not a reason to merge the two. The in-file words are fixed (SEC-12); they are not translated.

**Never in the file:** designation (it IS in `team_days`' rows, so only a test keeps it out), pay or any money, leave type or reason, GPS or geofence result, photo, any total, rank or score per person, `can_raise`, `absent_under`, `attendance` (the record's name).

**Same word, two sources: Late in and Left early (the decision asked of me).** `Late in` is `late_on(...)` in `attendance_analytics.py`: it judges the first in-time against the shift start plus the grace the **company's own rule** gives (employee category, then shift, then company rule set, then default), the same test the pay engine makes. `Left early` is `bool(r.early_exit)`: Frappe's own flag on the Attendance row, set by Frappe's shift processing. **Corrected 9 Dec (D-2):** that flag is set only on a shift that ticks `enable_early_exit_marking`, and then uses that shift's own `early_exit_grace_period`; it is not "without grace", and on a shift without the tick it reads "No" even for a two-hour early exit. Side by side the two columns read as matched and are not. **My decision: yes, it must be said, once, on the screen before the click**, in the honesty line (AC-50), in the shipped words: *"“Late in” and “Left early” each allow grace minutes, set separately. “Left early” is only marked on shifts set up to track it — where it is not, the column reads “No” for everyone."* (this replaces my first wording, "Late in follows your company's grace rule. Left early is the attendance record's own flag.", which is withdrawn). The header names cannot carry it (SEC-12 fixes them) and the file may have no title rows. Surbhi said yes (Q-3, then D-2 on 8 Dec); the prototype carries it.

**File name** (built **on the server**, returned in the reply, so the Done line and the saved file cannot disagree): `attendance_<from>_to_<to>[_<Branch>][_<Department>][_<chip words>][_1-person]_<YYYY-MM-DD-HHMM>.csv`, the time being the site's local time when the file was made. Each optional part keeps only A-Z, a-z and 0-9, runs of anything else become one hyphen, and a part that ends up empty (a Hindi branch name) is left out. A chosen person is never named: the token is `1-person`. The prototype's `fname()` builds it in the browser from the screen's words. The server version uses the chip's word (`Short-hours`), the same result. [ASSUMPTION: the site timezone is the clock the audit row's `viewed_at` uses. Engineer to confirm]

### 6.5 The reply and the request

Request (POST, JSON body, never a URL): `from_date`, `to_date`, `employee`, `only`, `department`, `branch`, `group`. `only` must be empty or one of the five flag keys; anything else (`held`, `bulk`) is refused with a sentence. `group` is `person` or `date`; anything else is treated as `person`.
Reply: `{"csv": "<text>", "rows": <integer, data rows>, "filename": "<name>"}`.

## 7 · States and transitions (there is no document workflow)

Client states of the download control. All in `portal.js`, in the chips row, using `btn btn-outline btn-sm`.

| State | When | What is drawn | Next |
|---|---|---|---|
| Absent | `can_export` false **and `export_blocked` false**; or the manager's Held view; or the bulk view; or the page is loading; or the page is showing its own refusal; or `trState.data.nobody` | Nothing. No note, no sentence | Rest, when the page has data |
| **Blocked** (added 8 Dec) | `export_blocked` true (central HR), page loaded, not the Held or bulk view | Plain text: "Downloading is not available for a login that is not limited to a company. Ask your administrator." No button, no honesty line | Rest, if an administrator limits the login to a company and the page reloads |
| Nothing to download | `can_export`, page loaded, total 0 | Plain text "No days to download for these filters." | Rest, when a filter changes |
| Rest | `can_export`, total ≥ 1 | The button, the honesty line | Working |
| Working | after the click | Disabled button, spinner, `aria-busy`, the working note | Done, Failed, or Refused |
| Done | a checked reply was saved | Button back; ✓ line; stays until a filter changes | Rest (on a filter change) |
| Failed | network, 502/504, unreadable or failed-check reply | Red line with the time, Try again; filters kept | Working (Try again) |
| Refused | the server answered with its own sentence (scope, role, cap, too many, audit could not be written) | The server's sentence in a red-edged line; filters kept; Try again only if the refusal is not a PermissionError **and not the rate-limit refusal** (AC-55 amended 9 Dec: no button, no countdown) | Rest |

Terminal: nothing is stored, so nothing is reversible or needs undoing. A downloaded file cannot be recalled (R1).

## 8 · Permission and visibility matrix

The gate is **three** questions (amended 8 Dec, Surbhi's Q-5), all answered on the server, in this order: **(1)** does the caller hold at least one of **HR Manager, HR User, System Manager** (Administrator holds all roles); **(2)** does `_may_review()` hold (submit on Attendance Request); **(3)** is `permitted_companies()` **not empty**. `permitted_companies()` returns every company for System Manager and Administrator, the caller's Company User Permissions for HR Manager or HR User, and, only when they have none, the company of their own **active** Employee record (read in `access.py`); otherwise nothing. So "central" means: an HR login with no Company User Permission and no active Employee record. Then `team_days` narrows by company and branch exactly as it does for the screen. **Roles decided by Surbhi at the requirements gate, 8 Dec 2026, replacing the brief gate's list.** Count of roles that open the gate: 3 (plus Administrator, who is a user, not a role).

| Caller | Sees the button | Gets a file | The file holds | Read from |
|---|---|---|---|---|
| System Manager, Administrator | yes | yes | every active employee, every company; no-branch people labelled `No branch set` | `permitted_companies` (all companies), `permitted_employee_filters` (`ALL_EMPLOYEES`) |
| HR Manager or HR User with a Company User Permission | yes | yes | only those companies' active people | `permitted_employee_filters` |
| HR User or HR Manager with a Branch User Permission (store HR) | yes | yes | only those branches inside their companies. **Never a person with an empty branch** | `permitted_employee_filters`, `permitted_branches` doc: "an employee with no branch is outside it" |
| **Central HR**: HR Manager or HR User, no active Employee record, no Company permission (Branch permission or not) | **no button. A sentence in its place** (AC-82) | **no**, refused (AC-78) | , | `permitted_companies()` empty. **Changed 8 Dec (Q-5).** They still open the team screen and still cannot open one person's month; the file is not added on top. Measured on `ppj.localhost`: 2 of 15 accounts |
| Store HR whose own Employee is now `Left` while the login still works **and who still holds a Company User Permission** | yes (role unchanged) | yes, **fenced to their branches, not widened** | the branch arm of `team_days` still applies | `permitted_branches` asked separately (the ALV-259 fix) |
| The same person **with no Company User Permission** (the fixture in `test_a_store_hr_person_whose_employee_record_goes_inactive_is_still_fenced`) | no, sentence shown | **no**, refused | , | `permitted_companies()` is now empty for them (their own Employee no longer counts). **A side effect of Q-5 that Surbhi has not seen: Q-15** |
| Line manager (no HR role) | no | **no**, refused | , | role gate |
| Plain employee | no | **no**, refused | , | role gate |
| A customer's own role with `submit` on Attendance Request but no HR role | no | **no**, refused | , | role gate. That role can still open the **screen** (R3, accepted 31 Oct 2026; Q-2 re-checks it before release) |
| Holder of an HR role but without `submit` on Attendance Request | no | **no**, refused | , | `_may_review()` false: the endpoint must not fall into `team_days`' manager path and hand them a team-sized file |
| Guest, not signed in | no | **no**, refused by Frappe before the function runs; no audit row (there is no user to record) | , | `@frappe.whitelist` without `allow_guest` |

**The audit rows (`source = Attendance export`) are readable by System Manager and Administrator only.** Proven by reading `photo_log_query_conditions` → `_scope_sql`: for a caller with companies it returns `employee in (select ... )` and our rows have an empty `employee`, so they match nothing; for central HR `permitted_employee_filters` is `NO_EMPLOYEES` and it returns `1=0`; only `ALL_EMPLOYEES` returns `""` (no restriction). HR Manager holds DocType read, and HR User holds none, but neither sees the rows. Deliberate: an HR person cannot audit themselves. If Surbhi wants HR Manager to read the history, that is a deliberate change with its own test.

### Who must NOT see what (negative cases the tests must prove)

0. **A login that is not limited to a company must receive no file at all**, by any route (button, hand-built POST, any filter). (Q-5)
1. A store HR person must not receive another store's people, or head office's (empty branch), or another company's, in the file, through any filter, or by naming a person.
2. A company-A HR person must not receive company B.
3. A line manager must not receive a file of their reports (the brief deliberately gives managers no download).
4. No file contains pay, leave type or reason, GPS, photo, designation or any per-person total.
5. No audit row, log line or file name contains an employee's name or id.
6. A leaver (Employee `Left`) is not in anyone's file; the screen says so.
7. No one reads another HR user's download history unless they are a System Manager.

## 9 · Acceptance criteria

**Terminology (8 Dec).** In the criteria below, "Employee ID" means the **Record ID** column (the Employee's `name`) unless the words "Employee number" are used. The two are different columns (AC-83).

**The fixture rule, stated once because it is where this goes wrong (SEC-2, requirement from the requester).** `test_team_scope_259.py` creates **no `Attendance` rows**: every assertion in it is about `out["people"]`, and `out["rows"]` is empty throughout. **A download test built on that fixture would assert "the other store's person is not in the file" against an empty file and pass for ever.** So: extend that fixture to insert **submitted** `Attendance` rows (`docstatus = 1`), at fixed past dates (not "today"-relative, so a month-end or clock change cannot empty the window), for each of: `in_mine` (store 1), `in_theirs` (store 2), `no_branch` (no branch), `in_b` (a **second Company**, a new person), and `gone` (Employee status `Left`). Three days each, so every expected count is a known number. **Every scope criterion below states the exact set of Employee IDs and the exact count of data rows it expects, so an empty file fails the criterion before any "is absent" check is reached. Every "is absent" check is paired with a control in the same test run: the same person IS present in the file of a wider caller (System Manager). A negative assertion with no positive control proves nothing and must be rewritten.** Also: tests that call the endpoint commit (the audit row is committed on purpose), so each must clean up what it creates.

Tags: **[S]** server test (Python, FrappeTestCase); **[H]** over real HTTP; **[J]** the portal's JS test harness (the `alvoraa_portal/tests/*_test.js` pattern, e.g. `portal_bulk_fix_096_test.js`) or a browser run; **[R]** review check; **[D]** document check.

### US-1 · The rows are the screen's rows (SEC-1, OPS-1, OPS-13)

- **AC-1 [S] One source of rows, enforced structurally.** *Given* the module that holds the export endpoint, *when* a test parses its source with `ast`, *then* it contains no call to `frappe.get_all`, `frappe.get_list`, `frappe.get_value`, `frappe.db.get_value`, `frappe.db.sql`, `frappe.qb` or `frappe.get_doc` against `Employee`, `Attendance`, `Employee Checkin` or `Shift Type`, and the only data calls are the call to `team_days` and the audit-row write. *Why:* a second reader reopens the leaver trap: a store HR person marked `Left` whose login still works has empty companies, and a company-keyed guard written in the export would hand them the whole site (ALV-259; `test_a_store_hr_person_whose_employee_record_goes_inactive_is_still_fenced`). *Oracle:* the test is red when a `frappe.get_all("Employee", ...)` is added; **break-test, recorded in `04-test-report.md`:** add it, watch AC-1 and AC-2 go red, remove it.
- **AC-2 [S] Same set as the screen.** *Given* fixture rows, *when* the same login calls `team_days` (every row requested) and the export with the same filters, *then* the set of `(Employee ID, Date)` pairs in the CSV equals the set from `team_days`, and is **non-empty**, for each of: no filter; one branch; one department; one named person; each chip that has rows in the fixture; Group by person; Group by date.
- **AC-3 [S] Never clipped.** *Given* a fixture whose filters match **more than 2,000** days (more than `team_days`' `limit`), *when* the export runs, *then* the file has exactly `total` data rows, the reply's `rows` equals `total`, and *if* `team_days` ever returned fewer rows than its own `total` the endpoint refuses and returns no file (never a short file). The export asks for every row with a page size larger than any possible set (the DevOps timing run used 10,000,000).
- **AC-4 [J + S] The three numbers agree.** *Given* a filter state, *when* HR looks at the button, the pager and the saved file, *then* "Download N days", "of N" in the pager and the file's data-row count are the same N, for: Everything; the "Absent" chip (e.g. 12 days gives 12 rows); one branch; one person.
- **AC-5 [S] Group by is sort order only.** *Given* two people with the **same name** and different IDs, *when* Group by is Person, *then* rows are ordered by name (case-insensitive), then Employee ID, then Date ascending, so the two are not interleaved; *when* Group by is Date, by Date, then name, then Employee ID. The header and the 15 columns are identical in both. *Oracle:* parsed CSV order. **Amended 8 Dec:** the Employee number is never used to sort (it can be blank or shared), so two people with the same name and the same Employee number still order by Record ID.
- **AC-6 [S] The leaver trap.** *Given* store HR whose own Employee record is set `Left` and whose Company User Permissions are deleted (the precondition in the existing test), *when* they export, *then* the file holds exactly `in_mine`'s 3 rows (**non-empty**), and not `in_theirs`, `no_branch` or `in_b`. *Control:* System Manager's file in the same test holds all four. **CHANGED 8 Dec (Q-5): this AC no longer holds as first written.** With the Company User Permissions deleted, this caller's `permitted_companies()` is empty, so they are now **refused** (AC-78), not given 3 rows. The AC now has two halves. **(a)** As written, *but the caller keeps a Company User Permission on company A*: the file holds exactly `in_mine`'s 3 rows (non-empty), and not `in_theirs`, `no_branch` or `in_b`; control as written. **(b)** With the Company User Permissions deleted: refused, no file, one audit row, and the screen shows the AC-82 sentence. Part (a) keeps the leaver fence proved; part (b) is Q-15.
- **AC-7 [S] Active only.** *Given* `gone` (status `Left`) has submitted rows in range, *when* System Manager exports, *then* `gone`'s ID is absent and the four active people are present (12 rows).

### US-2 · Never wider than the caller's entitlement (SEC-2, SEC-3, SEC-4)

- **AC-8 [S] The fixture can fail.** *Given* the extended fixture, *when* System Manager exports the window, *then* the file holds exactly 12 data rows (`in_mine`, `in_theirs`, `no_branch`, `in_b`, 3 each). *This is asserted first in every scope test class, so a fixture that silently creates nothing makes the whole class red.*
- **AC-9 [S] Own store, other store.** *Given* store HR (HR User, Branch permission on store 1), *when* they export, *then* the Employee IDs in the file are exactly `{in_mine}` and the file has exactly 3 data rows. `in_theirs` is absent. *Control:* AC-8's file has it.
- **AC-10 [S] The empty-branch case.** *Given* `no_branch` has 3 submitted rows in range, *when* store HR exports, *then* `no_branch` is absent (the file is exactly AC-9's 3 rows); *when* **System Manager or a company-A HR Manager** exports, *then* `no_branch`'s 3 rows are present and each row's Branch cell is exactly `No branch set`. (Amended 8 Dec: central HR was the second caller here; central HR is now refused.) **Break-test:** drop the `branch` key from the scope dict inside `team_days`, watch AC-10 fail, restore.
- **AC-11 [S] Other company.** *Given* an HR Manager with a Company User Permission on company A only, *when* they export, *then* the IDs are exactly `{in_mine, in_theirs, no_branch}` (9 rows) and `in_b` is absent. *Control:* System Manager's file has `in_b`.
- **AC-12 [S] System Manager and Administrator get everybody. Central HR does not get a file. REVERSED 8 Dec (Q-5).** *Given* System Manager and Administrator, *when* they export, *then* IDs are exactly the four active people (12 rows), equal to what `team_days` returns them. *Given* central HR (HR Manager and HR User, no active Employee record, no Company or Branch permission), *then* the outcome is AC-78's refusal, not a file. The old text ("central HR gets everybody, pinned as R2") is withdrawn. The existing test `test_central_hr_with_no_company_entitlement_still_sees_everybody` is about the **screen** and stays true; do not edit it.
- **AC-13 [S] The entitlement invariant, where it can hold.** *Given* store HR and company-A HR, *when* they export, *then* the file's IDs are a subset of `permitted_employees()` for that caller (mirrors `test_the_entitlement_and_the_page_agree`). *It is deliberately not asserted for central HR, for whom `permitted_employees()` is empty and the screen gives everybody.*
- **AC-14 [S] A named person cannot step outside.** *Given* store HR, *when* they export with `employee = in_theirs`, *then* `frappe.PermissionError` is raised, the reply carries no CSV, and exactly one audit row exists with outcome `refused: no permission`. *When* they name `in_mine`, *then* the file holds exactly that person's 3 rows. Refusal sentence for a named outsider is the sentence `team_days` gives today.
- **AC-15 [S] Company column.** *Given* the fixture, *when* System Manager exports, *then* every data row's Company equals the person's Employee company, with two different companies present in the file.

### US-3 · Who may call, how often, how far (SEC-5, 6, 8, 9, 10; OPS-12, 14)

- **AC-16 [S] The role gate.** *Given* HR Manager, HR User, System Manager and Administrator, *then* each gets a file. *Given* a line manager, a plain employee, and a user whose only extra is a custom role holding `submit` on Attendance Request, *then* each gets `frappe.PermissionError`, no CSV, and one audit row `refused: no permission`; none of them triggers a `team_days` read. **Amended 8 Dec:** the list of callers who get a file is: HR Manager, HR User, System Manager, Administrator, **each with at least one Company User Permission or an active Employee record (or being System Manager or Administrator)**. A central HR caller is covered by AC-78 and AC-79, not here.
- **AC-17 [H] Guest.** *Given* no session, *when* the endpoint is POSTed over real HTTP, *then* status 401 or 403, no CSV, and no audit row. The endpoint is not `allow_guest`.
- **AC-18 [H + S] POST only.** *When* the endpoint is called with GET over real HTTP, *then* it is refused and nothing is built; *when* POSTed as an entitled user, *then* it succeeds. `frappe.allowed_http_methods_for_whitelisted_func[<the function>] == ["POST"]` (the pattern in `test_leaver_report_089.py`). No filter or person appears in any URL the client builds.
- **AC-19 [S] Same words for every refusal cause, and the refusal is logged to a file.** *Given* each of the role refusals in AC-16, *then* the sentence is identical regardless of cause. *And* a role refusal appends a line to the security logger's own file: the test reads the bytes back from the handler's `baseFilename` (the shape in `test_security_log_alv391.py`), because a test that patches `log_refusal` and asserts the call passes while the file stays 0 bytes (ALV-391). The refusal goes through `refuse()`/`log_refusal` in `hrms.alvoraa_hr_core.access`. **Amended 8 Dec:** "every cause" now means every cause **before** the caller is known to hold an HR role and `_may_review()` (line manager, employee, customer role, HR role without submit). A central HR caller has passed those, so it gets its own sentence (AC-78): it tells them nothing they cannot see by looking at their own screen, and it is the only way a hand-built call can learn why. It is still logged through `refuse()`/`log_refusal`, and the same file-bytes check applies.
- **AC-20 [S] Rate limit, 10 per user per 10 minutes.** *Given* the endpoint is under `_limited(SELF_KEY, "user", limit=10, window=600)` below `@frappe.whitelist(methods=["POST"])`, *then* `__alvoraa_limit__ == (SELF_KEY, "user", 10, 600)`; *when* an entitled user makes 10 calls in 10 minutes *then* all 10 succeed (seven stores in a row plus two retries is within it); *when* an 11th is made *then* it is refused with the too-many sentence (AC-55) and no CSV. **AMENDED 8 Dec 2026 (D-3, Surbhi): no audit row is written for this refusal** (the limiter refuses before the function body runs; a row per refusal would recreate the flood it exists to stop). Test: the 11th call over real HTTP gets 429 and the number of audit rows stays at 10. The limit is not on `team_days`.
- **AC-21 [S] The 92-day limit is the page's own, and there is no second cap.** *Given* From 2026-09-01, *when* To is 2026-12-02 (92 days apart, 93 days counted), *then* the export succeeds. *When* To is 2026-12-03, *then* it raises with exactly "Please choose a period of three months or less.", no CSV, one audit row `refused: too long`. *And* a structural test finds no numeric cap of its own in the export module (the refusal is inherited from `team_days`, never copied). **Break-test:** change `team_days`' 92 to 93, watch the over-cap case fail.
- **AC-22 [S] Only real chips.** *When* `only` is `held` or `bulk` (the manager's two other views) or any word that is not one of the five flag keys, *then* the endpoint refuses with a sentence and builds nothing (otherwise `team_days` would match no flag and return a header-only file that looks like "no days").
- **AC-23 [S] The second gate.** *Given* a caller who holds an HR role but for whom `_may_review()` is false, *then* the endpoint refuses before `team_days`' manager path can run. Both role gates are proven to refuse on their own (the HR-role gate and the `_may_review()` gate). **Second sentence RETIRED 9 Dec 2026 by Surbhi** (it read: "the endpoint also refuses when the reply's `everybody` is false"). Not a gap and not unbuilt: the requirement is withdrawn. *Why:* `_export_standing` returns `"yes"` only when `_may_review()` is true, and `team_days` chooses its HR arm from that same call in the same request, so `everybody` cannot be false for a caller the gate has already let through. The check would be unreachable code. Worse, re-reading `everybody` from the reply would make a second source of truth about who may export, which SEC-1 forbids. The architect (`05-review.md` section 9, item 2) and the security engineer (`06-security-review.md` section 2.3) reached this separately.
- **AC-24 [S] The button's flag and the gate cannot differ.** *Given* each caller in AC-16, *then* `team_days(...)["can_export"]` equals whether the endpoint lets them through. Both call one helper.
- **AC-25 [S + R] No `ignore_permissions` on a read.** The export module adds zero `ignore_permissions=True` to any read; the audit-row insert is the one allow-listed occurrence, matched by its line content, not by a count (SEC-8).

### US-4 · The audit row (PRIV-1, PRIV-2, PRIV-5, OPS-16)

- **AC-26 [S] The option is installed, not just written.** *Given* the migrated test site, *then* `frappe.get_meta("Alvoraa Photo Access Log").get_field("source").options` contains `Attendance export`. (Not the JSON on disk. An un-migrated option refuses every export.)
- **AC-27 [S] One row per successful call, read back from the database.** *Given* an entitled caller, *when* they export, *then* the row count with `source = "Attendance export"` rises by exactly 1, with `viewed_by` = the caller, `viewed_on_date` = today, and `reference_name` containing `made`, the period, the row count and the filters in words. The test calls `frappe.db.rollback()` first and reads the row after, proving it was committed. A mock of the writer is not an oracle.
- **AC-28 [S] Row first, and a failed write refuses.** *Given* the audit insert is made to raise, *when* an entitled caller exports, *then* a plain-sentence error is raised, the reply has no CSV, and no row exists. *And* a call-order test shows the audit insert happens before the CSV text is built and before anything is returned. This is the control; "a row is written" alone is not.
- **AC-29 [S] Refusals are recorded, once each.** *Given* a role refusal, a scope refusal, a cap refusal and a rate-limit refusal, *then* each of the first three produces exactly one row with its outcome word (`refused: no permission`, `refused: no permission`, `refused: too long`; and `refused: not company-limited` for a central login). The rows survive the request's rollback. **AMENDED 8 Dec 2026 (D-3, Surbhi): the rate-limit refusal writes NO row and no test looks for `refused: too many`.** The limiter refuses before the function body runs, and a row per refusal would put the flood back. The 429 still shows in the server logs. The original implementation risk is therefore closed.
- **AC-30 [S] No names.** *Given* an export with a named person and another with many people, *then* no field of any audit row (and no `security.log` line, if one is kept) contains any exported person's name or Employee ID or any column value; a named-person filter reads `person=yes`. The caller's own login is recorded.
- **AC-31 [S] A long branch name cannot refuse the export.** *Given* a Branch whose name is 120 characters, *when* it is the branch filter, *then* the export succeeds and `reference_name` is at most 140 characters, with the free-text parts cut and the outcome, period and row count intact.
- **AC-32 [S] Who reads the rows.** *Given* rows exist, *then* `frappe.get_list("Alvoraa Photo Access Log", filters={"source": "Attendance export"})` as System Manager returns them and returns none as store HR, company HR, central HR and a plain employee.
- **AC-33 [S] No job deletes them (PRIV-5, default pending Q-4).** A test reads `hooks.scheduler_events` and asserts no scheduled function deletes from `Alvoraa Photo Access Log` with `source = "Attendance export"`. If Surbhi sets a period instead, this becomes: seed an expired row, run the job, assert it is gone and a fresh one survives. *Searched:* the files that name the DocType (`employee_documents_read`, `expense_evidence`, `field_app_access`, `joiner_invite`, `register_notice`, `subscription`) read or write it; I did not read each in full and found no delete in a grep.
- **AC-34 [S] Rows and read time are in the row.** *Then* `reference_name` carries the row count and `read=<n>ms` for every outcome that got as far as reading (OPS-16, folded into the one durable row).

### US-5 · The file (SEC-11, SEC-12, PRIV-4)

- **AC-35 [S] The header is exactly this (17 names, amended 12 Dec).** `Record ID,Employee number,Name,Company,Branch,Department,Date,Status,Shift,First in,Last out,Hours,Punches,Counted,Late in,Left early,Needs a look`, in that order, after the BOM, as the first line. A test counts 17. **Amended 12 Dec 2026 (ALV-649):** `Counted` inserted at position 14, so `Late in`, `Left early` and `Needs a look` each move on by one. It was 16 names from 8 Dec to 12 Dec, and 15 before that.
- **AC-36 [S] The writer names every column.** A structural test shows the writer builds each row from the 17 named sources and never iterates the row dict (`for k in row`, `row.values()`, `dict(**row)`). **Break-test:** append `designation` to the writer and watch AC-35 and AC-36 fail.
- **AC-37 [S] Nothing it must not carry.** *Given* a person with a salary structure, an approved leave with a reason, a check-in with a geofence result and a photo, and **submitted attendance rows (so the file is non-empty)**, *when* exported, *then* the person's 3 rows are present and none of the marker strings (a distinctive salary figure, the leave reason text, the geofence text, the photo file name, the designation) appears anywhere in the CSV text.
- **AC-38 [S] Structure.** *Then* the first character is U+FEFF exactly once; every record ends in CRLF including the last; the number of CRLF equals `rows + 1`; no cell contains a CR or LF even when a Name or Department is stored with a line break in it; a value with a comma is quoted and round-trips through a CSV reader unchanged.
- **AC-39 [S] Formula guard, end to end.** *Given* an Employee named `=HYPERLINK("http://x","ok")`, an Employee number of `=2+2`, a Branch named `=1+1`, and a Department starting `+`, a Shift starting `-`, and a name starting `@` or a tab, *when* exported (and the files are non-empty), *then* every one of those cells begins with an apostrophe. *Unit tests* of the guard over each of `=`, `+`, `-`, `@`, tab and CR. **Break-test:** remove the `escape_formula_injection` wrap from the writer (D-5; this line first said `_csv_cell`) and watch the end-to-end case fail, not only the unit test. All 17 columns go through the guard, **including Employee number** (a stored number of `=1+1` is written `'=1+1`).
- **AC-40 [S] Cell forms.** *Given* rows covering each case, *then*: Date is `YYYY-MM-DD`; First in and Last out are `HH:MM` or empty, never `--:--`; Hours is a number with at most two decimals or empty when 0; Punches and Counted are each an integer (0 allowed), and Counted is never greater than Punches; Status is the stored word; Late in and Left early are `Yes`, `No`, or empty when Punches is 0; Branch is `No branch set` when empty; Department and Shift are empty when none; **Needs a look** is exactly the five words in 6.4 for the five flags (one row each), empty for `ok`, and **empty for any row with Status `Held`**. **Added 8 Dec:** Record ID is the Employee `name`, never blank; Employee number is the stored text or empty (AC-84); the **17** columns are in the AC-35 order on every row. **Added 12 Dec (ALV-649):** Counted is a whole number, never blank on a row `team_days` built.
- **AC-41 [S + J] Hindi and Punjabi names read.** *Given* employees `सुनील कुमार` and `ਹਰਪ੍ਰੀਤ ਸਿੰਘ`, *then* the saved file's first three bytes are `EF BB BF` (once, not doubled), the names round-trip as UTF-8, and the browser does not add a second mark (the file is the reply's text, written as UTF-8 by the `Blob`).
- **AC-42 [S] File name.** *Then* the name is `attendance_<from>_to_<to>` then the optional parts then `_<YYYY-MM-DD-HHMM>.csv`; it contains **no** person's name or ID even when the file is one person's days (the token is `1-person`); it contains no non-ASCII character; a Devanagari-only branch name is left out of the name and still appears in the Branch column; it includes the period and the time.
- **AC-43 [S] Late in and Left early are what 6.4 says.** *Given* an arrival 5 minutes after shift start with a 10-minute grace and Frappe's own `late_entry` flag set to 1, *then* Late in is `No` (the grace rule decides). *Given* an exit 2 minutes early with `early_exit` = 1 and the same person's Late in `No`, *then* Left early is `Yes` (Frappe's flag decides). This test documents the difference so nobody "fixes" one column to match the other by accident.
- **AC-44 [S] The file's words are the screen's words.** A drift test reads `TR_FLAGS` out of `portal.js` and asserts the server's five-word map equals it key by key, **except** that the file always says "Absent: too few hours" where the screen may say "Absent: under N hours worked" (ALV-211). That one difference is intended and is listed in 10.10.

### US-6 · The button and its words (PRIV-3, D-A, D-D, design 4.1 and 4.2)

- **AC-45 [J] Rest.** *Given* an HR Manager on a 1,440 px screen with 1,243 matching days, *then* at the right end of the chips row (where "Fix for several people" sits) a `btn btn-outline btn-sm` reads **"Download 1,243 days"** (Indian thousands comma), with a small download icon that is `aria-hidden`; with 1 day it reads "Download 1 day"; N is `trState.data.total`.
- **AC-46 [J] Phone.** *Given* a 390 px screen, *then* the same button is present, full width, at least 44 px tall, and the honesty line is shown beneath it (D-A, Surbhi 8 Dec). Option B (the "open on a computer" sentence) is not built.
- **AC-47 [J] No button where the server says no (amended 8 Dec).** *Given* `can_export` is false **and `export_blocked` is false** (line manager, plain employee, customer role, HR role without submit), *then* nothing is drawn: no button, no sentence, no note. *Given* `can_export` is false and `export_blocked` is true (central HR), *then* the button is absent and AC-82's sentence is drawn instead. A test shows the two cases side by side: a sentence must not appear for the line manager, who must not be told that a download exists.
- **AC-48 [J] Not on the wrong views or in the wrong moments.** *Then* no button while `trState.only` is `held` or `bulk`; none while the page is loading (the slot is cleared at the start of a load, so a stale count cannot be pressed); none while the page is showing its own refusal. *Given* From 100 days before To, *then* the body shows "Please choose a period of three months or less." and the download slot is empty. (`trLoad`'s error path today leaves the previous chips row on screen.)
- **AC-49 [J] Nothing to download.** *Given* a filter with 0 days, *then* in the button's place the plain text "No days to download for these filters." and no button.
- **AC-50 [J] The honesty line**, directly under the chips row, 12 px, secondary text colour, one wrapping line, built from what is chosen, defaults not repeated. With nothing chosen and the default period: *"Active employees only: people who have left are not in the file, so payroll may count more · 16 Nov – 30 Nov 2026 · sorted by person, then date · downloads are logged"*, followed on their own lines by the grace sentence, exactly: *"“Late in” and “Left early” each allow grace minutes, set separately. “Left early” is only marked on shifts set up to track it — where it is not, the column reads “No” for everyone."* and then the branch sentence, exactly: *"Branch is each person's branch today, not where they sat on the day."* (Surbhi's decision, 9 Dec, Q-17). **Amended 12 Dec 2026 (ALV-649), on her go-ahead:** a fourth line follows, exactly: *"“Punches” is every scan the machine saved. “Counted” is how many of them count: a reader often reads one card twice, and scans a moment apart count as one. An odd “Counted” is why a day is held."* It is there because this slice exists only because HR met a number they could not explain; printing a second number without saying what it means would move the same question one column along. Character-identical in `portal.js` `trDlLine()`, `hi.csv` and the test that pins it. **Layout, as built (four lines since 12 Dec):** three lines, not one: (1) the chosen-filters line joined by " · ", (2) the grace sentence, (3) the branch sentence, and since 12 Dec (4) the Punches/Counted sentence. The words "one wrapping line" above describe the first line only; whether the three lines should be one block or fewer lines is a design judgement, open point Q-18. **The grace sentence is the shipped and agreed wording, character-identical in the prototype, `portal.js` (line 18929 on the build branch) and `hi.csv` (checked by the architect; the English and Hindi lines in the prototype and `portal.js` were also seen by me). Do not write a third variant.** It replaces the earlier shorter text ("Late in follows your company's grace rule. Left early is the attendance record's own flag."), which was **wrong about how the product behaves**: "Left early" does allow grace, but only on a shift that ticks `enable_early_exit_marking` (it then uses that shift's `early_exit_grace_period`; read in hrms `shift_type.py` lines 285 and 287). Where a shift does not tick it, the column reads "No" for someone who left two hours early. The second sentence is there to say so (decision D-2, 8 Dec). Then: if `branches_limited_to` is not null, add "Your branches only (A, B)"; if a branch, department, chip is chosen, name it; if a person is chosen, name them (on this screen only; never in the file name); sort says "date, then person" when Group by is Date. Not a dialog, not a tick box. **The added sentences are a departure from the first prototype; Surbhi accepted them on 8 Dec (Q-3, and D-2 for the grace wording) and the prototype now carries the grace sentence.**
- **AC-51 [J] Working.** *When* pressed, *then* at once (before the reply): the button stays in place, is disabled, shows a spinner and "Preparing 1,243 days…", has `aria-busy="true"`, and beneath it a polite live region reads "Preparing your file. It is built fresh from what you chose, so it holds the latest punches. Large periods take longer. You can keep working." A second press sends nothing (the control is disabled), proven by counting requests.
- **AC-52 [J] Done.** *When* a checked reply has been saved, *then* the button returns to Rest and a green-edged polite live region reads "Downloaded: 1,243 days", the file name from the reply, then "Share it only with people who need it." It stays until a filter changes. **No timer.** The number comes from the reply's `rows`.
- **AC-53 [J] Failed.** *When* the call fails for a network or server reason (offline, 502, 504, unreadable or failed-check reply), *then* a red-edged `role="alert"` line reads "The file could not be made. Nothing was downloaded. Check your connection and try again. If it keeps failing, tell your administrator the time HH:MM." with a "Try again" button; filters are kept; no file is saved; **no "Downloaded" line is shown**. *When* the server refused in its own words (scope, role, cap, audit could not be written), *then* the same red line shows the server's sentence instead of the connection advice, and "Try again" is shown only when the refusal is not a `PermissionError`.
- **AC-54 [J] A filter changed while working.** *Given* HR presses the button then changes Branch before the reply, *then* the file, its name and the Done line are those of the filters at the click. The Done line names that file, so a mismatch with the new screen is visible, not hidden.
- **AC-55 [J + S] Too many downloads.** *When* the server refuses with the rate-limit code, *then* the red-edged line reads "You have made 10 downloads in the last 10 minutes. Please wait a few minutes and try again. Your filters are kept." No minute count is promised, because the client does not receive one (`gpErr` does not carry `retry_after_s`). **This differs from the prototype's "about 4 minutes"; Surbhi accepted that on 8 Dec (Q-3).** The button is not removed in advance; the sentence comes only after a refusal. **AMENDED 9 Dec 2026 (Surbhi's decision; the original was agreed in good faith at the spec gate, so this is a change, not a correction of an error): after this refusal there is NO "Try again" button.** The message stays as written above. *Why:* pressing it would be refused again while the 10-minute window is still open, so it offers an action that cannot work, which is against the slice 008 pattern. **Not to be built: a countdown, a timer, or any "try in N minutes".** The server sends no remaining wait, so any number would be invented; her words were to hide the button, not to add a timer. *Oracle:* after a rate-limit refusal the filters are kept, the red-edged line shows, and the DOM holds no Try again control; after an ordinary Failed (AC-53) Try again is still there. The prototype (v3) is being redrawn by the designer; the engineer is changing `portal.js`.
- **AC-56 [J] Leaving the panel while it works.** *Given* HR starts a download and opens another screen, *when* the reply arrives, *then* the file is saved (they asked for it) and the Done line is drawn only if the Attendance panel is still on screen. No error appears on the other screen.

### US-7 · Long waits, cut replies (OPS-9, OPS-10, OPS-15)

- **AC-57 [J] A 25-second export does not look like a failure.** *Given* the endpoint takes 25 seconds, *when* HR presses the button, *then* at 16 s, 20 s and 24 s the control is still in the Working state, disabled, with no failure line; at 25 s the file is saved and Done is shown. *And* exactly one POST was sent and the server wrote exactly one audit row. *Oracle:* a stubbed endpoint with a fake clock, counting requests. The fix waits on `e.late` after a `kind: "timeout"` rejection; it changes no shared code (`CALL_LIMIT_MS`, `WRITE_CALL`, `gpFetch` unchanged: AC-62).
- **AC-58 [J] No second build.** *While* the call is out, a click, a double click or a keyboard activation on the button sends nothing.
- **AC-59 [J] A dead call ends cleanly.** *Given* the endpoint answers 504 or 502 with an HTML page, or the connection drops, *then* the Failed state of AC-53 appears, the button is back, filters are kept, nothing is saved. A late rejection of `e.late` after a timeout does the same.
- **AC-60 [J] A cut reply never looks like success.** *Before saving*, the client checks that the reply is an object whose `csv` is a non-empty string; whose first character is U+FEFF; whose first line after it is exactly the **17-name** header (AC-35, AC-86); whose count of CRLF equals `rows + 1`; and whose `rows` is a non-negative integer. *Given* each of these replies: `undefined` (what `gpFetch` resolves when `gpSend` swallows a JSON parse failure and returns `{}`), `{}`, `{"csv": ""}`, a `csv` without the BOM, a `csv` without the header line, a `csv` with an **older header** - the 15-name or the 16-name one (this catches a client and server that drifted apart), a `csv` one data line short of `rows`, then each shows the Failed state, saves **no** file and shows **no** "Downloaded" line. *Control:* a good reply in the same test saves.
- **AC-61 [S] The server holds the same line.** *Then* the endpoint's reply has `rows` equal to the number of data lines in `csv` and to `team_days`' `total`; if they could differ it refuses.
- **AC-62 [R] Shared timing untouched.** The diff changes no line of `CALL_LIMIT_MS`, `WRITE_CALL` or `gpFetch`. (Review check: changing them would move the timeouts of every other panel.)

### US-8 · AR1, the stuck filter (ALV-619)

**CONFIRMED.** Reproduced in a browser by the requester on 8 Dec 2026 (local bench, HR Manager): choosing Branch "PPJ Ambala City" removed the Branch box from the bar while `trState.branch` stayed set, with no "All" option and nothing showing a filter was on. This block supersedes "not confirmed yet" in `00-decisions.md`. I did not re-run it myself; the cause is read in `trBar` and the symptom is the requester's browser result.

- **AC-63 [J] A chosen filter stays visible.** *Given* the Branch box is drawn with two branches, *when* HR chooses one, *then* the Branch box is **still drawn**, shows that branch as selected, the first option is "All", and the honesty line names the branch.
- **AC-64 [J] "All" clears it.** *When* HR chooses "All", *then* `trState.branch` is empty, the page reloads unfiltered, the box lists every branch the caller may see again, and the pager total returns to the unfiltered number.
- **AC-65 [J] Department behaves the same** (AC-63 and AC-64 with the Department box).
- **AC-66 [J] No box where there is no choice (control).** *Given* a store HR person with exactly one branch and nothing chosen, *then* no Branch box is drawn (the "one department is not a filter" rule stays).
- **AC-67 [J] A stale choice cannot hide.** *Given* a branch is chosen, *when* HR leaves the Attendance panel and comes back (`trState` persists), *then* the box is drawn with the chosen value.
- **AC-68 [J] Both at once.** *Given* a Branch and a Department are both chosen, *then* both boxes are drawn and each can be cleared on its own.
- **AC-69 [J] No regression.** The existing `portal_bulk_fix_096_test.js` passes; the Person box, Group by and chips behave as before.

### Cross-cutting

- **AC-70 [J + D] Strings.** Every new user-facing string goes through `drT`, with a row in `translations/hi.csv`, and a `hi.csv` row exists for every server sentence in section 12 as well as every `drT` string (the rule that was broken, see below). The Hindi is **machine-drafted** and flagged for a native reader (release gate G-R4). Column headers, `Yes`/`No`, Status words and the file name stay English by decision (brief: "headers stay English"). **Added 8 Dec:** the no-download sentence of AC-82 has a `hi.csv` row, machine-drafted and in G-R4's list. The file's headers (`Record ID`, `Employee number`) stay English.
  **The string-test pin RETIRED 9 Dec 2026 by Surbhi.** It would have pinned the English and Hindi of "downloads are logged" against the audit row. *Why:* a test on the wording cannot detect the thing it guards, which is the mechanism changing (the row written before the bytes). The mechanism is proved by AC-27 and AC-28, which the architect re-ran green. PRIV-3 is discharged by that mechanism, not by a wording test.
  **Found and fixed, not closed silently:** the architect found six server sentences with no Hindi row at all (`05-review.md`, finding m1), which broke the rule in this AC and in section 12. They are: "You cannot download the attendance list"; "Choose Everything or one of the day types"; "The file was not made because"; "The list changed while the file was being made"; "You have made 10 downloads"; "The download could not start because". The engineer is adding the rows (machine-drafted, so they join G-R4's list). **Status: found, fix in progress; confirm the rows exist in `hi.csv` before release.** The rule stands: no new string without a row.
- **AC-71 [J] Accessibility.** The control is a real `<button>`; focus ring visible; Working is `aria-busy`; Done and refusals are in a polite live region and Failed is `role="alert"`; every state has words beside its colour or icon; touch targets are 44 px on a phone; text is not below 12 px. Contrast of secondary text on the page background in both themes was **not re-measured** by me (design tokens).
- **AC-72 [J] The Hindi strings fit.** Hindi runs about 30% longer; the honesty line wraps without hiding the button or clipping on a 390 px screen.
- **AC-73 [D] The customer paragraph exists (PRIV-6).** One paragraph is written for the customer to lift into their own employee notice, in a named file (`docs/security/questionnaire-answers.md` does not exist on `origin/dev` and must be created, or the paragraph goes elsewhere: Q-9). It says: HR roles can download attendance facts for the people they are entitled to see; every download is recorded with who, when and what filters; the file has no pay, leave reason, location or photo; **once downloaded the file is in the customer's hands and outside our controls, including any copy on a personal or shared device**; "made" in our record means prepared, not proven delivered; the Desk export of Attendance is a second door recorded only by Frappe's own `Access Log`. It states that we are assumed to be the processor `[ASSUMPTION: counsel]`, and does **not** describe DPDP ss.3-17 as already enforceable (they commence about 13 May 2027).

### Also (added so no SEC, OPS or brief item is left without a test)

- **AC-74 [J] Group headings say what they count.** *Given* more matching days than fit on one page, *then* each group heading reads "13 days on this page" (or "3 people on this page" when grouped by date); with everything on one page it reads as today ("13 days"). Built as drawn in the prototype; Q-11 (D-F) closed: Surbhi chose to build it, 8 Dec 2026.
- **AC-75 [S] Nothing is written to disk and nothing new is kept (SEC-7, OPS-5).** *When* an export succeeds, *then* the set of `File` rows is unchanged (compared by name, **not** by counting a User's Files, because saving a User inserts one), nothing is written under the site's `public/files` or `private/files`, no cache entry holds rows, and the reply carries the bytes. A structural test finds none of `is_private`, `save_file`, `attach`, `open(`, `tempfile` in the export module.
- **AC-76 [H] The reply is never cacheable (OPS-11).** *Then* the HTTP response has a `Cache-Control` containing `no-store` and not `public`.
- **AC-77 [R] No infrastructure change (OPS-17 a, b).** The diff touches no `deploy/nginx.conf`, compose file, Dockerfile, volume, queue, worker or dependency, and adds no migration patch (the only schema change is the one `source` option in the DocType JSON).

### Added at the spec gate, 8 Dec 2026 (AC-78 to AC-86)

**Central HR is blocked from the download (Q-5; stories US-3 and US-6).**

- **AC-78 [S + H] The server refuses a central login, and the refusal is proved by a call, not by a hidden button.** *Given* an HR Manager with **no** Company User Permission, **no** active Employee record and no Branch permission (so `permitted_companies()` is `[]`), and a fixture where `team_days` for them would return 12 rows, *when* they call the export endpoint with valid filters (over real HTTP as well, so the button's absence is not what is being tested), *then* the endpoint raises `frappe.PermissionError` with exactly: **"Downloading is not available for a login that is not limited to a company. Ask your administrator."**, the reply has no `csv`, **`team_days` is never called** (a call-order check), exactly one audit row exists with outcome `refused: not company-limited`, and a line is appended to the security log file (bytes read back, as AC-19). Repeat for HR User alone, and for a caller holding both roles.
- **AC-79 [S] The control that stops AC-78 passing for nothing.** In the **same test**, *given* the same HR Manager *after* a Company User Permission on company A is added: the export **succeeds** with exactly the company-A people (9 rows from the AC-8 fixture; non-empty) and the audit row says `made`. *Then* delete that permission again: the next call is refused as in AC-78. *And* in the same run, System Manager and Administrator get the 12-row file. A test that only shows the refusal can pass against a gate that refuses everybody; this pair cannot.
- **AC-80 [S] The Employee-record fallback counts as limited.** *Given* an HR User with **no** Company User Permission but an **active** Employee record in company A, *then* `permitted_companies()` is `[A]`, the export succeeds, and the file holds only company-A people. *When* that Employee is set to `Left`, *then* the next call is refused as in AC-78 (this is the Q-15 case). This pins the exact boundary of "central", so it is not left to the engineer to guess.
- **AC-81 [S] The flags and the gate cannot differ.** *Given* each caller in AC-16, AC-78 and AC-79, *then* `team_days(...)["can_export"]` equals whether the endpoint lets them through (extends AC-24), and `export_blocked` is true **only** for the central caller: false for a line manager, an employee, a customer role, an HR role without submit, and every entitled caller.
- **AC-82 [J] The sentence appears in the button's place.** *Given* a central HR login (`export_blocked` true) on a 1,440 px screen **and** on a 390 px screen, *then* in the slot where the button would sit (right end of the chips row; below the chips on a phone) the plain text **"Downloading is not available for a login that is not limited to a company. Ask your administrator."** is drawn, in the same style as "No days to download for these filters." (AC-49), not in a tooltip, not hover-only, not in a toast that vanishes, and no download button, no honesty line. It is drawn whenever the team page has loaded, **including when there are 0 days**, and is not drawn on the manager's Held or bulk view. It is wrapped in `drT`, has a `hi.csv` row (AC-70), and is read by a screen reader as ordinary text. *Why it is an acceptance criterion and not copy:* an absence that looks like a fault is the ALV-619 failure; the human oracle is that someone seeing this screen for the first time can say why there is no button. The designer chooses weight and position; **the words are Surbhi's and must not change without her**.

**Both identifiers in the file (Q-6; story US-5).**

- **AC-83 [S] Two columns, two different things.** *Given* two people: `PPJ-0010` with Employee number `1043`, and `PPJ-0011` with Employee number `A-77`, each with 3 submitted rows, *when* System Manager exports, *then* the header has `Record ID` first and `Employee number` second; `PPJ-0010`'s rows have `PPJ-0010` in column 1 and `1043` in column 2 (and not the reverse); `PPJ-0011`'s rows carry `PPJ-0011` and `A-77`; there are 6 data rows (non-empty). *Break-test:* swap the two sources in the writer and watch this fail.
- **AC-84 [S] A blank Employee number.** *Given* a person whose `employee_number` is empty, *then* their 3 rows are **still in the file**, column 2 is an empty cell (two commas in a row, not `None`, not `0`, not the Record ID, not a dash), and column 1 carries their Record ID. The file never fills it in and never refuses because of it. *Control:* a person in the same file with a number has it.
- **AC-85 [S] A duplicated Employee number.** *Given* two different people whose `employee_number` is the same value `1001`, each with 3 rows, *then* the file has **6 rows**, both people's rows carry `1001` in column 2, their Record IDs in column 1 are different, and the reply's `rows` is 6 (nothing merged, dropped or de-duplicated). *Therefore* a reader who must tell them apart can, by column 1. The file carries no warning about duplicates (it may have no title rows).
- **AC-86 [S] The header lives in one place for the server and one for the client, and a test makes them agree.** A drift test reads the 17-name header from `portal.js` (the client's reply check, AC-60) and from the server module and asserts they are equal in order, so a column change on one side cannot leave the client rejecting every good file. (Extends AC-44.)

## 10 · Edge cases that can happen here

1. **Joiners and leavers.** A leaver is not in the file (Active only; AC-7) and the line says so. A mid-month joiner has rows only from their first attendance record.
2. **Rows are Attendance records, not calendar days.** A holiday or weekly off with no Attendance row is not in the file. "412 days" means 412 rows. A payroll day count may differ.
3. **Half days** carry Status `Half Day` and the flag "Short hours".
4. **Night shifts.** The Date is the Attendance date; Last out may be a time after midnight on the next day. Times are `HH:MM` only, as on screen.
5. **A correction after the file was made.** The file is a snapshot. Its name carries the time it was made. A punch that arrives later is not in it (CF-5).
6. **Cancelled or amended attendance.** Only submitted rows (`docstatus = 1`) are read, as on screen. A cancelled row is not in the file; an amended one is.
7. **Two downloads at once.** Two tabs, or two HR people: two files, two audit rows. The rate limit (10 in 10 minutes per user) bounds it. A double click in one tab sends one request (AC-58).
8. **A re-hired person** with a new Employee record is a second Employee ID in the file. We do not join them.
9. **Held days and "Needs a look".** The file leaves it **empty** for any row whose Status is Held, as agreed in design. **The screen may still print "No clock-out" on a Held day for an HR login with no Employee record**, because the screen hides that word using `hdl.data.hold_on`, and `held_days` returns `hold_on: False` when the caller has nobody reporting to them. (Read in `held_team.py`; **inference, not seen in a browser**.) The file is therefore consistent for everyone, and the screen is the odd one for those logins. Not fixed here (Q-8). A company that later switches the hold off leaves old days as `Held`; the file shows the word and no money (CF-3).
10. **"Absent: under N hours worked".** The screen may say this for `absent_short` when the shift sets a threshold (ALV-211). The file always says "Absent: too few hours", one fixed word per flag so it can be filtered in Excel. A named, deliberate difference from the screen.
11. **An export with zero rows**, only reachable by a hand-built call or a race: a header-only file, `rows` 0, a `made` row with 0 rows. No special case.
12. **The list changes between the page load and the click.** The button said 412; the file may hold 409. The Done line and the audit row use the file's own count. Accepted (it is a snapshot); AC-4 is asserted on unchanging data.
13. **The branch is today's branch.** A person transferred mid-month has all their old days under the new branch. Said on screen (AC-50); not fixed.
14. **No manager, circular reporting line.** Not relevant: HR's path does not read the reporting line.
15. **Time zones.** First in and Last out are the stored times as the screen shows them; no conversion. The file name uses the site's local time.
16. **Bulk import, concurrent approval, negative balances, carry-forward.** Not applicable: nothing here writes or reads balances.
17. **A person with no Company or Branch entitlement and no HR role** is refused before any read.
18. **A central HR login on a tenant where company permissions were never set.** Every HR account there is central and none can download. The screen works; the sentence shows; no ticket should be needed (AC-82). Release gate G-R9.
19. **A store HR person is made central by a change elsewhere** (their Company permission is removed, or their Employee leaves with none). The next press is refused and the sentence appears. Nothing is cached about the gate; it is asked on every call (AC-79).
20. **A blank or shared Employee number** (AC-84, AC-85). Payroll that joins on it will see empty cells or one number on two people; the Record ID is the safe join. Said once, here and in the customer paragraph, not in the file.
21. **An Employee number with leading zeros** (`00123`). The file keeps them; Excel may drop them on double-click. Not fixed.

## 11 · Non-functional requirements for this slice

Numbers from `nfr-budget.md` and `07-devops-inputs.md`. DevOps' timings were measured on the local bench (ppj.localhost, Mac, a busy machine); **the shape transfers, the seconds do not**; production hardware was not checked.

| # | Requirement | Number | Label |
|---|---|---|---|
| N-1 | Volume the design must carry | 15,000 rows a month and 46,000 a quarter at DTC (500 people, upper bound); 24,259 rows is the real 93-day maximum on PPJ | estimate (arithmetic from "363 people"); PPJ proven |
| N-2 | Server time for the worst allowed export (93 days, whole company) | PPJ 24,259 rows: 2.5-3.6 s quiet, 9-19 s on a loaded machine. DTC about 34,000 rows: 4-6 s quiet, up to about 27 s loaded. **Hard limit: under 30 s** (`nfr-budget`: audit export). nginx and gunicorn kill at 120 s | measured at PPJ; DTC estimated |
| N-3 | What the user sees while waiting | The Working state at once. **Not** the 2.5 s employee-facing budget: this is an HR download. Slow 3G transfer at DTC size about 11-18 s on top (estimate). No limit shown to the user | `nfr-budget` §2 "report ... or a visible progress state" |
| N-4 | Memory in one request | about 5.2 KB per row, about 250 MB at 34,000 rows, about 1 GB at 186,000. No container limit is set. Re-measure when a tenant nears 1,000 active people (P3) | measured at 24,259 |
| N-5 | File size | about 152 B per row at 17 columns (was 150 B at 16, 130 B at 15; Counted adds one or two bytes a row, estimate): about 4.4 MB at 34,000 rows; nginx gzip makes the transfer about 0.5-0.9 MB | measured, then estimated |
| N-6 | Page size on screen | unchanged: 50 per page. The download never renders rows | |
| N-7 | Background job or queue | **None.** Synchronous. No queue, no stored file | OPS-1 |
| N-8 | Rate limit | 10 per user per 10 minutes, on the endpoint only | OPS-14 |
| N-9 | Worst-case query | the same as one page click today: `team_days` already reads the whole range and slices afterwards (DevOps proved this by timing: page of 50 about as slow as all rows) | measured |
| N-10 | Seeded test volume | the export tests and one timing check run on a site seeded at DTC size (24,000 rows or more), not three rows (`nfr-budget`). The 2,000-row clip test (AC-3) needs at least 2,100 matching days | |
| N-11 | Retention | File: none on our side. Audit row: kept, no purge (default; Q-4) | |
| N-12 | Personal data in the file | Columns 10-17 are behavioural or judgemental data about a named person (`01c` §2). Protected by role, scope, the 17-column limit and the row; not by anything once it is downloaded | |
| N-13 | Where a crash could leak | an unhandled error inside the CSV loop is written to Error Log with local variables (DevOps FYI). `team_days` already holds the same rows in locals; not new. How much of a long value Frappe cuts off: not checked | |

## 12 · Migration, messages, localisation, audit

**Migration and backfill.** Nothing to create, default or recompute. One schema change: the `source` option, applied by `bench migrate`. **Order matters (G-R3):** migrate before or with the code, because the export writes the row first and a missing option refuses the export. If the code goes first, the button refuses everybody with the audit sentence below. It fails closed and harms no data. Rollback: redeploy the previous image tag (it must exist in the package the server pulls from). Nothing to undo in data. The extra Select option and any audit rows already written stay, harmlessly.

**Messages (exact copy).** There are no emails and no notifications. Every string below is new, goes through `drT` (client) or `_()` (server), and gets a `hi.csv` row.

| Where | Copy |
|---|---|
| Button | "Download 1,243 days" / "Download 1 day" |
| Working | "Preparing 1,243 days…" and "Preparing your file. It is built fresh from what you chose, so it holds the latest punches. Large periods take longer. You can keep working." |
| Done | "Downloaded: 1,243 days", the file name, "Share it only with people who need it." |
| Failed | "The file could not be made. Nothing was downloaded. Check your connection and try again. If it keeps failing, tell your administrator the time 11:42." and "Try again" |
| Nothing to download | "No days to download for these filters." |
| Too many downloads | "You have made 10 downloads in the last 10 minutes. Please wait a few minutes and try again. Your filters are kept." |
| Honesty line | AC-50 |
| Server, not allowed (role or review failures) | "You cannot download the attendance list. If you think you should be able to, ask your administrator." (read from `attendance_export.py` line 86, 9 Dec; this row first said "You are not allowed to download this report.", which the product does not say) |
| **Server and screen, central login (added 8 Dec, Surbhi-approved words)** | "Downloading is not available for a login that is not limited to a company. Ask your administrator." |
| Server, audit write failed | "The file was not made because the download could not be recorded. Nothing was downloaded. Try again, and if it keeps failing tell your administrator the time." (`attendance_export.py` line 190; the earlier text here was not what ships) |
| Server, list changed under it (AC-3) | "The list changed while the file was being made. Press Download again." (`attendance_export.py` line 106) |
| Server, not a real chip (AC-22) | "Choose Everything or one of the day types shown, then press Download again." (`attendance_export.py` line 75) |
| Server, a filter was not text (added in the build; a request no screen sends) | "The download could not start because a filter was not text. Reload the page and try again." (`attendance_export.py` line 71) |
| Server, period too long | "Please choose a period of three months or less." (inherited word for word) |

**The table above was checked against `attendance_export.py` on 9 Dec 2026** (the four rows that differed are corrected; the "too many downloads" sentence at line 60 and the central-login sentence at line 82 already matched). If code and this table disagree again, the code is what ships and what has Hindi rows; fix the table.

**One known untranslatable sentence, left as it is on purpose (decision recorded so it is not rediscovered as a bug).** The "You have made 10 downloads..." sentence is passed to the rate limiter as a fixed `message=`, and the limiter does not run it through `_()` when it refuses, so it would stay English if Hindi were switched on. The one-token fix is `message` to `_(message)` in `field_app_limits.py`. The architect's verdict (9 Dec) is that leaving it was the right call and that it gets **no ticket of its own**: nobody could close one until a Hindi reader exists. The note belongs on **ALV-462** (Hindi is set for nobody today), where whoever switches Hindi on will find it. The same pattern is in **three** places, not five: `held_team.py` (twice) and `hr_api.py` (once); `field_app_join.py` passes no `message=` to any of its eight decorators (proven by the architect; the comment in `attendance_export.py` that said otherwise is being corrected by the engineer). This spec makes no five-site claim.

**What a message must never leak.** No employee name or ID in any refusal, any audit field or any file name. A refusal never says which person or which store was refused.

**Localisation.** Strings as above. Dates on screen use the portal's existing format; the **file's** dates and times are `2026-11-16` and `09:07`, a deliberate exception to the portal's one date format, because Excel sorts them and machines read this file. Indian thousands comma on the button. Hindi is machine-drafted; **a native reader must approve it before release** (G-R4). **Rule: every string, client (`drT`) or server (`_()`), gets a `hi.csv` row, with no exceptions for "error" sentences.** Gap found by the architect and recorded here so it is not silently closed: six server sentences had no row (AC-70 lists them); the engineer is adding them, 9 Dec. The test that would have caught it is the existing check that every `drT`/`_()` string has a row, not a wording pin (the pin was retired). The file's headers, Yes/No and Status words stay English.

**Frontline and mobile.** The employee has nothing on their screen. An HR person on a phone has the full-width button (D-A, Surbhi's decision with the risk named: a file can land on a shared handset, R1). Offline: `gpFetch` rejects at once and the Failed state shows.

**Audit and traceability.** Reconstructable a year later from the audit row: who, when, period, filters in words, row count, scope, outcome, read time (AC-27, AC-34). Not reconstructable, and said so: which employees were in the file (PRIV-2 forbids recording that), and whether the file arrived. The employee's record is changed by nothing here.

## 13 · Prototype parity (prototype-v1, 8 Dec 2026)

> **9 Dec 2026: the agreed picture is now prototype v3** (`01b-ux-design.md`, "Prototype v3"). v2 matched the build and the spec gate; v3 removes the Try again button from the too-many state (AC-55 amended). The table below compares against v1 and is kept as the record of the six departures; where it describes the too-many state, AC-55 as amended wins.

The prototype is the agreed picture. **Surbhi accepted all six departures listed below on 8 Dec 2026 (Q-3) and the prototype is being updated to match, so after that update the spec and the prototype agree.** Until the updated prototype is shown, the engineer builds from this table. The prototype also has to gain the 17-column file view (Record ID and Employee number) and the no-download sentence for a central login (AC-82); those two are Surbhi's answers, not departures by me. Nothing is silently changed.

| Prototype shows | This spec | Why |
|---|---|---|
| Persona "HR User with the company's own role": no button, sentence "Downloading is for HR Manager and System Manager. To get it, ask your administrator." | **HR User gets the button** (requirements gate, Q1). **The old sentence is not built.** A **different sentence** is built for a different person: a central login, in the button's place (AC-82; Q-1 reversed and Q-5) | Superseded decision; Q-5 gives the sentence a new job |
| State "Period too long" and a "Download cap (days)" switch at 31 | **Not built.** The page's own 92-day sentence shows and the download slot is empty (AC-48). The 92-day default view is exactly what Surbhi approved | Decision: inherit 92, no second cap (OPS-13; design 4.3 says delete it if the cap is 92) |
| Too-many state: button replaced by "Download, paused for a few minutes" plus "... again in about 4 minutes" | The button stays; after a **refusal** the sentence in AC-55 shows, with **no minute count** | The client does not receive the wait (`gpErr` does not carry `retry_after_s`). A number it cannot know would be invented. The "10" is now the real limit, no longer a placeholder |
| "On a phone" option B (no button, a sentence) | **Not built** | Surbhi, D-A |
| Honesty line without the last two sentences | **Adds** the branch sentence and the grace sentence in its shipped wording: "“Late in” and “Left early” each allow grace minutes, set separately. “Left early” is only marked on shifts set up to track it — where it is not, the column reads “No” for everyone." (agreed D-2, 8 Dec; character-identical in prototype, `portal.js`, `hi.csv`) | The brief says branch-today and the leaver limit are "said on screen"; the prototype's line does not say branch-today. The Late in / Left early difference is the decision asked of me (6.4) |
| Chip names in the file name from the screen's words | Same result; the server builds the name | One place to test, one clock |
| Sort in the prototype: name, then date | Name, **then Employee ID**, then date | Two people can share a name |
| "Needs a look" demo flags Absent and Short hours only | All five words | The prototype is a sample |
| Review-bar controls (persona, device, state, theme, AR1 toggle, cap) | Scaffolding, not product | |

## 14 · Compliance-impact sub-analysis (I am not a lawyer. Nothing here is a legal ruling.)

### 1 · Data touched

| Field / object | Sensitivity class | Purpose it was collected for | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Record ID, Name, Company, Department, Shift | internal / personal | identify and group | the employer's employment purposes `[not recorded in the repo; counsel]` | No. New **copy**, on a portal surface for the first time (Employee ID, Company) |
| **Employee number** (new column, Q-6) | internal; **not** a statutory ID (it is the company's payroll number, not Aadhaar, PAN or UAN) `[ASSUMPTION: DTC does not store a statutory number in it. Release check below]` | match the file to payroll | same | No (already on the Employee record; new **copy** on a portal surface) |
| Branch | personal (location of work) | per-store lists | same | No |
| Date, Status | personal in context (attendance fact) | the ask | same | No |
| First in, Last out, Hours, Punches | personal, behavioural | the ask | same | No |
| Late in, Left early, Needs a look | personal, judgemental | explain a day | same | No. Late in is the existing grace rule's result |
| Audit row (login, time, filters, count) | personal data about an HR user | detect misuse; answer "who took it" | the customer's own security interest `[counsel]` | **Yes**, one row per call. Why it cannot be done without: counsel's standing rule "every export logged", and Surbhi's 19 Nov decision "no export through the product without a record" |

**Why nothing else is collected:** pay, reason, GPS, photo and designation are excluded by SEC-12 (AC-36, AC-37).

### 2 · Obligations engaged

| Obligation | Source | What this slice must do | Feature that does it |
|---|---|---|---|
| DPDP Act 2023, reasonable safeguards, purpose limitation | `security-compliance-baseline.md` §2, **verified 24 Aug 2026, now stale by our own 90-day rule**; commencement of ss.3-17 about 13 May 2027 (re-checked 23 Nov). **Not enforceable yet** | Scope, a record, no data beyond the purpose | AC-9..16, AC-26..30, AC-36..37 |
| CERT-In Directions (28 Apr 2022), 180-day ICT logs | baseline §3, verified 24 Aug 2026, stale | A durable record, not a 2 MB rotating file | AC-27, AC-33 |
| Counsel's rule: log every export | memory, Oct and 24 Nov 2026 | one record per export | AC-27..29 |
| Surbhi, 19 Nov 2026: no export without a record, row first, refuse if it cannot be written | `joiner_invite` | same shape | AC-28 |
| Feature map | `compliance-feature-map.md` rows A7 and G1 (notice registry; in-product notice) are `?`, not built | not respecified; no notice screen | Q-4, AC-73 |
| Code on Wages | baseline | **not engaged**, no money in the file | AC-37 |
| EU AI Act | baseline §6 | **not engaged**, no model | , |

### 3 · Visibility delta

| Who | Can now | Could not before |
|---|---|---|
| HR Manager, HR User, System Manager | **take** the days they already see on screen out of the system as a file, in bulk, up to 93 days | take them without copying rows by hand |
| Same | see Record ID, Employee number and Company per row (in the file) | those are not shown per day on screen today |
| **Central HR (a login not limited to a company)** | sees the team screen as before; **gets no file** | (nothing new; this is a removal of the new ability, Q-5) |

**Negative cases, all in section 8 and proved by AC-9 to AC-16 and AC-78 to AC-81:** no new person can *see* anything new; the endpoint widens nobody's entitlement; a line manager, employee, guest, custom-role holder **and central HR login** get nothing; store HR gets no other store, no head office, no other company; the audit rows are readable by System Manager only.

### 4 · Decision automation

None. The system decides nothing about a person and influences no decision of its own. Late in and Needs a look are existing screen facts, copied. **Accountable human:** the HR person who reads the file and any person they act on. Contest route: the employee's existing "Not right" and HR request routes on their own record; nothing new. Risk: a store head reads "Held" or "No clock-out" as blame (PS-2); mitigated by neutral words, no totals, no ranking.

### 5 · Retention and deletion

| What | Kept | Instruction | Survives an erasure request? |
|---|---|---|---|
| The file | not by us; **outside our controls for ever** once downloaded | the customer | not our data to erase |
| The audit row | **indefinitely, no purge job (default)**, as Surbhi decided for joiner exports on 19 Nov 2026 | Q-4 | yes: it names an HR user, no employee (PRIV-2), so it carries no erasable employee data. Counsel to confirm against their 18 Sep 2026 position (open) |
| Everything else | nothing changes | | |

### 6 · ⚠ Open compliance questions (flagged, not ruled)

| Question | Who must decide | What it blocks |
|---|---|---|
| (a) Must the employer tell employees this download exists, and does it belong in a general notice? (b) Is a permanent row naming an HR user consistent with counsel's 18 Sep 2026 position? (c) What must we say in writing about a file outside our controls? (`01c` PRIV-6, as one question) | Counsel; Surbhi on what we build | The notice and retention wording; **not the build**. Fail-closed default: no notice screen, the HR-facing line, the durable row, the customer paragraph before a customer gets the feature |
| Are we the processor and the customer the fiduciary? `[ASSUMPTION]` | Counsel | Must not reach a customer document unmarked |
| The baseline's DPDP and CERT-In sections are stale (R6 in `01c`) | `hrms-security-privacy-engineer` | Quoting either to a customer |
| Retention of the audit row (Q-4) | Surbhi; counsel | The retention line |

### 7 · AI features

None. No model, no prompt, no inference. Nothing prohibited is engaged (no AI rating, no emotion or voice or face inference, no passive monitoring). The file lists facts a person already sees; it ranks nobody.

## 15 · Release gates (not build gates)

These need access this spec could not have. **None blocks a line of code. Each blocks the release to the named tenant.**

| ID | Gate | How | Owner | Blocks |
|---|---|---|---|---|
| **G-R1** | **How many DTC accounts hold `HR User` without `HR Manager`, and how wide is each one's entitlement?** | In Desk, User list filtered by the HR User role, minus those who also have HR Manager; for each, the User Permissions on Company and Branch and whether their Employee is Active. **An account with none of those has "central" shape and, since Q-5, gets no download (AC-78). Run G-R9 at the same time.** [UNVERIFIED: not reachable from any bench I may use] | Surbhi, or whoever holds DTC admin | Release to DTC |
| **G-R2** | **Has any DTC custom role since gained `submit` on Attendance Request?** (Payroll team, HR Data Officer, or any other.) Check **grace and aahr too**: Surbhi's 31 Oct statement covers all three tenants | Desk, Role Permissions Manager for Attendance Request, look for any role other than System Manager, HR Manager, HR User with Submit ticked. If one exists: that role already sees **everybody** on the screen (R3); the export refuses it (AC-16), but the page needs revisiting first, as `test_what_a_reviewer_with_no_hr_entitlement_sees_today` says | Surbhi | Release to that tenant |
| **G-R9** | **Is DTC a tenant where company User Permissions were never set up?** Decision Q-5 blocks every HR login whose `permitted_companies()` is empty. On `ppj.localhost` that was 2 of 15 accounts (measured 8 Dec). **If most DTC HR accounts are "central" the button reaches almost nobody.** Run, in a console on the DTC site (not piped; use the Python interpreter route), and **write down the list and the count of HR accounts** it is compared against: `from hrms.alvoraa_hr_core.access import permitted_companies` then `[u for u in frappe.get_all("User", filters={"enabled": 1}, pluck="name") if {"HR Manager", "HR User", "System Manager"} & set(frappe.get_roles(u)) and not permitted_companies(u)]`. Anyone listed loses the button. Same check for **grace and aahr**. A cheaper pre-screen in SQL (fieldnames read on `hrlocal-bench` 8 Dec: `User Permission.user`, `.allow`, `.for_value`; `Employee.user_id`, `.status`): enabled users with an HR role and no row in `tabUser Permission` with `allow = 'Company'` and no Active Employee with that `user_id`. The console form is the one that matches the code | Surbhi, or whoever holds DTC admin | Release to DTC, grace, aahr |
| G-R3 | The `source` option is live on the target site before users can press the button | `bench migrate`, then AC-26's check against the installed meta | Release engineer | Release |
| G-R10 | **Employee number on DTC:** how many active people have it blank, and how many share one (the file will carry both as they are; AC-84, AC-85). Also that nobody stores a statutory ID in it | Surbhi, with DTC payroll | Release to DTC; informs the customer paragraph only |
| G-R4 | A native reader approves the Hindi (including the new no-download sentence) | | Surbhi | The Hindi, not the English |
| **G-R11** | **(Check discharged by the architect, 9 Dec; also recorded in `07-devops-inputs.md`.)** **Confirm the six server-sentence rows exist in `hi.csv`** (AC-70: "You cannot download the attendance list", "Choose Everything or one of the day types", "The file was not made because", "The list changed while the file was being made", "You have made 10 downloads", "The download could not start because"). Found by the architect (m1), being added by the engineer 9 Dec | Grep each English string in `translations/hi.csv`; all six present, then add them to G-R4's list | Engineer adds; Surbhi confirms before release | Release |
| G-R5 | The customer paragraph exists (AC-73) | | Security engineer, then counsel | Release to a customer |
| G-R6 | After deploy: compare `assets.json` in the sites volume with the one in the image, and fetch the served `portal.js` and find the new download function in it (OPS-17 d) | | Release engineer | "It is live" |
| G-R7 | One timed export at DTC size and 93 days on the real site, recorded | The only way to turn N-2's DTC column from estimate into fact | Surbhi / release engineer | Nothing; informs the "re-measure at 1,000 people" watch |
| G-R8 | Surbhi records the audit-row retention answer (Q-4) | | Surbhi | The retention line only |

## 16 · Traceability

**Status words:** covered = at least one AC; decision = the user's decision, no AC; **GAP** = named below.

### 16.1 Brief (`01-product-brief.md`)

| Source | ID or line | Story | AC | Status |
|---|---|---|---|---|
| Brief §1 | Job to be done: download exactly the days I am looking at | US-1 | AC-2, AC-4 | covered |
| Brief, bad news 1 | "The file is the screen" false in 14 places | US-1, US-6 | AC-2, AC-4, AC-40, AC-44, AC-50 | covered (the 14 places are in `01a`, not re-listed) |
| Brief §4 | Export in, HR Manager and System Manager only | US-1..3 | , | **superseded by Q1**: HR User added. AC-16 |
| Brief §4 | Fix AR1 in, needed before it can ship | US-8 | AC-63..69 | covered |
| Brief §4 | Held filter later | , | , | decision: slice 102 (Surbhi, brief gate 1) |
| Brief §4 | Branch group-by later | , | , | decision: slice 102 |
| Brief §4 | "On this page" wording in | US-6 | AC-74 | covered (Q-11 closed) |
| Brief §5 | CSV with BOM, formula guard | US-5 | AC-35..41 | covered (decision 2) |
| Brief §6.1 | Every row the filters match, never clipped; button says how many | US-1 | AC-3, AC-4, AC-45 | covered. The "too big" wording is not built (92 inherited) |
| Brief §6.2 | Button count = file rows = pager total, every combination | US-1 | AC-4, AC-2 | covered |
| Brief §6.3 | One list cut two ways | US-1 | AC-1, AC-2 | covered |
| Brief §6.4 | Built fresh at the click from the screen's filters | US-1, US-6 | AC-2, AC-54 | covered |
| Brief §6.5 | Group by honoured as sort order | US-1 | AC-5 | covered |
| Brief §6.6 | A Branch or Department choice can be seen and cleared | US-8 | AC-63..68 | covered |
| Brief §6.7 | Scope is the server's; a store HR gets only their branches and no no-branch person; a caller outside the rule is refused at the endpoint | US-2, US-3 | AC-9..16 | covered |
| Brief §6.8 | Nothing but attendance facts; no totals or rankings | US-5 | AC-36, AC-37 | covered |
| Brief §6.9 | Never written to disk; every download logged, no names | US-3, US-4 | AC-75, AC-27, AC-30 | covered |
| Brief §6 "do not guarantee" | Leaver missing, branch today, snapshot, no provenance sheet, no Download on Held or bulk, group headings count the page, what happens after download, will not equal Monthly Attendance Sheet | US-6 | AC-48, AC-50, AC-74, AC-73 | covered. Branch-today and grace sentences accepted (Q-3, D-2); the branch sentence is settled (Q-17, 9 Dec). Provenance sheet: decision 2 |
| Brief §8 | Multi-company: Company column always present, **and the file name says which** | US-2 | AC-15 | covered for the column. **G-1** for the file name |
| Brief §8 | Store HR, System Manager "No branch set", CXO none, manager none, employee none | US-2, US-3 | AC-10, AC-16 | covered |
| Brief §9 | WOW: the number on the button was the number of rows | US-1 | AC-4 | covered. The brief's under-button line is replaced by the agreed honesty line |
| Brief §10 | Success measures (downloads month 1 and 2, time saved, support questions) | , | AC-27 provides the data | **G-2** |
| Brief §11, §12 | Thriving lens; regulatory read | US-4, US-6 | AC-30, AC-73 | covered |
| Brief §14 | D1 CSV, D3 flat shape, D4 wording, D5 who (replaced by Q1, then narrowed by Q-5), D6 Employee ID (now two columns, Q-6) and Company, D7 compliance | US-1, 3, 5 | AC-35, AC-5, AC-74, AC-16, AC-78, AC-83 | covered; D7 in section 14 |
| Brief, kill criteria | 1 timing, 2 retention, 3 count mismatch, 4 no second download in four weeks, 5 a file at a URL or missing from the log | US-1, 4 | AC-4, AC-75, AC-27 | 1, 3, 5 covered; **G-4** for 4 |
| Brief §16 | Subtract: no group-by or held filter, no provenance, no manager download | , | , | decision |

### 16.2 Surbhi's decisions (`00-decisions.md`)

| Decision | AC | Status |
|---|---|---|
| Brief 1: export first; held filter and branch group-by to slice 102 | , | decision |
| Brief 2: CSV with BOM | AC-38, AC-41 | covered |
| Brief 3 role list, **replaced by Requirements Q1**: HR Manager, System Manager, HR User | AC-16, AC-24 | covered |
| Design D-A: button on phones | AC-46 | covered |
| Design D-D: Late in and Left early in the file (was 15 columns, now 16 with the Q-6 second identifier) | AC-35, AC-40, AC-43 | covered |
| D7: audit to `Alvoraa Photo Access Log`, new `source`, row first, refuse if not written | AC-26..29 | covered |
| 92-day limit inherited; rate limit 10 per 10 minutes (the requester's settled list) | AC-21, AC-20 | covered |
| AR1: ALV-619 confirmed | AC-63..69 | covered |
| D-B, D-C (cap and rate numbers) | AC-21, AC-20 | closed by the settled list |
| D-E (reversed 8 Dec, Q-1): keep the no-download sentence, for central logins, in Surbhi's words | AC-47, AC-82 | covered |
| D-F | AC-74 | closed: Surbhi chose to build it (Q-11) |
| **Spec gate Q-3:** accept all six departures; prototype updated | AC-50, AC-55 and section 13 | decision (no AC of its own); prototype now carries them |
| **Spec gate Q-5:** central HR gets no download; refusal proved on the server | AC-78, AC-79, AC-80, AC-81 | covered |
| **Spec gate Q-5 consequence:** the sentence for the blocked login | AC-82 | covered |
| **Spec gate Q-6:** both identifiers, 16 columns | AC-35, AC-83, AC-84, AC-85, AC-86 | covered |
| **Spec gate, measured:** 13 of 15 unaffected, 2 lose the button; DTC unchecked | G-R9 | release gate (no AC; needs DTC access) |
| Hindi machine-drafted | AC-70, G-R4 | release gate. Six server sentences found with no row (m1) and being fixed; see AC-70 |

### 16.3 Prototype (`prototype-v1/index.html`)

| Screen or state | AC | Status |
|---|---|---|
| Persona: HR Manager, whole company | AC-45, AC-79 | covered (now means a company-restricted login; a central one gets AC-82) |
| Persona: HR Manager, limited to 2 branches | AC-9, AC-50 | covered |
| Persona: "HR User with the company's own role" (no button) | AC-16, AC-82 | departure **accepted by Surbhi 8 Dec (Q-3)**; the prototype is being updated to match. The sentence now belongs to the central login |
| Persona: line manager (own team) | AC-16, AC-47 | covered |
| Device: laptop 1440 | AC-45 | covered |
| Device: phone 390, option A | AC-46 | covered; option B rejected |
| Language: Hindi, machine draft | AC-70, AC-72 | covered, release gate G-R4 |
| Theme: light and dark | AC-71 | covered |
| State: Live / Rest | AC-45 | covered |
| State: Working | AC-51, AC-57 | covered |
| State: Done | AC-52 | covered |
| State: Failed | AC-53, AC-59, AC-60 | covered |
| State: Nothing to download | AC-49 | covered |
| State: Period too long, and cap 31 | AC-21, AC-48 | **not built by decision** (92 inherited) |
| State: Too many downloads | AC-55, AC-20 | covered with the departure in 13 |
| AR1 "fixed" vs "as built today" | AC-63..68 | covered |
| Honesty line | AC-50 | covered |
| Group headings "on this page" | AC-74 | covered |
| Pager "Showing 1-50 of N" | AC-4 | covered |
| View: The file it makes (name, first rows, rules for the file) | AC-35..44 | covered |
| "Downloading is for HR Manager and System Manager" sentence | AC-47, AC-82 | **replaced** by Surbhi's new words for a central login (Q-1 reversed, Q-5) |
| View: The file it makes, **17 columns** (Record ID, Employee number, Counted) | AC-35, AC-83..86 | **done**: all three prototypes carry the 17 columns since 12 Dec (ALV-649, on her go-ahead) |

### 16.4 Security and privacy (`01c`)

| ID | Requirement | AC | Status |
|---|---|---|---|
| SEC-1 | One row-builder | AC-1, AC-2, AC-3, AC-6 | covered |
| SEC-2 | Never wider than entitlement | AC-8..13, AC-78..81 | covered; the central-HR contradiction is **resolved by Q-5** (Bad news 2) |
| SEC-3 | Empty branch outside a branch-limited file | AC-10 | covered |
| SEC-4 | Named person cannot step outside | AC-14 | covered |
| SEC-5 | Server role gate and three guard tests | AC-16, 17, 19, 23, 24 | covered. The "add the module to `test_endpoint_guards_045`" option is Q-10 |
| SEC-6 | POST only | AC-18 | covered |
| SEC-7 | Nothing written to disk | AC-75 | covered |
| SEC-8 | No `ignore_permissions` on a read | AC-25 | covered |
| SEC-9 | Rate limited | AC-20 | covered |
| SEC-10 | Date cap on the server in words | AC-21 | covered |
| SEC-11 | Formula guard | AC-39 | covered |
| SEC-12 | Exactly the fixed column list (**17 since 12 Dec**; Counted added by ALV-649. 16 from 8 Dec, when Employee number was added by Q-6; 15 before) | AC-35, 36, 37, 83, 86 | covered. `01c`'s "Amendments after the build" block carries both changes |
| PRIV-1 | Durable row first; refuse if not written | AC-26..29, AC-32 | covered |
| PRIV-2 | The record names no employee | AC-30 | covered |
| PRIV-3 | Screen promise matches the record | AC-50, AC-27, AC-28 | covered by mechanism (the audit row is written before the bytes; AC-27/AC-28 re-run green by the architect). The wording pin from AC-70 is **retired by Surbhi, 9 Dec**: a wording test cannot detect the mechanism changing |
| PRIV-4 | No name in the file name | AC-42 | covered |
| PRIV-5 | Retention of the row | AC-33 | covered for the default; the decision is Q-4 |
| PRIV-6 | Notice and customer paragraph | AC-73 | covered for the paragraph; the employee notice screen is not built, **G-5** |

### 16.5 DevOps (`07-devops-inputs.md`)

| ID | AC | Status |
|---|---|---|
| OPS-1 CSV in the reply, no queue | AC-1, AC-75, N-7 | covered |
| OPS-2 date cap | AC-21 | superseded by OPS-13 |
| OPS-3 rate limit per user | AC-20 | covered |
| OPS-4 CSV with BOM first | AC-38, AC-41 | covered |
| OPS-5 never stored | AC-75 | covered |
| OPS-6 one log line | AC-27, AC-34 | **replaced** by the durable row (`01c`); see 6.3 |
| OPS-7 held filter, group-by cost | , | slice 102 |
| OPS-8 timing run: cap 92, rate 10 per 10 minutes | AC-20, AC-21, N-2 | covered; G-R7 for production |
| OPS-9 check the reply before saving | AC-60, AC-61 | covered |
| OPS-10 long wait | AC-57, AC-58, AC-62 | covered, **with the recipe corrected** (Bad news 1) |
| OPS-11 no-store | AC-76 | covered |
| OPS-12 POST, login, no guest, nothing on disk | AC-17, AC-18, AC-75 | covered |
| OPS-13 inherit the 92-day refusal; delete the "too long" state | AC-21, AC-48 | covered |
| OPS-14 `_limited(SELF_KEY, "user", 10, 600)`, POST, tests | AC-18, AC-20 | covered |
| OPS-15 timeouts and Failed | AC-57, AC-59 | covered |
| OPS-16 rows and elapsed in the log | AC-34 | covered **inside the audit row** (6.3) |
| OPS-17 release: no nginx or compose change; assets; migrate; rollback | AC-77; G-R3, G-R6 | (a)(b) covered; (c)(e) **corrected**: migrate IS needed; (d) release gate; (f) rollback in 12 and the release plan, **G-6** |

### 16.6 Persona scenarios (brief §13, then the ones I added)

| Source | ID | Scenario | AC | Status |
|---|---|---|---|---|
| Scenario, cross-functional | CF-1 | HR compares with Monthly Attendance Sheet and totals differ | AC-50, AC-7 | covered ("payroll may count more") |
| Scenario, cross-functional | CF-2 | Leaver, transfer, manager change mid-month | AC-7, AC-50 | covered |
| Scenario, cross-functional | CF-3 | Held days stay Held after the hold is switched off; read as a pay cut | AC-37, AC-40 | covered (the word only, no money) |
| Scenario, cross-functional | CF-4 | Two doors: Desk export and portal button | , | decision (Surbhi, 7 Dec: leave Desk). In AC-73 |
| Scenario, cross-functional | CF-5 | A punch arrives after the file is built | AC-42 | covered (time in the name) |
| Scenario, cross-functional | CF-6 | Branch with no people | AC-49 | covered |
| Scenario, usage bias | UB-1 | Seven stores, seven downloads in a row | AC-20 | covered |
| Scenario, usage bias | UB-2 | HR saves as xlsx and forwards on WhatsApp | AC-52, AC-73 | accepted (R1); the "Share it only..." line is the control |
| Scenario, usage bias | UB-3 | A full quarter asked for | AC-21 | covered: 93 days works; more is refused in words by the page |
| Scenario, usage bias | UB-4 | HR on a phone with no spreadsheet app | AC-46 | decision (D-A); risk R1 |
| Scenario, usage bias | UB-5 | CXO or System Manager downloads the widest file | AC-12, AC-27 | covered, logged |
| Scenario, usage bias | UB-6 | Hindi-first HR reads English headers | AC-35, AC-41 | decision: headers stay English, names are right |
| Scenario, usage bias | UB-7 | Double click or click while loading | AC-51, AC-58 | covered |
| Scenario, psychology | PS-1 | Employee learns their attendance is in HR spreadsheets | AC-73 | **open compliance question** (counsel); no screen by default |
| Scenario, psychology | PS-2 | A store head reads "Held" or "No clock-out" as blame | AC-36, AC-37, AC-40 | covered: neutral words, no totals, no ranking. Late in / Left early are `Yes`/`No` only |
| Scenario, psychology | PS-3 | HR fears being blamed for a leak | AC-50, AC-52 | covered ("downloads are logged", said plainly) |
| Scenario, psychology | PS-4 | The file taken as the legal register | AC-42 | accepted; the time is in the name |
| Scenario, psychology | PS-5 | Gaming: filter, edit, forward | , | decision: accept (brief) |
| Scenario added, cross-functional | X-1 | A DTC HR User with no entitlement shape downloads the whole site. **Answered by Q-5: now refused** | AC-78, AC-79; G-R1, G-R9 | covered |
| Scenario added, psychology | X-12 | A central HR login sees the whole team and no button, and takes it for a fault (the ALV-619 failure) | AC-82 | covered |
| Scenario added, cross-functional | X-13 | Payroll matches the file on the payroll number; it is blank for some people or shared by two | AC-84, AC-85; G-R10 | covered; the Record ID is the safe join |
| Scenario added, usage bias | X-14 | HR confuses the two ID columns and sends the wrong one to payroll | AC-83 | covered by names and an order test; no title rows allowed in the file, so the names carry it |
| Scenario added, usage bias | X-15 | A tenant never set company permissions, so every HR login is blocked | AC-82; G-R9 | covered as a release gate |
| Scenario added, cross-functional | X-2 | A customer role with submit sees the screen but cannot download | AC-16; G-R2 | covered |
| Scenario added, cross-functional | X-3 | A multi-company HR person: two companies in one file | AC-15 | covered |
| Scenario added, cross-functional | X-4 | Payroll gets a short or cut file | AC-60, AC-61 | covered |
| Scenario added, cross-functional | X-5 | Late in (grace) and Left early (Frappe) differ | AC-43, AC-50 | covered |
| Scenario added, usage bias | X-6 | A slow export tempts a second click (the retry storm) | AC-57, AC-58, AC-20 | covered |
| Scenario added, usage bias | X-7 | Two people with the same name | AC-5 | covered |
| Scenario added, usage bias | X-8 | HR forgets a branch filter is on (AR1) and sends a short list | AC-63, AC-50, AC-67 | covered |
| Scenario added, psychology | X-9 | The file says nothing on a Held day where the screen says "No clock-out" for some HR logins | AC-40 | pinned; mismatch **not fixed** (Q-8) |
| Scenario added, psychology | X-10 | "Downloaded: 412 days" read as proof the file arrived | AC-60, AC-73 | covered by the checks; "made" explained in the paragraph |
| Scenario added, psychology | X-11 | HR feels refused with no reason | AC-53, AC-55 | covered: every refusal says why |

**Named gaps (no AC, and I have not invented one):**

| ID | What | Why no AC | Needs |
|---|---|---|---|
| **G-1** | Brief §8: "the file name says which [company]" | There is **no Company filter** on this screen, so a file cannot be for "one company" to name. The Company column (AC-15) carries it. The agreed design's name rule has no company part | Surbhi's nod (Q-14) |
| **G-2** | Brief §10 success measures | They are measured after release, from the audit rows (AC-27) and from two questions to DTC HR | Surbhi, after release |
| **G-3** | `01b` §8 usability test plan (five HR people) | A person-run activity, not a system behaviour | Surbhi allows DTC HR time, or another tenant's HR staff |
| **G-4** | Brief kill criterion 4 (no HR user downloads twice in four weeks) | An outcome, not a requirement | Surbhi, in four weeks |
| **G-5** | An employee notice screen | `01c` recommends none; counsel unanswered. The customer paragraph is the stand-in (AC-73) | Counsel; Surbhi |
| **G-6** | OPS-17 (f) rollback | A release step, belongs to the release plan, not to a behaviour of this feature | Release engineer |

## 17 · Open questions, assumptions, risks

### Open questions

| # | Question | Default if unanswered | Owner | Blocks |
|---|---|---|---|---|
| ~~Q-1~~ | **CLOSED 8 Dec (reversed).** D-E: the sentence is kept, reworded, for a central login. My earlier recommendation to drop it is withdrawn | , | Surbhi (answered) | , |
| Q-2 | The two DTC checks (G-R1, G-R2) | Release gates | Surbhi / DTC admin | Release to DTC, grace, aahr |
| ~~Q-3~~ | **CLOSED 8 Dec.** All six departures from the prototype accepted; the prototype is being updated | , | Surbhi (answered) | , |
| Q-4 | PRIV-5: keep the audit row indefinitely, no purge? | Yes, as for joiner exports on 19 Nov 2026 | Surbhi; counsel on lawfulness | The retention line |
| ~~Q-5~~ | **CLOSED 8 Dec.** Central HR (empty `permitted_companies()`) gets no download. Risk R2 is closed | , | Surbhi (answered) | , |
| ~~Q-6~~ | **CLOSED 8 Dec.** Both identifiers, as two columns (16 in all) | , | Surbhi (answered) | , |
| Q-15 | **New, from Q-5.** Under the Q-5 rule, a store HR person whose own Employee record has gone `Left` **and** who holds no Company User Permission now has an empty `permitted_companies()`, so they are refused (AC-6 part b, AC-80). That is the exact caller the ALV-259 test protects. Is that intended (they could not open one person's month either), or should a Branch permission alone count as "limited"? | Intended as stated; `permitted_companies()` is the only test, as Surbhi defined it | Surbhi | AC-6 (b), AC-80 only |
| ~~Q-16~~ | **CLOSED 9 Dec.** The security engineer appended an amendment block to `01c` ("Amendments after the build"): 16 columns (SEC-12), Frappe's `escape_formula_injection` (SEC-11, D-5), the wider role list plus the third `permitted_companies()` gate (SEC-5), D-3 (no `refused: too many` row), and R2 closed for the download. This spec says the same on each point (checked by reading both, 9 Dec) | , | Security engineer (done) | , |
| Q-7 | Refused calls each write an audit row. A script hammering writes up to nginx's 120 requests a minute per address. Accept? | Accept (`01c` requires a row per refusal) | Surbhi | AC-29 |
| Q-8 | Held day: the screen may still print "No clock-out" for HR logins with no Employee record; the file is blank. Fix the screen later? | Leave; not this slice | Surbhi | Nothing |
| Q-9 | Where does the customer paragraph live? `docs/security/questionnaire-answers.md` does not exist | Create that file | Security engineer | AC-73 |
| Q-10 | Add the new module to `test_endpoint_guards_045.py`'s module tuple? | **Yes if the endpoint is in its own module** (no pre-existing endpoints to go red, which was `01c`'s caveat) | Surbhi, test engineer | Nothing; the three guard tests (AC-16, AC-17, AC-19) are mandatory either way |
| Q-11 | D-F: group headings say "N days on this page" | Built as drawn | Surbhi | CLOSED 8 Dec 2026: she chose to build it. Built (`portal.js` lines 19098-19101: "{0} days on this page" grouped by person, "{0} people on this page" grouped by date, singular forms too), matching AC-74 |
| Q-18 | Honesty line is three lines in the build; AC-50 says one wrapping line. Keep three, or reflow? Wording is not changed either way | Keep as built unless the designer objects | Designer (`hrms-ux-designer`) with Surbhi | AC-50 "one wrapping line" only |
| ~~Q-17~~ | **CLOSED 9 Dec 2026 by Surbhi.** The shipped branch sentence wins: "Branch is each person's branch today, not where they sat on the day." (code, `hi.csv` and prototype v2 already carry it) | , | Surbhi (answered) | , |
| Q-12 | Counsel's three questions (section 14) | Fail-closed default in section 14 | Counsel | Wording, not build |
| Q-13 | Does DTC HR do this by hand today, and how often? | Unknown; the demand evidence stays "proxy" | Surbhi, to DTC HR | The success baseline (G-2) |
| Q-14 | The file name cannot name a company (G-1) | Agree: the Company column carries it | Surbhi | Nothing |

### Assumptions

- **AR1 is CONFIRMED** by the requester's browser reproduction (8 Dec, local bench, HR Manager, "PPJ Ambala City"). I did not re-run it myself; the cause is read in `trBar`. (Previously listed as an assumption.)
- `[ASSUMPTION]` DTC does not keep a statutory ID in `employee_number` (G-R10).
- `[ASSUMPTION]` `team_days`' Employee read can take `employee_number` as one more field with no new permission effect (it is read by `get_all` inside the function today). Engineer to confirm.
- `[ASSUMPTION]` Frappe `Data` fields enforce 140 characters on insert, so the audit write can fail on a long name (AC-31). Engineer to confirm on the bench.
- `[ASSUMPTION]` `frappe.get_roles("Administrator")` returns every role, so the role gate lets Administrator through (AC-16 tests it).
- `[ASSUMPTION]` The site's local time is the clock used for `viewed_at` and for the file name.
- `[ASSUMPTION]` Held attendance rows are submitted (`docstatus = 1`). **Read:** `held_day.py` queries `docstatus: 1, status: HELD` in three places, so `team_days` returns them.
- `[ASSUMPTION]` Excel in India reads `2026-11-16` as a date and `09:07` as a time on double-click (`01b` assumption, not tested; the test engineer opens the sample file).
- `[ASSUMPTION]` We are the processor (counsel to confirm).

### Risks

| Risk | Level | Note |
|---|---|---|
| R1 A downloaded file is outside our controls for ever, including on a shared handset | accepted by Surbhi (D-A, brief §13) | role, scope, 16 columns and the row bound it |
| ~~R2 Central HR can download the whole site~~ | **closed 8 Dec by Q-5** | replaced by R7 |
| R7 The new rule blocks a whole tenant's HR if company permissions were never set | measured 2 of 15 on `ppj.localhost`; **DTC not checked** | G-R9 |
| R3 A custom role with submit sees the screen | accepted 31 Oct 2026; re-checked by G-R2 | |
| The rate limiter refuses before the function body, so a refusal row needs deliberate wiring | build risk | AC-29 |
| The audit write is the new single point of failure: if it fails the button fails | by design (fail closed) | G-R3 for the common cause |
| A busy production machine could multiply export time up to five times | measured on the bench | G-R7 |

## 18 · Subtract pass

I read this spec once more asking only what can go and still meet the requirement.

**Removed:** the "period too long" state and its "Use the last N days" button (92 is inherited; `01b` 4.3 and OPS-13 say to delete it); the D-E no-role sentence **as I first wrote it (it came back with a new job, Q-1 reversed)**; a separate `security_logger` line (the durable row is the one record, per `01c`); a Company part in the file name (no Company filter exists); minute counts in the rate-limit sentence; any extra outcome word for "zero rows" (a header-only file is enough); a separate cap in the export module; a cache; a queue; `.xlsx`; a provenance sheet; a download-history screen. **Not removed, and why:** the three added keys on `team_days` (the agreed prototype cannot be built without Company, the branch-limit text and the button flag, and each is a plain value already known inside the function); the drift test AC-44 (it guards the one promise the whole slice makes, "the file is the screen"); AC-3's "refuse if fewer rows than `total`" (the only guard against a silently short file).

**Subtract pass on the 8 Dec amendment.** Looked for what could go. **Removed:** a separate server flag for the central case beyond `export_blocked` (one flag, one reason); a new audit option or field for the new refusal (it is a word in `reference_name`); a warning inside the file for blank or shared numbers (no title rows allowed; AC-85); any rule that fills, merges or sorts by Employee number; a second sentence for a line manager (nothing is drawn for them). **Not removed:** `export_blocked` (without it the screen cannot tell a central login from a line manager, and the sentence would show to the wrong person); AC-79 (it stops AC-78 passing vacuously); AC-86 (the header now lives in two places).

**Smaller than I could have made it:** no new DocType, field, job, setting, patch, queue, file, app or dependency. One endpoint, one Select option, three reply keys, and screen changes.

## 19 · Definition of Ready

| Box | Status |
|---|---|
| Brief: one user, one outcome; JTBD; competitive analysis labelled; Kano stated as proxy; persona enhancements decided; WOW; out of scope; user approved | ✓ (`01-product-brief.md`; approval in `00-decisions.md` brief gate) |
| Design: prototype reviewed; every state designed | ✓ prototype reviewed at the design gate. Six departures **accepted 8 Dec (Q-3)**. **Two further changes (16-column file view; the no-download sentence for a central login) are Surbhi's answers and are not yet drawn: the prototype update she asked for must include them before the engineer builds the screen** |
| Design: feedback logged in `ux-learnings.md` | **not checked** (I did not open it) |
| `01c` with numbered SEC and PRIV | ✓ 12 SEC, 6 PRIV |
| `07` §1-3 with OPS | ✓ 17 OPS |
| Gap analysis against what Frappe HR and the repo actually ship | ✓ read from source (section 3) |
| Epic and stories: named personas, INVEST, sized, linked, "must not" stories | ✓ 8 stories, 29 points |
| Every story has a Given/When/Then with an observable oracle | ✓ 86 criteria (AC-78 to AC-86 new; AC-6, 10, 12, 16, 19, 35, 36, 39, 40, 47, 60 changed) |
| Traceability complete, or "not adopted" with the user's decision | ✓ with **six named gaps**, each with who decides |
| Permission matrix with negative cases | ✓ section 8 |
| Edge cases; NFR numbers; migration stated | ✓ sections 10, 11, 12 |
| Compliance-impact sub-analysis; every ⚠ names a decider and what it blocks | ✓ section 14 |
| Nothing prohibited required | ✓ no AI, no monitoring |
| New-Frappe-app checklist | not applicable (no app installed) |
| Open questions have owners and none blocks the first day of work | ✓ Q-1, Q-3, Q-5, Q-6 closed. Open: Q-2, Q-4, Q-7 to Q-10 and Q-12 to Q-14, plus Q-15 (AC-6b and AC-80 only) and Q-18 (honesty line layout). Q-11, Q-16 and Q-17 closed. None blocks the first day of work |

**Verdict, re-run 8 Dec 2026 after the amendments: the slice STILL passes the Definition of Ready, and build may start on the server side (endpoint, gate, audit row, file).** One condition, stated plainly: **the screen work should wait for the updated prototype** (16-column file view and the no-download sentence), because prototype parity is binding. Nothing is approved by this document. Release is blocked until the DTC checks G-R1, G-R2 and **G-R9** are done; G-R9 matters most, because if DTC never set company permissions the new rule hides the button from nearly every HR login there.

## Surbhi's decisions on this spec

**All of her decisions live in `00-decisions.md`** — four gates: brief, design,
requirements and spec. Read that file, not this section, and note that a later
gate can supersede an earlier one (the role list did).

Settled since the amendments were written:

| # | Question | Her answer, 8 Dec 2026 |
|---|---|---|
| Q-15 | A store HR person who has LEFT but keeps a live login, and holds no Company permission, is now refused. Intended? | **Yes, intended.** The leaver fence working as it should. AC-6 stays split so the fence is proved separately from the Q-5 refusal. |

Still open with defaults stated, none blocking the first day of work: Q-2, Q-4,
Q-7 to Q-10, Q-12 to Q-14, Q-18.

| # | Decision | Date |
|---|---|---|
| Spec gate: Q-3 accept six departures | **Accepted; prototype to be updated** | 8 Dec 2026 |
| Spec gate: Q-5 central HR download | **Blocked**; sentence approved in her words | 8 Dec 2026 |
| Spec gate: Q-6 identifiers | **Both, 16 columns** | 8 Dec 2026 |
| Spec gate: Q-1 | **Reversed**: keep the sentence | 8 Dec 2026 |
