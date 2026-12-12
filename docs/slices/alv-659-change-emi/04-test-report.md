# ALV-659 test report (pieces A and B): change the monthly amount

> **Note (12 Dec 2026):** this report describes the code at `cdc26233a` (before the rebase and the later fix rounds). Later counts and what changed are in `03-implementation-notes.md` (Fix rounds 1 to 4 and the N1, F8 and X1 section).

**Tier 1** (money, who may change what). Tested by the independent test engineer, 12 Dec 2026.
**Where:** worktree `/Users/mac/hr-app/.claude/worktrees/alv-659`, branch `slice/alv-659-change-emi`, code at `cdc26233a` (rebased on origin/dev `c7458e300`). **Stack:** the engineer's own `alv659-bench`, `alv659-db`, `alv659-redis`, site `test_site`. Its schema came from this branch's code (the worktree is bind-mounted). Nothing was pushed or deployed. The shared bench and checkout were not touched. No `04-` spec files, `01c` or `07` exist for this slice, so the contract is `00-assessment.md` and the brief. There are no SEC, PRIV or OPS items to trace.

## Verdict: **FAIL** until one money defect is fixed (D1)

**D1 is a real double deduction.** HR changes a loan "from next month" while this month's salary slip is only a draft. The draft keeps the old ₹5,176, and the new schedule also collects that month's ₹5,176 again. The employee pays ₹25,880 against ₹20,704 owed. Everything else the engineer built held up under attack. One test of mine is therefore **red on purpose**. It is the repro and becomes the fix's proof.

## Counts (all run by me, today, on `test_site`)

| Module | Result |
|---|---|
| `test_advance_change_659` (engineer) | 37 run, **37 OK** (twice: before my work and at the end) |
| `test_advance_change_659_qa` (mine, new, committed `4e6738acd`, then 2 tests removed) | 25 run, **24 OK, 1 FAIL** (the D1 repro) |
| `test_advance_hr_payroll_095` | 23 OK |
| `test_advance_payout_175` | 49 OK |
| `test_loan_reminders_inbox_175` | 10 OK |
| `test_advance_access_095` | 27 OK |
| `test_advance_na_095` | 49 OK |
| `test_advance_qa_095` | two summaries: 49 OK (expected failures=1; it imports the na tests) and 2 OK |
| `test_advance_rules_095` | two summaries: 34 OK and 10 OK (**test_ac17 passed**) |
| `test_advance_opening_174` | 62 run, **1 FAIL**: `test_ac_16_...` (see below) |
| `test_advance_opening_174_qa` | 18 OK |
| `test_advance_payout_175_qa` | 17 OK |
| `scripts/check_app_integrity.py` | OK, 1,200 checks. The doctype-shadowing sub-check was skipped (it needs a bench path on the host). |

**test_ac_16 (174):** it fails with `Regex didn't match '^OB-\d{4}-\d{2}-\d{3}$' ... 'OB-2026-12-1149'`. The batch number has four digits. That is site data and has nothing to do with this change. Same failure the engineer reported. **Inferred** from the output text. I did not re-run it on base code.

**Not run:** the Node DOM tests (`portal_advance_change_659_test.js` and the others), the full suite, the Desk dialog in a browser, any timing or volume measurement, and any real HTTP request. I called the whitelisted functions in-process, as the signed-in user.

## The worked example (Ravi) — proven
The engineer's `TestWorkedExample` passed, twice. My own check ran it through a **real hrms Salary Slip**:
- Today the slip takes ₹5,176 (control).
- After the change, this month's slip takes nothing (old row off, new row not started).
- Next month's slip takes ₹2,958 for 6 months, then ₹2,956 for month 7, then nothing. This was the 7-month uneven case. The pay report gives the same figures and they add to ₹20,704.
- That is `test_a_real_salary_slip_takes_the_new_amounts_and_nothing_else`. The engineer's own tests never built a slip. They write a Salary Slip row straight into the table.

## What was asked, and what proves it

