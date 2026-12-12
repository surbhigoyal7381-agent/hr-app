# Slice 175 · Senior architect review (release 1)

**Verdict: SHIP WITH FIXES.** I traced the money path from end to end and found no way to deduct twice, no commit partway through, and no half-saved tick. Two P2 items need a fix or your written acceptance: permission refusals on the new endpoint are not written to the security log (SEC-12 is only partly met), and Full and Final is still wrong, which now includes advances (ALV-654). **Counsel Q1 still blocks the release to DTC.** That is not a code finding. `SHIP` would mean "ready to ask for deploy approval". It never means permission to deploy.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/175-loan-one-click-payout`, branch `slice/175-loan-one-click-payout`, HEAD `3ddfae26a`. I fetched `origin/dev` today: it is still `c4acd35b5`, which equals the merge-base, so no other work came in. All 17 commits since the base are by the slice's own agent identity, and none is a merge. Diff: `git diff origin/dev...HEAD`. The stack `a175-bench` mounts this worktree (I read this with `docker inspect`), on site `test_site`, Frappe 16.35.0.

**What I ran:**

- `desk_advance_095_test.js`: **29 passed, 0 failed.** This matches the notes.
- `portal_advance_payout_175_test.js`: **49 passed, 0 failed.** The test report says 47; the fix round added 2.
- `scripts/run_dom_tests.js`: it **hung with no output** on my machine. The worktree has no `node_modules`, a known trap. So the "56 run" figure is **not re-checked by me**.
- **I did not run any Python test module.** The brief allowed read-only use of a175, and running tests writes to the site. So every Python count (42, 17, 34, 27, 62 ...) is the engineer's or the tester's. **Not verified by me.**
- I did read a175's Custom Field rows and field order (read-only).

Labels used below: **Proven** (I read the code or ran it), **Inferred** (a conclusion from what I read), **Not checked**.

---

## 1 · Blockers (P0 / P1)

None found in the code.

**Release gate (not code):** counsel Q1 ("may an advance come off pay before the money is paid") is still open. The accept path now takes an advance from **this** month's salary, before HR records any payment (`_first_month`, `advance_loans.py` L1244-1248). Until counsel answers, this must not reach DTC. Owner: Surbhi with counsel.

## 2 · Majors (P2: fix, or accept in writing before release)

### M1 · Permission refusals on the new endpoint never reach the security log (SEC-12 partial). P2

- **What happens.** An HR Manager of company B posts `record_advance_payment` for a company-A request name. `_hr_checked` (L1219-1233) raises `frappe.throw(NOT_FOUND, frappe.PermissionError)`, a plain throw that does not go through `access.refuse`. So **no security-log line** is written. The same holds for a Loan Approver, a System Manager without HR Manager, and the borrower who is also HR ("You cannot do this on your own request ..."). The same holds for the tick (`set_advance_documents`). **Proven** by reading the code. The tester's HTTP run shows these six callers getting 403, which agrees.
- **Why it is wrong.** 01c SEC-12 says: "Every refusal that is about permission or integrity goes through `access.refuse` with a rule id". The spec's compliance section counts SEC-12 toward DPDP Rule 6 (access logs). Today the only refusal that logs is the slice 174 opening-row one. The AC-24 test picks exactly that row ("the 174 refusal is the one that logs", `test_advance_payout_175.py` L339). Somebody probing other companies' request names leaves no trace. This is the ALV-391 problem again.
- **The test cannot catch a silent log either.** AC-24 patches `access.security_logger` (L340). So a broken log handler, the actual ALV-391 fault, would still pass. SEC-12 asked for a line that "really reaches" the logger.
- **Smallest fix.** In `_hr_checked`, send the two refusals (not HR for the company; own request) through `access.refuse(..., "SEC-1", "hr_step", DT, name)`. Keep the same words. Then add one test that reads a real log line. This changes the existing 095 HR steps too, but only by adding log lines. Owner: `hrms-fullstack-engineer`; `hrms-security-privacy-engineer` to confirm.

### M2 · Full and Final is still wrong for these loans, and by my reading also wrong for advances (ALV-654). P2, partly accepted already

- **What the tester showed, loan case.** After a ticked, paid loan with one EMI month over, the card says ₹26,500 is owed. Full and Final's figure is **₹0** (`TestFullAndFinal`, `test_advance_payout_175_qa.py` L147-161). The result is recorded; nothing was changed. **Proven** by reading the test; **not re-run** by me. You logged this as ALV-654.
- **New point, advance case, not tested by anyone.** When an advance's Additional Salary is submitted, hrms adds its amount to the advance's `return_amount` (`hrms/.../additional_salary.py` L257-266, read in the a175 container). Full and Final then works out `paid_amount − (claimed + return_amount)` (`full_and_final_statement.py` L356). For an advance with a deduction and no Payment Entry, that is 0 − (0 + 10,000) = **−₹10,000**. A leaver could be shown as being owed the advance back. **Inferred** from the code; **not run**.
- **Why it matters now.** 175 makes these deductions automatic at the employee's accept, so there will be more of them. D-5 rightly leaves `paid_amount` alone, because setting it would make Full and Final ask for the whole amount back.
- **Action.** Add the advance case to ALV-654. Add one sentence to the release note: "For a leaver with a loan or advance, check the Full and Final figure against the employee's card by hand." Owner: the user, for the acceptance; `hrms-test-automation-engineer` for one recorded advance test.

## 3 · Minors (P3: can ship if written down with an owner)

| # | Finding (state, then what happens, then why it is wrong) | Evidence | Smallest fix |
|---|---|---|---|
| m1 | **When the deduction fails at accept, the Comment's words do not fit.** The salary component is missing, so the accept is kept. The Comment then says "... Ask your system administrator to add it, then try again. **Nothing was saved.**" But the accept *was* saved, and the employee cannot "try again". HR reads this on the request timeline. | `_start_deduction` L1287-1291 (the message ends "Nothing was saved." whatever `how` is) and `_deduct_at_accept` L896. **Proven** by reading | Add "Nothing was saved." only when `how != "accept"`. For the accept case, end with "HR can use Create deduction after that." |
| m2 | **The employee's card makes a wrong promise when the deduction failed at accept.** A slip for this month is submitted and the employee accepts an advance. No deduction is made, as D1 intends. The card still says "₹X is then taken in one go from this month's salary (Dec 2026)". HR will probably start it next month instead. | `portal.js` "Approved" branch: the advance `say(...)` line, unchanged by this slice; `_payout` gives `none` here. **Inferred** from reading; not seen in a browser | When the status is "Approved", the request is accepted and it is an advance, say "HR will set up the deduction." with no month |
| m3 | **The Desk bar contradicts the card when a Payment Entry exists.** A request already paid through a submitted Payment Entry, with Paid on empty: the card shows "Paid on {entry date}" (R-4). The Desk bar shows "Payment not recorded yet ... card says Waiting", with **Record payment** as the main button. Clicking it is refused with "... delete it if it is wrong", which is wrong advice for a submitted payment. AC-26 is met on the server but not on Desk. Today this reaches very few people: DTC and Grace have 0 Payment Entries. | `employee_advance_loans.js` `hr_steps` reads only `alvoraa_paid_on`. **Proven** by reading | Send `payout_state` and `paid_on` to the form from the server, or hide Record payment when a live Payment Entry exists. Or accept it for R1, since the case is empty today |
| m4 | **A policy change leaves a dead end.** A loan accepted while the company named no documents gets its deduction at accept. Later the company starts naming documents. Now the tick is refused ("A deduction already exists for this request."). Record payment is refused too ("Tick Documents received first"). Nothing tells HR the way out. Rare: it needs a policy change in the middle of a loan. | `set_documents` L1280-1283, `_start_deduction` L1355, `record_payment` L1393-1395. **Proven** by reading | In `record_payment`, use `cint(doc.get(DOCS)) or doc.get(DEDUCTION)` for the documents check. Or write down that this cannot be done |
| m5 | **Changes from the prototype still need your yes:** (a) the Desk header pill is our own green "Paid on {date}" (D-5); 01b drew "[Submitted]"; (b) the dialog says "their card" where 01b and prototype-v2 say "his card"; (c) "Give {name} the documents back" where the prototype says "Give Ravi his documents back"; this change is not listed in the notes; (d) Desk bars are blue where the prototype has green or amber; (e) the tester's two unnumbered differences: an amber chip where the prototype is grey, and the table header "What happens" where the prototype says "Status"; (f) the Home row says "January 2027" where AC-49 says "Jan 2027". | JS diff; prototype-v2 L72, L107; 01b L53, L61, L69. **Proven** by reading | One decision list for the user. My recommendation: keep (a), because the stock pill would say "Unpaid", and keep (b) and (c), because the user's default is neutral wording |
| m6 | **Fix-round changes not seen in a real browser:** D-2, D-3, D-5 and D-7 on Desk, the short months on the phone, the Home strip, and the slip-warning dialog. One open question: Frappe repaints the header pill when the doc reloads; whether our pill survives that is **not checked**. | notes L209, test report L25 | One browser pass on a175, serving the worktree's assets (the tester's trap: a175's built assets date from 21 Nov) |
| m7 | **The 2.5 s card budget was not measured.** `page()` now runs two more queries (Payment Entry Reference, then Payment Entry). The impact analysis said "R1 adds **no** Payment Entry query" (00 §6). The code differs from what the analysis claimed. | `_payments_of` L1313-1332. **Proven** by reading | Measure once, or note it. The rows are 0 today, so the risk is low |

## 4 · Nits (P4)

- If the borrower has no Salary Structure, the accept-path Error Log carries the **employee ID**: hrms's message is "There is no Salary Structure assigned to HR-EMP-…". Only the name is removed (L895). OPS-12 says no person in logs. Only System Managers can read the Error Log.
- D-1 puts the raw `paid_on` value (20 characters) into an HTML message. Only the caller sees it, so the only risk is a person attacking their own screen. Wrapping it in `frappe.utils.escape_html` costs nothing.
- The older 095 tests now patch out `_deduct_at_accept` (`accept(..., deduct=False)`). That is fine for tests about Create deduction. But those suites no longer run the real accept.
- `next_month_on` / `this_month_on` duplicate `next_month` / `this_month` in the payload. `PAID_BY_CHOICES` repeats the Select options string.
- With one choice, the Company help text "Choose one." reads oddly. Release 2 will make it true.

---

## 5 · The focus points, one by one

| Focus | Result | Label |
|---|---|---|
| **One deduction only, ever** | `_fresh` (L1251-1258) re-reads docstatus, declined, not-accepted, accepted, documents and deduction **with `FOR UPDATE`**. It runs at the top of `_start_deduction` (L1344) and of `set_documents` (L1269). Then come the deduction-exists check (L1355) and the stock-row check (ALV-626, L1357-1364). All three entry points lock first: `_hr_checked` and `_locked` take the row lock. A second accept that waited is stopped by the timestamp check in `doc.save()`: Frappe's `check_if_latest` uses a locking read. `_open_for_answer` itself does a plain read (L841), but nothing depends on it once `_fresh` and the save check exist. | Proven (reading); AC-8 break-test by the engineer, not re-run by me |
| **Savepoint on the accept path** | The savepoint is taken **after** the accept is written and the notice is queued (L873-875, L884-885). Failure: `rollback(save_point=)`, then `clear_messages`, Error Log, `reload`, Comment (L888-896). In Frappe 16 `rollback(save_point=…)` runs `ROLLBACK TO SAVEPOINT` and clears only the value cache; it keeps the after-commit queue, so HR's N_ACCEPTED notice is still sent (read in the container, `database.py` L1196-1200). | Proven |
| **Narrow catch** | Only `frappe.ValidationError` and `frappe.PermissionError` are caught. In Frappe that also covers `DoesNotExistError`, `TimestampMismatchError`, `LinkValidationError` and `MandatoryError`, all subclasses (exceptions.py, read in the container). Those end in the same defined state: accept kept, logged, HR row. A `RuntimeError` or a database fault rolls the whole request back, so the employee sees an error and nothing is saved. That end state is also defined. | Proven; AC-12b break-tested by the engineer |
| **No commit in the chain** | None in `_start_deduction`, `set_documents`, `record_payment`, `_deduct_at_accept`. `frappe.log_error` inserts the Error Log row without committing. The notice uses `enqueue_after_commit`. | Proven (reading); AC-6 test is sound (it fails if anything commits between the insert and `_write`) |
| **ALV-644 first month** | `_first_month`: Loan = 1st of next month, otherwise 1st of this month. It uses the site's date. A new joiner starts on the joining date (L1398-1399). Used by the tick, the accept, and the Home row's slip lookup. The Create deduction dialog default matches. The Accept sheet and the card say the same. | Proven |
| **Slice 174 opening rows untouched** | `_hr_checked` refuses them, logged (L1227-1229). `_locked` refuses them (L831). `hr_home_rows` filters `OPENING: 0`. `_payout` returns `none` for them. `record_payment` goes through `_hr_checked`. `_start_deduction` has no check of its own, but all three of its callers lock through those two. Field order on a175, read today: `alvoraa_deduction`, `alvoraa_paid_on`, `alvoraa_paid_by`, `alvoraa_opening_section`. That is correct even though 174's section was created first (22:42, 175's fields at 22:48, both idx 44), so OPS-18 holds on a 174-first site. | Proven |
| **Slip and report agree** | The Additional Salary row is built the same way as before. Only the elevation flag and the return value changed (diff L1406-1426). `loan_amounts` and `check_slip_matches_report` are untouched. The accept path makes the same kind of row, so both read it. | Inferred unchanged; not run |
| **D-5 pill and Full and Final** | Right call: setting `paid_amount` would make Full and Final ask for the full amount (the test report shows ₹30,000). But the list view still says "Unpaid". Full and Final shows ₹0 for loans and, by my reading, −amount for advances. See M2. | Proven (the code), inferred (the advance figure) |
| **Prototype parity, his/their** | See m5. | Proven |
| **Permissions, `ignore_permissions`** | One new elevation: the Additional Salary insert and submit on the accept path only (L1427-1430). Before it come `_locked` (own record, in scope, not an opening row), `_open_for_answer`, `_fresh` and ALV-626. Every value comes from the stored request and the Company; `accept_request(name)` takes only the name. `_write` is unchanged. No Payment Entry right was added. | Proven |
| **Company payout guard = System Manager only** | `guard_company_settings` (L1200-1205) runs on Company `validate` (hooks.py L536-544), so it covers Desk, REST and Data Import. Only Administrator or the System Manager role passes. A new company carrying the default is not counted as a change. Today the Select has one option, so even a System Manager can only keep the default; the tester saw 417 from the option check. Server code calling `db.set_value` would skip the guard; none does. | Proven; AC-32 break-tested by the engineer |
| **Error messages** | Mostly good: they name the person (first name), the dates and the slip, and say what to do. Gaps: m1 (wrong words on the accept path); the inherited terse "This request is declined." and "A deduction already exists for this request." (no next step; see m4). Logs: Version rows record who and when; refusals record who, when and the rule only when they go through `access.refuse` (see M1). | Proven |
| **24 changed `set_documents` calls** | No code outside tests calls `set_documents`, `create_deduction` or `record_payment` except `hr_api` and the Desk JS (grep of the repo, `demo/` included). In tests, the Create-deduction suites now set "documents in" with `db.set_value` (`docs_received`). Tick tests now assert the deduction comes back. The 095 history test now expects one Version row instead of two. I found no assertion weakened to hide a change. | Proven |

## 6 · AC table (release 1)

| AC | Status | Evidence |
|---|---|---|
| 1, 2 | met | `set_documents` → `_start_deduction`; bar and primary button in `hr_steps`. Toast words match §7 |
| 3, 4 | met | `needs_confirm` before any write; the `confirmed=1` Comment (L1432-1434) |
| 5 | met | titled refusal, real component names (Q-1) |
| 6, 7, 8 | met | see §5 |
| 9 | met | `check_borrower_active(..., "documents")` L1278 |
| 10, 11, 17 | met | `_deduct_at_accept`; the return value is unchanged |
| 12 | met, with a Nit | the Error Log can carry the employee ID in another failure case |
| 13 | met on paper (D-2) | browser not checked (m6) |
| 14, 15, 16 | met | the signature takes the name only; no create rights; existing refusals |
| 18 | met; parity question | "their card" (m5b) |
| 19, 20, 21 | met | `record_payment` L1456-1507, D-1 refusal |
| 22 | met | `_write` saves through the document (Version row); test turns `in_test` off |
| 23 | met | `SERVER_FIELDS`; the Administrator leg is the real proof (test report) |
| 24 | **partial** | POST only: met. Security log: only the opening-row refusal logs, and the test patches the logger (M1) |
| 25, 56 | met | refused for every caller listed; not logged (M1) |
| 26 | **partial** | server and card met; Desk bar not (m3) |
| 27 | met (data) | `_payments_of` leaves out cancelled entries |
| 32, 33, 57 | met | |
| 42-46, 48 | met | DOM 49/49, re-run by me |
| 47 | met | Accept-sheet sentence (DOM) |
| 49, 50, 52, 54 | met | `hr_home_rows`; `_card` keeps a failure local |
| 51 | not built | written down as a simplification (shared strip text) |
| 53 | met | no `_notice` or `enqueue` added (diff read) |
| 55 | met | including real 174 rows (tester's `TestRealOpeningRows`) |
| 58 | recorded, loan only | the advance case is missing (M2) |
| 59, 60 | runbook and test | not run on DTC or Grace (release step, OPS-23) |
| 62, 63, 64, 65 | met | 63 by my own diff grep: Paid on/by appear only in `advance_loans.py`, `hr_api.py` and the Desk JS |
| 28-31, 34-41 | release 2, not built | as decided |

## 7 · NFR table and the seven dimensions

| Budget / dimension | Impact analysis said | What I found in the code | Result |
|---|---|---|---|
| Card 2.5 s | neutral; no Payment Entry query | 2 extra queries per page load, not per row | not measured (m7) |
| Performance | neutral | Tick: 3-5 extra writes. Home: for HR only, 3-4 queries plus one slip check per row; non-HR returns early (`_hr_companies`) | neutral, inferred |
| Security | improves | server-owned fields, one narrow elevation, guard holds. **But** permission refusals are not logged (M1) | improves, with M1 |
| Reliability | improves | one transaction; defined end state on the accept path; the double-tick case is covered | improves, proven |
| Scalability | neutral | Home rows bounded by open work; no job | neutral |
| Maintainability | neutral (+150 lines) | +325 lines in `advance_loans.py`; three copies of the deduction body became one helper, with a 3-value `how` switch | neutral |
| Data integrity | improves | a tick without its deduction can no longer happen. New gap: Full and Final for advances (M2) | improves, with M2 |
| Compliance / privacy | neutral | PRIV-1 and PRIV-4 hold. PRIV-2 (purpose) is not asserted in a test (tester's gap); by reading, the purpose is in no Comment, Error Log or Home row | neutral |

## 8 · Compliance table

| Obligation | Mechanism | Test | Result |
|---|---|---|---|
| SEC-1 HR of the company only | `_hr_checked` | AC-25 plus HTTP | discharged |
| SEC-2 opening rows | `_hr_checked` / `_locked` / filters | AC-55, real 174 rows | discharged |
| SEC-3 server-owned fields | `SERVER_FIELDS` | AC-23 (Administrator leg) | discharged |
| SEC-4 accept takes no input | signature; values from the stored request | AC-14, HTTP extra arguments | discharged |
| SEC-7 all or nothing, one deduction | no commit; `_fresh`; savepoint | AC-6, 7, 8, 12b | discharged |
| SEC-8 payout setting, System Manager only | `guard_company_settings` | AC-32 | discharged (the positive System Manager case cannot be tested with one option) |
| SEC-9 the setting does not put a company in scope | not in `POLICY_FIELDS` | AC-33 | discharged |
| SEC-10 history of who recorded | Version row through `_write` | AC-22 | discharged |
| SEC-11 a setting change in the middle | read at record time | `test_the_company_setting_decides_who_records` | discharged for R1 |
| SEC-12 refusals logged | only the opening-row refusal logs | AC-24 (logger patched) | **partial** (M1) |
| PRIV-1 no entry, account or mode account on the card | `_payout` | AC-48 | discharged |
| PRIV-2 purpose stays on the request | nothing new copies it | none | **partial**: true by reading, no test |
| PRIV-3 Home rows to HR of the company only | `_hr_companies`, own request removed | AC-49c, 52 | discharged |
| PRIV-4 no new visibility | no list, report or export field | diff grep only | discharged by review, no automated test |
| Q1 deduction before payment | none (a counsel question) | none | **open, blocks DTC** |

## 9 · What to delete

Nothing that the slice needs to lose.

- The single-option payout setting adds cost: one field, one guard branch, one check in `record_payment`. But you asked for it in R1 (Q-7), so it stays.
- `_payments_of` matters only if accounts make a Payment Entry by hand; that is 0 rows today. The spec kept it on purpose because it is cheap.
- Optional: drop `next_month` / `this_month` once nothing reads them (P4).

## 10 · What was done well

- **The deduction body is one helper**, shared by the tick, the accept and Create deduction. Before, there would have been three copies.
- **`_fresh`, a locking re-read,** fixes the REPEATABLE READ trap. Under MariaDB's default isolation, a plain read inside a transaction can return an old copy of the row. The engineer named the trap in a docstring and proved it with a two-connection test that was broken once on purpose.
- **The accept path catches only refusals,** not every error, and leaves a Comment, an Error Log row and a Home row behind. Every failure ends in a defined state.
- **D-5 kept `paid_amount` untouched** rather than "fixing" the pill by changing what Full and Final reads.
- **The tester's real 174 rows and the HTTP door script** found real defects (D-1 to D-7). The fix round answered each one with a test that was failed once first.

## 11 · Confidence and what I could not check

- **Not run by me:** any Python module, `run_dom_tests.js` (it hung: no `node_modules` in the worktree), a browser pass, Full and Final for an advance, the 2.5 s budget, the AC-59 counts on DTC or Grace.
- **Inferred, not proven:** the −₹10,000 Full and Final figure for advances; slip and report still agree (unchanged code); the payroll-time behaviour when an advance is accepted while this month's slips are still drafts. My reading is that hrms recalculates on submit and DTC's slip check guards it. Not checked.
- **I need:** permission to run the two 175 modules on a175 (or a fresh run by the tester), and one browser pass with the worktree's assets.

## Subtract pass

I removed three candidate findings after checking them:

- **Field order on a 174-first site.** I read a175 and it is correct.
- **A whole payroll batch failing because of the slip check.** hrms catches `ValidationError` slip by slip (`payroll_entry.py` L1686-1690).
- **A double accept getting past `_open_for_answer`.** The save's own timestamp check and `_fresh` stop it.

I kept the rest.

---

## Re-review after fix round 2 (12 Dec 2026)

**Verdict: SHIP WITH FIXES.** All the code fixes from both reviews are in, and I found no new defect in them. What is left is not code: M2 (Full and Final, ALV-654) still needs your written acceptance, the prototype changes in m5 still need your yes, and nobody has done a browser pass yet (m6). **Counsel Q1 still blocks the release to DTC.** SHIP WITH FIXES does not give permission to deploy.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/175-loan-one-click-payout`, branch `slice/175-loan-one-click-payout`, HEAD `ec1bd0b2e`. Diff `git diff 3ddfae26a..HEAD`. I fetched `origin/dev`: it is still `c4acd35b5`, the same as the merge-base, so no one else's work came in. The five commits since `3ddfae26a` are all by the slice's own agent identity, and none is a merge. I used `a175-bench` read-only. It mounts this worktree (`docker inspect`).

