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

## Fix round 3 (8 Dec 2026)

Built on `slice/095-loans`, worktree `/Users/mac/hr-app/.claude/worktrees/095-loans`. Rebased first on origin/dev `a4b61bbd`; 10 commits came in, none in loans files (slices 097 ALV-602/603/606: `portal.js` review-wizard code, `performance_api.py`, `review_items.py`, their tests and docs). `portal.js` is hot: my one edit there is the Open button in `advHistory`; it rebased clean. Fix commits: `975b5004` and the ones after it on this branch.

### Surbhi's decisions (8 Dec 2026), recorded
- **D1 is built as option E** (`06b-d1-approach.md`): the Property Setter is gone; each Loan Approver gets their own User Permission rows. **She accepts the side effect:** an approver sees the names and IDs of own-company staff in the employee search on a loan request (11 rows in the proven run, never another company).
- **Open on every row** of "Your requests", so the approved and deducted screens (AC-37, AC-143) can be reached.
- A third fix round.

### 1. N1 / B-1: the Employee form count and the linked-documents list (rung: `override_whitelisted_methods`, two more entries)
Read in this Frappe (v16.35.0): the Employee dashboard names `hrms.overrides.employee_master.get_timeline_data` (`dashboard_overrides.py:65`); that function does a Python `from frappe.desk.notifications import get_open_count`, past any override. `frappe.desk.form.linked_with.get_submitted_linked_docs` needs only read on the Employee. Grepped the `hooks.py` of every app in `alv095-bench` for `get_timeline_data`, `get_submitted_linked_docs`, `get_open_count`: only ours names them (3 files hit in total, all ours). Two wrappers in `advance_access.py` call the stock function and apply the same `may_read_advances_of` mask (a shared helper `_hide_advance_count` now serves both count doors). The old N1 test hit `get_open_count`; it now hits the form's real door (`get_timeline_data`) and the linked-docs door, as the line manager, an HR User, an HR Manager of another company and a colleague, and the controls (HR Manager, the borrower) still see the count and the id. In the 8-people matrix the two doors are added. Note: the count door's zero check now looks at the Employee Advance row only (the form lists every connection; "Salary Structure Assignment: 1" is correct and was tripping the old check).
Break-tests: timeline override commented out: red ("line manager reads a count"); linked-docs override commented out: red ("'HR-EAD-...' unexpectedly found"); both restored, green.

### 2. M-1: a Loan Approver who has left
`_approver_companies` (the one place every read path goes through) now returns nothing when the user has Employee records and none is Active. **Choice, per spec D3:** an approver with **no Employee record at all** keeps the Company User Permission scope (D3 says allowed); only a Left record removes it. A Left approver still reads their **own** requests (own data, helps a DPDP request). Tests: Left approver reads nothing on every door; no-record approver still reads; Left borrower still reads their own. Break-test: Active check disabled, red ("PURPLEKITE unexpectedly found").
Because `sync_approver` uses the same function, a Left approver's own rows are removed at the next sync (Employee status change triggers it).

### 3. A cancelled deduction
Found by running it: stock Frappe **refuses** to cancel an Additional Salary that an Employee Advance links to (`LinkExistsError`, checked after `on_cancel`). So the architect's step 2 could not happen as written: HR could not cancel the row at all. Fix (rung: a `doc_events` hook on Additional Salary `on_cancel`, `advance_loans.release_deduction`): the request lets go of the link (through `_write`, so a Version row is made), then Frappe's link check passes and HR can cancel. Only a **System Manager** can cancel an Additional Salary (stock HR Manager has no cancel or amend right on it, `additional_salary.json`), so the cancel goes through a System Manager (a ticket at DTC unless their own rows give HR cancel, not checked); HR then presses **Create deduction** again. **Amend:** handled as cancel plus Create deduction; an amended row made by hand is not linked to the request on its own (intentional trade-off: re-linking would need a second hook and a lookup of the cancelled row, for a case HR can do with one click). Until re-created, the loan is open and owes the full amount, which is true. Tests: cancel releases and Create deduction works again; cancelling an Additional Salary that belongs to no request changes nothing. Break-test: hook off, the test errors with `LinkExistsError` (the stock refusal, the right reason).

