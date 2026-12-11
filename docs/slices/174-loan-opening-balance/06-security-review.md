# 174 · Security and privacy review: old loans and advances

**Mode:** review · **Date:** 11 Dec 2026 · **Risk tier: 1** · **Author:** hrms-security-privacy-engineer.
**What I read:** worktree `174-loan-opening-balance`, branch `slice/174-loan-opening-balance`, HEAD `2d26e3f1e`, diff `git diff origin/dev...HEAD` (origin/dev `9bca6f694` after fetch). Code: `advance_opening.py` (all 877 lines), the diffs of `advance_access.py`, `advance_loans.py`, `hr_api.py`, the new Desk page JS (rendering lines), the 174 test names and the AC-25 / AC-53 / AC-57 tests, `test_advance_qa_095.py` lines 670-760. Installed Frappe **16.35.0** source, read-only, in container `a174-bench`: `frappe/database/query.py` (NULL handling of `not in`), `access_log.json` permissions, `query_report.get_report_doc`, `report.is_permitted`, and hrms `employee_advance_summary.py`.
**I ran no tests.** Test results below are the engineer's (`03`) and the test engineer's (`04`); I label them "per 04".

**I wrote the requirements I am now checking (lesson 6).** Three choices in them were mine: the confirmer is a Loan Approver (D-C), a System Manager alone cannot import (D-B), and the batch total is hidden (D-A). The user approved all three on 11 Dec 2026. **Someone else should check those three parts of this review.**

## Status after fix round 3 (11 Dec 2026, added by the lead session from `05-review.md`)

The verdict below was written before fix rounds 2 and 3. Where things stand now:

| Item | Then | Now | Evidence |
|---|---|---|---|
| F1 / SEC-4 (total can be worked out) | Major, partial | **Met** | Round 2: the confirm dialog shows ID, name and kind only (the user's decision). Round 3: a Loan Approver cannot read a Draft or Sent row by any door (the user's decision). 05 final re-review, SEC-4 rows |
| SEC-11 (Version row on confirm) | Partial | **Met** | `test_sec11_...`, 05 re-review SEC-11 row |
| R-5 (F1 left unnamed) | Open | **Closed** — F1 is fixed, not accepted | as above |
| R-1 (System Manager reads per-person EMIs) | Open | **Accepted by the user, 11 Dec 2026** | §7; spec trade-offs |
| R-2 (row errors that cancel out pass the typed total) | Open | **Accepted by the user, 11 Dec 2026** | §7; spec trade-offs |

So this review now reads **SHIP** (R-1 and R-2 accepted by the user in writing, 11 Dec 2026). This status line was not written by the security engineer; the evidence is the reviewer's re-reviews in `05`.

## Verdict (first pass, before fix rounds 2 and 3): **SHIP WITH FIXES**

One Major finding (F1, P1): **the "hidden total" check (D-A) can be worked out from the confirm screen.** The rows dialog shows each row's monthly amount and months left, so the total is a sum anyone can do. For a one-row correction batch it is one multiplication. Fix it, or accept it in writing. Nothing else blocks.

---

## 1 · Requirements: met, partial, not met

