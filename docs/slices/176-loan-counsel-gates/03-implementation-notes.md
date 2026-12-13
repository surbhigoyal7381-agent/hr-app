# Slice 176 (ALV-664): loan counsel gates. Implementation notes

**Worktree:** `/Users/mac/hr-app/.claude/worktrees/176-loan-counsel-gates`, branch `slice/176-loan-counsel-gates`.
**Built on:** `origin/dev` `82dd60321` (rebased once at the start). `origin/dev` has since moved to `76cdc5289`; see "What else moved".
**Stack used:** local only, the `a176-*` containers on port 8176, seeded from a `--single-transaction` dump of the a175 test site. Nothing was pushed, nothing was copied into a shared stack, nothing on dev or production was touched.
**Risk tier:** 1 (pay deductions and a file of signed paper).

Labels used below: **proven** (I ran it and read the result), **inferred** (read from code, not run), **not checked**.

## 1. What was built, by story

| Story | What it does now | Mechanism and why |
|---|---|---|
| US-1 | Accepting a request and ticking Documents received deduct nothing. `_deduct_at_accept` is deleted. | Delete. The deduction moved to one gate. |
| US-2 | Record payment asks for proof: a bank reference (UTR, 6 to 30 letters and digits, stored in capitals), or for cash a ticked "I hold the signed receipt" plus the date on it. One save stores the proof and starts the deduction. | Extend `record_payment`. Eight new server-owned fields (`_ro`, all in `SERVER_FIELDS`), so no other door can write them. |
| US-3 | The deduction starts in the first salary month after today that no submitted slip covers (`first_open_month`). There is no month argument and no "go on anyway". | Replace. `_first_month`, `_month_start`, `needs_confirm` and `confirmed` are deleted. |
| US-4 | HR can change a payment record until a submitted slip has taken the deduction (`_slip_took`). The month never moves. | Extend `record_payment`. |
| US-5 | An old loan or advance with "Signed sheet held = No" goes live **on hold**: shown, nothing deducted (`_make_live`). "On hold" is computed (`is_on_hold`), never stored. Both kinds are held (Q-H). | Extend the 174 confirm path. |
| US-6 | Confirm signed slip: date, how signed, a witness for a thumbprint, and a scan. One save stores the scan, writes the facts and starts the deduction (`release_hold`). | New function on the same gate (`_start_deduction`). |
| US-7 | The scan is a private File with no parent, owned by Administrator, random name, opened only through `open_slip_scan` (HR Manager of the company, not the borrower, no-store, one Access Log row per open). A clause in `file_has_permission` refuses a File attached to an old loan from the sidebar. | Configure plus one clause in hrms `employee_documents.py` (Q-I, approved). |
| US-8 | One A4 page, English and Hindi, from a Print Format; HR Manager gets the `print` right. Nothing is stored. | Print Format as a module file; one `ROWS` change in `advance_access.py`; font line in `deploy/Dockerfile`. |
| US-9 | The employee card says what is and is not being taken. "Waiting for payment" means nothing is deducted. An old loan on hold says so and asks nothing of the employee. | Words from 01b, in `portal.js`; `_payout`, `_status_word`, `page()` send the new states. |
| US-10 | Desk form: Record payment dialog (with the first month shown before saving), Confirm signed slip dialog, Print slip, Open signed slip. Home: "payment not recorded", "payment recorded but no deduction", repaid-loan, and one row per batch of old loans on hold. | `employee_advance_loans.js`, `hr_home_rows`, `next-home.js`, `portal.js` L9102. |
| US-11 | The import preview names the rows that will be on hold and says nothing is deducted for them. The owed list still counts a held loan and marks it. | `advance_opening.py` (`after`, `on_hold`, `_owed_rows`), the page JS. |
| US-12 | A leaver cannot have a payment recorded or a slip confirmed, and nothing is added to final settlement. | New `check_borrower_active` steps (`payment`, `slip`). |
| US-13 | No payload to the borrower carries the proof, the witness or the scan. | Fields not added to `page()`; tests read the real payload. |
| US-14 | Release safety (count, backup, rollback). | Release notes only. No code. I ran no count. |
| US-15 | A bank reference already used on another request of the same company is refused. | One query in `record_payment`. |