### 4. Comments on a request
`advance_access.comment_query_conditions` and `comment_has_permission`, registered in `permission_query_conditions` and `has_permission` for `Comment`, same rule as the Version pair (own, Loan Approver of the company, HR Manager of the company; a System Manager and a Website Manager read none). Comments on other doctypes are untouched (test with the hook patched out gives the same rows). Note: Frappe's own rows give the borrower, approver and HR no read on Comment at all, so for them the hook only needs to not deny; the test proves the rule through the condition itself and proves System Manager and Website Manager are cut. Break-test: query hook off, red ("Lists differ").

### 5. Open on every row
`portal.js advHistory`: the `if (h.status === "Waiting for approval")` guard is gone. DOM test updated: a declined row has Open, and Open on an approved row reaches its own screen. `node scripts/run_dom_tests.js`: 46 run, 0 failed.

### 6. Minors
- **P3 (create deduction):** a month before the current month is refused ("Choose this month or a later one..."); the start date is the later of the month start and the employee's joining date, so a joiner mid-month passes hrms' own check; the To date still ends on the last day of the last EMI month. Tests: past month refused; joiner on the 4th starts on the 4th.
- **P4:** `create_return_through_additional_salary` reads the kind from the database by the document's name.
- **Open loans field:** deleted. `P_OPEN_MAX` (now `P_OPEN_MAX_REMOVED`, used only by the migrate), the Custom Field, the guard in `guard_company_settings`, and `open_loan_limit()` are gone. In code: `OPEN_LOANS_AT_ONCE = 1` with a one-line comment (two recurring Loan EMI rows cannot overlap). `after_migrate` runs `delete_custom_fields({"Company": ["alvoraa_loan_open_max"]})`. Tests: migrate removes the field from a site that has it (and the column leaves the Company meta); the old "two open loans refused with a reason" test is gone with the field; fixtures no longer set it.
  **References to the removed field, not edited (the spec is not mine to edit):**
  - `02-functional-spec.md` line 262 (the field list), 371 (rule C7, "0 = no limit"), 544 (AC-10 "open loans 1"), 588 (AC-54 "open loans 1"), 406 and 704 mention open loans in passing.
  - `01-product-brief.md` lines 102 and 348 (settings tables, "0 = no limit"); `01b-ux-design.md` line 164 (the setting row); `00-impact-analysis.md` lines 29 and 278 (OQ-E2).
  - `prototype-v3` to `prototype-v8` `app.js` (v8: lines 4, 80, 216, 317: `CFG.openLoans` and the "Open loans at one time" box).
  The BA should drop the field from the spec and the designer from the prototype; the spec sentence "0 means no limit" was already wrong (0 gave 1).

