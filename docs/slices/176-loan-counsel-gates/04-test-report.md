# Slice 176: independent test report (13 Dec 2026)

Code tested: branch `slice/176-loan-counsel-gates` at `bedbaa66c` (the engineer's last commit, wording change) plus my two test commits. `origin/dev` = `5f14a8d63`, nothing new came in. Stack: a176 (site `test_site`, schema from the a176 seed of this branch). Risk tier 1. Every number below is from a run I did today, one module at a time.

## Verdict: PASS WITH KNOWN DEFECTS (no P0, no P1 left open)

## Defects and findings
1. **P2 (found in a real browser, no test could see it): every HR refusal also shows "It may have gone through. Reload the form to check before you try again."** The JS `call()` shows it when `xhr.status` is missing, and in this Frappe it is missing for ordinary refusals. Seen on Record payment with no UTR and with the cash tick missing (Desk, HR Manager). It sits under the refusal and contradicts it. The line is from slice 175; slice 176 makes refusals the normal outcome. The Confirm signed slip dialog (own fetch path) is correct.
2. **P2 (fixed, test side): `test_advance_access_095` failed 2 of 27** after the slice. The slice gives HR Manager `print` (intended, AC-70); that old pin test still said HR Manager has no print. The engineer's list left this module out. I updated the two assertions; 27 OK now.
3. **P3: the ESS card could not be checked in a browser.** `sites/assets` on a176 holds an older copy of `portal.js` (no `advChipWords`), so the card showed "Unpaid" for a released loan while the server sends "Repaying". Fixing needs `bench build` or a copy; I did not, you did not approve it. Card words are proven only by the DOM tests (60 run, 0 failed) and the payload (below).
4. **P3: the Desk chip of an on-hold loan says "Unpaid", not "On hold · Started before Alvora" (AC-41).** After release the bar still reads "Signed balance sheet held: No." with no sign that a slip was confirmed.
5. **P3 (note): the audit row for opening the scan is written later.** In production `make_access_log` queues the row and the scheduler flushes it; in tests it is written at once. I proved one real open gives one row after the flush (`frappe.deferred_insert.save_to_db`). If the scheduler is off, there is no row until it runs.
6. **P3 (test debt, not ours): `test_advance_opening_174_qa` leaves a Holiday List "T174 no holidays" behind when it errors, so its next run fails with a different message.** Cleaned by hand on a176.
7. **P4:** the Record payment dialog says "The deduction will start with the Jan 2027 salary" before saving (the browser works the month out). Fine after payment, but it is a month named before the save; the server decides. Card line "starting the month after HR records your payment" is also loose when a month is closed.
8. A hollow-test risk found and fixed: the engineer's `open_slip_scan` test checked "no-store" only `if` the response had headers, and a test run has none. Never proven before. My test sets real headers.

## Task 3: the 3 erroring tests are NOT caused by 176 (proven)
I ran `origin/dev` (`5f14a8d63`) in a temporary container (`a176base-bench`, own worktree, same site, then removed) : `test_advance_opening_174_qa` 18 run, 1 error; `test_advance_change_659_qa` 25 run, 2 errors. Same Fiscal Year overlap against `TEST-2026-2027`. On 176: same 18/1 and (engineer's run) 25/2. The cause is in the tests' own fixture: it looks for a fiscal year covering mid-year of next month's year (2027), finds none, and creates a calendar year that overlaps. It depends on the date.
Side effect to know: this blocks the real-slip tests of slice 174. I added one real-slip test (below).

## Runs (my own, a176)
| Module | Result |
|---|---|
| test_loan_gates_176 | 39 OK (twice: before and after the wording commit) |
| test_loan_hold_176 | 28 OK (twice) |
| test_loan_gates_176_qa (new, mine) | 7 OK |
| test_advance_rules_095 | 34 + 10 OK |
| test_advance_hr_payroll_095 | 21 OK |
| test_advance_na_095 | 49 OK |
| test_advance_qa_095 | 49 OK (1 expected failure) + 2 OK |
| test_advance_access_095 | 27 OK after my fix (2 failed before) |
| test_advance_change_659 / _659_657 | 58 / 2 OK |
| test_advance_opening_174 | 62 OK |
| test_advance_payout_175 / _qa | 31 / 16 OK |
| test_loan_reminders_inbox_175, test_alv625_626_deduction | 10 / 8 OK |
| test_old_balances_657 / _qa | 64 / 9 OK |
| test_portal_security_010 | 45 + 5 OK (ceiling of 3 `ignore_permissions` included) |
| test_employee_documents_078, test_slice_100_documents | 21, 52 + 1 OK |
| test_advance_opening_174_qa, test_advance_change_659_qa | 1 and 2 errors, same on origin/dev (above) |
| hrms `test_employee_documents` | **not run**: the command printed nothing. The `file_has_permission` clause is covered by `test_ac63` in the hold module |
| `node scripts/run_dom_tests.js` | 60 run, 0 failed (before and after the wording commit) |
| CI static checks | 16 of 18 exit 0, incl. api_paths, app_integrity, design_system, handlers, trays, undefined_js, nginx, brand, tag_balance, assets gate, tracked_keys. `check_scope_traps` and `check_event_refusals --self-test` fail on this Mac **and on origin/dev too** (host Python 3.9 cannot parse a file; BSD `date`). Not run on Linux. After the wording commit I re-ran 5 of them: pass |
`deploy/nginx.conf` unchanged (AC-115, empty diff).

## New tests (file `test_loan_gates_176_qa.py`), each broken on purpose and seen to fail
Method: the guard switched off in process by a script on standard input, same test run (`breaks_qa.py`, not committed).
| Test | Break | Result |
|---|---|---|
| same UTR in another company is allowed (AC-117) | duplicate check ignores company | FAILED: refused with "already recorded..." |
| no UTR in security log, Error Log, Notification Log (PRIV-3, AC-103) | a notice that carries the UTR | FAILED: found in Notification Log |
| Version row names who changed the record (SEC-11) | save with `ignore_version` | FAILED: "no Version row" |
| proof fields in no list, filter or report (AC-108) | one field made a list column | FAILED on that field |
| scan reader sends `Cache-Control: no-store` | `_no_store` made a no-op | FAILED: None != 'no-store' |
| Access Log row names the File | logging switched off | FAILED: 0 != 1 |
| borrower's Version rows and comments never hold the scan address | comment adds the file URL | FAILED: URL found |
| real Salary Slip has no Loan EMI for a held loan, has one after release (AC-38) | held loan treated as signed | FAILED: "a held loan reached a real slip" |
Honest limit: the 8th break is a stand-in (a deducting loan), not a code edit. My break script's first priv3 run committed a Notification Log row; it made my next full run fail once; I deleted it, 7 OK since. I broke nothing of the engineer's tests (their B1 to B6 I did not re-run).

## Task 1: coverage map (AC, SEC, PRIV, OPS)
- **Proven by a named test (engineer or mine):** AC-1 to 8, 9 to 22, 23 to 36, 37 to 52, 53, 54 (now), 55 to 65, 66 to 74, 76 to 83, 85 to 100, 102, 105 to 108, 117; SEC-1 to 12 and PRIV-1 to 4 through them; OPS-1 to 6, 8 (measured), 9 (sequential only), 10, 11, 12, 13.
- **Persona runs:** HR of the company (pass), borrower, borrower-who-is-HR, Loan Approver, HR of other company, System Manager only, line manager, Guest: refusals asserted for record, release and scan reader (ac23, ac49, ac60). Cross-company: ac106, ac117.
- **Untested controls (no automated proof):**
  - AC-21 / AC-48 / OPS-9 two real connections at once. Only a repeated call on one connection is tested. The row lock is read in code (`for_update`), not exercised.
  - AC-101 Full and Final: only the refusal text is tested, not the statement build (inference from `full_and_final_statement.py`).
  - AC-103 "one unexpected failure": cannot be forced in process; only refusals and a success were searched.
  - AC-84 payload growth under 1 KB: no "before" reading was taken (see below).
  - AC-109, 110, 111, 112, 113, 114, 116 (release-day counts, migrate unchanged, backups, rollback note, counsel's wording, payroll timing): paper and human items; AC-110 needs `bench migrate`, which I may not run. AC-114: do not print a slip for signing until counsel approves the Hindi and English.
  - AC-75 and the Accept sheet, import preview in a browser, AC-92 batch row in a browser: DOM and unit tests only.
  - US-14 and OPS-14 to 18: human.
- Not adopted by decision (not gaps in the build): retention, 50% cap, measures report, batch print.
- **Old tests that lost cases:** `test_advance_payout_175` (-359 lines) and `test_alv625_626_deduction` (-195) were cut to follow the new rule. I did not review each deleted test for a case that still applies. Say if you want that read.

## Task 4: card numbers (AC-84, OPS-8), measured in process on a176, warm, one call
| State | Bytes | Queries |
|---|---|---|
| person with no request | 476 | 26 |
| accepted, payment not recorded | 1,169 | 28 |
| advance paid (deducting) | 1,184 | 29 |
| old loan on hold | 1,377 | 31 |
| old loan released | 1,461 | 34 |
| HR Home rows (one held batch) | 505 | 6 |
All times 38 to 74 ms warm; budget 2.5 s on a phone, 500 ms for an API call. The size and count do not depend on the number of people (no loop). **Not measured:** a card with ten older requests (my fixture was refused) and the same states on `origin/dev`, so growth "under 1 KB" is inference: the whole card is about 1.4 KB, and the slice adds six small scalar keys.

## Task 5: browser journeys (Desk, HR Manager, a176 port 8176, made-up people)
Done and screenshots seen: Record payment bank with empty UTR (refused, defect 1), then `icic0098761` saved as ICIC0098761, toast and bar words match AC-15 and AC-88; cash without tick refused, with tick saved ("Signed cash receipt held, dated 13 Dec 2026"); old loan bar (AC-41 words), Confirm signed slip dialog, empty choice refused inside the dialog, a damaged PDF refused with a plain sentence, a PNG accepted, toast "The hold is lifted: Rs 3,000 a month starts with the Jan 2027 salary"; second held loan stays on hold (keep-hold); the scan opened by `open_advance_slip` over real HTTP: 200, `Cache-Control: no-store`, 1 Access Log row after the flush; the same file by direct address as the borrower: 403. Slip printed through the real PDF route: one page, embedded Lohit-Devanagari, Hindi letters render, no bank, Aadhaar or phone (picture `test-slip-render.png`). Wording after the engineer's last commit: no "this month's salary" or "next month's salary" left in `alvoraa_portal` code; the request, approval-wait and card lines now say "your first salary after it is paid to you".
**Not done in a browser:** the employee card (stale assets, defect 3), HR Home rows, the Old loans page and its "On hold" pill (import preview not uploaded). These are covered by DOM and unit tests only.

## Not automated (human list)
Counsel approval of the slip wording; a native Hindi reader; the release-day counts; a restore drill; the two-person concurrency; ESS card on a phone after a real `bench build`.

## Housekeeping
a176 containers stopped. The temporary origin/dev worktree and `a176base-bench` are removed. The test site still holds the journey fixtures (people with the made-up password); nothing outside a176 was touched. Commits: `2b7f91e9a` (new tests), `1513421ce` (access test fix); the report and picture are committed with this file.
