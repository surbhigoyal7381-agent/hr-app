---
slice: 095-employee-loans
artifact: 00-impact-analysis (engineer, step 1 of /slice-build)
author: hrms-fullstack-engineer
date: 2026-12-07
status: DRAFT FOR APPROVAL. No code written. Nothing built, committed, pushed or migrated.
risk tier: 1 (pay, money, a health-related reason, a debt against a named person, permissions)
inputs: 00-STATUS.md, 02-functional-spec.md (with Surbhi's five decisions, 7 Dec), 01-product-brief.md (Revisions 4 to 1), 01b-ux-design.md + prototype-v8 (approved), 01c (12 SEC, 6 PRIV, decisions), 07-devops-inputs.md (OPS-30 to 50), the context files named in the brief, 10 memory notes
---

# 095 Advances and loans: impact analysis and strategy

**What I read.** Code: `origin/dev` at **`0d420080`** ("099 CI fix", fetched 7 Dec 2026). Read with `git show origin/dev:<path>` and `git grep origin/dev`. I opened no worktree and edited nothing in the shared checkout except this file.
**Shared checkout:** `/Users/mac/hr-app`, branch `dev`, HEAD `9ab39cee`. **It is 19 commits behind `origin/dev` and 0 ahead** (proven: `git log HEAD..origin/dev`). The spec was written against the stale `9ab39cee`.
**Frappe source:** not in the checkout. I read it **read-only** (`docker exec ... cat/grep`) in container `alv585-bench`, which belongs to another session. I did not start, stop or write to it. Version: **Frappe v16.35.0** (proven: `git describe` in that container). Where I quote Frappe below it is from there.

**Labels:** **proven** = I read it this session (file and line named). **inferred** = my reasoning. **not checked** = I did not look. `[ASSUMPTION]` = a guess I am asking you to confirm.

---

## 0. Bad news first

1. **19 commits came in from slice 099 (the Approvals page), all by the project's own agent account.** Named: `03752b44` to `0d420080` (proven, `git log`). They change `portal.js`, `inbox_api.py` and `hr_api.py`, which are three of the files 095 must edit. **The spec's bad news 6 ("the Approvals page is not in my checkout") is now out of date: the page is on `origin/dev`.** I read it (section 1). Line numbers in the spec for `hr_api.py` have moved: `submit_advance_request` is at line 3073, not 2967; the employee page's advance read is at about 3190, not 3093.
2. **A second session is about to take the same seat in `inbox_api.py`.** Worktree `alv585-employee-documents` (slice 100) has 5+ unpushed commits that add a **seventh inbox part `documents`** to `PARTS`, `ROW_KEYS` and `parts()` (proven: `git diff origin/dev...HEAD` in that worktree). 095 must add an **eighth**. The inbox has a test that fails if `PARTS` and the builders disagree (`inbox_api.parts()` raises `PartDefinitionError`; `test_inbox_parts_042.py` line 181). Whoever lands second must rebase and fix the pins. See section 8. **Not on the work board** (the board is stale; its newest rows are 6 Dec).
3. **The spec says `get_advances` "returns `purpose`". It does not.** I read the whole function and its helper (`expense_claim.py` 674-712, 741-800, proven). It selects `purpose` but the rows it **returns** carry only the advance name, posting date, paid amount, unclaimed amount, allocated amount, return amount, account and the payment voucher. So the leak on that door is **"this person has a paid advance, of this size, on this date"**, not the reason. It is still a leak (any signed-in user can pass any employee id; it checks nothing), and piece 0 still closes it. But the spec (G-3) and 01c (bad news 1) both overstate it. Correcting it here so it is not quoted back.
4. **HR Manager has no stock right at all on Employee Advance.** The stock permission list is two rows only: Employee and Expense Approver (proven, `employee_advance.json`). So the spec's HR Manager rights (create, read, write, report in their companies) are **new grants**, written as Custom DocPerm rows, not tightenings of something stock gives. Frappe ignores every stock row the moment **one** Custom DocPerm row exists for a doctype (proven, `frappe/permissions.py` `get_valid_perms`, and the comment in `module_access.py` 297-300). DTC already has such rows (01c: Salary Approver submit). So at DTC the rows we must change are Custom DocPerm rows we have **not read yet** (spec T-4). **T-4 is a hard gate on piece 0, not on "the permission migrate" only.**
5. **Report: R-SYNC needs more than feeding `other_deductions`.** The report's `net` comes from `summarise_month`, which subtracts `other_deductions` only if it is passed in; `month_summary` never passes it (proven: `payroll_month.py` 151, 335-337; `payroll_slip.py` 187-210, no `other_deductions` argument; report `_row` line 256-257 copies `s.other_deductions` and `s.net`). If I only fill the report's `other_deductions` cell, **Net in the report will still ignore the loan** and R-SYNC fails on Net. Section 5 piece 5 says how I avoid touching `month_summary` (4 callers elsewhere).
6. **Accounting is missing from the spec.** Payroll Entry's journal treats a deduction whose Additional Salary points at an Employee Advance as a credit to that advance (proven: `payroll_entry.py` 478-522). A **loan** deduction has no such link (brief R0.3), so it goes to the **Salary Component's own account**. If that component has no account for the company, the journal fails. And the loan's Employee Advance account is never relieved by payroll. Same for the one-off Advance Recovery component (its account is read by `add_advance_deduction_entry`). **Not checked:** whether DTC or Grace book payroll journals from Payroll Entry at all. This is a question for Surbhi and the accountant (OQ-E3).
7. **"Open loans at one time" above 1 cannot work.** Frappe refuses a second **recurring** Additional Salary of the same component for the same employee when the dates overlap (proven: `additional_salary.py` `validate_recurring_additional_salary_overlap`, read at `origin/dev`, about lines 105-136). Both loans would use the one Loan EMI component. So a setting above 1 would fail at "Create deduction" with a stock message. Default I propose: refuse a value above 1 when the Company is saved (OQ-E2).
8. **Approvers at DTC may be locked out by their own Employee User Permission.** 450 of 458 DTC users hold an Employee User Permission that covers Employee Advance (01c, 7 Dec; memory `dtc-user-permission-pattern`). Frappe's rule is that a User Permission **restricts**. A Management user with one for their own employee would see **only their own** Employee Advance on every Frappe door (Desk list, Desk submit check), which is exactly the one row they may not decide. Our hook can only **deny**; it cannot grant (proven: `has_controller_permissions` docstring, "Controllers can only deny permission"). **Not checked** whether the Management-profile users hold such a row. This decides whether the Desk backup works at DTC and whether D4 can use `frappe.has_permission`. New check T-8 (section 9).
9. **Grace stays blocked.** "Grace Advance Limit" is not on disk. I grepped `/Users/mac/hrlocal-data` and all of `origin/dev` outside this slice: 0 hits (proven). T-1 stands.
10. **DTC's values (advance while loan open, interest method, max months, HR may mark), QS-5 and counsel C-1 to C-8 still block switch-on, not the build.**

---

## 1. What exists today (read, `origin/dev` `0d420080`)

| Fact | Where | Label |
|---|---|---|
| Employee Advance stock rows: Employee (read, write, create, report, export, email, print, share) and Expense Approver (all, incl. submit, cancel, amend, delete). `track_changes` = 1. No HR rows | `hrms/.../employee_advance/employee_advance.json` | proven |
| `before_submit` only fills the advance account; `validate` checks Active employee | `employee_advance.py` 54-98 | proven |
| No `permission_query_conditions` or `has_permission` for Employee Advance in either `hooks.py`. Our hooks have the dicts at `alvoraa_portal/hooks.py` 664-724 (precedent: `Alvoraa Register Notice`, `Alvoraa Data Review Item`) | grep | proven |
| `submit_advance_request(purpose, amount)`: `ignore_permissions=True`, no checks, plain GET-able whitelist. **One production caller**: `portal.js` 14439. Two mentions in `portal_phone_070_test.js` | `hr_api.py` 3073; grep | proven |
| The employee page reads its advances with `ignore_permissions`, limited to the caller's own employee, inside `get_requests_history` | `hr_api.py` ~3190-3210 | proven |
| `features.advance_request` = `frappe.has_permission("Employee Advance", "create")` (a doctype-level check; hooks do not run on it) | `hr_api.py` 1776 | proven |
| `hrms.api.get_employee_advance_balance`: whitelisted, **own employee only** (`get_current_employee`), returns `purpose`. Called by the mobile Vue app (`advances.js`) | `hrms/api/__init__.py` 641-668 | proven. **Not a leak; the spec did not list it.** Still reads the field set we are changing; no signature change |
| `expense_claim.get_advances`: **3 production callers**: `expense_claim.js` 456 and 565, `Form.vue` 131. Tests: `test_expense_claim.py`, `test_employee_advance.py` | grep | proven |
| `get_payment_entry_for_employee` is **shared by four doctypes** (Employee Advance, Expense Claim, Leave Encashment, Gratuity); callers `employee_advance.js` 106, `expense_claim.js` 362, `leave_encashment.js` 117, `gratuity.js` 38 | grep | proven. The wrapper must pass the other three through untouched |
| `get_additional_salaries(employee, start, end, type)`: **one production caller**, `salary_slip.py` 1611. Recurring rows match when `from_date <= period end and to_date >= period end` | `additional_salary.py` 292-327 | proven. No signature change planned |
| `Branch` scope: Employee Advance already has `alvoraa_branch` (a copy of the employee's branch), so a store-HR user with a Branch User Permission is already trimmed by Frappe | `branch_scope.py` 28 | proven. Our hook stacks on it (AND), never replaces it |
| Approvals page: `AP_GROUPS` (portal.js 7927), `AP_PART` map (7930), `AP_DECIDE` table (8215), `apGone` matches "already been decided" (8255), menu badge from `get_nav_counts` (`inbox_api.py` 1204) | `portal.js`, `inbox_api.py` | proven |
| Inbox parts: `PARTS`, `APPROVAL_PARTS` (88), `ROW_KEYS` (113), `parts()` (1165). Rule in `test_frame_endpoint_registry_034`: **no `ignore_permissions` in `inbox_api.py`, no module-level mutable state** | `inbox_api.py`; test header | proven |
| Decide precedent: `hr_api.decide_expense` (2637): POST, row lock, `refuse()`, `refuse_own_decision()`, `already_decided_sentence()` (1077), escapes the reason, no `ignore_permissions` | `hr_api.py` | proven |
| Company guards precedent: `held_day.guard_company_settings`, `payslip_sharing.guard_company_settings`, in `doc_events["Company"]["validate"]` | `hooks.py` 496-505 | proven |
| `permitted_companies(user)` returns **every company for System Manager**; for HR roles the User Permission companies or their own | `access.py` 238-260 | proven. **A trap for the hook** (section 4) |
| `refuse_own_submit` is wired as `before_submit` on 4 doctypes (Leave Application, Attendance Request and two more) | `hooks.py` 262, 518, 606, 638 | proven. Employee Advance is the fifth entry |
| Frappe: controller `has_permission` hooks can only deny; a falsy return denies | `permissions.py` 483-500 (v16.35.0) | proven |
| Frappe: a change to a **submitted** document is checked as `submit` (`update_after_submit` calls `check_permission("submit")`) | `document.py` ~1142-1146 (v16.35.0) | proven |
| Frappe: `get_cached_value` is cleared on save (`clear_document_cache`, and again after commit) | `document.py` 1480, 2320-2338 | proven |
| Frappe: a report needs the Report roles (or a **Custom Role**) **and** the `report` right on its reference doctype | `report.py` 140-155 (`is_permitted`, `get_custom_allowed_roles`), `query_report.py` 43-49 | proven |
| Full and Final Statement lists a paid advance as owed at `paid - (claimed + returned)`; a loan deduction is not linked, so after 4 EMIs the whole loan still shows | `full_and_final_statement.py` 340-357 | proven (spec bad news 2 confirmed) |
| Stock `validate_salary_structure` resets "overwrite" to 0 when the component is not in the person's Salary Structure, and shows a message | `additional_salary.py` 68-96 | proven. Our two components are never in a structure, so the spec's assumption for AC-90 holds by reading; the test still runs. The server action sets it to 0 itself so HR does not see the message |

---

## 2. Cross-module reach, with caller counts

Counts are from `git grep origin/dev` (`0d420080`). "Prod" = not a test and not a doc.

| What I will change | Callers (prod) | Tests that pin it | Plan |
|---|---|---|---|
| `hr_api.submit_advance_request(purpose, amount)` | **1** (`portal.js` 14439) | `portal_phone_070_test.js` (2 mentions) | New signature (kind, reason, amount, months). Caller updated in the same commit. **No shim** |
| `hr_api.get_requests_history` (the advances list in it) | `portal.js` (reloadAdvHistory, plus other panels) | 084's worktree also edits this function (see section 8) | Add fields to the advance rows only. New function for anything else |
| `inbox_api.PARTS`, `APPROVAL_PARTS`, `ROW_KEYS`, `parts()`, `get_nav_counts` | `get_nav_counts` and `get_inbox` call `parts()`; `home_api` and the frame read the result | `test_inbox_parts_042`, `test_inbox_counts_034`, `test_scale_flatness_044` (query budget), `test_no_repeat_queries_044`, `test_approvals_099`, `test_approvals_personas_099`, `portal_approvals_099_test.js` | One new part. Non-approvers: **0 statements** (`available=False`, as the spec's OPS-36). Tests above are updated in the same commit and re-measured |
| `portal.js`: `AP_GROUPS`, `AP_PART`, `AP_DECIDE`, request panel, history row | n/a (one file) | `portal_approvals_099_test.js`, DOM tests | Add one group; new panel block with its own prefix; no move of existing code |
| `expense_claim.get_advances` (wrapped by `override_whitelisted_methods`) | **3** (2 in `expense_claim.js`, 1 in `Form.vue`) | `test_expense_claim.py`, `test_employee_advance.py` (stock) | Wrapper: own employee, or HR in scope. Output unchanged |
| `get_payment_entry_for_employee` (wrapped) | **4** doctypes' JS | `test_erpnext_integration_178.py` line 320 calls it for an Employee Advance | Wrapper acts **only** when `dt == "Employee Advance"`; every other call passes through. Test pins all four |
| `create_return_through_additional_salary` | 1 (`employee_advance.js` 93) | none found | Refuses for Kind = Loan (wrapper). Advance path unchanged |
| `get_additional_salaries` | 1 (`salary_slip.py` 1611) | stock | **Not changed.** Two new callers (report, slip check) |
| `month_summary` / `summarise_month` | `month_summary`: 5 files (report, daily workings, `leave_rules` x2, slip validate, grooming check); `summarise_month`: 1 (`payroll_slip.py` 187) | `test_salary_report.py` 299 and 493 assert `gross - other_deductions == net` | **Not changed** (section 5, piece 5) |
| `salary_components_and_workings.py` `execute` | report framework | `test_salary_report.py` | Feed, per person, wrapped |
| `payroll_slip.before_submit` list in `hooks.py` | `doc_events["Salary Slip"]["before_submit"]` (2 entries today) | `test_grooming_cap_066.py` | Third entry at the end |
| `doc_events["Company"]["validate"]` | list of 3 | held-day and payslip-sharing guard tests | Fourth entry at the end |
| `override_whitelisted_methods` | one dict, 5 keys | n/a | Two keys added to the same dict (hooks.py 1043 warns: one dict only) |
| `after_migrate` and `after_install` lists | both | `scripts/check_app_integrity.py` | One line each, at the end, with a comment |
| `permission_query_conditions` / `has_permission` dicts | one each | none for Employee Advance | One entry each |
| Employee Advance Summary report (roles, `report` right) | Workspace links in `expenses.json`, `hr_setup.json` | none | Custom Role + rights (section 5) |
| Company Custom Fields (10) | `payslip_sharing`, `held_day` are neighbours | `test_no_repeat_queries_044` | Created by a safe-to-rerun function; **read by Home only through one cached read** |
| `alvoraa_goals`, `alvox_compensation` | none | n/a | **Untouched.** `alvox_compensation` is not in this checkout (not checked) |
| `Employee` | `employee_field_rights.apply` runs every migrate and deletes some Custom DocPerm rows on **Employee** | n/a | Our rows are on Employee Advance only. I do not touch Employee's rows |

**`alvoraa_goals` and `alvox_compensation`:** no reach. `git grep "Employee Advance" origin/dev` listed no file under `alvoraa_goals` (proven by the file list). The `advance_review_status` strings in `portal.js` are appraisal calls, not advances (line 23420 context). `alvox_compensation` is not in this checkout (not checked).

---

## 3. Personas and HRMS domains

| Persona | What changes | Risk |
|---|---|---|
| **Employee** | New request screen (reason list, limit, cost); sees only their own requests; **loses** write, share, export, report on Employee Advance | If a tenant uses Employee Advance for travel advances by Desk write, that stops (OQ-S10; 0 rows on all 10 sites, so no live user) |
| **Line manager** | **Nothing.** Holding Expense Approver gives no read | The privacy promise on screen ("Your manager cannot") is only true after piece 0 |
| **Loan Approver** (Management at DTC) | Reads, edits the amount down, approves or declines in their companies. Never sees pay | Section 0 item 8 (own Employee permission) |
| **HR Manager** | New rights on Employee Advance; documents, Create deduction; cannot approve, cannot change policy | Their "Create deduction" writes an Additional Salary |
| **HR User** | Sees no request (QS-1). **But** the Salary Workings report lists HR User; once fed, it shows the EMI amount in "Other deductions" (amount only, no reason) | Visibility delta (OQ-E7) |
| **CXO / System Manager** | Reads **no** request unless also Loan Approver or HR Manager. Reads Version rows (R-3) | `permitted_companies` would hand a System Manager every company; the hook must not use it for that role (section 4) |
| **Accounts Manager** | No right on Employee Advance; blocked from the Company loan fields | Can still edit other Company fields |

**HRMS domains:** payroll (main: two components, Additional Salary, slip, report, ledger), expense and advances, org structure (company scope), exit (final settlement wording). **Attendance:** touched only through payment days: `Depends on Payment Days` is **off** so absence cannot shrink an EMI (proven: `salary_slip.py` 2126-2160 scales only when the row's component depends on payment days). The attendance engine lines (`ENGINE_LINES`: red, green, grooming, overtime in `payroll_slip.py` 68-73) are **excluded** from the new check by component name and by `ref_doctype = Alvoraa Payroll Rule Set`. **Leaves:** untouched. **Appraisals, goals, learning:** untouched.

---

## 4. Verdicts on the seven non-functional dimensions

| Dimension | Verdict | Why |
|---|---|---|
| **Performance** | **Neutral for most, small bounded degrade for approvers and payroll.** | Home and the bell for non-approvers: 0 new statements (pinned by `test_no_repeat_queries_044`, `test_scale_flatness_044`). Approvers: +1 count in `get_nav_counts`, flat with headcount. Report: +1 `get_additional_salaries` per person (about 94 at DTC, **estimate**; budget 3 s; **measure, batch only if it misses**). Slip submit: +1 indexed query, no `month_summary` (OPS-32). Employee page: one call, about 5 indexed reads. **Nothing measured yet** |
| **Security** | **Improves.** | Closes ALV-600 (reads on 6 doors), removes the `ignore_permissions` insert, takes submit off two roles, locks Company policy. Adds 4 POST endpoints and **two** narrow `ignore_permissions` writes (Not accepted, documents). Net: one removed, two added, each registered |
| **Reliability** | **Slightly degrades, on purpose.** | The slip check **refuses a submit** when slip and report disagree (fails closed; Payroll Entry carries on past a refused slip, but a person is then unpaid until HR saves again). Mitigation: the refusal says what to do; the "not submitted" count must be visible (T-6); the report wraps each person so one bad row cannot blank it |
| **Scalability** | **Neutral.** | About 450 rows a month at most. No query in a loop. One salary read per Approvals page, not per row. No new queue, job, cache, index |
| **Maintainability** | **Slightly degrades.** | An eighth inbox part (a contract with a test), two new modules, a permission function over a doctype where DTC has hand-made rows, the same EMI formula in Python and in the browser. Mitigation: one function each, one shared test fed the same cases, every new hook entry commented and listed in section 6 |
| **Data integrity** | **Improves, with two loose ends.** | Row locks on decide and Not accepted; EMI stored at approval; one source for slip and report. Loose ends: **ledger for a loan** (section 0.6) and **Full and Final** overstatement (needs HR wording, OQ-S7). The Additional Salary "disabled" trap is **reduced, not removed** (section 7) |
| **Compliance / privacy** | **Improves, one open delta.** | Closes reads of a health-related reason and of a debt; no cheque numbers, no bank details; notices carry no amount or note. Open: retention length (counsel C-5; nothing built to purge, debt before **13 May 2027** per spec), the HR User report delta, the 450-of-458 permission finding (**not a breach: 0 rows today**) |

---

## 5. Strategy

### 5.1 Cost-ladder position

**Rung 3 (customisation) with a little rung 4 (code). No new DocType, no new app, no new queue, job, cache, index or flag.** Same as the spec. Cheaper rungs rejected, in plain words:

| Rung | Rejected because |
|---|---|
| Already there | Stock Employee Advance has no limit, no loan fields, no decline, no company policy, and **its read is open** |
| Configuration only | Cannot refuse an over-limit amount, run the order rules, or close the six read doors. Custom DocPerm rows and a Custom Role are used wherever configuration is enough (pieces 0 and 1) |
| Frappe Workflow | Rejected in Revision 3 D2 (the portal inserts a Draft; Desk submits; the Attendance Request failure at Grace on 22 Nov) |
| Lending app | Rejected in Revision 1; the policy fits Employee Advance plus a recurring Additional Salary |
| Edit `hrms/` source | Fork rule: no new edit inside the vendored tree (ALV-169, `hooks.py` 495). **Every piece below uses hooks, Custom Fields, Custom DocPerm or Custom Role.** The one place a vendored edit would be the neat answer (the Summary report's company filter) I propose to avoid (OQ-E1) |

### 5.2 Order of pieces

Each piece ships with its tests in the same commit and is a thin vertical slice. Spec section 4 order stands; I add 0c-0e detail and put the parts that touch `inbox_api.py` last, because of slice 100.

| Piece | Content | Mechanism and why not cheaper | Files (est.) |
|---|---|---|---|
| **0a** | **Read lock (SEC-1).** `advance_query_conditions(user)` and `advance_has_permission(doc, ptype, user)` in a new `advance_access.py`. Allowed readers: the employee (`user_id`), Loan Approver (their companies), HR Manager (their companies). **The hook must test the HR Manager role first**, then call `permitted_companies`, because that function returns every company to a System Manager (S must see nothing). Returns SQL built with `frappe.db.escape`. The has_permission side returns True **only** for allowed cases | Extension (hook pair). Precedent `register_notice.notice_query_conditions` and `notice_has_permission`. Cheaper rung (rows alone) rejected: rows cannot say "own record" for a record HR can create for others | `advance_access.py` (new), `hooks.py` (2 lines) |
| **0b** | **The rows (SEC-2, SEC-3).** One safe-to-rerun function, in `after_migrate` **and** `after_install`. It reads the current Custom DocPerm rows on Employee Advance and **only then** writes: Employee (read, create), Loan Approver (read, write, submit), HR Manager (read, create, write, report), removes `submit/cancel/amend/delete` (and the whole row for Expense Approver; read for Salary Approver where it exists). **It never deletes a row it was not told about** (DTC has hand-made rows, memory `dtc-handmade-permlevel-rows`). Where a tenant has no Custom rows, it copies the stock rows first (as `employee_field_rights.apply` does), because writing one row would otherwise **delete everyone's stock rights** | Configuration written by code (re-applied every migrate, like `employee_field_rights.apply`). Cheaper (a fixture) rejected: a fixture replaces a tenant's rows by name | same file, `hooks.py` |
| **0c** | **`get_advances` wrapper (G-3).** Allowed when the claim's employee is the caller, or the caller is HR in scope (`access.employee_in_scope`). Otherwise the one sentence "This was not found." Output unchanged | `override_whitelisted_methods`, one key. 3 callers keep working | `advance_access.py`, `hooks.py` |
| **0d** | **Summary report (G-2).** A **Custom Role** for the report (no `hrms` edit; the report's own roles are re-synced from its JSON on migrate, a Custom Role is not), and the `report` right off Employee and Expense Approver (0b). Frappe needs **both** report roles and the `report` right (proven) | Configuration, written by the same function | same file |
| **0e** | Tests for 0a to 0d: the SEC-1 door matrix on **every** door (list, get, count, `reportview`, `frappe.client`, report, export, share, link search, `get_advances`, both `get_payment_entry` paths). Test users per spec section 1, with **no broad Employee User Permission** on the test site (otherwise the tests pass without the hook). Then **break each lock and watch its test fail** | n/a | `tests/test_advance_access_095.py` |
| **1** | Role **Loan Approver** (`desk_access` = 1, never forced off: it is the exception to the repo's habit, hooks 919-1037). Custom Fields on Employee Advance (about 19) and Company (10), under a name prefix `alvoraa_`. Two Salary Components, created if missing, never overwritten. **One EMI and limit function.** Company guard (SEC-11), `validate` refusing "max months >= 2, interest > 0, method blank", and "open loans > 1" (OQ-E2) | Extension. Precedent: `payslip_sharing.after_migrate` (Custom Fields on Company), `held_day.guard_company_settings` (compare stored values; **not** permlevels, which reset silently, memory `frappe-permlevel-order-and-setters`). Not added to `baseline.py` | `advance_loans.py` (new), `hooks.py` |
| **2** | Rules in the document (`validate` and `before_submit` via `doc_events["Employee Advance"]`, so Desk, REST and import obey); `submit_advance_request` gets the new signature, POST, no `ignore_permissions`, `_limited(SELF_KEY, "user", 5)`; one read call for the employee page; the request panel (`requests.html`, `portal.js` block with its own prefix) | Extension. The rules live in the document (`.claude/context/data-doors.md`). Cheaper (rules only in the portal call) rejected: that is a door that lets Desk skip them | `advance_loans.py`, `hr_api.py`, `portal.js`, `requests.html` |
| **3** | **Approver surfaces.** The inbox part `advance_loan_approvals`, an Approvals group (`AP_GROUPS`, `AP_PART`, `AP_DECIDE`), `decide_advance` (POST, row lock then employee lock, modelled on `decide_expense`), `mark_not_accepted`, the Desk form script (`doctype_js`), the wrapper that refuses the stock payment for a declined, not-accepted or documents-missing request | Extension. The Approvals page and `decide_expense` are the precedent | `inbox_api.py`, `hr_api.py`, `portal.js`, new `public/js/employee_advance_loans.js`, `hooks.py` |
| **4** | HR steps: documents received and returned, **Create deduction** (HR's own rights, not `ignore_permissions`; sets "overwrite" to 0 itself; To date = last day of last month), the Full and Final wording | Extension | `advance_loans.py`, `hr_api.py` |
| **5** | **DTC only.** Report feed and slip check (section 5.3). Grace gets the slip check when it has a rule set (Q-B yes) and **only after T-1** | Extension | `salary_components_and_workings.py`, `payroll_slip.py`, `hooks.py` |
| **6** | Notices (one text function, queue `short`, after commit, one job per recipient, record id only), menu label, counts | Extension | `advance_loans.py`, `inbox_api.py` |

### 5.3 R-SYNC: how the report and the slip agree (piece 5)

* **One function** `loan_deductions(employee, start, end)` calls `get_additional_salaries(employee, start, end, "deductions")` and keeps only rows whose component is **Advance Recovery or Loan EMI** (OQ-S3, agreed). Both the report and the slip check call it. No second query path.
* **Report.** After `month_summary` in the report's loop, set `summary.other_deductions = loan` and **`summary.net = summary.net - loan`** on that one object. `month_summary`, `summarise_month` and their 5 other callers are **not changed**. `test_salary_report.py` 299 and 493 (gross minus other deductions equals net) stay true. Each person is wrapped in `try/except` so one bad row flags that person (OPS-31).
* **Slip.** `before_submit`, third entry, only when `rule_set_for(company)` is set. It compares the slip's rows for the two components against the same function's rows, **both directions** (a row on the slip with no live Additional Salary behind it, and a live one missing from the slip). Message to the slip's error only, never to a log (OPS-47). **This is also what catches the "disabled" trap for these two components** (section 7).
* **Out of scope, said plainly:** PF, tax and other structure deductions. "Net on the slip equals Net in the report" is true only where there are none (brief Q2; **not checked** at DTC or Grace).

### 5.4 What I would not build (subtract pass, first draft)

Dropped from the spec's own list, again, by me: the approver re-check call (OQ-S8, already dropped), a stored limit, a stored first month, a second reason field, a purge job. **Could still go if you want it smaller:** the stored interest rate and method (two fields), the HR notice "A loan was approved", the example line on Company. I keep all three; the first protects a promise (the number does not move after approval).

---

## 6. How each SEC, PRIV and OPS item will be met

OPS-1 to OPS-29 (the earlier set) stand as written in 07 section 2 and are mapped in the spec's section 20.5. I list OPS-30 to 50 below, as asked. I did **not** re-read OPS-14 to 29 line by line.

| Item | How it will be met (mechanism and the test that proves it) |
|---|---|
| **SEC-1** read only by owner, Loan Approver, HR Manager (their companies) | Piece 0a hook pair + 0b rows + 0c + 0d. Test: the door matrix (0e), written to fail first |
| **SEC-2** only Loan Approver submits | 0b removes Expense Approver (whole row) and Salary Approver submit; `before_submit` D4 check; test `has_permission(..., "submit")` for all 8 roles (AC-7) |
| **SEC-3** Loan Approver has the least | Rows read, write, submit only; no right on Employee, Salary Structure Assignment, Slip, Additional Salary, Payment Entry. Piece 1 proves the Desk form opens as a Loan Approver with no Employee right (the `employee_name` is a stored field; link validation does not need read, **inferred, to be proved**) |
| **SEC-4** born clean, facts fixed after send | `before_insert`/`validate` set and refuse the server-owned fields; B1 refuses changes to kind, reason, asked amount, months. Tests read the **stored** value (memory `frappe-read-only-not-enforced-on-save`) |
| **SEC-5** rules again at decision, under a lock, both doors | `before_submit`: `for_update` on the request, then the employee row, **then** count. Two-connection tests (AC-54, 77, 140), real threads, separate DB connections |
| **SEC-6** POST only, rate limited, no-store, minimum rights | `@frappe.whitelist(methods=["POST"])` + `_limited(SELF_KEY, "user", n)` (precedent `employee_documents_read.py` 136) + `Cache-Control: no-store` (precedent `data_review.py` 1156). Test the **real HTTP response** and a call past the limit, because a no-argument call goes as a GET and is never limited (083 OPS-22) |
| **SEC-7** pay never leaves the server | One function returns words ("Within / Over"), never the figure; the limit is never stored; Loan Approver payload contains no pay (test greps the payload and the error text) |
| **SEC-8** Not accepted narrow, timely, recorded | Narrow action under the same lock as payment; wrapper refuses payment for a not-accepted request; HR's right read **from the database at call time** (not cached); `ignore_permissions` register entry |
| **SEC-9** HR steps in order, never on own request | Server actions with the order checks; refuse when the employee is the caller |
| **SEC-10** rebuildable a year later | Writes through **document save** (not `db_set`) so `track_changes` makes a Version row; `decided_by/on` stored |
| **SEC-11** Company policy, System Manager only | `doc_events["Company"]["validate"]` guard comparing stored values; plus read-back after save (OPS-35, 41) |
| **SEC-12** free text is text, kept short | `html.escape` on store (precedent `decide_expense`), `textContent` in the page, 140-character check on the server |
| **PRIV-1** collect only the inventory | No cheque numbers, bank, limit, salary base. Check at review: the Custom Field list equals spec 6.2 |
| **PRIV-2** seen only by the §3 people | Same as SEC-1 + the Approvals part reads through `get_list` (no `ignore_permissions` in `inbox_api.py`, a standing test) |
| **PRIV-3** notices carry no amount, reason, name or note | One fixed-text function; a test asserts no digit, no name in the Notification Log row and the queued job's arguments |
| **PRIV-4** the line under the reason box stays true | Test ties "Your manager cannot" to SEC-1 (an Expense Approver cannot read a request) |
| **PRIV-5** retention answer before switch-on; no purge built | Nothing built. Counsel C-5 answers before switch-on. Debt before **13 May 2027** is carried in the notes |
| **PRIV-6** leavers cannot send or approve | `validate_active_employee` (stock) + our D3; test with E1 marked Left |
| **OPS-30** test as a second employee first | **First test written, run on the unchanged code to show it fails** (proves the hole), then the fix |
| **OPS-31** report per person, wrapped, timed | 5.3; measured on a **seeded 94-person copy**, then 450 |
| **OPS-32** slip check one query, no `month_summary` | 5.3; time 94 submits with the check on and off |
| **OPS-33** Pay menu label from a read the page already makes | `frappe.get_cached_value("Company", ..., "alvoraa_loan_max_months")` inside the **existing** features read; `test_no_repeat_queries_044` must stay green. **Money rules read the database fresh, not the cache** (section 7) |
| **OPS-34** never store the limit | No such field exists in spec 6.2; review check |
| **OPS-35, 41** read back Company after save; record changes | Company has `track_changes` (per 01c, **not re-read**); the engineer reads it back in the migrate check and in a test |
| **OPS-36** nav counts: 0 with no read for non-approvers | `available = ("Loan Approver" in frappe.get_roles())`, no query. `get_roles` is Frappe's own per-session cached read (**not checked** that it costs no statement; the 044 flatness test will say). Added to `APPROVAL_PARTS` |
| **OPS-37** re-check call | Dropped by Surbhi (decision 5) |
| **OPS-38** approval rules in the document, both doors | One test per rule, run through Desk submit **and** the portal call |
| **OPS-39** decide is POST, limit 60, first decision wins, "already been decided" kept | `decide_advance`; the sentence is a test constant because `apGone` matches it |
| **OPS-40** Not accepted refuses after payment, HR when tick is off, strangers | F1-F4; two-connection test for payment versus Not accepted |
| **OPS-42** Not accepted notices: `short`, after commit, one job each, id only | `frappe.enqueue(..., queue="short", enqueue_after_commit=True)`; a failed notice never undoes the "no" |
| **OPS-43** note readable only by owner, approver, HR | The hook pair covers the stock REST path; test the **Version** history door (track-changes) |
| **OPS-44** limits per user, proven | Starting limits (estimates): send 5/h, decide 60/h, Not accepted 5/h (employee) and 30/h (HR). A test calls past each limit over HTTP |
| **OPS-45** no-store, no `allow_guest` | Header test on the real response; no-login call refused |
| **OPS-46** report role list not widened | Not changed (HR Manager, HR User, System Manager). See OQ-E7 |
| **OPS-47** slip message to the slip only | Test: Error Log and log files have no figure after a refusal |
| **OPS-48** migrate safe to re-run; read back | Run twice and diff; read back fields, rows, role, components; count sites; **fresh dump first and its size noted**; rehearse on a copy. The Custom DocPerm delete trap (`employee_field_rights.apply`) is read, not assumed (**not checked**: whether our rows survive a migrate on DTC) |
| **OPS-49** `check_app_integrity.py` and CI static checks | Run before every commit; no Custom Field reuses a stock name (fields are prefixed `alvoraa_`) |
| **OPS-50** never delete loan rows, notes, Versions | No delete path built; `demo/` scripts must not touch these doctypes |

---

## 7. Consequences I anticipate

| Subject | What I expect, and what I do about it |
|---|---|
| **Cache: Company settings** | Two kinds of read. **Display** (the menu label, the page title) uses `get_cached_value`: Frappe clears it on save and again after commit, so the stale window is the gap between two Redis deletes. **Money rules** (cap %, HR may mark, max months at approval, open-loan max) use `frappe.db.get_value` on the POST action: it costs one statement on a write path, not on Home. Spec section 13 says "Company numbers not cached"; this is the exact meaning I will build. **Not cached ever:** the limit, the salary base, "within/over" |
| **Employee page and the Approvals list** | `no-store`; nothing in `frappe.cache()` keyed by user for pay-derived answers |
| **Hook side-effects on Employee Advance** | New `doc_events` run **after** the stock controller method. Stock `before_submit` throws when the advance account is missing; ours runs after, so a request with no advance account fails with the stock sentence first. Test with a Company that has no account (CI companies, ALV-335) |
| **Hook side-effects on Additional Salary** | **None added.** I make rows; I do not hook it. Stock rules still bite: one recurring row per component per person per period (item 0.7); `To date` may not pass the relieving date (a natural guard for leavers); the row needs a Salary Structure Assignment dated on or before its start |
| **The "disabled" trap** | Ticking Disabled on our Additional Salary does **not** pull the row off a slip already drafted (memory, measured 27 Nov). Our slip check compares slip rows to **live** rows, so a draft slip still holding a dead row is **refused at submit** for these two components, and HR is told to save the slip again. That is the one place the check earns its cost. For a cancelled row (OQ-S13) the same. Not designed: a **second** slip already submitted with the old figure |
| **Salary Slip** | One new `before_submit` entry; no change to `validate`. Payment-days scaling is avoided by the component flag, **proved** in a test with absence, not assumed. `payment_days` is replaced by the engine at DTC, so the flag matters there more than anywhere |
| **Company** | Ten Custom Fields on a doctype read on many pages. A new column adds no query on its own. The guard adds one comparison on save only |
| **Migrate patches: re-run safety** | One function per concern, each "create if missing, set if different": fields (`create_custom_fields` is safe to re-run, precedent `payslip_sharing`), role (existing-role branch must **not** force Desk off, the opposite of `joiner_invite.make_role` line 291), components (never overwritten), rows (read first, never blanket-delete). **Registered in both `after_migrate` and `after_install`**: a fresh CI site never runs a migrate (comment in `branch_scope.after_migrate`; `hooks.py` 931). Run **twice** and diff the rows. **Not a patch** (`patches.txt`): a patch runs once and a fresh install marks it done |
| **Frappe asks for `submit` to change a submitted doc** | Proven. So HR's tick on an approved request fails by design. The narrow actions use `doc.flags.ignore_permissions` after their own who/state/scope checks and save the document (Version row). Registered in the `ignore_permissions` register (two entries) |
| **ALV-592 and slice 044 repeat-query tests** | Three guards: (1) the menu label reads Company through the cached read the page already makes; (2) the new inbox part is `available=False` with **no query** for non-approvers; (3) after any Home-reaching change I run `test_no_repeat_queries_044`, `test_scale_flatness_044`, `test_home_076` and **read the statement counts**, because a behavioural test with 15 passes missed a repeated query once (memory `behavioural-tests-miss-repeated-queries`). New part also needs its row-key whitelist in `ROW_KEYS` or `row_keys()` raises |
| **`get_roles()` for the part's `available`** | **Not checked** that it is free; the flatness test will show it |
| **Duplicate send after a lost answer** | The employee panel sends with `lostAnswerHandled` and no server guard (070). At DTC the second send is refused by "one advance a month" with the wrong-feeling sentence "Not available this month" (the first one **did** go). Where a company has no per-month cap, a duplicate row is possible. **Proposal: no guard** (cap covers DTC; a guard is more code). Surbhi to confirm (OQ-E10) |
| **`has_permission` silently True** | Memory `frappe-has-permission-applicable-for-trap`: with narrow Employee permissions, Frappe's own doc check answers True and skips the check. So my hook and D4 **do not call `frappe.has_permission` to scope**; they compare the request's company with the user's companies themselves. (The `submit` right itself still comes from the row.) |
| **Role profile undoes `add_roles`** | Loan Approver goes into the **Role Profile** ("Management" at DTC), never onto a user (memory `people-trends-hr-leaders`). Per-tenant data step, with a one-user check after (the profile pushes by a background job) |
| **Payment Entry created from the Payment Entry list** | Not stopped (residual R-5, spec). Said in the notes |
| **Full and Final** | HR changes the auto line to "Balance today" by hand (OQ-S7, default "add the third step"). The statement itself is vendored; no edit |
| **Accounting** | Section 0.6. **Tenant step** (not code): the account on both components per company, chosen by the accountant. If DTC never books payroll journals from Payroll Entry, nothing breaks |
| **Retention and breach** | Request rows are kept; length is counsel's. The "which requests were affected" query is one `frappe.get_all` on Employee Advance by company and date; I will write it in the notes so it can run in minutes |
| **`hrms` mobile app (Vue)** | `advances.js` lists via `get_employee_advance_balance` (own only, unchanged); `Form.vue` calls `get_advances` (wrapper keeps working for own). **Not checked:** whether any tenant uses the Vue app |

---

## 8. Parallel-work check (`parallel-work.md`)

| File I will change | Hot? | Who else | Plan |
|---|---|---|---|
| `alvoraa_portal/hooks.py` | **Yes** | Worktrees `alv585-employee-documents` (slice 100) and `release-088-alv436` have unpushed edits (proven: `git diff --name-only origin/dev...HEAD` per worktree). Board: ALV-318, ALV-281, ALV-328, ALV-337, 082 list hooks.py too | Entries only at the **end** of lists, one per line, with a comment. Never rewrite a block. One dict for `override_whitelisted_methods` |
| `inbox_api.py` | Shared API file | **Slice 100 adds a seventh part** (unpushed) | **Sequence.** My inbox part (piece 3) waits for slice 100 to land, then I rebase, add the eighth part at the end of `PARTS`, and update the pins. Pieces 0 to 2 do not touch this file. **Ask:** which lands first (OQ-E5) |
| `hr_api.py` | Shared API file | `084-employee-window` and slice 100 edit it (`get_requests_history`, `get_my_documents`) | New functions for new work. In `get_requests_history` I change only the advance rows' fields. Signature of `submit_advance_request` changes; its **1** prod caller changes with it |
| `portal.js` | **Yes** (about 27,000 lines) | `098b-joiner-page`, `release-088-alv436`, `alv585-...`, board row 097b-1 (review wizard block) | My block has its own prefix (`ln` or `adv`), one line in `switchPanel`, and one entry each in `AP_GROUPS`, `AP_PART`, `AP_DECIDE`. Nothing moved or re-indented |
| `payroll_slip.py`, report, `payroll_month.py` | Payroll | `alv-dtc-daily-rate` has an untracked audit doc only; board rows for punch-fix touch `held_day.py` | Slip: no edit (only a `hooks.py` entry). Report: one block in `execute`. `payroll_month.py` untouched |
| `requests.html`, `frame.html` | Templates | none found | Edit in place; no moves |
| Test fixtures | shared | many | My own records, unique names, **Company made by the test** (ALV-335) |
| `docs/slices/095-employee-loans/` | n/a | **Untracked or modified in the shared checkout** (11 files per git status), not on any branch | **Do not copy files between checkouts** (parallel-work rule). Ask the coordinator to commit these by path onto `slice/095-loans` or local `dev` before the build (OQ-E6) |

I will add a **work-board row after you approve**, naming the worktree, files and my own containers.

---

## 9. Where I will work and how I will test

* **Worktree:** `.claude/worktrees/095-loans`, branch `slice/095-loans`, created from `origin/dev` **after a fresh fetch** (today `0d420080`). The existing `095-loans-docs` worktree (`2e7169c3`, docs only, ALV-574 pause) is **not reused**. Nothing is created until you approve.
* **Never in the shared checkout:** no stash, reset, restore, clean, `add -A`, `commit -a`. I stage by path. I rebase on `origin/dev` often and say out loud what came in.
* **Testing:** the shared bench `hrlocal-bench` mounts the shared checkout, which is **19 commits behind** (proven), so a run there tests old code (memory `shared-bench-cannot-test-a-branch`). I will build **my own stack** with the pattern in that note: own network, `alv095-db`, `alv095-redis`, `alv095-bench`, bind-mounting my worktree's `alvoraa_portal`, `alvoraa_goals`, `hrms`, image tag as used by the other sessions (the running `alv585-bench` uses `dev-52f54cf`; I will check which tag matches `origin/dev` at build time, **not checked now**). One test module at a time; slow modules in the background; containers stopped when done. **Commands needing your word** (migrate on my own stack is local and mine; I still list them): `bench migrate`, `bench clear-cache` on **my** stack only. Never on `hrlocal-bench` or any other session's container.
* **Tests (all start green-on-empty-site):** `test_advance_access_095.py` (door matrix), `test_advance_rules_095.py` (RULE-A to I, one test per rule through **both** doors), `test_advance_emi_095.py` (the six vectors in spec 8.1, plus a browser-side copy fed the same cases), `test_advance_payroll_095.py` (slip and report agree, both directions, absence does not shrink an EMI, the disabled trap), `test_advance_migrate_095.py` (run twice, rows read back), inbox pins updated, DOM tests for the panel and the Approvals group, a nav-count flatness check, a "no figure in any log" check.
* **Break-test each:** commit first, then undo the guard and watch **that test** fail for its reason (AC-6, AC-69, AC-99, AC-111 named in the spec as break-on-purpose). Two-connection tests (AC-54, 77, 140) use separate DB connections, not two cursors.
* **Seed volume:** about 450 requests and 94 payroll people, not three rows (nfr rule). The 94-person timing for the report and the slip check is **measured on that seed**; I report the real numbers.
* **Linters:** `scripts/check_app_integrity.py` and the `ci.yml` static checks before each commit.

---

## 10. Open questions (each with my default)

| # | Question | My default | Blocks |
|---|---|---|---|
| OQ-E1 | **Summary report.** The report has no company filter and I cannot add one without editing the vendored `hrms` report. Allow it to **System Manager only** (Custom Role), or let HR Manager keep it and take a one-file vendored edit with your sign-off (like KI-4)? | **System Manager only.** 0 advances exist, so nobody loses a used report. HR reads requests through the Desk list, which **is** company-scoped | Piece 0d |
| OQ-E2 | **"Open loans at one time" above 1** cannot work with one Loan EMI component (item 0.7). Refuse a value above 1 at Company save? | Yes, with a plain sentence | Piece 1 |
| OQ-E3 | **Ledger.** Do DTC or Grace book payroll journals from Payroll Entry? If yes, who sets the account on Advance Recovery and Loan EMI? | Tenant step, accountant; both set to the company's Employee Advances account | Switch-on, not build |
| OQ-E4 | **A Loan Approver with no Company permission.** Fall back to their own employee's company (as HR does), or see nothing? | Own company (same rule as `permitted_companies`) `[ASSUMPTION]` | Piece 0a |
| OQ-E5 | **Slice 100 and 095 both add an inbox part.** Which lands first? | Slice 100 first; mine waits for piece 3 and rebases | Piece 3 |
| OQ-E6 | **The 095 documents are untracked in the shared checkout.** Who commits them, onto which branch? | The coordinator, by path, onto `slice/095-loans` | Start of build |
| OQ-E7 | **HR User and System Manager will see the EMI amount** in the report's "Other deductions" column (the report's roles are HR Manager, HR User, System Manager; QS-1 says HR User sees no request). Accept? It is an amount, not a reason | Accept, and say so in the notes | Piece 5 |
| OQ-E8 | **T-8 (new): do the DTC Management-profile users hold an Employee User Permission covering Employee Advance?** Read-only count by someone with site access. If yes, the Desk backup and D4 need a decision | Read first; then decide | Piece 3, Desk surface |
| OQ-E9 | **T-4 (spec, now a gate on piece 0b):** read every Custom DocPerm row on Employee Advance, Company, Additional Salary at each tenant | As spec | Piece 0b on any live site |
| OQ-E10 | **Duplicate send after a lost answer:** no guard (section 7)? | No guard | Piece 2 |
| OQ-E11 | The spec's statement that `get_advances` returns `purpose` is wrong (section 0.3). Fix 02 and 01c in a docs commit? | Yes, one line each | none |

**Carried from the spec, unchanged:** DTC's four values, QS-5, counsel C-1 to C-8, T-1 to T-7 (T-1 and T-2 block Grace only). **Nothing blocks piece 0 except OQ-E9 on a live tenant; on my own stack piece 0 can start the day you approve.**

---

## 11. Subtract pass (my own output)

Read again asking only "what can I delete and still meet the requirement". **Removed:** a planned `permitted_companies` reuse for the System Manager case (it would have leaked); a separate Custom Role helper (one block inside the rows function); a separate "payment wrapper module" (it sits beside `get_advances` in `advance_access.py`). **Kept and could go:** the three items in 5.4. **Not added:** any cache, queue, job, flag, index, DocType, patch.

**Estimated size, label inferred, not measured:** 2 new Python modules (`advance_access.py`, `advance_loans.py`), 1 new Desk script, edits to `hooks.py`, `hr_api.py`, `inbox_api.py`, `portal.js`, `requests.html`, the report, 6 or 7 new test modules and 5 existing test pins updated.

---

## 12. Summary (under 15 lines)

1. **What changes:** the ALV-600 read lock first (hook pair, permission rows, Summary report, `get_advances`, payment wrapper), then Employee Advance gains loan fields, a Loan Approver role, Company policy, rules in the document, an Approvals group, HR steps, and (DTC) a report feed and slip check. Apps: `alvoraa_portal` (most), `hrms` by hooks only (no source edit), no change to `alvoraa_goals`. Personas: all six.
2. **Approach:** rung 3, no new DocType, queue, cache or flag. Pieces 0 to 6, own worktree and own containers off `origin/dev` (`0d420080`). Main trade-off: the slip check can refuse a submit, on purpose; and the inbox part waits for slice 100.
3. **NFRs:** performance, reliability and maintainability degrade slightly (bounded, measured later); security, data integrity and privacy improve; scalability neutral.
4. **Corrections to the spec:** `get_advances` does not return the reason (proven); HR Manager has no stock row; the Approvals page is already on `origin/dev`; the report's Net needs its own fix.
5. **New consequences:** ledger for a loan, two recurring loans cannot overlap, `permitted_companies` gives System Manager every company, DTC approvers may be locked out by their own Employee permission, slice 100 clashes in `inbox_api.py`, the disabled trap.
6. **Open questions:** OQ-E1 to E11 above. Most important: E1 (Summary report scope), E3 (accounting), E5 (slice order), E8 and E9 (read DTC permission rows).
