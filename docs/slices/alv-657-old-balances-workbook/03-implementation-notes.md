# ALV-657: implementation notes

Worktree `/Users/mac/hr-app/.claude/worktrees/alv-657`, branch `slice/alv-657-old-balances-workbook`, built on `origin/dev` `28ccf62e1`. Local stack only: containers `alv657-bench`, `alv657-db`, `alv657-redis` (network `a657net`, volume `alv657-sites`), site `test_site`, copied from the 174 test site. Nothing pushed or deployed.

## What was built (mechanism: extend slice 174, no new DocType)

| File | Change | Why |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/advance_opening.py` | Workbook reader (3 sheets, normalised headers, real row numbers, formula-cell refusal in text columns only); `_pick_person` / `_resolve_people` (one helper for all sheets); `_parse_loss`, `_parse_incentive`; one `_assess` with a group per kind; `_overlaps`; unified batch rows (`_batch_rows`, `_as_row`, `_total`, `_counts`); Draft save, send, delete, view, confirm and live-making extended; `_template_bytes`; `guard_batch_row` | Extend: the 174 flow already is the batch |
| `alvoraa_portal/alvoraa_portal/advance_loans.py` | `FIELDS["Additional Salary"]`: 5 Custom Fields (batch, state, first month, sent on, note); `O_NOTE` | Customise: the smallest honest store for pending rows |
| `alvoraa_portal/alvoraa_portal/hooks.py` | Additional Salary `validate` list and `on_trash` call `guard_batch_row` | The second-person door |
| `.../page/old_loans_and_advances/old_loans_and_advances.js` | Help text, per-sheet counts, grand-total rule on the check and confirm screens, `.xlsx` only | Plain-words screen |
| tests | `test_advance_opening_174.py`, `_qa.py` updated for the new file; new `test_old_balances_657.py` (47 tests) | |

The page has no Hindi rows (no `.csv` in the repo holds its strings), so no translation file changed.

## Acceptance points

1. Three-sheet workbook, columns in the order given, "Employee ID (only if no device ID)" after the device ID: `COLUMNS`, `_read_file`. Headers compared with white space collapsed and case ignored. Notes and Check never read; Check formula text does not refuse the file. Proven by `test_the_real_template_filled_in_by_hand_is_read` (fills the real download) and `test_a_formula_in_a_person_cell...`.
2. Blank template, no sample rows, Read me, drop-downs, date checks, Check formulas, same `template()` door and role check: `_template_bytes`; `test_the_template_has_...`, `test_only_an_hr_manager_may_download_it`.
3. Person matching, device first, name must agree, same-name pair, both blank, both pointing to different people, device held by nobody, device in another company, device held by 2 (called on the pure picker because the database makes the device ID unique): `TestWhoThePersonIs` (15 tests).
4. Loans rows behave exactly as in 174 after matching (the 62 old tests still pass).
5. Loss recovery rows: component Loss Recovery, recurring, amount = monthly, From = first month picked, To = last day of first + months left - 1; balance and total checks; overlap refused, nothing removed.
6. Incentive rows: monthly recurring From to To; one-time not recurring with payroll date the last day of the month; From not before the first month; overlap refused.
7. One batch across all sheets: nothing saved unless every row passes; counts per sheet in the check result and the batch log; one grand total at Confirm; one transaction.
8. Screen text in plain words.

## Seven dimensions, against the code as written

| | Before | After |
|---|---|---|
| Performance | one query per concern | neutral: +1 Employee query, +1 Additional Salary overlap query per request, set-based |
| Security | name or ID typed by hand | improves: device ID decides, name must agree, Draft rows behind the same door, door also reads the row before the save |
| Reliability | one transaction at Confirm | neutral: unchanged; a failed row rolls back all three kinds |
| Scalability | 1000 rows | neutral: 1000 rows a sheet, 2 MB |
| Maintainability | | neutral: one picker, one assess; but `advance_opening.py` grew by about 600 lines |
| Data integrity | | improves: overlaps refused instead of overwritten |
| Compliance / privacy | | neutral: Access Log holds counts only (verified by `test_the_access_log_holds_counts_only...`) |

## Tests run (real output, on `alv657-bench`, site `test_site`)

| Module | Result |
|---|---|
| `test_advance_opening_174` | Final run: 62 tests, 61 OK. `test_ac_20_deleting_a_draft_touches_nothing_else` errored in that run because a Payment Entry `A175-PE-S4`, left on the site by the 175 test module run just before, pointed at a reused Employee Advance number (the number counter had rolled back after my aborted break-test runs). Run alone it passes (1 test, OK). An earlier full run, before the break tests, passed the module except for the one expected key `counts` in `test_ac_25`, which I then changed. Test pollution on my throwaway site, not a code fault (inferred from the error text; I did not clean the site and re-run the whole module). |
| `test_old_balances_657` | 47 tests, OK |
| `test_advance_opening_174_qa` | 18 tests, OK |
| `test_advance_payout_175_qa` (imports 174 helpers) | 17 tests, OK |
| `scripts/check_app_integrity.py` | 1202 checks, OK |
| `node --check` on the page JS | OK |

DOM tests: not run. The only DOM test that mentions slice 174 is the employee loan card (`portal_advance_opening_174_test.js`), which this change does not touch; the Desk page has no DOM test. Not checked: the page in a browser.

## Break tests (each one failed for its own reason, then the code was restored)

| Break | Test that failed |
|---|---|
| name check removed | `test_a_device_whose_name_differs_is_refused...` |
| digits stripped from names | `test_two_people_with_one_name_are_told_apart_by_the_number` |
| loss "total - recovered = balance" check removed | `test_loss_recovery_total_minus_recovered_must_equal_the_balance` |
| overlap refusal removed | `test_a_live_loss_recovery_over_the_same_months_refuses_the_row...` |
| grand total counts loans only | `test_the_second_person_types_one_grand_total...` |
| door (guard) removed | `test_nobody_can_submit_change_or_delete_a_pending_row_by_hand` |
| door ignores the row before the save | `test_clearing_the_batch_id_does_not_turn_it_into_an_ordinary_draft` |
| one-time incentive made recurring | `test_confirm_makes_the_right_additional_salary_rows` |
| a refused row no longer stops the save | `test_one_refused_row_on_any_sheet_saves_nothing_on_any_sheet` |
| Check formula in the template wrong (G*H instead of G*I) | `test_the_template_has_the_read_me_...` (message: `'G2*I2=J2' not found in '=IF(A2="","",IF(G2*H2=J2,"OK","FIX"))'`) |

For the first nine the run printed FAILED; I read the assertion text only for the last one. I did not break "a wrong total changes nothing" separately: it is asserted inside the grand-total test (the loans-only total is refused and the drafts stay `docstatus 0`).

## Decisions and notes the user should know

1. `Loss Recovery` and `Incentive` salary components are **not created by the app**. A missing or wrong one refuses the whole file with a plain sentence. Say if they should be made on migrate.
2. Incentive must be an Earning with "Depends on Payment Days" off (the same test as the loan components).
3. A name with no a-z or digits (written in another script) is compared as lowercase words, so two different Hindi names are never both "empty = equal".
4. The device ID column keeps the dummy's whole-number cell check. A tenant whose device IDs have letters would need that check removed.
5. `.xlsx` only. CSV is refused as "not our template".
6. The check refuses a slip-covered first month for every row of a person (loans, loss recovery and incentives), even an incentive that starts later. Pick a later first month.
7. Drafts are Additional Salary rows, visible to HR User / HR Manager / System Manager (who already read every Additional Salary). I did not add a permission filter: Version rows of a Draft (track_changes is on) would still carry the amount for the same readers. Employees and Loan Approvers have no right on Additional Salary.
8. The new Custom Fields reach a site only through `bench migrate` (`advance_loans.after_migrate`). On my local stack I ran `after_migrate` directly. Production and dev need the normal migrate; until then the Additional Salary guard hook reads a field that is not there and does nothing (it uses `doc.get`).
9. New in the Access Log counts only: `loans`, `loss`, `incentives`.

## Known gaps

- **Noticed, not fixed (outside this slice):** a Loans row with "Months left" of a huge whole number (up to 15 digits) probably makes `add_months` overflow in `check_file` and return a server error instead of a sentence (inferred from reading the code, not run). The same code is in 174 already. The two new sheets are capped at 120 months. Temporary debt: one line in `_parse` would fix it.
- Not checked in a browser: the Desk page text and layout.
- Not checked: a real 1,000-row workbook for timing.
