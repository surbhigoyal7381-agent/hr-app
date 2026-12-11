# 095 review, round 5: next month, Not accepted, the eight notices

**Verdict: BLOCK (for the push to dev), because one P1 is open.** HR can still pay a request after it was marked not accepted. The spec's payment-refusal wrapper (RULE-F F4) and "no payment button" (F6) were not built, and the deviation list does not mention them. The rest is sound and the fix is small. This verdict is advice. Surbhi decides.

**What I read.** Worktree `/Users/mac/hr-app/.claude/worktrees/095-loans`, branch `slice/095-loans`, HEAD `6d003f6c`, base `ffdbc40f` (my local `origin/dev`; **not fetched**, so I have not checked whether dev has moved since). Commits `dab1080c`, `bdc73bbb`, `6d003f6c`. All three are by the same author. No merge commits and no incoming work from anyone else.

**What I ran (proven):**
- `python3 scripts/check_app_integrity.py`: 1178 checks, "OK - all consistent". The doctype-shadowing check was skipped because no bench is present.
- `node --check` on `employee_advance_loans.js`, `ess/portal.js` and `portal_advance_095_test.js`: all three parse.
- `py_compile` on `advance_loans.py`, `hr_api.py` and `test_advance_na_095.py`: OK.
- DOM test `alvoraa_portal/tests/portal_advance_095_test.js`, run with `NODE_PATH=/Users/mac/hr-app/node_modules`: **139 passed, 0 failed**. It reads this worktree's `portal.js`.

**Not run by me:** the Python suites. "22+49+23+34+27 OK on alv095-bench" is **the engineer's claim, not mine**. I started no container and ran no bench command.

**Upstream status.** `00-impact-analysis.md` exists from earlier rounds. I did not re-read it in full for this round (usage rule §5: a re-review reads the fix diff). Its claim that "Security improves" still holds for the new doors.

---

## P1: blocks the release

### P1-1 (Major): a not-accepted request can still be paid, and an advance can then be deducted
**Status:** the hook check and the button conditions are proven. HR's right to create a Payment Entry is not checked, because ERPNext source is not in this worktree.

- **Spec.** `02-functional-spec.md` RULE-F F4 says the stock `get_payment_entry_for_employee` is wrapped through `override_whitelisted_methods` and refuses a declined or not-accepted request. F6 says "After it: no payment button".
- **Code: no wrapper.** `hooks.py:1096-1110` has no override for `get_payment_entry_for_employee`. `03-implementation-notes.md:25` lists "the payment-refusal wrapper" as unbuilt.
- **Code: the Payment button stays.** The Desk script (`employee_advance_loans.js:53`) only stops adding *our* buttons on a not-accepted request. It does not remove the stock **Payment** button. That button shows whenever `docstatus 1 && paid_amount < advance_amount` (`hrms/.../employee_advance.js:31-35`).
- **Scenario.**
  1. An employee marks an approved advance "Not accepting this". The flag is committed.
  2. HR opens the Desk form and clicks Create > Payment. The Payment Entry submits, and `paid_amount` becomes 5000.
  3. The portal still says "Not accepted. Nothing will be paid or taken from your salary." `_status_word` puts Not accepted first (`advance_loans.py:817`).
  4. For an advance, the stock **Deduction from Salary** button now appears (`paid > claimed`, repay tick 1). It is not removed for an Advance (`employee_advance_loans.js:48-52` removes it for a Loan only). So HR can take the money from the salary of someone the screen promised would lose nothing.
  5. For a loan, `create_deduction` refuses (`:1013`), so the money paid out has no way back through the system.
- **Why it matters.** Surbhi's B says that a not-accepted request "must never get a deduction". This sits on priority rung 3: correctness of money.
- **Smallest fix.**
  - In the Desk script, when `alvoraa_not_accepted` is set, remove `Payment` and `Deduction from Salary` (both under `Create`).
  - Add the F4 wrapper as the spec designed it: refuse when the request is not accepted or declined, otherwise call the stock function unchanged.
  - Add one test that calls the wrapper on a not-accepted request and expects a refusal.
- A Payment Entry made from the Payment Entry list stays open. That is residual R-5, which was already accepted.

---

## P2: needs a written yes before release

### P2-1: notices 2, 3, 6 and 8 never reach an employee (proven)
- The portal bell reads only `NOTICE_DOCTYPES = (grooming mark, grooming review, Announcement, ToDo)` (`notices.py:46, 90-95`). Rows with `document_type = "Employee Advance"` are filtered out.
- `home_page_for` sends anyone with an Employee record to the portal (`auth.py:59-62`). That includes HR and approvers.
- So an employee sees "approved", "declined" and "not accepted" **only if they type `/desk`** and open the Desk bell. Staff are System Users (hooks comment at `:1098`). If they did click the notice, the link opens `/app/employee-advance/<name>`. `advance_has_permission` lets the owner read their own record, so I infer they would see the Desk form rather than be refused. Not checked in a browser.
- HR and approvers do get rows 1, 4, 5 and 7, but only on the Desk bell. They use Desk for this slice (the Approvals page is unbuilt), so inferred: they see them.
- The spec foresaw this (§15 T-7: "the page itself is the only place the answer shows").
- **Decision needed from Surbhi.** Either (a) accept that the employee's page is the only channel, or (b) add `"Employee Advance"` to the portal feed with an own-record gate and a portal link. Option (b) is small, but it touches the shared `notices.py` statement budget (≤14 statements). **Recommendation: (a) for now. Write it down, and stop calling these "eight bell notices" to the client.**