## 2. Files changed

Python: `advance_loans.py` (the core), `advance_opening.py`, `advance_access.py`, `hr_api.py` (five POST-only wrappers: `set_advance_documents`, `record_advance_payment`, `create_advance_deduction`, `release_advance_hold`, `open_advance_slip`), `inbox_api.py`, `hrms/hrms/alvoraa_employee_documents/employee_documents.py`.
Screens: `public/js/employee_advance_loans.js`, `public/js/ess/portal.js`, `public/js/ess/next-home.js`, the Old loans page JS.
Print: `alvoraa_portal/alvoraa_portal/print_format/loan_acknowledgment_slip/` (JSON plus `__init__.py`).
Image: `deploy/Dockerfile` (one `fonts-lohit-deva` install, late, with its own `USER root` / `USER frappe` pair).
Tests: two new modules (`test_loan_gates_176.py`, `test_loan_hold_176.py`), eleven old modules and five JS tests changed (section 5).

## 3. Acceptance criteria

The spec has 268 AC mentions across 15 stories; a line-by-line table is in the two new test modules, whose test names carry the AC numbers (`test_ac4_...`, `test_ac34_...`, `test_q_g_...`). By story:

| Story | Met by | Proof |
|---|---|---|
| US-1, US-3 | gate deleted from accept and tick; `first_open_month` | `test_loan_gates_176` (39 tests), OK |
| US-2, US-4, US-15 | `record_payment`, `_slip_took` | same module; break tests B1, B2 |
| US-5, US-6, US-7 | `_make_live`, `release_hold`, `open_slip_scan`, hrms clause | `test_loan_hold_176` (28 tests); break tests B3, B5, B6 |
| US-8 | Print Format file | one test renders its HTML; real PDF rendered with wkhtmltopdf and checked with `pdffonts` and `pdftoppm` (**proven**, Hindi letters show) |
| US-9, US-10, US-11 | card, Desk, Home, import-page words | five DOM/stub tests, all pass (60 browser tests, 0 failed) |
| US-12, US-13 | `check_borrower_active` steps; payload tests | `test_loan_gates_176` |
| US-14 | release notes only | **not done in code** by design |

**Not satisfied or not proven:** AC-84 (payload size with history, see section 6); AC-114 (Hindi wording needs counsel); the import page has no browser test.

## 4. Deviations from the approved strategy (each with why)

1. **`test_advance_rules_095.py` was damaged by my own earlier commit and repaired.** Commit `1412a455c` cut 44 tests from that file by mistake while I changed one helper. I found it when the module reported no result, restored the file from before that commit, and made only the two intended edits (the `accept` helper no longer patches the deleted function; the `patch` import is gone). **Proven:** the module now runs its tests again (see section 5). This is a good reason to read every diff stat before trusting a green run.
2. **The Desk "month closed" warning is gone from the dialog.** The strategy said the dialog would show the first month before HR saves. It does, but it works the month out in the browser from the browser's date, for that one line only; the server decides and the toast shows the server's answer. If the two ever differ, the server wins and HR sees the real month in the toast. **Inferred**, not checked in a real browser.
3. **Released card words.** 01b says "will come off your January salary". The card for a paid advance still uses the existing present-tense line ("is taken in one go from your {month} salary"). I kept it to limit the diff. Not a counsel point. **Intentional trade-off.**
4. **(Settled 13 Dec 2026, see section 9.)** Request form and "Waiting for approval" screens used to say "this month's salary" / "next month's salary".** 01b did not cover them, so I did not touch them. They are a promise made before approval, not before payment, but they can now be wrong by a month. **Temporary debt:** one wording change, needs the user's word on the text.
5. **Import page has no JS test.** The page JS changed (a pill and one paragraph). There is no DOM test for that page in the repo. **Not checked in a browser.**
6. **Hindi words on the slip are my draft.** The consent sentence is counsel's to approve (D3, AC-114). Until counsel approves the wording, do not print the slip for signature in production.

## 5. Tests

All run inside `a176-bench`, site `test_site`, one module at a time. Full detail, with the break tests, is in `04-test-evidence.md`.

