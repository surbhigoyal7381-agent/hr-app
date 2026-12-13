# 176 · Loan counsel gates: senior architect review (step 5)

**Verdict: SHIP WITH FIXES.** Both of counsel's rules are now enforced by server code through one gate, and I found nothing that leaks data or deducts early. But one approved guard (Q-G) refuses releases it should allow, and tells HR to cancel a lawful deduction. That needs a small fix and one test before dev. **SHIP WITH FIXES is advice. It is not permission to push or deploy. The user decides.**

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/176-loan-counsel-gates`, branch `slice/176-loan-counsel-gates`, HEAD `6d7064594`. I ran `git fetch origin dev`: `origin/dev` = `bba61277f`, which is the merge-base of HEAD. Nothing came in. All 29 commits on the branch are slice 176's own; there are no merge commits and no other author. I read the diff (`git diff origin/dev...HEAD`, 58 files) and these files in full or in the affected parts: `advance_loans.py` (gate, record, release, reader, Home), `advance_opening.py` (`_make_live`, `_owed_rows`, `check_file`, `_assess`), `hr_api.py` wrappers, `inbox_api.py`, hrms `employee_documents.py`, `employee_advance_loans.js`, `portal.js` card block, `next-home.js`, the Old loans page JS, the Print Format JSON, `deploy/Dockerfile`, `demo/seed_176_browser.py`, the three new test modules and the cut modules. I also read the slice docs and 4 screenshots, and compared them with `prototype-v1`.

**What I ran.** The DOM suite, `node scripts/run_dom_tests.js`, in this worktree with `NODE_PATH` pointed at the shared checkout's `node_modules` (read only): **60 run, 0 not run, 0 failed, exit 0** (this matches the figure the tester and engineer gave, now seen by me at HEAD `6d7064594`, after fix round 1). I ran **no Python test**. The a176 `test_site` is busy with a video recording, as the brief said. Every Python figure below is the test engineer's (`04-test-report.md`) or the engineer's (`04-test-evidence.md`), not mine. They were measured at `bedbaa66c`. No Python file changed after that (fix round 1 changed only JS, the seed and notes; proven with `git show --stat cb0bcf427 6d7064594`).

Labels: **proven** = I read it or ran it this session · **inferred** = concluded from what I read · **not checked**.

---

## 1. Blockers

None. Nothing is P0 or P1.

## 2. Majors

### M1 · P2 · Q-G refuses a lawful release and tells HR to cancel a lawful deduction
`advance_loans.py` L1471-1476 (in `_start_deduction`, opening branch) calls `loan_amount(employee, month, last_day)` (L1859, which uses `loan_amounts` L1832). That counts **every** live `Loan EMI` or `Advance Recovery` row in that month, including rows Alvora made for another request. The user's decision (impact analysis §17, item 1) was narrower: refuse when a **manual** Loan EMI deduction overlaps.

**Failure scenario (inferred from the code; no test covers it):**
- Ravi has an old advance (Kind Advance, Signed sheet held = No), so it is held. The import's one-open-loan rule (`advance_opening.py` L841-845, `_assess`) does not stop him asking for a new loan, because `open_loans` (L539) only counts Kind Loan.
- His new loan is accepted and paid. HR records the payment, so a Loan EMI row runs Jan to Jun 2027.
- In January HR confirms the old advance's signed slip. `first_open_month` = Feb 2027, and `loan_amount` for Feb = Rs 5,300 (the new loan's EMI).
- The release is refused with: "Ravi already has a Loan EMI or Advance Recovery deduction for Feb 2027. A second one would take the money twice. Cancel or delete the other deduction, then confirm the slip."
- This is wrong. The other deduction is lawful and was made by Alvora. If HR follows the instruction, the new loan stops being recovered. If HR does not, the old advance stays held until the loan ends.

The same happens for a held old loan plus a new Alvora advance in the same month. hrms already refuses two overlapping recurring rows of the **same** component (break test B3 shows hrms speaking first). So Q-G adds value only for a one-off manual row, or a manual row of the other component.

**Smallest fix:** count only rows that no Employee Advance claims. That is the same definition `advance_opening._plain_deductions` (L536-546) already uses: `ref_doctype != "Employee Advance"`, and the row is not any request's `alvoraa_deduction`. Add one test: a held old Advance and a live Alvora loan in the same month, and the release succeeds.

**Rung:** correctness of what the business asked for (priority 3). **Owner:** `hrms-fullstack-engineer`.

## 3. Minors

### m1 · P3 · Record payment refuses the *first* record on a legacy row once a slip has taken it (differs from the spec)
`advance_loans.py` L1567-1569: `if doc.get(DEDUCTION) and _slip_took(...)` refuses. Spec §7.2 rule 5 says this applies only **"if a payment record exists"**.

**Scenario:**
- An advance was accepted under slice 175 (deducted at accept), and no payment was recorded. This is count (a) in the release-day counts.
- The next payroll submits the slip.
- HR then tries to record the payment. HR gets "the payment record can no longer be changed", but there is no record to change. A false SEC-8 refusal line goes to the security log.
- The Home row "payment is not recorded. A deduction was already made" (`hr_home_rows`, L1752-1760) can then never clear, except through a stock Payment Entry.

No money moves either way. The live exposure is small: memory says DTC and Grace had 0 advances on 13 Dec, not re-checked.

**Fix:** add `doc.get(PAID_ON) and` to the condition. One line. It also needs one test.

### m2 · P3 · The Desk chip on a released old loan says "Unpaid". The approved prototype says "Repaying · Started before Alvora". **My recommendation: fix it.**
In `prototype-v1` (the "released" Desk state), the chip reads "Repaying · Started before Alvora". The bar reads "Signed slip confirmed on 14 Dec 2026. The hold is lifted. ₹3,000 a month will come off Harpal's salary, Jan to Jun 2027."

What was built (`browser/07-desk-released-bar.jpg`, proven by looking at it): the chip is the stock **"Unpaid"**, and the bar reads only "Signed slip confirmed on 13 Dec 2026. Signed on 13 Dec 2026." with no amount or months. The user did not agree to this difference, so it is a prototype-parity finding (memory: build it as drawn).

"Unpaid" next to a running deduction reads as a fault to the HR person who just confirmed the slip, in their first week. **Fix:** in `employee_advance_loans.js` near L24, `else if (frm.doc.alvoraa_open_state === "Live" && frm.doc.alvoraa_deduction) frm.page.set_indicator(__("Repaying · Started before Alvora"), "blue");` plus the amount line in the bar. That chip line also corrects signed-Yes old loans, which have shown "Unpaid" since slice 174, so name that in the commit. Cost: about 3 lines and one DOM assertion.

### m3 · P3 · The one real two-connection test was cut and not replaced (AC-21, AC-48, OPS-9 untested)
`test_advance_payout_175.test_ac8_a_second_connection_that_waited_does_not_make_a_second_deduction` (on `origin/dev`, L149-177) ran a second real connection in a thread. It was the only test that could fail if `_fresh`'s locking re-read were removed. It was cut with the tick-deducts behaviour, and no equivalent was written for `record_payment` or `release_hold`. The test report lists AC-21, AC-48 and OPS-9 as untested.

By reading, the code is safe:
- `_hr_checked` takes `for_update` (L1293).
- `_fresh` now re-reads the proof fields under the lock (L1338-1339).
- `_start_deduction` calls `_fresh` again and refuses "already exists" (L1434-1446).

At worst, a second click gets Frappe's "modified after you opened it" refusal (inferred). **Fix:** port the old thread harness (about 25 lines) to `record_payment`, and break-test it by removing `PROOF_FIELDS` and `DEDUCTION` from `_fresh`.

### m4 · P3 · A released old loan whose deduction HR cancels has no way back
`release_deduction` (L1816) clears the link on cancel. After that:
- `is_on_hold` is False, because `SLIP_ON` is set.
- `release_hold` refuses "not on hold".
- `create_deduction` refuses old rows (`_hr_checked` with `opening=False`, L1297).
- ALV-659's change refuses rows with no deduction.

Nothing is over-deducted; the employee simply stops paying, silently. Signed-Yes old rows have had the same dead end since slice 174 (inferred). **Track it** (owner `hrms-business-analyst` for the rule). Do not fix it in this slice.

### m5 · P3 · The Access Log row for a scan open is written later, by the scheduler
This is the test engineer's open item 5, and I agree with it. `make_access_log` queues the row, and the scheduler flushes it. On a tenant whose scheduler is off, there is no row until it runs. **Release step:** confirm the scheduler is on for DTC and Grace (not checked by me). No code change.

### m6 · P3 · Test-strength gaps (no defect found behind them)
- `test_loan_gates_176.test_ac18` accepts *any* `ValidationError` or `PermissionError`, and skips `PAID_ON` on purpose (the value is unchanged). For `la_user` and `sm_user` the refusal may come from role rights, not from `SERVER_FIELDS`. The old fields are still pinned properly: `test_advance_payout_175_qa.test_ac23_*` passes Administrator through and was break-tested (B-Q4). The 8 new fields have no test that switches permissions off and asserts "filled in by the system". `test_ac55` has the same shape for old rows, where the old-row edit guard probably speaks first (inferred).
- No test proves that a draft slip, a cancelled slip, or another employee's slip does **not** move `first_open_month`. The ALV-625 test that did the equivalent was cut. The code filters `docstatus: 1` and `employee` (L1318), so I am confident in the code (proven by reading), but not in the test.

### Nits (P4)
- The Desk field "First deduction month" (`alvoraa_open_first`) still shows the import month on a released loan, although the deduction started in `first_open_month`.
- `hr_home_rows`'s held-batch count (L1790) includes the HR Manager's own held loan. It shows a count only, no name.
- The duplicate-UTR check (L1588) can be beaten by two *different* requests saved in the same second. It needs a race; a person would notice.
- "Open signed slip" calls `window.open` after an async fetch, so a strict pop-up blocker may stop it (inferred; nobody clicked it in a browser, because the test report opened the scan over HTTP).
- "It is then taken back in one go from your next salary" is read by an employee paid on 2 Dec as December's salary, but D1 starts in January. That is later, not earlier, so it is lawful. These are the user's words; I note it only.
- The Dockerfile comment says the layer is late "so it does not invalidate the layers above". True, but it means `apt-get update` runs on every build. DevOps already wrote this down (07 §5.1), so there is nothing to do.

---

## 4. AC verification (by story; the spec has 117 ACs, and I walked the money and permission ones line by line)

| AC group | Verdict | Evidence |
|---|---|---|
| US-1 accept and tick deduct nothing (AC-1 to 8) | **met** | `_deduct_at_accept` is deleted. `accept_request` (L936-947) and `set_documents` (L1352-1368) make no Additional Salary (proven by reading). CEILINGS is 3 (B4 break test). |
| US-2 proof (AC-9 to 18) | **met** | `record_payment` L1576-1594: UTR trimmed, upper-cased, 6 to 30 letters and digits; cash needs the tick and a date. B1 break test. |
| US-15 duplicate UTR per company (AC-117) | **met** | L1588, company-scoped. Tested in both directions (QA, break-tested). |
| AC-21 / AC-48 two connections | **partial** | Safe by reading (m3). No test. |
| US-3 first open month (AC-25 to 31) | **met** | `first_open_month` L1316-1324. Tests ac25 to ac28 use relative dates (proven: `jan()` = next month from `nowdate()`). |
| US-4 change until a slip took it (AC-32 to 36) | **met for changes; differs on a first record** | m1. |
| US-5 hold (AC-37 to 43) | **met** | `_make_live` (`advance_opening.py` L1296-1308) makes no row when signed = 0. QA real-slip test AC-38. AC-41 chip and bar shown in `browser/06`. |
| US-6 release (AC-44 to 55) | **partial** | Gate, one save and the leaver step are met. **Q-G misfires (M1).** AC-48 untested (m3). |
| US-7 scan (AC-56 to 65) | **met** | Private, unattached, owner Administrator (L1667-1671). Direct read refused for 8 personas (`test_ac59_ac62`). Reader checks company and not-the-borrower (L1693-1698). hrms clause before the HR early return (B5 break test). |
| US-8 slip (AC-66 to 74) | **met, with AC-114 open** | Print Format JSON read. Real PDF with an embedded Lohit font (test report picture). **Counsel must approve the Hindi and English before any real print.** |
| US-9 card (AC-75 to 84) | **met; AC-84 inferred** | `_payout` L1117-1143. Legacy row: status "Deducted" or "Repaying" sends it to the paid-out branch, so the card never says "Nothing is taken" (AC-82, proven by reading `portal.js` L15541 and L15585). Payload 1.17 to 1.46 KB, measured by the tester. No "before" reading was taken. |
| US-10 Desk and Home (AC-85 to 95) | **met, except m2** | Released-loan chip and bar differ from the prototype. |
| US-11 import preview (AC-96 to 97) | **met** | Unit tests. The page has no DOM test, and "last null" was fixed without one (temporary debt, the engineer's note). |
| US-12 leaver (AC-98 to 101) | **met** | `check_borrower_active` steps `payment` and `slip`. AC-101 F&F is inferred (no `paid_amount` written). |
| US-13 no proof to the borrower (AC-102 to 108) | **met** | `page()` field list L1168-1172 has no proof field. Planted-string tests. REST visibility to readers was accepted by 01c §10. |
| US-14 release safety (AC-109 to 116) | **not built by design** | Human steps. The user runs the counts. |

## 5. NFR verification

| Budget (`nfr-budget.md`) | Measured or reasoned | Result |
|---|---|---|
| Whitelisted API p95 ≤ 500 ms | Card 38 to 74 ms warm, Home rows 6 queries (tester, a176, one call; not a p95) | pass, with a thin sample |
| Phone surface ≤ 2.5 s on 3G | Card payload ≤ 1.5 KB (tester) | pass (inferred) |
| Query count the same for 20 people as for 1,000 | `hr_home_rows`: 3 fixed `get_all` + `_payments_of` + 1 batch query, no loop of queries. `first_open_month`: 1 query plus a bounded Python loop (proven by reading) | pass |
| Scope stays in the database | `hr_home_rows` ships request names into `_payments_of` as `IN (...)`. This is the 175 pattern, bounded by open requests | acceptable; not new |

| Dimension | Impact analysis said | What the code shows |
|---|---|---|
| Performance | neutral | **neutral** (agrees). The slip-window query is gone; held-batch and payment queries were added. |
| Security | improves, one residual | **improves** (agrees). One gate, a 4-to-3 drop in `ignore_permissions`, the scan readable only through the reader. The residual (HR's own word) was accepted. |
| Reliability | improves | **improves, with two small holes**: the m1 dead end and the m4 dead end. Transaction boundaries are right: no commit or catch in the gate, and `release_hold` removes the bytes on failure. |
| Scalability | neutral | **neutral** (agrees). |
| Maintainability | improves | **improves** (agrees). About 120 lines of `confirmed`, `needs_confirm`, `how` and savepoint code are deleted; there is one month rule. |
| Data integrity | improves, one new risk | **improves, but Q-G can push HR toward cancelling a lawful row (M1)**. The analysis did not foresee this. |
| Compliance / privacy | improves | **improves** (agrees). |

## 5b. Compliance verification (spec §17.2)

| Obligation | Mechanism | Test | Verdict |
|---|---|---|---|
| No recovery before payment (counsel 1) | `_payment_proved` inside `_start_deduction` (L1410-1416, L1447-1449). This is the only Alvora path to an Additional Salary for a request. Grep of every `"Additional Salary"` creator in `alvoraa_portal` and Alvora's hrms modules: `advance_loans.py` L1479, `advance_opening.py` L951 (Loss and Incentive only) and L1298 (signed rows only), `payroll_slip.py` L256 (engine component). The stock hrms "Deduction from Salary" needs `paid_amount`, which only a Payment Entry sets, and is removed from the form (`employee_advance_loans.js` L12-13, L102-103) | `test_ac4` (B1 break test), `test_ac38` real slip | **discharged** for new rows. Legacy rows depend on the release-day counts (human). |
| Fresh acknowledgment before an old loan's first deduction (counsel 2) | `_make_live` skips the row when signed = 0; `release_hold` needs date, how, witness for a thumbprint, and a scan | `test_ac37_ac38`, `test_ac44`, QA AC-38 | **discharged**, except that "Yes" in the file skips the hold (decision (c), open with counsel Q4). |
| Access control and log on the scan (DPDP s.8(5)) | Owner Administrator, unattached; reader with Access Log and no-store | `test_ac59_ac62`, `test_ac60_ac61`, QA no-store and Access Log (break-tested) | **discharged**. The log row is deferred (m5). |
| Accuracy (s.8(3)) | The signed slip is the check | as above | **discharged** |
| Retention, 50% cap | none | none | **not in scope** (the user's decision) |

## 6. What to delete

- **Nothing large.** The slice deletes more than it adds in the gate area. `_deduct_at_accept`, `_first_month`, `_month_start`, `needs_confirm`, `confirmed`, `how`, `slip_dialog` and `tick` are all gone (proven).
- **Narrow, do not delete, Q-G** (M1). For the same-component case it repeats hrms's own overlap check. It is worth keeping only for one-off or other-component manual rows.
- `page()` still sends `this_month` and `this_month_on`, which no client reads after the wording change (engineer's note §9). Delete them, with the two test lines that read them, when someone next touches `page()`. P4, no hurry.

## 7. What was done well

- **One gate, by deletion.** The early deduction was removed by deleting the accept path and its savepoint, not by adding a flag. Every remaining caller goes through `_start_deduction`, and the gate is the first refusal there.
- **The scan's protection is Frappe's own rule, not new code.** An unattached private File owned by Administrator means nobody else can read the direct URL, with no hook and no custom route. The hrms clause sits **before** the HR early return, where it actually works. The impact analysis caught that this order matters (§0.2).
- **The B6 break test was caught failing to fail, then repaired** (it reused identical bytes, so nothing new was written). That is the habit that makes a green test mean something.
- **`_fresh` was extended to the new proof fields.** The engineer foresaw this in the impact analysis (§0.6) instead of finding it in production.
- **The legacy-row card wording** (AC-82). The card does not promise "nothing is taken" on rows where something already is.

## 8. Confidence

- **Proven by me:** the code paths named above, the caller greps, the absence of incoming commits, the DOM suite result, the screenshot comparison for the on-hold and released Desk states and two card states.
- **Not checked by me:** every Python test result (not run; site busy). `bench migrate` syncing the Print Format on a non-developer site (DevOps's open item; inferred yes from Frappe's module sync). hrms `test_employee_documents` (the tester's run printed nothing; `test_ac63` covers the clause). A real image build with the font line. Real tenant data: the counts (a) to (d), and whether any employee today holds both an old held row and another live Alvora deduction (this decides how soon M1 would bite).
- **The M1 scenario is inferred from code.** No test reproduces it. The fix's own test will either prove it or show I misread `loan_amounts`.

**Must know before dev (only M1 holds the verdict):** none. M1 is a code fix, not a question.
**Should know:** does the user want m2 (the chip and bar) in this slice? I recommend yes, because it is prototype parity.

## Subtract pass

I removed two draft findings after checking them:
- "The PAID_ON/PAID_BY guard lost its test in the cut." It did not: `test_advance_payout_175_qa.test_ac23_*` still pins it.
- "The legacy card says Nothing is taken." It does not: the status word routes it to the paid-out branch.

I also merged three test-strength notes into m6.

---

## Re-review after fix round 2 (13 Dec 2026)

**Verdict: SHIP WITH FIXES.** M1 is fixed, and so are all four minors I asked for. Nothing new blocks the slice. One new P3 needs the user's yes: the old-loan list row on the employee card changed from the plan length she approved in slice 174 ("for 10 months") to the months left ("for 5 months"). There are also two P4 corrections to the notes and the test comments. **This is advice. It is not permission to push. The user decides.**

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/176-loan-counsel-gates`, branch `slice/176-loan-counsel-gates`. I read the round-2 diff from `8970edb66` to `011f23ca6` (9 files), plus the parts of `advance_loans.py`, `advance_opening.py`, `portal.js` and the test bases it now depends on. During my review `2c8c968a7` (the security re-verification, which touches only `06-security-review.md`) landed on the branch. `origin/dev` = `bba61277f` is still an ancestor, so nothing came in from dev. There are no merge commits.

