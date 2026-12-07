# 095 Employee loans: implementation notes (pieces 0, 1, 2, 4, 5)

Worktree `/Users/mac/hr-app/.claude/worktrees/095-loans`, branch `slice/095-loans`, built on origin/dev `0d420080`.
Commits: bd423d9f, e79fc4fd, 349960b2, 6f98648a (on top of docs commit de688335). Nothing pushed. Nothing incoming from origin/dev at the last fetch.
Approval: Surbhi, 7 Dec 2026, "approved, go with all recommendations". Stack: alv095-bench / alv095-db / alv095-redis, site test_site, Frappe v16.35.0.

## What was built (rung: new code in our own app, no new DocType; Employee Advance and Additional Salary are the stock ones)

| File | What | Why this rung |
|---|---|---|
| `alvoraa_portal/advance_access.py` | Read lock (permission_query_conditions + has_permission pair), Custom DocPerm rows with `export` 0, Summary report closed to all but Administrator, `get_advances` wrapper | Stock rights are too wide (ALV-600); hooks can only deny, so rows are the second lock |
| `alvoraa_portal/advance_loans.py` | Custom fields, Loan Approver role, the two salary components (D-5 check), loan rules in the document (validate / before_submit / guards), send_request, page, Company settings guard, `set_documents`, `create_deduction`, `loan_deductions` / `loan_amount`, slip check | Rules sit in the document so Desk, REST and import meet them too |
| `hooks.py` | doc_events, permission hooks, after_migrate and after_install registration, override of the stock "Deduction from Salary" call | Hooks, not edits to hrms |
| `hr_api.py`, `requests.html`, `public/js/ess/portal.js`, `public/js/employee_advance_loans.js` | Request panel in the portal; Desk form script | Employee-facing piece 2 |
| `report/salary_components_and_workings` | `_feed_loans`: same `loan_amount` as the slip check | R-SYNC |
| `scripts/run_dom_tests.js` | EXPECTED_BROWSER_TESTS now 45 | New DOM test |
| tests | `test_advance_access_095` (19), `test_advance_rules_095` (34), `test_advance_hr_payroll_095` (13), `portal_advance_095_test.js` (35), `fixtures_095.py` | |

Defect found and fixed while testing: `create_deduction` for an advance failed with a timestamp mismatch, because submitting the Additional Salary touches the request. It now reloads the request before writing.

## Spec decisions applied
One documents tick; limit chip on advances only; slip and report count only Advance Recovery and Loan EMI; Create deduction needs no payment first; approver re-check call dropped; open loans at one time capped at 1 (the Additional Salary recurring overlap forbids two Loan EMI rows for one person) [ASSUMPTION, confirmed by the approval].

## Not built (pieces 3 and 6, wait for slice 100)
Inbox part `advance_loan_approvals`; portal endpoints decide / decline / mark-not-accepted (and exposing `set_documents` / `create_deduction` as whitelisted calls); the Approvals group; Desk Approve and Decline buttons; the payment-refusal wrapper; notices and counts; the slice-100 rebase of PARTS / ROW_KEYS and EXPECTED_BROWSER_TESTS. Also unbuilt: AC-13/14 Desk Company example line and red strip, and the Full and Final wording.

## NFR re-assessment (against the code written)
| Dimension | Before / after | Note |
|---|---|---|
| Performance | neutral | Slip check: one indexed read via hrms `get_additional_salaries`, returns at once when no rule set. Measured: 1 query per person for `loan_amount` (35 employees on test_site, 1.8 s total; fewer than the 100 asked for, because the site has 35). |
| Security | improves | ALV-600 closed: owner, Loan Approver and HR Manager of the company read, nobody else, on list, form, search, report, REST and the stock payment call. 18 tests, break-tested. |
| Reliability | neutral | Slip check fails open on an unexpected error (Error Log gets the slip name only); refuses only on a real mismatch. |
| Scalability | neutral | No loops with queries per row beyond the one per person above. |
| Maintainability | neutral | One function feeds slip and report. |
| Data integrity | improves | Row lock before the HR steps; Version row on narrow writes; Create deduction cannot run twice. |
| Compliance / privacy | improves | No figures or names in logs (tested); `export` 0 on every row we write. |

044 flatness: `test_scale_flatness_044` 15 run, OK (1 skipped). `test_no_repeat_queries_044` 11 run, 1 fail and `test_home_076` setUpClass error: both come from `alvoraa_goals` not being installed on my test_site (error text: no module `individual_goal`). Inferred environmental, not run against a baseline.

## ignore_permissions register
Only `_write` (set_documents, create_deduction) uses `flags.ignore_permissions` with `alvoraa_server_write`, after `_hr_checked` (HR Manager of the company, not the borrower). Frappe asks for `submit` to change a submitted document, which HR does not hold. No ignore_permissions on reads, approve or decline.

## Tests run (local stack)
- DOM suite: 45 run, 0 failed.
- access 19 OK; rules 34 OK; hr/payroll 13 OK.
- Static checks: check_app_integrity (1130 OK), check_api_paths --max 0, design system, portal handlers, trays, undefined JS, tag balance, assets gate, brand spelling, preview flag: all OK.
- Break-tests (each failed the right test, then restored): To date one month late; slip check never refusing; slip check error not failing open; own-request guard removed; Expense Approver row kept (DTC row test). Earlier: read lock, Company guard.
- NOT done: migrate-twice test (idempotency covered by ac9 and the DTC-row test running apply_rows twice); report time on 100 people.

## Release notes: DTC's five hand-made rows on Employee Advance
Deleting the Expense Approver row has no undo. Values at 7 Dec 2026 (columns: permlevel, read, write, create, delete, submit, cancel, amend, report, export, print, email, share, if_owner):
- 3ktknqgi6m Employee: 0,1,1,1,0,0,0,0,1,1,1,1,1,0
- 3kt5ii7g0j Employee Self Service: 0,1,1,1,1,0,0,0,0,1,1,1,1,0
- 3ktgi0r4q4 Expense Approver: 0,1,1,1,1,1,1,1,1,1,1,1,1,0 (deleted by us)
- iud453go5a HR Manager: 0,1,1,1,0,0,0,0,0,1,0,0,0,0
- iut70kger1 Salary Approver: 0,1,1,0,0,1,1,0,0,1,0,0,0,0
Afterwards: Employee and ESS read+create; HR Manager read+write+create; Loan Approver read+write+submit; Salary Approver none; export 0 everywhere.

## Notes
- E8: DTC's Management profile has 1 enabled user, a System User with no Employee User Permission, so nobody else can approve that person's own request (D9). Not solved.
- Subtract pass: removed nothing further; no helper used once beyond the two shared functions the spec requires.
