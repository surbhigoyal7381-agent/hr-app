# Slice 175 · test report (release 1 only)

Tester: test automation engineer. Risk tier 1 (money). Date 12 Dec 2026. Local only: nothing pushed, deployed, or touched outside stack `a175-*`.
Code read and run: worktree `.claude/worktrees/175-loan-one-click-payout`, branch `slice/175-loan-one-click-payout` (engineer's 64403a212, bec57a2e9, 8981756d6 on origin/dev c4acd35b5; my commit adds tests only). Site `test_site` on `a175-bench`, Frappe 16.35.0, schema from this branch's code. One module at a time. Made-up people only.

**Verdict: Pass with known defects.** No P0/P1. Six P3/P4 findings below; the engineer's notes are wrong in one place (D-3). Release to DTC is still blocked by counsel Q1 (unchanged).

## Defects and findings (first)

| # | Sev | What | Steps | Expected | Actual |
|---|---|---|---|---|---|
| D-1 | P3 | `record_payment` with date `0000-00-00` is a server error | HR calls `record_advance_payment` with `paid_on=0000-00-00` (HTTP: 500 `TypeError`, `http-doors-175-output.txt`) | A plain refusal "Choose the date you paid X." | `getdate` gives None, then `day > today` raises TypeError (`advance_loans.py` L1483). Kept as `expectedFailure` test `test_defect_a_zero_date...`. Nothing saved. |
| D-2 | P3 | Desk bar for "accepted but deduction not made" leaves out the slip sentence | Open `HR-EAD-...` of QxEsha on Desk (`shots/desk-advance-deduction-not-made.png`) | AC-13 and prototype-v2: "... A salary slip for Jan 2027 is already submitted (SAL-SLP-xxxx), and only HR can decide ..." | "QxEsha accepted on 12 Dec 2026, but the deduction was not made. Only HR can decide what to do. Use Create deduction. ..." (generic, no slip) |
| D-3 | P3 | Dialog says "his card"; notes say it was changed to "their" | Desk, Record payment dialog (`shots/desk-record-payment-dialog.png`) | Notes (blocker 2) say "their"; a woman borrower should not be told "his" | Text is "... will see this date on his card." Notes are wrong; the wording decision is still open. |
| D-4 | P3 | Card months are spelled out, prototype uses short | ESS card, loan waiting for payment | Prototype-v2 and AC-42/43: "Feb to Jul 2027", "from Feb 2027 to Jul 2027" | "January 2027 to June 2027"; the waiting-for-documents line stops at "from January 2027." (no end month). Prototype parity rule: needs her yes or a change. |
| D-5 | P3 | Desk status pill says **Unpaid** on a request HR has recorded as paid | Record payment on a loan (`shots/desk-loan-paid-after-click.png`): bar says "Paid on 12 Dec 2026, by Cash", pill and "Paid Amount 0.00" say Unpaid | Prototype pill "Submitted" | Stock status reads `paid_amount`, which release 1 never sets. Contradiction on one screen. Also in lists. |
| D-6 | P4 | AC-59 query as written counts more than the cards show | Seed a closed loan with a deduction and no payment | "Count, HR records each one" | Count includes the closed loan (card says nothing, AC-48) and, unless filtered, every slice-174 opening row. My test pins the counts to the cards (`test_ac59...`, `test_ac59_the_release_count_leaves_opening_rows_out`). The release note should give the query with `alvoraa_opening = 0` and say closed loans are in the number. |
| D-7 | P4 | Empty "Paid by" on the dialog gives Frappe's generic "Missing Values Required" | Desk dialog, Record payment with Paid by empty | AC-19 "Choose Cash or Bank transfer." | Generic box naming "Paid by". Server message is right (tested). Also paid-advance card lacks the bottom note of the prototype. |

## Real browser (Chrome via puppeteer-core, 127.0.0.1:8175, real login, real server)
**Fixture trap found:** the stack's `sites/assets/alvoraa_portal` is a stale copy from 21 Nov, so a plain browser run shows the OLD portal (chip "Unpaid", no new card). I answered every `/assets/alvoraa_portal/` request from the worktree (`pup/lib.js`, scratchpad) so the browser ran the slice's code. Anyone who browser-tests this stack without that is testing old code.
- Desk (laptop 1280): before-tick bar and primary button, tick toast "Done. Documents received and deduction made: ₹ 5,300 a month, Jan 2027 to Jun 2027.", Record payment dialog, empty submit refused, toast "Payment recorded: paid on 12 Dec 2026, by cash. QxAarav's card now says Paid on 12 Dec 2026.", bar after, "Change payment record" under HR menu and its dialog. All worked.
- Phone (390 px, mobile emulation): loan waiting documents, waiting for payment, paid; advance waiting, paid; needs-answer and Accept sheet ("Your EMI starts with the January 2027 salary."). Compared by eye and by text with `prototype-v2` screenshots in the same folder; differences are D-2, D-4, D-7, amber instead of grey chip, table header "What happens" (older wording) vs "Status".
- Screenshots: `shots/` (38 files; `prototype-v2-*` are the references; `phone-*` and `desk-*` are the build; sample people, not dev data).
- Not done: laptop-width ESS, dark theme, a real slip-warning dialog (AC-3) in a browser, Home strip in a browser (Home rows tested in process only).

## Runs (all by me, today)
| Command | Result |
|---|---|
| `bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_advance_payout_175` | Ran 42, OK (256 s) |
| `... test_advance_payout_175_qa` (new, mine) | Ran 16, OK, 1 expected failure (D-1) |
| `... test_advance_access_095` x2 | Ran 27, OK; Ran 27, OK. Did not fail again. |
| `... test_advance_rules_095` x2 | Ran 34 + Ran 10 (second batch summary), OK; same again, OK. Did not fail again. |
| `node scripts/run_dom_tests.js` | 56 run, 0 not run, 0 failed (was 55; mine is the 56th) |
| `node alvoraa_portal/tests/portal_advance_payout_175_test.js alvoraa_portal/alvoraa_portal/www/hrms-employee.html` | 47 passed, 0 failed |
Not re-run by me: the other 095/174/625 modules and the three CI checks the engineer lists; I take no number from the engineer for those. Full suite not run.

## Break tests (each: break in the committed file, run that one test, `git checkout` it back; `git status` clean after)
| Test | Break | Result | Right reason? |
|---|---|---|---|
| DOM waiting chip | waiting branch removed in `advChipWords` | 4 FAIL (chip says Repaying/Deducted) | yes |
| DOM Accept sheet | sentence removed | 2 FAIL (names missing) | yes |
| DOM table words | old "Will be taken..." back | 3 FAIL | yes |
| DOM paid chip | date dropped | 2 FAIL | yes |
| `test_ac23_frappe_client_set_value...` | PAID_ON/PAID_BY out of SERVER_FIELDS | FAIL at the Administrator leg ("not raised") | yes. HR and SM legs are also stopped by role permission, so only the Administrator leg proves the guard. |
| `test_a_live_opening_row_is_refused...` | opening check off in `_hr_checked` | ERROR (a different refusal, ValidationError "has not accepted", replaces the PermissionError) | partly: the test fails, but a second guard (acceptance) still stops the row. Defence in depth, not a hole. |
| `test_ac65_ten_ticks...` | tick builds the row for the first employee | ERROR (hrms refuses a duplicate Additional Salary) | partly: caught by stock hrms before my assertion. |
AC-58, AC-59, AC-60 are recorded facts, not guards, so no break test applies; their asserts tie the count to the card.

## AC coverage (release 1)
| AC | Test | Result |
|---|---|---|
| 1-9, 10-12b, 14-16, 18-27, 32, 33, 57 | engineer's `test_advance_payout_175` (break-tested by the engineer, B1-B11; failure text not read by them) | pass (42 OK) |
| 13 | engineer data half; bar seen in browser | **D-2** |
| 17 | `test_ac10_...` | pass |
| 23 (more doors) | `test_ac23_frappe_client_set_value...`, `..._save...`, HTTP PUT/set_value as HR and SM | pass (HTTP refusal for HR/SM is role permission; guard proven only in process) |
| 42-46, 48 | `portal_advance_payout_175_test.js` (47 checks) + browser | pass; D-4 months wording |
| 47 | DOM sheet test + browser | pass (loan and advance) |
| 49-52, 54, 55 | engineer's tests; 55 re-done with a REAL live 174 row: `TestRealOpeningRows` (4 tests): tick, tick confirmed, record, create deduction, both HTTP wrappers refused; accept refused; no second deduction, no Payment Entry; no Home row; hand-made Payment Entry refused | pass. AC-55 is no longer blocked: 174 is in this branch. |
| 51 | not built (engineer's blocker 3) | gap, decided |
| 56 | HTTP (below) for record_advance_payment, tick, accept | pass |
| 58 | `TestFullAndFinal` (2 tests) | **recorded, for the user:** after a ticked, paid loan with one EMI month over, the card says ₹26,500 still owed; Full and Final's receivable figure (`get_account_and_amount`) is **₹0**, so the balance is not recovered. If a submitted Payment Entry sets paid_amount (simulated by setting it to 30,000), Full and Final asks for the **full ₹30,000**, ignoring EMIs. A new Full and Final statement carries an unsettled "Employee Advance" row with no figure. Same as ALV-654; no code change here. |
| 59 | `test_ac59_...` (7 states) | pass; D-6 |
| 60 | `test_ac60_...` (>3 days old) | pass |
| 63 | not automated (grep of the diff by the engineer; I did not repeat it) | untested control |
| 64 | existing 095 test stays green (rules module x2) | pass |
| 65 | `test_ac65_ten_ticks...` | pass |
| 28-31, 34-41 | release 2, not built | n/a |

## Doors over real HTTP (`shots/http-doors-175.py`, output `shots/http-doors-175-output.txt`; token auth against `bench serve`)
0 unexpected lines. `record_advance_payment`: no login 403; borrower, colleague, Loan Approver, HR User, System Manager, HR of company B all 403 "This request was not found."; request unchanged after. GET 403; unknown name 403; future date and Cheque 417 in words; zero date 500 (D-1). HR of the company 200, then change to Bank transfer 200. Tick refused for the same six callers; accept of someone else's request refused for colleague, HR, SM. `accept_my_advance` with extra `amount=999999, salary_month, paid_from, ...` returned 200 and the Additional Salary was ₹3,000 "Advance Recovery" for this month (extra arguments ignored). `frappe.client.set_value`, REST PUT of Paid on/by by HR and SM: 403 (role permission). REST insert carrying Paid on by an employee: 417 for a different reason (no Kind), so not proof of the field guard; the in-process test is. Company `alvoraa_payout_mode`: HR 403 "Only a System Manager can change how a loan payout is recorded."; HR User and Loan Approver 403 role; System Manager got 417 "should be one of HR records the paid date" (the guard let him through; there is only one option, so a positive System Manager change cannot be shown until release 2).
`get_advance_page` sends `Cache-Control: no-store` (OPS-5, curl).

## SEC / PRIV / OPS map
SEC-1 AC-25 + HTTP · SEC-2 TestRealOpeningRows · SEC-3 AC-23 + client doors (Data Import "update" not run; it saves through the same document, **inference**) · SEC-4 AC-14, 15 + HTTP extra-args · SEC-5, SEC-6 release 2, n/a · SEC-7 AC-6, 7, 8 · SEC-8 AC-32 + HTTP (positive SM case not testable, one option) · SEC-9 AC-33 · SEC-10 AC-22 · SEC-11 AC-20, 27 · SEC-12 AC-24 + HTTP GET.
PRIV-1 AC-48, 62 + browser (card text carries no entry, account) · PRIV-2 **gap**: the loan purpose is not asserted absent from the Comment, Error Log or Home row (AC-12 checks amount and name only); AC-40 is release 2 · PRIV-3 AC-52 · PRIV-4 **untested control** (diff grep only).
OPS-1 code review only · OPS-5 curl above (not a test in the suite) · OPS-6 AC-48 · OPS-7 AC-6 · OPS-8 AC-7, 8 · OPS-10 not testable here (DTC data; **gap**) · OPS-12 AC-12/24 (a security-log line is asserted; log has no names, **inference** from `refuse`) · OPS-13, 17, 18 AC-57 (engineer's two migrates; I did not migrate) · OPS-14, 15, 19 release steps, not run · OPS-20, 21 met (opening refusal per entry point).
NFR 2.5 s budget: **not measured**. No query count, no volume run.

## What a human still checks
Slip-warning dialog and Create deduction dialog in a browser; Home strip in a browser; laptop-width and dark ESS; Hindi (not built); wording decisions D-2 to D-5 by Surbhi; the AC-59 count on DTC and Grace before release.

## Subtract pass
Removed my own always-true callout assertion in the DOM test. Kept the `expectedFailure` test (it is the evidence for D-1). Nothing else removable.

## Left behind
Seeded made-up people and requests remain on `a175` `test_site`; `a175-bench` server stopped, containers still up. Scratch scripts (seed, puppeteer) are in the session scratchpad, not the repo. Committed in the branch: the DOM test, the QA module, `run_dom_tests.js` (+1 expected test), this report and `shots/`.

## Option A browser check (12 Dec 2026)

Real headless Chromium (Playwright, the video kit's `lib.js`) against the a175 stack, `test_site`, made-up people only. Closes review finding M2. Labels: **proven** = I saw it on screen or in the response this run; **not checked** = I did not look.

**Setup, and two traps found.**
- Bind mount proven: `a175-bench` mounts this worktree's `alvoraa_portal` (and `hrms`, `alvoraa_goals`).
- **Stale built assets (proven):** the stack's `sites/assets/alvoraa_portal` is a 21 Nov copy with no `js/ess/`. The kit's `serveAssets` answers every `/assets/alvoraa_portal/` request from the worktree files, so the browser ran the current `portal.js`. No `bench build` was run.
- **Stale server process (proven):** the first run showed no `loan_reminders` part in `get_inbox`, though `hr_home_rows` returned both rows in the bench. The a175 server runs `--noreload` and was started before the Option A code. I restarted the a175 `bench serve` only; after that the part appeared. A tester who sees "Nothing waiting" on this stack must restart the server first.
- Data: `reset.sh hr`. Rohan: loan of ₹30,000, fully repaid (last EMI Oct 2026). Isha: advance of ₹4,000 accepted, no deduction because a Dec 2026 slip is already submitted. Signed in as the HR Manager (a095.hr).

**Results (all proven, 1280x800).**
| Check | Result |
|---|---|
| HR Home "Pending for you" | "2 waiting". Row 1: "Rohan S043's loan of ₹30,000 is fully repaid (last EMI Oct 2026). Give back the documents, then tick Documents returned." Row 2: "Isha S043 accepted an advance of ₹4,000, but no deduction was made. A salary slip for Dec 2026 is already submitted. Open the request to decide." Both tagged "Loan or advance · waiting 0 days", button "Open". Oldest first (Rohan, then Isha). Pass |
| Bell number | 2 with the reminders, 0 without (after `reset.sh base`, the same HR user). Equals the list count. Approvals badge stayed 0. Pass |
| Tap row 1 / row 2 | Opens `/desk/employee-advance/HR-EAD-2026-00276` (Rohan) and `.../00277` (Isha). Right form each time. Note: this Frappe redirects `/app/...` to `/desk/...`; the route the server sends is `/app/employee-advance/<name>`. Pass |
| Employee (non-HR, a095.e1) and the loan approver (a095.la) | "Nothing waiting on you", no `loan_reminders` row, bell 0, `may_review` false. Pass |
| **One request counted twice (proven, a finding)** | The accept bell notice for HR was not in the log because the stack has no queue worker (`_notice` enqueues). I wrote the same notice through Frappe's own `make_notification_logs` for Isha's request. Result: bell **3** = 2 reminders + 1 unread notice about the same Isha request. So an accepted request with no deduction counts twice until HR opens the notice. Not wrong, but the number is not "number of requests". **Decision for Surbhi.** I removed the test notice afterwards. |

Not checked: phone viewport, other languages, the bell dropdown list itself, a System Manager (CXO) view, query counts (covered by the unit tests, not this run).

Screenshots in `shots/`: `option-a-hr-home-with-notice.png` (2 reminders + 1 notice, bell 3), `option-a-hr-home-no-reminders.png`, `option-a-tap-rohan.png`, `option-a-tap-isha.png`, `option-a-e1-home.png`, `option-a-la-home.png`. The plain "2 reminders, bell 2" shot was overwritten by mistake; the numbers above were read from the same run's text.

Put back: `reset.sh base`; test notice deleted. The a175 server was restarted (a175 only).