**What I ran.** I ran one module on the a176 stack. First I checked that `a176-bench` mounts this worktree and that no `run-tests` was running. Then I ran `bench --site test_site run-tests --module alvoraa_portal.tests.test_loan_hold_176`, and the result was **Ran 30 tests, OK, exit 0** (proven). That matches the engineer's "30 OK". I captured only the tail of the output, so I saw the count, not every test name. The module holds the M1 test, the HR-of-company-B test and the months test. I did not run the other six modules the engineer lists, so their figures are the engineer's (**not checked**). I also did not re-run the DOM suite or any break test.

### Status of my findings

| Finding | Status | Evidence |
|---|---|---|
| **M1** Q-G refused lawful releases | **fixed** (proven by reading and by the run above) | `advance_loans.py` L1471 now calls `_manual_overlap` (L1864-1878). That reuses `advance_opening._plain_deductions` (L536-566), which drops rows with `ref_doctype = Employee Advance` and rows any request claims as `alvoraa_deduction`. The month test (recurring: `from_date <= end` and `to_date >= end`; one-off: `payroll_date` in the month) is the same rule as `loan_amounts`, i.e. what the slip takes. New test `test_q_g_a_deduction_alvora_made_for_another_request_does_not_stop_the_release`; the by-hand test L262 is unchanged and still asserts Alvora's own sentence. |
| **m1** first record refused after a slip | **fixed** (proven by reading) | L1568 now reads `doc.get(PAID_ON) and doc.get(DEDUCTION) and _slip_took(...)`. With a deduction already present, the first record only writes the proof fields (L1608-1612). It makes no second row. The test also checks that the lock applies once a record exists. |
| **m2** "Unpaid" chip, no amount on the bar | **fixed, with one wording difference** (proven by reading) | `employee_advance_loans.js` L26-28: "Repaying · Started before Alvora" in blue when the row is submitted, Live and has a deduction. The bar (L20) adds the amount and the months, but not "Jan to Jun" as the prototype has; the notes say so. Three DOM assertions. |
| **m3** two-connection test | **partly fixed; acceptable** (see Q4 below) | `test_ac21_a_second_connection_that_waited_makes_no_second_deduction` proves the outcome. It does not pin `_fresh`. |
| **m4**, **m5** | track / release step, as before | not in scope for this round |
| **m6** test strength | **fixed** (proven by reading) | `test_ac18b` calls `guard_server_fields` directly for each proof field. The draft, cancelled and other-person slip test is new. |
| **P4** `this_month` / `this_month_on` | **not done, rightly** | `test_advance_na_095` still reads `this_month`. |

