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

---

## Re-review after fix round 2 (11 Dec 2026)

**Verdict: BLOCK (provisional P1).** The five review fixes are in and correct on read. But **SEC-4 is still only partly met**: the confirm dialog no longer shows amounts, yet the same Loan Approver can open each Sent row in Desk or over REST and read its monthly amount and months left. If the user accepts that in writing, this becomes SHIP WITH FIXES.

`BLOCK` is advice. The user decides.

**Where I looked:** worktree `.claude/worktrees/174-loan-opening-balance`, branch `slice/174-loan-opening-balance`, HEAD `067070e42`. Diff `git diff b22a77279..067070e42`: 7 files, 2 commits (`6a87c65c2`, `067070e42`), both by `surbhigoyal7381-agent`, no merge commits. Screenshot `05-la-confirm-see-the-rows.png` read.

**What I ran:** `scripts/check_api_paths.py --max 0` → OK (proven). `node scripts/run_dom_tests.js` **hung for over 38 minutes with no output and I stopped it**, so the "55 run, 0 failed" figure is **not verified**. I ran no Python test (it writes to `test_site`). Every Python figure in 03 "Fix round 2" (60 + 17 + ... OK) is the engineer's, **not verified** by me.

### New finding

**R1 (Major, provisional P1) — SEC-4: the hidden total can still be worked out, through Desk or REST instead of the dialog.**
- *Inputs:* a one-row correction batch (or any batch) is Sent. A Loan Approver of that company is asked to confirm it.
- *What happens:* they open the Employee Advance in Desk, or call `frappe.client.get`. The row rule lets them read it: `advance_access.py:136-138` (`Sent` and company in their approver companies) and `_waiting_batch_allows` (`advance_access.py:151`). The full document comes back, including `alvoraa_emi`, `alvoraa_open_left` and `advance_amount`. These fields carry no permission level (`_ro`, `advance_loans.py:148-154`, and the field list at `:190-200`). For one row, the total is one multiplication. For 412 rows, the Report view lists both columns.
- *Proof that the read is real:* `test_sec3_a_sent_row_is_read_by_the_maker_and_loan_approvers...` (`test_advance_opening_174_qa.py:93-101`) asserts that `la` reads a Sent row by `client_get` and `getdoc`. That this returns the two figures is **inferred** (permlevel-0 fields in a full document). I did not run it.
- *Why it matters:* the user chose D-A because "otherwise the second-person check can be copied, and it is the one guard on the money". Decision 2 closed one door. This is the same exposure through a second door. The conflict sits on rung 3: correctness of the control the business asked for.
- *Why not a one-line fix:* the confirm does `doc.submit()` on the Employee Advance **without** `ignore_permissions` (`advance_opening.py:786-793`). So the Sent-row read and submit right is what lets the confirm work. Taking it away breaks the confirm.
- *Options:*
  - (a) **Recommended.** In `_make_live`, set `doc.flags.ignore_permissions = True` before that submit. Every confirm check has already run by then (role, not the importer, not the borrower, locked re-sum). Then drop the Sent/approver branch from `advance_query_conditions` and `_waiting_batch_allows`. Change the QA SEC-3 Sent-row test to expect `{"hr"}` only. This adds one `ignore_permissions` and narrows who sees Sent rows. That is a SEC-3 change, so it needs `hrms-security-privacy-engineer` and the user's yes.
  - (b) Accept in writing that SEC-4 holds on the Old loans page only, and that a confirmer who opens Desk can work out the total.
- *Owner:* the user decides. `hrms-security-privacy-engineer` owns the SEC-3 change. `hrms-fullstack-engineer` builds it.
- *Risk if it waits:* the first live batch is DTC's go-live import. A one-row correction batch is the easiest case.

### Earlier findings, re-checked

