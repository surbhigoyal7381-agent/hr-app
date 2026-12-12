# ALV-657 test report

**Verdict: PASS WITH ONE KNOWN DEFECT (D1, a server error on a huge "Months left", P2).** Local stack only. Nothing pushed or deployed.

Where: worktree `/Users/mac/hr-app/.claude/worktrees/alv-657`, branch `slice/alv-657-old-balances-workbook`, on `origin/dev` 28ccf62e1. Containers `alv657-bench`, `alv657-db`, `alv657-redis`, site `test_site`. The schema came from this branch's code (the engineer ran `after_migrate` here). One run at a time; the stack is private to this slice. Risk tier: 1 (pay and who can change what).

## 1. What was run (all by me, today, on that site)

| Command (`bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.<module>`) | Result |
|---|---|
| `test_advance_opening_174` | **62 tests, OK** (361 s) |
| `test_advance_payout_175_qa` (after my fix, section 2) | **17 tests, OK** |
| `test_advance_opening_174` `--test test_ac_20_...` with the counter set back to 1074, after the fix | **1 test, OK** (it failed before, section 2) |
| `test_old_balances_657` | **47 tests, OK** |
| `test_old_balances_657_qa` (new) | **9 tests, OK (expected failures=1: D1)** |
| `test_advance_opening_174_qa` | **18 tests, OK** |

The full app suite was not run (see "Not checked").

## 2. The `test_ac_20` error: proven to be leftover data from the 175 tests, not a code fault

- **Proven.** The site held two orphan `Payment Entry Reference` rows (parents `A175-PE-S4` and `A175-PE-S5`, pointing at `HR-EAD-2026-01075` and `-01076`). I set the Employee Advance number counter back to 1074, so the next advances got those same numbers, and ran `test_ac_20_deleting_a_draft_touches_nothing_else` alone. It failed with `LinkExistsError: Cannot delete or cancel because Employee Advance HR-EAD-2026-01075 is linked with Payment Entry A175-PE-S4`. This is the same error the engineer saw.
- **Cause.** `test_advance_payout_175.py::_clean_extras` deleted those reference rows only when `reference_name like 'HR-ADV%'`. Employee Advances are named `HR-EAD-...`, so the rows were never matched. The Payment Entry itself was deleted, the reference was left behind. Any later module that gets the same advance number then cannot delete its draft.
- **Fix (test code only).** The filter is now `{"parent": ["like", "A175-PE%"]}`.
- **Fix proven.** I deleted the orphans, ran `test_advance_payout_175_qa` (17 OK), and counted again: 0 orphan references (before the fix a run of the same module left 2).
- The 174 module on its own passed 62/62 on the engineer's site as I found it (the counter had moved on past the clash). So the error depended on run order and on the counter, which is why it came and went.

## 3. New tests (`test_old_balances_657_qa.py`), each broken in-process and watched failing

I broke the product code in memory only (a script piped on standard input rewrites the function source for one run; no repo file was edited), and ran the one test.