### P2-2: the cut-off is `paid_amount`, so a payment made outside the system leaves the button open (proven; the business rule is open)
- `_mark_not_accepted` refuses when `paid_amount` or a deduction exists (`advance_loans.py:678`). That matches spec F2. A submitted Payment Entry or Journal Entry against the advance sets `paid_amount`. A bank transfer with no entry does not.
- Documents received is **not** a better gate. It comes before payment, and RULE-G already returns documents after a Not accepted.
- The gap is QS-5, which is still open. The fail-closed answer is SEC-8: DTC posts the Payment Entry **before** the transfer.
- **Question for Surbhi/DTC:** will DTC post the Payment Entry first? If not, this is a real hole.

---

## P3: ship, tracked

- **P3-1: the portal says "this was paid" when nothing was paid (proven).** `portal.js` (new line after the Approved branch) shows `"Not accepting this" is closed: this was paid.` for every status from Deducted, Repaying or Fully paid onwards. But `create_deduction` needs no payment (spec RULE-H). So a request with a deduction and `paid_amount` 0 reaches "Deducted"/"Repaying" (`_status_word`, `advance_loans.py:824`) and the line is false. Fix: "...closed: HR has paid it or set up the deduction."
- **P3-2: wording differences that are not in the engineer's list of 8 (proven by comparing with spec F2 and 01b §9b).**
  - (a) The server refusal ends "Tell HR". F2 and QS-1 say "Tell an HR Manager".
  - (b) HR gets the employee's refusal text, not F2's "A deduction already exists for this request, so it can no longer be marked not accepted."
  - (c) "This was already marked as not accepted. Nothing was changed." against F2's "This has already been marked not accepted."
  - (d) The Desk HR dialog leaves out 01b's "The approvers, HR and the employee get a notice." and the "Possible until you pay..." line beside the button.
  - (e) A cancelled request (docstatus 2) is refused with "This request was declined" (`:676`).
  - Each needs her yes, or a one-line fix.
- **P3-3: the old sentence sits next to the new button (proven).** The Approved screen with a lowered amount still says "If you do not want it on these terms, tell an HR Manager before the money is paid." There is now a button for that. Two ways out on one screen.

## P4: backlog
- **"Next month" uses the browser's clock (proven).** `advNextMonth()` reads `new Date()`. A phone not on IST, near midnight on the last day of a month, would show the wrong month. Desk uses `frappe.datetime.get_today()` (system timezone, inferred). The server month rules did not change.
- **The desk-default test only reads source text (proven).** It checks that the line exists, not what the pop-up does. Acceptable for one line.
- **The Desk "Not accepted" banner may lose detail (inferred).** It reads `Employee.user_id` in the browser. A Loan Approver who cannot read Employee would see "by Kavita Joshi" without "(HR), for Ramesh". Not checked.
- **A disabled user and a Left HR Manager.** `hr_managers_for` filters `enabled = 1` (proven), but there is no test for a disabled user. An HR Manager whose Employee record is Left but who still has a Company User Permission is still notified. That is consistent with who can read the request today (`permitted_companies`), so it is not new.

---

## The seven points in the brief

