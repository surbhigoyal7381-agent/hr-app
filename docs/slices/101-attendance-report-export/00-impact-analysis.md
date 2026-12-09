---
slice: 101-attendance-report-export
artifact: 00-impact-analysis
author: hrms-fullstack-engineer
date: 2026-12-08
status: ANALYSIS AND STRATEGY ONLY. No code written, no file changed except this one, nothing deployed, dev and production not touched. Waiting for Surbhi's approval.
risk tier: 1 (a file of staff attendance leaves our controls; who may make it is a permission question)
code read: origin/dev at 55ed5ed7 (fetched 8 Dec 2026, 19:00 IST), via `git show` and `git grep`. The spec was written against 213da2b1; 143 commits have landed since. The shared checkout /Users/mac/hr-app is far behind and was NOT used for code.
Frappe checked in: container hrlocal-bench, Frappe v16.33.1, read only (no command that changes anything).
worktree: none created yet. At build time: .claude/worktrees/attendance-export, branch slice/attendance-export, from origin/dev.
---

# Impact analysis and strategy: download the Attendance team view as a CSV, and the ALV-619 filter fix

Labels used: **proven** (I read it in source or ran a read-only check), **inferred** (reasoned from what I read), **not checked**.

## 0. Bad news first

1. **The number 100 is already taken.** `docs/slices/100-employee-documents-and-visibility` is on origin/dev, with ten test files named `test_slice_100_*.py` and commits titled "Slice 100: ...". Our slice folder is untracked and exists only in the shared checkout. If we also write `test_slice_100_*` or "Slice 100:" commits, nobody can tell the two apart in git, in CI output or on the board. (proven: `git ls-tree`, `git log`). **Decision for Surbhi (D-1):** renumber this slice, or keep the number and name every test file `test_attendance_export*` and every commit "Attendance export:". I recommend the second: cheaper, and the folder name is already in her notes.
2. **Both documents disagree on the "Left early" sentence, and both are misleading.** The prototype (updated 17:05) says Left early "does not" allow grace. The spec (AC-50) says "the attendance record's own flag". I read Frappe's `ShiftType.get_attendance` in hrms: `early_exit` is set **only if the shift ticks `enable_early_exit_marking`**, and it then does use the shift's own `early_exit_grace_period`. So the prototype's "does not" is wrong whenever a shift sets that grace. Worse, on a shift that does not tick the box, **every day reads "No" for Left early even when someone left two hours early**, and the file will say a confident "No". (proven in `hrms/hr/doctype/shift_type/shift_type.py`; whether DTC's shifts tick it: not checked). **Decision for Surbhi (D-2):** the exact sentence. My suggestion: "Late in follows your company's grace rule. Left early is filled in only for shifts that have early-exit marking switched on." Her words win; the prototype must show the same words.
3. **The spec's reading of the audit log is out of date.** Since the spec was written, slice 100 (employee documents, D37, `ff7e7750`) changed `photo_log_query_conditions` and `notice_has_permission`. Today a log row with no employee is shown to HR **if its `company` is one of theirs**; a row with no employee and no company is shown to System Manager and Administrator only (proven, `register_notice.py`). So the spec's promise "HR cannot read the export rows" is true **only while we leave `company` empty**. The spec also says writing through `joiner_invite._write_joiner_row` "is allowed". It is not: that function copies `company` from a joiner submission and would be called with the wrong kind of record. We write our own ten-line insert and leave `company` empty, with a test that a company HR Manager cannot list or open the row.
4. **The spec's table of `source` options is stale.** It says nine options. On origin/dev there are eleven (the last two came from slice 100: "Employee document removed", "Private detail"). A different session changed this same JSON file at 15:10 today. We will conflict on it (section 2).
5. **The 15-second fix: the analyst is right and DevOps' recipe does nothing.** See 7.3. (proven)
6. **Frappe already ships the formula guard.** `frappe.utils.csvutils.escape_formula_injection` has the same six trigger characters as the repo's `_csv_cell` (proven in the container). Using it means we do **not** import `performance_api.py`, a 3,600-line module that itself imports `alvoraa_goals`. This changes spec row G3 ("import `_csv_cell`"). It is a smaller dependency, and a test pins it (7.1).
7. **"Code before migrate" is a smaller risk than the spec says, and a different one.** See 7.5. The real traps are a manual deploy with `run_migrations` off, and forgetting to bump `modified` in the JSON.
8. **Recording every "too many downloads" refusal re-opens the flood the limiter is there to stop.** I propose not to (7.6). This departs from AC-20 and AC-29 and needs Surbhi's yes (D-3).