**What I ran:**
- The gate's own counting method (AST, docstrings blanked), run on `advance_loans.py` on the host. Result **4**. This matches the ceiling. **Proven.**
- `node alvoraa_portal/tests/desk_advance_095_test.js` gave **32 passed, 0 failed**, including the three m3 checks. **Proven.**
- `portal_advance_payout_175_test.js`, using the main checkout's `jsdom` through `NODE_PATH`, gave **51 passed, 0 failed**, including both m2 checks. It also printed one `SyntaxError` about a Jinja `{{ support_email }}` tag in the page source. That message is harness noise and does not come from this slice. **Proven.**
- I read the a175 `logs/security.log` (88 KB). It has 60 `"rule": "SEC-12"` lines from the engineer's runs. Each line holds the user, endpoint, doctype, request name and rule, and no amount. **Proven.**
- **I did not run any Python module.** The brief says read-only use of a175, and a test run writes to `test_site`. So the counts 48, 17, 34, 27 and 62 come from the engineer. **Not verified.** I did not run `run_dom_tests.js` as a whole either, because the worktree has no `node_modules`.

### Engineer's claims, one by one

| # | Claim | What I found | Label |
|---|---|---|---|
| 1 | `_hr_checked` refusals go through `access.refuse`, and the test reads the real log | `advance_loans.py` L1227 and L1232-1233 now call `access.refuse(..., "SEC-12", "Employee Advance HR step", DT, doc.name)`. `refuse` (`hrms/.../access.py` L96-98) logs first and then raises `PermissionError`. The words and the exception type have not changed, so the response is the same as before, plus one log line. This covers all three callers: tick L1270, Create deduction L1449, record L1460. The test finds the handler's `baseFilename`, notes the end of the file, runs 4 callers × 2 steps, and expects 8 SEC-12 lines with the right users and request and no amount. It can fail: with a plain throw there are no lines, and with a silent logger there is no line, or `next()` raises an error. This closes the ALV-391 gap that review F3 named | Proven (code and the real log); the test pass itself is not re-run |
| 2 | `advance_loans.py` is in `CEILINGS` at 4 | `test_portal_security_010.py` L758. I recounted it with the gate's method: 4 | Proven |
| 3 | PRIV-2 planted-purpose test | It plants `SAMPLE-PURPOSE-XYZ` and has a control assert that the purpose really is stored. It covers the tick, the payment, a clean accept, an accept refused by a slip, Comments, Error Log, Home rows and HR's replies. Two small gaps, listed as n1 and n2 below | Proven by reading; the pass is not re-run |
| 4 | Failed-accept Comment is honest | L1365-1372: with `how == "accept"` the text says "The employee's accept is saved. No deduction was made. … uses Create deduction". The tick and Create deduction still say "Nothing was saved." Both tests assert this, including a `assertNotIn("Nothing was saved")` | Proven |
| 5 | Card promises no month | `portal.js` L15466-15469: the advance branch checks `onDay` (`accepted_on` is set). The "Needs your answer" branch returns earlier, so an accepted request reaches this branch. The test is green and I ran it | Proven |
| 6 | Desk bar "Paid through a Payment Entry" | `employee_advance_loans.js` L219-221: when `paid_amount > 0` the bar shows this text, and no Record payment button appears. The test is green and I ran it. See n3 for one wording edge | Proven |
| 7 | `record_payment` skips the documents tick when a deduction exists | L1470: the documents check is skipped only if `alvoraa_deduction` is set. **This opens no new route to pay without documents.** I traced every writer of `alvoraa_deduction`. Only `_start_deduction` L1426 sets it. Its three callers are: (a) the tick, which sets Documents received in the same save; (b) Create deduction, which refuses a loan with documents named and not ticked (L1357); (c) accept, which returns early for a loan whose company names documents (L884-885). The field is server-owned (`SERVER_FIELDS`, the SEC-3 guard), and `set_documents` has no un-tick path. So a docs-named loan has a deduction with no tick only when the company named no documents at the time the deduction was made. That is exactly the m4 case. `_hr_checked`, acceptance, payout mode and the live-entry check all still run first. The date floor falls back to the accept date (L1492) | Proven by reading |
| 8 | `_payments_of` is one join | L1314-1329: one `frappe.qb` join that keeps `docstatus < 2`. The output has the same shape and the same newest-first sort. Both callers (L1112, L1475) are unchanged. Like the old `get_all`, it ignores permissions, and it sends no entry names to the card (PRIV-1). The query-count test can fail: the old code would count 2 | Proven by reading |