| Item | Status | Evidence |
|---|---|---|
| M1 leavers | **Met for old loans** (proven, read) | `_opening_row` counts a month only if it is over **and** starts on or before the relieving date (`advance_loans.py:442-444`). `_owed_rows` joins Employee and passes `relieved` for status Left only (`advance_opening.py:808-818`). Test `test_m1_...` (`test_advance_opening_174.py:731-746`) asserts 16,500 for the leaver and 11,000 for the person still working. The engineer's break run showed it failing on the old code (`11000.0 != 16500`); I did not re-run it. Two leftovers, **P3**, below. |
| m1 runbook | **Met** | 03 "Runbook addition". Docs only. |
| m2 two-company batch | **Met** (proven, read) | `_my_and_waiting` now reads every row of a batch that has one of the approver's companies (`advance_opening.py:614-617`). So the guard at `:641` can now fire. The blocked card holds batch, state, sender and sent-on only: no count, no amount, no rows (`:642-645`). The rows are refused for a blocked batch (`:657`). `confirm_batch` gives the same sentence (`:691-692`). |
| m3 Desk wording | **Met** | `employee_advance_loans.js:14`, which is the user's decision 3 word for word. |
| m4 failed-confirm text | **Met** (proven, read) | `_make_live` gives a plain sentence with the ID, name and batch (`advance_opening.py:796-798`). The exception text goes to `technical`, which reaches `log_error` only (`:717`). `test_m4_...` (`:917-935`) asserts that "xyz" is not in the reply and is in the Error Log. |
| m5 lock time | Unchanged. Go-live note. | Not re-measured. |
| **SEC-4** | **Partial** | Dialog: **met**. `confirm_view` rows carry `id`, `name` and `kind` only (`advance_opening.py:663`), and the JS shows the kind only (`old_loans_and_advances.js:323`). `test_ac_25` (`test_advance_opening_174.py:450-463`) asserts exact keys and no figure strings. The screenshot shows name, ID and kind only (proven, viewed). The batch log never shows the total (`:92-117`). **Desk/REST: not met**, see R1. |
| **SEC-11** | **Met** | `test_sec11_...` (`test_advance_opening_174.py:596-605`) turns off `frappe.in_test` for the confirm only. It asserts a Version row on every row it makes live, with `alvoraa_open_state` in the change data. The earlier saves ran with `in_test` on, so they wrote no Version row. That means the asserted rows come from the confirm (inferred). The engineer reports the test failing without the switch; I have not seen that run. |

### M1 leftovers (P3, ship tracked)
- **The same list uses two rules.** The owed list also shows 095 loans (`Kind = Loan`, `advance_opening.py:813`). Those go through `_loan_row` (`advance_loans.py:423-424`), which still ignores the relieving date. Scenario: a leaver with a 095 loan is still shown as paying after leaving, next to an old loan that is correct. This was already true before the slice, but HR now reads both rows on one F&F screen. Fix: the same `relieved` condition in `_loan_row`, one line. That widens the scope to 095, so it needs the user's yes.
- **A leaver's row still drops off the list when the deduction's end date passes** (`ad.to_date >= today`, `advance_opening.py:813`). Scenario: relieved 15 Feb, deduction ends 31 Mar, F&F done on 5 Apr → the row has gone, and ₹5,500 is never seen. This matters only if F&F comes after the deduction's last month. Fix if wanted: keep Left employees' rows while `owed > 0`.

### The two trade-offs the engineer recorded
- **(a) Error Log holds the exception text of a failed confirm.** **Acceptable, intentional trade-off (P4).** It is what the user asked for ("logs the technical error server-side only"). Error Log is a System Manager screen. System Manager can already read the same person's Additional Salary. The text is capped at 300 characters (`advance_opening.py:798`). One follow-up: `06-security-review.md` §3 still says `log_error` gets "the exception type only". That sentence is now wrong and should be corrected. I have **not checked** how long this site keeps Error Log rows (Log Settings).
- **(b) Relieved on the 1st counts as paid for that month.** **Acceptable simplification (P4), inferred.** It follows the rule that a slip is made for the relieving month, and an Additional Salary is not prorated. It is wrong only when no final slip is run for that month, for example a held F&F. In that case the error is one EMI, and the F&F checklist should say to check it.

### What to delete
Nothing. The fix round adds no new structure. The `technical` attribute on `_Refuse` is the smallest way to keep the text out of the reply.

### What was done well
- The blocked card says one plain sentence and leaks nothing: no count, no total, no rows.
- `test_ac_25` now asserts the exact key set, not the absence of one string. That is the right shape: it fails on any new figure.
- The SEC-11 test switches `in_test` off only around the confirm, so the Version rows it finds can only come from the confirm.

### Confidence
Proven by read: every file:line above. Not verified: every Python test result, and the DOM suite (my run hung and I stopped it). Inferred: that `client.get` returns the EMI and months-left values to a Loan Approver. A bench call as `la` would settle it.

**Subtract pass:** I dropped a nit about `str_to_user("")` on a blank sent-on date. It is harmless.

---

## Re-review after fix round 3 (11 Dec 2026)

**Verdict: SHIP.** SEC-4 is now met, and the two leaver fixes are in and tested. One small doc slip is left (P4). `SHIP` means it can go to the user for the push decision. It is not permission to push.

**Where I looked.** Worktree `.claude/worktrees/174-loan-opening-balance`, branch `slice/174-loan-opening-balance`, HEAD `ecc02a998`, rebased on `origin/dev` `76b40563e` (I checked that it is an ancestor). Code diff `573ea9772..HEAD`. Stack `a174-bench`, which mounts this worktree's `alvoraa_portal` (checked with `docker inspect`), site `test_site`.

