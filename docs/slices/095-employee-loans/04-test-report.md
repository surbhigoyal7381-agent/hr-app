# 095 Advances and loans: test report (step 4)

Tester: hrms-test-automation-engineer. Date: 7 Dec 2026.
Risk tier: 1 (money, who can read what, pay data).
Code under test: branch `slice/095-loans`, built on origin/dev `0d420080`. Nothing incoming from origin/dev at my two fetches (before I started and before my commit).
Stack: the engineer's own `alv095-bench` / `alv095-db` / `alv095-redis` (nobody else's), Frappe v16.35.0.
Two sites, so nothing here is "the engineer's word":

| Site | What it is | Apps | Used for |
|---|---|---|---|
| `test_site` | The engineer's site. **No `alvoraa_goals`, no `crm`**, so it is not what CI builds | frappe, erpnext, hrms, alvoraa_portal | Module runs and break-tests |
| `ci_site` | **I built it fresh, the way `.github/workflows/ci.yml` does** (new-site, then erpnext, hrms, alvoraa_portal, alvoraa_goals, crm; `allow_tests`, `throttle_user_limit`) | the six apps CI installs | Migrate twice, report speed, the full app run, the two "failing" 044 tests |

Pieces 3 and 6 are **not built yet** and wait for slice 100. Their ACs are marked "not built yet" below and do not count against the verdict.

---

## 0. Bad news first

**Verdict: FAIL.** Four defects, three of them money or privacy. Each has a red test on the branch that proves it (the four tests are red on purpose; they go green when the code is fixed).

| # | Severity | Defect | Red test |
|---|---|---|---|
| D1 | **P1** | **A Loan Approver who signs in for real can see and decide no one's request.** On every sign-in, `own_record_permission.on_login` (ALV-249) gives each staff login a User Permission "Employee = my own record, all document types", unless they hold an HR role. Loan Approver is not one. Frappe then narrows Employee Advance to that one employee. Over a real session the approver's list is `{"data":[]}` and opening a request by name is 403. After a sign-in, the approver's Desk save and Submit on someone else's request is also refused (seen in my run: `PermissionError` on `doc.save()`). The build's fixtures delete that permission on purpose, so all 75 engineer tests passed over it. | `test_advance_qa_095.TestTheDoorsOverHttp.test_a_loan_approver_who_really_signs_in_can_read_the_requests_of_the_company` |
| D2 | **P1** | **AC-140 fails: two sends from one person at the same moment save two requests.** The insert path takes no lock on the employee row before it counts, so "one advance a month" and "one open loan" can both be passed twice (a double tap, or a phone and a laptop). Two open loans then break the recurring deduction. The lock exists on approve and on HR's steps, not on send. | `test_advance_qa_095.TestTwoAtOnce.test_two_sends_from_one_person_at_once_save_exactly_one`. **With one change switched on in memory (lock the employee row first in `send_request`) the same test passes**, so the test is fair and the fix is small. |
| D3 | **P1** | **AC-133 / PRIV-6 fails: a waiting request of someone who has left can be approved.** `decide_advance` checks the approver is Active, not the borrower. | `test_advance_qa_095.TestALeaverAndTwoCompanies.test_a_waiting_request_of_somebody_who_has_left_cannot_be_approved` |
| D4 | **P2** | **A System Manager with no other role can read the change history of every request** through the `Version` doctype: approved amount, EMI, who decided, the deduction link. When piece 3 lands, the decision and Not-accepted notes will be in those rows too. SEC-1 says a System Manager gets nothing; OPS-43 asks to check this. (Colleague, line manager, HR User and Salary Approver were refused.) | `test_advance_qa_095.TestNothingTellsPay.test_the_history_rows_of_a_request_are_nobodys_but_the_three_readers_not_a_colleague_or_a_system_manager` |
| D5 | **P2** | **Piece 2 is only partly built against prototype v8.** The employee follow-the-request screens (US-7: AC-35 to AC-40, AC-143) are one flat history list, not the screens drawn. Words from v8 that the portal does not have: "Send to Management" (the button says "Submit Request"), "Copy a message for an HR Manager", "See your loan", the dashed "Not available" cards (it is a radio choice plus one yellow box), "Not accepting this", the approved-state sentence, the repaying table. The engineer's notes do not list these as skipped. Needs Surbhi's yes or a build (prototype parity rule). | none (nothing to assert yet): see section 4 |
| D6 | **P2** | **The report does not fit the 3 s budget at DTC's top size.** Measured: 100 people 2.42 s (fits), 460 people 7.96 s (does not). See section 6. AC-101 says this goes back to Surbhi. | measured by script, not committed |

Also found, lower: the sixth send in an hour is refused with "Too many tries. Please wait a while and try again." while AC-45 says "Try again later" (P4, wording). The slip check was only ever tested with a made-up slip, never a real Salary Slip (a gap, section 5).

**The engineer's two "failing" tests (`test_no_repeat_queries_044` 1 of 11, `test_home_076` setUpClass) are caused by the missing `alvoraa_goals` app on `test_site`, not by slice 095.** Proven in section 3.

---

## 1. Commands I ran (all by me, today, on the stacks above)

One run at a time on each site. (Early on I started a second run while the first was still going; I re-ran everything that counts after that, see rows marked "clean".)

| # | Command | Site and code | Result |
|---|---|---|---|
| 1 | `bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_advance_access_095` | test_site, HEAD f27cc3b6 | 19 run, OK |
| 2 | same, `..._test_advance_rules_095` (two batch summaries) | test_site | 34 + 9 = 43 run, OK |
| 3 | same, `..._test_advance_hr_payroll_095` (two batch summaries) | test_site | 9 + 4 = 13 run, OK |
| 4 | `node scripts/run_dom_tests.js` (host) | HEAD | 45 run, 0 not run, 0 failed (the 095 file: 35 checks, 0 fail) |
| 5 | `python3 scripts/check_app_integrity.py` (host) | HEAD | 1130 checks, OK (doctype-shadowing check skipped: no bench path) |
| 6 | `bench --site ci_site run-tests --app alvoraa_portal --module ...test_no_repeat_queries_044` | ci_site | 11 run, OK |
| 7 | same, `...test_home_076` (two batch summaries) | ci_site | 6 + 18 = 24 run, OK |
| 8 | `bench --site test_site run-tests ... --module alvoraa_portal.tests.test_advance_qa_095` (my file; runs 1 to 4 while I fixed it) | test_site | final shape: 4 red on purpose, the rest green (see section 2) |
| 9 | `bench --site ci_site migrate` three times (see section 3) | ci_site | clean |
| 10 | the four 095 modules together, one after another, on `ci_site` at HEAD 4114c3e7: access 19 OK; rules 34 + 9 = 43 OK; hr_payroll 13 OK; mine 20 + 2 = 22 run, 4 red on purpose, 18 green | ci_site | **Ran it.** The first pass of this also showed one rules error and one user-type failure; both passed on the rerun and alone. I had killed an overlapping full-app run a few minutes before, so I count it as my own disturbance, not a product fault. Watch item: `test_after_a_real_user_type_save...` failed once in a disturbed window |
| 10b | full `bench --site ci_site run-tests --app alvoraa_portal` (298 test files) | ci_site | **NOT FINISHED. Stopped by me** after 17 minutes and 54 tests, 0 failures, because at about 15 s a test it would take many hours. **Full-suite result: not run.** Only the four 095 modules, 044 and 076 were run |
| 11 | baseline on origin/dev `0d420080`: the 044 and 076 modules | both sites | see section 3.2: same failures on test_site, pass on ci_site |

Two batch summaries: `bench run-tests` prints a second summary for some modules. I read both and the counts above are the sum. (A tail would have hidden one: the first time I tailed the rules module I saw "34" and "9" as if they were two modules.)

---

## 2. My new tests: `alvoraa_portal/alvoraa_portal/tests/test_advance_qa_095.py`

Commit 4114c3e7 on the branch (then the report). 22 tests (the doors class has 6). The build's fixtures, names and style, no new framework. Real HTTP uses the same `Client(application)` pattern as slice 096's test file.

| Class | Tests | What it proves |
|---|---|---|
| TestTheDoorsOverHttp | 5 | Send is POST only, not for a guest, needs the CSRF token, never cached; the 6th send in an hour is refused and files nothing; the page read is a GET, never cached, never for a guest; HR's two steps are POST only, refuse a guest and the borrower, and work for HR; the stock REST door gives a colleague and a line manager nothing; **a Loan Approver who really signs in can read the company's requests (RED, D1)** |
| TestTwoAtOnce | 1 | Two real threads send for one person; exactly one is saved **(RED, D2)** |
| TestNothingTellsPay | 3 | Base pay 73,919 and its limit 22,175 appear nowhere but the owner's own page (Version, Error Log, Notification Log, Email Queue, Comment, the document as every reader gets it, the list and page as Loan Approver and HR); no extra field holds a limit, salary or bank detail and none reuses a stock name; the history rows are not read by a colleague, line manager, HR User or Salary Approver, **nor a System Manager alone (RED, D4)** |
| TestTheHistory | 2 | Who asked, approved (and at what amount), ticked documents and made the deduction, read back from Version rows with history switched on; the narrow write leaves a Version row |
| TestSetupIsSafeToRepeat | 3 | The migrate step run three times changes no timestamp and deletes no request or history row; the two components are Deductions, not scaled by payment days, in no structure; a tenant's edit is kept and a wrong-type component of the same name is named |
| TestTheUserTypeSave | 2 | After a **real** Employee Self Service User Type save, before any migrate step: a colleague reads nothing and the owner cannot delete; the migrate step is registered for migrate and for install |
| TestApproverShapes | 3 | A Loan Approver with a narrow Employee permission for another doctype still approves; Loan Approver alone holds only read, write, submit and nothing on pay, slip, payment or Employee; the limits on the three write endpoints are 5, 60, 60 an hour per user |
| TestALeaverAndTwoCompanies | 2 | **A leaver's waiting request cannot be approved (RED, D3)**; each company has its own cap and a person sees only their own limit |