| New test | What it proves | Break | What failed |
|---|---|---|---|
| `test_a_filled_copy_of_the_real_template_goes_check_send_confirm_and_every_row_is_right` | Real downloaded template, five rows adapted from the DTC dummy (2 loans/advances, 1 loss recovery, 1 monthly incentive found by Employee ID because the person has no device ID, 1 one-time incentive). Check, Send, Confirm by a second person with the total 60,000. Every row asserted: Employee Advance (docstatus, advance amount, kind, EMI, paid, left, Live, confirmed by); Loan EMI and Advance Recovery rows; Loss Recovery and Incentive rows (component, amount, is_recurring, from/to or payroll date, submitted, Live). Nothing else made live | one-time incentive made recurring | `(1, 7500, 0, '2027-01-31', None, 'Live')` differed: **FAILED for the right reason** |
| `test_a_wrong_total_changes_nothing_on_any_sheet` | four wrong totals (off by one both ways, loans only, all but the one-time): every row stays Sent, docstatus 0 | total check switched off | `True is not false : 59999`: **FAILED** |
| `test_the_importer_cannot_confirm_their_own_three_sheet_batch_even_with_the_right_total` | HR Manager who is also a Loan Approver sends, then confirms with the right total: refused, all rows unchanged | importer rule switched off | `True is not false`: **FAILED** |
| `test_hr_user_employee_and_a_loan_approver_of_another_company_are_refused_on_every_door` | HR User, Employee and a Loan Approver of company B refused on template, check, send, confirm and delete; the batch is unchanged after each | HR door opened | "HR User was let through the template door": **FAILED**. Approver door opened: "HR User was let through the confirm door": **FAILED** |
| `test_a_loan_approver_of_another_company_cannot_confirm_even_with_the_right_total` | cross-company confirm refused with the right total | not broken separately (covered by 174's `ac_22` and the door test) | inference only |
| `test_a_bad_row_is_refused_by_the_server_though_the_check_column_says_ok` | the Check cell says OK, the balance is wrong: the server refuses | balance check switched off | the batch was saved (`'OB-...' is not None`): **FAILED** |
| `test_a_bad_row_with_the_unworked_template_formula_is_refused_too` | same wrong row with the template's own formula left in its cell | same break as above | not run separately: **inference** that it fails the same way |
| `test_a_good_row_is_accepted_whatever_the_check_column_says` | a correct row with "FIX" typed in the Check cell is accepted | **not broken**: no one-line break makes the server read the Check cell. Honest label: a test that guards a future change, not proven to fail | |
| `test_a_loans_row_with_a_huge_months_left_gets_a_sentence_not_a_server_error` | see D1 | the defect itself | `ValueError: year must be in 1..9999, not 10360`: **FAILS today, marked expected failure** |

The two "Check column" tests are the server-never-trusts-the-file proof: the Check column is read as nothing, in both directions (OK on a bad row, FIX on a good row).

## 4. Defects

**D1 (P2). A Loans and advances row with a huge "Months left" gives a server error, not a sentence. Proven.**
Steps: sign in as an HR Manager; upload a file with one Loans row: Kind Loan, Started on 4 months ago, Original amount 99999, Monthly amount 1, Months paid 0, Months left 99999, Balance now 99999, Signed Yes. Expected: a refusal sentence like the one the Loss and Incentive sheets give ("more than 120 months"). Seen: `ValueError: year must be in 1..9999, not 10360` from `add_months(first, vals["left"] - 1)` in `check_file`, `advance_opening.py` line 853. The screen would show a generic error and the audit row of the check attempt is not written. Fix is one line in `_parse` (cap Months left like the other two sheets); product code not touched, as asked. The test is marked `@unittest.expectedFailure`, so the suite stays green today and turns red ("unexpected success") the moment the product is fixed; delete the decorator then. Same code exists in slice 174 already.

**D2 (P3, test debt, fixed). The 175 test cleanup left orphan Payment Entry References.** Section 2.

**Environment note.** `alv657-redis` reached 550 queued background jobs (no worker runs on this stack), after which any test that sends a mail failed with `QueueOverloaded`. I emptied that stack's own queue key (551 jobs) and re-ran. CI has a worker; a long local session may hit the same.

## 5. Coverage of the spec points in `03-implementation-notes.md`

| Point | Proof | Status |
|---|---|---|
| 1 workbook shape, columns, Check never read | engineer's `test_the_real_template_filled_in_by_hand_is_read`, plus section 3 Check tests and the end-to-end | Pass |
| 2 template, same role check | engineer's template tests; every door in section 3 | Pass |
| 3 person matching | engineer's `TestWhoThePersonIs` (15) not re-broken by me; the end-to-end uses device ID and Employee ID | Pass (re-run) |
| 5, 6 loss and incentive rows | end-to-end asserts every field | Pass |
| 7 one batch, one grand total, all or nothing | end-to-end, wrong-total, engineer's one-bad-row test | Pass |
| Importer cannot confirm | new test, three sheets | Pass |
| Permissions on every door | new test, three kinds of wrong person | Pass |

SEC and PRIV items: this slice has no `01c` document in its folder, so I could not trace SEC/PRIV ids; the permission, audit and Access Log behaviour is covered by the tests above and the engineer's `test_the_access_log_holds_counts_only...`. **Not traced to ids.**

## 6. Not checked, and for a human

- The page in a browser (layout, text, the template download button, the grand-total box). No DOM test exists for the page.
- A real 1,000-row workbook for timing, and the 2 MB limit.
- The template opened in Excel or LibreOffice: whether the Check formulas show OK/FIX, the drop-downs, the date checks.
- The full `alvoraa_portal` and `hrms` suites, and CI on a fresh site.
- The "Loss Recovery" and "Incentive" salary components are not created by the app (engineer's decision 1); each tenant must have them before the first upload.
- Dev and production need `bench migrate` for the five new Additional Salary fields (engineer's decision 8). Not run here, not mine to run.

## 7. Human test cases

Not written in this pass (the brief asked for automated proof). The browser flows above are listed for the person who writes them, in Desk or the ESS portal as the screen says; I did not read the page's labels from the live screen.