| Your list | Test (mine unless marked) | Result | Break test |
|---|---|---|---|
| Only HR Manager can change; HR User, Loan Approver alone, borrower, colleague, other company's employee, **HR Manager of another company**, System Manager without HR Manager, the borrower's manager are refused **at the whitelisted API, both doors, change and preview**; **database compared before and after** | `test_every_wrong_caller_is_refused_on_both_doors_and_nothing_in_the_database_moves` | pass | B1 |
| Nonexistent name and other-company name refused | `test_a_name_that_does_not_exist_and_a_name_in_another_company_are_both_refused` | pass | B1 |
| Role taken away mid-flow | `test_a_role_taken_away_midway_stops_the_second_call` | pass | B1 |
| POST only, form strings ("8") | `test_both_calls_are_post_only`, `test_the_right_person_changes_it_through_the_api_with_form_strings` | pass | B21, B20 |
| Failure mid-change leaves old row on, no new row, no comment, no history, no bell | `TestAllOrNothingEverywhere` (2 tests): fails at the first and the second row's insert and submit, and at the request update, for a request and a plain row; database equal each time; the same press then works | pass | B3 |
| Uneven split, every rupee | `test_the_split_adds_up_to_the_rupee_for_every_balance_and_number_of_months` (16 balances x 120 month counts, plus 8 amounts) and `test_every_month_count_to_24_...` | pass | B4 |
| Slip for the start month refused; next month folds a slip-less month in | engineer's `TestStartMonth`, plus mine for a plain row, a draft/cancelled/other person's slip, and a slip cycle across two months | pass | B9, B15a, B15b |
| Downstream: loan page, one-loan rule, owed-today, leaver balance, documents reminder | engineer's tests, plus mine: leaver after a change; old loan with uneven split (page, last month, owed list) | pass | B11, B17 |
| Twice in a row | `test_changing_twice_in_a_row_...`, `test_a_second_change_two_months_later_...` | pass | B8, B9 |
| Nothing paid yet; loan not started yet | `test_nothing_paid_yet_...`, `test_a_loan_whose_first_month_has_not_come_...` | pass | B7 |
| Amount 0 / negative / bigger than balance; months 0 / negative / 121 | `test_zero_negative_and_too_big_numbers` | pass | B16 |
| Months above the company max | `test_more_months_than_the_company_allows_...` | pass, **records** that 13 to 120 is accepted (see O1) | B22 |
| Bell: only the employee, exact words; none for a plain deduction | `TestTheBell` (2 tests) | pass | B10, B23 |
| Two managers at once | `test_the_second_of_two_simultaneous_presses_...` (two real database connections, the second already holding its view of the data) | pass | B12 |
| **Draft slip must not be collected twice** | `test_a_draft_slip_made_before_the_change_never_makes_the_person_pay_this_months_emi_twice` | **FAIL, correctly** | red now with the right message |

## Break tests: every one watched (committed first, edit made, test run, file restored; `git status` clean after)
23 runs over 17 breaks. **Every one failed in the named test**, for a reason matching the break:
- B1 role check off: `PermissionError not raised : HR User`
- B3 rollback off: database differs from before
- B4 off by one rupee: `2 != 1 : (1, 2)` and `20705 != 20704`
- B5 new row +1: `2959 != 2958` in the real slip
- B7 paid counted +1: `(1, ...) != (0, ...)`
- B8 last-month row never found: refused with "last-month deduction could not be found" (the second change stops on its own guard, so it errors instead of the neat assertion; still the right area)
- B9 slip never counted: `(4, 15528) != (5, 12940)` and `(2, 12000) != (3, 9000)`
- B10 bell to HR: the notice went to the HR user
- B11 paid-before ignored: `(2, ...) != (4, ...)`
- B15a draft slip blocks: "already submitted (A659QA-DRAFT)"
- B15b slip overlap narrowed: `ValidationError not raised`
- B16 months range off: a different, later message, so the range text is gone
- B17 old loan months-left -1: `(1372,...) != (1715,...)`
- B20 strings not converted: `TypeError`
- B21 POST-only off: allowed methods `GET, POST, PUT, DELETE`
- B22 cap 12: "must be from 1 to 12"
- B23 plain row rings the bell: `1 != 0`
- **B12 (double press) needed two breaks.** Switching off only the stale-copy guard left the second guard standing. Switching off both gave two live schedules: `['...02877','...02878'] != ['...02877']`.

**Not break-tested:** `test_the_right_person...` was covered by B20 only. The "bad start month" and "borrower with no login" tests could not be made to fail, so I **deleted** them (subtract pass). Nothing else was removed. The paid=-1 test shares break B7 with the nothing-paid test.

## Defects

**D1. P1, blocks release. A draft slip makes a change collect one EMI twice.** `advance_change.py:175-176` counts only submitted slips (`docstatus: 1`), and `:203` (`rolled`) then adds this month's EMI to the balance spread over the new months. A draft slip for this month still holds the old EMI. I proved, in a throw-away test, that opening and saving it, and even submitting it, **keeps ₹5,176** (hrms does not re-read the deductions). Reproduce: `bench --site test_site run-tests --module alvoraa_portal.tests.test_advance_change_659_qa --test test_a_draft_slip_made_before_the_change_never_makes_the_person_pay_this_months_emi_twice`. Message: `25880.0 != 20704 : the draft slip takes 5176.0 this month and the new schedule collects 20704.0 more`. Proven. **Inferred, not run:** a company with a payroll rule set is protected, because `check_slip_matches_report` refuses a submit that differs from the report. Any other company is not. Fix options for the engineer: refuse when a draft slip for this month holds that deduction, or count a draft as made. The test accepts a refusal, a draft cleared to 0, or a counted month.

