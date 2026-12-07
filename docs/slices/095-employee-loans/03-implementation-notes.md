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


---

# Fix round 1 (7 to 8 Dec 2026): defects D1 to D6 and P4 from `04-test-report.md`

Worktree `/Users/mac/hr-app/.claude/worktrees/095-loans`, branch `slice/095-loans`, rebased on origin/dev `1ac56954` (what came in: one commit, 4 lines in `tests/test_held_day_085.py`, nothing of ours). Commits: `57f5493f` (the fixes), then the test commit after it (see 00-STATUS). Nothing pushed. Risk tier 1.

## D1 (P1): a Loan Approver who really signs in sees requests
- **Cause (read, not guessed):** `own_record_permission.on_login` writes "Employee = my own record, all doctypes" for every login without an HR role. `Employee Advance.employee` is a link to Employee, so Frappe narrowed every list to that one person.
- **Change:** `advance_access.free_employee_link()` (called at the end of `apply_rows`, so on every migrate and on install) adds a Property Setter `ignore_user_permissions = 1` on `Employee Advance.employee` only. Idempotent. `own_record_permission.py` is NOT touched: ALV-249 still narrows Employee, Expense Claim and every other doctype for the same person and for everybody else.
- **Why this is safe:** whose requests anybody may read is already decided by the row filter and one-record check (`advance_query_conditions`, `advance_has_permission`: owner, Loan Approver of the company, HR Manager of the company). Frappe's own narrowing on this one field added nothing but the bug. The Loan Approver reads nothing more on any other doctype.
- **Callers of `own_record_permission`, grepped:** `hooks.py` 7 lines (on_login line 30; Employee on_update 359; User on_update 434; `drop_old_approver_share` on Expense Claim, Leave Application, Shift Request 540, 671, 674), and `manager_scope.py` (imports `excluded_roles`). No change to any of them.
- **Fixture:** `fixtures_095.login()` no longer deletes the user's User Permissions. That step hid the bug. People in the fixtures now carry the row exactly as a real login does; all 19 + 34 + 16 + 20 tests still pass with it.
- **Proof:** `test_a_loan_approver_who_really_signs_in_can_read_the_requests_of_the_company` green. Break-test: call removed and Property Setter deleted: red with `'PURPLEKITE' not found in '{"data":[]}'`; restored: green.
- **NFR:** security neutral (one narrowing replaced by the specific lock beside it); performance neutral.
- **Open:** a tenant that already has an Employee Advance form script or custom field `employee` with its own `ignore_user_permissions` is unaffected. Nothing else.

## D2 (P1): two sends at the same moment (AC-140)
- `advance_loans.send_request`: the first statement after `_no_store()` locks the Employee row (`for_update=True`) before anything is read, so a second send waits, then counts after the first is saved (MariaDB reads from the snapshot of its first read, so a later lock would count on old data). `_born_clean` (validate on insert) takes the same lock before `check_ask`, so Desk, REST and Data Import inserts are covered; there the lock sits after earlier reads of the request, so the snapshot caveat applies: the lock stops two writers from interleaving but a Desk insert that read the count first can still see an old count. **Intentional trade-off:** the portal door, which is the one a double tap uses, is exact; the Desk door is narrowed, not closed.
- Proof: `TestTwoAtOnce` green (was 2 saved). Break-test with both locks removed: red `2 != 1 ... saved 2 requests`; restored: green.
- NFR: reliability and data integrity improve. Cost: one indexed locking read per send.

## D3 (P1): a leaver's waiting request can be approved (AC-133, PRIV-6)
- New `check_borrower_active(employee)`: refuses when the borrower's Employee status is not Active, with "This request cannot be approved because the employee is no longer active. Nothing was changed. You can still decline it." Called in `decide_advance` (approve), in `set_documents` when ticking "received", and in `create_deduction`. **Not** called for "returned": HR must still be able to return a leaver's cheques. [ASSUMPTION: the spec's PRIV-6 wording covers approve; I extended it to the two HR steps that start money moving. The spec's exact refusal sentence is not given, I used plain words. Ask if you want other words.]
- Proof: `test_a_waiting_request_of_somebody_who_has_left_cannot_be_approved` green; new `TestLeaverAndBatch.test_a_leaver_gets_no_documents_received_and_no_new_deduction` green. Break-test (call removed): red `ValidationError, PermissionError not raised`; restored: green.
- Decline stays possible for a leaver (the sentence says so; `decide_advance` is only the approve path).