## 1. Parallel-work check (parallel-work.md section 6)

| File I will change | Hot file? | Who else is in it | Plan |
|---|---|---|---|
| NEW `alvoraa_portal/alvoraa_portal/attendance_export.py` | no | nobody | own module, so the structural tests can read it whole |
| `attendance_correction.py` (`team_days`, one helper beside `_may_review`) | yes (shared, read by 5 test files) | last touched 7 Dec by 099 and 4 Dec by 096. Board shows no live claim | additive only; fetch and rebase before the commit; read every incoming diff to this file |
| `alvoraa_photo_access_log.json` (one option, `modified`, two descriptions) | **yes: DocType JSON, one slice at a time** | slice 100 (employee documents) changed it today at 15:10 | claim it on the board first; on conflict keep both option sets; check the JSON parses; migrate locally and read the installed meta |
| `public/js/ess/portal.js` (`trBar`, `trChips`, a new `trDl*` block) | yes (29,383 lines) | 097b-1 on the wizard block, 095-loans on its own advance block, both far from `tr*`. Slice 096 already edited `trChips` (bulk button) | own `trDl*` name prefix; edit inside `trBar` and `trChips` only; no re-indent |
| `public/css/ess/panels.css` | shared | slice 100 (documents) edited it today | own `.tr-dl-*` block at the end of the `.tr-*` group |
| `translations/hi.csv` | shared | slice 100 added Hindi rows | append at the end |
| tests: NEW `tests/test_attendance_export.py`, NEW `tests/portal_attendance_export_test.js` | no | nobody | own files. I will **not** edit `test_team_scope_259.py` or `test_endpoint_guards_045.py` (shared fixtures; the rule says add your own records). I reuse their helpers by import where they are public |
| `hooks.py`, `patches.txt`, `policies.html` | hot | | **not touched** (7.8) |

**Ask Surbhi:** is any other developer in `attendance_correction.py` or `portal.js` this week? I can see only sessions, not people.

## 2. Functional impact

### 2.1 Cross-module reach