| Run | Result |
|---|---|
| `test_loan_gates_176` | 39 tests OK |
| `test_loan_hold_176` | 28 tests OK |
| Old advance modules (rules 095, hr_payroll 095, na 095, qa 095, change 659, payout 175 and _qa, opening 174, old_balances 657 and _qa, reminders 175, 625/626, security 010, documents 078, 100) | all OK except 3 tests in `change_659_qa` (2) and `opening_174_qa` (1): a Fiscal Year overlap on the test site, in code this slice did not touch (**inferred** the same on `origin/dev`; not run there) |
| `node scripts/run_dom_tests.js` after the rebase | 60 run, 0 failed |
| CI static checks (api_paths, app_integrity, design_system, portal_handlers, portal_trays, undefined_js, tag_balance, portal_assets_gate, brand_spelling, no_demo_passwords) | all exit 0 |
| Break tests B1 to B6 | all fail with the fix removed; B6 first could not fail and was repaired (see evidence) |

## 6. The seven non-functional dimensions, against the code I wrote

| Dimension | Before / after | Why (checked against the final code) |
|---|---|---|
| Performance | Neutral | `page()` still makes one `get_all` plus the existing batch reads; the card gained fields on the same query. `hr_home_rows` lost the slip-window query and gained one `get_all` of held rows (grouped in Python). The first-open-month search is one slip query. Slip render measured at about half a second for one page (**proven**, section 5). Card payload size: measured only on a person with no requests (24 queries warm, 477 bytes, 1 s cold with 318 queries from first-touch caches). **Not measured with a loan on the card** (AC-84 open): the card gained about six small scalar keys (`on_hold`, `slip_confirmed_on`, `paid_on`, `paid_by`, and the payout state), **inferred** to add under 300 bytes per request. |
| Security | Improves | One gate. `ignore_permissions` literals in `advance_loans.py` go from 4 to 3 (the accept insert is gone), proven by the ceiling test. New write door (upload) and read door (scan) are POST, role-checked and row-checked, and refuse the borrower who is also HR. The scan File is private, unattached, owned by Administrator, random name. Residual risk: the gate trusts the UTR or receipt tick that HR types (the user accepted this). |
| Reliability | Improves | One transaction: proof and deduction together; no commit and no catch inside the gate. `release_hold` uses a savepoint, and on failure removes the file bytes from disk (the one thing a rollback cannot undo). A damaged PDF is turned into a plain sentence (a bug my own test found: Frappe raised a raw PDF parser error). |
| Scalability | Neutral | A few hundred old rows once, a few advances a month. No job, no loop of queries per person. |
| Maintainability | Improves | `needs_confirm`, `confirmed`, `how`, two month helpers and `_deduct_at_accept` are deleted. One month rule. One gate. |
| Data integrity | Improves, one named risk | A deduction can no longer exist without a recorded payment (or a confirmed slip), for new rows. Rows made before this change stay as they were (no patch, OPS-4); their card keeps the old words, and Home asks HR to record the missing payment. |
| Compliance / privacy | Improves | Counsel answers 1 and 2 are now code. New personal data (UTR, receipt facts, witness name, scan) is kept off every employee payload, every list and every log line. **Not done:** retention (5 years) and the 50% cap, which are outside this slice. |

## 7. What else moved while I worked

`origin/dev` moved from `82dd60321` to `5f14a8d63` (34 commits, all slice 104 held-day work plus ALV-663 and ALV-666 goals fixes). Files that came in and touch ours: `portal.js` (+171 lines from 104), `test_portal_security_010.py` (+3), `alvoraa_portal/hooks.py`, `patches.txt`. Rebase was clean (21 commits, no conflict). After it I re-ran `test_loan_gates_176`, `test_loan_hold_176`, `test_portal_security_010`, `test_advance_payout_175`, the DOM suite (60 run, 0 failed) and the static checks; `test_held_reminders_104` (39) and `test_notices_076` (30) and `test_advance_opening_174` (62) also pass after it. Their `portal.js` lines are present (the DOM tests for both pass).

## 8. Not done, and shortcuts

