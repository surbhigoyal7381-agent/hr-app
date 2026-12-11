# 174 · Old loans and advances brought in with a balance — impact analysis and strategy

**Mode:** engineer, impact analysis and strategy only. **No code written, no file edited except this one.** · **Date:** 11 Dec 2026 · **Risk tier: 1**
**Worktree / branch / SHA (proven):** `/Users/mac/hr-app/.claude/worktrees/174-loan-opening-balance`, `slice/174-loan-opening-balance`, HEAD `a80cd094b` (origin/dev `d479d2c91` plus two local doc commits). Fetch of origin/dev not run (the brief said no git writes); **not checked: whether others pushed since `d479d2c91`**. Do `git fetch origin dev` and read the incoming diff before the first edit.
**What I read (proven):** the whole of `02-functional-spec.md` (incl. "Decisions taken (11 Dec 2026)"), `07-devops-inputs.md` §1-3, the SEC/PRIV headings of `01c`, `advance_loans.py` (lines 40-1355), `advance_access.py` (55-190), `hooks.py` (170-205, 735-806, 1140), `hr_api.py` (3084-3132, 3203-3262), `portal.js` (15206-15260, 15370-15430), hrms in this worktree: `employee_advance.py`, `employee_advance.json`, `additional_salary.py`, `salary_slip.py` (292-322, 1610-1650), `expense_claim.py` (676-712), `full_and_final_statement.py` (107-121, 192-200, 258-275, 343-360), `patches/v1_0/advance_accept_existing_095.py`.
**Frappe source:** the worktree holds no `frappe`. I read the nearest copy on this Mac, `/Users/mac/Recruitment-ai-app/recruitment-AI-automation/frappe`, **version 16.22.0** (`__init__.py`). The local bench runs **16.33.1**. Every Frappe claim below is "proven in 16.22.0", **not checked on 16.33.1**. (Disclosure: I also ran one read-only `docker exec hrlocal-bench ... grep __version__` to learn the bench version. It changed nothing.)
**erpnext and india_compliance source: not available here, not checked.** Their hooks on Employee Advance / Additional Salary are therefore unread (see §5).

---

## 1 · The approach in six lines (cost-ladder rung: **customisation**)

1. **11 custom fields** on Employee Advance (spec §5.2 minus the dropped scan), added in the existing `FIELDS` dict, all in `SERVER_FIELDS`. No new DocType (batch id + state on each row, as the spec chose).
2. **One new module `advance_opening.py`** holds the 7 whitelisted methods (`template`, `check_file`, `send_batch`, `delete_draft`, `confirm_view`, `confirm_batch`, `owed_today`). Keeps `advance_loans.py` (1,355 lines) from growing a second job. `refused_download` is gone (user).
3. **One Desk Page** (three views by role: import, confirm, owed list), not a Script Report. Reason in §4 item 6: a Script Report would need the `report` right on Employee Advance, which slice 095 set to 0 for everybody.
4. **The marker is read in about 14 places of the 095 code** (table §3), mostly one line each. This is where the risk is, not in the new module.
5. **Confirm = one request, one transaction, one commit at the very end**, locks first, locking re-reads, plain deductions removed before the new ones are made.
6. **Rungs rejected:** *Data Import* (no per-row business rule, no second person, no batch total, any HR Manager can use it: SEC-2). *Frappe Workflow* (per document, cannot compare a typed total). *New DocType "Opening Loan Batch"* (two registrations, a second copy of the state; fallback only if the lock on ~412 rows proves slow, and then back to the user). *Setting `alvoraa_accepted = 1` on opening rows* (the 9 Dec patch `advance_accept_existing_095.py` did exactly this for old 095 rows, and it would make every 095 guard pass by itself) **rejected on purpose**: it would record "the employee accepted", which is the question counsel has not answered (Q5/C-1). Explicit checks cost about 6 lines more and say the truth.

**Main trade-off:** the marker sits *inside* the 095 request rows, so the 095 code must be taught about it in many places (maintainability goes down, data integrity goes up because the one-loan rule and the page need no second source of truth). A separate table would have kept 095 clean but would have needed its own reader for the one-loan rule, the card, the report and F&F, and could disagree with the deduction. I keep the spec's choice.

---

## 2 · Cross-module reach (proven by grep, count in brackets)

| Module | Touched? | What |
|---|---|---|
| `alvoraa_portal` | **Yes** | `advance_loans.py` (14 functions, table §3), `advance_access.py` (2 functions + 2 call sites), `hr_api.py` (**1 query**, spec missed it, §4 item 1), `public/js/ess/portal.js` (`advHistory` 15206 and the loan detail 15389-15415), `public/js/employee_advance_loans.js` (Desk form), new `advance_opening.py`, one new Page folder, one new test file. `hooks.py`: **no change expected** (the Payment Entry / Journal Entry / Employee Advance hooks already exist, hooks.py:193-201; the Page needs no hook). `salary_components_and_workings` report: **no change** (§5 item 3). |
| `hrms` | Read and call, no edit | Employee Advance (insert, submit), Additional Salary (cancel, delete, insert, submit), Salary Slip (reads our rows), Full and Final Statement (reads, unchanged), Expense Claim (§5 item 5). hrms `hooks.py` has **no** `doc_events` on either doctype (grep: only lines 193, 398 mention them). |
| `erpnext`, `india_compliance` | **Not checked** | Source not available. Risk: a `doc_events` hook on Additional Salary or Employee Advance that commits. Release gate: the isolated stack's real run (§10) shows it, and the forced-failure test (AC-32) fails if anything commits. |
| `frappe` | Reuse | Access Log (stock, audit and wrong-total limiter), `frappe.model.naming.getseries`, `frappe.delete_doc(flags=, delete_permanently=)`, `frappe.request.files`, `frappe.utils.xlsxutils.read_xlsx_file_from_attached_file`, `frappe.utils.csvutils.read_csv_content`. |
| `alvoraa_goals`, `alvox_compensation` | No | — |

