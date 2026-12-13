---
slice: 176-loan-counsel-gates
artifact: 06-security-review
author: hrms-security-privacy-engineer
date: 2026-12-13
risk tier: 1 (pay deductions; a file with a signature or thumbprint)
code reviewed: branch slice/176-loan-counsel-gates, HEAD 6d7064594, `git diff origin/dev...HEAD` (29 commits)
---

# 176 Loan counsel gates: security and privacy review

## Verdict

**No Blocker. The slice may go forward to the user's decision, with one Major to accept in writing or fix.**

- **Major M1 (P2): if the server hits an unexpected error in Record payment or Confirm signed slip, Frappe writes the bank reference (UTR) and the witness name into the Error Log.** Frappe v16 records the value of every local variable in the traceback. I showed this by running Frappe's own formatter (no database write). Any System Manager can read the Error Log, for every company. The slice did not cause this. It is how Frappe behaves for every endpoint we have. But this slice sends new personal data through it. By my own rule, "personal data in a log" is a Blocker. I rank it Major because it happens only on a server error, only System Managers can read it, and every existing endpoint has the same gap, so blocking 176 alone protects nothing. **If you disagree, treat it as a Blocker.**
- Counsel's answers 1 and 2 are now enforced by structure, not by hiding a button, **for every request made through Alvora's own screens**. Six ways around the gate remain. None is new, and each is listed in §5 with what closes it.
- 12 SEC and 4 PRIV requirements: **13 met, 3 partly met, 0 not met** (table in §2).

**I wrote the requirements (01c), and I am reviewing against them (lesson 6).** Please have someone else look again at three choices that were mine: the separate reader for the scan (SEC-6), refusing the sidebar attach (SEC-7) and the UTR rule of 6 to 30 letters and digits (SEC-3). M3 below is a gap in SEC-7 that I missed when I wrote it.

**What I read and ran (this session).** Worktree `176-loan-counsel-gates`, HEAD `6d7064594`. Container `a176-bench` mounts this worktree's `alvoraa_portal` and `hrms` (checked with `docker inspect`). Frappe in the container is `012667b` (v16.35.0). Site `test_site`. I ran no test module, as asked: a video recording was using the site. Every probe I ran was read-only (GET, a POST as Guest, SELECTs, a redis read, and an in-process Python run with no database).

Labels: **code** = I read the file and line · **ran** = I ran something and read the output · **inferred** · **not checked**.

---

## 1. Threat model, re-checked against the code

1. **Who wants it, and the cheapest way.** HR under pressure types a UTR or ticks a receipt so the deduction starts (cannot be prevented, only seen). A Loan Approver or the borrower wants the signed scan (closed, SEC-6). An HR person puts the slip in the form's sidebar by habit (closed for upload, but see M3).
2. **Blast radius.** One person's pay for each mistake. The batch-wide case (every "No" row deducted at confirm) is closed: `_make_live` makes no deduction for a No row (`advance_opening.py:1296-1306`, code).
3. **What is new.** A file with a signature or thumbprint. A UTR. A witness's name. A printed paper. One power removed: the employee's accept no longer makes a deduction.
4. **How we would find out.** Refusals reach the security log. **Ran:** `logs/security.log` on a176 holds `"endpoint": "open_slip_scan", "rule": "SEC-6"` lines from today. Successful scan opens are only in the Access Log, and that row is written later (M2). A false UTR or tick is still found only by the employee, through the card and the payslip.

## 2. Requirement by requirement

