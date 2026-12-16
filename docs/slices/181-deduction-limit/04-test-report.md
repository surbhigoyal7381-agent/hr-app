---
slice: 181-deduction-limit (ALV-704)
artifact: 04-test-report
author: hrms-test-automation-engineer
date: 2026-12-16
tier: 1 (pay)
verdict: Pass, with known items (none in the slice's own code)
---
# 181 Deduction limit: test report

**Read first.**
- **Verdict: Pass.** No P0 or P1 found. 74 new tests pass. Five deliberate breaks each made tests fail for the right reason.
- **Three neighbour-module errors are not from this slice.** `test_advance_opening_174_qa` (1 error) and `test_advance_change_659_qa` (2 errors) fail the same way when run alone. Cause: leftover data on `test_site` (a Holiday List and a Fiscal Year). See section 6.
- **Not run:** the migrate rehearsal on a copy of dev data (AC-64, AC-66, OPS-28 in full), the deploy proofs (OPS-35), the payslip PDF check (AC-58), the full suite.
- **Site and code:** bench `a176-bench`, site `test_site`, code from this worktree at build commit `109f60733` (on `origin/dev` `9c0a5db27`; `git fetch origin dev` before commit brought in nothing new). The schema is that of the engineer's migrate on the same worktree.

## 1. Commands run (all by me, today)
| Command | Result |
|---|---|
| `bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_recovery_limit_181` (final run, after the last edit) | **48 tests OK (219.9 s) and 26 tests OK (2.5 s)** = 74 tests. Both batch summaries read |
| Earlier runs of the same module | run 1: 2 fail, 12 error; run 2: 12 error; run 3: 1 error. Every one was a fault in my test (wrong assumption or a helper), none in the code. Fixed, see section 6 |
| Five break runs (section 3), each in-process from a script on stdin, no repo file touched | all five fail for the right reason |
| `scripts/check_scope_traps.py` and `--self-test` under the container's Python 3.14 (copied to `/tmp/s181`, symlinked to the three app folders, removed afterwards) | OK, exit 0; self-test OK |
| 21 neighbour modules, one at a time (section 5) | 18 clean, 3 errors on 2 modules; those 2 re-run alone |
| Browser journey (section 7) | done, 5 screenshots |

## 2. Coverage: every AC, SEC, PRIV and OPS item
"Test" is in `alvoraa_portal/alvoraa_portal/tests/test_recovery_limit_181.py`. Classes: Rule (no DB), SlipOnload, NeverRaises, EntryLine, OverHttp, CompanyField, Pins, Screens (Node).

| Item | Test (name starts) | Result |
|---|---|---|
| AC-1, AC-2, OPS-29 field label, placeholder, help text, position, Advance limit text | CompanyField `ac1_ac2_ops29` | pass |
| AC-3 live line (nine inputs) | Screens `ac3` | pass |
| AC-4 toast only when changed | Screens `ac4`; browser (toast read) | pass |
| AC-5, AC-6 stranger cannot change; value stays | OverHttp `sec1_ac5_ac6`, `sec1_the_set_value_door`; CompanyField `sec1_ac5_ac6` | pass (HR Manager B, HR User B, HR User A, Employee, line manager) |
| AC-7 HR Manager A, System Manager, Administrator can | OverHttp `sec1_ac7`; CompanyField `sec1_ac7` | pass |
| AC-8 abc, -1, 100.01, 999, nan, 1e2, 50,5 refused, nothing stored; blank, 0, 50.5, 100 accepted as typed | OverHttp `sec2_ac8` (x2); CompanyField `sec2_the_guard` | pass |
| AC-9, SEC-3 Version row with old and new, user | CompanyField `sec3_ac9` | pass (change tracking is on for Company, read from the site) |
| AC-10 blank survives an unrelated save | CompanyField `ac10`; OverHttp `ac10` (REST PUT) | pass |
| AC-11, AC-16 blank reads 50, no patch | SlipOnload `ac16_ac11`; Rule | pass |
| AC-12, OPS-26 not in `POLICY_FIELDS`; setting 60 leaves "no loan policy" | CompanyField `ac12_ops26` | pass; break not run (see section 3) |
| AC-13, 14, 15 55% over; exactly 50% within; 50.1% over; limit 60 | Rule `ac13`, `ac14`, `a_paisa_over`, `ac15` | pass |
| AC-17, AC-67 limit 0 | Rule `ac17`; SlipOnload `ac17_ac67`; EntryLine `ac50` | pass |
| AC-18 gross 0, negative, None | Rule `ac18`; SlipOnload `ac18`; NeverRaises `a_missing_amount` | pass |
| AC-19 Loss Recovery alone | Rule `ac19`; SlipOnload `ac19_ac21` | pass |
| AC-20, AC-21 none of the three; PF + EMI | SlipOnload `ac20`, `ac19_ac21` | pass |
| AC-22 part-period gross | Rule `ac22`; SlipOnload `ac22` | pass |
| AC-23, AC-24, PRIV-3, OPS-21, 22, 23 never raises, log holds slip name only | NeverRaises (4 tests) | pass; **break shown** |
| AC-25 (validate position, query count) | Replaced by C3 (no validate hook): Pins `ops38` asserts no validate hook; SlipOnload `ops_slip_budget`: 0 queries warm, at most 1 cold | pass |
| AC-26 no msgprint, throw, publish_realtime, show_alert | Pins `ac26` (the code of the check functions, not comments) | pass |
| AC-27, 36 submit never disabled | **Gap.** Nothing in the slice touches submit; only the browser shows the Submit button present | not automated |
| AC-28 leaver 100% | Rule `ac28` | pass |
| AC-29 draft banner words, figures, chip | Screens `ac29` (the shipped JS in Node); browser screenshot 1 | pass |
| AC-30 lower the EMI, banner gone | Rule (45% within) and SlipOnload (limit change). Not tested by editing a real row and saving | partial |
| AC-31 limit change; open form keeps old figure until reload | SlipOnload `nothing_is_stored`; browser (cached form stayed "within" until reload) | pass |
| AC-32, 34, 35 within, cancelled, limit 0 or gross 0 draw nothing | Screens `ac32_ac34_ac35`; SlipOnload `ac34` | pass |
| AC-33 submitted keeps banner, no submit sentence | Screens `ac33`; SlipOnload `ac33`; browser screenshot 5 | pass |
| AC-37, AC-62 Employee-only and line manager get no data | SlipOnload `ac37_ac62` (also proves the rule is never reached for them); OverHttp `ac37_ac62` (getdoc: no key, no "Over limit", HTTP 200); browser fetch as Employee | pass; **break shown** |
| AC-38, OPS-30 one `doctype_js`, old keys kept, two new | Pins `ac38_ops30` | pass |
| AC-39 gate (note readable by employee) | Engineer's gate; no note is built. OverHttp prints that the employee's own getdoc returns 200 | n/a (decided C2) |
| AC-40 to 44 | Not built, by decision | n/a |
| AC-45, AC-46, PRIV-4 0 Comment, Email Queue, Notification Log, ToDo, Version | SlipOnload `nothing_is_stored` | pass for a slip load; a Company save was not measured for notice rows |
| AC-47, AC-48, AC-56 names, "and N more", A to Z | EntryLine `ac47_ac54`, `ac48`; Screens `ac47_ac48` | pass |
| AC-49, AC-50 green line; limit off | EntryLine `ac49`, `ac50`; Screens `ac49_ac50` | pass |
| AC-51, AC-52 gross-0 counted not listed; cancelled not counted; no slips; cancelled entry | EntryLine `ac51_ac52`, `ac52` | pass |
| AC-53, AC-68, OPS-18, 19, 20 same queries for 40 and 500; time | EntryLine `ac53_ac68`. **Measured: 1 query for 40 slips, 1 query for 500 slips, 0.022 s for 500** (budget 2 queries, 3 s; server part only) | pass; **break shown** |
| AC-54, PRIV-1 names and counts only, no amount | EntryLine `ac47_ac54` (keys exactly `names, over, total`; no money text) | pass |
| AC-55, AC-62 no Payroll Entry for Employee, manager, HR User, Guest, HR Manager of B | OverHttp `ac55_ac62` (403/404, Guest 401/403, no name in body), `ac55_an_hr_manager_limited` (403) | pass |
| AC-57 entry's own company limit | EntryLine `ac57` | pass |
| AC-58 payslip PDF holds none of the words | **Gap, not run** | untested control |
| AC-59 `_payslip_payload` gains no key | **Gap, not run** (the slice edits neither `hr_api` nor the payload; reading the diff shows no edit) | untested control |
| AC-60, OPS-34 forbidden words | Pins `ac60` (sentences found: at least 12) | pass |
| AC-61, SEC-4 no new door | Pins `sec4_ac61` (no whitelist, allow_guest, ignore_permissions, get_all in the module) | pass |
| AC-63 | Same as AC-54, AC-55 | pass |
| AC-64, AC-66 migrate twice on a copy of dev data | **Not run.** Partial proof on `test_site`: `ops28` (varchar, nullable; one Custom Field row after two `after_migrate()`; Company `modified` unchanged; value NULL; Advance limit still Float) | partial |
| AC-65 no patches.txt line | CompanyField `ac65` | pass |
| AC-69 recovery lowered through "Change monthly amount" shows in next slip | **Gap.** Needs a real slip calculation | untested |
| AC-70 reporting line does not matter | SlipOnload `ac70` | pass |
| AC-71, OPS-33 old slip opened, nothing changes | SlipOnload `nothing_is_stored` | pass |
| SEC-1 | OverHttp, CompanyField (see AC-5 to 7) | pass; **break shown** |
| SEC-2 | AC-8 tests | pass |
| SEC-3 | AC-9 test | pass |
| SEC-4 | AC-61 test | pass |
| PRIV-1 | AC-54 test | pass |
| PRIV-2 | Not built (C2). Employee getdoc carries no banner key | n/a |
| PRIV-3 | NeverRaises | pass |
| PRIV-4 | AC-46 test | pass |
| OPS-37 new Company inserts with field blank, and with a value, as Administrator | CompanyField `ops37` (inserts two real Companies, rolled back); `ops37_..._still_guarded` (an HR User cannot set a value on a new Company) | pass. **Break not run**: I did not make the guard raise on a new Company to watch the test fail |
| OPS-38 hooks survive a merge | Pins `ops38` (three Company guards, two new onload hooks, no validate hook) | pass |
| OPS-4 cached read | SlipOnload `ops_slip_budget` | pass |
| OPS-28 | see AC-64 | partial |
| OPS-31 who reads the Error Log after the first Grace run | Human, see section 8 | untested control |
| OPS-32 rollback step 1 (limit 0 hides the banner) | AC-17 tests | pass |
| OPS-35 deploy proofs | Not run (no deploy) | untested control |
| OPS-14, 16, 17, 25 (note) | Removed by C2, C3 | n/a |
| C5 names escaped | Screens `c5` (two tests, Node with a stub of `escape_html`); **real Frappe escape in the browser**: a slip employee named `<img src=x onerror=alert(1)>` showed as text, no script ran | pass |

## 3. Break tests (each from a script on stdin; no repo file edited)
| Break | Tests that failed | Right reason? |
|---|---|---|
| Rule: "over" changed from `>` to `>=` | Rule `ac14_exactly_at_the_limit`, `a_decimal_limit` (2 of 25 run) | yes: exactly 50% became "over" |
| `slip_onload` without its try/except | NeverRaises `a_failing_check_does_not_raise`, `ac24_a_log_call` (2 of 4) | yes: the error escaped the form load. The other two NeverRaises tests do not depend on the guard of `slip_onload` and still passed |
| Company guard switched off | CompanyField `sec1_ac5_ac6`, `sec2_the_guard`, `ops37_..._guarded`; OverHttp `sec2_ac8` (4 of 22) | yes: the stranger's save and the bad values went through. I proved first that HR Manager B has Company write, so the guard is the only lock |
| HR role gate widened to Employee and Expense Approver | SlipOnload `ac37_ac62`; OverHttp `ac37_ac62` (2 of 24) | yes: Employee and manager got the data |
| Payroll Entry line asks once per slip | EntryLine `ac53_ac68` (1 of 8) | yes: the query count rose with slip count |

Fixture check: a test that "could never fail" would have shown in these five. Not broken: AC-12 (policy field), OPS-37, OPS-38, and the Node tests of the screens (they are written against exact strings).

## 4. NFR (measured today on `a176-bench`)
| Budget | Result |
|---|---|
| Payroll Entry line: same queries for 40 and 500 slips, at most 2 | 1 and 1 |
| Payroll Entry load within 3 s | 0.022 s server part for 500 slips (browser draw not timed) |
| Slip form: at most 1 extra query, none per row | 0 warm, at most 1 cold |
| Browser draw | not timed |

## 5. Neighbour modules (one at a time, after the build)
OK: `test_advance_rules_095` (34 + 10), `test_advance_opening_174` (62), `test_advance_access_095` (27), `test_advance_hr_payroll_095` (21), `test_advance_na_095` (49), `test_advance_qa_095` (49 with 1 expected failure, + 2), `test_advance_payout_175` (31), `test_advance_payout_175_qa` (16), `test_advance_change_659` (58), `test_advance_change_659_657` (2), `test_loan_gates_176` (45), `test_loan_gates_176_qa` (7), `test_loan_hold_176` (31), `test_payroll_flags` (16), `test_payroll_month` (42), `test_payroll_reprocess` (12), `test_payroll_rules` (87), `test_held_slip_085` (1 + 7), `test_company_scope_085` (20).
**Errors:** `test_advance_opening_174_qa` 1 of 18; `test_advance_change_659_qa` 2 of 25. Re-run alone: same errors.
- 174_qa: `DuplicateEntryError: Holiday List 'T174 no holidays'` (the record is already on `test_site`).
- 659_qa: `NameError: Year start date or end date is overlapping with Fiscal Year TEST-2026-2027`.
- **Inference, not proven:** both fail while inserting a Holiday List or Fiscal Year, code this slice does not touch, so they are `test_site` leftovers and not caused by this slice. I did not run them on a clean `origin/dev` to confirm. A fresh CI site should not carry them.
- The full suite was **not run**.

## 6. Defects and findings
No P0 or P1. Nothing to fix before release in the slice's own code.
| # | Level | Finding | Evidence |
|---|---|---|---|
| 1 | P3 | **A System Manager alone sees no banner and no Payroll Entry line.** Stock roles give Salary Slip and Payroll Entry read to HR User, HR Manager (and Employee for slips), not System Manager. `HR_ROLES` lists System Manager but it never takes effect | getdoc as a System Manager-only user: HTTP 403 "does not have doctype access via role permission for document Salary Slip". A CXO who also holds HR Manager is fine. Not checked: whether DTC's and Grace's CXO logins hold HR Manager |
| 2 | P4 | **The second lock on the Payroll Entry line is weaker than its comment says.** `entry_onload` checks Salary Slip read, and the stock Employee role has that. So for an Employee the line is computed in-process; only Frappe's own Payroll Entry read refusal stops them | In-process `entry_onload` as the employee returned names (my first version of a test wrongly expected none; removed). Over HTTP: 403, no names, tested. Not exploitable today because the line only runs after Frappe opened the entry |
| 3 | P4 | HR Manager opening the Company form sees a pop-up "Insufficient Permission for Sales Invoice". Stock ERPNext dashboard, not this slice | Browser, screenshot 3 |
| 4 | P4 | My HTTP tests commit, so Version rows for Company "A095 Company" stay on `test_site` (the field's history). Harmless; the field value is restored | Company Activity in screenshot 4 |
| 5 | P3 (known, local) | The 3 neighbour errors in section 5 | section 5 |
| 6 | Fixture differs from the app | **Slips and Payroll Entries in my tests are written straight to their tables** (gross, company, status, deduction rows, entry link), not made by Frappe HR's calculation or a real payroll run. The check reads only those fields, but a real slip was never loaded, and AC-30, AC-69 and a real "edit the row and save" were not exercised. Same pattern as `test_advance_opening_174.py` | Not hidden: stated here and in the test file's docstring |
| 7 | Process | The HTTP tests use an API token, not a session cookie. The method check, permission engine and hooks ran; the CSRF check did not | |

## 7. Browser journey (Desk, local bench only, made-up people, my own seed removed afterwards)
Served from `a176-bench` through a throw-away proxy container on port 18181 (removed) as the HR Manager of "A095 Company", then as its Employee. Screenshots in `/private/tmp/claude-501/s/491756322270/scratchpad/shots/`:
1. `1-slip-draft-over.jpg`: draft slip, orange block, wording as AC-29, chip "Draft · Over limit", "You can still submit this slip."
2. `2-payroll-entry-line.jpg`: "Over limit 3 of 8 slips are over the recovery limit", names as links, the name `<img src=x onerror=alert(1)>` shown as plain text, no script ran.
3. `3-company-field-150.jpg`: field under Advance limit with both help sentences; typed 150 shows "Enter a number from 0 to 100, or leave empty for 50."
4. `4-company-saved-toast.jpg`: typed 60, line "The limit is 60%.", saved, toast "Saved. Slips are checked against the new limit the next time each is saved."; Activity shows the change history.
5. `5-slip-submitted-over.jpg`: submitted slip keeps the block with no submit sentence.
Also seen: a within slip has no banner; an Employee's getdoc of the slip returns 200 with no recovery key and no "Over limit".
**Compared against the spec's wording (AC-29, 33, 47, 3, 4), not pixel by pixel against `prototype-v1`.** The engineer already lists five known differences from the prototype (tag drawn as bold text, "white" for the grey line, no prototype toast, etc.); I did not re-judge them. I did not view the grey "limit off" line or the "and N more" line in the browser; both are covered in Node only.

## Subtract pass
Removed: one test that wrongly expected the Payroll Entry line to be hidden from an Employee in-process (see finding 2). Nothing else could go; no helper layer or framework was added.

## 8. Not automated: a person must check
| Item | Why | When |
|---|---|---|
| Migrate rehearsal on a throwaway copy of dev data (`REHEARSAL.md`): one Custom Field row after two migrates, no Company row touched, "N of N" sites | Needs a copy; AC-64, 66, OPS-28 | Before dev |
| Deploy proofs (pin file, container tag, the three files and the form definition) | OPS-35, needs a deploy | After the dev deploy, on her word |
| Someone reads the Error Log for "Recovery limit check failed" after the first real Grace run; target 0 | OPS-31, her decision still open | After that run |
| Payslip print and PDF do not show the warning (AC-58, 59) | Not run; the slice edits neither | Before dev (a 5-minute look, or a small test) |
| Counsel's answers on warn-only and what "wages" means | Not a test | Before any claim to a customer |

**Cases a person can run on dev** (Desk, not the employee portal; sign in as an HR Manager of one company, address `https://dev.alvoraa.co/app/`):
- **H1. See the banner.** Screen: Salary Slip form. Path: `https://dev.alvoraa.co/app/salary-slip`, open any draft slip whose deductions hold Loan EMI, Advance Recovery or Loss Recovery above 50% of Gross Pay. Setup: if none exists, ask the System Manager to pick a slip and edit one of those deduction rows; check first that the company's "Recovery limit (% of gross pay)" is empty (Company form, section "Advances and loans"). You should see: an orange block starting "Over limit" with "Loan and advance recovery is ... which is ...% of gross pay ... on this slip. The company limit is 50%.", the parts line, "You can still submit this slip.", and the status "Draft · Over limit". It is a Fail if the Submit button is missing. Why it matters: HR sees the cap before paying. Result: Not run.
- **H2. Employee does not see it.** Screen: the employee's payslip on the ESS portal, `https://dev.alvoraa.co/hrms-employee`, signed in as the employee of the slip in H1 (needs H1's slip submitted). You should see the payslip with no "Over limit" or "recovery limit" words, in the page or the PDF. It is a Fail if any of those words appear. Result: Not run.
- **H3. Change the limit.** Screen: Company form, `https://dev.alvoraa.co/app/company/<company name>`. Type 60 in "Recovery limit (% of gross pay)", Save. You should see the toast "Saved. The new limit shows the next time HR opens a slip or a payroll run." [new words, agreed by Surbhi, 16 Dec 2026] Reload the slip of H1: no orange block. Put the field back to empty and save. Result: Not run.