### Break-tests (each run in memory with one thing switched off; nothing on disk changed)

Harness: a script piped into a process on the stack, patching one function, then running the named test. Each row: what I switched off, and the test that failed, for the reason in the right-hand column.

| What I broke | Test that failed | Failed because |
|---|---|---|
| POST-only removed from the send | doors: send | a GET got 200 |
| `Cache-Control: no-store` removed | doors: send, doors: page | header missing |
| rate limiter blinded | doors: sixth send | the 6th got 200 |
| HR step opened to GET | doors: HR steps | allowed methods now `GET, POST` |
| read lock off (row filter empty, one-record check true) | doors: stock REST | `PURPLEKITE` in the colleague's answer |
| the limit written into the decision note | pay sweep | `22175` found in a Version row |
| narrow write saves without history | both history tests | no Version row, 0 != 1 |
| migrate step touches the role every run | repeat migrate | state differs |
| a component set to depend on payment days | components | flag read back as 1 |
| migrate overwrites a tenant's description | tenant's edit | edit gone |
| company policy ignored in the page | two companies | 6000 != 4000 |
| Loan Approver given export | least rights | export true |
| a limit pin moved | pins | tuple differs |
| one-record check says no | narrow permission | PermissionError on approve |
| `refuse_delete` removed | user-type save | delete was not refused |
| read lock off | user-type save | `PURPLEKITE` read by the ESS colleague |
| migrate hooks hidden | registration | hook missing |
| **no break** (control) | two at once | 2 requests saved: this is D2 |
| **fix in memory** (employee row locked first in `send_request`) | two at once | passes: the test is fair |

One break-test I had to redo: first I switched off the approver companies to break the narrow-permission test, but that stopped the **send** ("nobody to approve"), a different reason. I changed the break to the one-record check, and it then failed on the approve.

### The engineer's tests I also break-tested (the notes had not done these)

| What I broke | Engineer test that failed |
|---|---|
| migrate step does nothing (`apply_rows`) | `test_a_user_type_save_and_a_plan_sync_do_not_undo_the_rows` and `test_dtcs_hand_made_rows_are_tightened_and_the_read_lock_holds` (the Expense Approver row stayed) |
| the plan sync deletes the Loan Approver row | `test_a_user_type_save_and_a_plan_sync_do_not_undo_the_rows` (OPS-57 is a real test) |

### Fixture defect: loud

**The build's fixtures differ from the real tenant, and that hid D1.** `fixtures_095.login()` deletes every User Permission of its test users, on purpose (its docstring says why). Real logins get "Employee = own record" on every sign-in. 75 green tests sat on top of an approver who cannot see a single request in real life. I did not copy the shortcut: my HTTP tests log in the real way, and `_clear_limit` puts the permission back as the fixture had it, so later tests are not changed by it. The fix for D1 is the engineer's and security's call; my suggestion is a Property Setter `ignore_user_permissions` on the `employee` link of Employee Advance (the hook pair is the lock) rather than adding Loan Approver to the excluded roles, which would reopen ALV-249.

---

## 3. Fresh site, migrate run more than once, and the two "failing" tests

### 3.1 Migrate run twice (and a third time), on a fresh site built the way CI builds one

`ci_site`, built by me from nothing. I took a snapshot (script reading the database) after install, after each migrate: every Custom Field of ours with its `modified`, every Custom DocPerm row of Employee Advance with every flag, the Loan Approver role, the two components, the Summary report's Custom Role, the total Custom DocPerm count, and the number of Employee Advance rows.

| Step | Result |
|---|---|
| After `install-app` (the after_install path) | 22 fields on Employee Advance, 4 policy fields read, 4 rights rows (Employee, Employee Self Service, Loan Approver, HR Manager), Loan Approver with Desk access, 2 components, 1 Custom Role, 477 Custom DocPerm rows in all |
| `bench migrate` #1 on that state | **Identical snapshot, same digest** (every `modified` unchanged): nothing was rewritten. 1 m 33 s |
| I then wrote DTC's five hand-made rows (the values in the notes, flag for flag; the Salary Approver role does not exist on a fresh site so I made it, as DTC has it) | 6 rows on Employee Advance, 479 in all |
| `bench migrate` #2 | Expense Approver row gone; Employee: read, create; Employee Self Service: read, create; HR Manager: read, write, create; Loan Approver: read, write, submit; Salary Approver: all off; **export 0 on every row**; 478 rows in all. 1 m 35 s |
| `bench migrate` #3 | **Identical to #2, same digest.** 1 m 29 s |

So: re-running is safe on the rows, fields, role and components (AC-9, AC-15, AC-107, OPS-48, OPS-54), and the only Custom DocPerm row that went is the Expense Approver row (the total fell by exactly one: 479 to 478. I counted; I did not diff the whole table by row name as OPS-55 asks, so that part is a **gap**). Sites the migrate reached: **1** (`ci_site`). DTC and the other tenants were not reachable, so OPS-61's "read the fields on a site of each tenant" is **not run**. The Expense Approver row has no undo; its values are in the engineer's release note.

### 3.2 The two tests the engineer blamed on `alvoraa_goals`

I checked out origin/dev `0d420080` (the commit 095 sits on; my tests were not on it, the two modules are older) and ran both modules on both sites, one at a time, then went back to the branch. `origin/dev` has since moved to `1ac56954`; I did not take that in.