| Req | Result | Mechanism in the diff | Proof |
|---|---|---|---|
| **SEC-1** No deduction until payment is recorded, at the one place deductions are made | **Met** | `_payment_proved` is checked inside `_start_deduction` (`advance_loans.py:1424-1461`). It has exactly three callers: `create_deduction` L1513, `record_payment` L1602, `release_hold` L1673 (code, by grep). `_deduct_at_accept` is gone (grep finds 0 hits). A Payment Entry counts only when submitted (`p[1] == 1`, L1421) | `test_ac1`, `test_ac2`, `test_ac3`, `test_ac4`, `test_ac4b`, `test_ac4c`, `test_ac5` (draft PE refused). Break test B1 failed as it should (04-test-evidence) |
| **SEC-2** An old loan on hold has no live deduction, from any door | **Met** | `_make_live` creates the Additional Salary only `if cint(r.get(al.O_SIGNED))` (`advance_opening.py:1297`). The link stays empty. Plain Loan EMI rows are still removed (Q-E default) | `test_ac37_ac38`, `test_q_h`, `test_ac39`, `test_ac40`; real Salary Slip test `test_ac38_a_real_salary_slip...` (qa module) |
| **SEC-3** Proof checked on the server; no other door can type it | **Met** | All 8 new fields are in `PROOF_FIELDS` (L93), which is part of `SERVER_FIELDS` (L121-123). UTR: trimmed, upper case, `isascii() and isalnum()`, 6 to 30 (L1579-1585). Witness at most 140 (L1656). Opening rows are also behind `_guard_opening` (L642) | `test_ac14`, `test_ac18_no_other_door_writes_the_proof_fields`, `test_ac55_no_other_door_writes_the_slip_fields`, `test_ac46_ac53` |
| **SEC-4** One save, one deduction, the server picks the month | **Partly met** | No commit and no catch in `_start_deduction` (code). Month from `first_open_month` (L1316). Wrapper takes no month and no `confirmed` (`hr_api.py:3128-3141`). Row lock plus `_fresh(... for_update=True)` (L1335-1342) | `test_ac20_one_transaction...`, `test_ac19_the_old_arguments_are_gone`, `test_ac26_ac27`, `test_ac21` (same connection only). **Gap:** two real connections at once are not tested (04-test-report). The lock is read in code, not run |
| **SEC-5** Release only by the right person, with complete proof, in one save | **Met** (one test gap, m1) | `_hr_checked(name, opening=True)`: company first, then own record (L1287-1305). Then `is_on_hold`, `check_borrower_active`, date, how, witness, file. Every check runs before the File insert (L1636-1662). Savepoint, plus the bytes are removed from disk on failure (L1664-1683) | `test_ac49_ac105`, `test_ac49b`, `test_ac100`, `test_ac47_ac51`, `test_ac46_ac53`, `test_ac20_a_failure_after_the_file...` (break test B6 repaired, then failed as it should) |
| **SEC-6** Scan private, judged by content, opened only by HR of the company | **Met** (M2 on its log) | File inserted with `is_private: 1`, no parent, name `generate_hash(20)+ext`. Owner set to Administrator (L1667-1675). Type judged by its first bytes, at most min(5 MB, `max_file_size`) (L1612-1633). Reader `open_slip_scan`: company, then own record, then `no-store` and `make_access_log` (L1688-1712). Frappe's `file.has_permission` refuses an unattached File the caller does not own (Frappe `file.py:1011-1048`, code). Download goes through `is_downloadable` (`file.py:914`) | `test_ac56_ac58_ac65`, `test_ac59_ac62` (8 users, plus `get_list`), `test_ac60_ac61`, `test_ac60b`, `test_ac57`, qa `test_ac61` (no-store, real headers), qa `test_ac64`. Over HTTP: test engineer saw 200 and `no-store` for HR, 403 for the borrower. **Ran (mine, Guest):** the direct URL, `download_file` and `/api/resource/File/<name>` all return **403** |
| **SEC-7** On an old loan, the sidebar is not a second way to attach | **Partly met** (M3) | One clause in `employee_documents.py:129-135`, placed before the HR early return, refuses `create`. Frappe runs this hook on every insert: `document.py:477` → `permissions.py:239` → `has_controller_permissions` L483-499 (code). So `upload_file` (`handler.py:213-224`, no `ignore_permissions` for a logged-in user), REST POST and `frappe.client.attach_file` (`client.py:393-405`) all reach it. Employee Advance has **0** Attach fields (ran: SELECT), so Frappe's own auto-attach, which skips the hook, cannot fire. **Gap:** `write` is not covered (M3) | `test_ac63` calls the hook function directly, not through a real upload. Break test B5 failed as it should |
| **SEC-8** Payment record changes only before a slip took the deduction, with fresh proof | **Met** | `_slip_took` (L1517-1521), refused through `access.refuse` "SEC-8" (L1566-1568). A change runs the full proof rules again and clears the other mode's fields (L1580-1597). An empty date or mode is refused | `test_ac34` (break test B2), `test_ac35`, `test_ac17_ac32`, qa `test_sec11` |
| **SEC-9** A leaver's final settlement takes nothing the gate would refuse | **Partly met** | `check_borrower_active(..., "payment")` L1563 and `"slip"` L1645. No Alvora code adds a Full and Final line (grep) | `test_ac99`, `test_ac100`. **Gap:** a Full and Final Statement is never built in a test. That the hrms receivable is 0 is **inferred** from `full_and_final_statement.py:348-357` |
| **SEC-10** Endpoints follow the pattern; elevated writes go down | **Met** | Five wrappers, all `methods=["POST"]` with `_limited` (`hr_api.py:3119-3155`, code). `ignore_permissions` in `advance_loans.py`: 3 (L308, L339, L1312, by grep). The File insert has none | `test_ac24`, `test_ac8` (break test B4: 4 != 3), `test_portal_security_010` CEILINGS. Refusal tests attach a handler to the real `security_logger()`. **Ran:** a176's `security.log` file holds the SEC-6 refusal lines, so the sink works there. **Ran:** GET and Guest POST to all four new or changed endpoints return 403 |
| **SEC-11** Who did what, when, with what proof, can be rebuilt | **Met** | `_write` saves the document, so Version rows are made (L1308-1313). Release adds a Comment of fixed words with how and the date, never the witness (L1684-1685). Scan opens go to the Access Log (M2) | qa `test_sec11_...version_row_naming_who`, `test_ac44` |
| **SEC-12** HR Manager can print; the slip is never stored | **Met** | `ROWS["HR Manager"]` gains `print` (`advance_access.py:66`); nobody else gets it. Company scope comes from `advance_has_permission` (L143-155). Print Format is Jinja, made at the time of the request | `test_ac70` (the HR of another company is included), `test_ac66_to_74`. **Ran:** on a176 the print made a queued Access Log row (`export_from: Employee Advance`, `file_type: PDF`). So prints are recorded too |
| **PRIV-1** Only the request itself carries the proof | **Met** | `page()` reads `SLIP_ON` and `SLIP_CONF_ON` but sends only `on_hold` and `slip_confirmed_on` (L1117-1230). The UTR, receipt date, how, witness and file are not in any card, Home or owed-list payload | `test_ac102`, `test_ac64_ac102`, `test_ac80`, `test_ac92_ac95`, with planted strings |
| **PRIV-2** The slip carries the least data | **Met** | The Print Format uses only `name`, `company`, `employee`, `employee_name`, `alvoraa_emi`, `alvoraa_interest_rate`, `alvoraa_open_left` (ran: parsed the JSON's Jinja). No bank, Aadhaar, phone or purpose | `test_ac66_to_74`; `test-slip-render.png` (real PDF route) |
| **PRIV-3** Nothing new reaches a log, an Error Log or a notice | **Partly met** (M1) | Refusals carry the rule, the request name and the user only (`access.py:71-98`). The duplicate-UTR refusal does not name the UTR or the other request (L1586-1588). **Gap:** Frappe's Error Log on a server error (M1) | qa `test_priv3_refusals_leave_the_planted_reference_out_of_every_log` (break-tested). **Ran:** grep of `logs/` and Error Log for the journey UTR and the scan URL: 0 hits from the app. The one `bench.log` hit is the test engineer's own clean-up command |
| **PRIV-4** The new data stays findable, with no copies | **Met** | `alvoraa_slip_file` points at the one File. A refused release leaves no File row and no bytes on disk (SEC-5). **Ran:** grep of the slice folder finds no employee ID pattern | `test_ac44`, `test_ac20`, `test_ac46_ac53`. The release-note counts are not written yet (US-14, human) |

### A point in the brief I must correct

The review brief said "UTR/proof fields not readable by Loan Approver or Employee". **That is not what 01c or the spec require, and it is not what the code does.** The borrower and the company's Loan Approvers **can** read the UTR, the receipt facts, the witness name and the File's internal name. They can do this on the Desk form, over REST (including a list call that asks for the field) and in the request's Version rows. All 8 fields are permlevel 0 (ran: SELECT on Custom Field). 01c §10 records this as an "acceptable simplification", my own decision of 13 Dec, and the spec matrix §8 says "Yes". What **is** true, and proven: none of these fields is in a list view, a standard filter or global search (ran: SELECT, all 0; qa `test_ac108`), none reaches the card, Home or a notice (PRIV-1), and the **scan itself** is closed to them (SEC-6). If you want the fields hidden from Loan Approvers and the borrower, that is a permlevel change, and it needs your yes.

## 3. Findings

### Major

**M1 (P2, fix before release or accept in writing). Frappe copies the UTR and the witness name into the Error Log when the server hits an unexpected error.**
- *Scenario.* An HR Manager of company A records a bank payment with UTR `X`. Inside `_start_deduction`, something the code does not expect goes wrong, for example a lock-wait timeout while another HR user holds the row (OPS-9). Frappe answers with a 500. `app.py:448-449` calls `log_error_snapshot`, which calls `log_error` with `get_traceback(with_context=True)` (`utils/error.py:68`). That formatter (`traceback_with_variables`) prints every local variable. Its block list masks only names such as `password`, `secret`, `token` and `key` (`utils/__init__.py:335-347`). So the Error Log row holds `bank_ref = 'X'`, `ref`, `fields` and, in `release_hold`, `witness` and the first part of the scan's bytes. Every System Manager of the site can read it, for every company.
- *Evidence.* **Ran:** inside `a176-bench` I raised an exception in a function shaped like `record_payment` and called Frappe's `get_traceback(with_context=True)`. Nothing was written to the database. Output: `UTR in traceback: True`, `witness in traceback: True`, with the lines `bank_ref = 'sampleutr123456'` and `witness = 'SAMPLE WITNESS'`.
- *Why Major and not Blocker.* It is not in the slice's code. It happens only on a 5xx error. The readers are System Managers. Every existing endpoint has the same gap, Aadhaar on the joiner form included (inferred: same framework path). The 04 report already named this case as not testable in process (AC-103).
- *Fix.* One fix for the whole product, not a 176 patch. Rank: configuration or customisation. For example, a small wrapper on the five HR wrappers that clears these argument names before Frappe formats the traceback, or a Frappe-level setting if one exists (not checked). Owner: `hrms-fullstack-engineer`, as a ticket. For 176 itself: **the user accepts this in writing, with a date, or asks for the fix first.**

### Minor

**M2 (P3). The record of a successful scan open is written later, and can be lost.**
- `make_access_log` puts the row in a redis queue when not in a test (Frappe `access_log.py:74-77`). The scheduler job `frappe.deferred_insert.save_to_db` (`hooks.py:232`) writes it to the database later. A successful open writes nothing to the security log (code, L1709).
- **Ran:** on a176 the scheduler is **disabled**. One Access Log row (from a slip print at 19:17) is still waiting in `insert_queue_for_Access Log`. 0 Access Log rows exist for the stored scan File. If the scheduler is off, or the redis cache restarts before the flush, the only record of who opened a signature image is lost. DPDP Rule 6(1)(c) asks for "visibility on the accessing of such personal data, through appropriate logs" (baseline, re-read 6 Dec 2026).
- **Not checked:** whether the scheduler is on for DTC, Grace or production.
- Cheapest fix: write that one Access Log row at once instead of queueing it (one line), or add one security-log line on success. **Temporary debt.** Owner: engineer.

**M3 (P3). The SEC-7 clause stops `create` but not `write`, so an HR Manager can still attach a file to an old loan in two steps.**
- *Scenario (inferred from code, not run, because a run would create records).* An HR Manager of company A uploads a private file with no parent. That is allowed: the clause looks only at a File attached to an Employee Advance. Then they send `PUT /api/resource/File/<name>` with `attached_to_doctype = Employee Advance` and `attached_to_name = <old loan>`. The ptype is `write`. The clause checks `ptype == "create"` (`employee_documents.py:132`). The HR early return gives True (L136). Frappe's own rule allows the owner to write (`file.py:1019`). `read_only` on `attached_to_*` (`file.json`) does not stop a save. Result: the borrower and the company's Loan Approvers can read that file.
- *Why Minor.* It takes a deliberate REST call from an HR Manager who already holds the paper. SEC-7 exists to stop the habit path, and that path is closed.
- Fix: refuse `write` that sets the parent to an opening row as well. That is the same clause with `ptype in ("create", "write")`, plus a check that the attachment really moved. Or accept it. Owner: engineer. **Acceptable simplification if you accept it; I recommend the one-line fix.**

**m1 (P3, test gap).** `test_ac49_ac105` meant to include HR of another company. The expression `self.w.hr2_user if False else self.w.lab_user` (`test_loan_hold_176.py:213`) always gives `lab_user`, so **release by HR of company B is never tested**. The code path is `_hr_checked`, the same one that `test_ac23` and `test_ac106` prove refuses HR of company B on Record payment. So the control is inferred to hold. Add `self.w.hrb_user` to the list.

**m2 (P3, test gap).** `test_ac63` calls `file_has_permission` directly. A test through `frappe.handler.upload_file`, or a `File` insert as HR, would prove the door and not just the function. I traced the door in Frappe source (SEC-7 row), so this is a gap in evidence, not in the control.

**m3 (P3, test gaps already named by the test engineer).** Two real connections at once (SEC-4, SEC-5) and a real Full and Final Statement build (SEC-9). Both rest on reading the code.

### Notes (P4)

- `_checked_date` puts up to 20 characters of the raw input into the refusal (`advance_loans.py:1533`), and `frappe.throw` shows it as HTML. Only the HR person who typed it sees it. Wrap it in `frappe.utils.escape_html`.
- Frappe keeps identical bytes once (`file.py:843-858`). If the same scan was also uploaded somewhere else as private, the File points at that copy's URL, and that copy's readers can open it. This is not a new exposure: they already had those bytes.
- `demo/seed_176_browser.py` resets test users' passwords on `test_site` (it is hard-coded to that site). It writes them to `/tmp` inside the container, not to the repo. Fine for a demo script. Never run it on a shared dev bench.

### The opposite check: did the slice build what it did not need?

- New public route: none. Guest is refused on all five endpoints (ran).
- A copy of personal data: none. The print is not stored. The scan is one File.
- A new export: the print is HR Manager only, and it is recorded in the Access Log (ran).
- A cache: none.
- Unneeded surface: none found. `open_slip_scan` is the cheapest door that meets D4, because no setting can narrow Frappe's download rule (01c SEC-6).

## 4. Compliance verification

| Obligation | Source and date | What the code does | Status |
|---|---|---|---|
| Counsel answer 1 (Code on Wages 2019, s.18, counsel's reading): "No 'recovery of advance' can exist until an advance has been paid." The trigger is "a bank UTR / disbursal entry, or a signed cash-receipt timestamp recorded by HR. Never approval or acceptance alone." | `00-counsel-answers-2026-12-13.md`. The user pasted counsel's answer on 13 Dec 2026. **I am not a lawyer.** I did not read the Code myself | Accept and Documents received make nothing. The only maker of a request's deduction needs Paid on plus a UTR, or the tick plus a receipt date, or a submitted Payment Entry. The month after a closed payroll moves on (`first_open_month`) | **Enforced in structure** for requests made through Alvora. Exceptions in §5 |
| Counsel answer 2 (ss.18(2)(f), 21, counsel's reading): "a fresh written acknowledgment before the first deduction", a wet signature or "a witnessed thumbprint before the first deduction is activated" | Same | A No row goes live with no deduction. Release needs the date signed, how, a witness for a thumbprint, and a real PDF, JPG or PNG. All in one save | **Enforced in structure** for No rows. **Yes rows are not covered** (counsel Q4 open) |
| Counsel's follow-up: an "Allow deduction before payment" setting, and an HR override without a signature | Same | **Not built**, as the user decided on 13 Dec. There is no `confirmed` path left (`test_ac19`) | Matches the decision |
| DPDP Rule 6(1)(b) access control; (c) logs of access | Baseline §2, re-read on a dpdpa.com mirror 6 Dec 2026 (7 days old). Phase-in about 13 May 2027 (re-checked 23 Nov) | Scan: HR of the company only. Refusals logged. Opens logged later (M2). The rest of baseline §2 is **stale (24 Aug, 111 days)**. Nothing in this review rests on it | Met, with M2 |
| Counsel answer 4: retention 5 years after full settlement | Same | Not built (out of scope, the user, 13 Dec). PRIV-4 keeps the scan findable for a later purge | Open by decision |
| Slip wording for signature (AC-114) | 03 §4 item 6 | The Hindi and English consent text is the engineer's draft | **Do not print a slip for signature on production until counsel approves the words.** If the wording is not approved, a signed slip may not be the "acknowledgment" counsel asked for. That is a legal question, not a code one |

## 5. Is the unlawful path impossible, or only hidden?

**For a request made through Alvora's screens, it is impossible.** The only code that makes a request's Loan EMI or Advance Recovery is `_start_deduction`, and it refuses without proof. I checked every other place in `alvoraa_portal` and `hrms` that makes an Additional Salary (grep):
- `advance_change.py` changes a running deduction only (it refuses with no deduction, per 01c).
- `payroll_slip.py:256` is the attendance rule engine, a different component.
- The stock hrms "Deduction from Salary" button is refused for our requests (`advance_loans.py:1952-1972`).
- `_make_live` makes one only for Yes rows.

**Still possible, so the user should know:**

| # | Path | Why it is still open | What closes it |
|---|---|---|---|
| 1 | An HR Manager makes a Loan EMI Additional Salary by hand for a held or unpaid person (01c W1) | HR Manager has stock create rights on Additional Salary. No request is linked, so no gate sees it | Pre-existing. Needs an owner. Q-G at least refuses a release that would double it |
| 2 | Rows that were deducted before this release, with no payment | No patch (OPS-4, the user's decision) | The release-day count (OPS-3), then HR decides each row |
| 3 | "Yes" rows in the import are deducted with no fresh slip | Self-declared in the file | Counsel Q4 (open) |
| 4 | HR types a false UTR or ticks a receipt that does not exist | By design: the gate is HR's word (decision (b)) | The card shows date, way and month. **Still marked "needs the user's explicit yes" in spec §18** |
| 5 | A submitted Payment Entry starts a deduction, and accounts later cancel it | No cancel hook (Q-A default) | Q-A, awaiting the user |
| 6 | Rolling the release back brings the old accept-deducts code back (01c W2) | Code rollback | Name it in the release note |

## 6. What must exist for each control to be visible (lesson 1)

- On a176: 1 released old loan with a scan (`HR-EAD-2026-00433`, made-up "A095 Company", File private, owner Administrator, no parent; ran: SELECT). SEC-6 and SEC-7 can be seen there.
- **On DTC, Grace and production: not checked.** Until OPS-3 is run, nobody knows how many accepted-but-unpaid rows or No rows exist, so "0 affected" means nothing yet.
- M2 shows up only if the scheduler is off, or redis restarts before the flush.

## 7. Worries (I cannot yet write these as actor, state, path, data)

- **An HR Manager who is also System Manager can open every company's scan.** This is the same rule as their Desk list. **Nobody has accepted it yet** (01c §10, spec §18).
- **Bulk read of UTRs.** A Loan Approver of a company could probably list every UTR of that company in one REST call (`fields=["alvoraa_pay_ref"]`). That sits inside the simplification I accepted, but it is a bulk read and not one request at a time. Not run.
- **Whether production writes the security log at all.** The sink works on a176 (ran). On dev it was 0 bytes on 19 Nov (ALV-391). Production: not checked.

## 8. Residual risk

| Risk | Kind | Accepted by, date |
|---|---|---|
| M1: UTR and witness name in the Error Log on a server error | Temporary debt (a product-wide fix) | **Needs the user's written acceptance, or the fix first** |
| M2: a scan open can go unrecorded if the scheduler is off or redis restarts | Temporary debt | Needs an owner (engineer) and the user's word |
| M3: a two-step REST re-attach by HR | Acceptable simplification if accepted. One-line fix recommended | Needs the user's word |
| The gate rests on HR's word (decision (b)) | Intentional trade-off | **Still "needs explicit yes"** in spec §18. Not accepted in these words |
| Yes rows deducted with no fresh slip | Open legal question | Unowned until counsel answers Q4 |
| The borrower and Loan Approvers read the UTR and witness on Desk and REST | Acceptable simplification | Mine, 13 Dec 2026. The user may overrule it (see the correction in §2) |
| HR plus System Manager sees every company's scan | Pre-existing scope rule | Not accepted by anyone yet |
| Hand-made deductions (path 1), and rows from before the release (path 2) | Pre-existing security debt / **dangerous until counted** | The user, at release (OPS-3) |
| Slip words not approved by counsel | Legal | Counsel, via the user. Do not print for signature until then |

## 9. What I could not check, and what I would need

- Logged-in HTTP probes as the borrower or a Loan Approver. Signing in writes Session and Activity Log rows, and the site was in use. I relied on the test engineer's HTTP run (borrower: 403 on the direct URL).
- The M3 two-step re-attach, and the M1 Error Log row on a real 5xx. Both would write records. I would need a scratch site.
- The scheduler and `security.log` on DTC, Grace and production. I would need read access that I must not use from here.

## 10. Subtract pass

I removed from my draft:
- a finding about the dialog's client-side month (fixed in round 1, P4 there);
- a finding that the clause also refuses Administrator. 01c said Administrator would be exempt, but the stricter rule is harmless, because the server's own insert has no parent;
- a CSRF finding. The Desk sends `X-Frappe-CSRF-Token` (`employee_advance_loans.js:190`), Frappe checks it for POST (`auth.py:81-97`), and the `sid` cookie is `SameSite=Lax` (`auth.py:403`). The early return when a session has no token is real, but every Desk session gets a token at boot, and a cross-site POST carries no cookie (inferred).

What is left: 1 Major, 2 Minor findings (M2, M3), 3 Minor test gaps (m1 to m3), 3 notes.

---

## Re-verification after fix round 2 (13 Dec 2026)

**Read:** worktree `176-loan-counsel-gates`, branch `slice/176-loan-counsel-gates`, HEAD `011f23ca6`, diff `8970edb66..HEAD` (5 commits). Frappe source read (files only, nothing run) in `a176-bench`, Frappe `012667b`. I ran no test and changed nothing on any stack. The Python results in 03 §11 are the engineer's; I did not re-run them.

### Three corrections to my first review, first

1. **I wrote that `test_ac70` includes "the HR of another company", and counted `hrb_user` among the 8 users of the scan test. That was wrong at the time.** `OpeningCase` (`test_advance_opening_174.py:75-94`) never set `hrb_user`. `w` is a `frappe._dict`, so the missing name read as `None`, and `hasattr` on it is always true. Round 2 fixes this: `HoldCase.setUpClass` now builds a real HR Manager of company B (`test_loan_hold_176.py:49-56`). (code)
2. **I wrote that the SEC-7 clause also refuses Administrator. It does not.** `frappe.permissions.has_permission` returns True for Administrator at `permissions.py:108`, before the controller hooks at L239. That matches 01c, so nothing needs doing. (code)
3. **I wrote that every attach door reaches the hook. One does not:** `frappe.utils.file_manager.add_attachments`. See M4 below. (code)

### The earlier findings

| Finding | Now | Evidence |
|---|---|---|
| M1 (P2) UTR and witness name in the Error Log on a 5xx | **Not met.** No change in the diff, and no written acceptance anywhere in the slice folder (grep) | Still needs the user's written acceptance or the product-wide fix |
| M2 (P3) a scan open is recorded later (queued Access Log) | **Not met.** No change | Temporary debt, needs an owner |
| M3 (P3) a second write moves a File onto an old loan | **Met for the door I named.** The clause is now `ptype in ("create", "write")` (`employee_documents.py:133`). Frappe checks `write` against the new values on save (`document.py:584`), so `PUT /api/resource/File`, `frappe.client.set_value` and Desk save all reach it | `test_ac63b` (`test_loan_gates_176.py:559-576`) goes through a real `File.save()` as HR, with a plain advance as the control. Break test B9 reported failing (engineer's run) |
| m1 test gap: HR of company B in `test_ac49_ac105` | **Met** | `test_loan_hold_176.py:220-225`, plus `assertTrue(self.w.hrb_user)` so a missing user can no longer pass quietly |
| m2 test gap: the real door, not the function | **Partly met.** `test_ac63b` uses the real save. No test goes through `upload_file` or `add_attachments` | |
| m3 test gaps: two connections, a real Full and Final | **Partly met.** `test_ac21` now covers `record_payment` on two connections; 03 §11 B10 says honestly it does not pin `_fresh`. Release on two connections and a Full and Final build: still not tested | |
| P4 raw input in the date refusal | **Not done** (`advance_loans.py:1534`). Still P4 | |

### New finding

**M4 (P3, Minor). An HR Manager can still attach a file to an old loan through `frappe.utils.file_manager.add_attachments`, and then the borrower can read it.**
- *Scenario (from code, not run, because a run writes records).* HR Manager of company A uploads a private file with no parent (allowed). Then they call `POST /api/method/frappe.utils.file_manager.add_attachments` with `doctype=Employee Advance`, `name=<old loan>`, `attachments=["<that file>"]`. The method is whitelisted (`file_manager.py:411-412`). It checks write on the Employee Advance: HR Manager has `write` (`advance_access.py:66`) and `advance_has_permission` does not look at the ptype (L143-155). It checks read on the File: the owner may read (`file.py:1020`). Then `save_url` inserts the new File with `flags.ignore_permissions = True` (`file_manager.py:126`), so `file_has_permission` never runs. The borrower can then read it, because Frappe lets anyone who can read the parent read the File (`file.py:1043-1046`).
- *Why Minor.* The same as M3: a deliberate API call by the company's own HR Manager, who already holds the paper. The habit path (the sidebar) is closed. The server's stored scan cannot be used this way: it is owned by Administrator with no parent, so HR cannot read it as a File (`file.py:1011-1048`).
- *Fix, one mechanism instead of a third clause.* Move the refusal from the permission hook to the File `validate` event, which runs even when permissions are skipped. hrms already has a File `validate` entry (`hrms/hooks.py:343`). That one check covers `add_attachments`, amend copies and every future door. The server's own insert has no parent, so it is not affected. Owner: `hrms-fullstack-engineer`. **Recommended before release; acceptable to defer if the user accepts it in writing.**
- Not checked: other whitelisted methods in erpnext or hrms that copy attachments with permissions skipped. I checked Frappe core only (`add_attachments`, `save_url`, `create_attachment_copy`, `copy_attachments_from_amended_from`, `client.attach_file`, `handler.upload_file`).

### Check 2: do any 175 or 176 security tests still rest on a missing `hrb_user`?

**No.** (code) Every module that names `hrb_user` (`test_advance_payout_175.py` L159, L175, L305, L453; `test_loan_reminders_inbox_175.py:97`; `test_loan_gates_176.py`; `test_loan_gates_176_qa.py`; `test_loan_hold_176.py`) now gets a real user:
- The 175 classes and `PayGate` inherit `NaCase`, which has always built Zubin, HR Manager of company B (`test_advance_na_095.py:40`). **So the engineer's note in 03 §11, item 2, that "the 175 tests that name `hrb_user` have the same hole", is wrong.** Those tests were sound. So is the comment at `test_loan_gates_176.py:48`. Only the `OpeningCase` classes (`HoldCase`, `QaHold`) had the hole, and round 2 closed it. The engineer's fix in `PayGate` is harmless (`fx.person` is idempotent) but was not needed.
- P4: the `hasattr(self.w, "hrb_user")` fallback at `test_loan_hold_176.py:429` can never take the other branch. Delete it.

### Check 3: the `_manual_overlap` change

- **No data exposure.** (code) It is a private helper, not whitelisted (`advance_loans.py:1864`). It is called only inside `_start_deduction` (L1471), after `_hr_checked`. Its only output is the existing refusal, with the person's name and the month, shown to the HR Manager who is releasing.
- **No bypass of counsel's hold.** (code) The hold is lifted only by `release_hold` with a complete slip. Q-G is a separate guard against taking the money twice. Round 2 lets the release go ahead when the other deduction is Alvora's own (linked to an Employee Advance, `advance_opening.py:542-557`). That is lawful.
- **One soft spot (P4, inferred).** A row counts as "by hand" only if its `ref_doctype` is not Employee Advance and no request links it (`advance_opening.py:542`). An HR Manager making an Additional Salary by hand could set `ref_doctype` themselves, and Q-G would no longer see that row. This is a deliberate act, inside open path 1 (§5: HR can already make any deduction by hand). No action for 176.
- The recurring test (`to_date >= end of month`) matches how hrms picks rows for a slip (`additional_salary.py:325-326`). (code)
- SEC-8 change (`record_payment` L1568): the first payment record is now allowed on a row whose deduction a slip already took. That branch writes the payment facts only, and makes no deduction (L1598-1603). Once a record exists, it is locked as before. **Still met.** (code)

### Check 4: the new wording

**No personal data newly shown.** (code)
- The Desk chip "Repaying · Started before Alvora" and the line "{amount} a month will come off {name}'s salary, for {n} months" (`employee_advance_loans.js:19-28`) use `alvoraa_emi`, `alvoraa_open_left` and the first name. All three were already on the same form, for the same people (the borrower, the company's Loan Approvers and its HR). The name is passed through `escape_html`.
- The card change (`portal.js:15390`) is a subtraction of two figures already in the borrower's own payload (`paid_before` has been sent since slice 174, `advance_loans.py:1211`).

### Updated verdict

**No Blocker. Same position as before, with one new Minor.**
- Open for the user's written word: **M1** (Error Log), **M2** (queued scan-open record), **M4** (`add_attachments`, one fix recommended).
- Met in round 2: M3, m1. Partly met: m2, m3.
- Residual risk table in §8: add **M4, acceptable simplification if accepted; fix recommended; needs the user's word.** No row in §8 has yet been accepted by the user with a date.

### Subtract pass

I removed a worry about the amend copy (`copy_attachments_from_amended_from`), because old loans cannot be amended outside the import page (`_guard_opening`, `advance_loans.py:642-650`). I also removed a note about drafts no longer counting for Q-G: a draft takes no money.

## M4 re-check after fix round 3

Read on branch `slice/176-loan-counsel-gates`, worktree `.claude/worktrees/176-loan-counsel-gates`, HEAD `c4ddc0994` (fix in `684df4ef9`). Read only: I ran no tests. Reviewer of a fix to my own finding; the fix itself was written by the engineer.

**Verdict: M4 met.**

| Point | Result | Label |
|---|---|---|
| The refusal | `refuse_attach_to_opening_advance` (`hrms/hrms/alvoraa_employee_documents/employee_documents.py:122-127`) throws `PermissionError` when `_on_opening_advance` (`:116-119`) is true. It is a File `validate` hook (`hrms/hrms/hooks.py:343-346`). `validate` runs on insert and save even with `ignore_permissions`, so `add_attachments` and `save_url` now meet it. | proven in code |
| The test | `test_m4_add_attachments_and_save_url_cannot_attach_a_file_to_an_old_loan` (`test_loan_gates_176.py:571-589`): HR Manager, both entry points refused, 0 Files on the old loan, plain advance as the control. The notes (§12, B14) record it failing when the check was made inert. | test read; run and break recorded by the engineer, not re-run by me |
| Confirm signed slip (`release_hold`, `advance_loans.py:1665`) | The scan File is inserted with no parent, so the helper is false. `SLIP_FILE` is a Data field (`:249`), so Frappe's Attach-field auto-link never touches it. `open_slip_scan` only reads. Not broken. | proven in code |
| Attachments to a normal advance | Helper is false when `alvoraa_opening` is 0. The test's control half shows `add_attachments` still works. | proven in code; run per notes |
| Employee-documents uploads | They attach to Employee / Employee Document; the helper checks `attached_to_doctype == "Employee Advance"` first. Not touched. | proven in code |
| File rename / move to a folder | Save runs validate, but refuses only if the file names an old loan as parent. No such files exist (per earlier checks), so no lawful move is blocked. | inferred |
| Frappe auto-link of Attach fields (`frappe/core/doctype/file/utils.py` `attach_files_to_document`, uses `db.set_value`, read in `hrlocal-bench`) | Skips validate, but needs an Attach field on Employee Advance. None in the hrms JSON or in our custom fields. A tenant field added by Customize Form was not checked. | proven for the code; tenant data not checked |

**Residual (P4, acceptable simplification).** `frappe.db.set_value` / `File.db_set` on `attached_to_name` skip validate. No whitelisted path does this: `frappe.client.set_value` and REST PUT both call `save()`, and no code in our apps writes `attached_to_*` with `db.set_value` (grep, this HEAD). Only server-side code or a System Manager console could do it. Nothing to fix now; a test grep in review is enough.

Subtract pass: nothing removed.
