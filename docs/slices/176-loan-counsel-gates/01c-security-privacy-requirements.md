---
slice: 176-loan-counsel-gates
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-13
status: draft, for the business analyst
risk tier: 1 (when pay is deducted; who may open a signed paper)
---

# 176 Loan counsel gates: security and privacy requirements

**Bad news first.**
1. **The scan cannot be limited to HR with the File hook we have.** Frappe lets anyone who can read the Employee Advance open a private file attached to it. So the borrower and the company's Loan Approvers could open the signed slip. Our own File hook is never asked when a file is downloaded. **Proven** in Frappe source (details in SEC-6). D4 needs a small reader of its own.
2. **No role can print an Employee Advance today.** `ROWS` gives no `print` right to anybody (`advance_access.py:62-69`, proven). The slip cannot be printed until HR Manager gets that one right (SEC-12).
3. **The cheapest way round the new hold is to type "Yes" in the import file.** "Signed sheet held" comes from the file, and nobody checks it (`advance_opening.py:943`, proven). Counsel's Q4 is open. Until counsel answers, this is a named residual risk, not a control.

**Same author warning (lesson 6).** I wrote these requirements, and the same agent role reviews them at `06`. Someone else should check three choices that are mine, not the brief's: the reader endpoint for the scan (SEC-6), refusing the sidebar attach on old loans (SEC-7), and the bounds on the bank reference (SEC-3).

**What I read (proven, this session).** Worktree `176-loan-counsel-gates`, branch `slice/176-loan-counsel-gates`, HEAD `9c82a23e5`. The branch is 2 commits behind `origin/dev` (`669ec2296`). Both of those commits are ALV-659 and change 10 lines of `advance_loans.py`. **I did not read those 10 lines.**
- Slice docs: `00-counsel-answers-2026-12-13.md`; `01-product-brief.md` and `01b-ux-design.md`, both with "The user's decision"; `07-devops-inputs.md` §1-2; the prototype text (extracted, not clicked). Slice 174 and 175 `01c` and `06`.
- Code:
  - `advance_loans.py`: constants and `SERVER_FIELDS` (L60-130), guards (L600-760), accept (L864-940), `_payout` (L1104-1120), the HR steps, `_start_deduction`, `create_deduction` and `record_payment` (L1262-1554), `hr_home_rows`, `release_deduction`, `_refuse_if_closed` and the stock-button wrappers (L1557-1795).
  - `advance_opening.py`: L935-960 and `_make_live` (L1250-1322).
  - `advance_change.py`: whole module, by section.
  - `advance_access.py`: L48-175.
  - `hrms/alvoraa_hr_core/access.py`: `security_logger`, `log_refusal`, `refuse`, `is_own_record`.
  - `hooks.py`: File and Employee Advance entries. `expense_evidence.file_query_conditions`. `employee_documents.file_has_permission`.
  - hrms `full_and_final_statement.py` L185-357 and `salary_detail.json` (vendored in the repo). `test_portal_security_010.CEILINGS`.
- Frappe source, commit `012667b`, read in the running container `alv659-bench` (read only, nothing changed): `core/doctype/file/file.py` L914-915 and L1011-1080, `core/doctype/file/utils.py` L452-466, `utils/response.py` L294-306, `permissions.py` L483-500, `hooks.py` L129, L147.

**Not checked:** any running site; DTC, Grace or production data and roles (I must not touch production); whether DTC has imported any "No" rows or holds accepted unpaid advances (DevOps OPS-3 is the count); Custom DocPerm on DTC and Grace; Frappe's `max_file_size` on each site.

Labels: **proven** = read in code this session (file:line) · **run** = I ran it and read the output · **inferred** · **not checked** · `[ASSUMPTION]`.

---

## 1. Threat model in four lines

1. **Who wants it, cheapest way.**
   - An HR person under pressure to recover money ticks "signed receipt held" or types any bank reference, so the deduction starts.
   - Or they confirm a hold with a photo of a blank or unsigned slip.
   - Or they type "Yes" in the import so no hold is made.
   - A borrower who is also HR does any of this on their own loan.
   - A Loan Approver or the borrower opens the signed scan through the Frappe file link.
