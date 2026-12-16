---
slice: 176-loan-counsel-gates
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-13
status: draft, for the user
inputs: [00-counsel-answers-2026-12-13.md, 01-product-brief.md, 01b-ux-design.md, prototype-v1/index.html, 01c-security-privacy-requirements.md, 07-devops-inputs.md, slice 175 02-functional-spec.md]
---

# 176 · Loan counsel gates: functional spec

Risk tier **1** (it changes when pay is deducted, and who may open a signed paper). YouTrack ALV-664.

**What I read (proven, this session).** Worktree `/Users/mac/hr-app/.claude/worktrees/176-loan-counsel-gates`, branch `slice/176-loan-counsel-gates`. `origin/dev` `669ec2296` is an ancestor of HEAD (checked with `git merge-base --is-ancestor`), so the two ALV-659 commits that 01c W4 worried about are in the code I read. Code read: `advance_loans.py` (accept L903-938, `_payout` L1106, `page` L1124, `_hr_checked` L1264, `set_documents` L1307, `_start_deduction` L1377, `create_deduction` L1486, `record_payment` L1505, `hr_home_rows` L1559, `release_deduction` L1638, `FIELDS` L176-272, `SERVER_FIELDS` L106-108); `advance_opening.py` (`_save_draft` L930, `_make_live` L1249-1320, `_owed_rows` L1323); `advance_access.py` `ROWS` (L62-69); `hr_api.py` wrappers (L3125, L3133, L3142); the Desk script `employee_advance_loans.js` (L15, L150-232); `portal.js` card strings (L15331, L15491, L15510); hrms `full_and_final_statement.py` L340-357; `access.py` `refuse` (L96) and `is_own_record` (L101); `hooks.py` File entries (L674, L757, L790).
**Not checked:** any running site or data (no bench opened, nothing run, no test run); Frappe core source (I rely on 01c's file and line claims for the File download rule and label them "per 01c"); DTC, Grace or production; the import page's navigation path (marked UNVERIFIED below).
Labels: **proven** = read in code this session · **per 01c** = read by the security engineer, not re-read by me · **inferred** · **not checked** · `[ASSUMPTION]`. **I am not a lawyer. Counsel's words are quoted from `00-counsel-answers-2026-12-13.md`.**

## 0 · Bad news and decisions first

1. **No ready-made rung exists for the scan.** Frappe lets the borrower and every Loan Approver open a private file attached to the request (per 01c, SEC-6). D4 ("HR Manager only") therefore needs one small reader of our own. It is the one place where this slice builds something new. Cheaper rungs failed; see gap table row 9.
2. **Two things need your explicit yes (marked ⚠ DECISION).** (a) Refuse a bank reference already used on another request of the same company. It adds a refusal that the prototype does not draw (prototype parity). I recommend **yes**. (b) The payment gate rests on HR's own word (a typed bank reference, a ticked receipt). I recommend **accepting that**, with the mitigation that the employee's card shows the date, the way and the month. See §18.
3. **One residual risk stays open and cannot be closed by us: HR can type "Yes" in the import file and skip the hold.** Nothing checks that column (`advance_opening.py:943` writes `v["signed"]` as given; `_parse` L382 accepts only Yes or No). It is open until counsel answers Q4. No control in this spec covers it.
4. **One thing no screen can fix: a payment recorded by mistake.** The record can be changed (D2) but never cleared (Q-C). If HR records a payment that never happened, they can cancel the deduction before payroll, but the card still says "Paid". I found no drawn way out and did not invent one. This is new question Q-F (§18).
5. **Rows may already be in the unlawful state on production.** I did not and could not count them. The release-day count (§14) is mandatory and read-only. A deduction that a submitted salary slip has already taken is a different matter (repay the employee): the brief's kill criterion stops the release.
6. **Tests that exist today will fail on purpose.** `test_advance_payout_175.py`, `test_advance_hr_payroll_095.py`, `test_alv625_626_deduction.py` and others call `al.set_documents(..., received=1)` or `al.create_deduction(name, month, confirmed=1)` and expect a deduction. The engineer rewrites them to the new rule; this is not a regression (proven by grep: they are the callers named in §6.3).

## 1 · Cross-module reach

| Area | Touched? | How |
|---|---|---|
| `alvoraa_portal` | **Yes** | `advance_loans.py`, `advance_opening.py`, `advance_access.py`, `hr_api.py` (wrappers), `public/js/employee_advance_loans.js`, `public/js/old_loans_and_advances.js`, `public/js/ess/portal.js`, a Print Format, `tests/` |
| `hrms` | Yes, small | `alvoraa_employee_documents/employee_documents.py:116` (`file_has_permission`: one added refusal, SEC-7). Read only: `full_and_final_statement.py` L348-357; `salary_detail.json` L204 (`additional_salary`) |
| `erpnext` | Read only | Payment Entry and its references (`_payments_of`, L1359) |
| `frappe` | Yes | Custom Fields, File (private), Access Log, Version rows, Print Format |
| `deploy/Dockerfile` | Maybe | One Hindi font line, only if the image still lacks one (OPS-12; the image was proven to lack it on 13 Dec) |
| `alvoraa_goals`, `alvox_compensation` | No | none |

HRMS domains: **payroll** (Additional Salary, salary slips, Full and Final), **expenses/advances** (Employee Advance), **org structure** (company scope of HR Manager). Not leaves, attendance, appraisals, goals, learning.
Personas: **HR Manager** (does the new steps), **Employee** (reads a card; on an old loan does nothing on the phone), **Loan Approver** (must not gain anything), **CXO** (no change), **line manager** (no change; the approval text no longer promises a deduction month), **frontline employee with no login** (paper only).

## 2 · Question the ask

The brief's problem is the real one and is traced to a cause: counsel says deducting before payment and deducting an old balance with no fresh acknowledgment are unlawful, and the code does both (proven: `accept_request` L903-914 calls `_deduct_at_accept`; `_make_live` L1296-1311 makes a deduction for every row, signed or not). This is not a symptom. **What happens after:** every new screen drives an HR action (Record payment, Confirm signed slip, Print slip); the two Home rows drive HR to act; the system acts nowhere on its own. The one thing the system now refuses is a deduction with no proof.

## 3 · Gap analysis

| Requirement | What is there today (read) | Verdict | Cost |
|---|---|---|---|
| 1. No deduction at accept | `accept_request` calls `_deduct_at_accept` (L914); that calls `_start_deduction(how="accept")` | **Extend**: delete the call and `_deduct_at_accept`; delete the elevated insert for `how == "accept"` (L1466-1469 per 01c; now in the `if how == "accept"` block of `_start_deduction`) | S |
| 2. Documents-received tick no longer deducts | `set_documents` calls `_start_deduction(how="tick")` | **Extend**: the tick writes `DOCS` and `DOCS_ON` only; delete the `needs_confirm` path | S |
| 3. Deduction made in Record payment, one save | `record_payment` refuses unless a deduction exists (L1520) and writes only date and mode | **Extend**: flip the order; call `_start_deduction` inside the same request, after the proof checks | M |
| 4. The gate where every deduction is made | `_start_deduction` (L1377) has no payment test | **Extend**: add the "payment recorded" test inside it (SEC-1) so Create deduction and any later caller get it | S |
| 5. Proof fields (bank reference, receipt tick, receipt date) | No field for them. Stock `paid_amount` is set by Payment Entry and changes Full and Final. | **Configure + Extend**: 3 Custom Fields in the existing `FIELDS` dict through `_ro`, in `SERVER_FIELDS` (SEC-3). Existing field rejected: `PAID_ON`/`PAID_BY` hold the date and mode but not the proof | S |
| 6. Month rule: first open month | `_first_month` (L1290) is "this month" for an advance and "next month" for a loan; `_start_deduction` L1425-1445 detects a submitted slip and either asks to confirm or refuses | **Extend**: replace `_first_month` with one rule for both (D1); reuse the slip query already in `_start_deduction`; remove "confirmed" and "needs_confirm" | M |
| 7. Old loan "No" is on hold | `_make_live` makes an Additional Salary for every row | **Extend**: skip the Additional Salary for `O_SIGNED == 0`. **No new state field**: on hold is worked out (Live, `O_SIGNED` 0, no slip date, no deduction). Stored status rejected: nothing else reads it and it could drift | M |
| 8. Release the hold (date, how, witness, scan, one save) | Nothing. `_hr_checked` refuses opening rows (L1271-1273) | **Build new**: one function and one wrapper. No stock action takes proof and starts a deduction | M |
| 9. Scan opened by HR Managers of that company only | Frappe lets any reader of the parent open a private attached file (per 01c SEC-6). Our File hook is not asked on download (per 01c) | **Build new**: store the File not attached to the request, keep its name in a server field, open it through one whitelisted reader that logs. Rungs 1-3 (setting, hook, permission rule) cannot narrow Frappe's rule below "readers of the parent" (per 01c) | M |
| 10. Sidebar attach on an old loan | `file_has_permission` refuses only delete/write for some files | **Extend**: one added refusal of `create` for a File attached to an opening Employee Advance (SEC-7) | S |
| 11. Print the slip | No Print Format for Employee Advance in `alvoraa_portal` (no `print_format` folder; hrms ships formats as module files, e.g. `hrms/hrms/hr/print_format/job_offer/`). **No role has the `print` right**: `ROWS` L62-69 gives none | **Configure**: one Print Format + `print` on HR Manager's row in `ROWS`. [UNVERIFIED, engineer confirms how `alvoraa_portal` ships a Print Format] | S |
| 12. Hindi on the slip | Image has only Cantarell and DejaVu (proven 13 Dec, 07 §3, on `alvoraa-app:dev-52f54cf`) | **Configure**: one font line in `deploy/Dockerfile` (or a font file loaded by the Print Format). Proof is a test print | S |
| 13. Card and HR words, Home rows | `_payout` (L1106) returns "none" when no deduction; `hr_home_rows` (L1559) lists accepted requests with no deduction | **Extend**: redefine `payout_state` and the Home condition on the payment record, not the deduction | M |
| 14. Import preview and owed list | `check_file` already counts signed rows (L887); `_owed_rows` (L1323) inner-joins the deduction, so held loans vanish | **Extend**: add "After confirming" per row; make `_owed_rows` include on-hold rows (left join) | S |
| 15. Push notice to the employee when payment is recorded | `record_payment` sends nothing (read L1505-1553). `_notice` is used at accept, decline, not-accepted | **Drop** (the user's decision: the card's words carry it; a new message is later work) | - |
| 16. Leaver (Q5) | `check_borrower_active` has steps "approve", "documents", and a default for the deduction step (L745-758) | **Extend**: add a step for the payment; refuse for a non-Active borrower (Q-B default) | S |
| 17. Release-day count | Nothing | **Configure**: three read-only `SELECT`s written in this spec (§14), run by the user. No code | S |
| 18. Duplicate bank reference refused | None | **Extend**, ⚠ DECISION (a): one query inside Record payment | S |
| **Drops (the user already decided, or I recommend)** | | | |
| "Allow deduction before payment" setting; "HR override to deduct without a signature" | n/a | **Drop** (the user, 13 Dec). They contradict counsel's answers 1 and 2 | - |
| App "Confirm Balance & EMI" button; dispute screen; Punjabi; batch print; CXO count; dashboard | n/a | **Drop / later** (the user's decision) | - |
| A Payment Entry cancel hook (Q-A) | n/a | **Drop** (recommended; default in §18) | - |
| 50% cap; 5-year retention and purge | n/a | **Out of scope** (the user, 13 Dec) | - |

**Rung:** new code inside existing functions, 8 Custom Fields, one Print Format, one small reader, one font line. No new DocType, page, tab, setting, hook, job, queue or app. **Single source of truth for "paid":** a submitted Payment Entry if one exists, else the request's Paid on plus its proof (same rule as slice 175). **Single source of truth for "on hold":** the request's own fields (§6.1), worked out, never stored.

### Recommended drops (you decide; the spec keeps what is agreed until you say)
- **R-1.** Keep "Create deduction" as the one repair door (needed after HR cancels a wrong deduction), but remove its month box and its `confirmed` flag: it uses the same month rule. This changes a button's behaviour that the prototype does not draw; I recommend it because a month box beside a "no override" rule is a contradiction. Awaiting the user's confirmation.
- **R-2.** "Change payment record" does **not** move the deduction month (01c SEC-8 allowed "moves with it"). The month is fixed when the payment is first recorded. It is simpler, and it can only matter if a slip has not taken the deduction yet. Awaiting the user's confirmation.

## 4 · Worked example and process flow

**Meena Rao (advance, ₹10,000)** asks on 10 Dec 2026, is approved, accepts on her phone the same day. **Nothing is deducted.** Anita Shah (HR Manager, not the borrower) pays Meena ₹10,000 in cash on 14 Dec and opens request HR-ADV-00042. She chooses Record payment, picks Cash, ticks "I hold the signed cash receipt from Meena", dates the receipt 14 Dec, and saves. In that one save Alvora records the proof and sets up the deduction in the first open salary month counting from January 2027. If the January salary is already closed, it starts with February. Meena's card now says: "Paid on 14 Dec 2026. ₹10,000 will come off your January 2027 salary."

**Harpal Singh (old loan, ₹18,000 left, ₹3,000 a month, 6 months)** is brought in from the books with "Signed sheet held: No". When the batch is confirmed, his loan is **On hold**: shown, nothing deducted. Anita prints the Hindi and English slip, takes it to Harpal, who signs (or presses his thumb with a witness). She opens his request, chooses Confirm signed slip, enters the date, how he signed, the witness name if a thumbprint, and attaches a scan. In one save the hold lifts and the ₹3,000 a month starts with the first open month after that day.

```mermaid
flowchart TD
  A1["Meena asks. Approver decides"] --> A2{"Approved?"}
  A2 -- "No" --> A2N["Closed. Nothing paid or deducted"]
  A2 -- "Yes" --> A3["Meena is asked to accept"]
  A3 --> A4{"Answers in time?"}
  A4 -- "No answer" --> A4N["Closed as not accepted. Nothing deducted"]
  A4 -- "Says no" --> A4M["Closed. Nothing deducted"]
  A4 -- "Accepts" --> A5{"Loan that needs documents?"}
  A5 -- "Yes" --> A5D["HR ticks Documents received. Nothing deducted"] --> A6
  A5 -- "No" --> A6["Waiting for payment. Nothing deducted. HR pays outside Alvora"]
  A6 --> A7{"Employee still Active?"}
  A7 -- "No, left" --> A7N["Cannot record. Nothing deducted. Settled by hand in Full and Final"]
  A7 -- "Yes" --> A8{"HR records payment with proof?"}
  A8 -- "No" --> A8N["Nothing deducted. Home reminds HR. Card says Waiting"]
  A8 -- "Bank, no reference / Cash, no tick or date" --> A8R["Refused. Nothing saved"]
  A8 -- "Complete" --> A9{"First month closed by a submitted slip?"}
  A9 -- "Yes" --> A9N["Next month is tried, and so on"] --> A10
  A9 -- "No" --> A10["One save: proof AND deduction. Card says the month"]
  A10 --> A11{"Meena says she was not paid?"}
  A11 -- "Yes, before payroll" --> A11N["HR cancels the deduction. See Q-F"]
  A11 -- "No" --> A12["Slip takes the deduction. Payment record is now locked"]
  B1["Old loans imported. Second person confirms the total"] --> B2{"Signed sheet: Yes or No?"}
  B2 -- "Yes (self-declared, open: counsel Q4)" --> B3["Deduction starts as today"]
  B2 -- "No" --> B4["ON HOLD. Shown. Nothing deducted"]
  B4 --> B5["HR prints the slip, takes it to Harpal"]
  B5 --> B6{"Harpal signs?"}
  B6 -- "Disputes a figure / cannot be found / refuses" --> B6N["Stays on hold. HR settles off-screen"]
  B6 -- "Signs or thumbprint with witness" --> B7{"HR confirms with date, how, witness, scan?"}
  B7 -- "Something missing" --> B7N["Refused. Still on hold. Nothing saved"]
  B7 -- "Complete, and Harpal is Active" --> B8["One save: hold lifted AND deduction. First open month after today"]
  B4 --> B9{"Harpal leaves first?"}
  B9 -- "Yes" --> B9Y["Stays on hold for ever. Nothing taken. Settled by hand"]
```

**Who may act, who must wait.** Employee: accepts, then waits. HR Manager of the company, not the borrower: records payment, changes it before a slip takes it, confirms a slip, prints. Nobody else.

## 5 · State diagram (plain words; Meena first, then Harpal)

```mermaid
stateDiagram-v2
  direction TB
  [*] --> Asked : Meena asks for Rs 10,000 on 10 Dec
  Asked --> Declined : approver says no (nothing happens)
  Asked --> Approved : approver says yes
  Approved --> NotAccepted : Meena says no, or does not answer in time (nothing happens)
  Approved --> WaitingDocs : a loan whose company needs papers
  Approved --> Waiting : Meena accepts. NOTHING is taken from her salary
  WaitingDocs --> Waiting : HR ticks Documents received. Still nothing is taken
  Waiting --> Waiting : HR has not recorded payment. Card says Waiting. Home reminds HR
  Waiting --> Paid : HR records the payment WITH proof. The deduction is made in the same save
  Waiting --> Stuck : Meena has left the company. Nothing can be recorded
  Paid --> Paid : HR changes the record, with proof again (only before a slip took it)
  Paid --> Locked : a submitted salary slip takes the deduction. The record can no longer change
  Locked --> Done : the last month is over, fully paid
  Stuck --> [*] : settled by hand in Full and Final
  Declined --> [*]
  NotAccepted --> [*]
  Done --> [*]
  note right of Waiting
    Only HR Managers of the company can leave this state forward.
    Not Meena. Not a Loan Approver. Not Accounts.
  end note
```

| State | Who can leave it | Next states | Read-only now | Who is told |
|---|---|---|---|---|
| Waiting | HR Manager of the company, not the borrower | Paid | All new fields (server-only, SEC-3) | Employee: the card words; HR: Home row. No new bell or email (the user's decision) |
| Paid | Same | Paid (changed), Locked | Same | Employee: card shows date, way and month |
| Locked | nobody | Done | Payment fields and everything else | none |
| Stuck (leaver) | nobody here | none (hand settlement) | n/a | none |

```mermaid
stateDiagram-v2
  direction TB
  [*] --> Draft : HR uploads Harpal's old balance (Rs 18,000 left, Rs 3,000 a month)
  Draft --> Sent : sent for a second person to confirm
  Sent --> LiveSigned : second person confirms, and the sheet says Signed: YES. Deduction starts as today
  Sent --> OnHold : second person confirms, and the sheet says Signed: NO. Shown, NOTHING deducted
  OnHold --> OnHold : Harpal disputes a figure, refuses, cannot be found, or HR has not scanned yet
  OnHold --> Repaying : HR confirms the signed slip with date, how, witness if thumbprint, and a scan. Deduction starts in the same save
  OnHold --> StuckOnHold : Harpal leaves before signing. Nothing is ever taken
  LiveSigned --> Repaying
  Repaying --> Done : last month over
  StuckOnHold --> [*] : settled by hand
  Done --> [*]
```

## 6 · Data model

### 6.1 Employee Advance (existing doctype, submittable): 8 new Custom Fields
Added through the existing `FIELDS[DT]` list with `_ro(...)` (so `read_only=1`, `no_copy=1`), `allow_on_submit=1`, and **every one added to `SERVER_FIELDS`** (L106-108) so `_born_clean`, `guard_server_fields` and `guard_after_submit` refuse them on Desk, REST, `set_value` and Data Import (SEC-3). Not in list view, not in `FACT_FIELDS`. Fieldnames are my proposal, in the file's own style (`alvoraa_...`); none exists today (grep of `advance_loans.py` constants, proven).

| Fieldname | Label | Type | Written by | Why an existing field cannot carry it |
|---|---|---|---|---|
| `alvoraa_pay_ref` | Bank reference (UTR) | Data, length 30 | Record payment, mode Bank transfer | Counsel's "bank UTR". No existing field: `PAID_BY` is a mode only |
| `alvoraa_receipt_held` | Signed cash receipt held | Check | Record payment, mode Cash | Counsel's "signed cash-receipt". Nothing else |
| `alvoraa_receipt_on` | Date on the cash receipt | Date | Record payment, mode Cash | Counsel's "timestamp"; differs from Paid on in principle (01b draws both) |
| `alvoraa_slip_signed_on` | Slip signed on | Date | Confirm signed slip | The release fact. Its absence on a "No" row IS the hold (no separate state field) |
| `alvoraa_slip_how` | How signed | Select `\nSignature\nThumbprint` | Confirm signed slip | Counsel: "wet signature or a witnessed thumbprint" |
| `alvoraa_slip_witness` | Witness name | Data, length 140 | Confirm signed slip | A third person's name. Needed for a thumbprint |
| `alvoraa_slip_file` | Signed slip file | Data (the File's name) | Confirm signed slip | The scan is **not attached** to the request (SEC-6); this is the one pointer so a later purge finds it (PRIV-4). A Link field is rejected: a Link would put the file name in the request's reader payloads and let a Link query expose it |
| `alvoraa_slip_confirmed_on` | Slip confirmed on | Date | Confirm signed slip | The date the card prints: "HR confirmed your signed slip on {date}". Not `alvoraa_open_confirmed_on` (that is the batch confirm date) |

**"On hold" is not a field.** A request is on hold when ALL are true: `alvoraa_opening` = 1, `docstatus` = 1, `alvoraa_open_state` = "Live", `alvoraa_open_signed` = 0, `alvoraa_slip_signed_on` empty, `alvoraa_deduction` empty. One function `is_on_hold(row)` in `advance_loans.py` holds this test; every reader calls it (card, Home, owed list, release, print, preview). `alvoraa_open_signed` is **never changed** (it stays what the import file said; the release is shown by the slip fields). A held row whose deduction link is later cleared by `release_deduction` (L1638) also reads as on hold. That is correct (inferred; AC-52 tests it).

Existing fields I reuse and do not change: `alvoraa_paid_on`, `alvoraa_paid_by` (L76-77), `alvoraa_deduction`, `alvoraa_accepted_on`, `alvoraa_docs_received_on`, `alvoraa_open_signed` (its label on Desk, "a record only, blocks nothing", L222, is **wrong after this slice** and is changed to "Signed balance sheet held (from the import file)").

### 6.2 Company, Additional Salary, others
No change. No new setting (the user's decision). No new DocType.

### 6.3 Changes to existing functions (the engineer confirms each by grep of callers)
- `accept_request`: delete `_deduct_at_accept(doc)`; delete `_deduct_at_accept`. The accept notice to HR is unchanged.
- `set_documents`: `received` writes `DOCS`, `DOCS_ON` only, no `_start_deduction`; remove `confirmed` (also in `hr_api.py:3125`).
- `_start_deduction`: add the payment test as the **first** refusal after the kind check (SEC-1); delete the `how` parameter, `confirmed`, the `needs_confirm` return and the `how == "accept"` elevated insert; take the month from `first_open_month(employee)` (D1); keep the stock-row guard (L1409), the salary-component guard, `check_borrower_active`, the joining-date rule, and the "already exists" guard.
- `create_deduction` and `hr_api.py:3142`: drop `salary_month` and `confirmed`; reply has no `needs_confirm`.
- `record_payment`: new signature `(name, paid_on, paid_by, bank_ref=None, receipt_held=0, receipt_on=None)`; HR's wrapper in `hr_api.py:3133` is POST-only with `_limited` (SEC-10).
- New `release_hold(name, signed_on, how, witness)` with the file read from `frappe.request.files`; new `open_slip_scan(name)` reader; new wrapper for each in `hr_api.py`.
- `_make_live`: skip the Additional Salary for a loan row with `O_SIGNED == 0`; still cancel or delete the plain Loan EMI rows and still write `O_REMOVED` (Q-E default); the row still goes Live.
- `_payout`, `page`, `_status_word`, `hr_home_rows`, `_owed_rows`, `check_file`: see §7.
- `file_has_permission` (hrms): one added refusal (SEC-7).
- `ROWS["HR Manager"]` add `print` (SEC-12).
- `test_portal_security_010.CEILINGS` for `advance_loans.py`: 4 down to 3 (SEC-10; the accept insert is the one that goes).

## 7 · Rules and the exact words

Every sentence goes through `_()`. Refusals about permission or integrity go through `access.refuse` with a rule id; plain validation through `frappe.throw`. Words marked **01b** are copied verbatim from `01b-ux-design.md` and are binding (prototype parity: a change needs the user's yes). Words marked **new** are mine and need the user's eye.

### 7.1 First open month (D1, the user's decision)
`first_open_month(employee)` returns the first salary month **counting from the month after the month in which HR saves the record** (the site's date, never the browser's, never Paid on), for which no **submitted** Salary Slip of that employee covers the month (same slip test as `_start_deduction` today: `docstatus = 1`, `start_date <= last day of month`, `end_date >= month`). It repeats until a free month is found. There is no "go on anyway". Advance: `payroll_date` = that month's first day, amount = approved amount. Loan or old loan: `from_date` = that month (or the joining date if later, as today), `to_date` = last day of the month `months` later, amount = EMI. Old loan months = `alvoraa_open_left`.

### 7.2 Record payment (HR, Desk, the existing dialog)
Order of checks (first failure refuses; nothing is saved; dialog stays open; each ends "Nothing was saved."):
1. HR Manager of the request's company, not the borrower, request is not an opening row (`_hr_checked`).
2. Approved, accepted, not declined or not-accepted; a loan whose company names documents has them received (existing words).
3. Borrower is Active (**new step**, Q-B default).
4. No live Payment Entry (existing words L1520-1523; Q-A).
5. If a payment record exists: refused once a submitted Salary Slip has a Salary Detail whose `additional_salary` is this request's deduction (SEC-8).
6. Date, mode and proof (table 7.3).
7. One transaction: write the proof; if no deduction exists, call `_start_deduction`; if one exists (a change), do not touch it (R-2). Changing mode clears the other mode's proof fields.

### 7.3 Refusals in Record payment (01b §5.2) and new ones
| When | Words |
|---|---|
| No date | "Choose the date you paid Meena." **01b** |
| Future date | "The date cannot be in the future. Today is 14 Dec 2026. Choose today or an earlier day." **01b** |
| Before accept (loan: before documents received) | "The date cannot be before 10 Dec 2026, when Meena accepted. Choose that day or a later day." **01b** |
| No mode | "Choose Cash or Bank transfer." **01b** |
| Bank, no UTR | "Enter the bank reference (UTR) for this transfer. A bank payment cannot be recorded without it." **01b** |
| Bank, bad UTR (not 6 to 30 letters or digits) | "The bank reference can have only letters and digits, 6 to 30 of them. Nothing was saved." **new** |
| Cash, no tick | "Tick that you hold the signed cash receipt. A cash payment cannot be recorded without it." **01b** |
| Cash, no receipt date | "Enter the date on the signed cash receipt." **01b** |
| Receipt date in the future or before accept | Same words as the Paid on rows, "receipt" in place of "paid" **new** |
| Slip already took the deduction | "A salary slip has already taken this deduction, so the payment record can no longer be changed. Nothing was changed." **new** |
| Clearing the record (empty date or mode on a change) | The "No date" and "No mode" rows above |
| Borrower not Active | "The payment cannot be recorded because the employee is no longer active. Nothing was saved. Any amount still owed goes in their Full and Final settlement." **new**, built on the existing `check_borrower_active` sentences |
| Create deduction with no payment recorded | "Record the payment first. The deduction starts only after you do. Nothing was saved." **new** |
| Same bank reference on another request of the company (⚠ DECISION (a), only if yes) | "This bank reference is already recorded on another request of this company. Check the reference. Nothing was saved." **new**. Never names the other request or person (PRIV-3) |

Dialog line above the buttons (client-side preview, the server decides and the toast says the server's month): open month "**The deduction will start with the Jan 2027 salary** (₹10,000 in one go)." Loan: "... (₹5,300 a month, Jan to Jun 2027)." Closed (amber): "**The salary for Jan 2027 is already closed.** The deduction will start with the Feb 2027 salary instead. Meena will see that month on the card." **01b**. Help line and toast: **01b** §5.2. The client works out the preview from the same slip query the Desk script already runs (`employee_advance_loans.js` L194-200); no new endpoint.

### 7.4 Confirm signed slip (HR, Desk, old loan on hold)
Order: (1) HR Manager of the row's company; (2) not the borrower (`access.is_own_record`); (3) the row is on hold (`is_on_hold`) and not released; (4) borrower Active; then inputs: (5) date signed: present, not in the future, not before the date the batch was confirmed (`alvoraa_open_confirmed_on`, date part); (6) how signed present; (7) witness present if Thumbprint, at most 140 characters; (8) file present, type and size valid (§7.6). **Every check runs before anything is written, including the file.** Then in one transaction: the File, the slip fields, the Additional Salary (7.1), the link, and a comment from fixed words. Refusals under (1)-(4) go through `access.refuse` with a rule id (SEC-5).

Refusals (each ends "Nothing was saved. The loan is still on hold."): no date "Enter the date Harpal signed the slip."; future "The date cannot be in the future. Today is 14 Dec 2026."; no choice "Choose how Harpal signed: signature or thumbprint."; thumbprint no witness "A thumbprint needs a witness. Enter the witness's name."; no file "Attach a scan or photo of the signed slip." (all **01b** §5.3). **New:** date before confirm "The date cannot be before {date}, when the balance was confirmed in Alvora."; wrong type "The file must be a PDF, JPG or PNG."; too big "The file is larger than 5 MB. Choose a smaller photo or scan."; witness too long "The witness name can have at most 140 characters."; not on hold / already released "This loan is not on hold."; borrower not Active "The slip cannot be confirmed because the employee is no longer active. Nothing was saved. Any amount still owed goes in their Full and Final settlement." Success toast: **01b** §5.3.

### 7.5 The employee card (01b §5.1; `page()` and `portal.js`)
`payout_state` changes meaning (it is worked out from the payment record, not the deduction):
- `none`: not accepted, declined, closed; an old row (not on hold); a loan that needs documents and has none received.
- `waiting_payment`: approved, accepted, no payment record (no `PAID_ON`, no submitted Payment Entry), and (advance, or loan without documents named, or loan with documents received). **Card words: 01b §5.1 "Advance/Loan, accepted, not paid".**
- `paid`: a submitted Payment Entry, or `PAID_ON` set. Card words: 01b "paid". The month comes from the existing `deduct_from` (the linked Additional Salary), never computed in the browser.
- New key `on_hold` (bool) and `slip_confirmed_on` (date) for old loans; chip "On hold" / "Repaying". Words 01b §5.1 rows 6 and 7.
- **A request with a live deduction and no payment record** (the unlawful legacy rows, found by the release-day count) keeps today's 175 card words, **not** the new promise "Nothing is taken from your salary". The new promise appears only when no deduction exists. (New edge case, §10.)
- Not sent to the browser, ever: UTR, receipt tick or date, how signed, witness, file name or URL (PRIV-1). Sent: payout state, paid on, mode (Cash / Bank transfer), first deduction month, "On hold", slip confirmed date.
- No month table before a payment is recorded (01b §5.1).

### 7.6 The scan (SEC-6, SEC-7, OPS-5, OPS-11)
Server sets `is_private = 1`. Type judged by content (PDF, JPEG, PNG signature bytes), not by name. At most 5 MB; if Frappe's `max_file_size` on a site is lower, the engineer states the value in `03` and the spec's 5 MB is reduced to it (OPS-11). File name is random, with no person's name. The File is **not attached** to the request; the request holds its name in `alvoraa_slip_file`. It is opened only through `open_slip_scan(name)`: HR Manager of the company, not the borrower, or Administrator; `Cache-Control: no-store`; one Access Log row per open; refusals through `access.refuse`. The direct file URL is refused to everyone except Administrator. `[inference from 01c; the engineer may find a cheaper mechanism that passes the same tests]`.

### 7.7 HR Desk (01b §5.2, 5.3) and Home (01b §5.5)
Bars, button labels ("Record payment", "Documents received" instead of "Documents received, start deduction", "Print acknowledgment slip", "Confirm signed slip", "Change payment record") and the old-loan line replace today's: **01b** verbatim. The Desk script's old-loan intro (L15, "This is a record only. Nothing is blocked if the answer is No.") is **removed**.
Home "Needs you", HR Manager of the company only, never about the HR person's own request, never an opening row (existing rule, `hr_home_rows` L1559):
- **Row 1, "accepted, payment not recorded".** Condition: accepted, not declined or not accepted, no payment record, borrower Active, not a loan that still waits for documents. Title: "Meena Rao accepted an advance of ₹10,000 on 10 Dec 2026, but payment is not recorded. Nothing is deducted until you record it." (**01b**; the loan variant says "a loan of"). Button [Open request] on the right. Stays until a payment is recorded. No dismiss.
- **Row 1b (existing meaning, kept).** Condition: payment recorded, no deduction (for example HR cancelled it). Title is today's "{0} accepted ... but no deduction was made. Open the request to decide." without the salary-slip sentence (the month rule no longer stops).
- **Row 2, "N old loans on hold".** One row per batch: "12 old loans are on hold until the signed slip is back. Nothing is being deducted from them." [Open list] opens the Desk list filtered to that batch, on-hold fields (`alvoraa_opening` = 1, `alvoraa_open_batch`, `alvoraa_open_signed` = 0, `alvoraa_slip_signed_on` not set, `alvoraa_deduction` not set). Goes at 0. Carries a count and a batch id only (PRIV-3).
- The existing "fully repaid" row is unchanged.

### 7.8 Import preview (01b §5.5)
Under the preview table: "**2 loans have no signed sheet. They will be on hold: shown, but nothing is deducted** until you confirm a signed acknowledgment slip for each. Those employees keep their full pay meanwhile." (**01b**, number worked out). New column "After confirming" shows **On hold** or **Deducted** per loan row (loss recoveries and incentives: blank). The typed-total confirm step is unchanged.

### 7.9 Owed list
`_owed_rows` (advance_opening.py L1323) also returns on-hold rows: `owed` = EMI × `alvoraa_open_left` (the balance), marked "On hold". The names view and the CXO totals both count them. [Brief §11: otherwise the list under-counts what employees owe.]

## 8 · Permission and visibility matrix

Rights on Employee Advance (from `ROWS`, advance_access.py L62-69, proven): Employee, Employee Self Service: read, create. Loan Approver: read, write, submit. HR Manager: read, write, create. **Change: HR Manager gains `print`. Nothing else changes.**

| Action | HR Manager of the request's company, not the borrower | Borrower | Loan Approver | HR Manager of another company | System Manager only | CXO / line manager | Guest |
|---|---|---|---|---|---|---|---|
| Record payment, change it | **Yes** | No | No | No | No | No | No |
| Create deduction (repair) | **Yes** (needs a payment record) | No | No | No | No | No | No |
| Confirm signed slip | **Yes** (row on hold, borrower Active) | No | No | No | No | No | No |
| Print the slip | **Yes** | No | No | No | No | No | No |
| Open the scan (reader) | **Yes**; Administrator | **No** | **No** | No | No | No | No |
| See UTR, receipt, witness on Desk or REST | Yes | Yes (reads own request) | Yes (reads the request) | No | No | No | No |
| See them on the card, Home, notices, logs, Error Log | No one | No | No | No | No | No | No |
| See date, way, month, "On hold" on the card | n/a | **Yes**, own only | n/a | n/a | n/a | n/a | n/a |

Row-level: company of the **request** (not the employee's current company), own record excluded. An HR Manager who is also System Manager gets every company, as on their Desk list today (01c §3 and §10; **needs the user's word, not accepted by anyone yet**).
**Negative cases (must fail on every door: Desk, REST, `frappe.client.set_value`, Data Import):** the borrower, even if HR, on their own request; a Loan Approver; HR of another company; a System Manager without HR Manager; anyone, for a leaver; anyone, once a slip took the deduction; the browser, for the amount, month or a `confirmed` flag.

## 9 · Epic and stories

**Epic: A deduction starts only when HR records the payment (advances and loans) or when HR confirms the signed slip (old loans), and every "no" ends with nothing deducted.**

| ID | Story | Pts | Prototype | Carries |
|---|---|---|---|---|
| US-1 | As **Anita (HR Manager)** I want accept and Documents received to start no deduction, so that no pay is taken before payment | 5 | P1, P2 | SEC-1, SEC-10; OPS-1; counsel 1 |
| US-2 | As **Anita** I want Record payment to ask for proof (a bank reference, or a signed-receipt tick and its date), so that a deduction needs a recorded payment | 3 | P2 | SEC-3, SEC-4, SEC-11; OPS-9, 13 |
| US-3 | As **Anita** I want the deduction to start in the first open salary month after I record, with no "go anyway", so that a closed month never blocks and never gets a deduction | 3 | P2 | SEC-4; D1 |
| US-4 | As **Anita** I want to change a payment record only until a slip has taken the deduction, and to give the proof again, so that a taken deduction cannot be rewritten | 3 | P2 | SEC-8; D2 |
| US-5 | As **Anita** I want an old loan marked "No" to be On hold with nothing deducted, so that nobody is charged without signing | 3 | P3 | SEC-2; counsel 2 |
| US-6 | As **Anita** I want to confirm a signed slip with its date, how it was signed, a witness for a thumbprint and a scan, so that the hold lifts and the deduction starts in one save | 5 | P3 | SEC-5; OPS-9 |
| US-7 | As **the company** I want the scan to be private and opened only by HR Managers of that company, so that a signature or thumbprint is not readable by the borrower or an approver | 5 | P3 | SEC-6, SEC-7; D4; OPS-5, 10, 11; PRIV-4 |
| US-8 | As **Anita** I want to print one English and Hindi slip for a held loan, so that Harpal can read it and sign on paper | 3 | P4 | SEC-12; PRIV-2; OPS-6, 12; D3 |
| US-9 | As **Meena / Harpal (employee)** I want my card to say plainly what is and is not taken from my pay, and when, so that I can object before payroll | 3 | P1 | PRIV-1; OPS-8 |
| US-10 | As **Anita** I want the Desk bars, buttons and the two Home reminders to say what is owed to me and what is waiting, so that I do not forget a payment record or a held loan | 3 | P2, P3, P5 | PRIV-3; OPS-14 |
| US-11 | As **Anita** I want the import preview to say which rows will be on hold, and the owed list to still show held loans, so that nothing is hidden | 2 | P5 | SEC-2 |
| US-12 | As **a leaver** I must not have anything taken at final settlement that the gate would refuse | 2 | none | SEC-9; Q5 |
| US-13 | As **an employee** I must not see anyone else's proof, and no log, notice or payload may carry the proof | 3 | none | PRIV-1, 3, 4; SEC-10, 11 |
| US-14 | As **the user** I want the release to be safe: count first, backup, no automatic fix, a written rollback, a timed release | 2 | none | OPS-3, 4, 14-18 |
| US-15 (⚠ optional) | As **HR** I want a bank reference already used on another request of my company to be refused, so that the cheapest fake reference is caught | 1 | none | Q-D; ⚠ DECISION (a) |
| | **Total committed** (US-1 to US-14) | **45** | | |
| | With the optional story | **46** | | |

INVEST: build order US-2 → 3 → 1 → 4 → 5 → 7 → 6 → 8 → 9 → 10 → 11 → 12 → 13 → 14. Nothing above 5. US-12 and US-13 are "must not" stories.

### YouTrack-ready table (not created; your call)
| Summary | Persona | Pts | ACs | Requirements |
|---|---|---|---|---|
| No deduction at accept or at Documents received | HR Manager | 5 | AC-1 to AC-8 | SEC-1, 10; OPS-1 |
| Record payment asks for proof | HR Manager | 3 | AC-9 to AC-24 | SEC-3, 4, 11; OPS-9, 13 |
| First open month rule | HR Manager | 3 | AC-25 to AC-31 | SEC-4; D1 |
| Change payment record until a slip took it | HR Manager | 3 | AC-32 to AC-36 | SEC-8; D2 |
| Old loan "No" is On hold | HR Manager | 3 | AC-37 to AC-43 | SEC-2 |
| Confirm signed slip | HR Manager | 5 | AC-44 to AC-55 | SEC-5; OPS-9 |
| Private scan, HR-only reader | Company | 5 | AC-56 to AC-65 | SEC-6, 7; OPS-5, 10, 11; PRIV-4 |
| Print the bilingual slip | HR Manager | 3 | AC-66 to AC-74 | SEC-12; PRIV-2; OPS-6, 12 |
| Employee card words | Employee | 3 | AC-75 to AC-85 | PRIV-1; OPS-8 |
| Desk words and Home rows | HR Manager | 3 | AC-86 to AC-95 | PRIV-3; OPS-14 |
| Import preview and owed list | HR Manager | 2 | AC-96 to AC-98 | SEC-2 |
| Leaver | Leaver / HR | 2 | AC-99 to AC-101 | SEC-9 |
| Must nots: privacy and logs | Employee | 3 | AC-102 to AC-108 | PRIV-1, 3, 4; SEC-10, 11 |
| Safe release | User | 2 | AC-109 to AC-116 | OPS-3, 4, 14-18 |
| Duplicate bank reference (⚠) | HR Manager | 1 | AC-117 | Q-D |

## 10 · Acceptance criteria

**Navigation keys.** Today is 14 Dec 2026 on the test site. All people are made up.
- **N-HR**: sign in as Anita Shah (HR Manager, Sample Retail Ltd, not a borrower). Desk → search "Employee Advance" → list → open the request named in the AC. Buttons are top right; the HR menu is the "HR" dropdown beside them.
- **N-EMP**: sign in as the borrower on a phone (Meena Rao for HR-ADV-00042, advance ₹10,000, accepted 10 Dec; Ravi Kumar for HR-ADV-00043, loan ₹30,000, 6 months, ₹5,300, company names "2 cancelled cheques"; Harpal Singh for HR-ADV-00077, old loan ₹18,000 left, ₹3,000, 6 months). ESS portal → **Request Advance** → the card.
- **N-HOME**: sign in as Anita. ESS portal → **Home** → the **Needs you** strip.
- **N-IMP**: sign in as the person who imports old loans, then the second person who confirms. ESS portal → the Old loans and advances page. `[UNVERIFIED — engineer confirms the click path from slice 174's spec]`
- **N-PRINT**: as N-HR, open HR-ADV-00077 → button **Print acknowledgment slip**.
- **Test oracle for "nothing deducted":** `frappe.db.count("Additional Salary", {"ref_docname": name, "docstatus": ["<", 2]})` = 0 and `alvoraa_deduction` empty; for a loan or old loan (which has no `ref_docname`), `alvoraa_deduction` empty and `al.loan_amount(employee, month)` = 0.
- **"Nothing was saved" oracle:** the request's `modified` unchanged and every new field empty.

### US-1 · No deduction at accept or at Documents received
- **AC-1** Given Meena's advance is approved, When Meena taps **Accept** on the Accept sheet, Then `alvoraa_accepted` = 1, `alvoraa_deduction` is empty, no Additional Salary refers to HR-ADV-00042, and her card chip says "Waiting for payment".
- **AC-2** Given a loan in a company that names no documents, When the borrower accepts, Then the same as AC-1.
- **AC-3** Given Ravi accepted and the company names "2 cancelled cheques", When Anita (N-HR, HR-ADV-00043) presses **Documents received**, Then `alvoraa_docs_received` = 1, `alvoraa_docs_received_on` = 14 Dec 2026, `alvoraa_deduction` is empty, and the bar says "Documents received on 14 Dec 2026. Deduction not started. It starts when you record the payment." (01b).
- **AC-4** Given an accepted advance with no payment record, When Anita calls Create deduction (HR menu), Then it is refused with "Record the payment first. The deduction starts only after you do. Nothing was saved." and no Additional Salary exists.
- **AC-5** Given a **draft** Payment Entry that refers to the request, When Anita calls Create deduction, Then it is refused as AC-4. Given a **submitted** Payment Entry that refers to it, Then the deduction is made with the 7.1 month. (Q-A default.)
- **AC-6** **Break test.** Remove the payment test from `_start_deduction`; AC-4 must fail. Restore it. (Evidence in `04`.)
- **AC-7** Given the loan button label, When Anita opens HR-ADV-00043 before the tick, Then the button reads **Documents received** (not "Documents received, start deduction").
- **AC-8** Given `test_portal_security_010.CEILINGS`, When it runs, Then the count for `advance_loans.py` is 3 and it passes; with the accept insert put back it fails.

### US-2 · Record payment asks for proof
- **AC-9** Given Meena accepted and Anita opens HR-ADV-00042, When she chooses **Record payment**, picks **Bank transfer**, leaves the reference empty and saves, Then "Enter the bank reference (UTR) for this transfer. A bank payment cannot be recorded without it." shows inside the dialog, the dialog stays open, and nothing was saved.
- **AC-10** Given Cash, When Anita does not tick "I hold the signed cash receipt from Meena", Then "Tick that you hold the signed cash receipt. A cash payment cannot be recorded without it." and nothing was saved.
- **AC-11** Given Cash and the tick, When the receipt date is empty, Then "Enter the date on the signed cash receipt." and nothing was saved.
- **AC-12** Given an empty Paid on date, Then "Choose the date you paid Meena." Given a date after 14 Dec 2026, Then "The date cannot be in the future. Today is 14 Dec 2026. Choose today or an earlier day." Given 9 Dec, Then "The date cannot be before 10 Dec 2026, when Meena accepted. Choose that day or a later day." Given no mode, Then "Choose Cash or Bank transfer." Each: nothing was saved.
- **AC-13** Given a loan with documents received on 14 Dec, When Paid on is 13 Dec, Then "The date cannot be before 14 Dec 2026, when the documents were received. Choose 14 Dec 2026 or a later day."
- **AC-14** Given UTR `<b>x</b>` or `12 34` or `AB12`, Then "The bank reference can have only letters and digits, 6 to 30 of them. Nothing was saved." Given `icic0098761`, Then it is stored as `ICIC0098761`.
- **AC-15** Given Bank with UTR `ICIC0098761` and Paid on 14 Dec 2026, When saved, Then `alvoraa_paid_on` = 2026-12-14, `alvoraa_paid_by` = "Bank transfer", `alvoraa_pay_ref` = `ICIC0098761`, and the toast says "Payment recorded: paid on 14 Dec 2026, by bank transfer. Deduction starts with the Jan 2027 salary. Meena's card now says so."
- **AC-16** Given Cash with the tick and receipt date 14 Dec, When saved, Then `alvoraa_receipt_held` = 1, `alvoraa_receipt_on` = 2026-12-14, `alvoraa_pay_ref` empty.
- **AC-17** Given a saved Bank record, When Anita changes it to Cash (AC-32), Then `alvoraa_pay_ref` is cleared; and from Cash to Bank, `alvoraa_receipt_held` and `alvoraa_receipt_on` are cleared.
- **AC-18** Given each new field, When Anita, a Loan Approver and a System Manager try `frappe.client.set_value`, a REST PUT and a Data Import "update" on it, Then each is refused and the stored value is unchanged. A REST insert of a request with any new field filled is refused.
- **AC-19** Given a call with extra `salary_month`, `amount` or `confirmed=1`, Then they are ignored: the Additional Salary amount and month are the stored request's and the 7.1 rule's.
- **AC-20** Given the deduction step throws after the proof is set, Then afterwards no proof is saved and no Additional Salary exists (one transaction).
- **AC-21** Given two database connections record the same payment at once, Then exactly one Additional Salary exists for the request; a second identical click on the same connection changes nothing and makes no second deduction.
- **AC-22** Given a live Payment Entry that refers to the request, When Anita records payment, Then the existing refusal ("A payment already exists for this request: …") shows and nothing is saved.
- **AC-23** Given each wrong caller (the borrower who is also HR, a Loan Approver, HR of another company, a System Manager only, the employee, Guest), When they call Record payment, Then each is refused, a line appears in the security log through the real `security` handler (not a patched one), and nothing changes.
- **AC-24** Given Record payment is called by GET, Then it is refused (POST-only, SEC-10).

### US-3 · First open month
- **AC-25** Given Jan 2027 has no submitted slip for Meena, When Anita records on 14 Dec 2026, Then the Additional Salary has `payroll_date` = 2027-01-01, amount ₹10,000, component "Advance Recovery", and the toast says "Jan 2027". For Ravi's loan: `from_date` = 2027-01-01, `to_date` = 2027-06-30, amount ₹5,300, component "Loan EMI".
- **AC-26** Given a submitted slip for Meena covering Jan 2027, When Anita opens the dialog, Then the amber line reads "The salary for Jan 2027 is already closed. The deduction will start with the Feb 2027 salary instead. Meena will see that month on the card." and, after saving, `payroll_date` = 2027-02-01. No "go on anyway" control exists.
- **AC-27** Given submitted slips for Jan and Feb 2027, Then `payroll_date` = 2027-03-01.
- **AC-28** Given a slip covers Dec 2026 only, Then the start is still Jan 2027 (the month **after** the record).
- **AC-29** Given the reply of Record payment, Then it has no key `needs_confirm`.
- **AC-30** Given Anita records on 14 Dec for money paid on 8 Dec (back-dated), Then the month is Jan 2027 (counted from the record date), and the card shows "Paid on 8 Dec 2026".
- **AC-31** Given a borrower whose date of joining is 1 Feb 2027, Then the loan's `from_date` = 2027-02-01 (existing joining-date rule kept).

### US-4 · Change payment record
- **AC-32** Given Meena's recorded Cash payment and no submitted slip includes the deduction, When Anita chooses **Change payment record**, picks Bank transfer, enters `ICIC0098761` and saves, Then the record is Bank with that reference, a Version row holds the old and new values and the user, and the Additional Salary name, month and amount are unchanged (R-2).
- **AC-33** Given the same, When she picks Bank with no reference, Then "Enter the bank reference (UTR)…" and nothing changes.
- **AC-34** Given a submitted Salary Slip with a Salary Detail whose `additional_salary` is the deduction, When Anita opens **Change payment record**, saves, Then "A salary slip has already taken this deduction, so the payment record can no longer be changed. Nothing was changed." shows and a security log line is written. **Control:** with the slip only a draft, the change is allowed.
- **AC-35** Given an empty Paid on or empty mode on a change, Then the No date / No mode refusal shows; the record is never cleared.
- **AC-36** Given REST PUT on Paid on, Then refused (AC-18).

### US-5 · Old loan on hold
- **AC-37** Given a confirmed batch with Harpal (Signed sheet held: No) and one Yes row, When the second person confirms, Then exactly one new Additional Salary exists, for the Yes row; Harpal's request is Live, submitted, `alvoraa_deduction` empty, `alvoraa_open_signed` = 0.
- **AC-38** Given Harpal on hold, Then `al.loan_amount("HR-EMP-Harpal", Jan 2027)` = 0 and a salary slip made on the test site for Jan 2027 has no "Loan EMI" line for him.
- **AC-39** Given Harpal had a plain "Loan EMI" Additional Salary before the import, Then it is cancelled or deleted at confirm as today, and its text is in `alvoraa_open_removed` (Q-E default).
- **AC-40** Given Harpal on hold, When Anita calls the ALV-659 change-monthly-amount preview and change, Then both are refused (no running deduction).
- **AC-41** Given N-HR, HR-ADV-00077, Then the amber bar reads "On hold. Nothing is deducted until a signed acknowledgment slip is confirmed. Harpal keeps his full pay while the loan is on hold. Print the slip, take it to Harpal, then confirm it here." and the chips read "On hold · Started before Alvora"; buttons **Print acknowledgment slip** and **Confirm signed slip** are on the right; the old line "This is a record only. Nothing is blocked if the answer is No." is gone.
- **AC-42** Given the same request as the borrower, a Loan Approver and HR of another company, Then the two buttons do not appear.
- **AC-43** Given a Yes row, Then it is deducted exactly as before (control; the residual risk A-6/W3 is named in §18).

### US-6 · Confirm signed slip
- **AC-44** Given Harpal on hold, When Anita chooses **Confirm signed slip**, enters date signed 14 Dec 2026, Signature, a 200 KB PDF, and saves, Then in one save: `alvoraa_slip_signed_on` = 2026-12-14, `alvoraa_slip_how` = Signature, `alvoraa_slip_confirmed_on` = 2026-12-14, `alvoraa_slip_file` is set, one Additional Salary exists with `from_date` = 2027-01-01, `to_date` = 2027-06-30, amount ₹3,000, `alvoraa_deduction` is set, a comment of fixed words was added, `alvoraa_open_signed` is still 0, and the toast reads "Signed slip confirmed. The hold is lifted: ₹3,000 a month starts with the Jan 2027 salary. Harpal's card now says so."
- **AC-45** Given Thumbprint with witness "Rekha Devi", Then it saves with the witness stored; given Signature with no witness, it also saves.
- **AC-46** Given each missing or bad input — no date; a future date; a date before the batch was confirmed; no choice; Thumbprint and no witness; no file; a witness of 141 characters — Then the refusal in 7.4 shows inside the dialog and **after each**: no new File row, no new file under `private/files`, no Additional Salary, `modified` unchanged, and "The loan is still on hold." is in the message.
- **AC-47** Given a second call after AC-44, Then "This loan is not on hold." and no second Additional Salary or File.
- **AC-48** Given two connections confirm at once, Then exactly one Additional Salary and one File exist.
- **AC-49** Given each wrong caller (HR of another company, the borrower who is HR, a Loan Approver, a System Manager only, the employee, Guest), Then each is refused with a real security log line and nothing changes.
- **AC-50** Given Jan 2027 is closed by a submitted slip, Then the deduction starts Feb 2027 and the toast names Feb 2027.
- **AC-51** Given a row that is not an opening row, or is a Yes row, Then Confirm signed slip refuses ("This loan is not on hold.").
- **AC-52** Given Harpal's deduction was later cancelled by hand, Then `is_on_hold` is true again and Confirm signed slip works (a held row whose link was cleared by `release_deduction`).
- **AC-53** Given the file is read before any write, Then a refused call leaves `private/files` as it was (same oracle as AC-46).
- **AC-54** Given Version rows are enabled (`ignore_version=False` in the test), Then the release leaves one Version row naming Anita and the new values (SEC-11).
- **AC-55** Given Harpal's request, Then the confirm-signed fields have no other write path: REST PUT, `set_value`, Data Import on `alvoraa_slip_signed_on` and the other slip fields are refused for HR Manager, Loan Approver and System Manager.

### US-7 · Private scan
- **AC-56** Given an upload sent with `is_private = 0`, Then the stored File has `is_private` = 1.
- **AC-57** Given an HTML file renamed `.pdf`, Then "The file must be a PDF, JPG or PNG." Given a 5.1 MB PDF, Then "The file is larger than 5 MB. Choose a smaller photo or scan." Given a real 4.9 MB JPG, Then it is accepted (if Frappe's `max_file_size` is lower, the engineer's stated value replaces 5 MB; `03` records it, OPS-11).
- **AC-58** Given the stored file, Then its name contains neither "Harpal" nor "Singh" nor the employee ID.
- **AC-59** Given the stored file URL, When the borrower, a Loan Approver, HR of another company, a line manager, a System Manager only, and a signed-out visitor each GET it, Then each gets 403 (or a login redirect for the visitor).
- **AC-60** Given the same six people call `open_slip_scan`, Then each is refused and a security log line is written.
- **AC-61** Given Anita (HR Manager of the company) calls `open_slip_scan`, Then the bytes come back with `Cache-Control: no-store` and exactly one Access Log row is written.
- **AC-62** Given the borrower and a Loan Approver each run `frappe.get_list("File")`, Then the scan's row is not listed.
- **AC-63** Given Anita uses the form's **Attach** on Harpal's request, Then it is refused. Given Anita attaches a file to an in-scope plain advance, Then it is allowed as today.
- **AC-64** Given the borrower opens the request's sidebar, a Version row and the comments, Then no file name or URL of the scan is visible.
- **AC-65** Given one File exists after AC-44, Then `alvoraa_slip_file` names it and no other File row for this request exists (PRIV-4).

### US-8 · The slip
- **AC-66** Given N-PRINT, Then the print preview is one A4 page with, in this order: the title "Legacy Loan Balance & Instalment Acknowledgment Slip" and its Hindi; company; employee name and ID; principal paid; balance still to pay; monthly deduction and months; interest ("No interest" or the rate); first deduction line "from the next salary month after HR confirms this slip"; the consent sentence; four boxes (signature; thumbprint, valid only with a witness; witness name and signature; date); "Read out to the employee in ___ by ___" with its Hindi; footer with the request number and the print date.
- **AC-67** Given a sample employee with a bank account, an Aadhaar value and a phone number, Then none of the three, and not `purpose`, appears in the rendered HTML.
- **AC-68** Given the rendered PDF, Then `pdffonts` lists an embedded font whose family covers Devanagari and `fc-list :lang=hi` in the image is not empty; **and** a tester looks at a rendered image of the page (`pdftoppm`) and sees real Hindi letters, not boxes. Both are needed (a font name alone does not prove the letters).
- **AC-69** Given the print stylesheet, Then body text is at least 12 pt (read from the Print Format CSS).
- **AC-70** Given `frappe.has_permission("Employee Advance", "print", doc, user=...)`, Then it is true for Anita, false for the borrower, a Loan Approver and HR of another company.
- **AC-71** Given a print, Then the File count is unchanged and no Communication exists (never stored).
- **AC-72** Given the consent sentence, Then it contains "I may check the figures before I sign" (English) and the Hindi has the same sentence. The sentence is **counsel's to approve (D3)**; see AC-114.
- **AC-73** Given a request that is not an opening row, Then the **Print acknowledgment slip** button does not show.
- **AC-74** Given the slip is printed for a held row, Then no date or month of the first deduction is printed except the words in AC-66.

### US-9 · Employee card (words from 01b §5.1)
- **AC-75** Given Meena before Accept, When she opens the Accept sheet on her phone, Then the bar reads "Nothing is taken from your salary until HR records that you were paid. HR will then tell you the salary month it comes off." and the note "Accept does not start any deduction. It tells HR you want the money."
- **AC-76** Given Meena accepted, not paid, Then the chip "Waiting for payment" and "You accepted on 10 Dec 2026. Nothing is taken from your salary until HR records that you were paid." and the amber bar "HR has not recorded your payment of ₹10,000 yet. If you have already been paid, tell HR."
- **AC-77** Given Meena paid (cash, 14 Dec, Jan 2027), Then the chip "Paid on 14 Dec 2026" and "Paid on 14 Dec 2026. ₹10,000 will come off your January 2027 salary, in one go. No interest." and the note "HR wrote down the date and way you were paid: cash. If this is wrong, tell HR before payroll."
- **AC-78** Given Ravi accepted, documents received 14 Dec, not paid, Then the card shows "Nothing is taken from your salary until HR records that you were paid. Your plan: ₹5,300 a month for 6 months, starting the month after HR records your payment." and **no month table**.
- **AC-79** Given Ravi paid by bank, Then "₹30,000 was paid to you on 14 Dec 2026, by bank transfer. ₹5,300 a month will come off your salary, Jan to Jun 2027." with the month table and the existing bottom note.
- **AC-80** Given Harpal on hold, Then the chips "On hold · Started before Alvora" and "Your balance is ₹18,000. ₹3,000 a month was planned. Nothing is being deducted from your salary yet." and the bar "HR will give you a slip to check and sign first. Nothing is taken from your pay until you have checked and signed. You do not need to do anything on this phone." No button asks anything of him.
- **AC-81** Given Harpal released, Then "HR confirmed your signed slip on 14 Dec 2026. ₹3,000 a month will come off your salary, from January 2027, for 6 months."
- **AC-82** Given a legacy request with a live deduction and **no** payment record, Then the card shows today's wording (the deduction exists) and **not** "Nothing is taken from your salary".
- **AC-83** Given the card payload for any state, Then it contains none of: UTR, receipt tick or date, how signed, witness, file name or URL (also AC-102).
- **AC-84** Given the card on the local bench (Network tab, phone profile), Then the before and after readings show a payload growth under 1 KB `[estimate, to be measured]` and the card load is within the 2.5 s p95 budget (`nfr-budget.md`). Reading is written in `04`.
- **AC-85** Given a request that was declined or not accepted, Then the card words are unchanged from today.

### US-10 · Desk words and Home
- **AC-86** Given N-HR, an accepted advance with no payment record, Then the bar reads "Meena accepted on 10 Dec 2026. Deduction not started. It starts when you record the payment." and the primary button is **Record payment**.
- **AC-87** Given a loan before documents, Then "Ravi accepted on 10 Dec 2026. Tick Documents received when you hold the 2 cancelled cheques. This does not start the deduction. Deduction not started. It starts when you record the payment." and button **Documents received**.
- **AC-88** Given after the record (cash), Then "Paid on 14 Dec 2026, by Cash. Signed cash receipt held, dated 14 Dec 2026. Deduction made: ₹10,000 in one go from Jan 2027 salary." and the **Change payment record** button in the HR menu. Bank: "…by Bank transfer. Bank reference ICIC0098761. Deduction made: …".
- **AC-89** Given N-HOME as Anita with Meena's accepted unpaid advance, Then the row "Meena Rao accepted an advance of ₹10,000 on 10 Dec 2026, but payment is not recorded. Nothing is deducted until you record it." with [Open request] on the right, no dismiss.
- **AC-90** Given Anita records the payment, Then the row is gone at the next Home load.
- **AC-91** Given Anita is herself the borrower of an unpaid advance, Then she does not see that row; the borrower-HR of another company does not see it either; a loan that still waits for documents and a borrower who has left produce no row.
- **AC-92** Given 12 on-hold loans in batch OB-2026-12-001, Then one row "12 old loans are on hold until the signed slip is back. Nothing is being deducted from them." with [Open list], opening the Desk list filtered to that batch and on-hold; after Anita confirms one, the row says 11; at 0 it is gone.
- **AC-93** Given a request with a payment recorded and its deduction cancelled, Then a row with today's "…but no deduction was made. Open the request to decide." appears, without a salary-slip sentence.
- **AC-94** Given the Home rows for an employee who is not HR of the company, Then none appears (existing HR-only gate, `hr_home_rows` L1559).
- **AC-95** Given one HR Manager with 40 unpaid advances, Then 40 lines for row 1 and one line per batch for row 2 (no line per person for old loans).

### US-11 · Import preview and owed list
- **AC-96** Given a file with 2 No rows (N-IMP, check step), Then under the preview table: "2 loans have no signed sheet. They will be on hold: shown, but nothing is deducted until you confirm a signed acknowledgment slip for each. Those employees keep their full pay meanwhile." and each loan row shows "On hold" or "Deducted" in the "After confirming" column.
- **AC-97** Given Harpal on hold, When Anita opens the owed list (old loans page), Then he is listed with owed ₹18,000, marked "On hold", and the total includes him; the CXO totals view includes him in the company cell.
- **AC-98** Given the typed-total confirm step, Then it is unchanged (control).

### US-12 · Leaver (Q5)
- **AC-99** Given Meena left (status not Active) with an accepted unpaid advance, When Anita records payment, Then "The payment cannot be recorded because the employee is no longer active. Nothing was saved. Any amount still owed goes in their Full and Final settlement." and no Additional Salary exists.
- **AC-100** Given Harpal left while on hold, When Anita confirms a slip, Then "The slip cannot be confirmed because the employee is no longer active…" and nothing is saved.
- **AC-101** Given a leaver with (a) an accepted unpaid advance and (b) a held old loan, When their Full and Final Statement is built, Then the receivable line for each request is 0 or absent (`paid_amount − (claimed + return)` with `paid_amount` 0, per `full_and_final_statement.py:348-357`) and no Additional Salary exists for either. (Proof of the inference in 01c SEC-9.)

### US-13 · Must nots
- **AC-102** Given planted values `SAMPLEUTR123456`, witness `SAMPLE WITNESS` and a scan, When `page()`, `get_requests_history`, `hr_home_rows`, `owed_today` and `confirm_view` are called by their proper users, Then none of the strings and no file name appears in any response.
- **AC-103** Given each refusal in SEC-3 and SEC-5 forced and one unexpected failure, Then a search of Error Log, the captured security handler and Notification Log finds none of the planted strings and not the loan purpose.
- **AC-104** Given the Home rows, Then they name a person and an amount only to HR Managers of that company; the on-hold row carries a count and a batch id.
- **AC-105** Given a call as the borrower, Then every new endpoint is refused and no field changes (the employee's own tap makes no deduction under their session).
- **AC-106** Given Anita's request to record on a request of HR-of-company-B, Then refused (company read from the **request**).
- **AC-107** Given an employee transferred to company B after the request was made, Then HR of the request's company A can still record, and HR of company B cannot.
- **AC-108** Given the new Custom Fields, Then none is in the list view or a report (read the field JSON).

### US-14 · Safe release (evidence is in the release note)
- **AC-109** Given the release day, Then the release note contains, per company, the three counts of §14 with date and time, run by the user, read-only. "Rows above 0 on (a) or (b)" stops the release until HR has decided each row (OPS-3, 4, 16).
- **AC-110** Given `bench migrate` on a site that has an unlawful row (accepted, live deduction, no payment; a "No" old loan with a live deduction), Then after migrate the row and its deduction are unchanged (no automatic fix).
- **AC-111** Given a backup taken with `bench --site all backup --with-files` immediately before the deploy, Then the release note lists each dump with its size; it states that no restore rehearsal was run (OPS-15).
- **AC-112** Given the first day after release, Then the release note records that the two Home rows show sensible counts and the Error Log has no new entry from Record payment or Confirm signed slip (OPS-14).
- **AC-113** Given the rollback plan, Then the release note names both cases: before rows exist, redeploy the previous tag with migrations off (tag confirmed to exist); after rows exist, **do not roll back**: HR stops accepting, every on-hold and "accepted, payment not recorded" row is listed first, fix forward (OPS-17).
- **AC-114** Given D3, Then **before any real slip is printed** the release note holds the user's written confirmation that counsel approved the English consent sentence and a native reader checked the Hindi (the prototype's Hindi is machine-drafted).
- **AC-115** Given the diff, Then `deploy/nginx.conf` is unchanged (OPS-10); if the engineer changes it, `scripts/check_nginx_parses.sh` ran first.
- **AC-116** Given the release date, Then the release note records that DTC and Grace had no submitted salary slip for the current month on release day and that the release is not in a payroll run or the last days of the month (OPS-18).

### US-15 (⚠ only if the user says yes to Q-D)
- **AC-117** Given Meena's advance recorded with UTR `ICIC0098761`, When Anita records Ravi's payment with `icic0098761` in the same company, Then "This bank reference is already recorded on another request of this company. Check the reference. Nothing was saved." and the message names neither request nor person. The same reference in another company is allowed. A **change** of Meena's own record to the same value is allowed.

### Persona scenarios and remaining
Covered above; the mapping is in the traceability table, §20.

## 11 · Edge cases (each has an AC above)

| Case | Rule | AC |
|---|---|---|
| Payroll closes before payment is recorded | First open month (7.1) | AC-26, 27 |
| Back-dated payment (paid 8 Dec, recorded 14 Dec) | Month from the record date | AC-30 |
| Mid-period joiner (joins 1 Feb) | Existing joining-date rule kept | AC-31 |
| Leaver, unpaid advance or held loan | Refuse; Full and Final by hand; stock F&F reads 0 | AC-99 to 101 |
| Double click, two HR users | Row lock plus "already exists" check | AC-21, 48 |
| Concurrent confirm of a hold | One deduction, one File | AC-48 |
| Employee changes company after the request | Company is the request's | AC-107 |
| Borrower who is also HR | Refused on every HR step, including the scan | AC-23, 49, 60 |
| Legacy row: live deduction, no payment | Card keeps today's words; count at release; HR decides | AC-82, 109, 110 |
| A hold row whose deduction was cancelled by hand | Reads as on hold again | AC-52 |
| A slip took the deduction, record must change | Refused; HR cancels the slip/deduction by existing steps | AC-34 |
| Money recorded but never paid | No clear path (Q-F, open) | none: see §18 |
| Employee left before the slip | On hold for ever | AC-100 |
| Disputed balance | Stays on hold; no screen (Q6, the user's decision) | AC-80 (nothing lifts it except Confirm) |
| Cancelled request, amended request | Unchanged by this slice. `refuse_amend_of_loan_deduction` (L1629) and `release_deduction` (L1638) untouched. Not checked beyond that | none |
| Bulk import of 412 loans | Batch row on Home; one print per click | AC-92, 95 |
| Holidays, time zones | Not engaged: the rule uses salary months and the site date | n/a |
| Multi-branch | Not engaged (company scope only) | n/a |

## 12 · Non-functional (from `nfr-budget.md` and 07 §3)
- **Volume.** About 495 people at DTC (memory note, not re-checked); a few hundred old-loan rows once; a handful of advances a month. **Not checked** on data.
- **Card.** No new query: new fields go into the existing `get_all` in `page()`; the Home on-hold row is one grouped query, and the slip query in `hr_home_rows` is removed (net neutral, inferred). Budget 2.5 s p95 on 3G; before and after readings (AC-84, OPS-8).
- **Print.** One A4 page in the web request: 1 to 3 s `[estimate, not measured]`. No batch PDF (OPS-2); a timed test on 10 and 50 slips is **not adopted** now because batch printing is not promised (OPS-7, Consider).
- **Upload.** 5 MB, PDF/JPG/PNG, checked on the server (OPS-5, 11). About 200 MB of volume a year at most `[estimate]`.
- **Jobs.** None. No new queue.
- **Retention.** Counsel's 5 years after settlement is **recorded, not built** (the user, 13 Dec). The request points at its one File so a later purge finds it (PRIV-4).
- **Personal data.** Class table in §17. The scan is the most sensitive item.
- **Rate limits and nginx.** None new (OPS-9, 10).

## 13 · Notifications and messages
**None new.** Verified: `record_payment` (L1505-1553) sends nothing; `_notice` is called only for send, approve, decline, accept, not-accepted and lapse. The user's decision: the card's words carry "Paid on…", and a new push message is later work. The accept notice to HR keeps its text "An approved advance or loan was accepted. Please collect the documents and pay it." (`N_ACCEPTED`, L146); I did not change it. Nothing carries a UTR, witness or file name (PRIV-3).

## 14 · Migration, backfill and release-day count
- **Fields:** the 8 Custom Fields come from `FIELDS` through `after_migrate` (L316 and hooks L999). Nothing is backfilled. **No existing row is changed.**
- **Rows already in the unlawful state:** not fixed by any patch (OPS-4). A "No" old loan with a live deduction becomes On hold the moment HR cancels its Additional Salary (the link clears, AC-52); then Confirm signed slip remakes it. An accepted advance with a live deduction and no payment: HR decides per row (the user's word per row).
- **Count (OPS-16), read-only, run by the user per company** (field and table names proven from `FIELDS` and the constants; run against the site's database through the bench shell, never an UPDATE):
  - **(a)** `SELECT company, COUNT(*) FROM \`tabEmployee Advance\` WHERE docstatus = 1 AND alvoraa_accepted = 1 AND alvoraa_declined = 0 AND alvoraa_not_accepted = 0 AND IFNULL(alvoraa_opening,0) = 0 AND IFNULL(alvoraa_deduction,'') <> '' AND alvoraa_paid_on IS NULL AND IFNULL(paid_amount,0) = 0 GROUP BY company;`
  - **(b)** the same with `alvoraa_opening = 1 AND alvoraa_open_signed = 0 AND IFNULL(alvoraa_deduction,'') <> ''` (no paid_on test).
  - **(c)** `... alvoraa_opening = 1 AND alvoraa_open_signed = 0 GROUP BY company` (all old loans that become On hold).
  - **(d)** of (a) and (b), how many deductions are already on a submitted slip: join `tabSalary Detail` (`additional_salary`, `salary_detail.json:204`) to `tabSalary Slip` with `docstatus = 1`. **If (d) is above 0, the release stops** (brief kill criterion; a repay decision for the user and counsel).
  - Counts go in the release note **per company only**. The per-row list goes to that company's HR Manager directly, never into git or a slice doc (PRIV-4).
- **Rollback:** see AC-113. The new fields can stay; the old code ignores them.

## 15 · Localisation and accessibility
- Every screen string through `_()`; screens stay English (ALV-462: all users are `en`, memory note not re-checked). Dates "14 Dec 2026"; money "₹10,000" through the existing `rupees()` helper (L329).
- **The slip is bilingual in the Print Format itself** (English and Hindi, always, whatever the user's language), not through the translation file. Hindi needs a font that wkhtmltopdf can find: proven missing in the image on 13 Dec (OPS-12). Add one font package line in `deploy/Dockerfile` **or** load a font file in the Print Format; the proof is AC-68, a rendered page. Package name `[UNVERIFIED — engineer confirms, for example a Noto Devanagari or Lohit package]`.
- **Hindi text is machine-drafted** and needs a native reader and counsel's approval before any real print (D3, AC-114).
- Accessibility per 01b §7: labels on every field; errors in `role="alert"` with focus on the field at fault; status in `role="status"`; tap targets 44 px; colour never the only signal (every chip and bar has words). `[read in the prototype CSS, not measured on a render]`.
- Frontline worker with no login: sees nothing on a phone and needs no action; the paper slip and a word from HR are the whole interface. A reader who cannot read: the line "Read out to the employee in ___ by ___".

## 16 · Audit and traceability of data
- Every write goes through `_write` (`advance_loans.py` L1282) so a Version row holds who, when, and old and new values (SEC-11; AC-54). The release also adds a comment of fixed words, the date and the way.
- Opening the scan writes an Access Log row (AC-61).
- **Refusals are logged through `access.refuse`; but memory says every `security.log` has been 0 bytes (ALV-391).** I did not re-check this. So the Version rows and comments are the audit, not the security log (OPS-13). AC-23 and AC-49 read the real handler to find out whether the log works here.
- A year later: Version rows give who recorded or changed what and when; the comment gives who released a hold; the Access Log gives who opened a scan.

## 17 · Compliance-impact sub-analysis (built on `01c`; I am not a lawyer)

### 17.1 Data touched
| Field / object | Sensitivity | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Bank reference (UTR) | sensitive (pay) | Proof a bank payment happened before a deduction | employment obligation under counsel's reading of Code on Wages s.18 `[not legal advice]` | **Yes**. Impossible without it: counsel's trigger is "bank UTR / disbursal entry" |
| Signed-receipt tick and receipt date | sensitive (pay) | Proof of a cash payment | same | **Yes**, same reason ("signed cash-receipt timestamp") |
| Signed on, how, witness name, confirmed on | sensitive; the witness is a **third person's name** | Fresh acknowledgment before the first deduction (counsel answer 2) | same | **Yes**. Needed for the thumbprint rule |
| **Signed slip scan** | **most sensitive: a signature or thumbprint image tied to a debt** | Evidence in a dispute or audit | same | **Yes**. Counsel: "uploads a scan of the signed slip" |
| Printed slip | sensitive (name, ID, balance) | Paper for the signature | same | No storage; made in the request, never saved |
| Paid on, Paid by (175) | sensitive (pay) | Now also part of the gate | unchanged | No |

Not collected: bank account number, Aadhaar, phone, address (PRIV-2).

### 17.2 Obligations engaged
| Obligation | Source | What this slice must do | Feature that does it |
|---|---|---|---|
| No recovery of an advance before it is paid | Counsel 13 Dec, answer 1 (Code on Wages s.18, counsel's reading) | Deduct only after recorded proof | US-1, 2, 3 |
| Fresh written acknowledgment before the first deduction of an old loan | Counsel, answer 2 (ss.18(2)(f), 21) | Hold until a signed slip is confirmed | US-5, 6, 8 |
| Access control and logs on personal data | DPDP s.8(5), Rule 6(1)(b),(c) (per 01c; baseline phase-in about 13 May 2027) | HR-only scan, Access Log | US-7 |
| Accuracy where data drives a decision about a person | DPDP s.8(3) (per 01c) | The signed slip is the accuracy check | US-6 |
| Retention 5 years after settlement; the 50% cap | Counsel, answers 3 and 4 | **Out of scope** (the user) | none. `compliance-feature-map.md`: not re-read for this slice |

### 17.3 Visibility delta
**New visible things:** the UTR, receipt and witness fields to readers of the request (borrower, Loan Approvers, HR of the company, on Desk and REST; 01c §10 accepts this). The employee sees, on their own card only: date, way (Cash or Bank transfer), first deduction month, "On hold", slip-confirmed date. **Negative cases:** the borrower and Loan Approvers must **not** open the scan; no other employee, line manager or CXO sees any of it; HR of another company sees nothing; nothing goes into a log, notice or Home row but a count.

### 17.4 Decision automation
The system does not decide to deduct. A deduction is made only after a named HR Manager records a payment or confirms a signed slip. The employee is told on their card; they contest by telling HR before payroll (the card says so). **The gate is not a control against a dishonest HR person** (⚠ DECISION (b)).

### 17.5 Retention and deletion
Nothing changes in this slice. New data lives as long as the request. Counsel's 5-year rule is recorded, not built. No purge job exists for Employee Advance (175 `06`). The one `alvoraa_slip_file` pointer means a later purge finds the scan.

### 17.6 ⚠ Open compliance questions
| Question | Who decides | What it blocks |
|---|---|---|
| Do loans follow the advance rule? (built "yes", safer) | Counsel via the user | Final words; not the build |
| Is a "Yes, signed sheet held" row enough without a fresh slip? (Q4) | Counsel via the user | Whether Yes rows stay as they are. **Until answered, typing "Yes" skips the hold** |
| Is a thumbprint image "biometric information" under the SPDI Rules 2011? | Counsel | Wording only; the controls are already the strictest |
| Consent sentence (English) and Hindi | Counsel; a native reader | Any real slip print (AC-114) |

### 17.7 AI features
None. No prohibition engaged.

## 18 · Decisions and open questions

**Standing instruction:** the user said "go with your recommendations". Every default below is **recommended, awaiting the user's confirmation** unless marked ⚠.

| ID | Question | Spec default | Owner | What it blocks | Decision |
|---|---|---|---|---|---|
| ⚠ **Q-D / (a)** | Refuse a bank reference already used on another request of the same company? | **Yes, build** (US-15). Risk: one UTR can legitimately cover a bulk transfer; HR then cannot record the second person. Adds a refusal not in the prototype | The user | US-15 only | **⚠ DECISION: needs the user's explicit yes** (recommend yes) |
| ⚠ **(b)** | Accept that the gate rests on HR's own word (a typed UTR or a ticked receipt)? | **Accept**, with the mitigation that the card shows date, way and month (AC-77) and the employee can tell HR before payroll. No push message (the user's decision) | The user | The residual-risk statement in 01c §10 | **⚠ DECISION: needs the user's explicit yes** (recommend accept) |
| ⚠ **(c)** | "Yes" typed in the import file skips the hold | Named open risk; no control built | The user with counsel (Q4) | Whether Yes rows need a slip too | **⚠ OPEN until counsel Q4** |
| Q-A | A submitted Payment Entry is a recorded payment, but Record payment refuses while one exists | HR uses Create deduction (gated). No Payment Entry cancel hook | The user | AC-5 | recommended — awaiting the user's confirmation |
| Q-B | A leaver paid before they left | Refuse the whole save; nothing deducted; hand settlement | The user | AC-99 | recommended — awaiting the user's confirmation |
| Q-C | Clearing a payment record while a deduction lives | Refused. Change only | The user | AC-35 | recommended — awaiting the user's confirmation |
| Q-E | Plain Loan EMI rows removed at confirm for a held person | Keep removing; nothing deducted without a signature | The user | AC-39 | recommended — awaiting the user's confirmation |
| Q-F (new) | A payment recorded by mistake, deduction cancelled | **No screen.** Alvora team data fix on request. Not built (prototype parity) | The user | none | recommended — awaiting the user's confirmation |
| R-1 | Create deduction loses its month box | As §3 | The user | AC-4 | recommended — awaiting the user's confirmation |
| R-2 | Change payment record does not move the deduction month | As §3 | The user | AC-32 | recommended — awaiting the user's confirmation |
| Q1 | Punjabi on the slip? | Hindi and English only (the user's decision) | The user | none | decided |
| Q3 / Q4 / Q6 | Counsel on loans, on "Yes" rows; a dispute screen | Built "yes" for loans; Yes rows unchanged; no dispute screen | Counsel / the user | none of the build | decided / open |
| System Manager with HR Manager sees every company's scan | Pre-existing scope rule | Accept as on their Desk list | The user | none | **needs the user's word; not accepted by anyone yet** |

OPS decisions (07 §1-3): every item below is **recommended — awaiting the user's confirmation** except where the table says "not adopted".

| OPS | Meaning in this spec | AC | Decision |
|---|---|---|---|
| OPS-1 | Deduction moves into Record payment; no hook or job | AC-1 to 6, 20 | recommended — awaiting the user's confirmation |
| OPS-2 | Slip is a Print Format; HR prints one at a time; no 412-page PDF | AC-66, 95 | recommended — awaiting the user's confirmation. Batch print: later (the user's decision) |
| OPS-3 | Read-only count before release | AC-109 | recommended — awaiting the user's confirmation |
| OPS-4 | No automatic fix in migrate | AC-110 | recommended — awaiting the user's confirmation |
| OPS-5 | Private scan, 5 MB, PDF/JPG/PNG, anonymous fetch refused | AC-56 to 59 | recommended — awaiting the user's confirmation |
| OPS-6 | Local test print with Hindi, timed | AC-68 | recommended — awaiting the user's confirmation |
| OPS-7 | Time 10 and 50 slips | none | **not adopted now**: batch printing is not promised (Consider, P3). The user may overrule |
| OPS-8 | Before/after card reading | AC-84 | recommended — awaiting the user's confirmation |
| OPS-9 | Safe to click twice; no new rate limit | AC-21, 48 | recommended — awaiting the user's confirmation |
| OPS-10 | No nginx change | AC-115 | recommended — awaiting the user's confirmation |
| OPS-11 | Server-side upload limits; state Frappe's `max_file_size` | AC-57 | recommended — awaiting the user's confirmation |
| OPS-12 | Hindi font in the image, proof by a rendered page | AC-68 | recommended — awaiting the user's confirmation |
| OPS-13 | Who, when, outcome in Version/Comment; never log the proof | AC-54, 103 | recommended — awaiting the user's confirmation |
| OPS-14 | Day-one check of the two Home rows and the Error Log | AC-112 | recommended — awaiting the user's confirmation |
| OPS-15 | Backup before release | AC-111 | recommended — awaiting the user's confirmation |
| OPS-16 | Release-day count with exact fields | AC-109, §14 | recommended — awaiting the user's confirmation |
| OPS-17 | Rollback in two cases; fix forward | AC-113 | recommended — awaiting the user's confirmation |
| OPS-18 | Timing before the next payroll | AC-116 | recommended — awaiting the user's confirmation |

## 19 · Assumptions
- `[ASSUMPTION]` HR Managers can attach a file to Employee Advance through our own endpoint (the scan is inserted by the server with `ignore_permissions`, which gets its own line in the security register, SEC-10). Not checked.
- `[ASSUMPTION]` Only the "HR records the paid date" payout mode exists (`PAYOUT_MODE` has one option, L131-132, proven).
- `[ASSUMPTION]` "Local language" means Hindi at DTC.
- `[ASSUMPTION]` The deduction link of an opening row can be cleared by `release_deduction` through `_write` without tripping `_guard_opening` (L616-624, flag `alvoraa_server_write`). Read, not run; AC-52 proves it.
- `[ASSUMPTION]` Fieldnames in §6.1 are proposals; the engineer may rename within the `alvoraa_` style.
- Counsel's note that DTC shop-floor staff lack logins conflicts with the memory note that all 495 can upload documents; neither re-checked. Not needed: the design needs no employee login.

## 20 · Traceability

### Counsel
| Source | Story | ACs | Status |
|---|---|---|---|
| Answer 1: no deduction before payment; trigger is payment confirmation; roll to next cycle | US-1, 2, 3 | AC-1 to 8, 25 to 28 | covered |
| Answer 2: fresh acknowledgment before the first deduction of an old loan | US-5, 6, 8 | AC-37, 38, 44 | covered |
| Answer 3 (50% cap) | none | none | **not adopted: out of scope, the user, 13 Dec** |
| Answer 4 (retention) | none | none | **not adopted: out of scope, the user, 13 Dec** |
| Follow-up: setting "Allow before payment" | none | none | **not adopted, the user, 13 Dec (brief §5)** |
| Follow-up: HR override without a signature | none | none | **not adopted, the user, 13 Dec (brief §5)** |
| Follow-up: app "Confirm Balance & EMI" | none | none | **not adopted, the user (brief §5)** |

### Brief (`01-product-brief.md`)
| Line | Story | ACs | Status |
|---|---|---|---|
| §3 In 1: no deduction until payment recorded; one save | US-1, 2 | AC-1 to 8, 20 | covered |
| §3 In 2: proof (UTR; tick plus date) | US-2 | AC-9 to 19 | covered |
| §3 In 3: closed month moves to next, no "Go on anyway" | US-3 | AC-26, 27, 29 | covered |
| §3 In 4: On hold; release with date, how, witness, scan | US-5, 6 | AC-37 to 55 | covered |
| §3 In 5: one printed slip, English and Hindi | US-8 | AC-66 to 74 | covered |
| §3 In 6: the words | US-9, 10 | AC-75 to 95 | covered |
| §3 In 7: Home reminders | US-10 | AC-89 to 95 | covered |
| §3 In 8: release-day count | US-14 | AC-109 | covered |
| §5 two overrides not built | none | none | **not adopted, the user** |
| §6 loans follow the advance rule | US-1, 2 | AC-3, 78, 79 | covered; counsel Q3 open, not blocking |
| §7 Q1 Hindi + English only, "Read out in ___" line | US-8 | AC-66 | covered |
| §7 Q2 tick for cash, scan for old loan | US-2, 6 | AC-10, 44 | covered |
| §7 Q3 count mandatory | US-14 | AC-109 | covered |
| §7 Q4 reuse existing Home row | US-10 | AC-89, 93 | covered |
| Decision: push notice reuse if exists | none | none | **not adopted: none exists (verified); card words carry it** |
| Decision: leavers, nothing the gate refuses | US-12 | AC-99 to 101 | covered |
| Decision: disputed balance stays on hold | US-5 | AC-80 | covered (no screen, by decision) |
| §9 WOW: the two plain sentences | US-9 | AC-75, 77 | covered |
| §10 measure: 0 deductions with no payment | US-14 | AC-109 | covered |
| §10 measure: 0 held loans deducted | US-5, 14 | AC-37, 109 | covered |
| §10 measures: days accept to recorded; held over 30 days | none | none | **gap: "measure first / a falling number". Dates exist on the record; no report is built (not adopted, nothing asks for one)** |
| §13 risk 2/3: half save, double click | US-2 | AC-20, 21 | covered |
| §13 kill criteria | US-14 | AC-109 | covered (stop rule) |

### Prototype v1 (`01b` §5; screens P1 to P5)
| Screen | Story | ACs | Status |
|---|---|---|---|
| P1 Employee card and Accept sheet (7 states) | US-9 | AC-75 to 85 | covered |
| P2 HR Desk, bars and Record payment dialog, refusals | US-2, 3, 4, 10 | AC-9 to 36, 86 to 88 | covered |
| P3 HR Desk old loan on hold and Confirm dialog | US-5, 6 | AC-41, 44 to 55 | covered |
| P4 Printed slip | US-8 | AC-66 to 74 | covered |
| P5 HR Home and import preview | US-10, 11 | AC-89 to 96 | covered |
| D1 month rule | US-3 | AC-25 to 28 | covered |
| D2 change until a slip took it | US-4 | AC-32 to 36 | covered (R-2 deviation flagged) |
| D3 counsel wording | US-14 | AC-114 | covered |
| D4 scan HR-only | US-7 | AC-59 to 62 | covered |
| 01b §10 items 1 to 8 | US-1 to 11 | AC-1, 9 to 19, 26, 21, 37 to 55, 75 to 98, 66, 96 | covered |
| 01b §11 not in this slice | none | none | **not adopted, the user's decision** |

### SEC and PRIV (`01c`)
| ID | Story | ACs | Status |
|---|---|---|---|
| SEC-1 gate inside `_start_deduction` | US-1 | AC-1 to 6 | covered |
| SEC-2 held row has no deduction | US-5 | AC-37 to 40 | covered |
| SEC-3 proof checked on the server, not by other doors | US-2 | AC-9 to 19 | covered |
| SEC-4 one save, server picks month | US-2, 3 | AC-19 to 21, 25 to 29 | covered |
| SEC-5 release by the right person, complete proof | US-6 | AC-44 to 55 | covered |
| SEC-6 scan private, HR-only reader | US-7 | AC-56 to 62, 64, 65 | covered |
| SEC-7 no sidebar attach on an old loan | US-7 | AC-63 | covered |
| SEC-8 change only before a slip | US-4 | AC-32 to 36 | covered |
| SEC-9 leaver | US-12 | AC-99 to 101 | covered |
| SEC-10 endpoints POST-only, ceiling 4 to 3 | US-1, 13 | AC-8, 24, 105 | covered |
| SEC-11 who, when, with what | US-6, 13 | AC-54, 103 | covered |
| SEC-12 HR Manager prints, slip never stored | US-8 | AC-70, 71 | covered |
| PRIV-1 no payload carries the proof | US-9, 13 | AC-83, 102 | covered |
| PRIV-2 slip carries least data | US-8 | AC-67 | covered |
| PRIV-3 nothing new in logs or notices | US-13 | AC-103, 104 | covered |
| PRIV-4 one File, findable; counts only in release note | US-7, 14 | AC-65, 109 | covered |
| 01c Q-A, Q-B, Q-C, Q-E | US-1, 12, 4, 5 | AC-5, 99, 35, 39 | covered, defaults awaiting the user |
| 01c Q-D | US-15 | AC-117 | covered, ⚠ awaiting the user's yes |
| 01c residual risk: HR's word | US-9 | AC-77 | covered by mitigation only, ⚠ awaiting the user's yes |
| 01c residual risk: "Yes" typed (A-6, W3) | none | AC-43 (control only) | **gap by design: open until counsel Q4** |
| 01c W1 hand-made deductions | none | none | **gap: pre-existing security debt, needs an owner** |
| 01c W2 rollback after release | US-14 | AC-113 | covered |

### OPS (`07` §1-3)
| ID | ACs | Status |
|---|---|---|
| OPS-1 | AC-1 to 6 | covered |
| OPS-2 | AC-66, 95 | covered |
| OPS-3, 4 | AC-109, 110 | covered |
| OPS-5 | AC-56 to 59 | covered |
| OPS-6, 12 | AC-68 | covered |
| OPS-7 | none | **not adopted now (Consider, P3); the user may overrule** |
| OPS-8 | AC-84 | covered |
| OPS-9 | AC-21, 48 | covered |
| OPS-10 | AC-115 | covered |
| OPS-11 | AC-57 | covered |
| OPS-13 | AC-54, 103 | covered |
| OPS-14 | AC-112 | covered |
| OPS-15 | AC-111 | covered |
| OPS-16 | AC-109, §14 | covered |
| OPS-17 | AC-113 | covered |
| OPS-18 | AC-116 | covered |

### Persona scenarios (brief §11, plus two I added)
| Scenario | Heading | AC | Status |
|---|---|---|---|
| Payroll closes before payment recorded | Cross-functional | AC-26, 27 | covered |
| Employee leaves with unrecorded payment or a hold (Q5) | Cross-functional | AC-99 to 101 | covered |
| Manager or company changes mid-flow | Cross-functional | AC-106, 107 | covered |
| Held loans vanish from the owed list | Cross-functional | AC-97 | covered |
| Rollback after rows exist | Cross-functional | AC-113 | covered |
| HR pays first, records days later | Usage bias | AC-30 | covered |
| HR one person, 40 slips | Usage bias | AC-95 | covered; batch print **not adopted (later, the user)** |
| Shop-floor worker, no login | Usage bias | AC-80, 44 | covered (the release needs no employee session) |
| Hindi-first reader | Usage bias | AC-66, 68 | covered; Punjabi **not adopted (the user)** |
| First slip already submitted | Usage bias | AC-26 | covered |
| HR ticks "receipt held" for money never paid | Psychology | AC-77 (mitigation) | covered by mitigation; ⚠ (b) awaiting the user's yes. Extra push notice: **not adopted (the user)** |
| Pressure to sign on the spot | Psychology | AC-72 | covered (words); counsel approves (AC-114) |
| "If I do not sign, will my loan vanish?" | Psychology | AC-80 | covered (words); counsel approves (AC-114) |
| Disputed balance | Psychology | AC-80 | covered (stays on hold, no screen, by decision) |
| Hold feels like distrust | Psychology | AC-80 | covered (words from 01b) |
| **Added:** concurrent HR users | Cross-functional | AC-21, 48 | covered |
| **Added:** borrower who is also HR | Usage bias | AC-23, 49, 60 | covered |

### Gaps listed
1. Measures "days to record" and "held over 30 days" have no report (not adopted; nobody asked).
2. "Yes" rows (A-6, W3): open until counsel Q4.
3. W1 hand-made deductions: pre-existing, no owner.
4. A payment recorded in error cannot be cleared (Q-F).
5. N-IMP navigation unverified.

## 21 · Subtract pass
Read once more asking what can go. **Removed from this spec:** a stored "on hold" status field; a "signed" flip on `alvoraa_open_signed`; a new endpoint for the dialog's month preview (the client reuses the slip query); a bound of 12 on the month search; a new push message; a report for the two measures; a payment-entry cancel hook; a month box on Create deduction; the month-moving on a changed record. **Kept:** 8 fields, one reader, one Print Format, one font line. I am not asking anything to be added to the prototype except the six refusal sentences in 7.3 and 7.4 marked **new**.

## 22 · Ready check (`definition-of-ready-done.md`)

| Box | Status |
|---|---|
| Brief approved by the user (13 Dec) | ✔ |
| Prototype reviewed and agreed (13 Dec) | ✔ |
| `01c` written, SEC and PRIV numbered | ✔ |
| `07` §1-3 written, OPS numbered | ✔ |
| Gap analysis done, verdict per requirement | ✔ |
| Every story has ACs, points, linked SEC/PRIV/OPS | ✔ (14 committed stories, 45 points, 117 ACs) |
| Every AC has an observable oracle and a navigation key | ✔ (N-IMP path unverified) |
| Traceability table: every brief line, screen, SEC, PRIV, OPS, scenario has an AC or the user's decision | ✔ with the gaps listed above |
| Persona scenarios carried | ✔ 15 of 15 plus 2 added; each has an AC or a decision |
| Open questions have an owner and a blocked item | ✔ |
| Two ⚠ items need the user's explicit yes | ⚠ **open** (Q-D, residual risk b) |
| Counsel's approval of the slip words and a native Hindi reader | ⚠ **open; blocks any real print, not the build** |
| Run on a real site | ✘ not done: nothing was run; every line number was read, no test executed |

**Ready: yes for the build, with two conditions.** The two ⚠ decisions and the counsel wording do not block the build of the committed stories (US-15 waits for its yes). The slice must not go to DTC or Grace until the release-day count (§14), the backup, and counsel's wording (AC-114) are done.

## Handoff note
For the engineer: start with `_start_deduction` and the payment test (US-1), because everything else hangs on it. Rebase onto `origin/dev` and read the ten ALV-659 lines before editing (they are already in HEAD, but re-check the line numbers I cite). For the test engineer: every ACs' break test (AC-6) and the real-handler security log check (AC-23) are the two that most often hide a pass that cannot fail.

## The user's decisions on the spec, 13 Dec 2026
"Yes, go with your recommendations." Every item marked "recommended — awaiting the user's confirmation" is now **accepted as recommended**. That includes all 01c open-question defaults and OPS-1 to OPS-18, with OPS-7 not adopted. And:
- **⚠ (a) Q-D: yes.** A bank reference already used on another request in the same company is refused (US-15 is in; 46 points).
- **⚠ (b) accepted residual risk:** the payment gate rests on HR's own word (a typed bank reference or a ticked receipt). Mitigation: the employee's card shows the date, mode and month.
- **⚠ (c) accepted residual risk until counsel answers Q4:** HR can type "Yes" in the import file and skip the hold. No control covers it.
- **R-1: yes.** Create deduction loses its month box and uses the one month rule.
- **R-2: yes.** Change payment record does not move the deduction month.
- **Q-F: yes.** No screen. A payment recorded by mistake is fixed by the Alvora team as a data fix on request.