| # | Finding | Label |
|---|---|---|
| 1 | `hr_managers_for` = enabled users with HR Manager whose `aa._hr_companies` includes the company (`advance_loans.py:752-758`). `_hr_companies` needs the HR Manager role, then uses `permitted_companies` (Company User Permissions, else own active Employee's company; a System Manager gets every company). This is the same scope as `readable_by`, so nobody is told about a request they cannot open. Approvers use `approvers_for` → `_approver_companies` (option E: Company rows for all doctypes or for Employee Advance, else own company; Left approvers excluded). A disabled user is never notified: filtered here, and `make_notification_logs` filters `enabled` again. A Website User cannot hold HR Manager (Frappe makes them a System User), inferred. Tests: positive superset, plus a named other-company negative, plus "everyone notified holds the role". Adequate. | proven (code), inferred (Website User) |
| 2 | Employees never see notices 2, 3, 6 and 8 on the portal. See P2-1. | proven |
| 3 | `paid_amount` is the right signal inside the system. Documents received is not a better gate. Outside payment is QS-5. See P2-2. | proven / open decision |
| 4 | `enqueue(..., enqueue_after_commit=True)` adds the job to `db.after_commit`. In Frappe 16.22 source (read from another checkout on this Mac, not this bench), `rollback()` resets `after_commit`, so a rolled-back action sends nothing. The recipient lookup is inside `try/except` and logs a failure without stopping the action. Tested: a patched `enqueue` raising RuntimeError leaves the flag set. Edge case: Redis failing during the after-commit call itself is outside the `try`. | proven (diff, test), inferred (bench Frappe version) |
| 5 | Employee door: `_locked` checks the name is a string and exists, locks the row, checks scope, then `is_own_record`, else "not found". HR door: `_hr_checked` checks the company, refuses own requests, then re-checks the tick from the database. Both are POST only, 60 an hour per user, and reach `_write` (ignore_permissions) only after those checks. ALV-249: the global `before_request` guard drops the skip words. The new doors take only `name` and `note`. After Not accepted: `open_loans` filters `NA: 0` (`:361`, tested), and `counted_advances` filters NA (`:335`, existing code; **no new test for the advance count**). `create_deduction` refuses (tested). **The payment path is not closed: P1-1.** | proven |
| 6 | Portal: `setDate(1)` then `setMonth(+1)` handles December → January 2027 and the 31st. The DOM test mocks 15 Dec 2026 and gets "January 2027" (passed in my run). Desk: `add_months(get_today(), 1)` uses moment and clamps the day. No new server month code. Timezone: P4. | proven |
| 7 | Plain English throughout. Deviations needing her yes: the engineer's 9, plus P3-1, P3-2 (a) to (e) and P3-3. | proven |

## Acceptance check (this round's scope)

| Item | Result | Evidence |
|---|---|---|
| A: next month in words and month, on the portal | met | DOM test; `portal.js` `advNextMonth` |
| A: Desk default is next month | met | `employee_advance_loans.js` Create deduction default |
| A: server rules unchanged | met | `create_deduction` diff is empty |
| B: employee marks own approved, unpaid request with a note | met | `mark_not_accepted_by_employee`; tests |
| B: HR only when the tick is on, never on own request | met | `mark_not_accepted_by_hr`; tests |
| B / F4 / F6: no payment, no deduction afterwards | **partial** | deduction refused; **payment not refused, and the stock deduction button is still there for an advance (P1-1)** |
| B: stops counting (open loan, monthly advance) | met | `:335`, `:361`; loan tested, advance not tested |
| C: eight texts, no amount, name, reason or note | met | `check_clean` in the tests; texts match spec §15 |
| C: company-scoped recipients, actor excluded | met | tests 1, 2, 4_5, 6 |
| C: notices reach the person | **partial** | employee rows never shown on the portal (P2-1) |

## Speed and the seven dimensions
- **Performance:** neutral to slightly worse. Each notice asks about 3 queries per Loan Approver or HR Manager holder, in the request. That is bounded by a handful of role holders. The page adds 2 fields per row and one larger user lookup.
- **Security:** improves. Two new doors with the proper checks. Open item: P1-1.
- **Reliability:** notices are after commit and never block the action (proven).
- **Scalability:** neutral.
- **Maintainability:** neutral. `_locked` repeats part of `_hr_checked`, which is acceptable.
- **Data integrity:** **worse until P1-1 is fixed.** A request can be "Not accepted" and paid at the same time.
- **Compliance / privacy:** neutral. The texts carry no personal data (tested).

## Compliance
| Duty | How the code does it | Test | Result |
|---|---|---|---|
| Notices carry no amount, name, reason or note | fixed `_()` texts | `check_clean` | discharged |
| Version history of who marked it | `_write` → `doc.save` | `test_the_history_is_kept_as_a_version_row` | discharged |
| A failed notice never undoes the action (OPS-42) | `try/except` + after commit | production-path test | discharged |
| No payment after Not accepted (F4) | none | none | **not discharged** |

## What to delete
Nothing. `hr_managers_for` is the smallest copy of `approvers_for`. No new field, DocType, setting or hook was added. The existing fields and the company tick were used (rung 4, new code only, as declared).

## What was done well
- The server sends `can_not_accept` and the portal only obeys it. The button and the refusal cannot disagree.
- The flag is read again under the request row lock and the employee lock, then written through `_write`. That keeps a Version row and needs no new permission.
- The notices use Frappe's own `make_notification_logs` with after-commit. The production path is proven by a patched test, not assumed.
- The year-end month is proven by a mocked December date, not by hope.

## Confidence
- **High:** the code reading on doors, scope, texts and month maths. My DOM run (139/0). The integrity check.
- **Not checked:**
  - the Python suites (engineer's claim)
  - a real browser or phone
  - whether HR Manager holds create on Payment Entry on DTC (needed to make P1-1 concrete; it would take a bench or the ERPNext JSON)
  - the Frappe version on alv095-bench for the rollback behaviour
  - `origin/dev` freshness (not fetched)

**Subtract pass:** I removed a P4 about `_hr_checked` accepting a non-string name. It is older code and not part of this diff. I also cut a section that repeated the impact analysis.