### Security items (the security engineer is not re-running)

| Item | Status | Evidence | Label |
|---|---|---|---|
| SEC-12 / P2-M1, refusals logged | **Discharged** | Claim 1. Real lines are in the a175 log. Production, DTC and Grace logs: **not checked** (server access). This stays as a release check: "security.log grows on DTC and Grace" | Proven on a175 |
| F1, ceiling gate | **Discharged** | Claim 2 | Proven |
| F2, PRIV-2 test | **Discharged, with two small gaps** (n1, n2) | Claim 3 | Proven by reading |
| F3, the test patched the logger | **Discharged** | The patched-logger test is gone. Both new tests read the file | Proven |
| F4, F5 (P4) | Unchanged, still P4 notes | — | Proven |
| W1–W3 | Unchanged, pre-existing | — | Not re-checked |

### Earlier findings, closed or open

| Finding | Now |
|---|---|
| M1 | **Closed** (see SEC-12 above) |
| M2 Full and Final (ALV-654) | **Open, P2.** No code change was expected. It still needs your written acceptance, plus the advance case added to ALV-654 and one line in the release note. I did not check whether ALV-654 was updated |
| m1, m2, m3, m4, m7 | **Closed** (claims 4, 5, 6, 7, 8). m7: the impact analysis said there would be no Payment Entry query. The code now has one query per page load, and only when the page has a request with a deduction. Not measured. The rows are 0 on DTC and Grace today |
| m5 prototype differences | **Open, your decision** |
| m6 browser pass | **Open.** The engineer says no browser check was done, and neither did I |
| Q1 counsel | **Open, blocks DTC** |

