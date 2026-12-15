# ALV-676 - implementation notes, review-fix round

Worktree `/Users/mac/hr-app/.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`,
built on `origin/dev` (0 behind at start). Risk tier 1 (pay). Not pushed. Nothing run on dev or production.

## What changed (all rung 4, new code in the existing report; no new setting, DocType or job)

| Finding | Change | File |
|---|---|---|
| P1 flag never reaches a site | `"modified"` bumped to 2026-12-15 so `import_file_by_path` no longer skips the Report. Comment in the .py tells the next editor to bump it again. | `bank_remittance.json` |
| F1 / P2-5 names not row-filtered | `people_this_user_may_see()` runs the omission and no-IFSC lists through Frappe's own `get_filtered_data` (same columns, same row shape as the table). Headline says "N more people are affected but are outside the employees you may see". The list is not cut to a bare count. | `bank_remittance.py` |
| P2-1 "run again" cannot work | Bank-details wording now says a slip keeps the details it was made with, and to create the slip again from the Payroll Entry (delete a draft / cancel a submitted one first). Pull behaviour untouched. | `bank_remittance.py` |
| P2-2 counts slips | Headline and per-reason counts are distinct people; each person named once per box. From Date now defaults to one month ago. To Date left empty on purpose (open ended), because the To filter is exclusive and a default of today would drop today's run (m7, pre-existing, not fixed). | `.py`, `.js` |
| P2-3 cancelled / withheld | Cancelled slips are skipped (never in the file anyway, so the file is unchanged). Withheld has its own reason and wording ("withheld on purpose") with no instruction to submit. | `.py` |
| P2-4 nothing matched | Zero slips returns a message naming the dates, the empty Payroll Entry and the Payment Account not being of type Bank. | `.py` |

Subtract pass, deleted: the `count` parameter of `block()`; the `NO_IFSC` constant (heading inlined); the second
`has_column` call (one `has_ifsc` variable). Also the `get_emp_bank_ifsc_code` call is now skipped when there are no slips.
The alv-664 document was left alone.

Lint: pinned ruff 0.6.9, `ruff check` and `ruff format --check` on the report directory: clean. (The 5 earlier errors were UP030/UP032.)

## Tests
`bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_bank_remittance_676` in `a104t-bench`: **37 tests, OK** (30 before, 7 new).
Break-tested after committing, each fails for its own reason and passes again once restored:
- old 2020 `modified` in the JSON -> `test_migrate_switches_the_flag_on_for_a_site_that_has_the_old_row` fails
- permission filter removed -> `test_a_user_limited_by_permissions_is_not_named_people_the_table_hides` fails
- cancelled skip removed -> `test_a_cancelled_slip_is_not_a_missed_person_...` fails
Only this file was run. Not the full suite.

### Could P1 be tested honestly? Yes, for the upgrade path.
The new test sets the site's Report row back to the 2020 timestamp with the flag at 0, runs `import_file_by_path(path, force=False)` (what `bench migrate` calls), and reads the DB row. It rolls back afterwards. The old file-reading test cannot see this. Limit: it proves the file will be imported over a stale row, not that a given real site holds exactly that stale row (only the local ppj site was read, by the reviewer). `prepared_report` is still in Frappe's ignore list, so a site that has ALREADY tripped to `prepared_report = 1` is not reset by this; DevOps OPS-1's per-site read is still needed.

## Not proven / not fixed
- The F1 filter is tested with a stand-in for `get_filtered_data` plus the real function running as Administrator (which has no restrictions). **No test ran a real restricted user with a real Employee User Permission.** Inferred: the table's `employee_name` cell is "ID: Name", not an Employee id, so an Employee-type permission probably matches no row. The names then are withheld exactly as the table rows are (fail closed). Same behaviour as the table, by construction; not checked on a real user.
- The re-create route in the bank-details wording (delete draft / cancel submitted, then create again from the Payroll Entry) is inferred from reading `salary_slip.py` and `check_existing`, not run end to end.
- A cancelled slip with NO replacement now says nothing for that person. Judged correct (a cancelled run is a decision), but it is a choice.
- Pre-existing, left alone: exclusive date bounds (m7), `ifsc_codes_map[slip.employee]` crash on a deleted Employee (m8), `Paid` kept in the status list.
- Rebase onto current `origin/dev` is still owed before any push; the brief says 0 behind, the review found 36 behind earlier.
