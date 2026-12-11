# Slice 174 — implementation notes

Worktree `/Users/mac/hr-app/.claude/worktrees/174-loan-opening-balance`, branch `slice/174-loan-opening-balance`, built on origin/dev `d479d2c91`. Local only: nothing pushed, nothing deployed.
Built and tested on an isolated stack (`a174-*`, Frappe 16.35.0, fresh site, made-up people only).

## What was built (rung: new code on existing Employee Advance, no new DocType, job or app)

| File | What | Why this rung |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/advance_opening.py` (new) | Template, Check, Send, Delete, Confirm view, Confirm, owed list, batch log | The one place the new rules live |
| `advance_loans.py` | 12 Custom Fields (11 data + 1 section break) as the marker, state and audit; the 095 rules (validate, decide, delete, guard, card, open loans, counted advances, lapse job, decline) now know the marker | Reuses 095 rows so the card, the one-loan rule and payroll work unchanged |
| `advance_access.py` | A Draft or Sent row is visible only to its owner, or to a Loan Approver of the company who is not the borrower | Server-side row rule (SEC) |
| `hr_api.py` | `get_requests_history` leaves out Draft and Sent rows (the leak fix) | Draft/Sent rows must never reach the employee |
| `page/old_loans_and_advances/*` (new) | Desk Page, roles HR Manager, Loan Approver, System Manager | A Page needs only its folder and `bench migrate`; confirmed on the stack |
| `public/js/employee_advance_loans.js`, `public/js/ess/portal.js` | Desk form and ESS card for old rows (month and amount only for future months) | Prototype parity |
| `tests/test_advance_opening_174.py` (new) | 57 tests, 8 classes | |

Decisions held: D-A (batch total hidden, wrong-total message has no figure or direction), D-B (System Manager needs HR Manager too), D-C (confirmer is a Loan Approver of every company in the batch and never the importer). Dropped as agreed: scan upload, refused-rows download, upload limit.

## The user's message rule of 11 Dec 2026 (clear errors and logs)

- Each refused row says `Row N · ID Name: <what was wrong with the actual values and what to fix>`. Example (tested exactly): `Row 2 · HR-EMP-00015 Pia S043: 2 months × ₹2,000 = ₹4,000, but the balance says ₹24,000. Correct the balance or the months left, then upload again.` A bad cell quotes what the file has (`but the file has "-500"`). The name is shown only for people in the caller's own companies (a company-B person is shown by ID only, tested).
- A blocked row names the other loan: `<Name> already has an open loan in Alvora (<EAD id>, brought in on 11 Dec 2026, ₹10,000 still to pay). One open loan at a time. ...` A draft says the draft and batch. This differs a little from the coordinator's example wording: the document id sits inside the brackets so payroll can open it.
- Plain deductions to remove are named on the preview: `Will remove: Additional Salary <id>, Loan EMI ₹5,500 a month for <Name>, <span>.`
- Batch history (`log`, plain sentences) comes back from Check, Send, Delete, Confirm view and every Confirm result: who uploaded and when, rows checked / accepted / refused, who sent, who confirmed (rows went live, plain deductions removed, first deduction month), or why a confirm was refused. A failed confirm says `Nothing went live` and why. It never shows the batch total; the wrong-total line has no figure.
- The log is built from the Access Log rows, which keep counts and the sum only. A refusal stores a fixed word (`why`: importer, in_batch, locked, not_waiting, recheck, failed, ...), never a name. Per-row detail lives on the batch screen only. Tested: the audit row holds `why=importer` and no employee id.
- Desk page shows `message` for refused rows and a "What has happened to this batch" list.
- Tests: `TestPlainMessages` (7 tests) plus the changed exact-text tests in the older classes.

## Acceptance criteria

All ACs in 02-functional-spec.md that I could build are covered by named tests (`test_ac_N_...`). Not built, as agreed: scan upload, refused-rows download, upload limit.

## Tests run (real output)

On stack `a174-bench`, site `test_site`, one module at a time:

| Module | Result |
|---|---|
| test_advance_opening_174 | Ran 57, OK (after the message work) |
| test_advance_rules_095 | Ran 34, OK (the first run failed, see below) |
| test_advance_access_095 | Ran 27, OK |
| test_advance_hr_payroll_095 | Ran 23, OK |
| test_advance_na_095 | Ran 49, OK |
| test_advance_qa_095 | Ran 49, OK (expected failures=1, as before), plus 2 OK |
| test_alv625_626_deduction | Ran 18, OK |
| test_alv625_627_js | Ran 10, OK |

Found and fixed on the way:
- The first run of the 095 rules module failed once (`test_ac17_nobody_to_approve...`). Cause: my test module left an extra enabled Loan Approver user behind. Fixed with a `tearDownClass` that strips that role. Rules module is green afterwards.
- A real defect found by the message tests: a row with an empty Employee ID made an empty `IN ()` query. Fixed.
- Currency: Employee.salary_currency is empty on fixture people; the code now falls back to the company's default currency and refuses only if both are empty.

Break tests (committed first, rule removed, test failed for its reason, rule put back): the importer-cannot-confirm check (`test_ac_21` failed), the draft door `_guard_opening` (`test_ac_53` failed), the `Row N · ID Name:` prefix (the refused-row message test failed). Restored; `git status` clean afterwards.

## Static checks

`check_app_integrity` OK (1197 checks), `check_api_paths --max 0` OK (0 unresolved), `check_design_system` OK, `check_tracked_keys` OK, `check_nginx_conf`, `check_no_demo_passwords`, `check_brand_spelling`, `check_email_template_overrides`, `check_min_app_version`, `check_portal_assets_gate`, `check_preview_flag`, `check_tag_balance` all OK. `node --check` passes on both JS files I changed and the new page JS.
Not clean: `check_scope_traps` reports 1 failure on my Mac, but it could not parse an untouched hrms file under the Mac's Python 3.9 and I did not touch that code. Not re-run under CI's Python 3.14: **not checked**. ruff 0.6.9 (non-blocking in CI): my changed files show no new class of finding against their base; the two modified existing files have the same counts as before.
DOM and JS-in-browser checks: not run (no browser pass in this session).

## 16.35.0 re-check

Frappe is `v16.35.0` on the stack. Checked present in source: `frappe.model.naming.getseries(key, digits)`, `delete_doc(..., delete_permanently=)`, `frappe.utils.xlsxutils.build_xlsx_response(data, filename, styles=None)`, `frappe.utils.csvutils.read_csv_content(fcontent, use_sniffer=False)`, qb `for_update` (used and exercised by the Confirm tests). `bench migrate` on the stack: exit 0, Page `old-loans-and-advances` registered under module Alvoraa Portal, 12 `alvoraa_open*` Custom Fields.

## Confirm timing (500 synthetic rows, target 60 s, stop at 120 s)

500 rows, one company: Check 7.3 s, Send 0.1 s, Confirm view 0.0 s, **Confirm 19.1 s**, owed list 0.1 s. Under target, so no background job. 1,000 rows (the cap) not measured: **inferred** about 40 s from the 500 figure, not checked. Building 500 test people took 40 minutes (test fixture cost, not product cost).

## Seven non-functional dimensions (against the code written)

| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral | Set-based: a handful of queries per Check or Confirm however many rows; Confirm 19 s at 500 |
| Security | improves | Marker cannot be forged (in-process flags only); row rule hides Draft/Sent; confirmer is not the importer, not in the batch; wrong-total lock 3 an hour; ignore_permissions only inside Confirm after role checks |
| Reliability | improves | Confirm is one transaction, forced failure rolls back all (tested); second confirm changes nothing |
| Scalability | neutral | 1,000-row cap, locking reads in sorted order |
| Maintainability | neutral | One new module; 095 rules taught the marker in place |
| Data integrity | improves | Deleting a draft touches nothing else; live row cannot be edited or deleted; one open loan per person |
| Compliance / privacy | improves | Access Log holds counts only and fixed reason words; names shown only inside the caller's companies; no file kept |

## What else moved

Branch HEAD before my commit `b3098f1a1` (a doc commit with the user's message requirement, not mine). `git fetch origin dev` is done before the final commit; see the report for anything that came in.

## Known gaps

- `check_scope_traps` not re-run under Python 3.14 (acceptable, untouched code).
- No browser pass of the Desk page or the ESS card (temporary debt: the video and review step covers it).
- `WHY` sentences are looked up at run time, so the translation extractor will not see them (acceptable simplification).
- Blocking-loan wording differs slightly from the coordinator's example (document id added).

## Fix round 1 (11 Dec 2026, from `04-test-report.md`)

Built on HEAD `2771406fd`; `origin/dev` had nothing new (0 commits). Local only.

| Item | What changed | File |
|---|---|---|
| D1 | `_whole` now refuses, before any number is built: text that is not 1 to 15 digits (optional commas, optional `.0`), so `1e400000`, `1E5`, 40 digits are refused at once; ints and floats of 10^15 or more (a float overflow to infinity too) are refused. A typed total says "Type the total as a whole number of rupees, digits only, then press Confirm. Nothing went live." A file cell says "<Column> must be a whole number of rupees above 0, but the file has 1e400000. Correct it, then upload again." | `advance_opening.py` |
| D2 | The 500-row timing script was an ad hoc script outside the repo, so nothing in the repo can clean it. The seven `count(DT, alvoraa_opening=1) == 0` asserts now use `opening_count()`, which counts only the fixture people (`self.everyone`). | `tests/test_advance_opening_174.py` |
| D3 | `confirm_batch`: a missing batch and another company's batch now get one sentence ("This batch was not found, or it is not one you can confirm, so nothing went live. Check the batch number, or ask HR.") and an empty history, so the other batch's history cannot leak either (the old reply carried the real batch's history lines). The audit row still holds the true reason (`not_found` or `other_company`). `_own_waiting` (send, delete) already used one sentence for all three cases. `confirm_view` shows only batches the caller may see. | `advance_opening.py` |
| D5 | Owed-today list: each row is a flex line, text on the left, Open on the right (compact button, wraps on a narrow phone). | `old_loans_and_advances.js` |
| D6 | Employee card, old loan or advance: the "What happens" column (heading and cells) is left out when no remaining month is the current one. "Due this month" stays when one is. New loans and advances are unchanged. | `public/js/ess/portal.js` |
| D7 | Decided by the user: HR step 2 heading is now "2. Pick the first deduction month", the picker's aria-label "First deduction month", and the server's refusal "Pick the first deduction month. It can be this month or a later one." No test asserted the old heading. Other "taken from salary" wording in the HR page: one line, the intro paragraph ("Nothing is paid out and nothing is taken from salary when you upload."), left as is. It describes the upload, not the month, so I did not change it; say if you want it changed. | `old_loans_and_advances.js`, `advance_opening.py` |

Tests: the `expectedFailure` on the D1 test is gone and the test passes (it now also covers `1e400000`, `1e1000000`, 40 digits, `0x10`, a float overflow, and that `33,500` and `5000.0` still work). New: a confirm with `1e400000` is refused in under 2 s with the new sentence, a file cell `1e400000` is refused under 0.2 s naming "Original amount", a missing batch and another company's batch give the same reason and an empty log (D3), and a DOM check that the card has no "What happens" column when no month is due (D6). The two-company test now expects the one sentence.

Subtract pass: removed the `expectedFailure` decorator and the separate "company" and "not found" sentences. Added nothing else.
