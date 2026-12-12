# Slice 174 — test report (step 4)

Worktree `.claude/worktrees/174-loan-opening-balance`, branch `slice/174-loan-opening-balance`, tested at HEAD `04293daa9` plus the coordinator's doc commit `23fa5ca8d` (doc only). Stack `a174-*` (Frappe 16.35.0), site `test_site`, schema from this branch's code (the engineer ran `bench migrate` from it). Made-up people only. Local only: nothing pushed or deployed.

## Verdict: **Pass with known defects** (one P2, three P3/P4; none touches money or privacy on the happy path)

## Defects (for the engineer; I changed no production code)

| # | Sev | What | Steps | Expected / actual |
|---|---|---|---|---|
| D1 | **P2** | A typed total can hold a worker for minutes | A Loan Approver types `1e400000` (8 characters) as the total on Confirm. `advance_opening._whole` does `int(Decimal(...))` | Expected: refused at once ("type a whole number"). Actual: building a 400,000-digit integer took **17.4 s** here (1e100000 = 1.1 s, 1e200000 = 4.1 s; 1e1000000 did not finish in 100 s). The cost grows with the square of the exponent. Only a Loan Approver (or HR Manager for file cells, **not checked**) can reach it. Fix idea: refuse text longer than about 15 characters before `Decimal`. Pin test written: `test_defect_a_typed_total_with_a_huge_exponent_is_refused_at_once`, marked `expectedFailure`; remove the decorator when fixed. |
| D2 | P3 | The engineer's tests need an empty site; the timing run left 500 live rows behind | Run `test_advance_opening_174` on `test_site` as I found it | `test_site` held 500 live opening advances + 500 `Loan EMI` rows from the 500-row timing run (their employees already deleted). **11 of 57 tests failed** (`500 != 0`) because they count every opening row on the site. I deleted the leftovers (my own stack) and the module then passed 57/57. Fix: have the timing script clean up, and scope the `count(DT, alvoraa_opening=1) == 0` asserts to the fixture people. |
| D3 | P4 | A batch id can be probed | Batch ids are sequential (`OB-2026-12-401`). `confirm_batch` answers "not found" for a missing id but "people from a company you are not a Loan Approver for" for another company's batch | Tells a Loan Approver that a batch exists in another company (no names, no figures). Inferred from the code; not tested. |
| D4 | P4 | `test_held_day_085`: 6 failures, all "the backfill script is not at /home/frappe/frappe-bench/scripts/alv392_held_backfill_grace.py" | Run the module on `a174-bench` | The `a174` container does not mount the repo `scripts/` folder. Environment, not this slice (inference: this slice touches nothing under `scripts/` or the held-day code; the failure text names the missing file). The other 46 pass. Needs a run on a stack that mounts `scripts/` to close it. |
| D5 | P3 | Owed-today list: the **Open** buttons sit below each row (overlapping the next row and the pager) instead of on the row's right | Desk `/app/old-loans-and-advances` → **Loans and advances owed today** as HR Manager (shot 09) | Expected: Open on the row's right, one line (compact, right-aligned actions rule). Actual: misplaced. Seen by the lead in the screenshot. |
| D6 | P4 | Employee card: the **What happens** column is empty for every month | ESS → Request Advance → the old loan (shot 08) | Only the current month carries "Due this month"; when no month is current the column is blank but still takes a third of the width. Expected: match prototype-v2 — hide the column or narrow it when it has nothing to show. |
| D7 | note | HR import step 2 heading reads "Pick the first month taken from salary" | Shot 01 | The user removed "taken from your salary" from the employee screen; whether the HR wording changes too is waiting for her answer. |

Not defects, for the record: the blocking-loan message keeps the record number in brackets (user decision 11 Dec, commit `23fa5ca8d`). The stack's `sites/assets/alvoraa_portal/js/ess/portal.js` was an old copy (no "Started before Alvora"), so the first browser look showed the old card; I copied the branch's two JS files into that stack's assets and the card was right. That is a stack artefact; a real deploy builds assets.

## Commands run (one module at a time, `docker exec a174-bench bash -lc 'cd /home/frappe/frappe-bench && bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.<m>'`)