- **Retention (5 years) and the 50% cap**: out of this slice. Intentional trade-off.
- **Old rows made before this change** keep their old state; Home asks HR to record the missing payment. Intentional trade-off (OPS-4).
- **UTR is only checked for shape and for reuse in the company**, not against a bank. Acceptable simplification.
- **Fiscal Year test errors** (3 tests): temporary debt in old test code, not ours.
- **B3 break test** passes for a partly different reason (Frappe's own duplicate check speaks first). Acceptable.
- **Payload with a real loan card** not measured. Temporary debt.
- **Subtract pass:** I removed `_deduct_at_accept`, `_first_month`, `_month_start`, `needs_confirm`, `confirmed` and the old tick-makes-deduction code; no new flag, job or table was added. Nothing further found to delete.
- Deviations 1 to 6 above stand. Dangerous debt: none found.

## 9. Decision of 13 Dec 2026: no screen promises a salary month

**Decision (the user, passed on by the coordinator):** the organisation chooses whether it pays within the same month or not. So no screen may promise a month for an advance. The deduction starts from the first salary after HR records the payment (the gate already built). Wording only, no new setting.

**Changed** (`portal.js`, the request panel and the card; the old-loans page text; one comment in `advance_loans.py`):

| Where | Before | After |
|---|---|---|
| Advance option card | "Up to {0} a month. Taken in one go from this month's salary ({month}). No interest." | "Up to {0} a month. Taken in one go from your first salary after it is paid to you. Your organisation decides when it pays. No interest." (same without the limit) |
| Advance cost line | "You ask for {0}. It is taken from this month's salary ({month}), in one go. No interest. ..." | "You ask for {0}. It is taken in one go from your first salary after it is paid to you. Your organisation decides when it pays. No interest. On your salary slip it shows as "Advance Recovery"." |
| Loan cost line | "...The first one comes off next month's salary ({month})." | "...The first one comes off your first salary after the loan is paid to you. Your organisation decides when it pays." |
| Card, waiting for approval | "It would be taken from this month's salary ({month}), in one go." | "It would be taken in one go from your first salary after it is paid to you." |
| Card, advance with no deduction month yet | "{0} is taken in one go from this month's salary ({month})." | "{0} is taken in one go from your first salary after it is paid to you." |
| Old loans page note | "(a new advance comes out of this month's salary, a new loan's EMI out of next month's)" | "(a new advance or loan comes out of the first salary after it is paid to the employee)" |

I also deleted the three client helpers that nothing uses any more (`advThisMonth`, `advThisLabel`, `advNextLabel`) and the unused `thisMonth` variable. The server still sends `this_month` and `next_month`; I left them, because other tests read them (not touched: "do not touch other code").

Left alone on purpose: the per-month table notes ("each month's EMI above is deducted from that month's salary"). They show months that already have a deduction, so they promise nothing before payment.

**Hindi:** `translations/hi.csv` has no row for any of these sentences (checked by grep: 0 rows), so the screens show the English text until a translator adds rows. Any Hindi row added later needs the native Hindi check.

**Tests changed:** `portal_advance_095_test.js` (five assertions now expect the new text or no month; one removed because it tested the deleted helper). DOM test 095: 155 passed, 0 failed. 174, 175 and 659 DOM tests: pass.

**Second decision, same day ("mostly payments would be deducted from Salary itself"):** the screens say plainly that the money is paid out and then taken back from salary, and no longer say "Your organisation decides when it pays". New words, replacing the table above:

| Where | Now says |
|---|---|
| Advance option card | "Up to {limit} a month. We pay you the advance. It is then taken back in one go from your next salary. No interest." |
| Advance cost line | "You ask for {0}. We pay you the advance. It is then taken back in one go from your next salary. No interest. On your salary slip it shows as "Advance Recovery"." |
| Loan cost line | "...We pay you the loan. The monthly EMI is then taken from your salary, starting with your next salary after it is paid." |
| Card, waiting for approval | "It is taken back in one go from your next salary after it is paid to you." |
| Card, advance with no month yet | "{amount} is taken back in one go from your next salary after it is paid to you." |
| Old loans page note | "(a new advance or loan is taken back from salary, starting after it is paid to the employee)" |

Note: "next salary" is plain words for the first open month after payment; the server still works the exact month out (`first_open_month`), and the toast to HR and the card after payment show it.

## 10. Fix round 1 (from the independent test pass, 13 Dec 2026)

| Item | What was wrong | What I changed | Proof |
|---|---|---|---|
| P2 | Every HR refusal on Record payment also said "It may have gone through. Reload the form..." `call()` tested `!xhr.status`, but Frappe hands the error callback the parsed refusal (no status) or nothing. | `call()` shows that line only when the argument is a real xhr with `status === 0` (no answer at all). All five callers (Documents received, Documents returned x3, Create deduction, Record payment) go through `call()`, so all are fixed; the 175 lines use the same function. The slice-175 Decline button uses `frappe.call` directly with no error handler, so it never had the line. `post_form` (scan upload) keeps its line for a network failure only (`fetch` rejects). | Desk DOM test: refusal, no argument and an xhr with a real status show nothing; status 0 shows it once. Break test: old handler back, three assertions fail. In the browser: Record payment with no "Paid by" shows only "Choose Cash or Bank transfer." |
| P3 / AC-41 | The chip said the stock "Unpaid". After release the bar said only "Signed balance sheet held: No." | Chip for an on-hold old loan: "On hold · Started before Alvora" (orange). After release the bar adds "Signed slip confirmed on {date}. Signed on {date}." | Desk DOM test, break-tested both. Browser: both seen. |
| P4 | The Record payment dialog promised "will start with the Jan 2027 salary" before saving. | The line and the whole month look-up (`open_month`, a Salary Slip query) are deleted. The help text says the salary it comes off is shown when you save. The card line "starting the month after HR records your payment" now reads "It is taken from your salary, starting with your next salary after it is paid to you." | DOM tests 095 and 175 updated; break-tested. |
| Found in the browser | The Old loans "owed today" list printed "last null" for a loan on hold. | The "last" part is left out when there is no last month. | Seen on screen; **no automated test** (that page has no JS test). Temporary debt. |

**Browser check (a176, `bench build --app alvoraa_portal` run on a176 only).** Screenshots are in `docs/slices/176-loan-counsel-gates/browser/`: request panel with the new words, employee card accepted-unpaid, paid, on hold, released; HR Home rows ("payment is not recorded", "1 old loan is on hold"); Desk on-hold chip and bar; Desk released bar; Record payment dialog and the refusal; Old loans page On hold pill. All as designed.

**Left as it is, for the user:** the Desk chip on a released old loan is still the stock "Unpaid" (hrms follows Paid Amount). The spec only asks for the on-hold chip. It reads oddly beside a running deduction; one more `set_indicator` line would fix it.

**Seed script:** `demo/seed_176_browser.py` builds the four states for A095 Company on a176 and writes random passwords to `/tmp/a176_logins.txt` inside the container. No password is in the repo.

## 11. Fix round 2 (from the architect and security reviews, 13 Dec 2026)

Status at this commit: code, DOM suite (60 run, 0 failed) and static checks (9 of 9 exit 0) are done. **The new Python tests have not been run yet**, because the a176 `test_site` is busy with a video recording. They are written and read through only. The Python runs, their break tests and the migrate rehearsal are listed at the end as still to do.

| Review item | Change | Test |
|---|---|---|
| M1 (P2), Q-G refused a lawful release | `_manual_overlap` in `advance_loans.py` counts only submitted Loan EMI / Advance Recovery rows that no Employee Advance claims (it reuses `advance_opening._plain_deductions`, the Old loans page's own meaning of "by hand"). Alvora's own deductions never block a release. | `test_loan_hold_176.test_q_g_a_deduction_alvora_made_for_another_request_does_not_stop_the_release` (held old advance plus a new paid Alvora loan; the release succeeds and both rows run). The by-hand test is unchanged. |
| m1 (P3), first record refused | `record_payment` refuses only when a record exists: `doc.get(PAID_ON) and doc.get(DEDUCTION) and _slip_took(...)` | `test_m1_the_first_payment_record_on_a_row_a_slip_already_took_is_allowed` (also checks the lock then applies) |
| m2 (P3), chip | A released or signed-Yes old loan with a running deduction shows "Repaying · Started before Alvora" (blue); the bar adds "{amount} a month will come off {name}'s salary, for {n} months." (The prototype named Jan to Jun; the form has no cheap source for the end month, so it gives the months left.) | Desk DOM test, three assertions, break-tested (chip line removed: 2 fail; bar line removed: 1 fails) |
| m3 | The 175 two-connection thread test ported to `record_payment` | `test_ac21_a_second_connection_that_waited_makes_no_second_deduction` |
| m6 | `test_ac18b` calls `guard_server_fields` itself for each of the 8 proof fields and asserts "filled in by the system". A draft, a cancelled and another person's slip do not move the start month. | `test_ac18b_...`, `test_a_draft_a_cancelled_and_another_persons_slip_do_not_move_the_start` |
| Security M3 (P3) | The hrms `file_has_permission` clause now refuses `create` and `write` that attach a File to an old Employee Advance (still one clause, before the HR early return). | `test_ac63b_moving_an_uploaded_file_onto_an_old_loan_in_a_second_step_is_refused_too`, through a real `File.save()` as HR, with a plain advance as the control |
| Security test gap | `test_ac49_ac105` now includes HR of another company (`hrb_user`) next to the other company's Loan Approver (`lab_user`). The `if False` expression is gone. | same test |
| P4 | **Not done, on purpose.** `page()` still sends `this_month` and `this_month_on`, because `test_advance_na_095` reads `this_month`. You said to drop them only if no test or caller reads them. | none |

**Python runs, once the recording was over (a176, one module at a time).** `test_loan_hold_176` 30 OK, `test_loan_gates_176` 44 OK, `test_portal_security_010` 45 + 5 OK, `test_employee_documents_078` 21 OK, `test_advance_payout_175` 31 OK, `test_advance_opening_174` 62 OK, `test_advance_na_095` 49 OK.

Three things went wrong on the way, all fixed:
1. **My own tests left Salary Slips behind** (names `A176-SLIP-...`, outside the 175 clean-up pattern). A leftover submitted January slip for Ramesh moved every later start month to February and broke 5 tests in other modules. The slips now use the `A175-SLIP` prefix, which the existing teardown deletes.
2. **`w.hrb_user` does not exist in the shared test world.** It reads as `None`. `release(user=None)` then means "HR of company A", so the "HR of another company is refused" test released the loan instead. (In other tests `set_user(None)` is Guest.) The two 176 test classes now build a real HR Manager of company B (Zubin) in `setUpClass`. **Correction (round 3): the sentence that used to be here said the 175 tests have the same hole. That was wrong.** The 175 tests inherit `NaCase` (`test_advance_na_095.py`), which already builds a real HR Manager of company B (`w.hrb_user`). Only the shared `OpeningCase` world (used by `HoldCase`) lacked it, so only `HoldCase` needs its own. The copy I had added in `PayGate` (which inherits `NaCase` through `PayoutCase`) was a duplicate with a false comment, and is removed.
3. **Leftover seed rows** (Sunil and Asha) from the demo seed made 4 tests in `test_advance_opening_174` fail on the "one open loan" and owed-list counts. They passed after `fx.clear_advances` on those two people.

**Break tests of the new Python assertions (each run alone, source restored after; `git status` clean).**

| Break | Result |
|---|---|
| B7 Q-G counts every row again | test fails ("already has a Loan EMI... twice") |
| B8 first record locked again | fails (PermissionError) |
| B9 hrms clause back to create only | fails ("PermissionError not raised") |
| B10 `_fresh` without DEDUCTION and PROOF_FIELDS | **does not fail.** Frappe's own "modified after you opened it" check refuses the second save first, so the test proves the outcome (one deduction, first record stands) but does not pin `_fresh`. The docstring now says so. |
| B11 proof fields out of SERVER_FIELDS | fails |
| B12 any slip moves the start | fails (Feb != Jan) |
| B13 months = left + paid | fails (8 != 6) |

**Defect found on screen: "for 8 months" against the slip's "x 6".** The data was right and **the seed is not at fault**: the loan has 6 months left and 2 already paid (a plan of 8). The slip (`alvoraa_open_left`), the Additional Salary span (`O_LEFT`, `_start_deduction`) and the employee card's released line ("for 6 months", `months - paid_before`) all say 6. Two places of mine said 8: the Desk bar line I added in fix round 1 (it used `alvoraa_months`, the whole plan) and the card's list row, which has shown the plan length since slice 174. Both now use the months left. Tests: `test_the_months_agree_on_the_slip_the_deduction_and_the_card` (slip text, Additional Salary span and card figures; break test B13), the Desk DOM test (bar says 6, not 8) and the 174 card test (list row "for 5 months" for a 10-month plan with 5 paid). The 174 test line that said 10 was changed on purpose. A changed (ALV-659) old loan keeps showing the months across both schedules.

**Migrate rehearsal on a176 (developer mode off).** The site config had no `developer_mode` key (so it was already off). I ran `bench --site test_site set-config developer_mode 0` to be explicit, ran `bench --site test_site migrate` twice (both exit 0), and put the original `site_config.json` back from a copy taken first. After the second migrate: 1 Print Format named "Loan acknowledgment slip" and 8 Custom Fields on Employee Advance with the proof and slip names. Then I deleted the Print Format row and migrated a third time: the row came back (module Alvoraa Portal, Employee Advance, standard Yes, Jinja). **Module sync creates it; no `after_migrate` fallback is needed.** (My first count query used a wrong column name and printed an error; the counts above are from the corrected queries.)

## 12. Fix round 3 (security M4 and four clean-ups)

Built on branch `slice/176-loan-counsel-gates`, worktree `.claude/worktrees/176-loan-counsel-gates`, from `7ab877477`. Local stack a176 only. No push.

| Item | What changed | Test |
|---|---|---|
| M4 | `add_attachments` and `save_url` insert a File with `ignore_permissions`, so the `file_has_permission` hook never ran for them. The same test is now also a File `validate` check, `refuse_attach_to_opening_advance` (in `hrms/.../employee_documents.py`, registered in `hrms/hooks.py` next to the existing File validate). It shares one small helper, `_on_opening_advance`, with the permission clause, so there is one definition of "an old loan". The system's own slip scan is unattached (`release_hold` creates a File with no parent), so it is not touched. | `test_m4_add_attachments_and_save_url_cannot_attach_a_file_to_an_old_loan` (HR, both entry points, plain advance as control) |
| "for 1 months" | Desk bar, ESS card list row and ESS released line now say "for 1 month" when one month is left. | one assertion each in `desk_advance_095_test.js` and `portal_advance_opening_174_test.js` |
| Duplicate setUp | Removed the `hrb_user` setUpClass from `PayGate`: it inherits `NaCase`, which already builds a real HR Manager of company B. `HoldCase` keeps its own, because `OpeningCase` does not inherit `NaCase`; its comment is accurate. | the existing tests that use `hrb_user` |
| §11 item 2 | Corrected: the 175 tests do not have the hole. | |
| Q-G one-off | A one-off (not recurring) by-hand Additional Salary in the same month also stops a release. | `test_q_g_a_one_off_deduction_by_hand_in_the_same_month_stops_the_release_too` |

**Runs (a176, one module at a time, after the change).** `test_loan_gates_176` 45 OK, `test_loan_hold_176` 31 OK, `test_employee_documents_078` 21 OK, `test_portal_security_010` 45 OK + 5 OK. DOM suite: 60 run, 0 failed. The 9 static checks (api paths, app integrity, design system, portal handlers, trays, undefined JS, rating bands, no demo passwords, tag balance) all exit 0. Python was not otherwise touched, so no other module was run. The hrms hook change needed `bench clear-cache` on a176 (a176 only).

**Break tests (committed first, source restored after, `git status` clean).**

| Break | Result |
|---|---|
| B14 the M4 File validate check made inert (`if False and ...`) | `test_m4_...` fails ("PermissionError not raised") |
| B15 the one-off branch in `_manual_overlap` made inert | the one-off Q-G test fails ("ValidationError not raised") |
| B16 the Desk "1 month" branch made inert | the DOM assertion fails (shows "for 1 months") |

I did not break-test the ESS card "1 month" assertion separately; it uses the same one-line shape as the Desk one. Not checked.

**Known limits.** The M4 check refuses any new or changed File that names an old loan as its parent. Existing files are not touched (none exist, by the earlier checks), and delete is not blocked. Nothing was reseeded, so the seed logins and request ids from round 2 are unchanged.