| Req | State | Mechanism (file:line) | Proof |
|---|---|---|---|
| SEC-1 | **Met** | `advance_opening.py:124-130` `_hr_scope` needs HR Manager (via `aa._hr_companies`, which tests the role first, `advance_access.py:103-107`); out-of-scope employee refused with one sentence for "missing" and "other company" (`:379-380`); own row refused (`:381-382`) | per 04: `test_ac_2` (HR User, Loan Approver, line manager, employee, System Manager-only, Guest refused on every method), `test_ac_9`, Q `test_sec1_*` (POST only) |
| SEC-2 | **Met** | Marker and all 11 data fields are in `SERVER_FIELDS` (`advance_loans.py` diff, `OPENING_FIELDS`); `validate_advance` sends any opening row (new, or before-save) to `_guard_opening`, which refuses unless an in-process flag is set. Flags cannot travel in a request. REST insert, Desk save, `frappe.client.set_value`, Data Import insert or update all run `validate` | per 04: `test_ac_53` (employee, HR Manager, Loan Approver; marker with and without Kind, no policy) and all `*_095` modules green. **Data Import and REST over real HTTP: not run** (inferred: same `validate` hook). Gap F2 below is a P4 |
| SEC-3 | **Met** | Row rule: Draft read only by its maker, Sent by the maker and a Loan Approver of the company who is not the borrower (`advance_access.py` `advance_query_conditions`, `_waiting_batch_allows`); Desk submit refused (`decide_advance`); edits refused (`_guard_opening`); delete only via `delete_draft` flag (`refuse_delete`); `open_loans` and `counted_advances` skip non-live rows | per 04: `test_ac_17`, `test_ac_18`, Q `test_sec3_*` over five doors, break test failed when the row rule was switched off |
| SEC-4 | **Partial** | Different person (`:687-688`), not in batch (`:689-690`), Loan Approver of every company (`:682`), locked re-sum (`:698-701`), wrong total gives no figure (`:703-705`), 3 a hour lock (`:691-694`). **But see F1:** `confirm_view` rows carry `emi` and `left` (`:657-659`) | per 04: `test_ac_21`-`26`, Q `test_sec4_*`. `test_ac_25` asserts no `owed` key and no "14000" string, but its own rows carry 3000×4 and 1000×2: the test cannot catch the derivation |
| SEC-5 | **Met** | Locking re-read of every row and employee (`_assess(..., lock=True)`), no commit in `advance_opening.py` (grep: 0), rollback on any failure (`:706-721`) | per 04: `test_ac_32`, `test_ac_33`, Q `test_ops15_*` (fails when rollback is made a no-op) |
| SEC-6 | **Met** | Listed plain deductions must equal those found at confirm (`:747-754`); slip-used plain row refuses the row (`:401-406`); removed names stored (`:785`) | per 04: `test_ac_10`, `test_ac_11`, `test_ac_30`, `test_ac_34` |
| SEC-7 | **Met** | `_refuse_if_closed` refuses an opening row before any payment path (`advance_loans.py` diff, `access.refuse(... "SEC-7" ...)`) | per 04: `test_ac_35` |
| SEC-8 | **Met (as adopted)** | Parsed in the request, no File (`:214-258`), 2 MB, 1,000 rows, exact nine headers, no extra columns, zip size cap, formula start refused on text cells, numbers whole and bounded (`_whole`, `:143-155`, fix D1), names from Alvora only. Refused-rows download **not adopted** (user, 11 Dec). Minor F3 | per 04: `test_ac_3`, `test_ac_4`, `test_ac_16`, Q D1 tests (`1e400000` refused under 2 s) |
| SEC-9 | **Not adopted** | Scan upload dropped (user, 11 Dec 2026). No File is attached anywhere by this slice (proven: no File insert in the diff) | n/a |
| SEC-10 | **Met** | One reader `owed_today` (`:816-843`): names only for HR Manager or Loan Approver, rows filtered to their companies on the server; System Manager with neither gets `_totals_view`; anyone else `access.refuse` (`:824-826`). It is a Page, not a Report, so there is no export or print door. Draft/Sent never listed (`docstatus == 1`, `:804`) | per 04: `test_ac_45_48`, Q `test_sec10_*` (Page roles exactly three, no Report), browser: HR User and line manager got "Not permitted" |
| SEC-11 | **Partial** | Row holds owner, creation, batch, sent on, confirmed by and on, first month, removed list (`:779-786`); Access Log row per step, wrong total, refusal and failure, with counts, the batch sum and a fixed reason word (`:63-68`, `:665-670`). **Version row on confirm: no test asserts it** (grep for `Version` in both 174 test files: 0 hits). Memory note: Version rows are not made in tests unless asked | per 04: `test_ac_57_58`, `test_the_audit_rows_hold_fixed_words…` |
| SEC-12 | **Met** | Live row: `_guard_opening` on `validate`; `guard_server_fields` on `before_update_after_submit` now runs for opening rows; delete refused (`refuse_delete`) | per 04: `test_ac_54_56` |
| PRIV-1 | **Met** | Template is the nine headers only (`:434-441`); no new DocType, cache or copy | per 04: `test_ac_1`, `test_ac_16` |
| PRIV-2 | **Met** | `_totals_view` (`:846-876`): cells merged until each has `min_group_size()` people; grand total = sum of shown cells; nothing shown when one cell stays under the minimum | per 04: `test_ac_47` |
| PRIV-3 | **Met** (with the gap I accepted in 01c) | `page()` filters Draft/Sent and adds only `opening`, `started`, `brought_on`, `paid_before` (`advance_loans.py` diff). Known gap: the employee's own REST read shows batch, confirmer, signed flag and `owner` (importer) of their own row | per 04: `test_ac_31`, `test_ac_37_38`, DOM test (no signed, batch or importer word) |
| PRIV-4 | **Not met yet, by design** | Switch-on checklist (staff notice, counsel C-1 to C-3, scan retention now moot). **Blocks DTC switch-on, not this merge** | none possible in code |
| PRIV-5 | **Met** | Signed "No" blocks nothing; the card says where the figure came from | per 04: Q `test_ac_51`, DOM test |

