# 095 review, round 6: the round-5 fixes, and "the employee must accept"

**Verdict: BLOCK, but the fix is one line.**

The new payment and deduction guards check every Employee Advance on every tenant, not just this slice's requests. So a plain stock advance (one with no Kind, in a company with no loan policy) can no longer be paid or deducted from its Desk buttons on any site.

The rest is sound: round 5's P1 to P4 are closed, the accept rule is enforced on the server, and the lapse job is safe to run more than once. This verdict is advice; Surbhi decides.

**What I read.** Worktree `/Users/mac/hr-app/.claude/worktrees/095-loans`, branch `slice/095-loans`, HEAD `75906890`. The new commits are `c02a12bd`, `ff6dd71c`, `c3a5b306` and `75906890`, all by the same author, with no merges. I compared against production's code at `b5d0ccca`, read through git. `origin/dev` was not fetched.

**What I ran (proven):**
- `check_app_integrity.py`: 1182 checks, OK (the doctype-shadowing check was skipped because there is no bench).
- `node --check` on 5 JS files: OK.
- `py_compile` on `advance_loans.py`, `notices.py` and the patch: OK.
- Portal DOM test: **154 passed, 0 failed**.
- `desk_advance_095_test.js`: **12 passed, 0 failed**.

The Python suites are the engineer's claim. I did not run them: no bench commands, no containers.

---

## P1: blocks the release

### P1-1: stock Employee Advances can no longer be paid or deducted from their buttons, on every tenant (proven by reading the code)
- `advance_loans._refuse_if_closed` (`advance_loans.py` ~1249) is called by `get_payment_entry_for_employee`, which `hooks.py` now uses in place of the stock method, and by `create_return_through_additional_salary`.
- Neither caller checks `in_scope`. For a request with no Kind, in a company with no policy (for example a Grace travel advance), `ACCEPTED` is 0. So the call throws "The employee has not accepted this request yet, so it cannot be paid."
- Nobody can ever accept such a request. The Desk script stops early when there is no Kind, so it shows the button but no explanation. The migration patch only accepts rows that have a Kind set.
- **What happens:** HR on any tenant clicks Create > Payment on an ordinary advance and is refused for good. A stock feature stops working.
- **Today's impact is probably nil.** The engineer recorded "0 advances on all 10 sites" on 7 Dec. That is their claim, not re-checked by me.
- **Not covered by tests:** the tests pass Expense Claim through, but not an out-of-scope Employee Advance.
- **Smallest fix:**
  - In `_refuse_if_closed`, return early when `not in_scope(doc, policy(doc.company))`.
  - Add one test: a no-Kind advance in a no-policy company reaches the stock method.

## P2: needs a written yes, or a small fix

- **P2-1: a Payment Entry made straight from the Payment Entry list skips the accept rule (proven).**
  - `hooks.py` has no `doc_events` for Payment Entry or Journal Entry. Only the stock button's method is wrapped.
  - Surbhi's new rule says HR can do nothing until the employee accepts, "enforced on the server". This route breaks that.
  - Before this rule it was residual risk R-5, accepted under D1a. Now that DTC records every payment as a Payment Entry, this is the route that matters.
  - **What happens:** HR pays from the Payment Entry list before the employee accepts. `paid_amount` becomes greater than 0. The lapse job then skips the request (it skips paid ones), and `create_deduction` refuses it (not accepted). The money is out and cannot be recovered through the system.
  - **Fix:** a `validate` hook on Payment Entry that runs the same scoped check for each Employee Advance reference. It touches a shared ERPNext doctype, so the impact must be listed. **Recommended. Needs her yes.**
  - Journal Entry is the same in principle. Not checked against the ERPNext source, which is not in this worktree.
- **P2-2: F4 is not built, so a loan can be paid before its documents are ticked (proven).**
  - The wrapper checks only declined, not accepted, and not yet accepted.
  - The Desk script hides Payment only in those states, not when documents are missing.
  - **What happens:** an accepted loan, no cheques received, HR clicks Payment, and the money goes out. This breaks DTC's policy ("documents before the loan is given").
  - What limits the damage: `create_deduction` still refuses until the documents are ticked, so HR would notice at the deduction step.
  - **Fix:** two lines in the wrapper, plus hiding the button. **This is a hole now.** Recommend building it before loans are switched on.
- **P2-3: the migration patch has no test (proven by grep).**
  - `advance_accept_existing_095` is the step that must run before the first lapse job.
  - Its logic is right as read: it creates the fields first, then accepts rows with docstatus 1, a Kind, not declined, not not-accepted and not accepted, without changing their timestamps.
  - How many rows it would touch on production is **not checked**. It is probably 0, because nobody holds Loan Approver yet.
  - **Fix:** one test (approved request → patch → accepted, and HR can create the deduction), and a dry-run count on a copy of DTC before the release.