### Every caller of every function I would change (file:line, `grep -rn` over `alvoraa_portal` and `hrms/hrms`, tests excluded)

| Function | Callers (count) |
|---|---|
| `_loan_row` (374) | `open_loans:403`, `page:957` (**2**) |
| `open_loans` (391) | `check_ask:445,459`, `page` via `_closed_reason:996,1009`, `set_documents:1086` (**5** call sites in advance_loans.py; no other file) |
| `counted_advances` (363) | `check_ask:451`, `_closed_reason:1001` (**2**) |
| `page` (924) | `hr_api.get_advance_page:3116` (**1**); JS `api("get_advance_page")` portal.js:15053 |
| `decide_advance` (619) | hook only: `hooks.py:195` (**1**). Comment mentions at 13, 661 |
| `validate_advance` (495) | hook only: `hooks.py:194` (**1**) |
| `guard_server_fields` (572) | `_facts_do_not_move:558`, `guard_after_submit:569` (**2**) |
| `refuse_delete` (583) | hook only: `hooks.py:197` (**1**) |
| `in_scope` (310) | `validate_advance:498`, `guard_server_fields:576`, `decide_advance:624`, `decline_request:675`, `_locked:717`, `_refuse_if_closed:1292` (**6**) |
| `_status_word` (908) | `page:963,970` (**2**) |
| `lapse_unanswered` (803) | scheduler `hooks.py:803` (**1**) |
| `_locked` (711) | `accept_request:752`, `mark_not_accepted_by_employee:765` (**2**) |
| `_hr_checked` (1039) | `set_documents:1065`, `create_deduction:1116` (**2**) |
| `decline_request` (659) | `hr_api.decline_advance_request:3095` (**1**) |
| `_refuse_if_closed` (1283) | `get_payment_entry_for_employee:1310`, `refuse_payment_before_accept:1328`, `create_return_through_additional_salary:1345` (**3**) |
| `component_problem` (215) | `make_components:235`, `create_deduction:1139` (**2**). **Not changed**; confirm calls it too (3rd caller) |
| `loan_amounts` (1217) / `loan_amount` (1244) / `check_slip_matches_report` (1248) | `salary_components_and_workings.py:84,98` (report), `check_slip_matches_report:1262`, hook `hooks.py:182`. **Not changed.** |
| `advance_query_conditions` (113) | `version_query_conditions:154`, `comment_query_conditions:176`, hook `hooks.py:742` (**3**) |
| `advance_has_permission` (129) | `version_has_permission:166`, `comment_has_permission:187`, hook `hooks.py:786` (**3**). Lines 166 and 187 read only `employee, company` from the row, so they need the new fields added to their `get_value`. |
| `get_requests_history` (hr_api.py:3203) | `portal.js:14842, 14929, 14990` (**3**); the JS never reads `.advances` (grep: 0 hits), but the server still sends it |
| `FIELDS` / `SERVER_FIELDS` | `after_migrate:247`, `advance_accept_existing_095.py:17`, `_born_clean:517`, `guard_server_fields:578` |

Tests that name these: `tests/test_advance_{rules,access,hr_payroll,na,qa}_095.py`, `test_alv625_626_deduction.py`, `test_alv625_627_js.py`. `test_advance_rules_095.py:233` asserts the exact sentence "…The company allows 1 at a time." (decides O-7).

---

## 3 · What changes in the 095 code, function by function (the bypass list, SEC-2 / AC-66 starting point)

