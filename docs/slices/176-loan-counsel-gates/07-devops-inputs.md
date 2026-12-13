# 176 loan counsel gates - DevOps inputs

## §1 Brief (13 Dec 2026) - read: worktree 176, SHA 7d31e061a (origin/dev), files only. No bench, dev or production touched.

**Red flag first (P1): this changes when pay is deducted. Rows already on production, accepted with a deduction but unpaid, would be in the unlawful state counsel described. Count them before release.**

**What it adds to run (labels in brackets)**
- Deduction at payment: `accept_request` calls `_deduct_at_accept` today (advance_loans.py line 914) [proven, read]. `record_payment` today *refuses* unless a deduction already exists (line ~1522) [proven]. So the order flips: move the deduction call into `record_payment`, same request, same savepoint idea. No new hook, job or queue [inference]. "Payroll closed, so next month" is one date rule inside that call; the existing salary-month logic in `create_deduction` should be reused, not copied [not checked in detail].
- Signed slip: a Frappe Print Format on Employee Advance, opened from Desk. PDF is made by wkhtmltopdf inside the web request [proven: compose file mentions it]. One slip per click is trivial. **Do not build "print 412 at once" as one request**: a single combined PDF of 412 pages in a web worker risks a timeout and blocks the worker. Cheapest rung: HR prints in batches (Desk list, select up to about 50, Print), or one HTML page with 412 slips printed from the browser, which costs the server nothing. Needs one timed test on the local bench before choosing [not measured].
- Pending-acknowledgment state and the "signed slip received" tick: new fields plus a change to the import and release step. No job.

**Run cost (estimate):** near zero. A few hundred rows, one-off. One print is a second or two of one worker. No new container, volume, app or dependency.

**Existing live rows (not checked, command for you, read-only, for production, to be run by you)**
Count advances and loans that are submitted, accepted, have a deduction, and no Payment Entry or payment date. I did not read the payment field names (they are constants in advance_loans.py), so the engineer must give the exact query. Shape: list `tabEmployee Advance` where `docstatus=1`, accepted = 1, deduction link not empty, payment date empty, per company. DTC and Grace had 0 submitted advances on 13 Dec [from your brief, not re-checked]. Loans are different: they start only after HR ticks documents, so loans are unlikely to be affected [inference].
- If the count is 0 on release day: no patch, no data change. Say "0 on <date>, <time>" in the release note.
- If above 0: do not auto-cancel deductions in a migrate. Give HR the list and let them decide row by row (one-way step, needs your word).

**Imported "No" rows from slice 174:** are any already on production? [not checked]. Same query by the opening flag, with signed = No. If rows exist they are being deducted now with no signature, which counsel said is not acceptable. Ask: does 174 have a live import yet, or only the code?

**Red flags**
| Risk | Level |
|---|---|
| Pending rows on production deducted since 12 Dec: count before release; a release-day count is **needed** | P1 |
| Deduction made at payment: a failed save must not leave a payment record without a deduction, or a deduction without a payment (one transaction) | P1 |
| Double click on Record payment: guards exist ("payment already exists", line ~1527) [proven] but the new deduction step needs its own "already exists" check | P1 |
| 412 PDFs in one request | P2 |
| Counsel's override and "allow before payment" setting: do not build (contradict answers 1 and 2) | Recommend |
| Retention and the 50% cap: out of scope here | FYI |

**Rollout:** local, dev, main, each on your word. Migrate adds fields; no nginx change, no new env setting. Rollback: redeploy previous tag [lesson 20: confirm the tag exists in the package]. Rows written by the new code (pending state) would stay; the old code would ignore the new fields and deduct, so a rollback after rows are in needs a hand check.

**Subtract pass:** removed a batch PDF job and a reminder job. Nothing else.

| ID | Recommendation | Decision |
|---|---|---|
| OPS-1 | Move the deduction into `record_payment`; no new hook or job | |
| OPS-2 | Slip = Print Format; batch printing by HR, no 412-page server PDF; time one print locally first | |
| OPS-3 | Read-only count on production before release (rows with deduction and no payment; imported No rows), written in the release note | |
| OPS-4 | If the count is above 0, no automatic fix in migrate; HR decides per row | |
