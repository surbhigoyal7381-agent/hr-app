# Slice 174 — senior architect review (step 5)

**Verdict: SHIP WITH FIXES.** The money path is sound: all-or-nothing confirm, locking, the one-open-loan rule, plain-deduction removal and the slip/report agreement hold on read. One P2 needs a written decision before release: the owed list, which the slice names as the F&F control, keeps counting months as "paid" after a person has left.

`SHIP WITH FIXES` means ready to present for a decision once the fixes below are done or accepted in writing. It is not permission to deploy.

**Where I looked:** worktree `.claude/worktrees/174-loan-opening-balance`, branch `slice/174-loan-opening-balance`, HEAD `2d26e3f1e`, merge-base = `origin/dev` `9bca6f694`. Diff `git diff origin/dev...HEAD` has 27 files. 12 commits, all by `surbhigoyal7381-agent`, **no merge commits**. Frappe source read inside container `a174-bench` (v16.35.0), read only.

**What I ran:** the DOM suite only (`node scripts/run_dom_tests.js`; its result is at the end of this file). **I did not run any Python test.** The brief allowed no bench command that changes anything, and a test run writes to `test_site`. Every Python pass/fail figure below is the engineer's or the test engineer's, and I have **not verified** it.

**Seen while reviewing:** `docs/slices/174-loan-opening-balance/07-devops-inputs.md` shows as modified and uncommitted in this worktree. It is not mine. It is probably the DevOps step running alongside, but I have not checked that. I did not touch it.

---

## Blockers
None found.

## Majors

**M1 (P2) — After a person leaves, the owed list and the card treat each month that ends as "paid", though no slip deducted it.** `advance_loans.py:432-443` (`_opening_row`): `over = sum(1 for i in range(left) if get_last_day(add_months(from_date, i)) < today)`. `advance_opening.py:796-813` (`_owed_rows`) uses the same working.
- *Scenario:* E1 has an old loan, Jan–May 2027, ₹5,500 a month. E1 is relieved on 15 Feb. No March slip is made. On 10 Apr, HR checks the owed list before F&F, as AC-67 and the go-live notes tell them to.
- *What happens:* the list shows "8 of 10 paid, owes ₹11,000". The true balance is ₹16,500. On 1 Jun the row leaves the list and the card says "Fully paid". The company under-recovers by one EMI for every month between leaving and F&F.
- *Why it matters:* AC-67 makes this list the only F&F guard. G6 was kept out of the slice, and F&F gets no receivable because `paid_amount` is 0. AC-38's rule ("a month counts when it is over") was written for people still on payroll. 095 loans behave the same way today, but the new list is the first screen that tells HR to rely on the figure at F&F.
- *Status:* **proven** by reading the code. Not run.
- *Decision needed:* a business rule. The owner is `hrms-business-analyst`, and the call is the user's.
- *Options:*
  - (a) **Recommended.** For an employee whose status is Left, count only the months that end on or before `relieving_date`. One `if` in `_opening_row`, and the relieving date read in `_owed_rows`. Add one test.
  - (b) Accept in writing, and add "subtract months after the relieving date" to the F&F checklist.
- *Risk if it waits:* low in the first week, because the first deduction month is Jan 2027. From the first leaver onward, every F&F is under-recovered.

## Minors

**m1 (P3) — Cancelling an old row's deduction leaves a row nobody can mend in the app.**
- *Scenario:* someone cancels the Additional Salary (AS) linked to a Live opening row. The O-3 runbook's own first step does exactly this. The `release_deduction` hook (`advance_loans.py:1305-1313`) then clears `alvoraa_deduction`.
- *What happens:* `_opening_row` falls back to `owed = emi × left` and `closed = False` for good. The card says "Repaying, still to pay back ₹27,500" with nothing deducted. The row leaves the owed list, because that list is an inner join on a submitted AS. For a Loan, the row blocks every future import for that person (`_assess`, `advance_opening.py:367-373`). It also blocks every new 095 loan (`open_loans`). The 095 way back, Create deduction, is closed to opening rows (`_hr_checked`, diff +1149).
- *Status:* **proven** by read. Whether an HR Manager holds cancel on Additional Salary is **not checked**.
- *Fix:* make the O-3 runbook say "cancel the Employee Advance in the same sitting", and keep it Administrator-only. No code needed.

**m2 (P3) — The confirm screen shows a two-company batch to a Loan Approver of one company, with that company's half of the count and monthly total.**
- *Where:* `advance_opening.py:612-615` reads only rows whose `company` is in `approver`. So the guard at line 639 (`{r.company} - set(approver)`) can never fire: it is dead code.
- *Scenario:* a batch holds 3 people from company A and 2 from company B. A Loan Approver of A only sees "3 old loans", with A's monthly total, and a Confirm button. Pressing it gets "not found, or not one you can confirm".
- *Why it matters:* there is no leak, because A's rows are theirs to see. But the screen offers a confirm that cannot succeed, under a wrong count. The fix round 1 note says "confirm_view shows only batches the caller may see", and that is not true for this case.
- *Smallest fix:* in `confirm_view`, decide which batches to drop from a non-locking read of all companies in each batch. Or drop any batch whose `owner` rows carry a company outside `approver`.
- *Tests:* the Q `test_sec4` tests cover `confirm_batch` only.