### Q2 · The months fix, case by case (proven by reading `_opening_row` L517-533, `page()` L1206-1216, `advance_change.py` L371-374)

- **A normal 174 old loan.** `months` = paid before + left, so `months - paid_before` = `alvoraa_open_left`. That matches the slip, the Additional Salary span (`_start_deduction` L1485) and the card's released line (portal.js L15622). It is correct.
- **An ALV-659 changed old loan.** The card uses `h.changed`, so the list row keeps `h.months` (the whole plan), as before. On the Desk bar, the change writes `alvoraa_open_left = plan["months"]` (`advance_change.py` L374), so the bar shows the new schedule's months. Both are consistent with what ALV-659 built.
- **A new 176 loan.** It is not `opening`, so the list row still shows `h.months` (the plan, which is also the months left at the start). The Desk bar sits inside the old-loan block only. Nothing changed for it.
- **Other display readers of the months.** I grepped `portal.js` for `.months`. The "X of Y paid" bar (L15599-15613) uses the total plan with the total paid, which is consistent. `advNextEnd` (L15491) is for new requests. Nothing else reads `alvoraa_months` in the Desk JS. I found no other place that shows the plan as months left.

**New n1 · P3 · The card's old-loan list row no longer matches the screen the user approved in slice 174.** `portal.js` L15390 now shows months left. The slice 174 prototype (v1 and v2, L238-239) and `174/01b-ux-design.md` L45 show "₹5,500 a month for 10 months · Still to pay back: ₹27,500". That is 10 months in the plan with 5 paid. The engineer changed the 174 test on purpose. The new figure agrees with the slip and the deduction, which is a fair reason. But slice 174 is live on main, and memory says any change to an approved design needs her yes. Note that both figures stay fixed over time: a month later the row still says "for 5 months" while "Still to pay back" goes down. **Decision needed (the user):** keep months left (my recommendation, because it matches the slip she will sign), or go back to the plan length. This does not change the verdict.