| Function | Change | Why (read) |
|---|---|---|
| `FIELDS`, `SERVER_FIELDS` | +11 fields, all in `SERVER_FIELDS` | A plain insert from an employee or HR then trips `_born_clean`'s "fills in the decision" refusal (517-521) with no new code. |
| `in_scope` (310) | **also true when the marker is set** | Else a REST insert with the marker, no Kind and a company with no policy is "out of scope" and skips every guard. Spec missed this. |
| `validate_advance` / `_born_clean` | At the top: `if doc.flags.alvoraa_opening_import: return`. Marker present without the flag: refuse and log | `doc.flags` cannot be set from a client: `flags` is in `RESERVED_KEYWORDS` (base_document.py:1590-1595, **proven in 16.22**). The flag is set in code after the HR role check. |
| `decide_advance` (before_submit) | Opening row: **refuse unless `flags.alvoraa_opening_confirm`**; if allowed, return at once | Skips the interest recomputation (EMI stays as the file says, Q3), the "your own request" rule, `DECIDED_BY`, and the `N_APPROVED` notice (PRIV-3). Refusing otherwise closes "Loan Approver presses Submit on a Sent row in Desk" (SEC-3). |
| `guard_server_fields` / `_facts_do_not_move` | For a Live opening row also fix `alvoraa_emi`, `alvoraa_months`, kind, `advance_amount` (the last two are not in `SERVER_FIELDS` today: 559-565 lets a Loan Approver change them) | SEC-12. |
| `refuse_delete` (583) | Allow only when `flags.alvoraa_draft_delete`, marker set, state not Live | Importer deletes a draft through `frappe.delete_doc(DT, name, flags={...}, ignore_permissions=True, delete_permanently=True)`: parameters **proven in 16.22** (`delete_doc.py:24-35`). `delete_permanently=True` skips the Deleted Document copy, which **answers 01c Worry 3** (no debt balance left readable in Deleted Document). |
| `_loan_row` (374) | Opening branch: `months = paid + left`, deduction covers `left` months, `paid = open_paid + months over`, `owed = emi × (left − months over)`, closed when `to_date` is over. Both kinds | Today the paid count starts at 0 from the deduction's own dates, so "5 of 10 paid" would read "0 of 5". |
| `open_loans` (391) | Add: skip opening rows whose state is not Live | Today a draft is `docstatus 0`, Kind Loan, not declined: **it would be read as a waiting open loan** and block the employee's real request (AC-17). |
| `counted_advances` (363) | Skip opening rows (all states) | AC-41. |
| `page` (924) | Build a `_loan_row` for opening **advances** too; return `opening`, `started`, `brought_on`, `paid_months`, `owed`, `last_month`; never return batch, importer, confirmer, removed, signed; **never return Draft or Sent rows**. Note `limit=25` rows, newest first (945) | AC-37/38. |
| `_status_word` (908) | Opening and DEDUCTION set → "Repaying" for both kinds; closed → "Fully paid" | Today an advance would read "Deducted" (920), never closes, and `page` passes `loan=None` for advances (957). |
| `lapse_unanswered` (803) | **Add `alvoraa_opening: 0` to the filter (814)** | §5 item 2. Real fault, not cosmetic. |
| `_locked` (711), `_hr_checked` (1039) | One-line refusal for an opening row | Else the employee can "accept" or "not accept" a live opening row once its deduction link is cleared (`release_deduction`, 1201), and HR can press Create deduction on one. Today they are stopped only by accident (`DEDUCTION` set; `ACCEPTED` 0). |
| `decline_request` (659) | Refuse an opening row | Today a Loan Approver can **decline** a Sent opening row (docstatus 0, not declined) and the employee gets `N_DECLINED`. Spec missed this. |
| `_refuse_if_closed` (1283) | First line: opening row → refuse, log via `access.refuse` | Today it refuses payment only with "the employee has not accepted this yet", which is the wrong sentence and is not logged (SEC-7). One function covers Payment button, Payment Entry, Journal Entry and the stock Deduction button. |
| `advance_query_conditions` / `advance_has_permission` (advance_access.py) | Add state rule: non-opening rows as today; Live opening rows as today; Draft/Sent opening rows only to their `owner`, and Sent rows to a Loan Approver of the company; **never to the employee** | Today the employee's own rows and the whole company are readable in every state (113-142). Version and Comment follow through (they call the same function). |
| `hr_api.get_requests_history` (3237-3243) | Add a filter excluding Draft/Sent opening rows | It reads Employee Advance with `ignore_permissions=True` and returns it to the employee's browser. Spec missed this. |
| `create_deduction`, `loan_amounts`, `check_slip_matches_report`, `component_problem` | **No change** | §5. |

---

## 4 · Findings that contradict or extend the spec (none contradicts a user decision)