## D4 (P2): change-history rows of a request
- `advance_access.version_query_conditions` and `version_has_permission`, registered in `hooks.py` for `Version` beside the Employee Advance ones. A Version row of ref_doctype Employee Advance is readable only if the request is readable by the caller (owner, Loan Approver of the company, HR Manager of the company); rows of every other doctype get an empty condition and `True`. Covers `get_list`, REST list, REST `get_doc`. A row whose request is deleted is Administrator's only.
- Callers of Version, grepped: our app reads it with `frappe.get_all` (which ignores these hooks): `home_people.py:161`, `announcements.py:408`, `field_app_settings.py`, `people_settings.py`, `my_profile.py`, `grooming.py` (a count); `alvoraa_goals/permissions.py:306` registers its own Version condition and both are ANDed by Frappe (`db_query.get_permission_query_conditions` joins with " and "); not run together on test_site (no alvoraa_goals there) but `test_home_076` and `test_no_repeat_queries_044` pass on ci_site, which has both.
- The Desk form's own timeline (`frappe.desk.form.load`) reads versions through the document's permission, unchanged.
- Proof: `test_the_history_rows_...` green. Break-test (two hook lines removed): red `System Manager alone reads 4 history rows`; restored green.
- **Not checked:** a Version row's `data` of the Employee Advance's own owner when the borrower later leaves (the owner then no longer has a login, so nothing to read).

## D5 (P2): the employee screens as drawn in prototype v8
Built (`requests.html`, `portal.js`, `panels.css`, `advance_loans.page()` gains `deduct_from` for each request):
- Start screen: "Ask the company for money in an emergency. Management decides."; "What do you need?" with two cards (Advance: "Up to ₹6,000 this month. Taken in one go from this month's salary. No interest."; Loan: "Pay it back over 2 to 12 months. 12% a year interest. You give security documents first."); a closed card is dashed with "Not available" and the server's sentence; "See your loan" button on a loan closed by an open loan; "Copy a message for an HR Manager" (no salary on file; nobody named to approve) with the copied sentence; the form hidden when nobody is named (as e_noappr); "Send to Management" button; "Your requests" list with Open buttons; the working line "How is ₹5,300 worked out?" (AC-29, both methods); the documents line in lower case as the spec has it (AC-32).
- The request's own screen from Open: waiting (AC-35, three steps), declined with note and Ask again (AC-36), approved with the changed amount or months sentence and the way out (AC-37), advance approved and deducted (AC-143), loan repaying with the progress bar, "2 of 6 paid. Still to pay back...", the table of months, "Why ₹5,300?" and the held-documents callout (AC-38), fully paid with the returned-documents line only after HR's tick (AC-39), and the working at approval, not today's setting (AC-40).
- DOM test extended from 35 to 90 checks; they assert the v8 words and states above.

Left out, each on purpose:
| What | Why |
|---|---|
| "Not accepting this" button, its sentence, the dialog, the Not accepted screens (e_na, e_na_hr), "Marked by" | Piece 3, waits for slice 100 |
| "You will get a notice when it arrives" (AC-35 second half) | Notices are piece 6; promising one that does not exist would be false. The page says only "You will see the answer on this page." |
| "What happens if I leave the company?" and its two sentences (AC-32 second half) | v8 itself marks them "not on screen" until Surbhi says yes and counsel C-4 answers |
| "HR paid you on 9 Dec 2026 by bank transfer" (e_advdone) | The date money was paid is not stored; the payment record is closed to the employee on purpose (SEC-1) |
| "Your limit this month was ₹X" on a finished advance (e_advdone) | The limit is never stored (SEC-7) |
| "Sent 8 Dec 2026. Taken from your August salary" sub-line on each list row | Rows keep the earlier line (kind, amount, reason, date, EMI); the month shows in the request's own screen |
| Copy button sits above the form, not inside the card | One shared button for both cases; words unchanged |
Not walked in a real browser. The DOM test and the app's static checks are the proof.