### New small findings from this round (none blocks the release)

- **n1 · P4.** The PRIV-2 test reads Additional Salary by `ref_docname`. A loan's row never sets `ref_docname` (L1412-1417 sets it only on advances), so the loan's deduction row is not checked. Reading the code, it copies only structured values. Fix: also filter on `employee` and the loan component. Owner: test engineer. **Proven** by reading.
- **n2 · P4.** The PRIV-2 test does not check that the Home list is non-empty. If the fixture HR could not see those requests, the Home part would pass with an empty list. My reading is that the list holds the slip-blocked advance. Fix: add `assertTrue(home)`. **Inferred.**
- **n3 · P4.** Paid Amount is set from the Advance Payment Ledger. ERPNext writes that ledger for Journal Entries too (the `create_advance_payment_ledger_records` patch builds rows for both kinds). So an advance paid by a Journal Entry would show "Paid through a Payment Entry … card says Paid" on Desk. But `_payout` reads only Payment Entries, so the card would say Waiting. DTC and Grace have no such entries today. Fix if it ever matters: say "Paid in Accounts". **Inferred**, not run.
- **n4 · P4.** The two log-file tests can break when the log rotates. The handler rotates at 100 KB, and the a175 log is already 88 KB. If a rotation happens during a test, the read finds nothing and the test **fails falsely**. It cannot pass falsely. Worth knowing when it fails in CI one day. **Inferred.**
- The unknown-request refusal (L1222) is still not logged. That is reasonable: there is no document to name, and the words are the same as for the logged refusal, so it tells a prober nothing. Not a finding.