### Q3 · Regressions (proven by reading)

- `_manual_overlap` ignores a recurring row with no `to_date`. `loan_amounts` (SQL `to_date >= end` on NULL) and the slip ignore it too, so there is no gap.
- `_plain_deductions` uses `get_all` with no permission check, inside an HR-gated path. It runs 3 small queries for one employee. That is fine.
- There is no test for the one-off (non-recurring) manual row branch of `_manual_overlap`. That is the case where Q-G adds the most over hrms's own overlap check. **P4** test gap; the code reads right.
- `record_payment`: no new path can make a second deduction. A first record on a legacy row only writes fields. The second call is refused by SEC-8.
- The hrms clause `ptype in ("create", "write")` is still one clause, before the HR early return. I found nothing broken.
- Desk bar: when `alvoraa_open_left` is 1 it reads "for 1 months". **P4**.

### Q4 · B10 (`_fresh` break test does not fail): acceptable

I traced it. `_hr_checked` makes a plain `exists()` read (it starts the snapshot) **before** the `for_update` lock wait. So the waiting connection's `get_doc` returns the old `modified`. `doc.save()` then refuses with Frappe's timestamp check, which re-reads `modified` under lock (**inferred** from the code order and the engineer's B10 result). The test proves the outcome that matters: one deduction, and the first record stands. The docstring says plainly that it does not pin `_fresh`. Label: **intentional trade-off**. `_fresh` is a second line of defence. P4, no action.

### Q5 · "The 175 tests read `w.hrb_user` as None": **denied** (proven by reading)

The world is a `frappe._dict` (`fixtures_095.py` L125), so a missing key does read as None. But `test_advance_payout_175.PayoutCase` extends `test_advance_na_095.NaCase`. `NaCase.setUpClass` (L40) builds `w.hrb, w.hrb_user = fx.person("Zubin", w.b, "hrb", ("Employee", "HR Manager"))`. So **every 175 test that names `hrb_user` gets a real HR Manager of company B.** There is no hole there.

The hole was real only for `test_loan_hold_176.HoldCase`, which extends `test_advance_opening_174.OpeningCase` (L75-85, no `hrb`). The fix there is right.

In `test_loan_gates_176.PayGate`, which is also a `PayoutCase`, the added `setUpClass` duplicates NaCase's line, and its comment ("The shared world has no hrb_user") is false. **P4:** delete those 4 lines, or correct the comment. Also correct `03-implementation-notes.md` §11 item 2, so the wrong claim cannot be quoted later.

### Subtract pass

I removed a draft note about the stock hrms "Deduction from Salary" row, which Q-G does not count. That button is removed from the form, and the row needs a Payment Entry, so I could not write a real failure scenario. I also dropped a repeat of m4.