## D6 (P2): the pay report at DTC size
- `advance_loans.loan_amounts(employees, start, end)`: one query for everybody (chunks of 500), the same conditions hrms puts on the slip. `loan_amount` is now `loan_amounts([one])`, used by the slip check, so slip and report still read by one function. The report asks once (`_loans_for`) and falls back to one read per person, flagged per person, if the batch fails. `loan_deductions` (unused after this) is deleted. Test `test_the_batch_read_gives_what_hrms_gives_a_person_at_a_time` compares it with hrms' own function.
- **Numbers (ci_site, the tester's method: made-up people, a quarter with a Loan EMI row, a tenth with an advance row, no attendance, median of 3).** Machine was quieter than the tester's run, so compare within the table only:

| People | Report, one read a person (before) | Report, batched (after) | Loan read alone, before | Loan read alone, after |
|---|---|---|---|---|
| 100 | 0.63 s | 0.53 s | 0.20 s (2.0 ms a person) | 0.004 s |
| 460 | 2.68 s to 2.90 s | 2.03 s to 2.34 s | 0.62 s (1.4 ms a person) | 0.011 s |
The tester measured 7.96 s with the feed and 4.75 s without at 460 on a busier machine: the feed was 3.2 s of that. Now the feed costs about 0.01 s, so **the loan feed no longer decides whether the report fits**. The report as a whole still depends on the base (next).
- **Why the base report is slow (profile of one run at 460 people, 1,390 queries):** `payroll_slip.month_summary` is called once a person (460 calls, 3.58 s of the 3.82 s profiled) and asks the database about 3 times each: Attendance rows (`get_all`), the Employee row (`get_value`), the Salary Structure Assignment base (`get_value`), plus the grooming days (`get_all`). 921 `get_value` calls cost 1.9 s and 465 `get_all` calls 1.6 s; only about 0.95 s of that is the database itself, the rest is Frappe building each query (pypika). **What fixing it takes:** read attendance, employee fields and salary base for everybody in three queries before the loop and hand them to `month_summary` (it already takes `ctx` for the shared parts). That is a change to `payroll_slip.py`, which the payroll engine, the slip and other callers also use, so it needs Surbhi's decision. Not done in this slice.
- Noise warning: the same code gave 2.34 s and 2.03 s on two runs at 460; the first run of each batch is colder.

## P4: sixth send in an hour
`hr_api.submit_advance_request`: `_limited(..., message=_("Try again later"))`, the AC-45 words. The tester's test asserted "Too many tries"; I changed that one assertion to "Try again later" (AC-45's own text); it still checks the refusal and that nothing was filed.