**Code that came in from `dev`.** The `portal.js` and `portal_correction_test.js` changes in this range are commit `76b40563e` (ALV-653, the clean-month banner, same git user). They came in through the rebase. They are not slice code, and nothing in slice 174 depends on them. I read them. They change one sentence and add its DOM test.

**What I ran.**
- `test_advance_opening_174_qa`: **18 tests, OK** (proven: I ran it).
- `test_advance_opening_174`: **62 tests, OK, 206 s** (proven: I ran it). This module confirms batches as `la` (`confirm()` defaults to `la_user`, `test_advance_opening_174.py:134-136`). So it also proves the Loan Approver can still make a batch live now that the approver cannot open the rows.
- The DOM suite (55/0) and the 095 modules: **not re-run** by me, as the brief said. Those figures are the engineer's.

### Item by item

| Item | Status | Evidence |
|---|---|---|
| SEC-4: a Loan Approver cannot read a Draft or Sent row | **Met** (proven: read and ran) | Both rules now allow the maker only. The list rule is `advance_access.py:134`. The one-record rule `_waiting_batch_allows` is `:139-140`. The approver branch is gone. Test `test_sec3_a_sent_row_is_read_by_its_maker_only_...` checks all 12 fixture users through 5 doors (has_permission, get_list, client.get, get_count, getdoc). Only `hr` can read. `test_sec4_what_a_loan_approver_is_refused_would_have_carried_the_figures` shows the row really holds emi 2000 and 5 months left: the maker reads them, and `la` is refused by client.get, check_permission, getdoc and get_list. That test could have failed. The engineer says it failed on the old `advance_access.py`; I did not repeat that break run. |
| SEC-4: `ignore_permissions` only after every check | **Met** (proven: read) | `confirm_batch` runs these checks in order, and each one returns before any write: approver role (`_approver_scope`), batch found and in scope, every company covered, not the maker, not in the batch, the one-hour lock, a whole-number total, a locking re-read that the batch is still Sent, and the total matches. Then `_make_live` re-checks the first month, the components, `_assess` and the plain deductions. Only after all of that does it set `doc.flags.ignore_permissions = True` and submit (`advance_opening.py:793`). If anything fails, it rolls back (`:715`, `:724`). The confirm screen reads rows through `_select`, which is `frappe.qb` and checks no permissions (`:194-204`). So the confirm screen still works under the tighter rule. The 62-test run shows that. |
| 095 loans, leavers | **Met** (proven: read and ran) | In `_loan_row` (`advance_loans.py:424-427`), a month counts as paid only if it is over and it starts on or before the relieving date. That is the same rule old loans use. Test `test_m1_a_095_loan_of_a_leaver_...` expects 16,500 for the leaver and 11,000 for someone still working. |
| A leaver stays on the list | **Met** (proven: read and ran) | `_owed_rows` now also keeps rows past `to_date` when the employee has Left (`advance_opening.py:814-815`). It then drops a past-end row once nothing is owed (`:823-824`). Test `test_m1_a_leaver_who_still_owes_stays_...` expects the leaver at 5,500 and a finished person still working to be gone. Inferred: the extra rows read are bounded by Left employees who have a loan, so no scale concern. |
| 06 §3 correction | **Met, one slip (P4)** | The Error Log sentence is now accurate, and it records the user's acceptance. **P4:** the same paragraph still says "Six `ignore_permissions` in the new module". There are now **seven** (proven, grep: lines 24 docstring, 68, 597, 769, 774, 784, 793). The docstring at line 24 also says they are raised "only in `confirm_batch`", but line 597 is in `delete_draft`. That was true before round 3 too. Fix: update the count and the docstring. Docs only. |
| Trade-off: a System Manager + HR Manager who did not make the batch cannot read its Draft/Sent rows | **Acceptable simplification, P3** | Proven, read: the rule is owner-only, and only `Administrator` gets past it (`advance_access.py:123`). This is **not new in round 3**: before round 3, such a user could read the rows only if they were also a Loan Approver. Inferred risk: if the maker leaves, nobody can see or delete their Draft except Administrator (`delete_draft` is owner-only). The trade-off is in 03 "Left as is". It is **not** in the user's 11 Dec decision list. So it needs one written line of acceptance, with an owner, before release. It does not block. |

**Subtract pass.** Round 3 removed code (`_waiting_batch_allows` dropped from 9 lines to 1, and the approver branch went from the list rule). It added nothing beyond the three approved items. I have nothing to delete. I removed nothing from this section.

**Open:** P4 doc count and docstring; P3 written acceptance of the owner-only trade-off. No P0, P1 or P2.