1. **A leak the spec did not list:** `hr_api.get_requests_history` (3237-3243) returns the caller's Employee Advance rows with `ignore_permissions=True`. A Draft or Sent opening row would reach the employee's browser (amount, purpose, status), against SEC-3 and PRIV-3. One filter fixes it. Proven by reading; the JS never uses the field (grep 0 hits) but the server still sends it.
2. **Three 095 doors that would act on a Draft, Sent or Live opening row:** `decline_request` (declines it and notifies the employee), `lapse_unanswered` (marks it "Not accepted" and sends two notices after a deduction is cancelled), `_locked` (employee answers it). Table §3.
3. **`in_scope` must include the marker** (§3).
4. **A refused attempt must not be rolled back.** A wrong total, a self-confirm and a failed confirm are logged. `frappe.throw` ends the request with a rollback, so the log row would vanish. Design: these methods **return** `{"ok": false, "reason": ...}` after writing the Access Log row, and the request commits normally. The 3-wrong-in-an-hour limit counts those same rows (one mechanism for audit and limit, no Redis counter that a flush resets). A failed confirm: `frappe.db.rollback()` first, then the log row, then return (the one explicit rollback; there is still no commit inside the money work).
5. **Locking reads, not snapshot reads (inferred, not run).** 095 already says a plain count after a lock "can see an old snapshot" (decide_advance docstring, 619-622). Every re-check at Confirm that matters (employee status/company, other loans, listed plain deductions, new plain deductions, slip covering the first month) must be a `for_update` read. `frappe.db.get_values(..., for_update=True)` exists (database.py:527-573, 16.22). The AC-34 test must commit a change from a second connection, not only change data in the same transaction.
6. **No Script Report (settles O-4 / AC-46).** `frappe.desk.query_report.run` requires `frappe.has_permission(report.ref_doctype, "report")` (query_report.py:221, proven in 16.22). Slice 095 wrote `report = 0` for every role on Employee Advance (`ROWS` comment, advance_access.py:55-60). A report on Employee Advance would be refused to everybody, and opening that right would also open Report View and its export for the doctype. **Decision: a Desk Page with a whitelisted `owed_today`.** There is then no export machinery to refuse. The spec already allows this fallback.
7. **Confirm needs one more re-check:** "a submitted slip now covers the first month" (O-5). The spec's "At Confirm" list (§6) omits it; a slip can be submitted between Send and Confirm.
8. **Check rule to add:** the employee must have a salary currency. `currency` is `reqd` and fetched from `employee.salary_currency` (employee_advance.json). An empty value fails the insert inside the draft step with a raw message. Cheap to refuse at Check with the person's row and a plain reason.
9. **O-3 (who cancels a wrong Live row) has no answer in the spec** and no role holds `cancel` on Employee Advance after 095 (`ROWS`; stock grants cancel only to Expense Approver, which 095 removed). My default is in §9. The spec text "cancel it and its deduction, then a one-row batch" reads as if HR can do the first half. They cannot.
10. **Confirm timing is the biggest unknown (not measured).** Per row: submit of Additional Salary (about 15 queries, overlap check, Version row), submit of Employee Advance (track_changes is on, Version row), Series lock. My guess is 60-150 ms a row, so **500 rows may take 30-75 s and trip the 30 s gate (AC-36)**. That is a guess, not a measurement. If it trips, the `long`-queue job with a failure callback is the fallback, one transaction in the worker, passing only the batch id (OPS-21). A killed worker (gunicorn 120 s) drops the connection and MariaDB rolls the open transaction back: all-or-nothing survives a timeout (inferred, test it with a sleep).

---

## 5 · The five `[UNVERIFIED]` items of spec §5.4 (plus the extra ones I met)

| # | Item | Result | Label |
|---|---|---|---|
| 1 | `_status_word` (advance_loans.py:908) | Opening row, docstatus 1, `DEDUCTION` set: a Loan reads "Repaying", an **Advance reads "Deducted"** (920), and `closed` is applied only when a `loan` row is passed, which `page` does for Loans only (957). Needs: pass a loan row for opening advances and return "Repaying" for both kinds; "Fully paid" when closed. Draft/Sent rows never reach it if `page` filters them. | **Proven** (read) |
| 2 | `lapse_unanswered` (803) and `_needs_acceptance` (826) | `lapse_unanswered` filters `docstatus 1, DECLINED 0, NA 0, ACCEPTED 0, DECIDED_ON < cutoff`. An opening row has empty `DECIDED_ON`; a Frappe `<` filter on a date/datetime wraps the column in `ifnull(col, fallback)` (db_query.py:1021, 16.22), so an **empty value matches** (matches our memory note on the 03:00 job). Today `_lapse_one` then skips it only because `DEDUCTION` is set (790). **After `release_deduction` clears that link, the next nightly run would mark the row Not accepted and send both notices.** Fix: `alvoraa_opening: 0` in the filter. `_needs_acceptance` refuses an opening row by accident (`ACCEPTED` is 0): safe, wrong sentence, so the explicit refusal in `_hr_checked`. | **Proven** (code); the datetime fallback is **inferred** from source and the memory note, **not run** |
| 3 | `loan_amounts` / `check_slip_matches_report` count a recurring **Advance Recovery** row | Yes. `loan_amounts` (1217-1241) filters on `salary_component in COMPONENTS` (both), `docstatus 1`, `type Deduction`, `disabled 0`, and its recurring branch (`is_recurring == 1`, `from_date <= end`, `to_date >= end`) is **not component-specific**. hrms `get_additional_salaries` (additional_salary.py:300-330) uses the same conditions, and the slip adds `additional_salary.amount` as is (salary_slip.py:1610-1650), not prorated by days. So slip and report agree by construction. The `get_amount` day-proration (additional_salary.py:~255) is **not** on the slip path. | **Proven** (read) |
| 4 | `create_deduction`: effect of `ref_doctype / ref_docname` | `Additional Salary.on_submit` and `on_cancel` call `update_return_amount_in_employee_advance` (additional_salary.py:47-53, 258-267): with the link set it **adds the amount to the advance's `return_amount`** and recomputes `status`, which F&F reads as money returned (full_and_final_statement.py:356). Confirm must therefore write the Additional Salary **with no ref link**, as the spec says. Salary Slip submit touches only Gratuity and Leave Encashment refs (salary_slip.py:298-318). | **Proven** (read) |
| 5 | Status "Unpaid" and stock reports | hrms `set_status` gives docstatus 1, `paid_amount` 0 the status "Unpaid" (employee_advance.py:140-165). Readers: the stock Employee Advance Summary report lists `docstatus < 2` rows with `status` (employee_advance_summary.py:113-133) but is closed for every role by 095 (`report = 0`; AC-68 asserts it, **not run**). Expense Claim's advance picker takes `paid_amount > 0` rows (expense_claim.py:688-695), so opening rows are skipped unless an `advance_id` is passed by name (the row is the caller's own only, and the claim's own allocation check against `paid − claimed = 0` should refuse; **inferred, not run**). F&F receivable = `paid − (claimed + return)` = 0 (full_and_final_statement.py:356). Dashboard chart "employee_advance_status" and hr_dashboard "expense_claims" JSON files read the doctype: **not checked** whether they apply the permission hook. | Summary report, picker, F&F: **proven by read**. Reports/dashboards closed or permission-aware: **inferred / not checked** |