## 2 · The specific checks asked for

- **Draft/Sent leak fix** (proven in code). `hr_api.get_requests_history` (`hr_api.py:3244-3246`) and `advance_loans.page()` filter `alvoraa_open_state not in (Draft, Sent)`. Proven in Frappe 16.35.0 source (`database/query.py` `_should_apply_ifnull`, "not in" → `True`): the filter is wrapped in `IFNULL(..., '')`, so normal requests, whose state is empty, still show. The advance row rule does the same with an explicit `ifnull`. Other employee-facing readers I checked: hrms `get_employee_advance_balance` (needs `docstatus == 1` and `paid_amount`, so Draft/Sent and live opening rows never appear); `counted_advances` and `open_loans` (skip non-live opening rows). **Not checked:** any reader outside these files that I did not grep for.
- **Owed list role scoping** (proven in code, `:816-843`; tests per 04). HR Manager and Loan Approver get names for their own companies only. A System Manager with neither gets totals with small groups joined. HR User and line manager are refused. One inherited point: `_hr_companies` returns every company to a user who holds both HR Manager and System Manager (comment at `advance_access.py:104`). That is 095 behaviour, not new, but see Worry 2.
- **Audit rows** (proven in code and per 04 test). Counts, the batch sum and a fixed reason word; no name, no ID, no per-person amount. One nuance (F5): a one-row batch's "sum" is one person's balance. Access Log is readable by System Manager only (proven, `access_log.json`).
- **Batch-id probing** (proven in code, fix D3, `:681-686`). A missing batch and another company's batch get the same sentence and an empty history. `send_batch` and `delete_draft` already used one sentence. `confirm_view` only answers for batches the caller may see. Small leftover: F4.
- **REST and Data Import back doors on the 12 new fields** (proven in code; REST over real HTTP and Data Import **not run**). Any row carrying the marker is refused on insert, update and submit without the in-process flag. The section break carries no data. Gap F2: the other 10 fields, without the marker, on a stock advance in a company with no policy.
- **ALV-647 "report Summary" flake.** **Inferred, not run.** The Employee Advance Summary report reads every Employee Advance with `docstatus < 2` and no row filter (hrms `employee_advance_summary.py:105-123`, proven). Its only gates are the Custom Role (System Manager) and the `report` right on the doctype (`query_report.py:43-49`, proven). So **if that door opens for HR User even once, it shows every opening row, Draft and Sent included**: employee, original amount, purpose "Brought in from earlier records", status and date (not the EMI or balance). This slice does not touch that gate. Its only related code is the QA test running `after_migrate` twice, which re-applies the lock. So the slice does not cause the flake, but it adds about 412 rows to what the flake would show. **The cause of the flake is not known. Find it before DTC switch-on (P2).**

## 3 · Findings

| # | Rank / urgency | Finding |
|---|---|---|
| **F1** | **Major · P1** (a SEC requirement only partly met; it is the one guard on money) | **A Loan Approver confirming a Sent batch can work out the hidden total from the screen.** `confirm_view` (`advance_opening.py:657-659`) returns each row's `emi` and `left` (and `last`). The Desk dialog shows them (`old_loans_and_advances.js:316`). Total = Σ emi × left. For a one-row correction batch (the SEC-12 fix route), it is one multiplication. Through the method, 15 rows a page, a short script can sum a 412-row batch. D-A ("typing it yourself is the check") is then a rubber stamp. Proven in code. `test_ac_25` passes only because it looks for the literal total, not for parts of it. **Fix (smallest):** rows in the confirm dialog carry ID, name and kind only; the test asserts no `emi`, `left` or `last` key in `rows`. This removes a line of the agreed prototype ("owed" per row), so **it needs the user's yes** (prototype parity). Otherwise she accepts F1 in writing. |
| F2 | Minor · P4 | **The 10 non-marker opening fields can be set on a stock advance.** This needs a company with no policy and an advance with no Kind (`_born_clean` and `guard_server_fields` run only `in_scope`). Scenario: an employee with create rights in such a company inserts an Employee Advance with `alvoraa_open_state = "Draft"`. The HR Manager and Loan Approver then cannot see it in any list (the row rule gives Draft to its owner only). No money can move on a row HR cannot see. Inferred from code, not run. Fix if wanted: one check in `validate_advance` refusing any `OPENING_FIELDS` value without the flag, whatever the scope. |
| F3 | Minor · P4 | **An xlsx file can lose rows silently.** `_read_file` reads sheet rows 1 to 1,003 only (`:234`), then drops blank rows (`:247`). Real rows past sheet row 1,003, after many blank lines, are never seen. The batch goes in short. The typed total from the old books would catch this, unless F1 is used. Inferred from code. |
| F4 | Minor · P4 | **A Draft batch in your own company can be detected.** A Loan Approver of company A who types a well-formed total for A's Draft batch id gets "already confirmed or no longer waiting", not "not found" (`:699-700`). Batch ids are sequential. This reveals that a draft exists in their own company; no names or figures. Proven in code. |
| F5 | Minor · P4 | **One person's balance in the Access Log.** For a one-row batch, the `total` stored in the Access Log (`:513`, `:722`) is one person's balance. Only System Manager can read it (proven), and System Manager already reads per-person Additional Salary (R-1). Note only. |

