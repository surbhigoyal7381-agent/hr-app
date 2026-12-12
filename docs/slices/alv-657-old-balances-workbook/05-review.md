# ALV-657: senior architect review (step 5)

**Verdict: SHIP WITH FIXES.** The money, matching, transaction and door logic hold up when I read them, and payroll cannot pick up a Draft. But a common case, a person serving notice, breaks Check with a raw Frappe HR error that names no sheet, row or person. Two smaller screen and wording faults should be fixed in the same pass.

`SHIP WITH FIXES` means ready to present for deploy approval once the fixes land. It is not permission to deploy.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/alv-657`, branch `slice/alv-657-old-balances-workbook`, HEAD `08c0fc9b9`. Diff `git diff origin/dev...HEAD` (merge base `28ccf62e1`). Frappe HR source in the same worktree (`hrms/hrms/payroll/...`). Frappe and ERPNext source read inside the shared `hrlocal-bench` container. That container mounts stale main, but it is standard Frappe 15 code.

**What I did not run.** I did not run any Python test. The brief said not to, because a test engineer is working on the same branch (an untracked `test_old_balances_657_qa.py` is there). So the engineer's test counts (62/61, 47, 18, 17) are **unverified by me**. What I did re-run:
- the static count of tests in `test_old_balances_657.py`: 47, which matches;
- `python3 -m py_compile` on `advance_opening.py`: OK;
- `node --check` on the page JS: OK;
- `scripts/check_app_integrity.py`: "1202 checks, OK - all consistent", which matches the claim.

**Upstream artifacts.** The slice folder holds only `00` and `03`. There is no brief, spec, SEC/PRIV list or test report for ALV-657. I reviewed against the requirements as the caller stated them (Surbhi's approval) and against slice 174's `01c` SEC/PRIV items that still apply. The compliance axis is therefore **partly unreviewable**: there is no ALV-657 compliance sub-analysis to check row by row.

**Incoming work.** The branch has only the engineer's two commits on `28ccf62e1`, and no merge commits. Since then `origin/dev` has moved by one commit, `29a808166` (ALV-649, attendance download: `portal.js`, `hi.csv`, one DOM test, 649 docs). It shares no file with this slice. A rebase is still needed before landing.

---

## Blockers

None.

## Majors

### M1 (P2): Check throws a raw Frappe HR error, with no sheet, row or person, for a person serving notice or one whose salary structure starts later

- **State.** Employee E is `Active` but has a `relieving_date` set (serving notice), say 31 Dec 2026. The Loss recovery sheet has E with Months left 3, first month Dec 2026. Or: E's only submitted Salary Structure Assignment starts after the row's From date.
- **What happens.** `_assess` (`advance_opening.py:630-637`) checks only `status != "Active"` and "has any submitted assignment". It ignores the relieving date and the assignment's `from_date`. So the row passes, and `_save_draft` calls `doc.insert()` (`:935`). That runs Frappe HR's `AdditionalSalary.validate`:
  - `validate_dates` throws "To date can not be greater than employee's relieving date." (`hrms/.../additional_salary.py:155-158`).
  - Or `validate_salary_structure` throws "There is no Salary Structure assigned to HR-EMP-…" (`:68-85`, which filters `from_date <= from_date/payroll_date`).
  - Nothing in `check_file` catches it.
- **Why it is wrong.** HR gets one raw sentence with no sheet, row, name or fix. The whole request rolls back, so the "uploaded the file" Access Log row is lost. The docstring promise at `:788` ("Returns a value, never throws for a bad file") breaks. And "every refused row is listed" fails exactly where loss recovery is most common: people on their way out. Nothing is saved, so data is safe (rung 3, correctness for the HR persona, plus the user's standing rule on error messages).
- **Same root in 174, already there.** A loan row hits the same Frappe HR check at Confirm, but there it is wrapped into the generic "Something went wrong while saving" with the person named.
- **Smallest fix.** In `_assess`, refuse a row whose end date (loss: `end`; incentive: `end` or payroll date; loan: `first + left - 1`) is after `relieving_date`. Say what to do, for example: "Leaves on 31 Dec 2026, but this runs to Feb 2027. Shorten the months, or recover the rest in the Full and Final, then upload again." Also make `assigned` require an assignment with `from_date <= start`. Both fields are already in the `_select`. Add one test per case.
- Evidence: **proven** by reading. Not run.

### M2 (P2, needs written acceptance): one grand total cannot see offsetting changes now that earnings are in it

- **Scenario.** The importer raises colleague A's incentive by Rs 10,000 and lowers colleague B's loan balance by Rs 10,000. The grand total is unchanged. The second person sees only ID, name and kind for each row (`confirm_view`, `:1101`), so they confirm. The company loses Rs 20,000.
- With loans only (174), the same offset moved money between two debts. With incentives, which are **pay-outs**, it can move money out of the company.
- The one-total design is what Surbhi approved. So this is not a code defect. It is a weakened control she should accept in writing, or ask for a separate incentives subtotal (one more typed figure).
- A related point for her: a Loan Approver is now the person who approves incentive pay-outs.
- Evidence: **inferred** from the approved design and `_total` (`:977-980`).

## Minors

### m1 (P3): wrong wording when the Incentive component is the wrong kind

`_component_error` calls `al.component_problem(INC_COMPONENT, "Earning")` (`:898`). The message is hardcoded at `advance_loans.py:283`: "…is not a **Deduction** with 'Depends on Payment Days' off. Fix it before **advances and loans** are used."

- **Trigger.** A tenant's existing `Incentive` component has `depends_on_payment_days` = 1 (Frappe's default for a new component). HR is then told to make an Earning a Deduction.
- **Fix.** Put the `kind` into the message.
- **Should know before DTC.** If DTC already uses an `Incentive` component in its salary structures, switching that flag off to satisfy decision 2 changes pro-rating for every existing use. That is Surbhi's call. **Not checked**: DTC's components. I had no tenant access.

### m2 (P3): the Check screen shows "No signed sheet" on every loss and incentive row, and "owed" on incentives

- **Cause.** In `old_loans_and_advances.js:196`, the condition `!x.reason && !x.signed` is true for every loss and incentive row, because `check_file` sets `signed: 0` (`:807`). Line 198 also prints "0 paid, N left · owed Rs X" for an incentive.
- **Why it matters.** It looks broken on first use (go-live rank 3).
- **Fix.** Show the pill only when `x.sheet` is the loans sheet. Word incentive rows as "to pay".

### m3 (P3): the screen says "Nobody can see these yet"

That text (`showMine`, JS around `:262`) is now false for the loss and incentive Drafts. HR User, HR Manager and System Manager can open them in the Additional Salary list, with the amount and the note (the engineer's decision 7). Say "Nobody is deducted yet, and the employee cannot see these" instead.

### m4 (P3, carried from 174): a huge "Months left" on the Loans sheet gives a server error

`check_file:853` calls `add_months(first, left - 1)` for every parsed loan row, with `left` up to 15 digits. The two new sheets are capped at 120 months, but the Loans sheet is not. The engineer flagged this. It is temporary debt: a one-line cap in `_parse` removes it.

### m5 (P4): small items
- A cancelled imported Loss or Incentive row cannot be deleted by anyone but Administrator, because `guard_batch_row` on_trash still sees the batch id.
- A batch orphaned by an importer who loses the HR Manager role can only be deleted by Administrator. The same is true for 174's rows.
- Two overlapping Draft batches for one person block each other at Confirm until one is deleted.
- `_overlaps` keys on person and kind, so a second, non-overlapping incentive row for the same person gets the first row's refusal.
- Reasons from `_pick_person` start in lower case; the others start with a capital.

---

## The door (`guard_batch_row`): can it block HR or be got round?

**Proven** by reading Frappe's `run_before_save_methods` (`document.py:1391-1421`) and Frappe HR's `additional_salary.json`.

| Action on an Additional Salary | Result |
|---|---|
| Ordinary row with no batch id (all of HR's daily work, late-rule deductions, payroll engine rows, 095 loan rows) | Returns at once. Not touched. |
| Draft or Sent batch row: edit, submit, delete through Desk, REST, bulk edit or Data Import | Refused. Flags cannot come from a request. |
| Clearing the batch id, then submitting | Refused: it reads the row as it was before the save. |
| New row carrying a made-up batch id | Refused. |
| Live (submitted) row: disable it (`disabled` is the only allow-on-submit field) | Allowed: update after submit does not run `validate`. |
| Live row: cancel | Allowed: cancel does not run `validate`. |
| Live row: amend or duplicate | Allowed: the five fields are `no_copy`, so the copy is an ordinary row. |
| Cancelled imported row: delete | Refused unless Administrator (m5). |
| Ways round it | Only server-side code: `ignore_validate`, `ignore_on_trash`, a raw `db.set_value`, or a System-Manager Server Script setting the flag. No request can do any of these. |

## Can payroll pick up a Draft?

No. **Proven** by reading Frappe HR:
- `get_additional_salaries` (`additional_salary.py:292-330`), the only source for slip rows, filters `docstatus == 1`.
- Frappe HR's own overlap check (`:105-134`) and duplicate check filter `docstatus == 1` too. So our Drafts never block HR's hand-made rows.
- In this app, `payroll_slip.py:234,431` and `advance_loans.py:1366` filter on docstatus or `ref_doctype`, and our Drafts carry neither.
- Employees have no read right on Additional Salary (json: System Manager, HR User, HR Manager only).

## Transaction boundaries

There is no `commit()` anywhere in `advance_opening.py` (**proven**, grep). `_make_live` submits Drafts, cancels or deletes plain rows and inserts loan rows, all inside one request. Any exception rolls the whole request back (`:1150-1160`). A failed re-check returns `ok: false`, then rolls back, then writes its audit row.

Frappe HR's `on_submit` for a Loss or Incentive row does nothing, because `ref_doctype` is empty. No other app hooks Additional Salary (grep of every `hooks.py`).

## Matching

**Proven** by reading `_pick_person` and `_resolve_people` (`:469-527`).
- The device ID decides, then the name must agree.
- The Employee ID is used only when the device ID is blank, and it is cross-checked when both are given.
- A name alone is refused (`:503-504`).
- Digits are kept (`rohitsharma2` ≠ `rohitsharma`).
- Lookups are limited to the HR Manager's companies, so a device in another company is "not found" and no name leaks.
- The device ID is `unique` on Employee (ERPNext `employee.json`).
- The digits test was broken on purpose by the engineer and failed (implementation notes; **not re-run by me**).
- **Inferred**, from memory `dtc-sheet-matching-rule.md`: DTC device IDs carry no leading zeros. So the whole-number cell (decision 4) should match.

## Money and dates

- Loss recovery: balance = monthly × months, and total − recovered = balance.
- Incentive: amount × calendar months; One-time counts as 1 month.
- The `_total` used at Confirm equals the Check figures, including for a mid-month joiner whose `from_date` is moved to the joining date (the month count is unchanged).
- One-time payroll date = last day of the month. Recurring `to_date` = last day of the month, which meets Frappe HR's `to_date >= slip end_date` rule.
- All amounts are whole rupees, so there is no rounding.
- Evidence: **proven** by reading `:390-464`, `:910-980`.

## Regressions to 174 and 095

- Loans follow the same path after matching. `_plain_deductions` is now asked for loan people only, which is right.
- CSV upload is gone. That is an intended change for 174 users and follows from the three-sheet approval.
- 095's `refuse_amend_of_loan_deduction` still runs, now first in a list.
- The only callers of the changed helpers are the 174 tests and the 175 QA test (grep), and they were updated.
- Whether those suites pass: **not checked by me**.

---

## AC verification (the acceptance points in `03`)

| # | Point | Status | Evidence |
|---|---|---|---|
| 1 | Three sheets, columns, headers loose, Notes/Check ignored | Met | `_read_file` `:270-319`; test `test_the_real_template_filled_in_by_hand_is_read` |
| 2 | Downloadable blank template, HR Manager only | Met | `_template_bytes`, `template()` `:767` |
| 3 | Device first, name must agree, ID only if no device, never name alone | Met | `:476-527`; `TestWhoThePersonIs` (15) |
| 4 | Loans behave as 174 | Met by reading; suite not checked by me | diff of `_assess`, `_make_live` |
| 5 | Loss recovery → recurring "Loss Recovery" | Partial | Correct for ordinary staff; M1 for people serving notice |
| 6 | Incentives monthly or one-time | Partial | Correct; M1; m1 wording |
| 7 | One refused row → nothing saved; one total; one transaction | Met | `:876-881`, `:1145`, no commit; test `test_one_refused_row_…` |
| 8 | Plain-words screen | Partial | m2, m3 |
| – | Nothing auto-removed for loss and incentives | Met | `_overlaps` only refuses (`:662-686`) |

## NFR and the seven dimensions

| Dimension | Impact analysis said | I found |
|---|---|---|
| Performance | neutral | Partly agree. The reads are set-based. But each Draft insert now runs Frappe HR's validate (about 6 queries a row), so a full 3 × 1,000-row file is several thousand inserts in one request. **Not measured.** DTC-sized files (about 500 people) are inferred to be fine. |
| Security | improves | Agree. The door holds (table above). M2 is a control weakness inside the approved design. |
| Reliability | neutral | **Degraded at Check** for notice-period and late-assignment people (M1). Confirm is unchanged. |
| Scalability | neutral | Agree, bounded at 1,000 rows a sheet and 2 MB. |
| Maintainability | neutral | Agree. One picker and one `_assess`. The file is 1,352 lines; acceptable. |
| Data integrity | improves | Agree. Overlaps are refused, never overwritten. Drafts are kept out of payroll. |
| Compliance / privacy | neutral | Agree, with m3: Drafts and their notes are readable by HR roles, which the screen denies. Access Log holds counts and the batch sum only, the same as 174. |

## Compliance (against 174's still-relevant items; no ALV-657 sub-analysis exists)

| Item | Mechanism | Test | Status |
|---|---|---|---|
| SEC-1 HR Manager, own companies, not own row | `_hr_scope`, scoped lookup, `caller` check | `test_only_an_hr_manager…`, other-company test | Discharged |
| SEC-2/3 batch fields server-only; draft inert | `guard_batch_row`, `no_copy`, payroll `docstatus==1` | three door tests | Discharged |
| SEC-4 second person, total not shown | `confirm_batch`, `confirm_view` keys | `test_the_loan_approver_sees_no_amounts…` | Discharged (M2 noted) |
| SEC-5 re-check under lock, one transaction | `_assess(lock=True)`, no commit | `test_a_row_that_stops_passing_at_confirm…` | Discharged |
| SEC-11 audit with counts only | `_audit` counts | `test_the_access_log_holds_counts_only…` | Discharged |
| PRIV-1 no stored file, blank template | no File row; no sample rows | template test | Discharged |
| PRIV-3 employee told nothing | no notification; no read on Additional Salary | not separately tested for the new rows | Partial (inferred) |

## What to delete

Nothing material. I looked for unneeded parts:
- The five Custom Fields are each read: the batch, state, first month and sent-on fields drive the flow, and the note keeps "What for".
- There is no new DocType, setting or flag.
- The styled template with drop-downs and Check formulas is acceptance point 2.

Subtract pass on this review: I removed a finding on Version rows (decision 7 already names it) and one on the Access Log batch sum (it is unchanged from 174).

## What was done well

- **The Drafts are the final records.** The pending loss and incentive rows are real Draft Additional Salary rows, not a batch DocType or JSON. Confirm only submits them, and Frappe HR's own `docstatus == 1` filter keeps them out of payroll for free.
- **The door reads the row as it was before the save,** so clearing the batch id cannot release a row. A break test proves it.
- **Fields are `no_copy`.** Duplicate and amend of a live row give HR an ordinary row instead of a refusal.
- **Matching runs in one set-based query,** and the reason text names who the device really belongs to, within the HR Manager's own companies only.
- **Ten break tests are recorded,** each naming the test that failed.

## Confidence and open questions

- **Proven:** the door, payroll exclusion, no commit, matching logic, money maths, M1's code path, m1 to m3.
- **Inferred:** DTC device-ID format; the size of the performance headroom.
- **Not checked:** any test run; the page in a browser; DTC's existing `Incentive` and `Loss Recovery` components; timing for 1,000 rows.
- **Must know: none.** No open question holds the verdict.
- **Should know (for Surbhi):**
  1. M2: accept one grand total covering earnings, or add an incentives subtotal?
  2. m1: if DTC's `Incentive` component is used in salary structures with payment days on, may its flag change, or should incentives use a new component?

---

## Round 2 (12 Dec 2026, after fix round 1)

**Verdict: SHIP.** Every round 1 finding is fixed, or was correctly left as a backlog item. The new permission hooks hide only pending rows, and I found no path where they break ordinary Additional Salary work. What is left is P3/P4 and does not hold the release. As before, `SHIP` means ready to present for deploy approval, not permission to deploy.

**Where I looked.** Same worktree, branch HEAD `43e83f49a`. The QA test commit `d740ad3f7` sits under it. The branch was rebased onto `origin/dev` `29a808166` (ALV-649, already named in round 1). That is why `git diff 08c0fc9b9..43e83f49a` also shows `portal.js`, `hi.csv` and the 649 docs. I read the source and test diff in full. I read Frappe's `has_controller_permissions` (`permissions.py:483-500`) and `getseries` (`naming.py:408-423`) inside `hrlocal-bench`. **I ran no tests** (as instructed), so the test counts in `04` are unverified by me.

### Round 1 findings

| # | Finding | Status | Evidence (proven by reading unless marked) |
|---|---|---|---|
| M1 | Raw Frappe HR error for a person serving notice, or a structure that starts later | **Fixed** | `_assess` now works out each person's date span per group and refuses with a plain sentence: (a) when the earliest submitted structure starts after `max(start, joining)`, which mirrors Frappe HR's `from_date <=` rule; (b) when the span ends after `relieving_date`. Loans get the same checks, which also improves 174's Confirm. Tests: `TestRowsPayrollCannotTake` (two tests, each with a passing and a refused case). |
| M2 | One total hides offsetting earnings | **Fixed** (her decision: two totals) | `_totals` splits money owed and incentives paid out. `confirm_batch` needs both to match. A mismatch is one wrong-total strike. The second person still sees no total, and `incentive_total` goes only to the owner (`confirm_view`). |
| m1 | "Not a Deduction" said for Incentive | **Fixed** | `advance_loans.py:283` now names the Earning. Test `test_a_wrong_incentive_component_is_called_an_earning…`. Her call on DTC's existing component is still open, and still not checked. |
| m2 | "No signed sheet" tag and "owed" on loss and incentive rows | **Fixed** | JS: the tag shows only for loans; incentives say "to pay"; loss and incentive rows show months instead of "paid/left". Not checked in a browser. |
| m3 | "Nobody can see these yet" was false | **Fixed by making it true** | Pending rows are now hidden (below). The new text, "nobody can read these rows in the system", is true except for the Administrator. |
| m4 | Huge Months left on the Loans sheet | **Fixed** | Capped at 120 in `_parse`. Test `test_months_left_on_the_loans_sheet_stops_at_a_hundred_and_twenty`. |
| m5 | Small items | Partly fixed, rest correctly left (P4) | Capital letters are fixed. Left: delete of a cancelled imported row is Administrator-only; a batch orphaned by an importer who loses the role is also Administrator-only (and it is now invisible to a System Manager, so they cannot even find it); two overlapping Draft batches block each other; `_overlaps` keys on person and kind. |

The new `_fields_ready` refusal also closes round 1's decision-8 risk: a site that has not been migrated now refuses a loss or incentive file in plain words, instead of saving rows the guard cannot see.

### The new permission hooks

**What they do.** `pending_row_conditions` adds `(ifnull(batch,'')='' or state='Live')` to the list query for anyone but the Administrator. `pending_row_has_permission` returns False for a pending row unless the caller is the Administrator or the row carries one of this module's flags.

**Ordinary work is not hidden or broken (proven by reading):**
- Frappe applies `permission_query_conditions` only to `get_list`, report view and count. These all ignore it, because they use `qb`, `get_all` or `db.get_value`:
  - payroll's slip source, `get_additional_salaries`;
  - Frappe HR's overlap and duplicate checks;
  - `payroll_slip.py` (grooming engine);
  - `advance_loans` `loan_amount` (`qb`, around `:1621`) and `create_advance_deduction`;
  - every read in `advance_opening` (`_batch_rows`, `_my_and_waiting`, `_overlaps`, `_plain_deductions`).
- `has_controller_permissions` can only deny, never grant. The hook denies only rows that have a batch id and are not Live. Every row Frappe HR, 095, 174 or Data Import creates has no batch id, so it passes.
- The only Frappe HR client-side `get_list` on Additional Salary is in `employee_referral.js`, filtered by referral. Pending rows never match it.
- This module's own writes still work. `_save_draft` sets the import flag before `insert()`, so the create check passes. `_make_live` and `delete_draft` use `ignore_permissions`.
- Slips only ever link Live rows, so a slip's link to an Additional Salary always opens.
- Tests cover list, open by name, REST get, count, report view, the Administrator, the import page, and "visible again once Live".

**Speed (inferred).** The added clause cannot use an index, but it never needs one. It is a filter on rows the list already picks by its other filters or by its `modified` sort. Almost every row passes it, so a 20-row page stops early. A count already scans. `get_meta` is cached. It costs one string build per query. Not measured.

**Versions.** The engineer's claim is that Frappe makes no Version on insert, and that a submit's Version holds only `docstatus` and state. `test_a_version_of_the_submit_holds_no_amount` pins this, and it asserts that a Version exists, so it cannot pass empty. I read the test, not the Frappe code behind it: **inferred**. The Comment timeline is **not checked** (the engineer says so too).

### The `test_ac_16` regex (`\d{3}` → `\d{3,}`)

**Honest.** `getseries` returns `"%03d" % current`, so the 1,000th batch in a month is `OB-YYYY-MM-1000`. The old regex failed on a long-lived test site for a reason that was not a fault. The new one still requires at least 3 digits and the full `OB-YYYY-MM-` prefix, so it still catches a wrong batch id. The 175 cleanup change only widens a delete to Payment Entry Reference rows whose parent is a test `A175-PE%` row. That touches test data only.

### What is still open

- **P3, inherited from 174, not new.** Within the money-owed total, an importer can still lower one person's loan and raise another person's loss recovery by the same amount. The company is not out of pocket, but one employee is over-deducted. This was true for loans in 174. It is not among the three risks accepted in `03`; worth one line there.
- **P4.** The hand-edit tests (`test_nobody_can_submit_change_or_delete…`, `test_a_new_row_that_carries_a_batch_id…`) are now refused by the permission hook before `guard_batch_row` runs. Only `test_clearing_the_batch_id…` still proves the guard on its own. The guard is still needed, because the clearing case gets past the permission hook (the row no longer looks pending in memory). Keep it.
- **P4.** For a One-time incentive, Frappe HR checks the structure against the payroll date (last day of the month), but `_assess` checks the first day of the month. So a structure that starts mid-month is refused when Frappe HR would accept it. It errs on the safe side.
- **P4.** The m5 items above.

**Subtract pass:** nothing to delete. The two hooks are the smallest way to meet her "hidden from everyone" decision; a permission level was rejected (memory: permission levels reset silently).
