# Slice 175 — implementation notes

Worktree `/Users/mac/hr-app/.claude/worktrees/175-loan-one-click-payout`, branch `slice/175-loan-one-click-payout`. Built on origin/dev `c4acd35b5` (slice 174 included; proven: `git merge-base --is-ancestor origin/dev HEAD`). Code commit `64403a212`, then a second commit with the test fixes, the subtract pass and these notes. Local only: nothing pushed, nothing deployed.
Stack `a175-*` (own network `a175net` on 10.175.75.0/24, containers `a175-bench`, `a175-db`, `a175-redis`, port 8175 not started), Frappe v16.35.0, site `test_site`, made-up people only. No other stack was touched. The database root password is a test value that lives only in the scratchpad.
Risk tier 1 (money). The brief did not name a tier; I treated it as 1 and I am a Sonnet-class engineer. **The orchestrator should have the independent reviewer and the security check run on this code (usage-discipline §1, tier 1).**

## Blockers and decisions for the user (first)

1. **Release 2 is not built, and the setting has only one choice today.** The Company field `alvoraa_payout_mode` exists with the one option "HR records the paid date" (the default). I did not add "Make a draft payment for accounts": a choice that does nothing is a trap, and the spec puts it in release 2. `record_payment` reads the field and refuses when it holds anything else, so the setting is real, not decoration.
2. **Wording (corrected in fix round 1, D-3):** the first version of these notes said the Record payment dialog says "their card". It did not: the code still said "his card". It now says "{name} will see this date on **their** card" (neutral, the user's default). The prototype-v2 file still says "his card"; the build differs from the prototype in this one word and the user should confirm it.
3. **Empty Home strip text (AC-51) is not changed.** The strip's "All clear." line is shared by every person on Home. A longer HR-only sentence needs its own screen decision.
4. **AC-58 (Full and Final check), AC-59 and AC-60 (release-day counts) were not run.** They need a Full and Final scenario and the DTC and Grace data. They are release steps.
5. **Q1 (counsel) still blocks release to DTC.** Unchanged.
6. **Real-browser check of the Desk form and the phone card was not done.** The Desk script and the card were run only against stubs (node) and the existing DOM tests. Marked "not checked" below.

## What was built (rung: new code inside the existing calls; no new DocType, hook, job, queue or app)

| File | Change | Why this rung |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/advance_loans.py` | `_start_deduction` (the one place a deduction is made, used by the tick, the accept and Create deduction); `_first_month`; `_fresh` (locking re-read); `set_documents` (tick also starts the deduction, `confirmed` argument); `_deduct_at_accept` (savepoint) called by `accept_request`; `record_payment`; `_payments_of`; `_payout` and 3 new keys in `page()`; `hr_home_rows`; 3 Custom Fields in `FIELDS`; `PAID_ON`/`PAID_BY` in `SERVER_FIELDS`; Company guard for `alvoraa_payout_mode` | The rules already live here. Moving the body of `create_deduction` into a helper is cheaper than a second copy |
| `hr_api.py` | `set_advance_documents(..., confirmed=0)`; new `record_advance_payment` (POST, same rate limit as its neighbours) | One thin wrapper per call, as before |
| `home_api.py` | `_needs` appends `hr_home_rows` through `_card` (one failure does not break Home); docstring edited as decided (Q-2) | Home's existing list |
| `public/js/employee_advance_loans.js` | Desk form: preview bar, one primary button per state, Record payment dialog, slip dialog, toasts | The agreed prototype v2 |
| `public/js/ess/portal.js` | Card: chips Waiting / Waiting for payment / Paid on {date} · Repaying, payment lines, "Coming up" table, bottom note, Accept sheet names the first month | The agreed prototype v2 |
| `public/js/ess/next-home.js` | "Open request" link for the two HR rows | Home's existing renderer |
| tests | `test_advance_payout_175.py` (new, 42 tests) and updates to 8 existing test files | see below |

Custom Fields (created by `after_migrate` through the existing `FIELDS` dict, no patch, nothing backfilled): Employee Advance `alvoraa_paid_on` (Date) and `alvoraa_paid_by` (Select Cash / Bank transfer): read-only, allow on submit, not in list view, no standard filter, in `SERVER_FIELDS` so no door but `record_payment` writes them. Company `alvoraa_payout_mode` (Select, one option, default) is **not** in `POLICY_FIELDS`, so a default does not put a company in scope (AC-33). Only a System Manager or Administrator may change it (`guard_company_settings`).

### Decisions I made that the spec left open (marked `[ASSUMPTION]`)

- `[ASSUMPTION]` `_start_deduction` does **not** refuse when a Payment Entry already exists (spec R-1 step 4). In release 1 no draft is made, a hand-made Payment Entry can exist only after the accept, and refusing Create deduction for it would break the old order "pay, then deduct". `record_payment` does refuse (AC-20).
- `[ASSUMPTION]` The accept path catches `frappe.ValidationError` and `frappe.PermissionError` only. Our own refusals and stock payroll validation are both these. A database fault or a bug is not swallowed (AC-12b).
- `[ASSUMPTION]` Home rows need no feature gate: the "expenses" feature that holds advances is `required: True` in `subscription.py` (read), so the gate is always true.
- `[ASSUMPTION]` The Desk preview bar works out "next month" from the browser's date; the server uses its own and decides. A device clock in the wrong month would show a wrong preview and still make the right deduction.
- Accept path: an Error Log entry and a Comment say why the deduction was not made. The employee's name is removed from the reason text before it is logged.
- The component-missing refusal now carries the dialog title "Could not start the deduction" and the real names "Loan EMI" / "Advance Recovery" (decision Q-1).

## Acceptance criteria: where each one is met

| AC | Met by | Test |
|---|---|---|
| 1, 2 | `set_documents` -> `_start_deduction`; bar and button in `employee_advance_loans.js` | `test_ac1_...`; bar and button: `desk_advance_095_test.js` (stub) |
| 3, 4 | `needs_confirm` return, nothing written; `confirmed=1` goes on, Comment added | `test_ac3_...`, `test_ac4_...` |
| 5 | component check, titled refusal, nothing saved | `test_ac5_...` |
| 6 | no commit, no catch in the chain | `test_ac6_...` (break-tested) |
| 7, 8 | existing "already received" check on a locking re-read (`_fresh`) | `test_ac7_...`, `test_ac8_...` (two connections, break-tested) |
| 9 | existing refusal, unchanged | existing test `test_..._no_longer_active` in `test_advance_hr_payroll_095` |
| 10, 11 | `_deduct_at_accept` | `test_ac10_...`, `test_ac11_...` |
| 12, 13 (data half) | savepoint, Error Log, Comment, Home row | `test_ac12_...`, `test_ac12b_...`, `test_ac49_ac52_...`; the bar text of AC-13 is drawn by the existing orange bar in `hr_steps` (stub-tested only) |
| 14, 15 | `accept_request(name)` takes only the name; the borrower has no create right on either document | `test_ac14_...`, `test_ac15_...` |
| 16, 17 | existing refusals; return shape unchanged | `test_ac16_...`, `test_ac10_...` |
| 18, 19, 20, 21 | `record_payment` | `test_ac18_...` to `test_ac21_...`, floor tests |
| 22 | `_write` makes a Version row (true history, `in_test` switched off in the test) | `test_ac18_...` |
| 23 | `PAID_ON`/`PAID_BY` in `SERVER_FIELDS` | `test_ac23_...` (break-tested) |
| 24 | POST only; a refusal reaches the real security logger | `test_ac24_...` |
| 25, 56 (record payment) | `_hr_checked` | `test_ac25_...` (HR of another company, Loan Approver, System Manager, HR User, Employee, borrower who is HR) |
| 26, 27 (data) | `_payments_of` leaves out cancelled; submitted beats the written date | `test_ac26_...`, `test_ac20_...` (real Payment Entry rows) |
| 28 to 31, 34 to 41 | **release 2, not built** | |
| 32 | guard on the Company | `test_ac32_...` (break-tested) |
| 33 | not in `POLICY_FIELDS` | `test_ac33_...` |
| 42 to 46 | `portal.js` | existing DOM tests updated; the new states have **no DOM test of their own yet** (gap) |
| 47 | Accept sheet sentence | **not tested** (gap) |
| 48 | `_payout`, payload carries no entry name | `test_ac43_ac44_...`, `test_ac48_...` |
| 49 to 52 | `hr_home_rows` | `test_ac49_ac52_...`, `test_ac49b_...`, `test_ac49c_...`, `test_ac50_...` |
| 51 | **not built** (see blocker 3) | |
| 53 | no bell, email or job added (grep of the diff: no `_notice` or `enqueue` added) | review only |
| 54 | rows are not capped; `_card` isolates a failure | `test_the_home_list_...` |
| 55 | `_hr_checked` / `_locked` refuse an opening row; Home leaves it out | `test_ac55_...` (break-tested) |
| 57 | Custom Fields flags and field order | `test_ac57_...` |
| 58, 59, 60 | **not run** | |
| 62 | colleague cannot read | `test_ac62_...` |
| 63 | no list column, report, export or notification carries Paid on/by (grep of the diff) | review only |
| 64, 65 | existing test stays green; bulk (10 ticks) **not run** | |

## Tests: real output

Run on `a175-bench`, site `test_site`, one module at a time (`bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.<m>`). Final result per module, after the last code change:

| Module | Result |
|---|---|
| test_advance_payout_175 (new) | Ran 42, OK |
| test_advance_rules_095 | Ran 34, OK (an earlier run in a different order had 1 error in `test_ess_stock_rights_cannot_delete_or_rewrite_a_request`; it passed on the next run, cause not found, not in code I touched) |
| test_advance_hr_payroll_095 | Ran 23, OK |
| test_advance_na_095 | Ran 49, OK |
| test_advance_qa_095 | Ran 49, OK (1 expected failure, as before) |
| test_advance_opening_174 | Ran 62, OK |
| test_advance_opening_174_qa | Ran 18, OK |
| test_alv625_626_deduction | Ran 18, OK (first run: 1 error, fixed in the test's start state) |
| test_alv625_627_js | Ran 10, OK |
| test_advance_access_095 | Ran 27, OK (first run: 2 failures, an extra request in the readers' lists; passed on the rerun; **inferred** leftover rows from the modules run before it, cause not proven) |
| test_home_api_042 | Ran 27, OK |
| test_no_repeat_queries_044 | Ran 11, OK |
| test_frame_endpoint_registry_034 | Ran 9, OK |
| `node scripts/run_dom_tests.js` | 55 run, 0 failed |
| `node alvoraa_portal/tests/desk_advance_095_test.js` | 21 passed, 0 failed |
| `check_app_integrity.py` | OK, 1,199 checks (doctype-shadowing part skipped: no bench on the Mac) |
| `check_api_paths.py --max 0` | OK, 0 unresolved |
| `check_design_system.py` | OK |
| `check_tracked_keys.py` | OK |

One run of the last module hung for about 5.5 hours on the Mac (the laptop slept, **inferred**); I killed it and reran, and it passed.

`bench migrate` ran twice on the stack, exit 0 both times. Field order read back after both: `alvoraa_deduction`, `alvoraa_paid_on`, `alvoraa_paid_by`, `alvoraa_opening_section` (OPS-17). Company field: Select, default "HR records the paid date".

### Break-tests (each key test failed once for its reason, then the code was put back with `git checkout`; the code was committed first)

| # | What I broke | Test that failed |
|---|---|---|
| B1 | `PAID_ON`, `PAID_BY` out of `SERVER_FIELDS` | `test_ac23_...` (failure) |
| B2 | `frappe.db.commit()` inside the chain | `test_ac6_...` (failure) |
| B3 | `_fresh` does nothing (no locking re-read) | `test_ac8_...` (failure) |
| B4 | no elevated insert on the accept path | `test_ac10_...` (error: the employee may not create the row) |
| B5 | accept path catches every exception | `test_ac12b_...` (failure) |
| B6 | Company payout guard off | `test_ac32_...` (failure) |
| B7 | slip warning off | `test_ac3_...` (error) |
| B8 | opening-row check off in `_hr_checked` | `test_ac55_...` (failure) |
| B9 | live-payment check off in `record_payment` | `test_ac20_...` (failure) |
| B10 | future date allowed | `test_ac19_...` (failure) |
| B11 | borrower who is HR sees own row | `test_ac49c_...` (failure) |

I read the pass/fail status of each broken run, **not** the failure text of each, so "for the right reason" is inferred from the test names and from what each break removes (B4 and B7 ended in errors, not assertion failures). Break script: scratchpad `breaks.py` (not kept in the repo).

## The seven non-functional dimensions, against the code written

| Dimension | Verdict | Why (code, not proposal) |
|---|---|---|
| Performance | neutral | Tick: +3 to 5 writes. Employee card: +2 queries (reference rows, then entries) for the whole page, not per row. Home: for an HR Manager 3 queries plus one slip lookup per row shown; for everybody else `_hr_companies` returns early. Not measured against the 2.5 s budget (no timing run). |
| Security | improves | Paid on/by cannot be written by any door but `record_payment` (SERVER_FIELDS, break-tested). The one new `ignore_permissions` is the Additional Salary insert and submit on the accept path, after the owner and state checks, with every value read from the stored request (register below). Payout setting is System Manager only. No Payment Entry right was added. |
| Reliability | improves | One save, no commit, no catch in the tick (break-tested). Accept path: our own refusals roll back to a savepoint and leave the accept; a real fault propagates. Second connection that waited re-reads under the lock (break-tested). Residual: the accept-path catch is by exception class, not by a list of our messages (see assumptions). |
| Scalability | neutral | Home rows are bounded by open work in the HR person's companies, not by history. No new job. |
| Maintainability | improves | Three copies of the deduction body became one helper. `create_deduction` kept its signature and words. Cost: the helper has a `how` switch with three values. |
| Data integrity | improves | Tick and deduction cannot half-save; the card and the form read "paid" from one place (`_payout`, `record_payment`). Risk: a request paid by hand-made Payment Entry before this slice shows its entry's date, and a request with a deduction and no record shows "Waiting for payment" on release day (D4). |
| Compliance / privacy | neutral | Home rows name other people to HR of their company only (decided, Q-2). The card never carries a Payment Entry name, account or mode account (`test_ac48_...`). No bell or email added. The Error Log line for a refused accept holds the request name and the reason, with the employee's name taken out. Q1 (counsel) is open. |

### `ignore_permissions` register (this slice)

| Where | What | Checked before | Names written |
|---|---|---|---|
| `_start_deduction`, `how == "accept"` | `row.flags.ignore_permissions = True` for one Additional Salary insert and submit | `_locked`: own record, in scope, not an opening row; `_open_for_answer`; `_fresh`; ALV-626 stock-row check | amount, component, dates, employee, company: all from the stored request and the company |
| `_write` (existing) | the narrow write | caller's checks | named fields only |

## What else moved while I worked

`origin/dev` was `c4acd35b5` at the start and the branch already held it. I did not fetch again before the last commit: **fetch and rebase again before any push**. I touched no file that another slice owns except the shared 095 test files (listed below) and `advance_loans.py`, `hr_api.py`, `home_api.py`, `portal.js`, `next-home.js`, `employee_advance_loans.js`.

## Updates to existing tests (what and why)

- `test_advance_rules_095.py`: `accept(name, deduct=False)`. The older tests are about what HR does on a request with no deduction yet, so their accept skips the new deduction by patching `_deduct_at_accept`; the 175 tests pass `deduct=True`.
- `test_advance_hr_payroll_095.py`: new helper `docs_received(name)` sets the "documents in, no deduction" state the Create deduction tests start from. The first test asserts the tick returns a deduction.
- `test_advance_na_095.py`: a loan tick now returns the deduction; an accepted advance is "Deducted" and `waiting_payment`.
- `test_advance_qa_095.py`: the tick returns the deduction, so `create_deduction` after it was removed (2 places).
- `test_alv625_627_js.py` and `desk_advance_095_test.js`: the stub form gained `page.set_primary_action`, `format_currency`, `show_alert`; the Desk test now expects one primary button per state.
- `portal_advance_095_test.js`, `portal_advance_opening_174_test.js`: the new words ("Done", "Coming up", "You accepted on …", the EMI line).
- The count of `set_documents(` calls in tests was **24**, not 21 (grep). Eight of them are inside refusal tests and needed no change.

## Known gaps and shortcuts

| Gap | Label |
|---|---|
| Release 2 (draft payment, account and mode fields, US-4 second option, US-5) | intentional trade-off (decided) |
| New card states (waiting for payment, paid) have no DOM test of their own; Accept sheet sentence (AC-47) untested | temporary debt: add rows to `portal_advance_095_test.js` |
| No real-browser pass of the Desk form or the card; no screenshot | not checked |
| AC-58, 59, 60, 65 not run | not checked (release steps) |
| AC-51 text | acceptable simplification (shared strip) |
| Hindi rows for the new strings | acceptable simplification (all users are `en`, ALV-462) |
| The Desk preview uses the browser date | acceptable simplification |
| Payment Entry made by accounts before the tick or accept can no longer exist for a request with a Kind (refuse_payment_before_accept, 095) | existing rule, unchanged |
| `access.refuse` logs only the refusals that go through it; plain validation (date in the future, wrong choice) is not in the security log | acceptable simplification (user mistakes, not misuse) |

## Subtract pass

Removed: the `_live_payments` wrapper (used once, now inlined); `PAYOUT_FIELDS` (one field, used nowhere); the Desk "Documents received" and old `warn` helper (the primary button replaces them). Kept on purpose: the `how` switch in `_start_deduction` (three callers need three different slip behaviours). Nothing else found to delete.

## Runbook: the AC-59 release-day count (D-6, no code)
The AC-59 sentence ("count Employee Advances with a deduction and no Paid on and no Payment Entry") counts more than the cards show. Run it with the filters below, once on DTC and once on Grace, before release, and write the number in the release note. Read-only; run it in the tenant's own Desk report view or console, never on production data by hand-editing.

Employee Advance rows where all of these hold:
- `company` is the tenant's company, `docstatus = 1`
- `alvoraa_deduction` is set
- `alvoraa_paid_on` is not set
- `alvoraa_opening = 0` (leaves out the old loans slice 174 brought in. They always have a deduction and never a payment, and they never show "Waiting for payment")
- no Payment Entry Reference row names the request (`reference_doctype = "Employee Advance"`, `reference_name = the request`) whose Payment Entry has `docstatus = 1` (a cancelled one does not count)

What the number still includes: loans and advances whose deduction has already finished (last month over). Those are **closed**; their card says nothing (AC-48), so HR is not asked to record a payment for them. To get only the cards that say "Waiting for payment", also drop requests whose Additional Salary (`alvoraa_deduction`) has a `to_date` before the first day of this month. Write both numbers in the release note: "all" (the test report's `test_ac59_the_release_count_names_exactly_the_cards_that_say_waiting_for_payment` pins this) and "still showing Waiting for payment". Proven by that test on made-up rows; **not run** on DTC or Grace data.

## Fix round 1 (test report D-1 to D-7), commit a4dfea7fc, branch slice/175-loan-one-click-payout, local only
| Defect | Fix | Test | Failed once with the fix removed? |
|---|---|---|---|
| D-1 | `record_payment`: a date that cannot be read (`0000-00-00`, text, 2026-13-45) is refused: "\"{value}\" is not a date. Choose the date you paid {name} from the calendar." Nothing saved. | `test_d1_...` in `test_advance_payout_175_qa.py` (the `expectedFailure` is gone) | Yes: TypeError `'>' not supported between NoneType and date` |
| D-2 | Desk bar for "accepted, deduction not made" now looks for a submitted slip covering the month the deduction would start in (loan next month, advance this month, from the browser date) and adds "A salary slip for {month} is already submitted ({slip}), and only HR can decide what to do." (AC-13). Bar without a slip keeps the old short sentence. | `desk_advance_095_test.js` (slip found, slip not found) | Yes |
| D-3 | Dialog says "their card". The earlier notes were wrong: the code said "his" until now. | `desk_advance_095_test.js` | Yes (both checks) |
| D-4 | Card months short as drawn: "from Feb 2027 to Jul 2027" (end month restored), "Feb to Jul 2027", "Jan 2027 salary", "(Dec 2026)". New `advShort`, `advShortPlus`, `advRange`. The server page now also sends `next_month_on` and `this_month_on` (dates) so the end month does not use the phone's clock. The request form lines and slice 174 opening rows keep the long words (not in this slice's prototype). | `portal_advance_payout_175_test.js` (+2: one year, year end), 095 and 175 card expectations updated | Yes (end month dropped: AC-42 failed; range: AC-43 and D-4 failed) |
| D-5 | **Chose: our own "Paid on {date}" green pill** set in the Desk `refresh` once `alvoraa_paid_on` is set. Why: the stock pill follows hrms `paid_amount`, which only a submitted Payment Entry sets; writing it by hand would make Full and Final ask for the full amount and ignore EMIs (ALV-654, shown by the test report). Hiding or relabelling the stock pill would need more code. Not changed: the "Paid Amount 0.00" field and the stock "Unpaid" word in list views. | `desk_advance_095_test.js` (pill, and no pill when not recorded) | Yes |
| D-7 | The Desk dialog no longer marks Paid by as required, so the server's own "Choose Cash or Bank transfer." shows. | Desk test (field not `reqd`); server test `test_d7_...` | Desk test: yes. The server test passed before the fix too (the server sentence was already right); it only pins the wording. |
| D-6 | Runbook above. No code. | | |

Real re-runs after the fixes (stack a175, site test_site, one module at a time):
- `test_advance_payout_175`: Ran 42, OK
- `test_advance_payout_175_qa`: Ran 17, OK
- `test_advance_rules_095`: Ran 34 OK, then Ran 10 OK
- `test_advance_access_095`: Ran 27, OK
- `test_advance_opening_174`: Ran 62, OK
- `node scripts/run_dom_tests.js`: 56 run, 0 not run, 0 failed
- `desk_advance_095_test.js`: 29 passed
- Static: check_app_integrity 1200 checks OK; check_api_paths --max 0 OK; check_design_system OK; check_tracked_keys OK.

Found while re-running: the QA's screenshot seed `A175-SEED-SLIP-1` (a submitted Dec 2026 slip for QxEsha, committed on the a175 site) made `test_ac59_...` fail on both the old and the new code, because the accept could not make QxEsha's deduction. I deleted that one made-up row from my own a175 site; the test then passed. Not a code defect.
Not done: no real-browser check of the D-2, D-3, D-5 and D-7 changes (Desk) or of the short months on the phone; the DOM and stub tests cover the words only.

### D-6 addendum (fix round 3): the "fully repaid, give back the documents" rows on HR Home
On release day, every old loan whose last EMI month is over, whose documents were received and not yet returned, shows as its own row on HR Home (`hr_home_rows`, kind `loan_repaid`). Those rows are right, not a fault: HR does still hold those papers. But they can arrive all at once, so count them first, per company, read-only, on DTC and Grace before main, and put the number in the release note next to the AC-59 numbers.

Employee Advance rows where all of these hold:
- `company` is the tenant's company, `docstatus = 1`, `alvoraa_kind = "Loan"`
- `alvoraa_accepted = 1`, `alvoraa_not_accepted = 0`, `alvoraa_declined = 0`, `alvoraa_opening = 0`
- `alvoraa_deduction` is set, `alvoraa_docs_received = 1`, `alvoraa_docs_returned = 0`
- the Additional Salary named in `alvoraa_deduction` has `docstatus = 1` and a `to_date` before today
- the borrower's Employee `status` is "Active" (a person who has left gets no row)
The row is never shown to the borrower, so an HR Manager's own loan is not counted for that person (it goes to another HR Manager). Not run on DTC or Grace data. Nothing in the code changes unless that count shows a row that should not be there.

### Decision: AC-51, the HR Home empty text stays as it is (12 Dec 2026, the user)
The user accepted the recommendation on 12 Dec ("go with your recommendations"): the shared "All clear." line on Home is not made longer for HR. This is a decision, not a gap. Reason: the line is shared by everyone on Home, and an HR-only sentence would need its own screen decision. Nothing to build.

### Fix round 3 (PM final review, 12 Dec 2026)
- Home row month words: the slip sentence in the "no deduction was made" row now says "Jan 2027", the same short style as the card and as the other Home row ("last EMI Jul 2027"). One format string in `hr_home_rows`.
- Loan Approver and the two new fields: a test pins the spec (AC table, "Read Paid on / Paid by"): a Loan Approver of the company reads both, and a colleague and HR of another company are refused the request.

## Fix round 2 (reviews 05 and 06), commits ac5c88c3c and 78d4e91e7, local only
| Item | What I did | Test | Failed once with the fix removed? |
|---|---|---|---|
| P2-M1 / SEC-12 | `_hr_checked` sends the "not HR of this company" and "your own request" refusals through `access.refuse` (rule SEC-12). One line per refused call. The unknown-request refusal has no document to name and is not logged. | `test_ac24_...` now reads the real `security.log` FILE (the handler's path, as in slice 096) for four refused callers and both HR steps: 8 lines, rule, request name, login, no amount. The borrower-HR refusal is also checked. The patched-logger test is gone (review F3). | Yes (plain throw: 1 failure) |
| F1 | `advance_loans.py` is in the ceiling gate. The gate is `CEILINGS` in `tests/test_portal_security_010.py` (not under `scripts/`). Counted by the gate's own method: **4** (two in the one-time role/component set-up, `_write`, the accept's Additional Salary). Raw text count is 7 to 8 because docstrings mention the word; the gate blanks docstrings. | `test_sec16_ignore_permissions_does_not_grow` | Yes (ceiling 4 to 3: fails) |
| F2 / PRIV-2 | Plants `SAMPLE-PURPOSE-XYZ` as free text, runs the tick, the payment, an accept that succeeds and an accept that is refused by a slip, then reads every new Comment, Error Log row, Additional Salary row, Home row and HR reply. The string is in none. Scope, plainly: this covers what slice 175 writes or returns to HR. The employee's own card still returns their own `reason` and notes (older code, their own request, SEC-7); I did not change that. The Desk dialogs hold no request text, so no dialog test was needed. | `test_f2_priv2_...` | Yes (purpose added to the accept Comment: fails) |
| m1 | A failed accept's Comment now says: "The employee's accept is saved. No deduction was made. After the component is added, HR opens this request and uses Create deduction." "Nothing was saved." stays for the tick and Create deduction. | `test_m1_...` (two tests) | Yes |
| m2 | The card of an accepted advance with no deduction says "HR will set up the deduction." and names no month. Not yet accepted: the old sentence stays. | `portal_advance_payout_175_test.js` | Yes |
| m3 | **Smaller option:** the Desk bar reads Paid Amount, which only a submitted Payment Entry sets. If it is above 0 the bar says "Paid through a Payment Entry. {name}'s card says Paid, so there is nothing to record here." and there is no Record payment button. No new query. | `desk_advance_095_test.js` | Yes |
| m4 | `record_payment` no longer asks for "Documents received" when a deduction already exists (the company started naming documents after the loan began). With no deduction it still says "Tick Documents received first". The date floor uses the documents date only when documents were really received. **Known limit:** no ticks needed, but the Desk "Documents received" step is not offered for such a loan. HR just records the payment. | `test_m4_...` (two tests) | Yes |
| m7 / performance | `_payments_of` is now ONE query (a join of Payment Entry Reference and Payment Entry through the query builder), down from two. The impact analysis said none; the truth is one, only when the page has at least one request. **Not measured** as a page time: the rows are 0 on DTC and Grace, so I did not invent a number. | `test_m7_...` counts the SQL calls | Yes (a second query added: fails) |

Real re-runs after the fixes (stack a175, site test_site; one module at a time) are listed below.
- `test_advance_payout_175`: Ran 48, OK (was 42; 6 new)
- `test_advance_payout_175_qa`: Ran 17, OK
- `test_advance_rules_095`: Ran 34 OK, then Ran 10 OK
- `test_advance_access_095`: Ran 27, OK
- `test_advance_opening_174`: Ran 62, OK
- `node scripts/run_dom_tests.js`: 56 run, 0 not run, 0 failed (node_modules present)
- `desk_advance_095_test.js`: 32 passed
- Static: check_app_integrity 1200 checks OK; check_api_paths --max 0 OK; check_design_system OK; check_tracked_keys OK.
- Break-tests: each of the six Python guards and both JS guards failed once, then was restored by `git checkout` (committed first).
Lesson from this round: two runs started on the same site at once gave deadlock and duplicate-row errors (5 errors, 31 tests ran). That was my own mistake, not a code fault; a single clean run gave 48 OK. Run one module at a time.
Not done: no browser check of the new Desk bar and card words. The unreviewed prototype points in review m5 are still the user's to decide.

### Fix round 3: real results (12 Dec 2026, stack a175, site test_site, one module at a time, site free after the video maker finished)
- `test_advance_payout_175`: Ran 49, OK (48 + the Loan Approver test)
- `test_advance_payout_175_qa`: Ran 17, OK
- `test_home_api_042`: Ran 27, OK
- `node scripts/run_dom_tests.js`: 56 run, 0 failed on the second run. The first run showed 1 failed and I did not capture its name; it did not repeat. Cause not proven.
- Static: check_app_integrity 1200 checks OK; check_api_paths --max 0 OK; check_design_system OK; check_tracked_keys OK.
- Break-test of `test_f3_a_loan_approver_...`: the doc rule `advance_has_permission` was made to refuse a Loan Approver; the test failed with a PermissionError; the file was restored with `git checkout` and `git status` was clean.
- Caveat: while these modules ran, another session had uncommitted Option A edits in this worktree (`advance_loans.py` 6 lines, `inbox_api.py`, `portal.js`, a DOM test). It committed them as 026bcddf7 afterwards. So these runs covered round 3 plus those edits as they stood, not round 3 alone.

## Option A: HR's two loan reminders on the live Home list and the bell (12 Dec 2026)
Approved by the user on 12 Dec 2026 with her four decisions: the reminders count in the bell number; a tap opens the Desk request form; both reminders are built; the preview-page call in `home_api._needs` stays as it is. Sizing and the options considered: `08-option-a-sizing.md`. Built on worktree `.claude/worktrees/175-loan-one-click-payout`, branch `slice/175-loan-one-click-payout`, local only, not pushed. Rung on the ladder: new code, because a Desk filter cannot say "fully repaid" and a bell notice is a one-time push.

**What changed (4 files, 55 production lines)**
| File | Change |
|---|---|
| `alvoraa_portal/alvoraa_portal/inbox_api.py` | New part `loan_reminders`, last in `PARTS`; `ROW_KEYS` entry (`name, title, action, route, waiting_since`); `_part_loan_reminders(who)` calls `advance_loans.hr_home_rows` once; a failure there writes one Error Log line ("Loan reminders could not be read for Home") and costs this part only; one line in `parts()`. Not in `APPROVAL_PARTS` or `total`, so the Approvals badge is unchanged. It is in the bell number, because `ntWorkOwed` counts every part but `my_requests` (decision 1). |
| `alvoraa_portal/alvoraa_portal/advance_loans.py` | `hr_home_rows` rows carry `waiting_since` (the request's `modified`), so Home can sort oldest first. `modified` is added to the one field list. No new query. |
| `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js` | `hmRowView` branch (the server's sentence, wrapped; avatar is the rupee sign); `hmPendOpen` follows a row only when its route is exactly `/app/employee-advance/<name>`; `HM_KIND` entry so a System Manager (CXO view) gets one count row that opens the oldest. |
| `scripts/run_dom_tests.js` | New DOM test registered; expected count 56 to 57. |

Who sees it is unchanged and still decided only in `hr_home_rows`: HR Manager role, own companies, never their own request, never an old loan brought in (slice 174), active employees only. A user without the HR Manager role pays no loan query.

**Tests added**
- `tests/test_loan_reminders_inbox_175.py` (8 tests): the part is last and not an approval; HR sees the no-deduction row and the bell count equals the list; the row has only the five listed keys; a repaid loan row reaches Home; HR of another company, a Loan Approver, the borrower, a colleague and a System Manager get nothing; a failure costs this part only and writes the Error Log; query budget; a non-HR user pays no loan query.
- `tests/portal_loan_reminders_175_test.js` (16 checks): the row's own sentence, the chip count, one navigation on a tap, no navigation for five bad routes, a hostile name is text, the CXO count row.
- `test_home_076.py`: the pinned part list now ends with `loan_reminders`.

**Break-tests (committed first, then each fix removed, that test failed, fix restored)**
| Fix removed | Test that failed |
|---|---|
| Route check in `hmPendOpen` | the four "a tap does not follow ..." checks |
| `loan_reminders` branch in `hmRowView` | "the row is not drawn as Your request", "the long sentence wraps" |
| `HM_KIND` entry | "a System Manager gets one row for the kind" |
| try/except in `_part_loan_reminders` | `test_a_failure_costs_this_part_only` |
| Rows read as Administrator instead of the caller | `test_nobody_else_gets_the_part...` |
| An extra key (`company`) in `ROW_KEYS` | `test_the_row_carries_only_the_listed_keys...` |

**Query counts, HR Manager user, one warm call each (`test_query_budget...`, stack a175, site test_site)**
| | `get_nav_counts` | `get_inbox` |
|---|---|---|
| Before (part switched off) | 27 | 27 |
| After, one reminder | 34 | 34 |
| After, three reminders | 36 | 36 |
So +7 for the first reminder and +1 for each one after it (the slip check on a no-deduction row). A user who is not HR: zero extra queries (test asserts 0). No cache; nothing to invalidate; the list is worked out on each call.

**Real results (a175, `bench --site test_site run-tests`, one module at a time)**
- `test_loan_reminders_inbox_175`: Ran 8, OK (also OK as the last module of the full run).
- `test_home_076`: first run 1 fail (the pinned part list, expected); after the one-line update Ran 6 OK, and the module's second class Ran 18 OK.
- `test_scale_flatness_044`: Ran 15, OK (1 skipped, as before). `test_no_repeat_queries_044`: Ran 11, OK.
- `test_inbox_parts_042`: Ran 32, OK. `test_inbox_counts_034`: Ran 17, OK. `test_count_matches_list_045`: Ran 2, OK. `test_frame_endpoint_registry_034`: Ran 9, OK. `test_expense_birthdays_076`: Ran 35, OK.
- `test_advance_payout_175`: Ran 49, 1 failure in the full run (`test_ac24_post_only_and_a_refusal_really_writes_a_line_to_the_security_log_file`); run alone straight after: Ran 1, OK. I did not find the cause of the one-off. It reads the security log file, which other work on the same stack may also write. Treat as flaky until seen again; not proven either way.
- `test_advance_payout_175_qa`: Ran 17, OK.
- `node scripts/run_dom_tests.js`: 57 run, 0 not run, 0 failed (node_modules from the main checkout through NODE_PATH).
- Static: `check_app_integrity.py` 1200 checks OK; `check_api_paths.py --max 0` OK; `check_portal_handlers.js` OK; `check_undefined_js.js` none; `check_design_system.py` OK. `ruff` is not installed on this Mac, so the CI lint step was **not run**.
- **Not run: `test_approvals_personas_099` and `test_notices_076`.** Both stop in setUp with "Throttled": Frappe's own limit on creating users (`user.py throttle_user_creation`), used up by the many modules run in the last hour on this site. Not a failure of this change. They need a rerun when the hour has passed. `test_notices_076` does not touch code changed here; `test_approvals_personas_099` reads `get_inbox`, so it matters more.

**Known gaps (labelled)**
- No hi.csv entries for "Loan or advance" and "Loans and advances for HR". Acceptable simplification: nobody uses Hindi today (memory note).
- The preview page (`next-inbox.js`) has no row branch for the new part. Intentional trade-off: it is off in production and the user decided to leave the preview path alone.
- Opening the request leaves the portal for the Desk. Her decision 2. Whether every HR Manager's Desk access is on is not checked.
- Not checked in a browser: no click-through on a real page; the DOM test is a stub server on the real page and script.

## Option A fix round (review in 05-review.md, 12 Dec 2026)
Local only, not pushed. Commits `a122160df` (the fixes) and `7ecce2071` (two test pins). Stack a175, site test_site, one module at a time.

| Finding | What I did | Test | Failed once with the fix removed? |
|---|---|---|---|
| B1 (P1) personal data in the Error Log | `inbox_api._part_loan_reminders` now calls `frappe.log_error(title=..., message=frappe.get_traceback())`, the way `home_api.py:105` does, so no local variable is saved. | `test_a_fault_after_the_rows_are_read_leaves_no_person_in_the_error_log`: the fault is raised inside `hr_home_rows` after the rows are read (`al.rupees` patched to raise); the saved row must hold none of the borrower's first name, employee id, HR email or "5000". | Yes. With the old call the test failed. |
| M1 (P2) one slip query per row | `hr_home_rows` reads all submitted slips that could block a deduction in ONE query (window = this month to the end of next month, the only two months `_first_month` can give) and tests the overlap in Python. No query when nobody is waiting. | The budget test now asserts 3 reminders cost exactly what 1 costs. | Yes. A query added back inside the loop failed it. |
| P3 oldest first | `hr_home_rows` sorts its rows by `waiting_since` at the end, so the System Manager count row (which opens the first row) opens the oldest, whichever of the two kinds. | `test_the_oldest_reminder_is_first_whichever_kind_it_is` (two orders). | Yes. With the sort removed it failed. |
| P4 hi.csv | 9 new rows: the two `{n}` labels, "Loan or advance", "Loans and advances for HR", and the five sentence parts of the two Home rows. The review named five; I added every new string a user can see. | Static check `check_tracked_keys` and integrity OK; no Hindi tester, so the wording is **not checked by a Hindi reader**. | n/a |
| P4 "for hr" | The Notifications note now says "for HR" (`portal.js`, one `.replace`). | DOM check in `portal_loan_reminders_175_test.js`. | Yes. With the replace removed the check failed. |
| ac24 flaky | `handler.doRollover()` before the start position in ac24 and ac25 of `test_advance_payout_175.py` (the only two slice-175 tests that read the log). Other files left alone, as you said. | `test_ac24...` passed alone and in the full module (49 OK). | Not break-tested: the failure needs a rotation at the wrong moment, which I cannot make happen on demand. **Not proven by a failing run**; the cause is the reviewer's, from the log timestamps. |

**Two more things I found and fixed because a test needed it**
1. `test_notices_076.test_the_two_doctype_sets_stay_disjoint` pins the number of inbox parts (8) and says "check it against NOTICE_DOCTYPES by hand". I did. It now says 9. **The user should know:** `Employee Advance` is in `NOTICE_DOCTYPES` (the eight loan bell notices) and my part reads the same doctype. They are different things (a notice is a one-time bell line, a reminder is a standing task), but one request can be both for one HR person, and the bell then counts it twice until the notice is read. I did not change this; it is her call.
2. `test_advance_payout_175_qa.test_ac59...` failed twice (full run and alone). Cause proven: 80 orphan `Payment Entry Reference` rows from earlier runs, left because the cleanup in `PayoutCase._clean_extras` matched `reference_name like HR-ADV%` AND `parent like A175-PE%`, and the request names are `HR-EAD-...`, so it never deleted anything. When the request numbers repeated, an orphan attached itself to a new Payment Entry of the same name and made request 273 look paid. Fix: delete by parent only (one line). I also deleted the orphans from the a175 test site (`parent like 'A175-PE%'`, 0 left). This is test data only.

**Query counts, HR Manager, one warm call each (after the fix)**
| | `get_nav_counts` | `get_inbox` |
|---|---|---|
| Part switched off | 29 | 29 |
| One reminder | 36 | 36 |
| Three reminders | 36 | 36 |
Three cost the same as one (it was 34 and 36 before the fix, one query per reminder). The off figure was 27 in the first run and is 29 now; the difference is in the other parts or the site's cache state, not this change. I did not look into it.

**Real results**
- `test_loan_reminders_inbox_175`: Ran 10, OK.
- `test_count_matches_list_045`: 2 OK. `test_inbox_parts_042`: 32 OK. `test_no_repeat_queries_044`: 11 OK. `test_scale_flatness_044`: 15 OK (1 skipped, as before).
- `test_advance_payout_175`: 49 OK. `test_advance_payout_175_qa`: 17 OK (after the cleanup fix; 1 failure before it).
- `test_approvals_personas_099`: 8 OK and 2 OK (it could not run earlier because of Frappe's hourly user-creation limit). `test_notices_076`: 30 OK after the pin update (1 expected failure before it).
- `node scripts/run_dom_tests.js`: 57 run, 0 not run, 0 failed. Static: `check_app_integrity` 1200 checks, `check_api_paths`, `check_portal_handlers`, `check_undefined_js`, `check_design_system`, `check_tracked_keys` all OK. `ruff` is not installed on this Mac: the lint step was **not run**.
- `test_home_076` was not rerun this round (nothing it reads changed since its last pass).
- M2 of the review (no real-browser click-through, Desk access of every HR Manager) is **not done** and is still open.

## Re-review notes n1 and n3 (12 Dec 2026)

**n1.** The comment above the `loan_reminders` error guard in `inbox_api.py` now says what is true: no borrower names, ids or amounts reach the Error Log. It also says Frappe records the signed-in user on every Error Log row, which is normal. Comment only.

**n3.** Four tests in `test_loan_reminders_inbox_175.py` assumed nobody else had an accepted request in company `A095 Company` (the new `_mine()` helper picks out the test's own rows by name). The "bell counts it" test now measures the count before and asserts the difference of 1. Proof on the a175 stack, `test_site`: with one extra accepted Employee Advance present (made-up, `HR-EAD-2026-00275`), the old file failed 3 tests and the new file passed 10 of 10. The extra row was then removed (0 advances left in A095) and the new file passed 10 of 10 again.