| Module | Result (Ran it) |
|---|---|
| test_advance_opening_174 (engineer's) | first run on the polluted site: Ran 57, **FAILED (failures=11)**, see D2. After cleaning: **Ran 57, OK** (247 s) |
| test_advance_opening_174_qa (mine, new) | **Ran 14, OK (expected failures=1)**: 13 pass, 1 is D1 |
| test_advance_rules_095 | two summaries, read both: **Ran 34 OK** and **Ran 10 OK** |
| test_advance_access_095 | Ran 27, OK |
| test_advance_hr_payroll_095 | Ran 23, OK |
| test_advance_na_095 | Ran 49, OK |
| test_advance_qa_095 | two summaries: **Ran 49 OK (expected failures=1, as before)** and **Ran 2 OK** |
| test_held_day_085 | Ran 52, FAILED (failures=6), all D4 (environment) |
| test_alv625_626_deduction | Ran 18, OK |
| test_alv625_627_js | Ran 10, OK (node present, so none skipped) |
| JS/DOM, `node scripts/run_dom_tests.js` | before my test: 54 run, 0 not run, 0 failed. After adding mine and raising the expected count to 55: see the last line of this file |

DOM setup: `npm ci` in the worktree root (`node_modules` is git-ignored; `git status` stayed clean). Not run: the full Python suite (usage discipline: modules touched plus neighbours only), `test_alv625_627_js` aside no other JS-in-python modules.

## Proof that new tests can fail (break tests, switched off in-process from stdin, nothing edited)

| Test | With the rule on | With it switched off |
|---|---|---|
| `test_sec3_*` (draft and sent rows by five doors) | 2 ran, 0 failed | row rule off: **2 failed** |
| `test_ops15_a_failure_on_a_late_row_...` | 1 ran, 0 failed | `frappe.db.rollback` made a no-op: **1 failed** |
| `test_sec4_a_batch_that_spans_two_companies_...` | 1 ran, 0 failed | company check off: **1 failed** |
| DOM `portal_advance_opening_174_test.js` (page text altered in memory) | 34 pass | note text and "Due this month" changed: **3 failed** (31 pass) |
| Engineer's own break tests (importer cannot confirm, draft door, message prefix) | reported in `03`; **not re-run by me** | |

## Coverage: AC to test (the engineer's file is `E`, mine is `Q`; both modules passed as above)

| AC | Test | Result |
|---|---|---|
| 1, 2 | E `test_ac_1`, `test_ac_2` (System Manager without HR Manager refused, line manager, HR User, Guest) | pass |
| 3 to 13, 15 | E `test_ac_3` … `test_ac_13`, `test_ac_15` (shape, bad values, total, left/ID/company, duplicate, open loan, own ID, plain deduction listed/refused, slip month, nothing saved on one bad row, no account) | pass |
| 14, 52 | **not adopted** (user decision 11 Dec) | n/a |
| 16 to 20 | E `test_ac_16` … `test_ac_20` | pass |
| 21 to 27 | E `test_ac_21` … `test_ac_27`; Q `test_sec4_*` (two-company batch needs a Loan Approver of both; importer who is also a Loan Approver refused; wrong total leaves no amount in the log; one approver locked, the next is not) | pass |
| 28 to 35 | E `test_ac_28_29` … `test_ac_35`; Q `test_ops15_...` (fifth of six rows fails, earlier cancelled plain rows come back, 0 live, error log has no name or amount) | pass |
| 29, 49 (slip) | Q `test_ac_29_49_a_real_slip_...`: a real Salary Slip shows Loan EMI 5,500 and Advance Recovery 2,000 from the deduction rows; the Salary Components and Workings feed (`_feed_loans`) and `check_slip_matches_report` agree. **Not done:** comparing the whole report output before and after a confirm (only the loan feed is compared) | pass, partly |
| 36 | **engineer's own figure only**: 500 rows, Confirm 19.1 s. I did **not** re-measure; 1,500 rows **not run** (the cap is 1,000) | untested by me |
| 37 to 41, 43 | E `test_ac_37_38` … `test_ac_43` | pass |
| 42, 44 | DOM test (34 checks: chip, "5 of 10 paid", only the months to come, "Due this month" only, exact bottom note for loan and advance, no signed/batch/importer word) and the browser pass below. **AC-44 phone at 390 px: not checked** | pass / not checked |
| 45, 47, 48 | E `test_ac_45_48`, `test_ac_45_pages…`, `test_ac_47`; Q `test_sec10_the_owed_page_is_open_to_exactly_the_three_roles`; browser: line manager and HR User see "Not permitted" | pass |
| 46 | Q: the owed list is a Page with no Report, so there is no export to refuse | pass |
| 50, 51 | AC-50 seen in the browser ("Nobody owes anything yet"); Q `test_ac_51_...` (Signed "No" passes check and confirm, counted) | pass |
| 53, 54, 56 | E `test_ac_53`, `test_ac_54_56` | pass |
| 55 | all five `*_095` modules above, unchanged | pass |
| 57, 58 | E `test_ac_57_58`, `test_the_audit_rows_hold_fixed_words…` | pass |
| 60 | Q `test_ac_60_...`: `after_migrate` run twice; same Custom Fields; an existing plain advance unchanged and `alvoraa_opening` 0. The real DTC copy and a second `bench migrate` on it: **not run** | pass / gap |
| 61 to 65, 67 | release and rehearsal gates (backup restore, rehearsal, 24-hour check, three-way landing, `is_private` search, F&F receivable) | **not run, human checklist** |
| 66 | the build report `06` is not written yet | gap |
| 68 | inside `test_advance_qa_095` ("report Summary" closed), which passed | pass (inference from that module) |

## SEC, PRIV, OPS

| Item | Test |
|---|---|
| SEC-1 | E `test_ac_2`; Q `test_sec1_a_system_manager_who_also_holds_hr_manager_may_import_but_not_confirm`; Q `test_sec1_every_method_that_changes_something_accepts_post_only` |
| SEC-2 | E `test_ac_53`, `test_a_request_the_employee_sends_still_works…`; all `*_095` modules |
| SEC-3 | E `test_ac_17`, `test_ac_18`, `test_the_employees_own_list_never_returns_a_draft_or_sent_row` (also `hr_api.get_requests_history`); Q `test_sec3_*` (Draft: only the maker reads; Sent: the maker and Loan Approvers of company A, never the borrower, never the other company's approver, the line manager, HR User, another HR Manager, a System Manager; by `has_permission`, `get_list`, `client.get`, `client.get_count`, `getdoc`). **REST over real HTTP: not run**; the same document functions were called in-process as each user |
| SEC-4 | E `test_ac_21` … `test_ac_26`; Q `test_sec4_*` |
| SEC-5, 6, 7 | E `test_ac_32` … `test_ac_35`, `test_ac_10`, `test_ac_11`, `test_ac_29` |
| SEC-8 | E `test_ac_3`, `test_ac_4`, `test_ac_16` |
| SEC-9 | **not adopted** (scan dropped) |
| SEC-10 | E `test_ac_45_48`; Q `test_sec10_…` |
| SEC-11 | E `test_ac_57_58`, audit-row tests; Q error log and Access Log hold no name or amount |
| SEC-12 | E `test_ac_54_56`; the nightly lapse job and the decline/accept doors: E `test_a_loan_approver_cannot_decline…`, `test_the_nightly_lapse_job_never_closes_an_old_row` |
| PRIV-1, 2, 3, 5 | E `test_ac_1`, `test_ac_47` (small groups joined, no name), `test_ac_31`, `test_ac_37_38`; DOM (card has no signed/scan/batch word) |
| PRIV-4 | **untested control by design**: a switch-on checklist, not code |
| OPS (adopted) | OPS-2/3/4/10/15/16/18/20 covered by the tests above; OPS-17 by `test_ac_26`; OPS-13/14/21 by `test_ac_3` and the engineer's timing (not re-measured by me); OPS-12, 22 to 25 are release steps, **not run**; OPS-7, 8, 9 (scan, downloads, upload limit) not adopted |
| Not covered at all | the 10-uploads-an-hour limit and 01c worries 2 and 3 (branch-scoped HR, Deleted Document) were not adopted or decided |

## Browser pass (headless Chrome 'puppeteer-core' against the a174 site, `bench serve` on port 8174; Ran it)

Screens in `/private/tmp/claude-501/s/491756322270/scratchpad/shots174/`. Flow, as made-up people:
1. HR Manager (Desk, `/app/old-loans-and-advances`) uploads a CSV of two rows, first month Jan 2027: check screen shows "2 rows ready, 0 rows refused, 1 of 2 signed sheet held, Total still owed ₹ 33,500, Monthly deduction ₹ 7,500", the history line, then **Send** gives "Waiting for a second person" (shots 02, 03).
2. A different Loan Approver opens the page: sees the batch with count, monthly total and first month and **no batch total**; a wrong total gives "The total you typed does not match this batch, so nothing went live…" with no figure and no direction (04, 05). The right total, 33,500, took it live (06); the database then held `Loan EMI` 5,500 and `Advance Recovery` 2,000, both submitted.
3. The employee card on the ESS portal (`/hrms-employee`, Request Advance): "Loan ₹55,000 · Repaying · Started before Alvora", "5 of 10 paid. Still to pay back: ₹27,500", months Jan to May 2027 with month and amount only, and the bottom note word for word (07, 08). This matches prototype-v2.
4. HR owed list: two people by name, owed ₹33,500 (09). Line manager and HR User opening the page: "Not permitted" (10).
Not done: a click-through of Delete, the "Rows in this batch" dialog and the refused-rows view in the browser; the phone width; a screen reader pass.

## Human checklist (not automated)
Restore drill and rehearsal on a copy of the real data (AC-61 to 63); 24-hour check after go-live (AC-63); landing proof and `is_private` search (AC-64, 65); F&F checklist item (AC-67); phone at 390 px (AC-44); 1,000-row timing (AC-36); counsel and privacy-notice checklist (PRIV-4); REST over real HTTP as each persona; HR Manager with branch scope (01c worry 2).

## Subtract pass
I removed nothing from the engineer's module. In my module I dropped a planned "30 loans and 2 advances" CXO test (the engineer's small-group test already proves the joining) and a planned 300-row fixture (building people costs about 5 minutes per 40; the late-row rollback test covers the same code path at row five of six).

## What I added
`tests/test_advance_opening_174_qa.py` (14 tests), `alvoraa_portal/tests/portal_advance_opening_174_test.js` (34 checks, registered in `scripts/run_dom_tests.js`, expected count 54 to 55). Fixtures: I did not hand-build any record the app builds; the slip test uses a real `Salary Slip`. It creates an empty holiday list, a holiday assignment and fiscal years (this site has none) and removes them afterwards. It also resets the two people's pay assignment.

DOM run after adding the slice 174 test (lead, 11 Dec 2026, `node scripts/run_dom_tests.js` in the worktree): **55 run, 0 not run, 0 failed.**