### Over-engineering and scope

No new file, field, DocType, setting or dependency. Each change is the smallest of the options offered (m3 took the "smaller option" with no new query). Nothing to delete. **Proven** from the diff stat: 7 code and test files.

### Subtract pass

I removed one candidate finding. "then try again" still appears in the component message on the accept path. The rest of the sentence now says what HR does, so it is not misleading. I kept n1 to n4 because each one points at a line.

---

## Option A review (12 Dec 2026)

**Verdict: BLOCK. The fix is one line (B1). After that it is SHIP WITH FIXES (M1 and M2).** The feature is correct and scoped as you decided. But the new error guard writes borrowers' names and amounts into the Error Log, which a System Manager can read even though this slice refuses them the loan requests. The other gaps: a query inside a loop that breaks the agreed query budget, and no real-browser check yet.

**Where I looked.** Worktree `.claude/worktrees/175-loan-one-click-payout`, branch `slice/175-loan-one-click-payout`, HEAD `1c8a458a4`. **The brief's range `7656b64fb..HEAD` leaves out the code.** All production code is in `026bcddf7`, and that commit comes *before* `7656b64fb`. So I read `git diff 668da4e92..HEAD`: 7 code and test files, plus notes. All seven commits since `668da4e92` are by the same agent account. No merges came in. On the a175 stack I only read Frappe source and the test site's `security.log`. **I ran no tests**, as the brief asked. So every pass count below is the engineer's, and **not checked** by me.