**m3 (P3) — The Desk form tells HR to do something they cannot do.**
- *Where:* `employee_advance_loans.js` (diff +14) says "To correct them, cancel this record and have a second person confirm a new one."
- *Why it matters:* under the approved O-3 answer, no app role holds cancel. Only Administrator, on a ticket. The text is the prototype's, but O-3 came after it.
- *Fix:* "To correct them, ask your system administrator; a second person then confirms a new one." This is a wording change, so it needs the user's yes (prototype parity).

**m4 (P3) — When a confirm fails, the confirmer reads raw Frappe exception text.**
- *Where:* `advance_opening.py:789-790` puts `str(exc)[:200]` into the reason.
- *Why it matters:* the user's 11 Dec message rule says no internal text. An hrms overlap or validation message can carry internal names.
- *Who is affected:* only an entitled Loan Approver sees it. Nothing is logged, because `log_error` holds only the exception type.
- *Fix:* keep `str(exc)` only for `frappe.ValidationError`. Otherwise use the generic sentence.

**m5 (P3) — Confirm holds row locks for about 19 s at 500 rows.** The engineer measured this, and I have **not re-measured** it. For 1,000 rows the engineer **inferred** about 40 s; nobody measured it.
- *What is locked:* `_assess(lock=True)` locks Employee, Salary Structure Assignment, Salary Slip, Employee Advance and Additional Salary rows for every person in the batch.
- *Why it matters:* any HR edit or slip submit for those people waits. MariaDB's default lock wait is 50 s, so at 1,000 rows such a wait could fail.
- *Status:* `innodb_lock_wait_timeout` and the gunicorn timeout on DTC are **not checked**.
- *Fix:* a go-live note — "confirm outside the payroll run". No code.

**Nits:** `confirm_view` and `_batch_log` look up a user name once per batch or log line (small N). Confirm screen shot 04 shows "Sent by …, 2026-12-11 18:41:06" where the prototype shows "sent 3:40 pm".

**D-A, a note and not a finding:** "See the rows" returns each row's EMI and months left. The rows come 15 a page, so a confirmer can add up the batch total. AC-25 is met as written; it only bans a total key. Typing the total is a speed bump, not a hard check. This is inferred from the payload shape (`advance_opening.py:657-659`).

---

## ALV-647 flake ("report Summary reachable by HR User", `test_advance_qa_095`)

**Inferred: this slice does not make it worse.** I have not run it.

- The door is `frappe.desk.query_report.run` on Employee Advance Summary (`test_advance_qa_095.py:733`). The diff changes nothing about Report permissions or that report.
- For a user with no companies, such as HR User, `advance_query_conditions` still returns `1=0` before the new code runs (`advance_access.py:131-132`).
- The 174 modules sort before `qa_095`, so they run before it in a full run. Both 174 `tearDownClass` methods strip the roles and User Permissions they added, then call `clear_cache` and commit. Neither touches HR User.
- The flake was also seen before this slice.
- Note: in the 174 docs, ALV-647 is the "HR User reads Additional Salary" exposure. That may not be the same ticket as this flaky test, so check the ticket number.

## AC verification (by code read; test results are others', not re-run)

| AC | Result | Evidence |
|---|---|---|
| 1–13, 15 | met | `_read_file`, `_parse`, `_assess`, `check_file` 445-515; zip-size guard; formula guard; slip-covered rule (O-5) |
| 14, 52 | not adopted | user decision 11 Dec |
| 16–20 | met | `_save_draft` (in-process flag), `_own_waiting` (owner, scope, state, under lock), `delete_draft` (permanent, the plain rows untouched) |
| 21–27 | met | `confirm_batch` 674-705: importer, in-batch, every company, 3-an-hour lock, wrong total with no figure; no total key for a batch that is not yours. The m2 display gap is separate |
| 28–34 | met | one transaction with no commit; the locking re-read decides; plain rows cancelled or deleted **before** the new AS (overlap-safe); listed rows compared with the rows now present; rollback on any failure (QA break test reported) |
| 35, 54, 56 | met | `_refuse_if_closed` (SEC-7), `_guard_opening`, `refuse_delete` |
| 36 | partial | the engineer's 19.1 s at 500 rows, against the approved 60 s; 1,000 rows not measured |
| 37–43 | met | `_opening_row`, `page` filter, `_status_word`, `open_loans`, `counted_advances`; `get_requests_history` filter. Frappe wraps `not in` in IFNULL, so pre-existing NULL rows stay visible (**proven**: `frappe/database/query.py:690-708`, v16.35.0) |
| 44 | not checked | phone at 390 px |
| 45, 47, 48, 50 | met, except M1 for leavers | `owed_today`, `_totals_view` (small groups joined) |
| 46 | met | it is a Page, not a Report, so there is no export |
| 49 | partial | only the loan feed was compared (test report) |
| 51, 53, 55, 57, 58 | met | flags are not fields; audit rows hold fixed words and counts |
| 60 | partial | `after_migrate` twice on the test site; not on a DTC copy |
| 61–65, 67 | release gates | not run; the F&F figure in 67 is affected by M1 |
| 66 | gap | `06` is not written yet |
| 68 | inferred met | inside `qa_095` |