### 7. D1, option E (`06b-d1-approach.md`)
- **Property Setter:** `apply_rows` calls `free_employee_link`, which now **deletes** the `ignore_user_permissions` Property Setter on `Employee Advance.employee` (migrate removes it from any site that has it). Test 8 proves it.
- **ALV-249 `own_record_permission` is untouched** (no file change; Loan Approver is not added to the excluded roles). `manager_scope` untouched.
- **The sync** (`advance_access.sync_approver`, about 40 lines plus 4 small hook functions): for each enabled holder of Loan Approver, rows "Employee = X, applicable for Employee Advance, apply_to_all_doctypes 0", one per employee (any status, so a leaver's requests stay readable) of `_approver_companies(user)`: the Company User Permissions, else the approver's own Active Employee's company. Never all companies. A new Custom Field on User Permission, `alvoraa_loan_sync` (Check, hidden, read-only), marks the rows the sync made: it deletes and recreates only those, and skips an employee for whom HR already made a row by hand. The rows are only a superset; `advance_query_conditions` still decides what is read.
- **When it runs:** migrate and install (`advance_loans.after_migrate`, which also runs on install), the Loan Approver role granted or removed or the login disabled/enabled (User `on_update`), a joiner / company change / status change of any Employee (Employee `on_update`), and a Company User Permission added to or removed from an approver (User Permission `after_insert`, `after_delete`). Each hook is wrapped so a failure writes one Error Log line (title and user id only) and never blocks the save: **a missed sync is a denial, never a leak.** The user-permission cache of the affected user is cleared. The sign-in hook is not used (migrate plus the events cover it; ALV-249 stays exactly as it was).
- **Tests (class `TestD1OptionE`, `test_advance_qa_095.py`, real sign-ins through the test client; Attendance, Leave Application, Expense Claim and Salary Slip rows of a colleague are seeded, so a 0 means something):** the 10 of 06b plus one (a hand-made row is never touched).
  1. A plain employee's employee search with reference Employee Advance returns 1 row (and the Property Setter is absent).
  2. Approver: own-company staff only, none of company B, with and without the flag.
  3. Approver: Employee list 1 row, a colleague's and another company's record refused, search without a reference 1 row.
  4. Approver: Salary Structure Assignment (own only), Salary Slip, Attendance, Leave Application, Expense Claim show none of the seeded rows.
  5. Approver reads the company A request, not B's, opens it in the Desk form and submits it over `savedocs`.
  6. Approver with no Company User Permission: own company only; Employee still 1.
  7. Approver who is a line manager: the four manager rows survive `al.after_migrate` plus `manager_scope.after_migrate`; a non-report's attendance is not readable.
  8. Migrate removes the Property Setter from a site that has it.
  9. Role removed, login disabled: rows gone; role back, login back: rows back; a new joiner is covered at once.
  10. HR Manager and System Manager results unchanged.
  **Break-tests:** (a) Property Setter put back (not deleted by migrate): test 1 red ("Lists differ", 40 employees against 1). **Honest note:** over the werkzeug test client the search still answers 1 row even with the Property Setter back (proven four ways: GET and POST, "1" and "true"); only the same call in process, as the same person, answers all 40. I did not find why the client drops the flag. So test 1 checks both: the HTTP call and the in-process call. The in-process call is what lets it fail. (b) The 06b test 5 break ("delete the approver's new rows") was not separately run; test 6 and the earlier failed runs (rows wiped by the fixture, which showed an empty list) showed the same effect, so I count it as proven by accident, not by design.
  A fixture trap found on the way: `fixtures_043.employee` runs `frappe.db.delete("User Permission", {"user": login})`, which wipes the sync's rows each time a person is rebuilt; and two `_clear_limit`/cleanup deletes in `test_advance_qa_095.py` matched `allow = Employee` for approvers and removed the sync's rows. Both now match `apply_to_all_doctypes = 1` (the own-record rows) only. `TestD1OptionE._clean` takes the Loan Approver role off its two extra approvers again, or `test_ac17_nobody_to_approve` (rules module) sees them.
- **Measured on ci_site (Frappe v16.35.0, MariaDB in `alv095-db`, company with 460 employees, one approver, in process):** first sync of 460 rows **about 4 s** (3.4 to 4.3 s per approver in the QA run; the 0.39 s written here earlier was wrong); a second sync with nothing to change 0.012 s; `sync_all` on a site with one approver 0.041 s. The approver's Employee Advance list: cold (permission cache empty) **0.41 s**, warm **0.013 s** (13 ms); opening one request 4 ms. Rows: approvers x staff, about 460 per approver (DTC about 600 staff each, per 06b). Not measured: a migrate across several approvers (it is linear: 0.4 s each), an HTTP round trip, MariaDB load from many approvers listing at once. For DevOps: that is the cost of each approver's permission list growing by one entry per employee.

### Tests run (own stack `alv095-*`, one at a time)
- test_site: `test_advance_access_095` 23 OK (twice: 23, 23); `test_advance_rules_095` 34+9, 1 red the first time: `test_ac17_nobody_to_approve` (my two extra test approvers were still Loan Approvers in company A; fixed in the class cleanup; re-run: 34+9 OK); `test_advance_hr_payroll_095` 20 OK; `test_advance_qa_095` 38 run, twice: 1 red each time, the D2 Desk test, red on purpose (Surbhi, 8 Dec).
- ci_site: `test_no_repeat_queries_044` 11 OK; `test_home_076` 6+18 OK; `test_notices_076` 30 OK. `ci_site` and `test_site` were migrated (`bench migrate`) on my own stack.
- `node scripts/run_dom_tests.js`: 46 run, 0 failed. `python3 scripts/check_app_integrity.py`: 1143 checks OK.
- Screenshots, taken the tester's way (the real `hrms-employee.html` and `portal.js` loaded in jsdom with made-up people, saved from headless Chrome): `docs/slices/095-employee-loans/screens/r3_*.png` (list with Open on every row at 800 px and 390 px, waiting, approved, repaying, declined advance, closed Loan card). **Not checked:** a real browser sign-in.

### Not done / left
- The second door of D2 (two plain Desk inserts at once) stays red on purpose.
- Amend of an Additional Salary is refused for the two loan components (round 4, P3-3). Cancel, then Create deduction.
- A Company User Permission given for one doctype only still widens an approver's scope (security m-2): not asked in this round.
- The sync does not run at sign-in (06b suggested it): migrate and the events cover the same cases without touching ALV-249.

### Subtract pass
Removed: the Company field and its guard, `open_loan_limit`, the old N1 test aimed at the wrong door. Nothing else.


## Fix round 4 (8 Dec 2026, Surbhi approved)

Built on slice/095-loans, rebased on origin/dev 2b078baa (three commits came in: a test-helper date change, 098 test email domains, ALV-609 filter label; one conflict, the browser-test count in `scripts/run_dom_tests.js`, now 47 with both new tests).

**Surbhi's decisions of 8 Dec 2026**
- An approver with no Employee record keeps company scope. Spec D3 is confirmed, no longer an assumption.
- The one-time wait of about 4 to 5 s when the Loan Approver role is granted is accepted.
- Main waits for slice 100 (pieces 3 and 6).
- This round's four items (below).
- The two feature videos and the PM final review come AFTER the push to dev.

**What was built**
1. **m-2 (P2).** `advance_access._approver_companies` counts a Company User Permission only when `applicable_for` is empty or Employee Advance. The sync reads the same function, so a company row "for Attendance only" gives no requests and no staff rows. Test: `test_m2_*` (2 tests).
2. **m-4 / P3-1.** `on_company_permission_change` clears the user's `user_permissions` cache before it syncs, and the hook is now on `after_insert`, `on_update` and `after_delete`, so an edited row is caught. Tests with a warm cache: `test_m4_*` (2 tests). Break-test finding: the `on_update` hook alone also fixes the add case; the cache clear is kept as the explicit guard Surbhi asked for.
3. **P3-3.** `advance_loans.refuse_amend_of_loan_deduction` (Additional Salary `validate`). Refuses a new row with `amended_from` set whose component is Advance Recovery or Loan EMI. The link to the request is already let go at cancel, so the component is the test, not the link. Exact message: **"A loan or advance deduction cannot be amended. Cancel it, then use Create deduction on the request."**
4. **P3-4.** Create deduction accepts this month or last month. Last month is refused if a submitted Salary Slip of that employee overlaps it: **"A salary slip for last month has already been made for this employee, so the deduction cannot start in that month. Choose this month or a later one."** Two months back or older: **"Choose last month, this month or a later one. A slip for an earlier month has already been paid without this deduction."** Tests replace the old past-month test.

**Release note (also in 07):** When an approver leaves: mark them Left, remove the Loan Approver role, or disable the login. Removing the login from the Employee record alone does not remove access.


## After dev push (8 Dec 2026, Surbhi's decisions)

Surbhi's decisions, recorded as given:

1. **A small Decline is built now, ahead of the rest of piece 3.** Only the decline half. Notices, the portal Approvals page and Not accepted still wait for slice 100.
2. **Only a System Manager cancels a deduction.** HR does not get cancel rights on Additional Salary (X-5 accepted). A line goes in HR's notes (below).
3. **The 7 prototype-v8 differences listed in 04, V7, are accepted** (list rows, small grey headings, radio circles on the cards, the page heading above the cards, a bordered Back button, filled chips, the plain "Why" line). No fix.
4. **The wording is "HR will pay you".** The line that said HR pays "by bank transfer" is gone from the employee's screens (P-4). Four places in `portal.js`; the DOM test now checks the words and that "bank transfer" is absent.
5. **DTC's second Loan Approver is still open** (X-1).
6. **P3 from the round-4 re-check is accepted:** a draft salary slip made before a deduction needs HR to rebuild it (X-4).

### HR's notes (two lines for the HR handout)

- **Wrong deduction:** only a System Manager can cancel an Additional Salary. Ask for it before payroll week; HR Manager cannot.
- **Draft slip made before the deduction:** the slip will not include it. Delete the draft slip and make it again (or save it again), then submit.

### The small Decline (built 8 Dec)

| Part | What |
|---|---|
| Server | `advance_loans.decline_request(name, note)`. Row lock, then employee lock, then the state is read again (same order as `decide_advance`). Loan Approver of the request's company only (or Administrator); not the borrower; waiting only; a leaver's request may be declined; note required, at most 140 characters. Sets Declined, Decision note, Decided by, Decided on through an ordinary document save (a Version row). **No `ignore_permissions`**: the approver's own write right does the save. |
| Door | `hr_api.decline_advance_request(name, note)`: POST only, signed-in only, 60 an hour a user, same limiter as the HR steps. |
| Desk | `employee_advance_loans.js`: a **Decline** button for a Loan Approver on a waiting request. Pop-up "Decline this request", "The employee will read your note. Say what they can do next.", box "Note for the employee", button "Decline request". The server decides; the button is a convenience. |
| Employee | Unchanged: the page already shows Declined, who, when, the note, "Nothing will be taken from your salary. You can ask again whenever you want." and Ask again. |
| Words refused | Empty: "Write a note. The employee will read it." Too long: "The note is too long. Use 140 characters or fewer." Decided already: "This has already been decided: {name} approved it." / "declined it." Own request: "You cannot approve your own request. This request is yours. Another person with the Loan Approver role has to decide it." |
| Limits | A declined request counts toward neither "one advance a month" nor "one open loan" (already true in `counted_advances` and `open_loans`; now tested end to end). |
| Reads | The note lives on the request, so it follows the request's read rule on every door; the Version row follows `version_has_permission`. Tested: a colleague, a line manager and HR User read nothing. |
| Not done | The portal Approvals page Decline, the notice to the employee, "Not accepted". The employee is not told by a notice; they see it on their page. |

### Browser doorway for the videos (8 Dec 2026, local only, nothing rebuilt)

| What | Where |
|---|---|
| URL | `http://127.0.0.1:8011` (loopback only; `docker port alv095-door` shows `127.0.0.1:8011`) |
| Site | `video095.localhost`, a new site in the alv095 stack (apps: frappe, erpnext, hrms, alvoraa_portal). `test_site` is left for the tests, so a test run never wipes the demo. Site config has `max_queued_jobs` 5000 because the stack's Redis already held about 690 queued test jobs that nothing consumes |
| Web server | `bench --site video095.localhost serve --port 8000 --noreload` inside `alv095-bench` (log: `/home/frappe/serve-video095.log` in the container). One site only |
| Proxy | container `alv095-door` (nginx:alpine) on `alv095net`, config `~/hrlocal-data/alv095-door/nginx.conf`. It sets the Host header to the site, and serves `/assets/alvoraa_portal/` straight from this worktree's `public` folder (read-only mount), because the copy in `sites/assets` is the 7 Dec build and nothing is rebuilt |
| Demo data | `~/hrlocal-data/video-kit/alv095_loans_setup.py` (uses the test fixtures: made-up people, names end in a number, Ramesh has one waiting loan of 30,000 over 6 months, reason Medical). Company policy: reasons Medical / Accident / Death in family, advance 30%, interest 12% flat, loans to 12 months, documents "Security cheques and signed bond". Re-run it to put the demo back (it needs `DEMO_PW`; the kit's `polish_reset.py` is for ppj.localhost and was not used) |
| Logins | `~/hrlocal-data/alv095-logins.txt` (mode 600, outside the repo): Employee, a second Employee, Loan Approver, HR Manager, Administrator |

**To stop the doorway:** `docker rm -f alv095-door` (closes port 8011), then `docker exec alv095-bench pkill -f "frappe --site video095.localhost serve"` (stops the web server). The site and its data stay; start again with the `serve` line and the `docker run` for `alv095-door` (network `alv095net`, `-p 127.0.0.1:8011:8011`, the two mounts above). Remove the site with `bench drop-site video095.localhost` when no longer needed.

Checked with curl on 8 Dec: `/api/method/ping` 200; sign-in as the employee works; `/hrms-employee` 200 (portal, served JS contains the new "HR will pay you" wording); `get_advance_page` returns the waiting loan with the three reasons; `get_available_features` shows `advance_request` true; the Loan Approver and HR Manager both list the request over REST; Desk opens `/desk/employee-advance` for HR. Not checked: a real browser walk.


## 9 Dec 2026: next month, Not accepted, the notices

Built locally on `slice/095-loans` (from `ffdbc40f`). Not pushed, not deployed. Surbhi's decisions: A and B together; the notices are in (bell only, D4).

**Rung on the ladder:** the fields (`alvoraa_not_accepted`, `_by`, `_on`, `_note`) and the company tick (`alvoraa_hr_may_mark_na`) already existed from the first build, so no new field, no migration, no `hooks.py` change. New code only.

| Part | What |
|---|---|
| A, portal | `portal.js`: one helper `advNextMonth()`. The card, the live cost lines (advance and loan), the waiting screen, the approved screens and the fallback on a deducted advance now say "next month's salary (January 2027)". Once a deduction exists the real chosen month still shows. "Your limit this month" is untouched (it is about the request month). |
| A, Desk | `employee_advance_loans.js`: Create deduction opens on next month. The server rule is unchanged (last month, this month or later). |
| B, server | `advance_loans.mark_not_accepted_by_employee` and `mark_not_accepted_by_hr` share `_mark_not_accepted`. Row lock, then employee lock, then the state is read again. Only an approved request (not waiting, not declined) with no payment (`paid_amount`) and no deduction. Note required, 140 characters, same as Decline. A second tap says "This was already marked as not accepted." The write is `_write` (the same narrow write HR's steps use, with a Version row), because Frappe asks for the submit right on any change to an approved request. The employee door: own request only, anybody else gets the "not found" answer. The HR door: HR Manager of the request's company, not on their own request, and only when the company tick is on (otherwise "Only the employee can mark this as not accepted. (Company setting: HR may not mark it for them.)"). |
| B, doors | `hr_api.mark_my_advance_not_accepted` and `hr_api.mark_advance_not_accepted_for_employee`: POST only, signed in, 60 an hour a user (same limiter as Decline). |
| B, page | `advance_loans.page()` adds, per request: `can_not_accept` (the server's word that the button may show), `na_by`, `na_on`, `na_by_hr`. |
| B, employee screen | The right-aligned "Not accepting this" button and its sentence on an approved request; the confirm sheet (reuses the portal's existing sheet); the Not accepted screen for both cases; after payment the line that it is closed. |
| B, Desk | Approver and HR see the orange "Not accepted by ..., date. Note: ..." box. HR Manager sees "Mark as not accepted" (dialog with the note) when the company allows it, otherwise the one-line "Only the employee can mark this ...". |
| Notices | `advance_loans._notice`: Frappe's own `make_notification_logs` through `frappe.enqueue` with `enqueue_after_commit` (so a rolled-back action sends nothing) and `now=True` only in a test run (the pattern in `field_app_alerts.py`). A failure is logged and never stops the action. Type Alert, so it never emails (checked by a test: Email Queue count unchanged). The words never carry an amount, reason, name or note. Recipients: Loan Approvers by `approvers_for(company)` (their company permissions), HR Managers by the new `hr_managers_for(company)` (the same shape, using `advance_access._hr_companies`); Administrator and Guest never; the borrower is never in a group list; the HR actor is left out of the "marked by HR" notice. |

### Differences from prototype v8 (for Surbhi)

1. **Dates and times** show as "9 Dec 2026, 6:05 pm" on the portal (as drawn). On Desk they use Frappe's own date format.
2. **The last notice** ends "tell an HR Manager" (as in v8's table), not "tell HR" as 01b section 10 says. v8 and 01b disagree; I followed v8.
3. **Desk approver view:** v8 draws the fields locked. They already are (an approved request is read-only); I did not add anything.
4. **Paid wording:** v8 and 01b draw "the money was paid on 10 Dec 2026". The page does not know the payment date, so the employee sees "this was paid" without the date. The server refusal also has no date.
5. **After payment on HR's Desk:** superseded on 9 Dec. HR can no longer mark a request not accepted at all; only the employee answers, and once paid the request cannot lapse.
6. **"You hold security documents" box** (HR, after Not accepted, when documents were ticked): not built. HR can still tick "Documents returned" (the server already allowed it after Not accepted).
7. **HR's "Recorded as" grey box** in the dialog is not drawn; the dialog's first line names the employee.
8. **The sheet is the portal's existing sheet** (title bar with Close), not a copy of v8's own sheet. Same words and buttons.
9. **Card line** reads "Up to {0} a month. Taken in one go from next month's salary (January 2027). No interest." as Surbhi's brief gave it; v8 said "this month".

### Not checked

Not seen in a browser or on a phone. The Desk buttons were not clicked (JS parses, and the doors they call are tested). Whether DTC posts a Payment Entry before it pays (QS-5) was answered on 9 Dec 2026: yes, DTC records the payment in the system as well as paying by bank transfer, so `paid_amount` is a reliable paid signal. (Round 6: the employee's own bell notices open the request on the portal page; the approvers' and HR's notices carry no link.)


### 9 Dec 2026, later: the review's fixes, then the new rule (every approval needs the employee's answer)

The new rule wins where it overlaps the review (design note 01b section 9d). What changed since the section above:

| Part | What |
|---|---|
| Review P1 | `advance_loans.get_payment_entry_for_employee` wraps hrms' Payment button (`hooks.py`, `override_whitelisted_methods`; Expense Claim and Leave Encashment pass straight through). The stock "Deduction from Salary" wrapper refuses too. Both refuse a declined, a not accepted, and (new) a not yet accepted request, under the request's row lock. Desk removes both stock buttons in those states. A Payment Entry made from the Payment Entry list is still not stopped (R-5). |
| Review P2 | The portal bell (`notices.py`) now shows our Employee Advance notices (type Alert and our fixed words; the approval sentence is told by its prefix because it carries the number of days). The employee's own notices link to `/hrms-employee?advance=NAME`, which opens that request. Mark all read clears only ours. The statement ceiling in `test_notices_076` went from 3 to 5 for `mark_all_seen` (one SELECT and one UPDATE more), still fixed, not per row. |
| Review P3 | "This was paid" only when a payment exists; "Tell an HR Manager" everywhere; the F2 deduction sentence; a cancelled request has its own sentence; the stale "tell an HR Manager before the money is paid" line is gone. |
| Review P4 | `page()` sends `next_month` from the site's date; the phone's clock is only a fallback. Tests for a disabled user and for the counts. |
| New: Accept | `advance_loans.accept_request` (door `hr_api.accept_my_advance`, POST, 60 an hour): own request only, approved, unanswered, in time. Records who and when (`alvoraa_accepted`, `_by`, `_on`). HR Managers of the company are told. |
| New: Not accepting this | Only while unanswered. HR cannot do it: `mark_not_accepted_by_hr`, its door and its notices are removed. |
| New: HR waits | `set_documents`, `create_deduction`, the payment wrapper and the stock deduction wrapper all refuse until `alvoraa_accepted`. Desk shows "Waiting for the employee to accept (by ...)" and no HR button. |
| New: lapse | `advance_loans.lapse_unanswered`, daily (`hooks.py`). Per company with a rule set, closes approved requests nobody answered by the last day (approval date plus the days). Records Not accepted with no person and no note, tells the employee and the approvers and HR Managers of that company. Re-reads under the locks (an answer that came in wins), skips answered, paid and closed ones, commits one request at a time and logs one bad row without stopping. |
| New: the days | Company field `alvoraa_accept_days` ("Days the employee has to accept an approved request", 1 to 60, empty means **7: the coordinator's default, not a client figure**). It is not counted as "a rule set exists", so a blank company is not pulled into the rules. |
| New: the tick | `alvoraa_hr_may_mark_na` is removed by `after_migrate` (the same `delete_custom_fields` route as the old open-loans field; tested). |
| New: patch | `patches/v1_0/advance_accept_existing_095.py` marks every request approved before this release as accepted on its approval day, so HR is not locked out of requests in flight and the lapse job does not close them. **Must run on dev and main before the first lapse job.** |
| Notices now | Sent (approvers); Approved (employee, with the days); Declined (employee); Accepted (HR Managers, loans and advances); Not accepted (approvers and HR Managers; the employee); Lapsed (the employee; approvers and HR Managers). The two "marked by HR" notices and the "loan approved" notice to HR are gone. |

Differences from prototype v8 added by this rule: the answer screens (Accept, the confirm, "Answer by", "Needs your answer"), the lapse screen and Desk's waiting line are not in v8 (Surbhi's 9 Dec rule post-dates it). Earlier deviations 3 to 8 stand; deviation 5 (HR's checklist sentence) and 6 and 7 (HR's box and dialog) are moot because HR no longer marks.

Not done / open: the spec's F4 also refused a loan whose documents were not ticked; not built (not asked). QS-5 is answered (9 Dec 2026): DTC records the payment in the system as well as paying by bank transfer, so `paid_amount` is a reliable paid signal and the reviewer's P2 point 3 is closed by that answer, not by code. DTC's Loan Approver is Vaneet Garg (HR-EMP-00412, CFO, Active, read from dtc.alvoraa.co on 9 Dec); the role is given at switch-on. After the employee has accepted, the answer is final (see 01b 9d).

## Round 6 (9 Dec 2026)
- **P1.** `_refuse_if_closed` returns early for a request outside this slice (no Kind, company with no policy), using `in_scope`. A plain stock advance can be paid and deducted from Desk as before. Test: `test_a_stock_advance_outside_the_rules_is_paid_and_deducted_as_before` (also broken and restored).
- **F4 built.** An accepted loan cannot be paid until Documents received is ticked, when the company's policy lists documents. The payment wrapper refuses, and the Desk script removes the Payment button. A loan in a company with no documents named is paid as before.
- **Patch test.** `TestTheGrandfatherPatch` now also covers: a request with a Kind is accepted; a request with no Kind is left alone; run twice changes nothing more.
- **Notice wording (P4).** Our notice rows are still told apart by their exact English words, not by a hidden marker: a marker in a Notification Log field (link or email_content) would show in Desk or in emails, which I did not want to guess at. To make that safe the notice text is now stored in English, untranslated, so a sender with another language cannot break the match. The approval sentence now says "accept it or choose Not accepting this", the same words as the button. Everyone is English today (ALV-462 is the open decision).
- **Not built, waiting for Surbhi:** a Payment Entry check (review P2-1, Payment Entry made straight from the list skips the accept rule).