**D2. P3. The engineer's "closing row fails" test does not fail the closing row.** `tests/test_advance_change_659.py:495`. It counts `new_doc("Additional Salary")` calls, and the second call is the blank dict Frappe asks for while it writes a Version. The failure lands at `advance_change.py:274` (`new.submit()`, the **first** row). Proven by printing the traceback. The test still proves a rollback after a first row, but not what its name says. My `TestAllOrNothingEverywhere` skips those dict calls and covers the real closing row.

**D3. P4. A small balance can give wrong advice.** `advance_change.py:50-52`. The EMI is rounded up, so a long term is refused on a small balance: `75 months is too many for ₹5,176 still owed. Choose 5176 months or fewer.` (75 is already fewer). Balances of ₹20,000 and more never hit this within 120 months (the grid proves it).

**D4. P4. Hand-made API call with amount `"nan"` or `"inf"`** gives a raw Python error, not a plain sentence (`advance_change.py:167`, `is_whole`). Nothing is written (database compared). The dialog cannot send it.

**D5. P4. Stale comment.** `advance_loans.py:1017` still says the notices "never carry an amount". The new one does, on purpose.

## For the user to decide
- **O1. Months above the company's maximum.** A change accepts 13 to 120 months even when the company's "Loan maximum months" is 12. The spec (D3, "any number of months from 1 up") allows it, and the test pins it. Confirm it is intended.
- **O2. The closing row is found by position.** Any live one-time row of the same person and component in the month after the schedule ends is counted as the loan's closing row and switched off, **including a plain Loss Recovery row HR made by hand** (piece A). This is the engineer's decision 4, noted in the implementation notes. **Not tested for a hand-made row.**
- **O3. Double press is safe by luck, in two places.** The lock is taken first, but the read after it is a stale copy (database default is REPEATABLE-READ, proven with `select @@tx_isolation`). What stops the second press is the stale-copy check when the old row is saved, then hrms's overlap check. Both work. It would be safer to read after the lock. **Label: proven for one interleaving.**

## test_ac17 in `test_advance_rules_095`: is it order-dependent?
- **Could not reproduce.** It passed alone, after each of the 9 neighbour modules, and inside the full `rules_095` run (chain in your order).
- **What it needs:** it disables the two Loan Approvers `la` and `la2`, then expects "has not named anyone to approve". That holds **only if no other enabled Loan Approver for company A exists**.
- **Mechanism proven:** I added one extra enabled Loan Approver with a company A permission, and ran only ac17. It failed with `ValidationError not raised`, exactly the engineer's symptom. I removed the user and it passed again.
- **Likely source (inferred, not traced):** `test_advance_access_095` makes approvers with a company A permission (`la_noemp`, `la_narrow`, `la_warm`, `la_edit`). The `la_noemp` test's cleanup deletes its permission row **without a commit**. If anything commits between its insert and its cleanup, the row survives for the next module.
- **Side finding:** after `test_advance_opening_174`, `la` and `la2` were no longer approvers for company A at all. The state at module boundaries is not stable.
- **Suggested fix (in 095's test, not mine):** disable every user in `al.approvers_for(company)`, not just two named ones.

## Extra cases beyond your list
Real hrms slip run; every failure point; a 16-balance arithmetic grid; stale-view double press; HR Manager of another company; role revoked mid-flow; old loan with uneven split; a slip cycle crossing two months.

## What is deliberately not automated
- **Desk dialog** (the button, the preview wording): not opened in a browser by anyone. A person should walk it on Desk as HR Manager.
- **Real HTTP:** rate limits (60 changes an hour), CSRF and the `POST` rule at the HTTP layer. I asserted only the method list.
- **"Bell sent after commit":** in tests it is sent at once. The after-commit behaviour is read from code only.
- **Performance and volume:** none measured.

## Test debt I leave behind
- `a095.hrb@example.com` (Pooja, an HR Manager of the other company) stays on the site as committed fixture data, like the shared fixture's other people. The real-slip tests create and then remove a Holiday List Assignment and a Fiscal Year. **The shared fixture has neither on a fresh site**, and a real tenant has both. Any later test that builds a real slip needs the same.
- The 25-test QA module takes about 3.5 minutes (each loan fixture is slow).

## Subtract pass
Removed two of my own tests (bad start text; borrower with no login) because they could not fail. Nothing else could go.

## State at the end
Break edits were all restored (`git status` clean after each). The `alv659-*` containers were stopped, not deleted.