## Tests run on my stack (alv095-bench; test_site and ci_site)
- `test_advance_access_095` 19 OK; `test_advance_rules_095` 34 OK; `test_advance_hr_payroll_095` 16 OK (13 + 3 new); `test_advance_qa_095` 20 OK (the four red tests are green).
- ci_site: `test_no_repeat_queries_044` 11 OK; `test_home_076` 6 OK.
- `node scripts/run_dom_tests.js`: 45 run, 0 failed. `check_app_integrity.py`: 1132 checks OK.
- Break-tests: D1, D2, D3, D4 each red for the stated reason with the fix off, green restored.
- **Environment trap met:** one earlier run of mine killed the stack mid-test and left `Loan EMI.depends_on_payment_days = 1` on test_site, which made 4 tests fail with "component already exists but is not a Deduction". Reset by hand; not a code fault. Likewise a failing D3 break-test leaves the borrower `Left` (its cleanup is not committed): reset by hand.
- Flake watch (tester's note 3): access and the qa module (which holds the User Type tests) run twice after the fixes, see 00-STATUS.

## NFR re-assessment after the fixes
| Dimension | Effect |
|---|---|
| Performance | improves: loan read for the report 0.6 s to 0.01 s at 460; one locking read added on send |
| Security | improves: Version rows closed (D4); leaver blocked (D3); nothing widened (D1 narrows only Frappe's own redundant filter on one field) |
| Reliability | improves: double send closed on the portal door (D2); batch failure falls back per person |
| Scalability | improves: no query a person in the report's loan feed |
| Maintainability | neutral: one function for slip and report kept; `loan_deductions` removed |
| Data integrity | improves (D2, D3) |
| Compliance / privacy | improves: history rows of a request no longer open to a System Manager |

## ignore_permissions register
Unchanged: only `_write` (set_documents, create_deduction). No new use.

## Fix round 2 (8 Dec 2026)

Built on `slice/095-loans`, rebased on origin/dev `389457d9` (32 commits came in, all slice 098 wave B, the joiner page; the only clash was the EXPECTED_BROWSER_TESTS line in `scripts/run_dom_tests.js`, resolved to 46 with both files listed). Fix commit: see the report; worktree `/Users/mac/hr-app/.claude/worktrees/095-loans`.

### Surbhi's decisions of 8 Dec 2026
- D2 Desk (two plain inserts at once save two): **accepted, a ticket**. The red test `test_two_desk_inserts_from_one_person_at_once_save_exactly_one` stays red on purpose.
- D3's wider leaver block (HR steps refused for a leaver): **accepted**.
- The 7 differences from prototype v8: **fix all**. Pieces 3 and 6 of the slice, and everything already listed as left out and confirmed by the tester, stay out.
- N1 and N2: **fix**.
- The base pay report's per-person reads (speed at real attendance volume): **a separate ticket**.

### A. The 7 v8 parity fixes (rung: edit the code already written; files `requests.html`, `portal.js`, `panels.css`)
1. Start screen: `ADV.kind` starts as "" and nothing is ticked. The form card is hidden until a card is picked (or always, when the company offers no loans, as v8 does).
2. Buttons: Cancel, then Send to Management. Cancel with two cards puts the person back at the cards (as v8's `LN.go('e_panel')`); with no cards it goes home.
3. The cards are one card, "What do you need?"; the form is a second card below it with its own heading "Your advance" / "Your loan".
4. A request's own screen hides the page heading and shows a bar "← Back  Your request".
5. The repaying table shows "Jan 2027" (a fixed list of month names, so "Sep" is never "Sept"). The sentences that say "your December 2026 salary" stay long, as v8 draws them.
6. "Why ₹X?" ends "... In all you pay back ₹26,502. On your salary slip it shows as "Loan EMI"." For Reducing balance the stock words already say it, so it is not said twice.
7. List rows: "Advance ₹3,000" with no " - Medical", and **Open only on a row that is Waiting for approval**, because that is the only row v8 draws it on. **Open item for Surbhi:** a declined, approved or repaying request now has no Open button; it can be reached only through "See your loan" on the closed Loan card. v8 does not show another way. If she wants Open on every row, it is a one-line change.
DOM test (`portal_advance_095_test.js`) now asserts all seven; the old long-month assertion is now "Jan 2027"; the old test that pressed Open on every status calls `advOpen(name)` instead; the typed-text test (SEC-12) now checks the Declined note, because the reason is no longer printed in the list. 105 pass, 0 fail.

### B. N1: the Employee form's Connections count
Source read in this Frappe (v16.35.0): `frappe/desk/notifications.py` `get_open_count` -> `_get_linked_document_counts` -> `get_external_links` -> `get_doc_count`, which calls `frappe.get_all` (no permission hook can narrow it). I did **not** use `override_doctype_dashboards`: `frappe/desk/form/meta.py` `load_dashboard` stores the dashboard data inside the cached form meta (`frappe.client_cache`), shared by every user, so a per-user filter there would be cached and leak the other way. And the browser sends the item list to `get_open_count` itself. Chosen rung: one `override_whitelisted_methods` entry (a mechanism this app already uses six times) pointing to `advance_access.get_open_count`. It calls Frappe's function unchanged and, for an Employee whose requests the caller may not read (`may_read_advances_of`, the same check `get_advances` uses), sets the Employee Advance count and open count to 0. Readers (the borrower, a Loan Approver or HR Manager of the company) get Frappe's own numbers. Files: `advance_access.py`, `hooks.py`. Test: `test_the_employee_form_connection_count_does_not_tell_a_line_manager_that_a_request_exists` (the `expectedFailure` is removed, nothing weakened; the count door is now also inside the 8 people x 17 doors matrix, where it was excluded before). **Break-test:** wrapper switched off, that test is red (`False is not true : a095.mgr@example.com`); restored, green.

### C. N2: the leaver refusal names its step
`advance_loans.check_borrower_active(employee, step)`; three callers (approve, "Documents received", "Create deduction"). Exact sentences:
- Approve: "This request cannot be approved because the employee is no longer active. Nothing was changed. You can still decline it." (unchanged)
- Documents received: "Documents cannot be marked as received because the employee is no longer active. Nothing was changed. Any amount still owed goes in their Full and Final settlement."
- Create deduction: "A deduction cannot be created because the employee is no longer active. Nothing was changed. Any amount still owed goes in their Full and Final settlement."
Test `test_a_leaver_gets_no_documents_received_and_no_new_deduction` now asserts each step's own words, that the two HR sentences do not say "decline", and that approve still says it.

### Tests run (my stack alv095-*, one at a time)
test_site: access 19 OK, then 19 OK; rules 34+9 OK; hr_payroll 16 OK; qa 27 run twice: 1 red each time, the D2 Desk test, red on purpose (before this round: 27 run, 1 red, 1 expected failure; N1 is now a normal pass). ci_site: test_no_repeat_queries_044 11 OK; test_home_076 6+18 OK; test_notices_076 (the only other module that mentions desk.notifications) 30 OK. `node scripts/run_dom_tests.js`: 46 run, 0 failed (the 095 file 105 passed). `check_app_integrity.py`: 1133 checks OK. Subtract pass: nothing removed beyond the old assertions replaced above; the 0-count wrapper is 10 lines.
