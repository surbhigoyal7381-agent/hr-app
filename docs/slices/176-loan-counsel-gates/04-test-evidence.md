# Slice 176: test evidence

Worktree `/Users/mac/hr-app/.claude/worktrees/176-loan-counsel-gates`, branch `slice/176-loan-counsel-gates`. Local stack a176 only (site `test_site`).

## Break tests (each fix switched off, one test run, source restored)

Method: edit the source, run only the named test, restore the file in a `finally`. Run from the scratch script `breaks176.py`. Source checked clean afterwards with `git status`.

| Break | What I switched off | Test that must fail | Result |
|---|---|---|---|
| B1 | the payment gate in `_start_deduction` | `test_ac4_create_deduction_with_no_payment_on_record_is_refused_and_makes_nothing` | FAILED as wanted: "ValidationError not raised" |
| B2 | the slip-taken lock (`_slip_took` returns False) | `test_ac34_once_a_submitted_slip_has_taken_the_deduction_the_record_is_locked` | FAILED as wanted: "PermissionError not raised" |
| B3 | the double-deduction check on release (Q-G) | `test_q_g_a_deduction_hr_made_by_hand_for_the_same_month_stops_the_release_and_leaves_no_file` | FAILED, but only partly for the right reason: Frappe's own duplicate check refused with its own words, so our sentence "A second one would take the money twice" was missing. The money is still protected by Frappe; our check gives the plainer message. |
| B4 | a fourth `ignore_permissions=True` insert added | `test_ac8_the_security_ceiling_for_ignore_permissions_in_advance_loans_is_three` | FAILED as wanted: 4 != 3 |
| B5 | the sidebar-attach refusal in hrms `file_has_permission` | `test_ac63_the_sidebar_attach_is_refused_on_an_old_loan_and_allowed_on_a_plain_advance` | FAILED as wanted |
| B6 | the disk cleanup after a failed release | `test_ac20_a_failure_after_the_file_is_written_leaves_no_file_row_and_no_file_on_disk` | **First run PASSED with the fix removed, so the test could not fail.** Cause: it reused the same PDF bytes as other tests, so no new bytes were written. I made it use unique bytes. Second run with the fix removed FAILED ("(50, 8) != (50, 7)", one stray file on disk); with the fix in, it passes. |

## Old modules brought to the new rule, last result on a176

| Module | Result |
|---|---|
| test_advance_rules_095 | 34 + 10 tests OK (the 44 restored) |
| test_advance_hr_payroll_095 | 21 OK |
| test_advance_na_095 | 49 OK |
| test_advance_qa_095 | 49 OK (1 expected failure) + 2 OK |
| test_advance_change_659 | 58 OK |
| test_advance_change_659_qa | 25 run, 2 errors, both "Fiscal Year ... overlapping TEST-2026-2027" raised while the test builds a fiscal year (see below) |
| test_advance_opening_174 | 62 OK |
| test_advance_opening_174_qa | 18 run, 1 error, the same Fiscal Year overlap |
| test_advance_payout_175 / _qa | 31 / 16 OK |
| test_loan_reminders_inbox_175, test_alv625_626_deduction | 10 / 8 OK |
| test_old_balances_657 / _qa | 64 / 9 OK |
| test_portal_security_010 | 45 + 5 OK |
| test_employee_documents_078, test_slice_100_documents | 21, 52 OK |

The three Fiscal Year errors come from code this slice did not change: the test site holds only fiscal years `TEST-2025-2026` and `TEST-2026-2027` (to 31 Mar 2027), and those tests need a year that runs past that, so their own "make one if missing" branch overlaps. **Inferred** that they fail the same way on `origin/dev` today (it depends on the date); I did not run them on a base checkout. **Not proven either way.**