No P0. Nothing personal reaches a log or a model by the tool's own text, and the audit rows hold fixed reason words. **Correction (fix round 3):** the Error Log is not exception-type only. A failed confirm writes the row name, exception type and up to 300 characters of the exception text (`technical`, `advance_opening.py`), and that text can hold a name or an amount. It is kept on purpose, read by System Manager only, and the user accepted it on 11 Dec 2026. The user-facing reply never carries it. No new public route, cache, export or File. Seven `ignore_permissions` in the new module (one in the docstring; the seventh, added in fix round 3, is the submit at `advance_opening.py` ~793, after every confirm check). Each comes after a role check: `_audit`, `delete_draft` after `_own_waiting`, and the Additional Salary writes in `_make_live` after the confirm checks. I found no `ignore_permissions` counter gate under `scripts/` (grep: none), so I cannot say whether this count moves a gate. **Not checked.**

## 4 · Worries (no full "who sees what" sentence yet)

1. **ALV-647 Summary-report flake.** Section 2. The cause is unknown.
2. **HR Manager who also holds System Manager gets every company.** `permitted_companies` returns all companies to a System Manager, so such a person can import, and see names in the owed list, for every company on the tenant. I did not check whether DTC's payroll people (HR Manager, D-B) also hold System Manager. Count this at the rehearsal, next to the branch-scoped HR count (01c Worry 2, as the approved strategy says).
3. **Deleted plain Additional Salary drafts.** `_make_live` force-deletes draft plain deductions with no `delete_permanently` (`:767`). They go to Deleted Document, which a System Manager can read. Small: an amount per person that the CXO can already read (R-1).
4. **ALV-391.** `access.refuse` refusals go to `security.log`, which may still write nothing. SEC-11 does not depend on it: Access Log rows are in the database.

## 5 · What must exist to see these controls work

Two companies; a Loan Approver per company; an HR Manager limited by Company User Permission; an HR User; a line manager; a System Manager with no other role (per 04, all present on the a174 stack). For DTC: the rehearsal must print the number of Loan Approvers, HR Managers who also hold System Manager, branch-scoped HR Managers, and HR Managers with their own loan.

## 6 · Compliance verification

| Obligation | Status | Source, date |
|---|---|---|
| DPDP s.8(3) accuracy | Two-person typed total (weakened by F1), per-row checks, employee challenge text | 01c §5, read 11 Dec 2026 |
| DPDP s.8(5), Rule 6 logs | Access Log rows per step, kept in the database | baseline, re-read 6 Dec 2026 |
| Code on Wages s.18 | Counsel C-1, C-3 open; **I am not a lawyer** | 01c §5, 11 Dec 2026 |
| Counsel 31 Oct "log every export" | Refused-rows download dropped; template download logged | memory note |

## 7 · Residual risk

| # | Risk | Label | Owner, date |
|---|---|---|---|
| R-1 | System Manager (CXO) reads per-person EMIs and can give themselves roles | intentional trade-off | the user, **to accept in writing** (open since 11 Dec 2026) |
| R-2 | Row errors that cancel out pass the typed total | acceptable simplification | the user, to accept |
| R-3 | F&F ignores the balance | temporary debt (G6 slice) | the user, decided 11 Dec 2026 |
| R-4 | Q5 / C-1 open: deduction may start with no signed sheet | temporary debt; **blocks DTC switch-on** | counsel via the user |
| R-5 | F1 if not fixed: the hidden total can be worked out | **dangerous debt if left unnamed** | the user, fix or accept in writing |
| R-6 | ALV-647 flake would show opening rows to HR User | temporary debt; removed when the cause is found | the user / engineer, before DTC switch-on |

**Subtract pass:** removed a finding on `confirm_view` being GET-callable (it is read-only and scoped, so it is not a finding), a note on the zip-size header trusting declared sizes (only an HR Manager can reach it, and the read is capped), and a third copy of the R-1 wording. Nothing else.