**The three 095 doors** (impact analysis §92): `decline_request` refuses an opening row. `lapse_unanswered` filters `OPENING: 0`; this matters, because the null `DECIDED_ON` would otherwise match `<` through IFNULL. `_locked` returns not found. **Proven** by read.

**ALV-644:** not applied to opening rows. The picked month is the first month for both kinds (`_make_live` 775-776), as AC-29 says.

**Slip and report agreement:** `loan_amounts` counts recurring rows of both components with the same conditions as the slip. **Proven** by read; the test engineer ran a real slip.

## NFR

| Budget | Finding | Pass/fail |
|---|---|---|
| API p95 ≤ 500 ms | Check 7.3 s and Confirm 19.1 s at 500 rows (engineer's numbers); a slice-specific exception was approved (60 s) | pass against the approved gate; m5 lock window |
| Query count flat | set-based reads, then per-row writes in Confirm (unavoidable: one AS and one submit each) | pass (read) |
| Scope stays in the database | `isin(ids)` of up to 1,000 file IDs: the input itself, capped at 1,000 | acceptable |

**Seven dimensions — the impact analysis's claim, then mine:**

| Dimension | Impact analysis | My finding |
|---|---|---|
| Performance | neutral | agree, with the m5 lock window |
| Security | improves | agree |
| Reliability | improves | agree; m1 is a stuck state on a rare path |
| Scalability | neutral | agree |
| Maintainability | down (095 taught the marker in about 12 places) | agree; held to one `is_opening` reader |
| Data integrity | improves | **partly**: M1, the owed figure after a person leaves |
| Compliance / privacy | improves | agree; audit rows hold counts and fixed words |

## Compliance

| Obligation | Mechanism | Test | Status |
|---|---|---|---|
| Accuracy (DPDP s.8(3)) | two people; the balance rule; the employee sees the card | `test_ac_5`, `test_ac_21`–`test_ac_24` (not re-run) | discharged; M1 is a later accuracy gap |
| Access control and logs | row rule plus `has_permission`; Access Log rows | `test_sec3_*`, `test_ac_57_58` | discharged; REST over real HTTP not run |
| No notice at go-live (PRIV-3) | `decide_advance` skipped | `test_ac_31` | discharged |
| Personal data kept out of logs | `log_error` holds the type only; `WHY` words | QA error-log test | discharged |

## What to delete

- The dead guard at `advance_opening.py:639`. Fix it (m2), or delete it.
- Nothing else. The zip guard (SEC-8), small-group joining (PRIV-2), "not in this file" (in the prototype), the batch log (the user's requirement) and the two timestamps (shown on screen) are each traced to a requirement.

## Done well

- Batch state sits on the rows: no new DocType, job or app.
- A flag, not a field, opens the door to opening rows. Nothing that arrives over HTTP can set it.
- Plain deductions are removed **before** the new AS is made, inside one transaction. That avoids the hrms overlap refusal.
- Refusals that must leave a record return a value instead of throwing, so their audit row is committed.
- Blocked-loan messages name the record. The one-sentence reply for a missing or foreign batch stops anyone probing batch ids.

## Confidence

- Code paths: **proven** by read, unless marked otherwise.
- Python test counts and the timings: **not verified**. Others reported them, and running them was outside the brief.
- **Not checked:** DTC's live roles; whether HR Manager holds cancel on Additional Salary; DTC's lock-wait and gunicorn timeouts; the phone layout.
- **To close these I would need:** a run of the two 174 modules and `qa_095` on `a174-bench`, and a read-only look at a DTC copy.

**Subtract pass:** I removed a draft finding about per-batch user-name lookups being N+1. The numbers are tiny, so it is now a Nit. I removed nothing else.

---

**DOM run (reviewer, 11 Dec 2026, worktree 174 at HEAD 2d26e3f1e):** `node scripts/run_dom_tests.js` gave "DOM tests: 55 run, 0 not run, 0 failed". This matches the test report. **Proven.**