Extras met while reading:

- **`frappe.model.naming.getseries(key, digits)`** exists with that signature and returns the zero-padded number (naming.py:408-421, 16.22). The Series row is locked `for_update`, written inside the transaction. Allocate the batch id only after every row passed. **Proven in 16.22, not checked on 16.33.1.**
- **Additional Salary overlap check** is per employee, per component, `docstatus 1`, undisabled recurring rows (additional_salary.py:105-127). A cancelled (2) or draft plain row does not trip it, so "remove first, then create" works. The `Advance Recovery` component takes a recurring row the same way (same code, no component test). **Proven by read, not run.**
- **Additional Salary** `validate_dates` refuses `from_date` before joining and `to_date` after relieving (additional_salary.py:~130-150): matches the spec's Check rule 3.
- **Script Report export:** see §4 item 6.

---

## 6 · Persona and HRMS-domain impact

| Persona | Change |
|---|---|
| **HR Manager (payroll)** | New import page; also reads the owed list with names. Cannot confirm own batch, cannot import own loan. Cannot edit a live row. |
| **Loan Approver (second person)** | Reads Sent batches of their companies; confirms by typing the total. Gets nothing else new, but the D-C side effect stands: the role also approves ordinary requests (user accepted). |
| **Employee** | Same card as 095, more fields. Reads own **Live** rows only. A second loan is refused with what is still owed (text unchanged, O-7). |
| **CXO (System Manager only)** | Totals only, `min_group_size()` (alvoraa_leader_view_settings.py:53), no names. Cannot import (needs HR Manager too, D-B): `_is_hr_for` already returns `[]` without the HR Manager role (advance_access.py:109-112), so D-B needs **no new code**. |
| **Line manager, HR User, Accounts, peers** | Nothing new. Stock Additional Salary read by HR User and System Manager already exposes the new Loan EMI rows (ALV-647): unchanged in kind, about 412 more rows. |

| HRMS domain | Impact |
|---|---|
| **Payroll** | ~412 recurring Additional Salary rows (Loan EMI, Advance Recovery). Slip check and workings report agree (§5 item 3). ~18 plain rows cancelled or deleted. First slip after go-live is the proof (AC-62/63). |
| **Full and Final** | **No change**: opening rows show 0 receivable. A leaver's balance stays on the owed list; HR types it (user decision, AC-67). |
| **Leavers** | Left people refused at Check; a leaver between Send and Confirm fails the whole confirm and names them. After go-live: unchanged. |
| Leaves, attendance, appraisals, goals, compensation | Not touched. |

---

## 7 · Non-functional verdicts (numbers where I have them; none measured yet)

