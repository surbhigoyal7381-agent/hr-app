# 095 review, round 7: commit 01f418ed

**Verdict: SHIP WITH FIXES. Nothing blocks the push to dev.**

- Round 6's P1, F4 and the patch test are closed.
- The new Payment Entry / Journal Entry check is scoped correctly and runs again on submit.
- Two P3 items are left. Each needs a line in the notes with an owner, and neither needs code before dev.

This verdict is advice. Surbhi decides.

**Where I looked:** worktree `095-loans`, commit `01f418ed`, on top of `75906890`. One author, no merges. Not fetched.

**What I ran (proven):**
- Integrity check: 1184 checks, OK.
- `node --check` on 3 JS files: OK.
- `py_compile`: OK.
- Portal DOM test: 154 passed, 0 failed.
- Desk JS test: 15 passed, 0 failed.

The Python suites are the engineer's claim. I did not run them.

## 1. Round 6 items (all proven by reading the code)
- **P1, stock advances blocked: closed.**
  - `_refuse_if_closed` now returns early when the request is out of scope (`advance_loans.py` ~1259).
  - A test shows a stock advance (no Kind, company with no policy) reaching the stock Payment and Deduction methods.
- **F4, loan paid before documents: closed.**
  - The rule is checked in the Payment wrapper and in the new hook, when the company names documents.
  - On Desk, the Payment button is hidden until the documents are ticked.
  - Tested both ways, and also for a company that names no documents.
- **Patch test: added.**
  - Old approved requests become accepted on their approval day.
  - A row with no Kind is left alone.
  - I only read these tests; I did not run them.

## 2. The Payment Entry / Journal Entry hook (`refuse_payment_before_accept`)
- **Scope (proven).** It reads `references` (Payment Entry) or `accounts` (Journal Entry) in memory. It runs no query unless a row points at an Employee Advance (tested with a mocked guard). Out-of-scope advances pass. Every other payment is untouched.
- **Direction (proven).** For a Payment Entry with type **Receive**, it skips the documents check but keeps the accept, decline and not-accepted checks. A Journal Entry has no `payment_type`, so it is always treated as money going out.
- **Cancel (proven by reading Frappe 16.22 source in another checkout on this Mac).** `run_before_save_methods` does not run `validate` on cancel. So cancelling is never refused. That is correct.
- **Amend:** an amended entry is a new document, so `validate` runs on it. Inferred.
- **Submit (proven, same source).** Submit runs `validate` and then `before_submit`. A draft saved earlier is checked again when it is submitted. The check runs twice per entry; it only reads, so running it twice changes nothing.
- **A return on a not-accepted or declined request is refused, and that is fine.** Such a request can never have been paid: Not accepted needs `paid_amount` = 0, the lapse job skips paid requests, and payment is refused. Inferred.

## Remaining (P3: ship, tracked)
- **P3-1: a loan return made by Journal Entry is held by the documents check.**
  - Scenario: a loan paid with its documents never ticked → a Journal Entry "Return" against it → refused with "documents have not been received".
  - This can only happen to a loan paid before this commit. From now on, a loan cannot be paid until its documents are ticked, and the tick is never cleared.
  - Production has 0 approved loans as far as I can tell: nobody holds Loan Approver (the coordinator's fact). Not checked on production.
  - **Acceptable for now. Write it down.** The fix, if ever needed: in a Journal Entry, ask for documents only when the advance's row is a debit.
- **P3-2: two save routes skip `validate`. Inferred: I have no ERPNext source here.**
  - `doc.flags.ignore_validate` skips the hook. That is proven in Frappe's `document.py:1350`. Which ERPNext flows set it is not checked.
  - Payment Reconciliation can allocate an existing unallocated Payment Entry to an Employee Advance through an update-after-submit. That path does not run `validate`.
  - Both need an Accounts user to take a deliberate step. The Desk button, the Payment Entry list and Journal Entry are all covered.
  - **To do before switch-on:** try a Payment Reconciliation with Party Type = Employee on the bench.
- **The hook is tested only on unsaved documents (proven).** It is never called through a real Payment Entry save. The wiring is tested (the `doc_events` lookup), and Frappe calls `validate` hooks on both save and submit. So I see no gap in the logic, only the missing end-to-end run. Add one real `insert()` of a Payment Entry when the ERPNext fixtures allow it.

## 4. Telling our notices apart by their English text
**Acceptable now.**
- Notices are stored in English on purpose. `_notice` no longer translates them, so whoever sends the notice and whoever reads it, the stored words still match.
- The day count in the approved notice is matched by prefix.
- Everyone is on English today ("Hindi does nothing").
- Risk: if someone edits a notice's wording later, old notices disappear from the portal bell. Keep the constants fixed, or add a marker field when Hindi arrives. P4.

## What to delete
Nothing.

## Confidence
- **Proven:** the code reading, and the JS and integrity runs.
- **Not checked:**
  - the Python suites (the engineer's claim)
  - the ERPNext reconciliation and `ignore_validate` flows
  - whether production has any paid loans with unticked documents
