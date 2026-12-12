# ALV-659: implementation notes (pieces A and B)

**Built in:** worktree `/Users/mac/hr-app/.claude/worktrees/alv-659`, branch `slice/alv-659-change-emi`, on origin/dev `29a808166`. Nothing was pushed or deployed. **Tier 1** (money, who may change what).
**Test stack:** `alv659-bench`, `alv659-db`, `alv659-redis` on network `alv659net` (10.212.58.0/24), site `test_site`, with the worktree bind-mounted. Stopped at the end, not deleted.

## What was built, file by file

| File | What | Mechanism, and why |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/advance_change.py` (new) | `preview` and `change`: role, note, slip, leaver and "nothing left" checks; the split; one savepoint that disables the old row, makes the new rows and points the request; the bell notice | **New code.** Config cannot change a submitted schedule. Its own module so ALV-657's edits to `advance_loans.py` rebase cleanly. |
| `advance_loans.py` | `hr_home_rows` waits for the odd last month before it says "give the documents back" (the Desk button does the same in `employee_advance_loans.js`); `_loan_row` and `_opening_row` read the months paid before the change and a different last month; two hidden fields (`alvoraa_final_emi`, `alvoraa_emi_changed_on`) in `FIELDS` and `SERVER_FIELDS`; `page()` sends `changed`, `changed_on`, `paid_before`, `final_emi`; `is_notice_text` and `is_employee_notice` know the new notice; `_start_deduction` refuses after a changed deduction was cancelled | **Extend.** One working-out for every reader, as the assessment asked. |
| `advance_opening.py` | `_assess` and `_owed_rows` read the new field; the owed list no longer drops a loan in its odd last month (To date can be one month before the last month) | **Extend.** 3 lines. |
| `hr_api.py` | `preview_monthly_amount`, `change_monthly_amount` (POST, rate limited, no role check here: the server module does it) | **Extend.** Same shape as `create_advance_deduction`. |
| `hooks.py` | `doctype_js` for Additional Salary, and a list for Employee Advance | One line each. |
| `public/js/change_monthly_amount.js` (new), `employee_advance_loans.js` | The "Change monthly amount" button and dialog. Preview shows what is owed and the new schedule before saving | The button only shows the server's answer. |
| `public/js/ess/portal.js` | The employee's card for a changed schedule: 2 of 10, new EMI, new last month, only months from the change listed, the odd last month, no old "Why" working | **Extend.** |
| `tests/test_advance_change_659.py` (37 tests), `tests/portal_advance_change_659_test.js` (20 checks) | The proof | |

**Reuse of slice 174's "months paid before":** `alvoraa_open_paid` now also holds the months paid at the old amount, for a portal request. Two hidden fields were still needed: `alvoraa_final_emi` (the last month's amount when the split is uneven) and `alvoraa_emi_changed_on` (a loan changed before any month was paid has `open_paid` 0 and looks unchanged; the card and the Create-deduction guard need the marker). Both are in `SERVER_FIELDS`, so no REST or Desk save can set them.

## The rules, as built

- **Who:** an HR Manager of the company (`_is_hr_for`), not for their own loan. Refused with a security-log line (rule `ALV-659`, via `access.refuse`). The button is only a convenience.
- **Note:** required, up to 140 letters ("who in management agreed, and the date"). Written as a comment on the old row, the new rows and the request, with the user, the date, what was owed and the new schedule. The request's link change also leaves a Version row.
- **Numbers:** what is still owed stays the same (no new interest). Months typed: EMI rounded up, last month smaller. Amount typed: whole months, the rest in one more month. Even split: one recurring row. Uneven: a recurring row and a one-time row in the month after it ends. 1 to 120 months.
- **Start:** next month by default, or this month. This month is refused when a submitted slip covers it. Next month with this month's slip made: this month counts as paid. Next month with this month's slip not made: this month's amount is spread into the new months (the dialog says so).
- **Refused with a plain message:** a finished or switched-off row; a one-time row; a row a request owns (names the request); an earning; a leaver, and a schedule that ends after the relieving date.
- **One transaction:** a savepoint rolls back all rows if any step fails.
- **Bell:** one notice to the employee only, "Your monthly amount is now ₹2,588, ending in Nov 2027.", sent after commit.

## Acceptance (the assessment and the brief)

| Item | How it is met | Test |
|---|---|---|
| Worked example (Ravi) | 2,588 a month, "2 of 10", open until the new end, owed list 20,704 | `TestWorkedExample.test_ravi_...` |
| Uneven remainder; amount up | one-time last-month row | `TestSplit` (4 tests) |
| This month allowed / refused with a slip | | `TestStartMonth` (4 tests) |
| Non-HR, no note, finished, disabled | | `TestRefusals` |
| Piece A on Loss Recovery, plain Loan EMI row, owned row refused | | `TestPieceA` (7 tests) |
| 174 old loan | paid months kept, owed list reads it | `TestOldLoan174` |
| Portal advance spread over months | recurring Advance Recovery row | `TestPortalAdvance` |
| Bell notice | text, recipient, bell recognises it | `test_the_bell_notice_...` |
| Rollback | request update fails, or the closing row fails | `TestAllOrNothing` |
| 095 rules | cancel lets go; no amend; Create deduction guard; slip and report read the same rows | `TestTheRulesOf095StillHold` |
| Card | 20 DOM checks | `portal_advance_change_659_test.js` |

## NFR re-assessment (against the code written)

See `00-impact-analysis.md` for the proposal; the built code matches it. Performance neutral (a change makes 2 to 4 saves; pages gain no query). Security improves (role, own-record rule, refusals logged, new fields server-only). Reliability improves (savepoint). Data integrity improves (one schedule for every reader). Privacy: no name, amount or note in a log line (the log line holds the doctype and document name); the notice carries the amount on purpose.

## Decisions the user should know

1. **A slip for the start month is a hard refusal**, not the ALV-625 "go on anyway" warning. Going on would still take the old EMI that month and then also count the month as unpaid. Easy to switch if the user wants the warning.
2. **The notice carries an amount.** Every other 095 notice deliberately carries none (the code comment says so). The brief gave the wording, so it follows the brief. It goes only to the employee.
3. **This month's slip not made yet and "next month" chosen:** this month's amount is not taken (the old row is off) and is spread into the new months. A refusal would have forced HR to pick "this month".
4. **The closing row is found by position:** a live one-time row of the same person and component, paid in the month after the recurring row ends. If HR made an unrelated one there by hand, it is counted as the closing row and switched off with the rest. The dialog and the comment show it. Not built: a marker on the row.

## Not done, and known gaps

- **"No pending import batch owns the row" (ALV-657).** The field does not exist on this tree. Add one line to `_schedule` when ALV-657 lands. Label: **temporary debt**.
- **Desk dialog not opened in a browser.** The server calls are tested; the JS passed `node --check` only. **Not checked.**
- **Cancelling the new row** leaves the request without a deduction and Create deduction refuses with "ask the Alvora team". **Acceptable simplification**: the fix is to cancel, then make rows by hand.
- **Employee Advance `return_amount`** (hrms) keeps the amount of a portal advance's old one-time row after it is switched off. This is how the old row already behaved. Not changed. **Not checked** whether Full and Final reads it.
- **The 120-month cap** is a typing guard, not a rule from the user. **Intentional trade-off.**
- Piece C (the employee asks in the portal) is not built, as decided (D5).

## What else moved while I worked

I fetched origin/dev at the start (nothing new) and again before the end. Ten Slice 175 Option A commits came in (`c7458e300` and nine before it: HR's loan reminders on the Home list, `inbox_api.py`, `portal.js`, `advance_loans.hr_home_rows`, tests, docs). I read the `advance_loans.py` diff: it changes `hr_home_rows` only. `git rebase origin/dev` had no conflict. That change did not break mine, and it is why `hr_home_rows` is the one extra reader I fixed (the "give back the documents" reminder fired one month early for an uneven schedule). The ALV-657 branch was not touched and not read: expect a small rebase in `advance_loans.py` (`FIELDS`, `SERVER_FIELDS`) and `advance_opening.py` (`_assess` field list, `_owed_rows`).

## Tests run (real output, in the worktree's own stack, site `test_site`)

| Module | Result |
|---|---|
| `test_advance_change_659` (new) | 37 tests, OK (last run after the rebase) |
| `test_advance_hr_payroll_095` | 23 OK |
| `test_advance_rules_095` | 34 + 10 OK when run alone. **In one earlier chained run `test_ac17_nobody_to_approve_means_nobody_can_send` failed once; it passes alone with my code and on the base code, so it depends on what ran before it on the site (inferred, not traced).** |
| `test_advance_opening_174` | 62 tests, 1 failure: `test_ac_16_a_clean_file_is_saved_as_invisible_drafts_and_nothing_else`. **It fails the same way on origin/dev code (I put the base `advance_loans.py` and `advance_opening.py` back and ran it): proven, not caused by this change.** The reason in the output: the batch number has 4 digits (`OB-2026-12-1104`) and the test wants 3, so it comes from the site's data, not from this change. |
| `test_advance_payout_175` | 49 OK (48 before the rebase brought one more) |
| `test_loan_reminders_inbox_175` (came in with the rebase) | 10 OK |
| `test_advance_access_095` 27, `test_advance_na_095` 49, `test_advance_qa_095` 2, `test_advance_opening_174_qa` 18, `test_advance_payout_175_qa` 17 | OK (run before the rebase and the last small change) |
| DOM: `portal_advance_change_659_test.js` 20, `_opening_174_` 36, `_095_` 155, `_payout_175_` 51, `portal_loan_reminders_175_test.js` 17 | all pass (`node_modules` symlinked, removed after) |
| `check_app_integrity.py`, `check_api_paths.py` | OK |

## Break tests (each undone, the named test watched to fail, then restored)

All 20 failed in the named test, then the file was put back (`git diff` clean after each):
B1 months paid before ignored (Ravi test) · B2 odd last month dropped from "owed" · B3 split never makes a last-month row · B4 slip for the start month does not refuse · B5 no role check · B6 note not required · B7 no rollback (both all-or-nothing tests) · B8 bell does not know the notice · B9 a row a request owns is changed alone · B10 Create deduction after a change not stopped · B11 new fields not server-only · B12 owed list ignores the last-month amount · B13 owed list drops a loan after the recurring row ends · B14 one-time advance month counted over on day 1 · B15 relieving date not checked · B16 page does not say "changed" · B17 own loan not refused · B18 second change misses the closing row · B19 this month's slip not counted as paid · B20 documents reminder ignores the odd last month. The card DOM test was also broken once (`shifted` limited to old loans): 4 checks failed, then it was restored.
Failing for the named test is proven. That each failed for the exact reason in the test's own words was read for B20 only (the assertion text); the rest are **inferred** from the test names and what was broken.

## Still unproven or unbuilt

- The Desk dialog was never opened in a browser. **Not checked.**
- Production-sized data and the heaviest call were not measured. A change does 2 to 4 document saves; nothing was timed.
- The plan asks HR for months OR amount only; a typed amount with a decimal is refused ("whole number of rupees").

## Fix round 1 (after the independent test, 12 Dec)

| Defect | Fix | Proof |
|---|---|---|
| D1 (P1): a DRAFT slip for this month keeps the old EMI, and the new schedule collected that month again (₹25,880 against ₹20,704) | `_plan` refuses while any draft slip of the person overlaps this month or the start month: "A draft salary slip for December 2026 exists for Ramesh (…). Submit it or delete it first, then change the amount. Nothing was changed." Preview shares `_plan`, so it refuses the same way. The draft is never deleted. | `TestDraftSlip` (2 tests): change and preview both refused, old row still on; a draft for LAST month does not stop it. Seen red before the fix (change went through), green after. The tester's red test now ends in the refusal and passes. |
| D2 (P3): the closing-row rollback test failed the first row, not the closing row | Rewritten: `Document.submit` fails only for the one-time row, and it asserts the recurring row WAS submitted first, then is gone | passes; the `len(submitted) == 1` check fails if the wrong row is targeted |
| D3 (P4): "Choose N months or fewer" was wrong on small balances | Message now says the count does not work and to choose fewer months or type an amount; no number | `test_a_month_count_that_does_not_work_...` seen red on the old text |
| D4 (P4): "nan" / "inf" gave a raw Python error | `math.isfinite` check before `is_whole`; plain refusal | `test_nan_and_inf_...` seen red (`ValueError: cannot convert float NaN`) |
| D5 (P4): stale comment on `_notice` ("never carry an amount") | Comment now names the one exception | no code change |
| `test_ac17` order-dependence | Disables every user in `approvers_for(COMPANY_A)`, not two named ones (test-only) | passes. Not re-broken with a third approver: the tester proved the old form fails then. |

One tester test changed: `test_a_draft_a_cancelled_or_somebody_elses_slip_does_not_block_this_month` asserted that a draft does not block. It is now cancelled and other-person slips only, since a draft blocks by design.

Left as they are, for the user: O1 (13 to 120 months allowed above the company maximum), O2, O3.

**Counts after the fixes:** `test_advance_change_659` 41 OK; `test_advance_change_659_qa` 25 OK (the tester's red D1 test is green); `test_advance_rules_095` 34 and 10 OK (test_ac17 passed); `test_advance_na_095` 49 OK.