| Dimension | Verdict | Basis |
|---|---|---|
| **Performance** | **Neutral** for the employee card (no new call; one extra filter in `open_loans`, a few fields in `page`). Check: set-based lookups, ~15 queries total plus one insert a row (design, not measured). **Confirm: the risk** (§4 item 10). Owed list: one query, page of 15, no cache. | Must time 500 and 1,500 rows (AC-36). |
| **Security** | **Degrades, then mitigated.** A new bulk money-write path, and ~10 existing guards get an exception for the marker. Net: two real holes closed on the way (employee can read own Draft/Sent through the list filter and `get_requests_history`; Loan Approver can change a live loan's amount and months, advance_loans.py:559-565). Proven only by the AC-2/18/35/53/54 tests. | |
| **Reliability** | **Neutral.** One transaction, locks first, rollback test shown failing first. Two new silent paths removed (lapse job, decline). | OPS-15, AC-32 |
| **Scalability** | **Neutral.** 495 rows now; designed to 1,000 (refused above). Confirm holds ~412 employee row locks for seconds: a loan request from one of them waits (095's `send_request` locks the Employee row first, advance_loans.py:891). Lock in sorted order everywhere. | Not measured |
| **Maintainability** | **Degrades.** 11 fields and ~14 special cases in one 1,355-line file. Mitigation: new code in its own module; one named helper `is_opening(doc_or_row)`; the test file names every special case. | |
| **Data integrity** | **Improves.** The one-loan rule and the page see old loans; no double deduction (removal list, re-check, overlap rule); balance is never stored (cannot disagree with EMI × months left). New risk: a wrong figure typed once, bounded by the second person typing the total (D-A). | |
| **Compliance / privacy** | **Degrades in exposure, mitigated.** New debt data for ~412 people; one new list with names for two roles. Closed by SEC-3/10, PRIV-2/3, Deleted Document skipped. **Open (counsel): C-1 (recover on old books), C-2 moot (scan dropped), C-3, PRIV-4 retention.** Nothing here discharges C-1; it blocks DTC switch-on, not the build. | |

---

## 8 · How SEC, PRIV and OPS are met (the mechanism and the line behind it)

| ID | How | Status |
|---|---|---|
| SEC-1 role, own row | `_is_hr_for(company)` per row (company read from the Employee); `access.is_own_record`; System Manager alone has no HR companies | Adopted |
| SEC-2 marker | `SERVER_FIELDS`, `in_scope` change, in-process flag set after the role check, `flags` reserved key | Adopted |
| SEC-3 draft inert | row filter + `has_permission` state rule, `decide_advance` refusal, `open_loans`/`counted_advances`/`page`/`get_requests_history`/`decline_request` filters | Adopted |
| SEC-4 second person | `_approver_companies ⊇ batch companies`, not importer (`owner`), not in batch; typed total compared on the server; the screen payload has no total key (assert keys); returns a value, not a throw (§4 item 4) | Adopted (D-A, D-C) |
| SEC-5 re-check, one transaction | locks (sorted), locking re-reads, one commit by the request | Adopted |
| SEC-6 no double deduction | plain rows listed at Check, removed first at Confirm, new unlisted plain row refuses the whole confirm, row already on a slip refused at Check | Adopted |
| SEC-7 no money against it | `_refuse_if_closed` first line (covers Payment button, Payment Entry, Journal Entry, stock Deduction button) | Adopted |
| SEC-8 file checks | size, row count, content sniff (xlsx = zip with `[Content_Types].xml`; csv decodes and has no NUL), **plus the uncompressed size of the zip is capped before openpyxl opens it** (zip-bomb guard, not in the spec), formula prefix refused, never saved as a File (`frappe.request.files`, response only) | Adopted, **download half not adopted** |
| SEC-9 scan | — | **Not adopted: user decision 11 Dec** |
| SEC-10 owed list | one server reader, role picks names or totals, Page not Report, 15 a page, name sort only | Adopted |
| SEC-11 audit | Access Log row per template download, upload, delete, wrong total, confirm (user, batch id, counts, batch **sum**, outcome; no per-person data); Version rows from `track_changes`; read back once in the first test | Adopted |
| SEC-12 live row fixed | `guard_server_fields` extension; `refuse_delete` unchanged for Live | Adopted |
| PRIV-1 | template has headers only; nothing kept | Adopted |
| PRIV-2 | `min_group_size()` merge, test for hidden-cell subtraction | Adopted |
| PRIV-3 | no notice (decide_advance skipped), `page` omits batch/importer/confirmer/signed | Adopted |
| PRIV-4 | go-live checklist, no code | Needs the user's yes that a checklist is enough |
| PRIV-5 | source line on the card; signed Yes/No recorded, never blocks; **scan part** | Yes/No adopted, **scan not adopted (user)** |
| OPS-1,2,3,4,5,6,9,10,11,12 | no job/app; drafts with batch id; rehearsal; batch total; no new call on card; paged list; limits; one transaction; 1,000 cap; backup and proved restore | Adopted |
| OPS-7 scan | — | **Not adopted — user decision 11 Dec** |
| OPS-8, OPS-19 | template only; refused-rows part | Template adopted; **refused-download part not adopted — user decision 11 Dec** |
| OPS-13,14,15,16 | file limits; request not job + timing trigger; no commit + forced failure; lock | Adopted |
| OPS-17 | wrong-total limit only (3 an hour) | **Upload limit not adopted — user decision 11 Dec** |
| OPS-18,20,21,22,23,24,25 | server-side routes; logging; no job args; backup sequence; rehearsal; monitoring; release shape | Adopted |

---

## 9 · The engineer's answers to spec §18

| # | Answer | Label |
|---|---|---|
| **O-2** (old loan **and** old advance on one person) | **Confirm the default: one opening row per person, across both kinds.** Changing to one per (person, kind) later is a one-line key change and is safe technically, because the overlap rule is per component (§5 extras). Needs DTC's count (Q6) before go-live, not before the build. | Confirmed |
| **O-3** (who cancels a wrong Live row) | **Flag: nobody in the app.** Default: Administrator only, through a support ticket, with a three-line runbook in the go-live notes: cancel the Additional Salary first (its `on_cancel` already clears the request's link, `release_deduction` 1201), then cancel the Employee Advance, then a one-row batch needs a second person again. I would **not** give Loan Approver `cancel`: it would let one role undo what two people did. The user's "accepted recommended answers" does not cover this because the spec states no recommendation for O-3. | **Flag, needs her yes** |
| **O-5** (first month) | **Confirm**: this month or later; refuse where a submitted slip covers it; **re-check at Confirm** (§4 item 7). | Confirmed, one addition |
| **O-6** (grey "Left" chip) | **Confirm.** One more read: `Employee.status` for the 15 rows on the page. | Confirmed |
| **O-7** (refusal wording) | **Keep the code's clause "The company allows 1 at a time."** The sentence is shared by `check_ask:447` and `_closed_reason:998`, and `test_advance_rules_095.py:233` asserts it, so the prototype's shorter text would change 095 and break AC-55. The prototype text is the only change from the approved screen; this needs her explicit yes on that clause. | **Flag, needs her yes** |

**Where hrms hooks would fight an HR-only import, and commits (OPS-15):**

- **Employee Advance** `validate` runs `validate_active_employee`, advance account checks, `set_status`, `set_pending_amount`; `before_submit` refuses a company with no default advance account (employee_advance.py:55-91). `on_update` publishes a realtime refetch to the employee's user (`publish_update`): a silent refresh signal with no data, not a notice (inferred; the spec's PRIV-3 means no bell or email, which is still true). `purpose` is `reqd`: the import writes one fixed sentence ("Brought in from earlier records"). `posting_date` = Started on.
- **Additional Salary** `validate`: active employee, dates vs joining and relieving, salary structure assignment, overlap, tax-component and accrual warnings (additional_salary.py:~59-175). No hook fights an HR-only path; each refusal is turned into a Check rule so it fails early with the person's row.
- **No `frappe.db.commit()` in `employee_advance.py`, `additional_salary.py` or `hr/utils.py` (grep: 0 hits, proven in this worktree).** Frappe's `submit`, `cancel` and `delete_doc` carry none either (document.py, delete_doc.py: only `db_set(commit=False)` and a comment, 16.22). The only commits near this feature are 095's own `lapse_unanswered` (daily job, not on this path). **Not checked: erpnext, india_compliance.** The forced-failure test is the proof for those.
- `_notice()` uses `enqueue_after_commit`; confirm does not call it (PRIV-3).

---

## 10 · Technical architecture

```mermaid
flowchart TB
  classDef new fill:#d6f5d6,stroke:#2d7a2d,color:#000
  classDef changed fill:#fff3c4,stroke:#b58900,color:#000
  classDef stock fill:#eeeeee,stroke:#777,color:#000
  classDef guard fill:#ffd6d6,stroke:#b00020,color:#000

  subgraph UI["Browser"]
    P1["Desk Page: import / confirm / owed\n(3 views by role)"]:::new
    P2["Portal loan card\nportal.js advHistory + detail"]:::changed
    P3["Desk form\nemployee_advance_loans.js"]:::changed
  end

  subgraph NEW["advance_opening.py  (new, 7 whitelisted methods)"]
    M1["template"]:::new
    M2["check_file\nG1 HR Manager of every company, not own row\nG2 2 MB, 1000 rows, content sniff, zip size\nG3 per-row rules, bulk lookups, whole file or nothing"]:::new
    M3["send_batch / delete_draft\nG4 importer only, state check under lock\ndelete_permanently, no Deleted Document"]:::new
    M4["confirm_view\nG5 facts only, no total key"]:::new
    M5["confirm_batch\nG6 Loan Approver of EVERY company, not importer, not in batch\nG7 typed total, 3 wrong per hour\nG8 lock sorted, locking re-reads\nG9 remove plain rows, then make rows, then submit\nG10 one commit at the end"]:::new
    M6["owed_today\nG11 role picks names or totals, 15 a page\nmin_group_size merge"]:::new
  end

  subgraph AL["advance_loans.py (changed, ~14 spots)"]
    A1["in_scope + validate_advance + decide_advance\nflag set only by new module"]:::changed
    A2["guard_server_fields + refuse_delete\n11 new fields, live row fixed"]:::changed
    A3["_loan_row, open_loans, counted_advances\npage, _status_word"]:::changed
    A4["lapse_unanswered, _locked, _hr_checked\ndecline_request, _refuse_if_closed"]:::changed
  end
  subgraph AA["advance_access.py + hr_api.py (changed)"]
    B1["advance_query_conditions / advance_has_permission\nstate rule: Draft/Sent never to employee"]:::changed
    B2["get_requests_history filter"]:::changed
  end

  subgraph HRMS["hrms / frappe (stock, not edited)"]
    H1["Employee Advance\n+11 custom fields, Version rows"]:::stock
    H2["Additional Salary\nLoan EMI / Advance Recovery, no ref link"]:::stock
    H3["Salary Slip + Workings report\nloan_amounts unchanged"]:::stock
    H4["Full and Final\nunchanged, shows 0"]:::stock
    H5["Access Log (audit + wrong-total limiter)"]:::stock
  end

  P1 --> M1 & M2 & M3 & M4 & M5 & M6
  P2 -->|"get_advance_page (no new call)"| A3
  P3 --> A2
  M2 -->|"insert, flag alvoraa_opening_import"| A1 --> H1
  M5 -->|"cancel / delete plain, insert+submit, flag alvoraa_opening_confirm"| H2
  M5 -->|"submit"| A1
  M3 --> A2
  M2 & M3 & M5 -.->|"one row per event, no per-person data"| H5
  H2 --> H3
  H1 -. "paid_amount stays 0" .-> H4
  B1 --- H1
  B2 --- H1
  A4 -. "refuse payment / decline / answer / lapse" .-> H1
```

Where each guard sits: **G1-G4, G6-G9 on the server inside the whitelisted method** (the Page's role list is only the menu door). **A1/A2/B1** are the document-level guards, so a REST insert, stock Data Import or a Desk Submit meets them too. **G10:** the request's own commit; `confirm_batch` calls no `frappe.db.commit()`.

---

## 11 · Subtract pass

- **Removed from the spec's plan:** `refused_download` method and its escaping, scan upload and the File-scope hook edit (user); the 10-uploads limit (user); a second `Script Report` (Page instead); Redis counter for wrong totals (Access Log rows do both jobs); a separate `hr_api` wrapper per method (the Page calls the new module directly; `hr_api.py` gets only the one filter).
- **Candidates I leave to the user, not removed:** `alvoraa_open_sent_on` (display only, "sent 3:40 pm"; could be read from the Access Log row instead; saves one field) and `alvoraa_open_confirmed_on` (the Version row already carries the time). I kept both because the audit read ("rebuilt a year later", AC-57) is simpler with the fields on the row.
- **Not removed, because each closes a money path:** typed total with hidden figure, lock, removal list, state per row.
- **Not built:** cache, background job, new DocType, new nginx rule, notification, scan, download. **Removed from my own draft:** a generic "is this row ours" abstraction; only `is_opening(row)` one-liner stays because 14 places read it.

---

## 12 · Parallel-work check

- **Files I will change:** `advance_loans.py`, `advance_access.py`, `hr_api.py` (one query), `portal.js` (hot, two blocks: `advHistory` and the loan detail), `employee_advance_loans.js`, plus new `advance_opening.py`, the Page folder, `tests/test_advance_opening_174.py`, translations. **`hooks.py`, `patches.txt`, DocType JSON: not touched.** (Custom fields come from `FIELDS`, not a DocType edit.)
- **Who else:** **not checked.** `.claude/work-in-progress.md` not read (no git/board access asked of me). ALV-644 (advance month) was the last change in `advance_loans.py` (`13579e17b`, `d479d2c91`). Before the first edit: fetch, read the incoming diff for those five files, and read the work board.
- **Plan:** rebase on origin/dev before each commit; `portal.js` edits kept to two small blocks; sequence the `advance_loans.py` edits as one commit per table row of §3 so a bad merge shows which one was lost; the pin test names each special case.

---

## 13 · How I will test locally (nothing built now)

`hrlocal-bench` mounts the stale main checkout (memory: *shared-bench-cannot-test-a-branch*), so a run there proves nothing about this branch. **Isolated stack `a174`**, the pattern from that note: network `a174net`, `a174-db` (mariadb:10.8, **a root password I generate myself**), `a174-redis`, `a174-bench` from the current `alvoraa-app` image tag (the tag the newest slice stack uses: **read from `docker ps` at build time, not checked now**), with `<worktree>/alvoraa_portal`, `alvoraa_goals` and `hrms` bind-mounted; `bench new-site test_site … --install-app erpnext --install-app hrms --install-app alvoraa_portal`; `set-config allow_tests true`. About 12 minutes. One test run at a time on it. Not touching `hrlocal-*`, `alv637-*`, `alv642-*`, `e2e603-*`, `vid100-*`.

Test site needs (01c §8, spec §10): two companies, HR Manager of A only, Loan Approvers of A and of B, one with both roles, HR User, line manager, System Manager only, Accounts Manager, plain Loan EMI rows in three states, a leaver, a running 095 loan. Use `tests/fixtures_095.py` (`build`, `person`, `login`, `advance`, `clear_advances`).

**Break-tests I will commit first, then break and watch fail** (CLAUDE.md §0.5): AC-32 (rollback), AC-33 (lock), AC-34 (second-connection change), AC-17/18 (draft inert), AC-53 (marker forged over REST with no Kind), the `lapse_unanswered` filter (empty `DECIDED_ON`), `get_requests_history`, and AC-24/25 (no total key; returns a value so the attempt row survives). Timing run: 500 and 1,500 synthetic rows for Check, Confirm and Delete draft (delete is not in AC-36; I add it).

---

## 14 · What I need from the user before I write code

1. **O-3:** "No in-app cancel; Administrator by ticket, runbook in the go-live notes", yes or no?
2. **O-7:** keep "The company allows 1 at a time." (changes the approved prototype text), yes or no?
3. **PRIV-4** as a go-live checklist item only, yes or no? (spec §21.6)
4. **01c Worry 2** (branch-scoped HR at DTC): not adopted, goes to the rehearsal count. Confirm.
5. **Confirm timing:** if 500 rows take more than 30 s, I stop and bring it back (a `long` job) as the spec says.
6. One Page with three views, or three Pages? I recommend one (less code); the prototype draws three screens, so menu parity needs her eye.

Nothing above contradicts D-A, D-B, D-C or the three dropped extras.

## Strategy approved (11 Dec 2026, the user: "approve, go with your recommendations")
Approves implementation and tests on an isolated local stack only — no push, no deploy.
- O-3: a wrong live opening row is undone by the Administrator on a ticket, following a runbook rehearsed on a copy.
- O-7: keep the code's sentence "The company allows 1 at a time." (test_advance_rules_095.py asserts it).
- PRIV-4: a switch-on checklist item (staff notice + counsel answers), not code.
- 01c Worry 2 (branch-scoped HR Manager): count such users in the rehearsal on a DTC copy, then decide; nothing built now.
- DevOps adopted: re-read the five Frappe APIs in 16.35.0 (the Dockerfile pin) before relying on them; Confirm target 60 s at 500 rows, over 120 s goes back to the user for a `long` job; stack image tag from the pin/Dockerfile; drop the two optional timestamp fields if not needed; backup + proved restore before DTC's live confirm; rehearsal on a copy; read back exactly the new field count after migrate.
- Fix in scope: get_requests_history and the advance row filter must never show Draft/Sent opening rows to the employee.