Labels: **proven** = I read the line or saw the output this session. **inferred** = follows from what I read. **not checked** = I did not look.

### Blocker

**B1 · P1 · Personal data in the Error Log.** `inbox_api.py:1144`: `frappe.log_error(title="Loan reminders could not be read for Home")` passes no `message`.
- *How it works:* Frappe then builds the traceback with `get_traceback(with_context=True)` (`frappe/utils/error.py:68`). That writes out **the local variables of every frame** (`frappe/utils/__init__.py:324`, via `traceback_with_variables`).
- *What happens:* if `hr_home_rows` fails after its queries have run, the Error Log row holds `user` (the HR person's email), `own` (employee ids), and the `no_deduction` / `repaid_loans` rows (borrower name, employee id, amount). I proved the mechanism on the a175 Python with made-up values: the output printed `no_deduction = [{'employee_name': 'Ramesh Kumar', 'advance_amount': 30000}]`.
- *Why it is wrong:* the Error Log is for System Managers. This slice refuses a System Manager without HR Manager the loan requests (`sm_user` is refused in AC-25, and `hr_home_rows` returns `[]` for them). A bell call runs on every page load, so one fault writes one such row per HR page load.
- The code's own pattern already avoids this: `home_api.py:105` passes `message=frappe.get_traceback()` (no variables) "because an error report is one of the places personal data leaks" (042 AC-43).
- *Why the tests could not catch it:* `test_a_failure_costs_this_part_only` patches `hr_home_rows` to raise before any variable exists.
- **Fix (1 line):** `frappe.log_error(title=..., message=frappe.get_traceback())`. **Test:** make the fault happen inside the real function after the rows are read (for example, patch `al.rupees` to raise). Then assert the fixture borrower's name is not in the new Error Log row's `error`. Owner: `hrms-fullstack-engineer`. **Proven** (code read, plus the library output).

### Majors (P2: fix, or accept in writing)

**M1 · P2 · One query per reminder, on every page load, for every HR Manager.** `advance_loans.py:1540-1541` runs one `frappe.db.exists("Salary Slip", ...)` for each accepted, no-deduction row.
- *Cost:* the part is built on `get_nav_counts` (the bell, every page) **and** on `get_inbox` (Home, Notifications, Approvals). The engineer measured 27 → 34 → 36 queries per call for 0 → 1 → 3 reminders. That is about 33 + N per call. I did not re-run this; it is **inferred** from the code shape, which matches.
  - 50 reminders: about 83 queries per call.
  - 500 reminders: about 533 per call, about 1,070 per Home load (both calls).
  - Each `exists` is cheap, so 500 is roughly half a second added to every page for that HR person. Not measured.
- *Rule broken:* `nfr-budget.md` line 64 says "no query inside a loop", and the gate is "the same count for twenty as for a thousand".
- *The test cannot catch it:* `test_query_budget_...` asserts `after3 - after1 <= 2`, which **allows** one query per row. A thousand rows would still pass.
- *How likely is a big N:* these rows are exceptions that stay until HR acts. A handful is likely, but nothing caps it. How many there are on DTC today is **not checked**.
- **Smallest fix (about 6 lines):** before the loop, run one `frappe.get_all("Salary Slip", filters={"employee": ["in", emps], "docstatus": 1, "start_date": ["<=", <last day of next month>], "end_date": [">=", <first day of this month>]}, fields=["employee", "start_date", "end_date"])`. Then test the overlap in Python. There are only two possible months (this month for an advance, next month for a loan). Change the test to `assertEqual(after3, after1)`. No cache and no cap are needed. **Proven** (code read). The 50 and 500 figures are **inferred**.

**M2 · P2 · No real-browser check.** The tap → Desk path is tested only in jsdom with a stub server. It was never clicked on a real page. Also **not checked**: does every tenant's HR Manager have Desk access? If not, the tap lands on a "not permitted" page. This is the same open item as m6 above. Before dev: one click-through as an HR Manager (one row of each kind), and once as an HR Manager who also holds System Manager.

### Minors and nits

- **m1 · P3 · "Opens the oldest" is not always the oldest, and "waiting N days" can understate.**
  - The System Manager count row opens `p.rows[0]` (`portal.js:8952`). `hr_home_rows` lists all no-deduction rows first, then repaid rows, so an older repaid row is never the one opened.
  - `waiting_since` is the request's `modified`, which moves on any save (for example, ticking Documents received).
  - Fix if it matters: sort `out` by `waiting_since` at the end of `hr_home_rows`. **Inferred** from reading.
- **m2 · P4 · The two totals now differ.** `get_inbox.total` adds every part (`inbox_api.py:1376`), so it now includes the reminders. `get_nav_counts.total` does not (`:1306`). The live portal reads neither: the bell and the Home chip both use `ntWorkOwed` (`portal.js:9061`, `:9318`). So nothing a user sees disagrees. Only the preview frame (`next-frame.js:423`) reads `counts.total`. **Proven.**
- **m3 · P4 · Missing hi.csv entries.** None of the five new strings is in `translations/hi.csv` (0 hits each): the two new labels, `{n} loan or advance needs HR`, and the two server sentences. Acceptable simplification while nobody uses Hindi. **Proven.**
- **m4 · P4 · Lowercase "hr".** Above 50 rows, Notifications says "Showing the first 50 of 60 loans and advances for **hr**", because `nfCappedWork` lowercases the kind (`portal.js:9553`). **Proven** by reading.

### The checks you asked for

| Check | Finding | Label |
|---|---|---|
| HR Manager only | `advance_access._hr_companies` returns `[]` without the HR Manager role, even for a System Manager | Proven |
| Own companies only | `access.permitted_companies`: Company user permissions, otherwise the person's own company. An HR Manager who **also** holds System Manager gets every company on the site. That matches what they can already open on Desk (`readable_by` uses the same function), so nothing new is shown | Proven; "matches Desk" is inferred |
| Branch-limited HR | `hr_home_rows` has no branch limit, and neither does `advance_access` ("branch": 0 hits). So the reminder shows nothing the Desk would not | Proven |
| Never their own request | `people = {...} - own`, and only `active` people get rows | Proven (code). Test `_qa.py:316` not re-run |
| Never slice-174 opening rows | `OPENING: 0` is in `base` for both queries | Proven |
| Non-HR user and Employee pay zero extra queries | Stops at the cached role check. `test_a_user_who_is_not_hr_pays_for_no_loan_query` asserts 0 | Proven by reading; not re-run |
| Guard | try/except around the one call; the part returns empty; the other parts still answer. Error Log rows do persist, because `gpFetch` sends a POST when it passes `{}` and Frappe commits POSTs (`app.py:465`). **But see B1** | Proven |
| count_matches_list | Count is `len(f)` and rows are `f[:50]`, from the same tuple. The bell and the Home chip use one function (`ntWorkOwed`). Above 50, the sheet says "at most 50 of each kind" | Proven |
| portal.js regressions | The `oldest` line only adds `open_request`; the other kinds are unchanged. The Approvals page ignores the new key (it reads through `AP_PART`), but still pays for `hr_home_rows` on each call. A route that fails the check closes the sheet and does nothing (P4) | Proven / cost inferred |
| Tap opens the right form | Route is `"/app/employee-advance/" + r.name`. The regex allows letters, digits, `._-`, which covers `HR-EAD-2026-00270` and amended `-1` names. Each tenant's naming series is **not checked** | Proven / not checked |
| HR admin with System Manager | `hmIsCxo()` gives one count row, which adds 1 to the bell and opens `rows[0]` (see m1). The DOM test covers it with a stub server | Proven (DOM, stub) |
| Your four decisions | 1 counted in the bell: met. 2 tap opens Desk: met in jsdom, not in a browser (M2). 3 both reminders: met. 4 `home_api._needs` kept: met (no `home_api.py` change in the diff) | Proven |

### The flaky ac24 test: cause found

**Proven: the log rotated in the middle of the test.** On a175 `sites/test_site/logs`:
- `security.log.1` was closed at **05:08:43.611 UTC** (10:38 IST), at 99,979 bytes.
- Its last two lines are `a095.hrb` refusals on `HR-EAD-2026-00270`, rule SEC-12.
- The new `security.log` starts at 05:08:43.616 with the next six (la, sm, hu) on the same request.

That is ac24's eight refusals, split across the rotation. The test seeks to its saved offset (about 99 KB) in the new file of a few KB. It reads nothing, and the first assert fails. **Inferred:** this is the failure in the engineer's full run, because the times match and the commit is at 10:43. It can only fail falsely; it can never pass falsely.

**Robust fix (test only, 1 line per test):** call `handler.doRollover()` just before recording `start`. This still uses the real handler and the real file (review F3 still holds), and 8 lines are about 2 KB, far under 100 KB. The same pattern appears 14 times in 6 test files (`grep baseFilename`): `test_advance_payout_175` ac24 and ac25, `test_security_log_alv391`, `test_attendance_export`, `test_bulk_fix_096_edges`, `test_people_trends_http_090`, `test_shift_decide_099`. A shared helper in one test utility would cover them all. The other option, reading `.1` when the file's inode changed, is more code for the same result.

### Seven dimensions: impact analysis (08 §6) vs the code

| Dimension | 08 said | Code | Finding |
|---|---|---|---|
| Performance | "bounded by open work, a handful of rows" | Grows by one query per row on every page (M1) | **Worse than claimed.** "A handful" is a scope word with no count |
| Security | rules all in `hr_home_rows`; the route is whitelisted in the browser | As said | Neutral |
| Privacy | "fail closed … Error Log line with the document-free title" | The title is document-free, but the traceback carries the data (B1) | **Worse than claimed** |
| Reliability | failure costs this part only | As said | Better (a new guard) |
| Scalability | not measured | M1 | Worse |
| Maintainability | small, 3 JS functions | As said | Neutral |
| Data integrity | no cache, live | As said | Neutral |

### Over-engineering and scope

Rung 4, new code. That is justified: a Desk filter cannot reach `Additional Salary.to_date`, and a bell notice is a one-time push. The part reuses `hr_home_rows`, the existing `Part` shape and the existing row HTML. There is no new endpoint, field, DocType, setting, cache or dependency. Nothing to delete. **Proven** from the diff.

### What was done well

- **One source for the rules.** The part only maps `hr_home_rows`, so the preview page, Home and the bell cannot disagree.
- **The browser follows only an exact `/app/employee-advance/<name>` address.** It is break-tested against five hostile routes.
- **A strict key list** (`ROW_KEYS`), with a test that pins it.

### Subtract pass

I removed three candidate findings:
- the Error Log volume on a persistent fault (it is folded into B1);
- a DB error that kills the connection and affects the other parts (I could not state a real case);
- the IN list of employee ids (bounded by the same open rows, so covered by M1).

## Option A re-review (12 Dec 2026)

**Verdict: SHIP WITH FIXES. B1 is fixed. The only thing still open is M2 (the real-browser check), which is being done separately.** M1, P3 and P4 are fixed. The ac24 fix is reasonable. The two test-only changes are correct and narrow. I found three new P4 notes and nothing bigger.

**Where I looked.** Worktree `.claude/worktrees/175-loan-one-click-payout`, branch `slice/175-loan-one-click-payout`, HEAD `d0114db78`. I read `git diff 1c8a458a4..d06105711` (9 files) and the code around each change. All four commits since `1c8a458a4` are by the same agent account. No merges came in. `origin/dev` is 30 commits ahead of this branch; I did not read those 30. Frappe source was read on the **a175-bench** container (frappe `012667b9c`). That container mounts this worktree's `alvoraa_portal`.

**What I ran.** `test_loan_reminders_inbox_175` on a175, site `test_site`, twice: **7 passed, 3 failed** both times. **The 3 failures are not caused by this code.** Another session started `bench serve` on the same `test_site` at 12:23 IST. At 12:22 IST it created five accepted requests in company A095 (`HR-EAD-2026-00275`–`00279`, owners `a095.v*@example.com`). That looks like the M2 setup. The three tests that expect exactly one or two rows also saw two of those requests (`00276`, `00277`). So the engineer's "Ran 10, OK" is **not checked** by me on a clean site. The B1 test and the budget test passed in my run. I stopped after two runs so I would not get in the way of that session again. Their five rows are still there; my runs deleted only their own rows.

### Item by item

| Item | Finding | Label |
|---|---|---|
| **B1 Error Log** | **Fixed.** `inbox_api.py:1146` now passes `message=frappe.get_traceback()`. In Frappe, `get_traceback(with_context=False)` is the default (`frappe/utils/__init__.py:315`), and it uses plain `traceback.format_exception` (`:328`). That writes code lines and the error message, **not local variables**. Only an empty `message` falls back to `with_context=True` (`frappe/utils/error.py:68`), and inside an `except` block the traceback is never empty. | Proven (source read) |
| B1 test | It raises inside the real `hr_home_rows` after the rows are read (it patches `al.rupees`, which is called inside the loop, `advance_loans.py:1561`). It checks that the borrower's first name, employee id, HR email and `5000` are not in `error`. With the old call, the variables would have been written out, so the test can fail. It passed in my run. I did not break-test it myself; the engineer says it failed with the old call. | Proven (passed) / can-fail inferred |
| **M1 one slip query** | **Fixed.** There is one `Salary Slip` query for all waiting employees. Its window runs from this month's first day to next month's last day. `_first_month` (`:1245`) can only give this month (advance) or next month (loan), so the window covers both. The overlap test in Python is the same as the old query's filter. There is no query when nobody is waiting. | Proven |
| M1 test | `assertEqual(after3, after1)`. A query for each row would add 2, so the test fails. My run printed off 29, one row 37, three rows 37. That is still flat even with the other session's extra rows present. | Proven (ran) / can-fail inferred |
| **P3 oldest first** | **Fixed.** `out.sort(key=waiting_since)` at the end (`:1574`). The System Manager count row opens `p.rows[0]` (`portal.js:8952`), and `rows_fn` keeps the order. String sort on `str(modified)` is in date order. The new test checks both orders. | Proven (code); test failed in my run only because of the other session's rows |
| **P4 hi.csv** | 9 rows. I found each of the 5 strings from the earlier review once. The wording has **not been checked by a Hindi reader**. | Proven / Hindi not checked |
| **P4 "for HR"** | `.toLowerCase().replace(/\bhr\b/, "HR")`. No other `HM_KIND` label contains the word "hr", so no other kind changes. Hindi: lowercase turns "HR" into "hr", and the replace turns it back. | Proven |
| **ac24/ac25 `doRollover`** | Fine. The handler is a `RotatingFileHandler` (`frappe/utils/logger.py:25`). Rotating first means the 8 lines cannot be split across two files. The cost: each run rotates `test_site`'s security log twice and drops the oldest backup. That is only on the test site, so it is acceptable. It is **not break-tested** (a rotation cannot be made to happen at a set moment). | Proven (read) / effect inferred |
| **notices pin 8 → 9** | Fine. The pin exists so someone checks a new part against `NOTICE_DOCTYPES` by hand. The engineer did that, and wrote the overlap down in the comment. | Proven |
| **`_clean_extras` by parent** | Correct and narrow. `payment_entry()` writes one `references` child row per `A175-PE*` parent and no other child rows. Deleting by `parent like A175-PE%` removes exactly those. The old `reference_name like HR-ADV%` term could never match the `HR-EAD-*` names. After my runs, the a175 `test_site` has 0 orphan rows. | Proven |

### New notes (all P4)

- **n1 · The code comment claims more than the fix does.** The comment at `inbox_api.py:1144` says the HR person's email no longer reaches the Error Log. But Frappe still stores `metadata.user` (the session user) on **every** Error Log row (`frappe/utils/error.py:161`). That is normal for every error on the site, and it is the requester, not a borrower. So the slice is fine. Only the comment is wrong: change it to "borrower names, ids and amounts". **Proven.**
- **n2 · The error message itself is still saved.** That is on purpose (the test checks for "boom"). Python and database messages rarely contain values; a document name is the likely worst case, and it is not personal data. **Inferred**, low risk. No change needed.
- **n3 · Three tests assume nobody else has an accepted request in A095.** They fail on a site where anyone has made one (my run shows this). They pass on an empty site, which is where CI runs them. A sturdier version would assert on the test's own request names instead of exact lists or counts. **Proven** (my run). It is backlog work, not a blocker.

### The double count in the bell: my recommendation is to keep it

When a request is accepted, HR gets the `N_ACCEPTED` notice: "An approved advance or loan was accepted. Please collect the documents and pay it." (`advance_loans.py:138`). If no deduction was made, the reminder also appears. **They ask for two different things.** The notice says "pay it" and goes away once it is read. The reminder says "make the deduction" and stays until it is done. Removing the duplicate would tie the notices code to the reminders code, and it could hide the "pay it" request. The double count lasts only until HR opens the notice. **Inferred** from the code. It is still your call.

### What was done well

- The B1 fix follows the pattern already in the code (`home_api.py:105`), and its test makes the fault happen in the place that leaked.
- The M1 fix needs no cache and no cap. It is one query, plus a short reason why two months are enough.
- The cleanup bug was traced to its real cause (a pattern that could never match), not just re-run until it passed.

### Subtract pass

I removed two candidate notes. One said the IN list in the new slip query has no limit; it is limited by the same open rows, as before. The other said `doRollover` should be a shared helper; that is outside this slice, and the engineer was told to leave other files alone.