2. **Blast radius of one mistake.** In the normal case, one person's pay. **Every "No" row of a batch** if the hold rule is missing from the confirm step (about 495 people at DTC). **Every new accept** if the gate is in the endpoint and not in the one place that makes deductions.
3. **What this makes possible that was not possible before.**
   - A new proof fact that turns a deduction on: bank reference, receipt tick, signed slip.
   - The first file in this product that carries **a signature or a thumbprint image** tied to a debt.
   - A printed paper with a name and a balance.
   - On the good side, it takes away a power: the employee's accept no longer creates a deduction under their own session.
4. **How would we find out.**
   - Refusals go to the security log through `access.refuse` (`access.py:96-98`, proven). In slice 175 the log was written on the a175 stack (run by me on 12 Dec). On DTC, Grace or production: not checked.
   - Changes are kept as Version rows through `_write` (`advance_loans.py:1280-1285`, proven).
   - A false receipt tick or a fake signature is found only when the employee sees the deduction and complains. Many DTC shop-floor staff have no login (counsel's words; not re-checked). So in practice the payslip is the alarm. **That is the detection gap.** It is named in §9.

## 2. Data inventory

"Readers of the request" means what `advance_has_permission` allows today: the borrower, HR Managers of the company, and Loan Approvers of the company (`advance_access.py:110-155`, proven). The analyst must not read "HR only" into a field that sits on the request.

| Item | Where | Class | Purpose | Retention | Who may see it |
|---|---|---|---|---|---|
| Bank reference (UTR) | new server field on Employee Advance | Confidential, pay | Proof that a bank payment happened, so the deduction may start | Same as the request. Counsel's rule (13 Dec, answer 4): "5 years after the loan or advance is fully settled". **Purge is out of scope** (the user, 13 Dec). No purge job exists for Employee Advance (175 `06`) | Readers of the request, on Desk and REST. **Never** on the employee card or any other payload (PRIV-1) |
| Signed cash receipt held (tick) and receipt date | new server fields | Confidential, pay | Proof of a cash payment ("signed cash-receipt timestamp", counsel 13 Dec) | Same | Same as the UTR. The paper receipt stays with HR |
| Signed on, How signed (Signature / Thumbprint), Witness name | new server fields on the old-loan row | Confidential. The witness name is **a third person's name** | Proof of the fresh acknowledgment before the first deduction (counsel 13 Dec, answer 2) | Same | Readers of the request. Not on the card except "HR confirmed your signed slip on {date}" |
| **Signed slip scan or photo** | private File, stored by the server | **The most sensitive item here:** a signature or a thumbprint image, a name and a debt | Evidence in a dispute or an audit | Same as the request. The request must point at it, so a later purge finds it (PRIV-4) | **Only HR Managers of that company** (D4), not the borrower, on any door (SEC-6) |
| On-hold state | derived or stored, the engineer's choice | Confidential, pay | Says "shown, not deducted" | Same | Readers of the request; the card says "On hold" |
| Printed slip (PDF or print view) | made in the request, **never stored** | Confidential: name, employee ID, loan figures | Paper for the signature | Not kept on the server | HR Manager prints it. The employee holds the paper |
| Paid on, Paid by (existing, slice 175) | unchanged | Confidential, pay | Now also part of the gate | Same | Unchanged (175 PRIV-4) |

**Data that must not be collected:** the bank account number, Aadhaar, phone or address, on the slip or in any new field. Counsel did not ask for them and the gate does not need them.

## 3. Who may do what, and who must NOT

| Action | Allowed | Must NOT, on any door |
|---|---|---|
| Record payment, and change it (D2) | HR Manager of the request's company who is not the borrower (`_hr_checked`, L1262-1277, proven) | The borrower, even if HR. HR of another company. A Loan Approver (they have Desk `write`, `ROWS` L66). A System Manager without HR Manager. Anyone, once a submitted salary slip has taken the deduction |
| Start a deduction (any request) | The system only, inside `_start_deduction`, after a recorded payment (SEC-1) or a released hold (SEC-5) | The employee's accept. The Documents received tick. Create deduction before payment. Any `confirmed` or month value sent by the browser |
| Print the slip | HR Manager of the company (SEC-12) | The employee and Loan Approvers: no `print` right is given to them |
| Confirm a signed slip (release the hold) | HR Manager of the row's company, not the borrower, borrower still Active | The borrower-HR. A Loan Approver. HR of another company. System Manager alone. Anyone, for a leaver |
| **Open the scan** | **HR Manager of that company, not the borrower (D4).** Administrator | **The borrower** (they keep the paper). Loan Approvers. Line managers. HR of another company. System Manager alone. Guest. Note: an HR Manager who is also System Manager gets every company, the same as their Desk list (`access.py:249-250`, per 175 `06`) |
| See the UTR or the witness name | Readers of the request, on Desk or REST | Anyone else. Never in a card, Home row, notice, log line or Error Log |

## 4. Obligations engaged

| Obligation | What it means here | Source, date |
|---|---|---|
| **Code on Wages 2019, s.18** (counsel's reading): "No 'recovery of advance' can exist until an advance has been paid." The trigger is "actual payment confirmation: a bank UTR / disbursal entry, or a signed cash-receipt timestamp recorded by HR. Never approval or acceptance alone." If payroll closes first, "the deduction moves to the next wage cycle" | SEC-1, SEC-3, SEC-4 | Counsel's answer, pasted by the user 13 Dec 2026 (`00-counsel-answers`). **I am not a lawyer. I did not re-read the Code myself.** Counsel's answer is the source |
| **Code on Wages 2019, ss.18(2)(f), 21** (counsel's reading): old loans need "a fresh written acknowledgment before the first deduction", a wet signature or "a witnessed thumbprint before the first deduction is activated" | SEC-2, SEC-5, SEC-6 | Same |
| Counsel's follow-up: an "Allow deduction before payment" setting and an "HR override without a signature" | **Not built.** They contradict counsel's answers 1 and 2. The user confirmed this on 13 Dec (brief §5 and decision) | Same |
| DPDP Act s.8(5); Rule 6(1)(b) access control, (c) "visibility on the accessing of such personal data, through appropriate logs" | SEC-6 (scan views logged), SEC-10 | Baseline §2, re-read on a dpdpa.com mirror 6 Dec 2026 (under 90 days). Phase-in of ss.3-17 about **13 May 2027** (baseline, re-checked 23 Nov 2026). The rest of baseline §2 is **stale (24 Aug)**. Nothing here rests on it |
| DPDP s.8(3), accuracy when data is used for a decision about the person | The signed slip is the accuracy check on an old balance | 174 `01c` §4, read on dpdpa.com 11 Dec 2026 |
| Counsel 13 Dec, answer 4: retention 5 years after full settlement | Recorded, **not built** (out of scope, the user, 13 Dec). PRIV-4 keeps the new data findable for when it is built | `00-counsel-answers` |

## 5. Abuse cases

| # | Who, doing what | Answered by |
|---|---|---|
| A-1 | **HR ticks "receipt held" or types a made-up UTR** for money never paid, so the deduction starts | **Cannot be prevented, only made visible.** The tick is HR's word by design (brief §12). SEC-3 refuses junk and empty proof. SEC-11 records who and when. PRIV-1 puts the date, way and month on the employee's card. Residual risk in §9 |
| A-2 | **HR releases a hold without a real signature**: a photo of a blank slip, or an invented witness | Same nature as A-1. SEC-5 needs a date, how signed, a witness for a thumbprint and a real image file. SEC-6 keeps the file as evidence that HR Managers can audit. SEC-11 records who did it |
| A-3 | **Borrower-HR acts on their own request**: records their own payment, releases their own hold, opens their own scan, or changes their own record | SEC-1 / SEC-5 / SEC-6 / SEC-8: `_hr_checked`'s own-record refusal (L1274-1276), or the same check in the new release step |
| A-4 | **The payment record changes after a slip took the deduction (D2)**, or is cleared, or bank is switched to cash with no new proof, by the dialog, REST, `set_value` or Data Import | SEC-8 (refused after a slip; new proof each time), SEC-3 (server fields on every door) |
| A-5 | **A leaver's final settlement takes a gated amount**: an unpaid advance, or an old loan on hold | SEC-9 |
| A-6 | **The importer types "Yes"** so a row is not held | Not answered by a control. Counsel Q4 is open (§9) |
| A-7 | **The employee's own tap** still makes a deduction under their session | SEC-1: the accept no longer calls `_start_deduction`. The `how == "accept"` elevated insert (L1466-1469) goes, and the ceiling in `test_portal_security_010` drops from 4 to 3 (SEC-10) |
| A-8 | **A Loan Approver or the borrower downloads the scan** from the file link, the File list, a Version row or the "Attached" comment | SEC-6, SEC-7 |
| A-9 | **Double click, or two HR users** recording the same payment or releasing the same hold | SEC-4, SEC-5 |
| A-10 | **A door nobody told us about** makes the deduction: Create deduction, ALV-659 "change monthly amount", the old-loan confirm, the stock "Deduction from Salary" button | SEC-1 (the gate lives in `_start_deduction`), SEC-2 (`_make_live`). ALV-659 already refuses a request with no running deduction (`advance_change.py:143-144`, proven). The stock button is refused for our requests (`advance_loans.py:1788-1792`, proven) |

## 6. Requirements

"Opening row" = slice 174's old loan (`alvoraa_opening`). "On hold" = an opening row whose "Signed sheet held" is No and whose signed slip is not yet confirmed. **Every gate below is in server code.** A screen that hides a button is never the control.

### Security

**SEC-1 · No deduction until a payment is recorded, enforced where deductions are made.**
- The check sits inside `_start_deduction` (L1375), the one function that makes a request's Additional Salary. So every caller gets it: Create deduction, Record payment, and any later caller. A check placed only in the endpoints does not count.
- For a request that is not an opening row, a payment is recorded only when one of these is true:
  - Paid on is set, and either Paid by is Bank transfer with a UTR, or Paid by is Cash with the receipt tick and receipt date; or
  - a **submitted** Payment Entry (docstatus 1) refers to the request. A draft or cancelled one does not count. See Q-A.
- `accept_request` no longer calls `_deduct_at_accept`. The Documents received tick no longer calls `_start_deduction`.
- A 175 row recorded with no proof (Paid on and Paid by, but no UTR or receipt) fails the check if its deduction ever has to be made again. That is the fail-closed reading. The release-day count (OPS-3) finds such rows.

*Test:*
- Accept an advance, and accept a loan in a company that names no documents: no Additional Salary.
- Tick Documents received: no Additional Salary.
- Create deduction before any payment: refused, and no Additional Salary.
- Record payment with proof: exactly one Additional Salary.
- A draft Payment Entry referring to the request, then Create deduction: refused.
- **Break test:** remove the check from `_start_deduction`. The Create-deduction test must fail. Restore it.

**SEC-2 · An old loan on hold has no live deduction, from any door.**
- At confirm, `_make_live` (`advance_opening.py:1250`) makes **no** Additional Salary for a row marked No. The row still goes Live, so it shows in the ledger. Its deduction link stays empty.
- With the link empty, the other doors already refuse: ALV-659 change (`advance_change.py:143-144`) and `_hr_checked` on opening rows (L1271-1273).
- The plain Loan EMI rows that `_make_live` removes for that person stay removed. Fail-closed default; see Q-E.

*Test:*
- Confirm a batch with one Yes row and one No row. Exactly one new Additional Salary, for the Yes row.
- The No row is Live, with an empty deduction link.
- `loan_amount(employee, next month)` is 0 for the No person.
- A salary slip made on the test site for next month has no Loan EMI line for that person.
- ALV-659 preview and change on the No row: refused.
- **Break test:** let `_make_live` create the row. The slip test must fail.

**SEC-3 · The proof is checked on the server, and nobody can type it in by another door.**
- Bank transfer: a UTR is required. Letters and digits only, 6 to 30 characters, trimmed and stored in capitals. `[my choice]`: IMPS references are 12 characters, NEFT 16 and RTGS 22. The point is to refuse junk and markup, not to prove the transfer.
- Cash: the tick must be 1, and a receipt date is required. The date cannot be in the future, and cannot be before the accept (or, for a loan, before documents were received).
- Every new field goes into `SERVER_FIELDS`, with `allow_on_submit=1` and `read_only=1` like the others (L106-108). Then `_born_clean`, `guard_server_fields` and `guard_after_submit` refuse them on Desk, REST, `frappe.client.set_value` and Data Import. The new fields are: UTR, receipt tick, receipt date, signed on, how signed, witness, the scan link, and the on-hold state if it is stored.
- A witness name is plain text, at most 140 characters `[my choice]`.

*Test:*
- Each missing or bad item gives the refusal words from `01b` §5.2 and §5.3. After each, there is no Additional Salary and every new field is empty.
- A UTR of `<b>x</b>` or `12 34`: refused.
- As HR Manager, Loan Approver and System Manager: `set_value`, REST PUT and Data Import "update" on each new field are all refused, and the stored value does not change.
- A REST insert of a new request with any new field filled: refused.
- **Break test:** take one field out of `SERVER_FIELDS`. Its door test must fail.

**SEC-4 · One save does it all or nothing, makes one deduction, and the server picks the month.**
- Record payment writes the proof and makes the deduction in one transaction: both or neither. There is no commit inside it. `_start_deduction` already has none (proven).
- The endpoint takes only the request name and the proof. The amount, the first month and the months all come from the stored request and the site's date.
- The first month is the first salary month not covered by a submitted slip, counting from the month after the record (D1).
- There is **no** `confirmed` path and no "go on anyway". The ALV-625 `needs_confirm` reply must not be reachable from Record payment.

*Test:*
- Make the deduction throw after the proof is set. Afterwards: no proof saved, no Additional Salary.
- Call with extra `salary_month`, `amount` and `confirmed=1`. They are ignored.
- With a submitted slip for the first month, the deduction starts the month after, and nothing asks HR to confirm.
- Two DB connections record the same payment. Exactly one Additional Salary. The second gets "already recorded".

**SEC-5 · A hold is released only by the right person, with complete proof, in one save.**
- The new release step checks, in this order, under the row lock:
  - the caller is an HR Manager of the row's company (`_is_hr_for`);
  - the caller is not the borrower (`access.is_own_record`);
  - the row is an opening row, Live, on hold, and not already released;
  - the borrower is Active (`check_borrower_active`).
- Then it checks the inputs:
  - the signed date: not in the future, and not before the row was confirmed (`alvoraa_open_confirmed_on`), because the slip cannot be signed before its figures existed;
  - how signed: Signature or Thumbprint;
  - a witness name if Thumbprint;
  - the file (SEC-6).
- **Every check runs before anything is written, including the file.** Then the fields, the File and the Additional Salary are saved together, or none of them is.
- Permission refusals go through `access.refuse` with a rule id. Note that `_hr_checked` refuses opening rows, so the release step needs its own check. If it sets `alvoraa_server_write`, it passes `_guard_opening` (L613-624). So the role and own-record checks must come first, as 175 SEC-2 warned.

*Test:*
- Call as each wrong caller: HR Manager of another company, the borrower who is HR, a Loan Approver, a System Manager only, the employee, Guest. Each is refused, a real security log line is written, and nothing changes.
- Each missing or bad input is refused. Afterwards there is no new File row and no new file under `private/files`.
- A leaver's row: refused.
- Release twice: the second is refused.
- Two connections release at once: exactly one Additional Salary.

**SEC-6 · The scan is private, checked by content, and opened only by HR Managers of that company (D4).**
- Why a plain attachment fails (**proven**, Frappe `012667b`):
  - `file.py:1031-1046` lets anyone who can read the attached document read the File.
  - The download route `download_private_file` → `find_file_by_url` → `is_downloadable` calls that function directly (`utils/response.py:301`, `file/utils.py:462-465`, `file.py:914-915`). It does **not** go through `frappe.has_permission`. So our `file_has_permission` hook (`employee_documents.py:116`) is never asked on download.
  - Frappe's File list also shows Files attached to any doctype the user can read (`file.py:1051-1080`).
  - So a scan attached to the Employee Advance is open to the borrower and to every Loan Approver of the company.
- Required outcome:
  - The server sets `is_private = 1` whatever the client sends.
  - The file must be PDF, JPG or PNG, judged by its content, not its name. At most 5 MB (OPS-5).
  - The server picks the file name: random, with no person's name in it.
  - The direct file URL is refused to everyone except Administrator.
  - The scan is opened through **one** whitelisted reader. The reader applies the §3 rule, sends `no-store`, and writes an Access Log row (`make_access_log`, the same record Frappe writes for a download).
- Cheapest mechanism I can see `[inference; the engineer may find a cheaper one that passes the same test]`: store the File **not attached** to the request, owned by Administrator, and keep its name in a server field on the request. Frappe then refuses everyone else by its own rule (`file.py:1020-1048`). This is new code, the 4th rung. Rungs 1-3 fail, because no setting or hook can narrow Frappe's download rule below the readers of the parent.

*Test:*
- GET the stored file URL as the borrower, a Loan Approver of the company, HR of another company, a line manager, a System Manager only, and Guest. Each gets 403.
- The same people call the reader: refused, with a security log line.
- HR Manager of the company calls the reader: the bytes come back with `Cache-Control: no-store`, and one Access Log row is written.
- The borrower and a Loan Approver run `frappe.get_list("File")`: the scan's row is not listed.
- Upload with `is_private=0`: it is stored private.
- An HTML file renamed `.pdf`: refused.
- A 5.1 MB file: refused.
- The stored file name does not contain the employee's name.

**SEC-7 · On an old loan, the sidebar is not a second way to attach the slip.**
- Add one clause to the existing `file_has_permission` (`employee_documents.py:116-153`): refuse `create` of a File attached to an **opening** Employee Advance. Administrator and the server's own insert are exempt.
- Plain advances keep today's behaviour.
- Reason: an HR person who uses the form's Attach out of habit would put the signed slip where the borrower and the Loan Approvers can read it (SEC-6).

*Test:*
- As HR Manager, upload a file attached to an opening row: refused.
- Attach a file to a plain in-scope request: allowed, as today.

**SEC-8 · The payment record changes only before a slip has taken the deduction, and each change needs fresh proof (D2).**
- Change goes through Record payment only, with the SEC-1 caller rule and the SEC-3 proof rules again in full.
- It is refused, through `access.refuse`, once a submitted Salary Slip has a Salary Detail whose `additional_salary` is the deduction. That field exists: `salary_detail.json:204`, proven.
- Clearing the record while a deduction lives is refused. Fail-closed default; see Q-C.
- A change that moves the start month moves the deduction in the same save, or neither.
- The release fields of an opening row have no change path at all.

*Test:*
- Record, then change mode from Bank to Cash without a tick: refused.
- Change it with a tick and a date: saved, with a Version row holding the old and new values.
- Make and submit a slip that includes the deduction, then change: refused, and a security log line is written.
- Send an empty date and an empty mode: refused.
- REST PUT on Paid on: refused (SEC-3).

**SEC-9 · A leaver's final settlement takes nothing the gate would refuse (Q5).**
- The release is refused for a borrower who is not Active (SEC-5).
- Record payment for a borrower who is not Active makes **no** deduction. Fail-closed default: refuse the whole save, with the existing "Full and Final settlement" words (L756-758). See Q-B.
- No Alvora code adds a final-settlement amount for an unpaid request or a held row.
- Stock hrms computes an Employee Advance receivable as `paid_amount - (claimed_amount + return_amount)` (`full_and_final_statement.py:348-357`, proven). Neither route sets `paid_amount`. That is **inferred**; the test checks it.

*Test:* make a leaver with (a) an accepted, unpaid advance and (b) a held old loan. Build their Full and Final Statement. The receivable line for each request is 0 or missing. No Additional Salary exists for either.

**SEC-10 · The new endpoints follow the existing pattern, and the elevated-write count goes down.**
- Record payment (changed) and the release and scan reader (new) are POST-only, with `_limited` like `hr_api.py:3120-3133`. Each is a whitelisted wrapper around one function.
- Permission refusals go through `access.refuse` with a rule id. Validation messages use `frappe.throw`.
- With the accept trigger gone, `advance_loans.py`'s ceiling in `test_portal_security_010.CEILINGS` (L757, now 4) goes **down to 3**.
- Any new `ignore_permissions`, for example the server's File insert, gets its own line in the register and a deliberate count, in whichever file it lives.

*Test:*
- A GET to each endpoint is refused.
- One refusal test reads the real `security` handler's output, not a patched logger. This closes 175 F3 for this slice.
- `CEILINGS` passes at the new number.

**SEC-11 · Who recorded, changed or released, when, and with what proof, can be rebuilt a year later.**
- Every write goes through `_write` (a Version row holds the user, the time, and the old and new values of every new field).
- The release also adds a comment on the request, made of fixed words, the date and the way it was signed.

*Test:* run record, change and release with `ignore_version=False` (memory: `frappe-no-version-rows-in-tests`). Read back the Version rows and assert the user and the values.

**SEC-12 · HR Manager can print the slip, and the slip is never stored.**
- Add `print` to HR Manager's row in `ROWS` (`advance_access.py:66`). No other role gets it.
- The print or PDF is made in the request. No File is saved, and no Communication is made by our code.

*Test:*
- `frappe.has_permission("Employee Advance", "print", doc, user=…)` is True for HR Manager of the company.
- It is False for the employee, a Loan Approver, and HR of another company.
- Printing a slip leaves the File count unchanged.

### Privacy

**PRIV-1 · No payload except the request itself carries the new proof.**
- `page()` and `_payout` add at most: payout state, the paid-on date, the way (Cash / Bank transfer), the first deduction month, "On hold", and the date the slip was confirmed.
- They **never** add the UTR, the receipt date, how signed, the witness, or the scan's name or URL. There is no reason in this slice for the employee to get them.
- The same goes for `get_requests_history` (`hr_api.py`, named fields, proven), `hr_home_rows`, `owed_today` and `confirm_view`. These are the readers I found. I grepped this module and `hr_api.py` only.

*Test:* plant `SAMPLEUTR123456`, witness `SAMPLE WITNESS` and a scan. Then call each named reader as its proper user. None of the planted strings and no file name appears in any response.

**PRIV-2 · The slip carries the least data.** Company, employee name and ID, principal paid, balance, monthly amount and months, interest, the consent sentence, boxes, the request number and the print date (`01b` §5.4). Nothing else.
*Test:* give a sample employee a bank account, an Aadhaar value and a phone number. Render the slip's HTML. None of the three values appears, and neither does `purpose`.

**PRIV-3 · Nothing new reaches a log line, an Error Log or a notice.**
- The UTR, the witness name, the scan file name and the loan purpose never go into `frappe.logger`, `log_error`, the security log or a Notification Log.
- Home rows name a person and an amount only to HR Managers of that company (175 PRIV-3, unchanged).
- The "N old loans on hold" row carries a count and a batch id, nothing else.

*Test:* in the SEC-3 and SEC-5 tests, force each refusal and one unexpected failure. Then search the Error Log, the captured security handler and the Notification Log for the planted strings: no hits.

**PRIV-4 · The new data stays findable and has no copies.**
- The request points at its one scan File. Releasing makes exactly one File.
- A refused release leaves none (SEC-5).
- The release-day count (OPS-3) goes into the release note as **counts per company only**. The per-row list goes to that company's HR Manager directly, never into git, YouTrack or a slice doc.

*Test:* after a release, exactly one File row exists for the request, named in its field. A grep of the slice folder and the release note finds no employee ID.

---

## 7. Questions

**Must know:** none blocks the spec. Each question below has a fail-closed default the analyst can write against.

**Should know** (owner: `hrms-business-analyst`, and the user where noted):
- **Q-A. A submitted Payment Entry.**
  - What it changes: SEC-1 counts a submitted Payment Entry as a recorded payment ("disbursal entry", counsel). But Record payment refuses while one exists (L1520-1523). So who starts the deduction in that case?
  - Default: HR uses Create deduction, which checks the gate.
  - Also: if accounts **cancel** that Payment Entry after the deduction started, the deduction is left without a payment. Default: refuse that cancel while a live deduction depends on it and no HR record exists. The analyst decides whether this is in the slice. Today only one payout mode exists (`PAYOUT_MODE`, L131-132), so it may be rare. Not checked on DTC.
- **Q-B. A leaver whose payment was made before they left.** Today this is legitimate to record (175 `06`). Now recording it would also make a deduction.
  - Default: refuse the whole save, so nothing is deducted.
  - The other safe option: save the record with no deduction, and settle in Full and Final by hand.
- **Q-C. Clearing a payment record while a deduction lives.** Default: refused. The other option: cancel the deduction in the same save.
- **Q-D. The same UTR on two requests of one company.** Refusing this would catch the cheapest fake reference. It adds a refusal that is not in prototype v1, so **it needs the user's yes**. Default: not built.
- **Q-E. Plain Loan EMI rows removed at confirm for a held person.** Default: keep removing them, so nothing is deducted without a signature. Confirm that the user agrees.

**Nice to know** (counsel, via the user): is a thumbprint image on a signed paper "biometric information" under the SPDI Rules 2011? It changes no control here; SEC-6 is already the strictest we use. It may change how a questionnaire answer is worded. **Not checked by me.**

## 8. Worries (I cannot yet write these as actor, state, path, data)

- **W1. A hand-made deduction.** An HR Manager holds stock create rights on Additional Salary (inferred from 174 `01c`). They could make a plain Loan EMI row for a held person, outside the request. No request is linked, so no gate sees it. This bypass existed before 176. Is a component-level check worth it? Not without evidence that HR does it.
- **W2. A rollback after release.** If the new release is rolled back, the old accept code returns. New accepts would deduct before payment again (DevOps §1 says the same). The release note should name this.
- **W3. Who confirms a "Yes" row.** The second person who confirms a batch is not shown how many rows say Yes. A batch of 412 Yes rows looks the same as one with 2. This depends on counsel's Q4. If Q4 says Yes rows need a slip too, this disappears.
- **W4. The 10 unread lines.** The two `origin/dev` commits change `advance_loans.py` in lines I did not read. The engineer must rebase before the impact analysis and re-check SEC-1's line numbers.

## 9. What must exist for each control to be visible (lesson 1)

- SEC-1 shows only on an accepted advance or loan.
- SEC-2 shows only on a confirmed batch with at least one No row.
- SEC-6 and SEC-7 show only after a release.
- On DTC: whether any of these exist is **not checked**. OPS-3 is the read-only count, run by the user. Until it is run, "0 rows affected" means nothing.
- On the test site, the tests must create each state themselves (memory: `tests-must-run-on-empty-site`).

## 10. Residual risk

| Risk | Kind | Accepted by, date |
|---|---|---|
| The gate rests on HR's word: a false tick, UTR or scan starts a real deduction. The employee's card and the payslip are the only alarm | Intentional trade-off. Brief §12: "it stops the system acting alone, not a dishonest person" | In the brief the user approved on 13 Dec 2026 ("Build this, go with your recommendations"). **I have not seen her accept it as a risk in these words. Please confirm** |
| "Yes" rows are self-declared and are deducted with no fresh slip (A-6, W3) | Open, a legal question | **Unowned.** Surbhi with counsel (Q4, sent 13 Dec) |
| The borrower and Loan Approvers can read the UTR and the witness name on the request (Desk and REST) | Acceptable simplification: they read the whole request already (175 decision, 11 Dec). The scan is the part that matters, and SEC-6 closes it | Mine, 13 Dec 2026. Reversible. The user may overrule |
| An HR Manager who is also System Manager can open any company's scan | Pre-existing scope rule, the same as their Desk list | Needs the user's word; not accepted by anyone yet |
| Hand-made deductions (W1) and hand-typed Full and Final lines are outside the gate | Security debt, pre-existing | Needs an owner |
| Rows already in the unlawful state on production | **Dangerous until counted.** OPS-3 and OPS-4: the user runs the count, HR decides each row | The user, at release |

`new-frappe-app-checklist.md` does not apply: no app is installed.

## 11. Subtract pass

Removed from my draft:
- a salary-slip check that would refuse any loan line with no payment. It does not catch W1, and SEC-1 already sits at the one place deductions are made;
- a permlevel to hide the UTR from Loan Approvers;
- a second person to confirm a release;
- an employee bell on release. The brief makes a new message later work, and many DTC staff have no login;
- a duplicate-UTR refusal (now Q-D, needs the user's yes);
- a Payment Entry cancel hook (now Q-A);
- a separate requirement for the release-day count's query (DevOps owns it).

Kept: 12 SEC and 4 PRIV. Each is tied to a door, a counsel rule or D4.