| Module | `test_site` (no alvoraa_goals) | `ci_site` (CI build, alvoraa_goals installed) |
|---|---|---|
| `test_no_repeat_queries_044` on baseline | **1 of 11 fails** ("the goal-updates part ran no query at all") | 11 OK |
| `test_home_076` on baseline | 6 OK, then setUpClass error (`No module named 'frappe.core.doctype.individual_goal'`), 8 ran | 6 + 18 OK |
| Same two with 095 code | same failures (engineer's report); I saw 11 OK and 6 + 18 OK on `ci_site` | |

**Ran it, proven: 095 did not cause either failure.** They happen on the baseline too, on the site that lacks `alvoraa_goals`, and pass on a site built the CI way. The engineer's reading is right. They are known local-only failures on `test_site`.

---

## 4. Journeys against prototype v8: the employee request panel

I traced the build against `prototype-v8/app.js` (read) and the portal source (`requests.html`, `portal.js`, `advance_loans.page()`), and ran the 35-check DOM test (all pass). I could not walk the live screen: the branch is not deployed anywhere I may open. **Not walked on a real browser.**

| v8 screen | In the build? | Notes |
|---|---|---|
| e_panel: start | Partly | Title is "Request Advance", or "Request an advance or a loan" when loans are on (AC-26 passes). v8 draws two cards; the build has two radio buttons and one yellow box. The v8 button is "Send to Management"; the build's is "Submit Request" |
| e_adv: advance form | Yes | Reason list, amount, your limit line "Your limit this month: ₹6,000 (30% of your monthly pay). Type an amount.", cost line, privacy line (DOM, AC-18, AC-25) |
| e_adv_over | Yes | "₹8,000 is over your limit of ₹6,000. Ask for ₹6,000 or less." live and from the server (AC-20) |
| e_adv_used | Words yes, card no | The server's sentence shows in the yellow box and Send is off (AC-22). Not a dashed card |
| e_nosal | Words yes, button no | "We cannot work out your limit yet..." shows. "Copy a message for an HR Manager" is **missing** (spec 14.1 names it) |
| e_loan | Mostly | Months, cost line, documents line, 2 to 12 check (AC-28, 30, 32, 34). **Missing:** the working line "How is ₹5,300 worked out?" (AC-29) and "What happens if I leave the company?" (AC-32, second half) |
| e_loan_open | Words yes | "Not available: you already have an open loan..." shows; "See your loan" button is **missing** |
| e_failed | Partly | The page has the slice-070 send-fail strip; I did not check its words against "Not sent. Your connection dropped..." (AC-124): **not run** |
| e_noappr | Words yes | Send off and the sentence shows; no "Copy a message" button |
| e_waiting, e_declined, e_docs, e_docs_m, e_advlow, e_repaying, e_closed, e_advdone, e_na, e_na_hr | **No** | One flat list "Previous Advances": kind and amount, date, EMI line, who declined and the note, and a status badge. None of the approved-with-changes sentence, the repaying table ("2 of 6 paid"), the documents line, or the Not accepted screens (AC-35 to AC-40, AC-143; the Not accepted ones belong to piece 3) |

Persona walk (employee): the **happy path works** (ask, see the limit, see the cost, send, see "Waiting for approval" in the list). The path a person takes **after** sending is mostly missing. This is D5. I did not write assertions for the missing screens, because there is nothing built to assert against, and I will not test a version I invented.

---

## 5. Coverage: every AC, SEC, PRIV and OPS item

Short names: **A** = `test_advance_access_095` (19), **R** = `test_advance_rules_095` (43), **H** = `test_advance_hr_payroll_095` (13), **D** = the DOM file (35 checks), **Q** = my file. "Not built yet" = piece 3 or 6, not a failure.

### 5.1 Acceptance criteria

| AC | Proven by | Result |
|---|---|---|
| 1 | A `test_ac1`; Q stock REST door over HTTP (colleague) | pass |
| 2 | A `test_ac2`; Q REST door over HTTP (line manager) | pass |
| 3 | A `test_ac3` (two tests), `owner_reads_only_their_own` | pass |
| 4 | A `test_ac4`, `summary_report_custom_role_never_empty` | pass |
| 5 | A `test_ac5`, `get_advances_refuses_hr_of_another_company`, `stock_payment_door` | pass |
| 6 | break-tests (engineer's list in the notes; mine: read lock off fails Q REST door) | pass (proven) |
| 7, 8 | A `test_ac7`, `test_ac8` | pass |
| 9 | A `test_ac9`; **fresh-site migrate x3** | pass |
| 10, 11, 12 | R `test_ac10`, `ac11`, `ac12` | pass |
| 13, 14 | not built (engineer's notes: Desk example line, red strip) | not built yet |
| 15 | Q repeat migrate (role Desk access 1, one role) | pass |
| 16 | Role Profile sync within a minute | **untested control** (needs a tenant) |
| 17 | R `test_ac17`; D | pass |
| 18, 28 | R `test_the_six_vectors`; D | pass |
| 19 | R `test_ac19` (the record); the notice to approvers is piece 6 | pass for the record; notice not built yet |
| 20, 21 | R `test_ac20_21`; D | pass |
| 22, 23, 24 | R `test_ac22`, `ac23`, `ac24`; D | pass |
| 25 | D (the line); Q REST door (manager over HTTP) | pass |
| 26 | D | pass |
| 27 | R `test_ac27` | pass |
| 29 | **working line not built** (see D5) | **fail (missing)** |
| 30, 33, 34 | R `test_ac30`, `ac33`; D | pass |
| 31 | R `test_ac31`; the "waiting" card words proposed in spec 14.4 not checked | pass (rule); words not run |
| 32 | D (first half). Second half ("What happens if I leave") not built | partly |
| 35 to 40, 143 | **not built** (D5) | **fail (missing)** |
| 41, 42, 43, 44 | R `test_ac41`, `ac42`, `ac43`, `ac44` | pass |
| 45 | Q doors: guest, GET, no token refused; control works; 6th send refused; pins | pass (sentence differs, P4) |
| 46 | Q doors (no-store on send and page); `ignore_permissions` gone from the insert: read in code, not asserted | pass |
| 47 to 53, 55 | R `test_ac47` ... `ac55` (Desk door; each rule refused) | pass |
| 54 | not proven with real threads for approve. Frappe's own stale-copy check stops a Desk double submit before our rule is reached, so a break-test of our rule cannot be made to fail | **gap** |
| 56 to 65 | not built yet (piece 3: Approvals page, Desk Approve / Decline buttons). The Desk **Submit** door rules are covered above | not built yet |
| 66 | R `test_the_limit_is_rounded_down`; Q pay sweep | pass |
| 67, 68 | not built yet (chip) | not built yet |
| 69 | break-test: the limit written into a stored field fails Q pay sweep | pass (proven) |
| 70 | R `test_ac70` | pass |
| 71 to 80 | not built yet (Decline and Not accepted are piece 3) | not built yet |
| 81, 82, 83 | H `test_documents_then_returned_order_and_rules`, `who_may_do_it`, `hr_own_request` | pass |
| 84, 142 | "standard list filter, no new report": standard Frappe, **not run** | untested |
| 85 to 91 | H `TestCreateDeduction` (4 tests), `no_documents_asked_for` | pass |
| 92 to 95 | **not built** (Balance today, the exit steps, the Full and Final wording) | not built |
| 96, 97, 98 | H `report_feed_lowers_net...` (one month); "same EMI in Feb and Mar" and "red appears once" are **not asserted** | partly |
| 99 | engineer's break-tests (notes) | pass per notes; **not re-run by me** |
| 100 | H `report_feed_flags_one_person_when_the_read_fails` | pass |
| 101 | measured, section 6 | **fits at 100, fails at 460** |
| 102, 103, 104 | H `matching_slip_goes_through_and_both_mismatches_refuse`, `nothing_involved...` | pass, **with a made-up slip, not a real Salary Slip** (gap) |
| 105 | measured, section 6 (9.9 ms a slip) | pass |
| 106 | H `unexpected_error...logs_only_the_slip_name`; the "count of not submitted" on Payroll is not built or tested | partly |
| 107 | Q components; fresh-site read-back | pass |
| 108 | not tested with a real slip with absences. Inference only: depends_on_payment_days is 0 (tested) and hrms honours it | **gap** |
| 109 to 116 | not built yet (piece 6) | not built yet |
| 117 | R `test_ac40...later_settings_change_does_not_move`; `loan_is_priced_at_approval` | pass |
| 118 | Q two companies | pass |
| 119 | n/a (no change) | pass |
| 120 | D (history row, SEC-12). The Desk form was not opened | partly |
| 121 | Q history (two tests); break-tested | pass (proven) |
| 122 | page p95 not measured | **not run** |
| 123, 124 | failBox words not checked | **not run** |
| 125 | D9 approver stuck: not tested | untested |
| 126 | Q repeat migrate (no request or history row lost); R `cannot_be_deleted` | pass |
| 127 | fresh site x1, 1 site reached; no tenant | partly (no tenant) |
| 128 | Q Loan Approver least rights | pass |
| 129 | Q pins; the 6th-send refusal over HTTP for send only | partly |
| 130, 137 | Q fields; integrity check 1130 OK | pass |
| 131 | H unexpected error logs only the slip name; the refusal text in Error Log not asserted | partly |
| 132 | switch-on checklist (counsel answers): a document, not a test | **untested control** |
| 133 | Q leaver | **FAIL (D3)** |
| 134 | `policy()` reads the database each call (read in the code); R `test_ac10` | pass (inferred) |
| 135 | Q REST door (colleague, line manager). Version rows: **D4** | partly; D4 open |
| 136 | report roles unchanged (the report JSON is not in the diff) | inferred |
| 138 | R tests run as the employee; HR's insert past the policy is **not asserted** | gap |
| 139 | blocked on Grace's script | not built |
| 140 | Q two at once | **FAIL (D2)** |
| 141 | R `test_ac41_a_back_dated_request...` | pass |

### 5.2 Security (01c)

| SEC | Proven by | Result |
|---|---|---|
| SEC-1 | A (whole file); Q REST door; **D1 and D4 break it for a real Loan Approver and for the Version rows** | **fail on D1, D4** |
| SEC-2 | A `ac7`, `ac8`, `ac9` | pass |
| SEC-3 | Q least rights; A. "Open the request in Desk as Loan Approver only" over a real sign-in is **D1** | partly |
| SEC-4 | R `ac41`, `ac42`, `ac43`, `ac44`, `facts_cannot_be_edited`; two sends at once is **D2** | **fail on D2** |
| SEC-5 | R `ac47` to `ac55` (Desk door). Portal approve door not built | pass (Desk) |
| SEC-6 | Q doors over HTTP (method, guest, token, 6th send, no-store) | pass |
| SEC-7 | R limit tests, `ac70`; Q pay sweep (Version, Error Log, Notification Log, Email Queue, Comment, document, list and page as approver and HR). Error text with the limit is covered by R `ac70` (never names the limit) | pass |
| SEC-8 | not built yet (Not accepted) | not built yet |
| SEC-9 | H documents, create deduction (own request refused, HR User refused, order, once only) | pass |
| SEC-10 | Q history | pass (proven) |
| SEC-11 | R `ac10`, `ac11` | pass |
| SEC-12 | D (history row); Desk form not opened | partly |
| PRIV-1 | Q fields | pass |
| PRIV-2 | Q pay sweep; reason never in a notice: notices not built yet | partly |
| PRIV-3 | not built yet (notices) | not built yet |
| PRIV-4 | D (the line); Q manager refused over HTTP | pass |
| PRIV-5 | no purge in this slice (by design); retention is counsel's | **untested control** (a decision, not code) |
| PRIV-6 | send by a leaver: R `ac44`. Approving a leaver's request: **D3** | **fail on D3** |

### 5.3 DevOps (07)

| OPS | Proven by | Result |
|---|---|---|
| OPS-9, 45 | Q no-store on send, page, HR step (real responses) | pass |
| OPS-10 | Q guest refused on send, page, HR steps | pass |
| OPS-11 | R `ac41`; owner only | pass |
| OPS-12 | 3G timing of the built page | **not run** |
| OPS-14, 17, 18, 42 | notices | not built yet |
| OPS-15, 44 | Q 6th send; pins (5, 60, 60 a hour, per user) | pass for send; HR steps pinned, not driven past the limit |
| OPS-16 | no nginx or deploy file in the diff (read the stat) | pass (inferred) |
| OPS-20, 21 | not checked | **not run** |
| OPS-23, 50 | R `cannot_be_deleted`; Q repeat migrate keeps rows | pass |
| OPS-30 | A + Q REST door | pass for a colleague; **fails for the approver (D1)** |
| OPS-31 | H `report_feed_flags_one_person`; section 6 | pass; speed fails at 460 |
| OPS-32 | H slip tests; 9.9 ms a slip | pass |
| OPS-33 | `test_no_repeat_queries_044` 11 OK on a fresh site | pass |
| OPS-34 | Q fields, Q pay sweep | pass |
| OPS-35, 41 | policy read-back after save: R `ac10`; "who changed 30% to 90%" Version row: R `ac10` | pass |
| OPS-36, 37, 39, 40, 43 | not built yet | not built yet |
| OPS-38 | R (each rule through the Desk door) | pass (Desk) |
| OPS-46 | report roles: inference | inferred |
| OPS-47, 52 | H | pass |
| OPS-48 | fresh-site migrate x3; Q repeat | pass |
| OPS-49 | integrity check 1130 OK; Q no stock name reused | pass |
| OPS-51 | A (2 tests) plus Q real User Type save; break-tested | pass (proven) |
| OPS-53 | A `ac4`, `custom_role_never_empty` | pass |
| OPS-54 | A (`export` 0 on every row); fresh site | pass |
| OPS-55 | five DTC rows replayed on a fresh site; count 479 to 478; **no by-name diff** | partly |
| OPS-56 | Q components | pass |
| OPS-57 | A + break-test | pass (proven) |
| OPS-58, 59 | process: dry run on a DTC dump, deploy order | **untested control** (a person, before main) |
| OPS-60 | n/a | n/a |
| OPS-61 | one site read back; no tenant | partly |

---

## 6. Non-functional numbers (measured by me, on `ci_site`, made-up people)

Method: a script (not committed) built made-up employees in a made-up company with a rule set, each with a salary assignment; a quarter of them carry a Loan EMI row and a tenth an advance row for this month. The first 100 were made through the app's own insert (about 9 s each, which is why I did not do 460 that way); the other 360 are copies of those rows written straight to the tables. Each figure is the middle of three runs. These people have **no attendance**, so the base report here is lighter than a real month: read the feed's own cost as the honest figure.

| People | Report with the loan feed | Report without it | The feed adds | `loan_amount` alone, per person |
|---|---|---|---|---|
| 100 | **2.42 s** | 1.30 s | 1.12 s (11 ms a person) | 3.9 ms |
| 460 | **7.96 s** | 4.75 s | 3.22 s (7 ms a person) | 3.0 ms |

**Budget 3 s (AC-101). It fits at about 100 people and does not fit at about 460.** The engineer's "1.8 s for 35 people" is the same order, and cannot be stretched to 460: 51 ms a person times 460 would be 23 s; mine shows it is closer to 7 ms a person, so about 3 s extra, and the report was already 4.75 s without the feed on this site. Per the spec (AC-101, OPS-31) this goes back to Surbhi: batch the read, or accept a slower report, or run it in the background. I did not try a batched version. DTC's real size is 94 to 458, so the larger end is the one that matters.

Slip check: 100 slips, each with its live read and the check, 0.99 s in all, 9.9 ms a slip. 94 submits cost under a second extra. The comparison "on and off" (OPS-32) was not run as two payroll runs; this is the check on its own.

Not measured: page p95 (AC-122), 3G timing (OPS-12), query count of the page. **Not run.**

---

## 7. Failures and defects (section 0 has the table). How to reproduce

- **D1.** On any site: sign in as a user with roles Employee and Loan Approver (company permission A) through the real login; open `/api/resource/Employee Advance`. Or run the red test. The permission row comes from `own_record_permission.on_login` (ALV-249). Fix is for the engineer and security together (my suggestion is in section 2).
- **D2.** Run the red test; or send twice at once from two tabs. In-memory fix that makes it pass: lock the employee row as the first statement of `send_request`, before the employee is read.
- **D3.** Run the red test; mark an employee Left with a waiting request; approve as Loan Approver.
- **D4.** Run the red test: as a System Manager alone, `frappe.get_list("Version", filters={"ref_doctype": "Employee Advance"})`.
- **D5, D6.** See sections 4 and 6.

Debt labels: D1 is **dangerous debt, escalate now** (money path unusable and tests blind to it). The shortcut in `fixtures_095.login()` is **dangerous debt** until D1 is fixed; after that it is **acceptable simplification**. The 6th-send wording is **acceptable simplification**. The made-up slip in H is **temporary debt**: a real Salary Slip test removes it.

---

## 8. Deliberately not automated: what a person must do

I cannot read dev, so **Setup is stated for a person to build**. Every label below was read from the code on this branch (`requests.html`, `portal.js`, `advance_loans.py`, `employee_advance_loans.js`, the Company custom fields) and not seen on a screen. Where I could not confirm a word it says "ask the System Manager". No screenshots exist (nothing deployed); the drawings are in `prototype-v8/index.html`.

**Setup for all cases (do this once).** Sign in as the System Manager at `https://dev.alvoraa.co/app/company`, open the company you test with, find the section **Advances and loans** and set: *Allowed reasons (one on each line)* `Medical`, `Accident`; *Documents needed before a loan is paid* `Security cheques and signed bond`; *Advance limit (% of monthly pay)* 30; *Advances allowed in one month* 1; *Loan interest (% a year)* 12; *Interest method* Flat; *Loan maximum months* 12; *Open loans at one time* 1. Save. You also need: employee R (made-up "Ramesh Kumar") with a login and a submitted salary assignment of base pay 20,000 (limit 30% = ₹6,000); a Loan Approver A who is a different person, with the role **Loan Approver** and the company permission; an HR Manager H, a different person; a colleague C and a line manager M. If the dev site has no payroll rule set, the report and slip cases cannot be done until the System Manager makes one (**ask the System Manager; I could not check dev**).

**How to reach the employee panel (used in H1 to H5).** Open `https://dev.alvoraa.co/hrms-employee`, signed in as Ramesh. In the left menu, under **Requests**, click **Request Advance**. If the item is not there, ask the System Manager to switch the advance-request feature on for the company.

| ID | Title | Who signs in | Result |
|---|---|---|---|
| H1 | Ask for an advance inside the limit | Ramesh (Employee, portal) | Not run |
| H2 | Ask above the limit | Ramesh | Not run |
| H3 | Ask for a loan and read the cost | Ramesh | Not run |
| H4 | Second advance in the same month | Ramesh | Not run |
| H5 | A colleague cannot see the request | Colleague C, then manager M (Desk) | Not run |
| H6 | The Loan Approver sees and approves it (**this fails today: D1**) | Loan Approver A (Desk) | Not run |
| H7 | HR's two steps for a loan | HR Manager H (Desk) | Not run |
| H8 | The slip must match the report | HR Manager H (Desk) | Not run |

**H1. Ask for an advance inside the limit.**
1. Reach the panel (path above). Under "What do you need?" leave **Advance** ticked (the question shows only when your company offers loans).
2. Click the **Purpose** box. If a list shows, choose `Medical`.
3. In **Amount Requested (₹)** type `5000`.
You should see: under the amount, "Your limit this month: ₹6,000 (30% of your monthly pay). Type an amount." and, once you type, "You ask for ₹5,000. It is taken from your December 2026 salary, in one go. No interest. On your salary slip it shows as "Advance Recovery"." Under the reason: "Only Management and HR Managers can read this. Your manager and the store HR cannot."
4. Click **Submit Request**.
You should see: the toast "Your request was sent to Management. You will see the answer on this page." and, under **Previous Advances**, a row "Advance ₹5,000 - Medical" with the badge "Waiting for approval".
It is a Fail if: the amount line shows a different limit, the page shows anyone else's name or limit, or no row appears.
Why it matters: this is the one screen every employee uses, and it must show only their own limit.

**H2. Ask above the limit.** Same path. Choose `Medical`, type `8000` in **Amount Requested (₹)**.
You should see, in red under the amount: "₹8,000 is over your limit of ₹6,000. Ask for ₹6,000 or less." Click **Submit Request**: the same sentence and **no new row** under Previous Advances.
It is a Fail if: a row is created. Why it matters: the limit is a money rule and the server must refuse as well as the screen.

**H3. Ask for a loan and read the cost.** Same path. Under "What do you need?" click **Loan**. Choose `Accident`. Type `30000` in the amount and `6` in **Months to pay it back**.
You should see: "If approved as asked: ₹5,300 a month for 6 months. The first one comes off your January 2027 salary. You pay back ₹31,800 in all: ₹30,000 plus ₹1,800 interest (12% a year)." (the month names follow today's date) and "Before the money is paid, you give HR: Security cheques and signed bond. They are returned when the loan is fully paid." Type `13` months: "Loans run for 2 to 12 months. Choose a number from 2 to 12."
It is a Fail if: the EMI is not ₹5,300 for flat 12% (₹5,176 if the method is Reducing balance).
Known gap (D5): there is **no** "How is ₹5,300 worked out?" line and no "What happens if I leave the company?" line. Record that as expected until it is built.

**H4. A second advance in the same month.** After H1 has been sent and not declined, go back to the panel.
You should see: a yellow box "Not available this month. You asked for an advance on <the date of H1>. The company allows 1 a month. You can ask again from 1 Jan 2027." and **Submit Request** greyed.
It is a Fail if: you can send a second one.

**H5. A colleague and a line manager cannot see the request.** Sign in as Meena (colleague) at `https://dev.alvoraa.co/app/employee-advance`. You should see no rows. Then open `https://dev.alvoraa.co/app/employee-advance/<the request name from H1>` (ask Ramesh for it; it looks like `HR-EAD-2026-00012`). You should see a "no permission" message, not the request. Repeat as the line manager M (who holds Expense Approver).
It is a Fail if: Meena or M sees Ramesh's reason or amount anywhere, including the list, the form, search in the top bar, or Reports. Why it matters: this was the original hole (ALV-600): a request says someone is short of money and why. After the test nothing needs undoing.

**H6. The Loan Approver sees and approves.** Sign in as Loan Approver A at `https://dev.alvoraa.co/app/employee-advance`. You should see Ramesh's request in the list. Click it. Click **Submit** (the standard button) and confirm.
You should see: the request becomes Submitted ("approved"), with "Decided by" showing A.
**Expected result today: Fail.** The list is empty because of D1. Record it as Fail and do not retry. After the fix it must pass.
Then, still as A, open a request that A raised themselves (ask the System Manager to make one): **Submit** must say "You cannot approve your own request. This request is yours. Another person with the Loan Approver role has to decide it."

**H7. HR's two steps for a loan.** Sign in as HR Manager H and open the approved loan at `https://dev.alvoraa.co/app/employee-advance/<name>`. The toolbar has a menu **HR**.
1. Click **HR**, then **Create deduction**, type the month `2027-01`, click **Create**. You should see: "Tick the Security cheques and signed bond first." and no deduction.
2. Click **HR**, then **Documents received**. The page reloads and the button becomes **Documents returned**.
3. Click **HR**, then **Create deduction**, month `2027-01`, **Create**. The button disappears. In Desk go to `https://dev.alvoraa.co/app/additional-salary` and find one row: component **Loan EMI**, recurring, amount ₹5,300 (₹4,417 if the approver lowered the amount to ₹25,000), from 1 Jan 2027.
It is a Fail if: step 1 makes a deduction, or step 3 makes two.
Edge: sign in as H on a request H raised: every HR step must say "You cannot do this on your own request. Another HR Manager has to do it."

**H8. The slip must match the report.** (Needs the payroll rule set; **ask the System Manager**.) After H7, as H open `https://dev.alvoraa.co/app/salary-slip`, make a slip for Ramesh for January 2027 and **before** saving it again remove the Loan EMI row; click **Submit**. You should see the title "This slip does not match the report" and the code SLIP-REPORT-MISMATCH. Put the row back by saving the slip again and submit: it goes through. Compare with the report at `https://dev.alvoraa.co/app/query-report/Salary Components and Workings` for company and month: the **Other deductions** column for Ramesh equals the slip's Loan EMI.
It is a Fail if: a slip with a different advance/EMI amount submits, or the report and slip differ by a rupee. Cancel the test slip afterwards.

Also for a person, and not testable here: restore drill on a copy (OPS-22), DTC dry run of the migrate on a dump (OPS-59), counsel's answers C-1 to C-8 (AC-132), 3G timing of the built page (OPS-12), reading the DTC rows after the live migrate (OPS-55 by name), a tenant Role Profile carrying Loan Approver (AC-16), and every screen of prototype v8 on a real phone once D5 is settled.

---

## 9. Subtract pass

Removed from my own work before handing off: a duplicate-thread test for approve (it could not fail on our code: Frappe's own stale-copy check stops it first), a "limit" word ban on Company field labels (the cap field is correctly named "limit"), and a second copy of the engineer's nineteen access tests that a subclass would have run again. Kept: only tests that failed once for the right reason. Nothing else to delete without losing an AC.

---

## 10. Verdict: **FAIL**

Not because of the unbuilt pieces (3 and 6 are not held against it). It fails on four built-piece defects, three of them P1:

- **D1 P1** a real Loan Approver cannot see or decide any request.
- **D2 P1** two sends at once save two requests (AC-140).
- **D3 P1** a request of someone who has left can still be approved (AC-133, PRIV-6).
- **D4 P2** a System Manager alone can read the request history rows.
- **D5 P2** the "after you send" screens of v8 are not built, and several v8 words are missing.
- **D6 P2** the report does not fit the 3 s budget at about 460 people (7.96 s).

Counts (all run by me, `ci_site`, schema from the branch code): engineer's 75 pass (19 + 43 + 13); DOM 45 run, 0 failed; mine 22 run, 18 pass, 4 red on purpose. Full app suite: not finished (stopped). Not covered: see section 5, mainly AC-29, 35 to 40, 54, 92 to 95, 108, 122 to 125, SEC-8, PRIV-3, OPS-12, 20, 21, 58, 59.


---

# Re-test after fix round 1 (8 Dec 2026)

Tester: hrms-test-automation-engineer. Code under test: branch `slice/095-loans` at `36950167` (rebased on origin/dev `1ac56954`), plus my test commit on top (see the end).
Stack: `alv095-bench` / `alv095-db` / `alv095-redis`, sites `test_site` (no alvoraa_goals) and `ci_site` (built the way CI builds it, with alvoraa_goals). Both have the D1 Property Setter in them (read from the database, not assumed). One run at a time on each site. Frappe v16.35.0.

## R0. Verdict: **PASS WITH KNOWN DEFECTS**

D1, D3, D4, D6 and P4 are closed. D2 is closed on the portal door and **still open on the Desk/REST door** (AC-140 says "insert"; two plain inserts at once still save two). D5 is built but is **not the same as v8 in six places the notes do not list**. Nothing new is P0 or P1.

| # | Was | Now | Proof |
|---|---|---|---|
| D1 | P1 | **Closed** | Red test green (`test_a_loan_approver_who_really_signs_in...`). Break-test: with the Property Setter and its re-creation switched off in memory it is red with `'PURPLEKITE' not found in '{"data":[]}'`; restored, green. Attack matrix over real HTTP: R2 |
| D2 | P1 | **Half closed, now P2** | Portal send: green (`TestTwoAtOnce`), break-test with the lock off: red `2 != 1, saved 2`. Desk insert, two real connections: **2 saved** (new test, red on purpose) |
| D3 | P1 | **Closed** | Red test green. Break-tests: with `check_borrower_active` off, both the approve test and the HR-steps test are red (`ValidationError, PermissionError not raised`, `ValidationError not raised`) |
| D4 | P2 | **Closed** | Red test green. Break-test with the two Version hooks off: red `System Manager alone reads 7 history rows`. Other doctypes' rows unchanged and the alvoraa_goals hook still registered: new test, both sites |
| D5 | P2 | **Built, with differences** | R5. Not walked on a live site (no web server is published on my stack); rendered the real page and script with made-up data instead |
| D6 | P2 | **Closed** | R6 |
| P4 | P4 | **Closed** | AC-45 says "the 6th gets \"Try again later\"". The code now says that. My old assertion ("Too many tries") was my own mistake against the spec; the engineer's one-line change in my test is right. Nothing else in my file was weakened. The fixture change (no longer deleting the User Permission at sign-in) makes the fixtures closer to a real login, so it is stricter |

## R1. What I ran (all by me, today)

| # | Command | Site | Result |
|---|---|---|---|
| 1 | `bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_advance_access_095` (three runs) | test_site | 19, 19, 19 run: OK each time |
| 2 | same, `test_advance_rules_095` (two summaries) | test_site | 34 + 9 = 43 run, OK |
| 3 | same, `test_advance_hr_payroll_095` (two runs) | test_site | 16 run, OK; 16 run, OK |
| 4 | same, `test_advance_qa_095`: first run, before my new tests | test_site | 20 + 2 = 22 run, OK (the four red tests of round 1 are all green) |
| 5 | same, `test_advance_qa_095`: after my new tests, final | test_site | 27 + 2 = **29 run: 27 OK, 1 red on purpose (D2 Desk), 1 expected failure (N1)** |
| 6 | `test_no_repeat_queries_044` | ci_site | 11 run, OK |
| 7 | `test_home_076` (two summaries) | ci_site | 6 + 18 = 24 run, OK |
| 8 | 18 other modules that touch Version, own_record_permission, payroll_slip, payroll_month, the report or Employee Advance (list below) | ci_site | all OK, **0 failures** |
| 9 | `node scripts/run_dom_tests.js` | host | 45 run, 0 not run, 0 failed (the 095 file: 17 passed in its own summary line) |
| 10 | `python3 scripts/check_app_integrity.py` | host | 1132 checks, OK (doctype-shadowing check skipped: no bench path) |

Row 8, modules and counts (all OK): own_record_permission_alv249 32+1, portal_security_010 45+5, manager_scope 17, inbox_counts_034 17+2, break_and_reason_alv328 2+16, announcements_076 59, salary_report 24+4, daily_workings_alv358 6+23, daily_rate_alv518 10+4, payroll_month 41, pay_slip_marks_067 22+2, salary_slip_history_487 9, overtime_091_db 23, grooming_cap_066 42, erpnext_integration_178 15, leavers_alv520 8, leave_credit_rows_063 19+24 (1 skipped), punch_fix_087 134. With 044 and 076 that is 20 modules, **641 tests, 0 failed, 1 skipped.**
How I chose them: grepped `alvoraa_portal/alvoraa_portal/tests` for `own_record_permission`, `payroll_slip`, `payroll_month`, `"Version"`, `Employee Advance`. That gave about 55 files; **I did not run all 55**. I ran the ones that read the changed report, the changed hooks (Version, Employee Advance) or the own-record permission directly. The other ~35 that only mention a `Version` row by `frappe.get_all` (which ignores permission hooks) are **not run**: inference, not proof.
**Flakes: none seen.** Access ran three times and qa twice with no flip. The "user type" test that failed once in a disturbed window in round 1 passed every time.
**Full alvoraa_portal suite (298 files): not run**, as in round 1.
**Environment trap, found and cleared by me:** `alv095-redis` had 600 jobs waiting in the `default` queue (no worker on this stack takes them). At 600, Frappe refuses new jobs with "Too many queued background jobs", and any test that inserts a User then fails in `setUp`. I deleted that one list (own stack, junk jobs). Anyone on this stack will meet it again after a few hours of runs.

## R2. D1: the Property Setter, attacked over real HTTP

The fix sets `ignore_user_permissions = 1` on Employee Advance `employee` for every role. So the row lock (`advance_query_conditions` / `advance_has_permission`) is the only guard. New tests in `test_advance_qa_095.py`, class `TestD1EveryDoorEveryPerson`. Each person signs in through `/api/method/login` and calls every door:

- Doors (17): REST list, REST one, `frappe.client.get_list`, `get_value` (by employee, and by name for the amount), `get`, `get_count`, `reportview.get` (two shapes), `reportview.export_query`, report "Employee Advance Summary", `search_link`, `search_widget`, `getdoc`, `get_group_by_count`, the hrms `get_advances` lookup (with and without `advance_id`), and the Employee form's Connections count.
- People (8): colleague, line manager (Expense Approver), HR User, **HR Manager of another company**, **Loan Approver of another company**, Salary Approver, Employee Self Service only, System Manager alone. Allowed, as controls: the borrower, the Loan Approver of the company, the HR Manager of the company.

Result: **0 leaks to any of the 8**: no amount (5731), no reason text, no request name, no count above 0 on the count doors, and `get_advances` refused for each. Control: the three allowed readers get the request on the list door, and every door answers for an allowed reader (the export and the Summary report answer 403 for everybody, on purpose, `export` 0).
Break-test: lock switched off in memory (query condition empty, one-record check True): the same test is red; about ten doors leak to every one of the eight people (rest list, rest one, get_list, get_value twice, get, reportview twice, getdoc, search). So the matrix can fail and the lock is what holds it.
Also tested, because the Property Setter also stops Frappe's old "Employee = me" guard on **writing**: `test_a_colleague_cannot_file_an_advance_in_somebody_elses_name_over_rest`: a colleague POSTs an Employee Advance for another employee (same company, and another company) in a company with **no** policy set, where the born-clean rule does not run. Refused. Control: the same POST for her own record works. Break-test: lock off, the forged request is saved (`HR-EAD-2026-00154`). So the one-record check is what stops it. **Good: but note this makes `advance_has_permission` carry a write guard it was not written for.**
hrms / erpnext readers: Expense Claim's advances list (`get_advances`) is covered above; Payment Entry and Journal Entry references reach an advance only through Frappe's link search and read, which is the `search_link` / `get` doors above. **Inference, not run through a real Payment Entry or Journal Entry.**
**Not tested, assumption:** an HR Manager who also has a narrow Employee User Permission (the DTC pattern). Before the fix, that permission narrowed which advances HR saw; now HR sees every advance of the company. The spec says "HR Manager of the company", so I read this as intended. Say so if a client wants branch-level HR.

**N1 (new, P3, found here): the Employee form's Connections count tells anyone who can open an employee that a request exists.** `frappe.desk.notifications.get_open_count` counts with `frappe.get_all`, which no permission hook can narrow. A line manager, an HR User and an HR Manager of another company all read "Employee Advance: 1" on Ramesh's Employee form. No amount, no reason. Not caused by D1; it was there before. Test: `test_KNOWN_P3_the_employee_form_connection_count...` (`expectedFailure`; it turns into an "unexpected success" when someone closes it). Fix is the engineer's call: drop Employee Advance from the Employee form's connections (an `override_doctype_dashboards` hook), or accept it. SEC-1 says "counts"? I could not find the word in 01c; ask the security engineer.

## R3. D2: two sends at the same moment

The engineer's claim ("narrowed, not closed") is **true, and the wording is fair**. Proof: `TestTwoAtOnce.test_two_desk_inserts_from_one_person_at_once_save_exactly_one` (new): two real database connections, each a plain `frappe.get_doc(...).insert()` as the borrower (the Desk and REST path, no `send_request` in front), the first held open for 1.5 s after its count. Result: **2 saved** (`HR-EAD-2026-00188` and `-00189`). The portal door (`send_request`): exactly 1 saved, the second gets "Not available this month".
Why: on the plain insert, Frappe's permission check reads first, which fixes MariaDB's snapshot; the `FOR UPDATE` on the employee row then waits correctly, but the count that follows still reads the old snapshot. SEC-11 says the lock must be "taken before the first read in the transaction". **Suggested fix, not proven:** make the two counts (`counted_advances`, `open_loans`) locking reads. I tried a quick in-memory version and it broke the test set-up, so I do not claim it works.
Who can do it in real life: one person on two tabs filing from Desk, or a Data Import with two rows for one person; the portal's double tap is safe. **P2**: AC-140 as written ("two connections insert an advance") fails for the plain insert. The test stays **red on purpose**, like round 1's four.

## R4. D3: the wider leaver block

Spec: PRIV-6 says a leaver cannot approve (SEC-5) and cannot send (SEC-4), and that an open balance at exit is recovered by hand only, nothing automatic. AC-133 tests approve only. The engineer also blocks "Documents received" and "Create deduction" for a leaver; "Returned" and Decline stay open. My reading:
- It fits PRIV-6's intent ("nothing is taken from final pay automatically") and DTC's policy (balance on exit comes from the Full and Final Statement, by hand; AC-93 is the stop-the-deduction path, which is on the existing Additional Salary and is **not** blocked).
- **What it breaks:** an advance approved in the days before someone leaves, whose status turns Left before HR clicks Create deduction. HR then cannot create the one-month deduction and must put the amount into the Full and Final Statement by hand. That is what the policy says, so I rate it acceptable, not a defect. Surbhi may want to say yes in writing, because it is wider than the spec's test.
- **N2 (P4, wording):** the refusal for all three uses the sentence "This request cannot be approved because the employee is no longer active... You can still decline it." For HR clicking Create deduction or Documents received, "cannot be approved" and "decline" are the wrong words. Test: `TestLeaverAndBatch...` asserts the refusal, not the words.

## R5. D5: prototype v8 parity

**Not walked on a live site.** My stack publishes no web port, so I could not sign in with a browser. What I did instead: loaded the **real** `hrms-employee.html` with its includes, CSS and `portal.js` in jsdom, fed it made-up page data (sample people) for each of the 16 employee screens, took what a person can read (computed styles, so hidden parts do not count), and compared it **word by word** with the same 16 screens of v8, drawn by running v8's own code. Then I saved the built panel with the brand colours, in headless Chrome, at 800 px wide. **Screenshots: `docs/slices/095-employee-loans/screens/built_<screen>.png` (built) and `v8_<screen>.png` (drawing, 390 px phone frame in a 1000 px page). All sample people.** Phone width (390 px), dark theme and the "send failed" screen (`e_failed`) are **not checked**.

Differences from v8, none of them in the engineer's list:
1. **Start screens show the form at once.** v8 `e_panel`, `e_adv_used`, `e_nosal`, `e_loan_open` show the two cards and "Your requests" and nothing else until a card is picked. Built: "Advance" is already ticked and the whole form (Reason, Amount, Send to Management, Cancel) is open. When Advance is closed, the Loan form is open with its heading "Your loan" and no card ticked.
2. **Button order.** v8: "Cancel", then "Send to Management". Built: "Send to Management", then "Cancel".
3. **Form heading and card.** v8 puts the heading "Your advance" / "Your loan" in a separate card below the two cards. Built: the heading is above the cards, in the same card.
4. **A request's own screen has no title bar.** v8: "← Back  Your request". Built: keeps the page heading "Request an advance or a loan / Ask the company for money in an emergency. Management decides." and a boxed "← Back"; the words "Your request" are not there.
5. **Repaying table month names.** v8 and AC-38: "Jan 2027", "Feb 2027". Built: "January 2027", "February 2027". The engineer's DOM test asserts the long form, so test and code agree with each other and not with AC-38.
6. **"Why ₹X?" text lacks one sentence.** v8: "...= ₹4,417 a month. In all you pay back ₹26,502. On your salary slip it shows as "Loan EMI"." Built leaves out "In all you pay back ₹…".
7. **List row.** v8: "Advance ₹3,000 [Deducted] Sent 4 Aug 2026. Taken from your August 2026 salary." Built: "Advance ₹3,000 - Medical", the date, the chip and an **"Open" button**. The reason after the dash and the Open button are not drawn in v8. (The sub-line is the engineer's disclosed omission.)

Engineer's list, each confirmed present as stated: no "Not accepting this" button, its sentences or screens (e_docs, e_docs_m, e_advlow, e_repaying all lack the block); no "You will get a notice when it arrives"; no "What happens if I leave the company?" (v8 itself says "not on screen"); no "HR paid you on 9 Dec 2026 by bank transfer" and no "Your limit this month was ₹6,000" on a finished advance; no sub-line on list rows; the Copy button sits above the "Your loan" text in `e_nosal`, v8 has it below. v8's "Type an amount and the number of months to see what you will pay each month." (the loan form before typing) was **not rendered by me, not checked**.
Everything else in the 16 screens matched v8 word for word, apart from the sample figures I chose.
**Rule: prototype parity needs Surbhi's yes for each of items 1 to 7.** Items 1 and 7 are the ones a user will notice first.

## R6. D6: report speed on `ci_site`, same quiet machine, median of 3

Method: made-up people already on `ci_site` (460, a quarter with a Loan EMI row, a tenth with an advance row, **no attendance rows**). 100 = the first 100 of the report's own list. "Before" is the old code recreated in memory: hrms' own `get_additional_salaries` once a person, then the two components. "After" is the code on the branch. Same script, same minute, nothing else running. Old and new loan figures were compared for every person: **identical for all 100 and all 460**.

| People | Feed off | Before (hrms read a person) | One new query a person | After (batched, the branch) | Loan read alone, before | after |
|---|---|---|---|---|---|---|
| 100 | 0.63 s | 0.65 s | 0.63 s | **0.49 s** | 0.124 s | 0.004 s |
| 460 | 2.26 s | 2.86 s | 2.78 s | **2.17 s** | 0.698 s | 0.011 s |

At 460 the whole report now takes **2.17 s: inside the 3 s budget (AC-101)**. In round 1 I measured 7.96 s, on a busier machine; do not compare across the two. **Caveats:** these people have no attendance, so the base report is lighter than a real DTC month (the engineer's profile says the base is the slow part); the first run of each mode is colder, so the feed-off figure is slightly high; I did not run it at the real attendance volume. **Inference: the loan feed is no longer the thing that decides whether the report fits.** The base report at real volume is still unmeasured.

## R7. Coverage added in this round (one test per thing found)

| Test | What it proves | Break-test |
|---|---|---|
| `TestD1EveryDoorEveryPerson.test_nobody_but_the_three_readers...` | 8 people x 17 doors, 0 leaks | lock off: red, ~10 doors leak |
| `...test_the_three_readers_still_read_it...` and `...test_every_door_in_the_list_really_answers_for_the_hr_manager` | positive controls, so a wrong parameter cannot pass for nothing | n/a (they are the controls) |
| `...test_a_colleague_cannot_file_an_advance_in_somebody_elses_name_over_rest` | the write side of the Property Setter | lock off: forged request saved |
| `...test_KNOWN_P3_the_employee_form_connection_count...` | N1, expected failure | n/a |
| `TestTwoAtOnce.test_two_desk_inserts...` | D2 Desk door, **red on purpose** | n/a (it is the red) |
| `TestD4OtherHistoryRowsAreUntouched` | other doctypes' Version rows read the same with and without the new hook; the alvoraa_goals hook is still registered (ci_site) | green on both sites; not break-tested (it asserts "no change") |

Subtract pass: nothing removed from the engineer's tests. In my new ones I dropped a `print` I added while debugging and tightened one control (the `get_advances` door cannot be given a body check with a draft advance, so it is asserted as refused for the denied and answering for HR).

## R8. Hand test cases H1 to H8, after the fix round

**Not run, any of them.** There is no web server on my stack and I may not touch dev. Server-side equivalents are proven above by tests (H5 by R2, H6 by the D1 test, H7 step 1 to 3 by the rules tests, H4 by the closed-card tests). The words below were read from `requests.html`, `portal.js` and `advance_loans.py` on this branch. **Changes since the round 1 text (section 8):**
- Every case that said "Submit Request" now says **Send to Management**; "Previous Advances" is now **Your requests**; the closed choice is the dashed card with the words "Not available", not a yellow box (H4).
- **H3:** the "known gap" is gone. After typing `30000` and `6` you should now also see the line **How is ₹5,300 worked out?**; click it and read "12% a year on ₹30,000 for 6 months is ₹1,800. (₹30,000 + ₹1,800) ÷ 6 = ₹5,300 a month. On your salary slip it shows as "Loan EMI"." The "What happens if I leave the company?" line is still **not** there (v8 marks it "not on screen").
- **H4:** you should see the Advance card dashed with "Not available" and the sentence "Not available this month. You asked for an advance on <date of H1>. The company allows 1 a month. You can ask again from 1 Jan 2027." The Loan card stays pickable. It is a Fail if the Advance card can be ticked.
- **H6:** the expected result is now **Pass**: Anil sees Ramesh's request in the list and can open it and Submit. Sign-in must be a real sign-in, not "login as" from Desk.
- **H1, H2** and the three screens of piece 2 have no screenshots from dev; use `screens/v8_*.png` for what is drawn and `screens/built_*.png` for what the build draws (sample people).
- **New H9. A leaver's request.** Who: System Manager sets Ramesh's status to Left (Desk, `https://dev.alvoraa.co/app/employee/<Ramesh>`, change **Status**, set **Relieving Date**, Save). Then, as HR Manager H, open Ramesh's approved loan and click **HR**, **Documents received**. You should see: "This request cannot be approved because the employee is no longer active. Nothing was changed. You can still decline it." It is a Fail if the tick is saved. Put Ramesh back to Active afterwards. Why it matters: a leaver's money must not start moving; the words are known to be wrong for an HR step (N2). Result: Not run.
- **New H10. Two Desk saves at once.** Two people cannot do this by hand at the same moment; skip it. D2 is proven by the test.
Result for H1 to H9: **Not run**. Human checklist items from round 1 (restore drill, DTC dry run, counsel answers, 3G timing, real-phone pass of v8) are unchanged.

## R9. Open items for the owner

| # | Sev | Item | Owner |
|---|---|---|---|
| D2-desk | P2 | Two plain inserts at once save two (AC-140, SEC-11). Red test on the branch | engineer |
| D5 items 1 to 7 | P2 | Built screens differ from v8; needs Surbhi's yes per item (or a rebuild) | Surbhi / engineer |
| N1 | P3 | Employee form Connections count shows that a request exists | engineer, security engineer |
| N2 | P4 | Leaver refusal wording is wrong for the two HR steps | engineer |
| AC-38 month names | P4 | "January 2027" vs the spec's and v8's "Jan 2027" | engineer or BA (change the AC) |
| Untested | | HR with a narrow Employee User Permission now sees all company advances; real Payment Entry / Journal Entry path; report at real attendance volume; 390 px and dark theme; every H case in a browser | |

---

# Re-test after fix round 3 (8 Dec 2026)

Worktree `/Users/mac/hr-app/.claude/worktrees/095-loans`, branch `slice/095-loans`, tested at b2cf0024 plus one test edit (committed after this report). Stack `alv095-*`; `test_site` and `ci_site` were migrated from this branch's code. Every number below is from a run I did today. The machine was busy (host load 4 to 9, another session's bench `alv585` at 70% CPU), so the timings are slower than a quiet machine. Probe scripts were piped in over stdin; the test data they made was rolled back or cleaned, and I checked it is gone.

## V0. Verdict: **PASS WITH KNOWN DEFECTS** (no P0, no P1)

Open: P2 first sync is 10 times slower than the notes say (4 s, not 0.4 s); P3 HR Manager cannot cancel an Additional Salary; P3 a hand-amended deduction leaves the page wrong; P3 prototype differences; 34 of 81 neighbour modules not run.

## V1. The architect's Blocker, the staff list leak: **closed, and the explanation found**

- **Why the HTTP call still answered 1 row with the Property Setter back (proven):** the app's own ALV-249 `request_guard.drop_permission_skips` (a `before_request` hook) deletes `ignore_user_permissions` from every web request before Frappe reads it. A spy on `search_widget` showed `flag=False` arriving from a request that sent `1`. So over HTTP the leak was **not reachable** (two defences, the guard and the Property Setter). It was reachable only in process (server code calling `search_link`) or if the guard were ever removed. The engineer's test was not blind, but it could never fail.
- **Real HTTP, real sign-in (cookies + CSRF) against a running server on test_site:** plain employee, flag as `1`, `true`, `True`, GET and POST: 1 row each, with the Property Setter present and absent. In process with the Property Setter back: 40 rows.
- **Fix to the test:** `TestD1OptionE.test_1_...` now also makes one HTTP call with the guard switched off (patch), so it reaches the field itself. Proven with the guard off over the test client: Property Setter gone gives 417 "does not allow ignoring user permissions" (safe); Property Setter back gives **200 with 40 rows**.
- **Break-test (fix off in process: Property Setter put back and `free_employee_link` made a no-op):** test_1 **fails** on the HTTP check (every employee listed); with the fix it passes.
- **Other doors over real HTTP, 4 people** (plain employee; Loan Approver with a Company permission; Loan Approver with none; HR Manager of company B): `search_link`, `search_widget`, `client.get_list`, `/api/resource/Employee`, `reportview.get`, each also with the skip flags sent. Plain employee 1 row on every door. Approver: 1 row everywhere, 13 (own company A only, none of B) on the search with reference Employee Advance and the flag (the accepted side effect). Awesome bar: Employee is not in Global Search settings on this site, so it returns no employee (a 0 that means "not indexed", not a test of the rule). **Fixture note:** the HR Manager "of B" in this fixture has no Company User Permission, so it sees all 40 employees on every door. That is the stock HR Manager behaviour on a user with no company row, not caused by this slice; a real HR login carries the Company row.

## V2. Option E: **closed** (22 of 23 probe checks passed; the one "fail" was my own expectation, see below)

Real HTTP for the reads, in-process for the sync events. Seeded colleague rows were checked as readable first (HR of A reads Attendance 3, Leave Application 2, Expense Claim 1, Salary Slip 1, Salary Structure Assignment 10), so the 0s mean something.
- Approver (with or without Company permission), real sign-in: Employee 1 (own), Salary Structure Assignment own only, Salary Slip 0, Attendance 0, Leave Application 0, Expense Claim 0. Company A request: list shows it, form opens (200). Company B request: 403.
- Tag: sync rows are marked; a row HR made by hand for the same employee is kept and stays untagged; an HR "all document types" row for an approver survives role removal.
- Events (each checked): role removed (rows 0), role granted (back), login disabled (0), enabled (back), new joiner (rows for both approvers; joiner appears in the HTTP search), company change A to B (rows go), Company permission for B added and removed on one approver (B rows come and go), same on an approver with no permission (A rows replaced by B rows, then back to A). The one "FAIL" printed was my script expecting 4 B rows when the joiner I had moved there made it 5. Migrate: Property Setter removed, tagged rows kept, hand rows kept, run twice gives the same rows. Manager rows survive migrate (engineer's test 7 passed in both qa runs).
- **06b test 5 break-test (the one the engineer skipped), run:** delete the approver's tagged rows: the approver's list loses the request and the form gives 403; run the sync again and it reads again.

## V3. B-1 / N1 request count: **closed**, over HTTP, using the Employee form's own calls (`get_timeline_data`, `get_submitted_linked_docs`, `get_open_count`)
Line manager, HR User, HR Manager of another company: count 0 and the request id not in the linked list. Colleague: 403. Borrower and HR Manager of A: count 1 and the id present. The Loan Approver gets 403 on the borrower's Employee form (cannot open it), so there is no count to show them. A control that the count was non-zero before masking comes from the borrower's 1, and from the engineer's break-tests (not repeated by me).

## V4. M-1: **closed**; judgment on the choice
Left approver: list empty, form 403, own tagged rows 0. Active again: reads again. Approver with no Employee record and a Company permission: still reads (as the engineer chose). **Judgment:** this matches spec line 383 (D3), which is still marked `[ASSUMPTION]` and was never confirmed by Surbhi, and it matches the security reviewer's own proposed fix. Accept, but get her yes. Note: in this app, setting an employee to Left already disables the login (User.enabled went 1 to 0), so over HTTP a leaver cannot even sign in; I re-enabled it by hand to test the read rule. A user with no Employee record who leaves the company is only stopped by disabling the login.

## V5. Cancelled deduction: **works, with two things the user must know**
- Found: **HR Manager cannot cancel an Additional Salary** (stock hrms: cancel only for System Manager; HR Manager got 403, System Manager 200). The notes say "HR cancels". A System Manager has to do it, or the tenant has to give HR the right.
- After the System Manager cancels: link released, a Version row written, the page changes from "Repaying" to "Approved", still owes 31,800, a second loan is still refused (still open), and Create deduction works again.
- **Amend by hand does not re-link (proven):** the amended row is live and will be taken from pay, but the request has no link, so the employee's page still says "Approved" and "owes ₹31,800, 0 paid" while the slip deducts. Create deduction then refuses with hrms' raw message "Additional Salary: HR-ADS-... already exist for Salary Component: Loan EMI for period 2026-12-01 and 2027-05-31", so there is never a second live row (checked: one). P3.

## V6. Comments: **closed**
Real HTTP. A comment on a request: shown in the Desk form (`getdoc`) to the borrower, the Loan Approver and HR Manager of A; form refused (403) for colleague, line manager, HR User, HR of B and the System Manager; System Manager's Comment list for Employee Advance is empty while a comment on an Employee is still readable (the hook is limited to requests). Website Manager not run by me (engineer's test only).

## V7. Open on every row, against prototype v8: built as asked; differences I can see in the r3_* pictures
Open on every row: present on all four rows. Differences from v8 (besides that one): (1) v8's list rows have the status chip beside the title and a sub-line "Sent 4 Aug 2026. Taken from your August 2026 salary."; the build puts the chip and Open on the right and shows another sub-line; (2) "What do you need?" and "Your requests" are small grey capitals with a rule in the build, bold headings in v8; (3) the build draws radio circles on the two cards, v8 does not; (4) the build keeps the page heading "Request an advance or a loan" above the cards, v8 has the title bar "Advance or loan"; (5) on a request's own screen the Back button is a bordered button, v8 a plain link; the numbered steps in the build are flush to the card edge with no bold lead-ins, v8 indents them and bolds "Approved", "Next: give HR..."; (6) chips are filled in the build, outlined in v8; (7) "Why ₹5,300?" is a plain triangle line with unshaded text; the v8 "Your security cheques and signed bond: held by HR since..." box is absent in the repaying picture (could be only because the sample has no documents; not checked). The "Not accepting this" parts are the known omission. **390 px picture: the right-hand side is cut off (the Open buttons and chips are not visible).** I could not tell a capture artefact from a real overflow (the same `req-item` classes serve other lists); **not checked on a real phone, P2 to check by hand.** All of these need Surbhi's yes or a fix (prototype parity rule).

## V8. Minors: **closed**
Past month refused with "Choose this month or a later one..." (my run). Joiner mid-month starts on the joining day: engineer's test passed in two runs, not separately probed by me. Wrapper reads the kind from the database: over HTTP as HR, a loan sent with kind "Advance", and with kind left out, both refused ("A loan is taken from salary in monthly parts"). Open-loans field: Custom Field gone and not in the Company meta on both sites (the database column stays, harmless: Frappe does not drop columns); grep of code, JS, HTML, JSON, CSV finds only the removal code and its own test. The spec and prototype references the engineer listed are still there.

## V9. Numbers, `ci_site`, 460 people, Frappe v16.35.0, busy machine (load 4 to 9), median of 3
| What | Engineer's note | Mine |
|---|---|---|
| First sync of one approver, 460 rows | 0.39 s | **3.4 to 4.3 s (median 4.2 s)**; granting the role: 4.0 s |
| Sync with nothing to change | 0.012 s | 0.010 s |
| `sync_all`, 4 holders | 0.041 s (1 holder) | 0.028 s |
| Approver's Employee Advance list, cold | 0.41 s | 0.396 s |
| Same, warm / queries | 0.013 s | 0.013 s / 4 queries |
| One company change and back, with one approver vs none | not measured | 3.0 s vs 2.5 s (about 0.25 s per save) |
| Report, 100 people | 0.49 s | 0.43 s |
| Report, 460 people | 2.17 s | 2.0 s (budget 3 s) |
The engineer's first-sync figure does not hold: 460 Document inserts cost 4 s, so DTC with 600 staff is about 5 s per approver, once, at grant or migrate (the save of the User or the migrate waits for it). **P2 for DevOps/engineer to correct the notes or batch the inserts.** Joiner events cost about 0.25 s per approver per save (inference: linear in approvers). Not measured: many approvers listing at once, HTTP round trip.

## V10. Runs
| Command | Result |
|---|---|
| `bench --site test_site run-tests --app alvoraa_portal --module ...test_advance_access_095` x2 | 23 OK, 23 OK |
| `...test_advance_rules_095` | 34 OK + 9 OK |
| `...test_advance_hr_payroll_095` | 20 OK |
| `...test_advance_qa_095` x2 (both summaries read) | 38 run, **1 red each time**: `test_two_desk_inserts_from_one_person_at_once_save_exactly_one` (2 saved), red on purpose (ALV-614); second summary 2 OK |
| ci_site: 044 / home_076 / notices_076 | 11 OK / 6+18 OK / 30 OK |
| ci_site: neighbours (grep: own_record_permission, manager_scope, User Permission, "Comment") | **47 of 81 modules run**, 46 fully OK, including own_record_permission_alv249 (32), manager_scope (17), request_guard_alv249 (5+3), portal_security_010 (45), inbox_counts_034 (17), search_scope_034, picker_scope_349, team_scope_034, scale_flatness_044 (15, 1 skipped), security_alv411_412, attendance_correction (148+19), employee_field_rights_alv215, bulk_fix_096 (44), bulk_fix_096_qa (21) |
| **One module red: `test_field_app_password_signin_128`, 4 tests (SEC-27 new-phone email, 0 != 1)** | Fails the same on test_site and ci_site. Cause is **inference, not proven**: neither site has a default outgoing Email Account, so no Email Queue row is written; the module does not touch loans. Not proven against a clean base; run it on CI or a site with an outgoing account to settle it. |
| Not run (34 modules, alphabetically after `held_day_085`, and `held_p1_machine_accounts_085` which I stopped mid-run) | not run: time (about 3 min each) |
| `node scripts/run_dom_tests.js` | 46 run, 0 failed (095 file: 105 passed) |
| `python3 scripts/check_app_integrity.py` | 1143 checks OK |
No flakes seen: access and qa gave the same result twice. Environment traps met: the stack's Redis `default` queue refills to 600 jobs (no worker) and then `User` inserts fail; I emptied that one list three times; a script of the engineer's in `/tmp/runall.sh` started a run on test_site when I wrote to it by mistake, and I killed it and restarted my own run so no result is mixed. A killed run left rows, which I cleaned.

## V11. Not covered
A real browser sign-in and a real phone (390 px); Website Manager on Comments by me; many approvers at once; the 34 neighbour modules; a clean-base run of the 128 module; HR with a narrow Employee permission; Payment Entry or Journal Entry paths; the awesome bar with Employee indexed.

## Re-check after fix round 4 (8 Dec 2026)

Code: worktree 095-loans, branch slice/095-loans, HEAD 94ee09e9 plus the uncommitted test edits below. Stack alv095-*, schema from this branch. One run at a time.

**What I changed (tests only)**
- `test_advance_qa_095.py`: `test_two_desk_inserts_...` is now `@unittest.expectedFailure`, with a comment naming ALV-614 and Surbhi's acceptance of 8 Dec. CI runs the whole alvoraa_portal app (`scripts/ci_test_part.py --app alvoraa_portal`, ci.yml line 699), so a red test would have failed the dev build. It now reports as "expected failures=1", not an error. If ALV-614 closes the gap, it reports an unexpected success and the line must come off. No other 095 test is skipped or expectedFailure.
- Three new tests over a real sign-in (`TestD1OptionE`): `test_round4_m2_over_http_*`, `test_round4_m4_over_http_a_company_row_added_*`, `test_round4_m4_over_http_an_edited_company_row_*`.

**Finding about the engineer's m-2 tests.** When the approver also has a company A row for everything, Frappe's own user-permission filter hides company B whatever our code does. So a list-only m-2 check cannot fail. My first HTTP test had this flaw (it passed with the fix switched off). I rewrote it: the approver's only Company row is B "for Attendance only", so they fall back to company A.

**Break-tests (in process, script on stdin, nothing copied)**
- m-2 HTTP test: old `_approver_companies` put back, 1 fail (sees only the company B request); with the fix, pass.
- m-4 HTTP tests: the Company User Permission hook switched off, 2 of 2 fail ("Lists differ"); with the fix, pass.
- Amend refusal and previous-month tests: **ran and passed, not break-tested by me** (the engineer reports break-tests in 03).

**Runs (test_site unless named; ran them myself)**
| Run | Result |
|---|---|
| access x2 | 27 OK, 27 OK |
| rules | 34 OK + 9 OK |
| hr_payroll | 23 OK |
| qa x2 (both summaries read) | 41 run, OK (expected failures=1), then 2 OK; same again |
| ci_site test_no_repeat_queries_044 | 11 OK |
| ci_site test_home_076 | 6 OK + 18 OK |
| `node scripts/run_dom_tests.js` | 47 run, 0 failed |
| `check_app_integrity.py` | 1145 checks OK (doctype-shadow check skipped: no bench on the host) |

**Checks asked for**
1. m-2 over HTTP: no company B request, no company B staff rows, company A still read. Proven (above).
2. m-4 over HTTP, warm cache, no manual sync: an added row and an edited row both show on the next list. Proven.
3. Amend: refused with "A loan or advance deduction cannot be amended. Cancel it, then use Create deduction on the request."; amend of another component still saves. Ran, passes.
4. Previous month: this month passes; last month passes with no slip; last month with a submitted slip is refused ("A salary slip for last month has already been made for this employee, so the deduction cannot start in that month. Choose this month or a later one."); two months back is refused ("Choose last month, this month or a later one. A slip for an earlier month has already been paid without this deduction."). **Draft slip:** the code checks only submitted slips (docstatus 1), so a draft slip for last month does NOT block, and no test covers it. This is right in principle (a draft is rebuilt and picks the new row up), but a draft already built stays without the deduction until HR regenerates it. Worth one line in the HR note. Not a blocker.

**Environment note.** The alv095 Redis `default` queue held 600 jobs (no worker) and made `User` inserts fail; I deleted that one list in my own stack, as the earlier round did.

**Verdict: Pass.** No defect found. P3: a draft slip for last month is untested and the HR note does not mention that it must be regenerated.