## Migrating from production (`b5d0ccca`)
- **Removing `alvoraa_hr_may_mark_na`:**
  - Production does have this field (`b5d0ccca` `advance_loans.py:92,160`).
  - `after_migrate` drops it, so its value is lost.
  - Nothing reads it any more: grep finds only the constant `P_HR_MARK_REMOVED`, and the Desk script reads it no longer.
  - The loss is harmless because HR marking was removed. There is a test for this (rules_095:469).
- **The new `alvoraa_accept_days`:**
  - It is an Int with no default; empty means 7 in the code.
  - It is left out of `policy_set`, so a blank company is not pulled into the rules.
  - It is 1 to 60, and only a System Manager can change it (it is in `POLICY_FIELDS`). Proven.
- **The patch and the first lapse run (proven, with one inference):**
  - Patches run inside `bench migrate`, before `after_migrate`.
  - If the scheduler fires the daily job before migrate finishes, `policy()` and the filter would name columns that do not exist yet. The job would error and write nothing (inferred). So it fails safe.
  - After migrate, every in-flight request with a Kind is accepted before any lapse run can see it.
  - Whether the scheduler is paused during deploy is not checked.

## Round 5 findings, re-checked
| Round 5 | Now | Label |
|---|---|---|
| P1 payment after Not accepted | Payment and Deduction from Salary are removed on Desk (desk test passed). Both wrappers refuse (Python tests, the engineer's claim). Payment Entry list: see P2-1. | proven code, Desk test run |
| P2-1 the employee's notices never reach the portal | `notices.py` adds Employee Advance rows. Only type Alert with our fixed words are shown. The employee's 4 notices link to `/hrms-employee?advance=NAME`, which opens that request (`portal.js` ~18075). Group notices carry no link. Mark-all-read clears only ours. | proven |
| P2-2 payment outside the system | Closed by DTC's answer (QS-5), not by code | recorded |
| P3 wording | "this was paid" line removed; "tell an HR Manager" used; cancelled request has its own sentence; the old line is gone | proven |
| P4 phone clock | `page()` now sends `next_month` from the site's date | proven |

## The brief's points
- **(2) Every HR action before Accept (proven):**
  - Refused: `set_documents`, `create_deduction`, the Payment button's method, and Deduction from Salary. All go through `_needs_acceptance` or `_refuse_if_closed`, under the row lock.
  - Not refused: a direct Payment Entry or Journal Entry (P2-1).
  - "Return" (a Journal Entry) and Expense Claim only appear once `paid_amount` is greater than 0, so they depend on a payment first.
- **(4) Notices (proven):**
  - Group notices remove the borrower before adding anyone (`_notice`). There is a test for a borrower who is also an HR Manager (c3a5b306).
  - HR Managers are told on Accept.
  - Recipients use the same company scope as in round 5.
  - P4: the portal tells our rows apart by their English wording. A user whose language is not English would lose them. Everyone is on English today.
- **(5) The lapse job (proven by code and the tests as read):**
  - It runs more than once safely: it re-reads under both locks, and a second run sends nothing (tested).
  - The days are set per company (tested with 3 days).
  - It skips requests that were answered, paid, declined or closed.
  - The boundary is right: a request is open while today ≤ approval date + days, lapses on the next day, and the last day is tested.
  - It uses the site's dates (`nowdate`).
  - One bad row is rolled back and logged, and the others still close.
  - P4: a request that has a Kind, in a company whose policy was later cleared, never lapses and stays blocked.
- **(6) The engineer's "not break-tested" items:** I found no list by that name. The "Not checked" items that matter:
  - the patch (P2-3)
  - the Payment Entry list route (P2-1)
  - a real scheduler run on a bench
  - a real browser or phone
- **(7) F4:** yes, this is a hole now (P2-2).

## P4: backlog
- `03-implementation-notes.md` still has two stale sentences: "Notification Log link opens the Desk form", and a QS-5 sentence that contradicts itself.
- The notice "accept or decline within {0} days" says "decline", but the button says "Not accepting this".

## What to delete
Nothing. HR's marking door, its notices and the company tick were removed cleanly.

## What was done well
- HR is blocked by the server (`_needs_acceptance` in every HR step), not only by hidden buttons.
- Lapsed requests are recorded as the system's doing (no person, no note). The screens tell a lapsed request apart from one the employee refused.
- The patch creates its own fields first, so it does not depend on the order hooks run in.

## Confidence
- **High:** what I read in the code; the JS tests I ran.
- **Not checked:**
  - the Python suites (the engineer's claim)
  - how many rows the patch would touch on production
  - whether HR on DTC pays from the button or from the Payment Entry list
  - ERPNext's Journal Entry handling
  - the scheduler during deploy
  - `origin/dev` freshness

**Subtract pass:** I cut a repeat of the round-5 notice-scope analysis, which is unchanged.