| Module | Reach | Evidence |
|---|---|---|
| `alvoraa_portal` | new module; `team_days` reply gains keys; one helper; one DocType option; portal screen | all of section 8 |
| `hrms` | read only: `access.permitted_companies`, `permitted_branches`, `HR_ROLES`, `refuse`. **No hrms file changes** | read `access.py` |
| `erpnext` | `Employee.company` and `Employee.employee_number` read through `team_days`. Both are plain fields with no permission level (read in the container's `employee.json`) | proven |
| `alvoraa_goals` | **not touched.** And by using Frappe's guard we also do not import it through `performance_api` | proven (import list of `performance_api.py`) |
| `frappe` | `whitelist(methods=["POST"])`, `rate_limit` through `_limited`, `get_roles`, Select validation on insert | proven |

### 2.2 Every caller of `team_days` (grep over origin/dev, all file types, docs and .claude excluded)

- **Python app code that calls it: 0.** `manager_scope.py` and three comments inside `attendance_correction.py` only mention it in words.
- **Browser callers: 1.** `trLoad` in `portal.js`, as `acApi("team_days", ...)`. No other `.js`, `.html`, `.json`, `.vue` file names it.
- **Python test callers: 15 call sites in 5 files** (`test_attendance_correction` 6, `test_break_and_reason_alv328` 1, `test_grace_independent_alv502` 4, `test_grace_one_rule_alv502` 2, `test_team_scope_259` 2).
- **JS test stubs: 3** (`portal_bulk_fix_096_test`, `portal_bulk_fix_096_qa_test`, `portal_correction_test`). They return a fixed object, so extra keys cannot break them.
- Do any tests compare the whole reply? I searched the six files for `keys()` and `assertEqual(out,` and found none; they read `people` ids and `rows`. So **adding keys is safe for all 15 call sites**. (proven by grep; I did not run them)
- Whitelisted, so any logged-in browser or script can call it. Nothing outside this repo is known to. (not checked beyond the repo)
- One return path (`nobody: True`, a manager with no reports) has no `people` and will have no `can_export`. The screen must read a missing `can_export` as false. No edit to that early return is needed.

### 2.3 The `employee_number` assumption: partly refuted

The analyst's claim was that adding `employee_number` to the Employee read "has no permission effect". **True for the read, wrong for the reply.**

- The read is `frappe.get_all`, which applies no permissions, and neither field has a permission level (proven). So the read itself is unchanged.
- But `team_days` hands the same `people` list to **every** caller, including a line manager looking at their own reports. Putting `company` and `employee_number` in the shared `fields` list gives every manager the payroll number of each report in the network reply. They do not see it on screen, but an API response is a visibility change (the rule: never widen visibility as a side effect).
- **Fix, two lines:** add the two fields **only when the caller can export** (the helper is called before the read anyway). Managers, central HR and everyone else get exactly the payload they get today. `branches_limited_to` is likewise filled only for exporters.
- The spec says "four additions". Counting, it is **five keys**: three on the reply (`can_export`, `export_blocked`, `branches_limited_to`) and two per person (`company`, `employee_number`).

### 2.4 Personas

| Persona | Effect |
|---|---|
| CXO / System Manager / Administrator | Button, widest file (every active person, every company). Gate 3 passes because `permitted_companies()` returns every company (proven) |
| HR Manager and HR User with a Company permission | Button, own companies only |
| Store HR (HR User + Branch permission, own Employee record in a company) | Button, own branches only; a person with no branch is never in it (`team_days` + `permitted_employee_filters`) |
| Central HR (HR role, no Company permission, no active Employee) | **No button, a sentence, and the server refuses.** This is also how the code comment in `team_days` says tenant admin logins are set up, so expect the tenant's own admin to lose it (measured 2 of 15 on PPJ; DTC not checked, gate G-R9) |
| Line manager, employee | Nothing drawn, server refuses |
| A customer role holding `submit` on Attendance Request but no HR role | Sees the screen as today; no button; refused |

### 2.5 HRMS domains

Attendance: the rows. Org structure: company, branch and department scope. Payroll: the file is used to check payroll but carries no money and changes nothing. Leaves, appraisals, goals, compensation: not touched.

## 3. Non-functional verdicts (against the code I will actually write)

DevOps' numbers, not mine: `team_days` 0.42 s for 2,418 rows, about 3 s for 24,259 (quiet machine), 9 to 19 s on a loaded one. The export costs about one page load, because `team_days` already reads the whole range and slices afterwards.

| Dimension | Verdict | Why |
|---|---|---|
| Performance | **neutral for the screen; one bounded new heavy call** | The screen gains two small reads per load (`permitted_companies`, `permitted_branches`; `team_days` already calls the first in one branch). I have **not** measured the query count; I will, before and after, and put it in the notes. The export is one page-load of cost, capped at 92 days, 10 per user per 10 minutes, no queue |
| Security | **degrades (a new way to take data out), controlled** | Three server gates, POST only, rate limit, audit row first, one source of rows, formula guard, nothing on disk. The control that matters most is the third gate (4) |
| Reliability | **neutral** | The audit write is a new single point of failure by design: if it fails, no file. No retries, no jobs. A cut reply never looks like a finished file (AC-60) |
| Scalability | **neutral now, a watch item later** | About 5.2 KB per row in memory (DevOps): about 250 MB at 34,000 rows, about 1 GB at 186,000. No container memory limit exists. Re-measure when a tenant nears 1,000 active people. Not a problem at 363 (DTC) |
| Maintainability | **slightly degrades, with tests that pin it** | The 16 header names live in two places (server, client reply check) and the five flag words in two (server, `TR_FLAGS`). Two drift tests (AC-44, AC-86) turn silent drift into a red build. A tidier single source would need a shared constant file, which is more than this slice needs |
| Data integrity | **neutral, with one named hole** | The file is a snapshot of rows `team_days` already shows; the count on the button, the pager and the file are the same number (AC-4), and a short file refuses (AC-3, AC-61). The hole is "Left early" (section 0, item 2) |
| Compliance and privacy | **degrades (a copy leaves our controls), and improves the record** | Today HR copies rows by hand and nothing is recorded. After: each file has a durable row naming who, when, filters and count, and no employee. Once downloaded the file is outside our controls for ever (R1, accepted by Surbhi). DPDP sections 3 to 17 are not in force until about 13 May 2027, so nothing here is described as already enforceable |

## 4. Strategy

### 4.1 The ladder (no-over-engineering.md)

**Rung 4: new code.** One whitelisted endpoint in one new module, five added keys to one existing reply, one added Select option, a screen change. No new DocType, field, setting, patch, hook, queue, job, cache, file or dependency.

Why each cheaper rung fails (names, not feelings):

| Rung | Rejected because |
|---|---|
| 1 Already there: Desk "Export" on Attendance | Does not apply the screen's scope (the leaver fence, branch fence, `Active` only), the grace rule for Late in, or the flag words. Surbhi chose to leave Desk alone on 7 Dec. It is a second door, not this one |
| 1 Already there: Frappe's `build_csv_response` (it exists, in `csvutils.py`) | It sets `frappe.response["type"] = "csv"`, so the browser must navigate to it. That bypasses `gpFetch`, so no timeout handling, no `e.late`, no reply check (AC-60), and a failure shows as a browser error page. Its writer also quotes every text cell and writes an empty cell as `""`, which breaks AC-84's "two commas in a row" and AC-38. No BOM |
| 2 Configuration | Nothing to configure produces a scoped file |
| 3 Customisation (Server Script, Report) | A Script Report would re-implement the scope and flags, which is exactly what SEC-1 forbids. A Server Script is not in the repo and cannot be tested the way we need |
| 5, 6 | Nothing new is stored |

### 4.2 How the pieces fit (named, not coded)

**New module `attendance_export.py`**, one endpoint `export_team_days_csv`, in this order:

1. `@frappe.whitelist(methods=["POST"])` outermost, then `_limited(SELF_KEY, "user", limit=10, window=600, message=<the AC-55 sentence>)`. The limiter runs before the body, so a caller who is over the limit never reaches the audit table.
2. Gate 1 and 2: `_may_export()`'s role and `_may_review()` parts. Refusal through `access.refuse` (so it lands in the security log, bytes read back in the test, ALV-391) with one sentence for every cause, plus an audit row.
3. Gate 3 (section 5).
4. `only` must be empty or one of the five flag keys; `held` and `bulk` are refused with a sentence.
5. Call `team_days(...)` **once**, with `page_length` and `limit` both 10,000,000. (Both, because `team_days` clips the page at `min(page_length, limit)` and `limit` defaults to 2,000. Proven by reading it.) Time it.
6. If `len(rows) != total`, refuse ("The list changed while the file was being made...").
7. **Write the audit row and commit** (7.4). If it raises, throw the plain sentence and return nothing.
8. Build the CSV in memory (7.1), sorted by Group by, and return `{"csv", "rows", "filename"}`.

**In `attendance_correction.py`:** one helper `_may_export()` beside `_may_review()`, used by both the endpoint and `team_days`, so the button and the gate cannot differ (AC-24, AC-81). `team_days` gains `can_export`, `export_blocked`, `branches_limited_to`, and the two per-person fields for exporters only (2.3).

**Screen (`portal.js`):** the button and its states live in a module variable `trDl`, **not in the DOM**, because `trChips` rewrites its whole container from five call sites (three inside `hdlLoad`, two in the bulk view code). State in the DOM would be wiped mid-download. The slot sits inside `#tr-chips`, so `policies.html` is not touched.

### 4.3 SEC-1: one source of rows, held structurally

- The export module never reads a table. The only data calls are `team_days(...)` and the audit-row insert. The role and company checks live in `attendance_correction._may_export`, so the export module needs no read of its own.
- An `ast` test parses the module and fails on any call to `get_all`, `get_list`, `get_value`, `db.get_value`, `db.sql`, `qb`, `get_doc` (against any doctype, simpler and stricter than the spec's list), with the audit insert as the one named exception. A second test fails on `for k in row`, `row.values()`, `dict(**row)` so the 16 columns are written by name.
- **Break-test for each (after committing the fix):** add a `frappe.get_all("Employee", ...)`, watch AC-1 and AC-2 go red; append `designation` to the writer, watch AC-35 and AC-36 go red; swap the two identifier sources, watch AC-83 go red; drop the formula guard, watch the end-to-end AC-39 go red. Results go in the notes.
- **The fixture trap (AC-9 rule):** the existing ALV-259 fixture creates no `Attendance` rows, so a download test built on it would assert "the other store is absent" against an empty file. My own fixture inserts submitted rows at fixed past dates and every "absent" check is paired with a wider caller who does have them.

## 5. The third gate: central HR refused

`permitted_companies` (read in `hrms/alvoraa_hr_core/access.py`): System Manager and Administrator get every company (a `get_all` on Company). HR Manager and HR User get their Company User Permissions, else the company of their own **Active** Employee record, else `[]`. Anyone else `[]`.

**Where the check goes: inside the one helper `_may_export()`, as its third test, evaluated on every call and cached nowhere.** The order is: role (HR Manager, HR User, System Manager; Administrator holds every role, proven in `frappe.permissions.get_roles`) then `_may_review()` then `permitted_companies()` not empty.

- The endpoint calls the helper **before** `team_days`. That order matters: for an empty-company caller `team_days` falls into the arm that returns every active employee, so the refusal must come first. A call-order test pins "`team_days` never ran" (AC-78).
- `team_days` calls the same helper to fill `can_export`, and `export_blocked` is "role and `_may_review()` held, companies empty". One helper, two flags, so they cannot differ.
- It lines up with slice 085: `_scope_conditions` already gives an HR login with no company and no branch an empty list, so such a login already cannot open one person's month. The download rule is the same fence.
- The existing ALV-259 caller (store HR whose Employee went `Left`, Company permissions deleted) is now refused. Surbhi said "intended" (Q-15). AC-6 stays split so the leaver fence is proved by a caller who **keeps** a Company permission.
- An edge: a site with **no Company record at all** gives System Manager an empty list, so they would be refused. Not realistic (Employee.company is mandatory); noted.

## 6. How each requirement is met

| Item | How | Proof |
|---|---|---|
| SEC-1 one source | 4.3 | ast test + AC-2 equality with `team_days` |
| SEC-2, 3, 4 never wider; no-branch person outside; named person cannot step out | `team_days` does all three (`permitted_employee_filters`, the branch arm, `_subject` for a named person). The export adds nothing and, thanks to gate 3, never reaches the "everybody" arm | own fixture with submitted rows, five people across two companies, paired controls |
| SEC-5 server role gate, three guard tests | `_may_export()` + `refuse` | role, guest (HTTP 401/403, no row), line manager, plain employee, customer role |
| SEC-6 POST only | `methods=["POST"]`; test `allowed_http_methods_for_whitelisted_func` and a real GET | HTTP test |
| SEC-7 nothing on disk | reply-only. No `File`, no `save_file`, no `open(`, no `tempfile`. Frappe sets `Cache-Control: no-store` on every response by default (read in `app.py: process_response`), so OPS-11 is one assertion in the HTTP test | ast test + `File` rows compared by name |
| SEC-8 no `ignore_permissions` on a read | the only one is the audit insert | line-content match |
| SEC-9 rate limit | `_limited`, 10 in 600 s | `__alvoraa_limit__` read off the function; **the limiter only acts when there is a real HTTP request** (`rate_limit` returns early when `frappe.request` is empty, read in `rate_limiter.py`), so the 11th-call test must go over HTTP |
| SEC-10 date cap | inherited from `team_days`; no number in the export module | AC-21 + break-test (change 92 to 93) |
| SEC-11 formula guard | Frappe's `escape_formula_injection` on every one of the 16 cells, with `csv.writer` (minimal quoting, CRLF), then CR and LF turned into a space | end-to-end test with `=`, `+`, `-`, `@`, tab |
| SEC-12 exactly 16 columns | writer names each | AC-35, 36, 37 |
| PRIV-1 durable row first, refuse if not written | 7.4 | read back after `db.rollback()` |
| PRIV-2 names no employee | `employee` empty; filters in words; `person=yes/no` | test over a named-person export |
| PRIV-3 screen matches record | one string pinned in English and Hindi | string test |
| PRIV-4 no name in file name | server builds it; `1-person` | AC-42 |
| PRIV-5 retention | no purge job, as for joiner exports (default; Q-4 is Surbhi's) | scheduler test |
| PRIV-6 customer paragraph | a document, not code. `docs/security/questionnaire-answers.md` does not exist on origin/dev (proven by listing `docs/security/`); I create it, security engineer words it | G-R5 |
| OPS-1, 5, 11, 12 | as above | |
| OPS-9 check the reply | client checks BOM, header line, CRLF count equals `rows + 1` | AC-60 |
| OPS-10 long wait | 7.3 (recipe corrected) | AC-57 |
| OPS-13 inherit 92 | no second cap, no "too long" state | |
| OPS-14 `_limited`, POST | as above | |
| OPS-16 rows and read time | inside the audit row, no separate log line (spec 6.3) | AC-34 |
| OPS-17 | 7.5 | |

## 7. The specific questions

### 7.1 How the CSV is built and returned so nothing touches disk

`export_cycle_kpis_csv` in `performance_api.py` is the right **shape** (proven): `csv.writer` on an `io.StringIO`, returns `{"csv": ...}`, nothing saved, `_csv_cell` guard. It is not a drop-in, for four reasons I read in it:

1. It is `@frappe.whitelist()` (GET allowed), has no rate limit and no durable record. Its only trace is a `security_logger` line that swallows any failure (and that file rotates at about 2 MB).
2. Its only gate is `_hr_cycle_reviews`, which is its own appraisal scope, not ours.
3. It has no BOM, no cut-reply check on the client, and does not strip CR and LF inside a cell.
4. `_csv_cell` lives in a module that imports `alvoraa_goals` at the top. Importing it would couple attendance export to appraisal code. Frappe's `escape_formula_injection` is the same rule with no such cost. **Risk:** it is in Frappe, so a Frappe upgrade could rename it. The end-to-end formula test fails loudly if it does (a loud failure is the right one). I checked Frappe v16.33.1 in the local container only; the dev and production images are built from the same Dockerfile (inferred, not checked).

The text starts with one U+FEFF; the client's `Blob` is made from the string as given, so the BOM is written once and the browser adds none (AC-41). `pfExportCycleCsv`'s save step is reused as the existing `mpfSaveDoc(blob, name)` (proven present at file level).

### 7.2 Why the file always matches the screen

It is the same `team_days` call with the same filters, run again at the click. The screen's own `trLoad` sends `from_date`, `to_date`, `employee`, `only`, `department`, `branch`; the export takes the same six plus `group`. The server never trusts a client "page" or "total".

### 7.3 The 15-second limit: verified in the source

I read `gpFetch` in `portal.js` on origin/dev. **The analyst is right; DevOps' `{lostAnswerHandled: true}` does nothing for this call.**

- `CALL_LIMIT_MS = 15000` (top of the file).
- `WRITE_CALL` is an anchored regex over the **last segment** of the method name (`method.split(".").pop()`). It lists `save`, `create`, `update`, `send`, `set`, `apply`, `sync`... It does **not** list `export` or `download`.
- The only line that reads the flag is: `if (WRITE_CALL.test(<last segment>) && !(opts && opts.lostAnswerHandled)) return call;`. The flag matters only for a write-named call. For `export_team_days_csv` the test is false, so execution goes on to the 15-second timer whatever `opts` holds.
- After 15 s the timer rejects with `kind: "timeout"` and sets `e.late = call`, "a promise of the answer still on its way". Existing panels already wait on it (the notice form, the leave form, others, proven).

**Plan:** the button stays in Working. On a `timeout` rejection it waits on `e.late` and treats that as the answer; on any other rejection it shows Failed. `gpFetch`, `CALL_LIMIT_MS` and `WRITE_CALL` are not edited, so no other panel's timing moves (AC-62). Do **not** rename the endpoint to start with a write verb to dodge the timer: that would be a hack that hides the intent.

Two more things I read there: `gpSend` turns an unreadable body into `{}`, so a cut 200 reply resolves `undefined`. That is why the client check (AC-60) is not optional. And the nginx and gunicorn limit is 120 s (DevOps, proven), so "wait as long as it takes" ends at 120 s with a Failed state.

### 7.4 The audit row

- A new option `Attendance export` on the `source` Select of `Alvoraa Photo Access Log`. Fields used: `source`, `viewed_by`, `viewed_at`, `viewed_on_date`, `reference_name`. Fields **left empty on purpose:** `employee`, `employee_name`, `checkin`, `document_type`, `reason` (the other slice's field for a removal reason), and **`company` (see section 0, item 3)**.
- Insert with `ignore_permissions=True`, then `frappe.db.commit()`, in the shape of `_write_joiner_row`, but our own function. It raises; the endpoint turns that into the plain sentence and returns nothing. Row first, file second.
- **Widths (proven in Frappe v16.33.1, `_validate_length`):** `reference_name` is `Data`, so it has a 140-character limit enforced on insert. Branch and Department names are free text. So the string is built from the outcome, period, row count and read time first, and the two free-text parts are cut to what is left. A 120-character branch name must not turn the button into a refusal (AC-31). I considered `reason` (Small Text, no limit) and rejected it: another slice owns that field for a different meaning and it is described as "only HR can read".
- The field's own description says it holds "the id of the document ... and nothing else". I update that sentence, and the stale "Seven kinds" sentence, in the same edit.
- Residual: row-first means that if the in-memory build raised after the row, the log says `made` for a file that never left. The build is string formatting over rows already in memory, so I judge this very unlikely; a call-order test pins row-before-build (AC-28). `made` means prepared, not delivered, and the customer paragraph says so.
- Who reads the rows: `System Manager` and `Administrator`. With `company` empty, a company HR Manager, a store HR person and central HR all get nothing from the list and a refusal by name (tests for all three entry points the other slice also uses: list, by name over `/api/resource`, `frappe.client.get`, `getdoc`).

### 7.5 The new Select option and `bench migrate`

What I read: `deploy.yml` sets `migrate=true` for every push-triggered deploy. It swaps the containers first, then turns maintenance mode on, then migrates ("a short window where the new image serves against the old schema. Seconds"). A manual dispatch has an input `run_migrations` that can be false.

So, accurately:

- **Normal push deploy:** for a few seconds the new code and the old schema meet. The insert fails the Select check and the endpoint refuses with the audit sentence. Fails closed, no data harm, and nobody gets a file. If the new `portal.js` is already in front of them, they see the button refuse in that window.
- **The real risk:** a manual deploy with `run_migrations: false`, or a JSON whose `modified` was not changed. Frappe's `import_file` skips a doctype when the file's `modified` is not newer than the database's (proven, `import_file.py`), so **migrate would silently skip the new option**. The other slice set `modified` to 2026-12-08 15:10; mine must be later. This is the one I would put a test on.
- **How the release avoids it:** (a) `modified` bumped; (b) AC-26 reads the installed meta (`frappe.get_meta(...).get_field("source").options`), not the JSON file; (c) release note: never deploy this with `run_migrations: false`; (d) after deploy, one export by a System Manager on the target site before telling anyone (this is also G-R6's check that the served `portal.js` holds the new function).
- I considered making `can_export` false while the option is missing, so nobody sees a refusing button. Rejected: extra code for a window of seconds on a path that fails closed.

### 7.6 Rate limit

Existing `_limited(SELF_KEY, "user", limit=10, window=600, message=<sentence>)` under `@frappe.whitelist(methods=["POST"])`, the order `held_team.send_bulk` already uses. Passing the AC-55 sentence as `message` means the client shows `e.message` for any refused call and needs no special case for a 429 (`gpErr` keeps the server's words for a refusal; read).

**Proposed change to the spec (D-3):** do **not** write an audit row for the "too many" refusal.

- The limiter wraps the function and refuses before the body runs. To write a row we would need a second wrapper around it.
- It would put the flood back: a script over the limit would add one row per call, up to nginx's 120 requests a minute per address, forever, into a table we keep for ever.
- Nothing left the system in a refused call. The 10 rows that put the user over the limit already show who and when.
- With the limiter outermost, each user adds at most 10 rows of any kind per 10 minutes, which also answers Q-7.

If Surbhi wants the row anyway, it is one more wrapper and one more test.

### 7.7 ALV-619, the stuck filter

`trBar` draws the Department and Branch boxes only when the list built from `d.people` has more than one value. After a choice, the server narrows `people`, the list has one value, and the box disappears while `trState.branch` stays set (proven by reading `trBar` and `team_days`; the requester reproduced it in a browser). Fix, inside `trBar` only: draw the box when `values.length > 1` **or** the state holds a value; if the held value is not in the list, add it; `trPicks` already puts "All" first and marks the selected one. This also makes a stale choice visible when the panel is reopened (`trState` persists). Known limit, by design: with a branch chosen the list shows only that branch plus "All"; to switch branch you choose "All" first. Offering every branch would need the server to return them, which is more than this fix needs.

### 7.8 What I propose to delete or not build

Nothing existing is deleted. Dropped from the spec as I read it:

- **The "everybody is false" second check in AC-23.** `_may_export()` already requires `_may_review()`, and `everybody` is `bool(may_review)` from the same call in the same request, so the two cannot differ. The first half of AC-23 (an HR role without submit is refused before `team_days`) stays.
- **The audit row for a rate-limit refusal** (7.6, needs Surbhi's yes).
- **`_csv_cell` import** in favour of Frappe's guard (7.1).
- **No `hooks.py`, `patches.txt`, `policies.html`, `deploy/`, compose or nginx change;** no patch (an option in JSON needs only migrate); no edit to `test_endpoint_guards_045.py` or the 259 fixture. (AC-77)

Kept although tempting to cut: AC-3's "refuse if fewer rows than `total`" (the only guard against a silently short file), AC-44 and AC-86 drift tests (the whole slice promises "the file is the screen"), AC-79's paired control.

## 8. Files I expect to touch

1. NEW `alvoraa_portal/alvoraa_portal/attendance_export.py`
2. `alvoraa_portal/alvoraa_portal/attendance_correction.py`
3. `alvoraa_portal/alvoraa_portal/alvoraa_portal/doctype/alvoraa_photo_access_log/alvoraa_photo_access_log.json`
4. `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js`
5. `alvoraa_portal/alvoraa_portal/public/css/ess/panels.css`
6. `alvoraa_portal/alvoraa_portal/translations/hi.csv`
7. NEW tests `tests/test_attendance_export.py`, `tests/portal_attendance_export_test.js` (how the JS test is registered with `scripts/run_dom_tests.js`: not checked yet)
8. NEW `docs/security/questionnaire-answers.md` (a document)

## 9. Decisions I need from Surbhi before I build

| # | Question | My recommendation |
|---|---|---|
| D-1 | Slice number 100 is used by the employee-documents slice. Renumber? | Keep the folder; name tests `test_attendance_export*` and commits "Attendance export:" |
| D-2 | The exact "Left early" sentence (section 0, item 2). The prototype and the spec disagree, and both are inaccurate for shifts that do not switch early-exit marking on | The wording suggested in item 2. The prototype is updated to the same words |
| D-3 | No audit row for a "too many downloads" refusal | Yes, drop it (7.6) |
| D-4 | `company` and `employee_number` added to the `team_days` reply only for callers who can export | Yes (2.3). This is stricter than the spec and changes no screen |
| D-5 | Use Frappe's `escape_formula_injection`, not `_csv_cell` | Yes (7.1) |
| D-6 | The spec says the screen work waits for the updated prototype. It was updated at 17:05 and shows Record ID, Employee number and the central-login sentence. Please confirm that is the version I build from | I read it; the "about 4 minutes" text is gone, `Record ID` and the no-download sentence are present |

**Still open and not mine:** DTC release gates G-R1, G-R2, G-R9, G-R10; the Hindi native read (G-R4); counsel on the employee notice; Q-4 retention of the audit row (default: no purge).

## 10. What I did not check

- Query count and timings: DevOps' numbers used, nothing re-measured. I will measure the screen's query count before and after.
- Whether DTC shifts tick `enable_early_exit_marking`; DTC data of any kind.
- Whether dev and production run the same Frappe as the local container (inferred yes).
- How `scripts/run_dom_tests.js` discovers a new JS test file.
- Whether any other developer, not session, is in `attendance_correction.py` or `portal.js`.
- I did not run any existing test, in line with usage-discipline (no code has changed).
- Whether `can_raise` and other `team_days` row keys have other readers outside the repo.
