# ALV-659: implementation notes (pieces A and B)

**Built in:** worktree `/Users/mac/hr-app/.claude/worktrees/alv-659`, branch `slice/alv-659-change-emi`, on origin/dev `29a808166`. Nothing was pushed or deployed. **Tier 1** (money, who may change what).
**Test stack:** `alv659-bench`, `alv659-db`, `alv659-redis` on network `alv659net` (10.212.58.0/24), site `test_site`, with the worktree bind-mounted. Stopped at the end, not deleted.

## What was built, file by file

| File | What | Mechanism, and why |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/advance_change.py` (new) | `preview` and `change`: role, note, slip, leaver and "nothing left" checks; the split; one savepoint that disables the old row, makes the new rows and points the request; the bell notice | **New code.** Config cannot change a submitted schedule. Its own module so ALV-657's edits to `advance_loans.py` rebase cleanly. |
| `advance_loans.py` | `_loan_row` and `_opening_row` read the months paid before the change and a different last month; two hidden fields (`alvoraa_final_emi`, `alvoraa_emi_changed_on`) in `FIELDS` and `SERVER_FIELDS`; `page()` sends `changed`, `changed_on`, `paid_before`, `final_emi`; `is_notice_text` and `is_employee_notice` know the new notice; `_start_deduction` refuses after a changed deduction was cancelled | **Extend.** One working-out for every reader, as the assessment asked. |
| `advance_opening.py` | `_assess` and `_owed_rows` read the new field; the owed list no longer drops a loan in its odd last month (To date can be one month before the last month) | **Extend.** 3 lines. |
| `hr_api.py` | `preview_monthly_amount`, `change_monthly_amount` (POST, rate limited, no role check here: the server module does it) | **Extend.** Same shape as `create_advance_deduction`. |
| `hooks.py` | `doctype_js` for Additional Salary, and a list for Employee Advance | One line each. |
| `public/js/change_monthly_amount.js` (new), `employee_advance_loans.js` | The "Change monthly amount" button and dialog. Preview shows what is owed and the new schedule before saving | The button only shows the server's answer. |
| `public/js/ess/portal.js` | The employee's card for a changed schedule: 2 of 10, new EMI, new last month, only months from the change listed, the odd last month, no old "Why" working | **Extend.** |
| `tests/test_advance_change_659.py` (36 tests), `tests/portal_advance_change_659_test.js` (20 checks) | The proof | |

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
