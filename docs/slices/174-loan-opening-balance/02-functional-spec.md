# 174 · Old loans and advances brought in with a balance — functional spec

**Mode:** spec · **Date:** 11 Dec 2026 · **Risk tier: 1** (pay, money, debt data, a bulk write for about 495 people) · **Author:** hrms-business-analyst
**What I read (proven, this session):** worktree `174-loan-opening-balance`, branch `slice/174-loan-opening-balance`, HEAD `d479d2c91`. `01-product-brief.md` (with Decisions), `01a`, `01b` (with "v2 change" and "Design agreed"), `prototype-v2/index.html` (functions `hStart … noAccess`, confirm screen lines 213-227), `01c`, `07` §1-3, `advance_loans.py` (lines 44-260, 286-420, 432-475, 495-660, 924-985, 1096-1215, 1306-1332), `advance_access.py` (lines 55-160), `hrms/.../employee_advance/employee_advance.py` (lines 55-100), `hrms/.../additional_salary/additional_salary.py` (lines 47-140), `hrms/.../full_and_final_statement/full_and_final_statement.py` (lines 192-196, 348-357), `alvoraa_leader_view_settings.py` (`min_group_size`, line 53).
**Not checked:** DTC's live data, roles and User Permissions; any running bench; `portal.js` (the loan card, I did not re-open it: I use 01b's description); the Frappe core source (not in this worktree). Items I could not verify carry `[UNVERIFIED — engineer to confirm]`.

---

## 0 · Bad news and decisions first

1. **The agreed prototype contradicts the security fix D-A.** The wrong-total message in `prototype-v2` says "Your total is ₹61,22,999 less than the batch." If the second person types 0, the "less than" figure **is** the batch total. Hiding the total on the screen (D-A) is pointless while that message stays. **Spec as written (D-A, recommended): the wrong-total reply gives no difference and no direction.** This changes two approved lines of the prototype (the total shown above the box, and the wrong-total message). ⚠ awaiting the user's decision.
2. **Making a finance person the confirmer (D-C) gives them the Loan Approver role.** That role also lets them approve ordinary advance and loan requests for the company (`advance_access.ROWS`, lines 63-70, proven: Loan Approver holds read, write, submit). That is a real side effect for DTC. ⚠ awaiting the user's decision (D-C).
3. **Three decisions are not yet made. The spec carries the recommended answer for each and marks it so it can be flipped.**

| Tag | Recommended answer used in this spec | Where it bites | If the user flips it |
|---|---|---|---|
| **D-A** ⚠ awaiting the user's decision | The confirm screen shows count, monthly total, first month, **not** the batch total. A wrong total gets a reply with no difference. | AC-24, AC-25, AC-26; prototype-v2 confirm screen and wrong-total message | Show the total, restore the "less/more by ₹X" message; AC-24/25 change; AC-26's limit may be dropped (OPS-17 becomes optional) |
| **D-B** ⚠ awaiting the user's decision | A System Manager may import **only if they also hold HR Manager**. System Manager alone is refused. | AC-2, AC-47, permission matrix | System Manager alone may import; then the CXO view (AC-47) is false the first time a CXO imports, because the import shows names and amounts |
| **D-C** ⚠ awaiting the user's decision | The confirmer must hold **Loan Approver for every company in the batch**, must not be the importer, must not be the employee of any row. Accounts roles are refused. | AC-21, AC-22, AC-23 | An accounts role would need a new read right on Employee Advance (a new reader of ~412 people's balances); AC-22 and the matrix change |

OPS-13 to OPS-25 are **recommended, awaiting the user's decision**. They are traced below and carry that status. Everything else (Q1, Q2, Q3, Q5, Q7, D2-D5, prototype-v2) is **decided by the user** (11 Dec 2026).

---

## 1 · Cross-module reach

| Area | Touched? | How |
|---|---|---|
| `alvoraa_portal` | **Yes, all the code** | `advance_loans.py` (fields, import and confirm methods, changes to `_loan_row`, `open_loans`, `counted_advances`, `page`, `decide_advance`, `validate_advance`), `advance_access.py` (File scope, owed-list scope), `hooks.py`, `public/js/ess/portal.js` (the card), `public/js/employee_advance_loans.js` (Desk form), two Desk pages, one report |
| `hrms` | Read and call, **no edit** | Employee Advance (custom fields only), Additional Salary (create, cancel, delete through its own code), Salary Detail (`additional_salary` link, `salary_detail.json:204`), Full and Final Statement (read only, see §7) |
| `erpnext` | Hooks only | Payment Entry and Journal Entry `validate` already refuse unaccepted 095 rows (`hooks.py:200-201`); extended to refuse opening rows |
| `frappe` | Reuse | File (private), Version, Access Log or Comment (audit), `frappe.model.naming` series for the batch id |
| `alvoraa_goals`, `alvox_compensation` | **No** | Not touched |
| HRMS domains | Payroll (deductions, slips), org structure (company scope) | Leaves, attendance, appraisals, goals, compensation, learning: not touched |

Personas: **HR Manager / payroll** does the import; **Loan Approver** (the "second person") confirms and reads; **Employee** reads own card; **CXO** reads totals; **line manager** and **HR User** see nothing (on purpose).

## 2 · Question the ask

The pain is real and the brief traces it to a cause: an old loan can only come in as a plain deduction, so the page and the one-loan rule cannot see it (brief opening, confirmed in code: `open_loans` reads only rows with kind Loan, `advance_loans.py:391-405`). The decision the owed list drives is "who still owes what before an F&F or a new loan approval". The system already acts for the second need (the one-loan rule refuses a new loan), so the list is read by people only for the first. This is a check, not a redo: the problem named is the problem solved.

---

## 3 · Gap analysis

Rung of the ladder: **customisation** (custom fields, one import and confirm path, one list). Configuration alone fails; a new DocType is not needed (§5.1).

| Requirement | Standard Frappe HR / ERPNext / installed app today (what I read) | Verdict | Cost |
|---|---|---|---|
| An old loan/advance exists as a row the rules read | Employee Advance has `advance_amount`, `paid_amount`, `posting_date` (`employee_advance.json`); no "balance brought forward". 095's `open_loans` reads kind Loan rows only; `_loan_row` works out paid months from the linked deduction's dates only (`advance_loans.py:374-388`) | **Extend**: 12 custom fields; `_loan_row` / `open_loans` / `counted_advances` / `page` read them | M |
| Bring 495 rows in with checks, refused-row reasons, batch total, plain-deduction removal | Stock Data Import has no per-row business checks, no second person, no batch total, no removal step (**inferred**, not read; 01b makes the same inference). 095 `validate_advance` would also fire on every row (`hooks.py:193-198`, proven) | **Build new**: one Desk page and 4 whitelisted methods. One sentence why not Data Import: it cannot show the plain deductions, cannot refuse a whole file, and is reachable by any HR Manager without the second-person step (SEC-2) | M |
| A batch: draft, sent, live, deleted | No stock concept. A Frappe Workflow works per document (412 clicks) and cannot compare a typed total | **Configure (fields)**: batch id and state on each row. **No new DocType** (§5.1) | S |
| Second person confirms | No stock equivalent | **Build new** inside the confirm method | M |
| Remove plain Loan EMI / Advance Recovery deductions | Additional Salary can be cancelled or deleted; two recurring rows of one component cannot overlap (`additional_salary.py:105-127`, proven), so removal must come before creation | **Extend** (inside confirm) | S |
| Employee sees it | The 095 card (`advHistory` in `portal.js`) already draws a repaying loan | **Extend**: more fields in `page()`, one chip, one line | S |
| One-loan rule and advance-while-loan rule see it | `check_ask` calls `open_loans` (`advance_loans.py:453-456`, proven) | **Configure by data**: rows are read as is once the row shape matches; drafts must be excluded | S |
| Owed-today list for HR, Loan Approver; totals for CXO (G3) | None. The stock Employee Advance Summary report exists (`hrms/hr/report/employee_advance_summary`) but 095 closed it for every role (`ROWS` comment, `report` = 0) | **Build new**: one report, one server reader | M |
| Signed sheet Yes/No + scan | Stock `Attach` field and File | **Configure**: 2 custom fields. File scope hook extended (SEC-9) | S |
| Full and Final reads the balance (G6) | F&F receivable = `paid_amount - (claimed + return)` (`full_and_final_statement.py:356`, proven); an opening row has `paid_amount` 0, so it shows 0 | **Drop from this slice** (user, 11 Dec). HR types it by hand | — |
| Skipped-month catch-up (G7), history, interest, "something looks wrong" button, message to each employee at go-live, export of the list | | **Drop** (brief §8 and 01b §10) | — |

### What I recommend dropping or deferring (the user decides; the spec keeps each as agreed until she says)

| # | Item | Why it can go | What goes with it | If kept |
|---|---|---|---|---|
| **R-D1** | **Scan upload of the signed sheet** (keep the Yes/No) | Blocks nothing (Q5). Counsel has not said how long to keep it (C-2). It is the only reason the File permission hook changes (SEC-9) and the only upload that is not a spreadsheet. HR already holds the paper | AC-52, SEC-9, OPS-7, counsel question C-2, one hook edit | Spec keeps it, as agreed in prototype-v2 |
| **R-D2** | **"Download the refused rows" file** (keep the on-screen list with reasons) | The refused list is already on screen with the reason and row number, 20 a page. The download needs formula-escaping, no-store, and a log row each time (SEC-8, SEC-11, OPS-8, OPS-19) | AC-14 | Spec keeps it, as agreed |
| **R-D3** | The **10 uploads an hour** limit in OPS-17 | Two roles can reach it; nginx already limits `/api/` (120 a minute). **Keep** the wrong-total limit: with D-A it is the only brake on guessing the total | half of AC-26 | Both limits as OPS-17 says |

Nothing else was removable without losing a user decision or a SEC item.

---

## 4 · Process flow

Actors: **HR** = HR Manager; **2nd** = Loan Approver who did not import; **Emp** = employee.

1. HR downloads the blank template and fills one row per running loan or advance from the old books: Employee ID, Kind, Started on, Original amount, Monthly amount, Months paid, Months left, Balance now, Signed sheet held.
2. HR picks the first month taken from salary (this month or later).
3. HR chooses the file and presses **Check the file**. The server reads it in the request. Per row it checks the rules in §6 (AC-3 to AC-12).
   - **Any row refused →** nothing is saved. The screen lists each refused row with its reason. HR fixes the file and uploads again. (Unhappy path, repeated until clean.)
   - **File too big or not the template →** refused whole with one sentence.
   - **All rows pass →** rows are saved as drafts with a batch id. Nothing is paid, nothing is deducted, nobody can see them.
4. HR reads the screen: rows ready, plain deductions that will be removed, signed sheets held, total still owed, monthly total.
   - Total does not match the old books → HR presses **Delete this draft** (nothing else changes) and fixes the file.
   - HR (or someone else) found a loan left off the file → the footer count of "plain deductions with no row" tells them; they add rows and re-upload.
5. HR presses **Send for confirmation**. The batch becomes *Sent*. HR can still delete it.
6. The 2nd person opens **Confirm a batch**, reads the facts, types the total from the old books.
   - Wrong total (D-A) → "does not match", nothing changes, attempt recorded; after 3 wrong tries in an hour, "try again later".
   - 2nd person is the importer, is not a Loan Approver of every company in the batch, or is in the batch → refused.
7. Right total → **one transaction**: re-check every row; cancel or delete the listed plain deductions; make one Additional Salary per row; submit the rows; batch becomes *Live*. Any failure → everything rolled back, batch stays *Sent*, the refusal names the person and the reason.
8. Emp opens "Request an advance or a loan" and sees the old item on the same card as a new one. A request for a second loan is refused with what is still owed and the last month.
9. HR, Loan Approver read "Loans and advances owed today" with names; the CXO reads totals.
10. Each month the slip carries the deduction. When the last month is over the loan counts as closed by itself. A leaver's balance stays on the owed list; HR types it into the F&F by hand (unchanged).

---

## 5 · Data model

### 5.1 Does the batch need a new DocType? Plain answer: **No. Recommended smaller way: batch id and state on each row.**

| Option | What it costs | Verdict |
|---|---|---|
| **A. New DocType "Opening Loan Batch"** (one document per batch, rows as a child table or linked) | A new DocType means two registrations (`en.csv` row and `subscription.py` class, memory note), its own permissions, a second copy of the state, and a link from 412 rows. It would give one natural place to lock and store importer, sent and confirmed facts | Rejected |
| **B. Fields on Employee Advance** (batch id, state, first month, sent on, confirmed by/on); importer and imported-on are the row's own `owner` and `creation`. Lock = `select … for update` over the batch's rows (about 412) | 11 custom fields; "list the batches" is one group-by on `alvoraa_open_batch`; the confirm queue is the same query where state = Sent | **Chosen** |

Why B is safe: state is written on every row of the batch in the same transaction, and the confirm method re-reads all rows under lock before it trusts any of them. If the engineer shows the lock on ~412 rows is slow or fragile, a one-row batch document is the fallback; bring it back to the user, do not add it quietly.

### 5.2 Employee Advance: custom fields (all created in the `FIELDS` dict in `advance_loans.py`, the existing pattern at lines 141-200, run by `after_migrate`)

All are server-written: added to `SERVER_FIELDS` (line 78) so a plain save from any door cannot move them (SEC-2). Default for every existing row = empty / 0 = "not opening".

| Fieldname | Type | Meaning | Why an existing field cannot carry it |
|---|---|---|---|
| `alvoraa_opening` | Check, default 0 | "Brought in from earlier records". The marker the rules read | No existing field says it |
| `alvoraa_open_batch` | Data | Batch id, e.g. `OB-2026-12-001` (made with the Frappe naming series, `frappe.model.naming.getseries` `[UNVERIFIED — engineer to confirm the call]`) | No batch concept |
| `alvoraa_open_state` | Select `Draft / Sent / Live` | The batch's state, copied on every row. Draft = checked and saved, Sent = waiting for a second person, Live = confirmed | docstatus has only 0, 1, 2; Sent is a docstatus 0 row the Loan Approver must see and the employee must not |
| `alvoraa_open_paid` | Int | Months paid before Alvora | Existing `alvoraa_months` is the total |
| `alvoraa_open_left` | Int | Months left at the first deduction month | The deduction covers only these months |
| `alvoraa_open_first` | Date | First deduction month (first day), the batch's one picked month | ALV-644 months do not fit (01b §3) |
| `alvoraa_open_sent_on` | Datetime | When HR pressed Send | Shown on the confirm screen ("sent 3:40 pm") |
| `alvoraa_open_confirmed_by` | Link User | The second person | `alvoraa_decided_by` is the approver of a 095 request; reusing it would make an opening row look decided by `decide_advance` |
| `alvoraa_open_confirmed_on` | Datetime | When | same |
| `alvoraa_open_removed` | Small Text | The plain deduction taken off for this person: name, component, amount, from-to, "cancelled" or "deleted". Empty if none | The plain row may be deleted, so a Link would break; the text keeps the audit |
| `alvoraa_open_signed` | Check | Signed sheet held (Q5). Records only, blocks nothing | none |
| `alvoraa_open_scan` | Attach, private | Scan of the signed sheet, optional (R-D1) | none |

**Reused, with the meaning the opening row gives them:**
- `alvoraa_kind` = Loan or Advance.
- `posting_date` = **Started on** (the old start date; required, default Today in `employee_advance.json`).
- `advance_amount` = **Original amount** (what was lent; required by hrms).
- `alvoraa_emi` = **Monthly amount** exactly as in the old books (Q3, no interest sums). For an old advance it is the monthly recovery (the field label says "EMI (a month)"; the Desk form relabels it for opening advances).
- `alvoraa_months` = `paid + left`, **for both kinds** (095 zeroes it for advances; opening advances keep it so the card can say "1 of 4 paid").
- `alvoraa_deduction` = the Additional Salary made at confirm.
- **Balance now is not stored.** It is `EMI × months left`, checked at upload (AC-5) and re-computed from stored fields at confirm. One number cannot disagree with the other.
- `paid_amount` stays 0: no money moved (SEC-7). `status` stays what hrms sets (Unpaid) `[UNVERIFIED — engineer to confirm no stock report treats Unpaid as "to be paid out"; the stock Summary report is closed for every role]`.

### 5.3 What each field is read by (so none is unused)
`alvoraa_opening`: `_loan_row`, `open_loans`, `counted_advances`, `page`, payment refusal, owed list. `open_batch`, `open_state`: import, send, delete, confirm, queue, owed list. `paid`, `left`: card and owed list. `first`: deduction dates. `sent_on`, `confirmed_*`: confirm screen and audit. `removed`: audit. `signed`, `scan`: Desk form, check-screen count.

### 5.4 Changes to existing 095 functions (the "bypass list" SEC-2 asks the engineer to confirm, by function name)

| Function (file `advance_loans.py`) | What the opening row needs | Verified? |
|---|---|---|
| `validate_advance` → `_born_clean` (509-535) | Skipped for rows made by the import method (it refuses the marker from anyone else, and would reset `posting_date`, zero `alvoraa_months` for advances, force `repay_unclaimed_amount_from_salary`, run `check_ask`, `check_reason`, `check_amount`). The import sets an in-request flag **only after** the SEC-1 role check | read |
| `check_ask`, `check_reason`, `limit_for` (432-485) | Not run for opening rows (an old loan may be more than today's limit and for a reason that is not in the list) | read |
| `decide_advance` (619-656, before_submit) | **Must be skipped**: it recomputes `alvoraa_emi` from the company's interest (would break Q3), refuses "your own request", sets `DECIDED_BY`, and sends N_APPROVED to the employee (would break PRIV-3: no notice) | read |
| `guard_after_submit` / `guard_server_fields` (552-580) | Add the new fields to `SERVER_FIELDS`; add EMI, months, kind, `advance_amount` to the fixed list for live opening rows (SEC-12) | read |
| `refuse_delete` (583-589) | Unchanged for live rows. A draft is deleted by the one delete-draft method | read |
| `_loan_row` (374-388) | For an opening row: `months_total = paid + left`; deduction covers `left` months; `paid = open_paid + months over`; `owed = emi × (left − months over)`; `last_month = to_date`. Works for both kinds | read |
| `open_loans` (391-405) | Skip opening rows whose state is not Live | read |
| `counted_advances` (363-371) | Skip opening rows (an old advance must not use up this month's limit) | read |
| `page` (924-985) | Loan-only fields (`owed`, `paid_months`, `last_month`) also for opening advances; add `opening`, `started`, `brought_on`; omit batch, importer, confirmer, signed, scan; never return a Draft or Sent opening row | read |
| `_status_word` (908) | An opening row must read as "Repaying" (and the closed word when its last month is over) | **not read** `[UNVERIFIED]` |
| `refuse_payment_before_accept` / `get_payment_entry_for_employee` (1306-1332) | Refuse any opening row, logged (SEC-7) | read |
| `lapse_unanswered` (803) and `_needs_acceptance` (826) | Must not touch opening rows (they were never "approved awaiting acceptance") | **not read** `[UNVERIFIED]` |
| `loan_amounts` / `check_slip_matches_report` (1217-1280) | Must count a recurring **Advance Recovery** row (095 only ever made a one-off one) | **not read** `[UNVERIFIED]` |
| `create_deduction` (1104) | Not used by confirm (it needs `ACCEPTED`, a 095 step). Confirm writes its own Additional Salary with the same shape; **no `ref_doctype`/`ref_docname` on the row** because hrms updates the advance's return amount when that link is set (`additional_salary.py:258`) `[UNVERIFIED — engineer to confirm the effect]` | partly read |

### 5.5 No new DocType, no new job, no new app
Two Desk pages ("Bring in old loans and advances", "Confirm a batch"), one script report ("Loans and advances owed today"), and these whitelisted methods (all re-check the role themselves, none guest): `template`, `check_file`, `refused_download`, `send_batch`, `delete_draft`, `confirm_batch`, `owed_today`. The two pages could be one page with two sections; the engineer may choose, the prototype shows two screens.

---

## 6 · Rules (checked on the server; every message is the exact text, wrapped in `_()`)

**At Check (per row; a refused row is listed with its row number and the reason):**
1. Template: exactly 9 columns in order; `.xlsx` or `.csv` by content; ≤ 2 MB; ≤ 1,000 data rows; else the whole file is refused with: "This file is not the template. Download the template and copy your rows into it." (size/rows: one plain sentence naming the limit). Nothing is read.
2. Values: Kind is Loan or Advance; money columns are whole rupees above 0 (no `-500`, no `500.5`); months are whole, paid ≥ 0, left ≥ 1; Started on is a real date not after today (a date cell or `yyyy-mm-dd` text only); Signed is Yes or No; a cell that starts with `=`, `+`, `-` or `@` in a text column is refused. Employee ID is trimmed of spaces and matched by ID only.
3. Employee: found; **Active** ("Left on 30 Nov 2026. People who have left are not brought in. Remove the row."); company inside the caller's HR companies (`advance_access._hr_companies`); not the caller ("Another HR Manager must bring in your own loan."); has a salary structure assignment (Additional Salary needs one, `additional_salary.py:68`); joining date not after the first deduction month.
4. Balance: `Balance now = Monthly × Months left` to the rupee. Else: "File says ₹24,000, but ₹2,000 × 2 months left = ₹4,000. Fix the balance or the months." **An uneven last EMI is refused (D4).**
5. One per person: duplicate in the file → "This person is already in this file at row 24. One running loan each. Remove one of the two rows."; a live or waiting 095 loan, a draft, sent or live opening row → refused naming that record (message wording in the 095 style; **exact text not drawn in the prototype, the engineer writes it in the same pattern and the reviewer checks it**).
6. Plain deductions: every Additional Salary of component Loan EMI or Advance Recovery for this employee, docstatus below 2, not disabled, not linked to any Employee Advance (by `alvoraa_deduction` or `ref_docname`), whose `to_date` is on or after the first month (or has none), is **listed on the row and left in place** at Check. If it was already taken in a submitted Salary Slip (a Salary Detail row whose `additional_salary` is that row, `salary_detail.json:204`): row refused "The Loan EMI deduction AS-00488 was already taken in the Dec 2026 slip, so it cannot be removed here. End it by hand on its own page, then upload the file again." (D5)
7. First month: this month or later (site date). A row whose employee already has a submitted slip covering that month is refused: "A salary slip for {month} is already submitted for this person, so the deduction cannot start then. Pick a later month." `[Recommendation: the brief and 01b do not say; without it the first EMI is silently missed, as ALV-625 warns for 095. Open question O-5.]`
8. The company has a default Employee Advance account (hrms `before_submit` refuses otherwise, `employee_advance.py:68-91`): Check refuses early with that company's name.

**Whole file together:** any refused row → nothing saved. All pass → draft rows are saved in one transaction.

**At Confirm:** under row locks, re-check: employee still Active, company unchanged and in the confirmer's scope, no other live/waiting 095 loan or opening row, each listed plain deduction still exists and is in no submitted slip, no **new** plain deduction appeared that is not on the list (refuse), advance account still set. Then write (§7 sequence). Any failure rolls back everything.

---

## 7 · States and transitions

### 7.1 Batch (state held in `alvoraa_open_state` on every row)

```mermaid
stateDiagram-v2
    [*] --> Draft: HR Manager of every company in the file presses Check, ALL rows pass (guard: SEC-1 role, file limits, every row rule). Any refused row saves nothing
    Draft --> Sent: the importer only presses Send for confirmation (guard: still all rows valid, advance account set)
    Draft --> Deleted: the importer only presses Delete this draft
    Sent --> Deleted: the importer only presses Delete this draft
    Sent --> Sent: wrong total typed by the 2nd person (nothing changes, attempt recorded) or confirm fails (full rollback)
    Sent --> Live: a Loan Approver of every company in the batch, not the importer, not in the batch, types the exact total (guard: lock, re-check of every row, one transaction)
    Live --> [*]: terminal. The batch cannot be deleted. A wrong row is cancelled on its own page, then a one-row batch needs a second person again
    Deleted --> [*]: rows gone, plain deductions untouched
```

| State | Who may act | Refused in this state (server-side) | Employee sees | AC |
|---|---|---|---|---|
| (before Draft) refused file | HR | nothing is saved; Send has nothing to send | nothing | AC-13 |
| **Draft** | importer: send, delete | edit by any door; submit by any door (even a Loan Approver); confirm; counting in `open_loans`, `counted_advances`, owed list, page | nothing | AC-16 to AC-20 |
| **Sent** | importer: delete. 2nd person: confirm | same as Draft, plus Send again, and edit | nothing | AC-19, AC-21 to AC-27 |
| **Live** | nobody changes the figures | edit of EMI, months, kind, original amount; delete; payment against it; a second confirm | the card | AC-28 to AC-36, AC-54, AC-56 |
| **Deleted** | — | — | nothing | AC-20 |

### 7.2 One imported row

```mermaid
stateDiagram-v2
    [*] --> Refused_at_check: any rule in section 6 fails (nothing stored; listed with row number and reason)
    Refused_at_check --> [*]
    [*] --> DraftRow: all rows pass (docstatus 0, marker 1, state Draft). By the import method only (SEC-2)
    DraftRow --> SentRow: batch sent (importer)
    DraftRow --> Gone: batch deleted (importer)
    SentRow --> Gone: batch deleted (importer)
    SentRow --> LiveRow: batch confirmed (2nd person; docstatus 1, deduction made, plain deduction removed, state Live)
    LiveRow --> Closed: last deduction month is over (computed, not stored)
    LiveRow --> CancelledRow: row cancelled on its own page, with its deduction (docstatus 2). WHO may do this is open question O-3
    Closed --> [*]
    CancelledRow --> [*]
```

Terminal: Live batch (irreversible as a batch), Deleted, Closed, Cancelled. Reversible: Draft and Sent can be deleted.

### 7.3 Confirm sequence (one transaction; **no commit inside it**, OPS-15)
1. Lock the batch rows, then each employee row (`for update`). 2. Re-check every row (§6, "At Confirm"). 3. For each row, **first** cancel (if submitted) or delete (if draft) its listed plain deductions, writing the text into `alvoraa_open_removed`. 4. Make the Additional Salary: component Loan EMI (Loan) or Advance Recovery (Advance), `amount = alvoraa_emi`, `is_recurring = 1`, `from_date` = first month, `to_date` = last day of month (first + left − 1), `overwrite_salary_structure_amount = 0` (same shape as `create_deduction`, lines 1169-1179). 5. Set `alvoraa_deduction`, state Live, `confirmed_by/on`; submit the row with the 095 `decide_advance` skipped. 6. Write the audit record. 7. Commit once at the end.

---

## 8 · Permission and visibility matrix

"Their companies" = `_hr_companies` (HR Manager) or `_approver_companies` (Loan Approver), both proven in `advance_access.py:75-106`. Company is read from the Employee, never from the file or the browser.

| Role | Import page, template, check, send, delete | Confirm page and confirm | Owed list | Own card | Opening rows over REST / Desk list | Scan |
|---|---|---|---|---|---|---|
| **HR Manager** (their companies) | **Yes** (never for own row) | No (unless also a Loan Approver and not the importer) | **Names**, their companies | Yes if also an employee | Read live rows of their companies; Draft/Sent rows by the importer; no edit | Read, their companies |
| **Loan Approver** (their companies) | No | **Yes** if Loan Approver of **every** company in the batch, not importer, not in batch (D-C) | **Names**, their companies | as employee | Read live rows; Sent rows of their companies **to read**, not to submit | Read, their companies |
| **System Manager only** (the CXO) | **No** (D-B) | No | **Totals** only, groups of at least `min_group_size()` people, no names | as employee | none | No |
| **System Manager + HR Manager** | Yes (as HR Manager) | — | Names (as HR Manager) | — | as HR Manager | as HR Manager |
| **Employee** | No | No | No | **Own live rows only** | Own live rows only; never Draft or Sent | Not shown on the card; not listable |
| **Line manager** (no Loan Approver, no HR Manager) | No | No | **No menu, refused by address** | own only | none | No |
| **HR User** | No | No | No | own only | none new (stock Additional Salary read is pre-existing, ALV-647, not widened) | No |
| **Accounts Manager / Accounts User** | No | **No** (D-C) | No | own only | none (no row on Employee Advance today, `ROWS`) | No |
| **Guest** | refused | refused | refused | — | refused | refused |

**Must NOT (the negative cases the tests assert):** a peer reads another's row on any door (portal, REST, Desk list, report, File list); a line manager reads the list, a count or a scan; an employee reads whether HR holds their signed sheet through the portal (D2; over REST they can read their own field, accepted by 01c PRIV-3); the CXO reads a name or a per-person amount or a cell below the minimum group; anyone but the importer sends or deletes a draft; the importer confirms; a Loan Approver submits a draft from Desk; anyone edits a live row's figures; anyone makes a payment against an opening row.

---

## 9 · Epic and stories

**Epic E-174: Old loans and advances come into Alvora with the right balance, and the people who must see them can.**
Sizes are story points (1, 2, 3, 5, 8). No story is an 8.

| ID | Story | Pts | Prototype screen | Carries | ACs |
|---|---|---|---|---|---|
| **US-1** | *As an* **HR Manager (payroll)** *I want* to download the template and check a filled file *so that* every bad row is named before anything is saved | 5 | HR start, HR check (refused, clean), Template | SEC-1, SEC-8, PRIV-1, OPS-13, OPS-14, OPS-18, OPS-19 | AC-1 to AC-15 |
| **US-2** | *As an* **HR Manager** *I want* a clean file saved as an invisible draft that I can send or delete *so that* a mistake costs nothing | 3 | HR check, Delete sheet, HR waiting | SEC-3, OPS-2 | AC-16 to AC-20 |
| **US-3** | *As a* **Loan Approver (second person)** *I want* to confirm only by typing the total from the old books, and only if I did not import it *so that* one person cannot put money records live alone | 3 | Finance confirm, wrong total, same person, empty | SEC-4, OPS-16, OPS-17, D-A, D-C | AC-21 to AC-27 |
| **US-4** | *As a* **Loan Approver** *I want* confirm to go live all at once or not at all, with plain deductions removed *so that* nobody is deducted twice or half-way | 5 | HR live | SEC-5, SEC-6, SEC-7, OPS-10, OPS-15 | AC-28 to AC-36 |
| **US-5** | *As an* **Employee** *I want* my old loan or advance on the page I already use, with what I still owe *so that* I trust it matches my slip, and I get the true answer when I ask for another loan | 5 | Employee card (loan, advance), "Not available" | PRIV-3, PRIV-5, OPS-5 | AC-37 to AC-44 |
| **US-6** | *As an* **HR Manager or Loan Approver** *I want* one list of who owes what today *so that* I need no side sheet and I check it before every F&F | 3 | Owed (names), empty | SEC-10, OPS-6 | AC-45, AC-46, AC-50 |
| **US-7** | *As a* **CXO** *I want* totals per company and kind, no names *so that* I can see the exposure without reading people | 3 | Owed (CXO totals) | PRIV-2 | AC-47 |
| **US-8** | *As an* **HR Manager** *I want* to record whether the signed sheet is held (and optionally a scan) *so that* we have proof if it is disputed, without blocking anyone | 3 | Desk record | SEC-9, PRIV-5, Q5 | AC-51, AC-52 |
| **US-9** | *As the* **business** *I want* the opening marker, a draft, a live balance and a payment to be protected on every door *so that* nobody makes, edits or pays an old loan alone (a "must not" story) | 5 | — | SEC-2, SEC-3, SEC-7, SEC-12 | AC-18, AC-35, AC-53 to AC-56 |
| **US-10** | *As a* **line manager, HR User, accounts person, peer** *I must not* see the list, a count or a scan *so that* an employee's debt stays private (a "must not" story) | 2 | No access | SEC-10 | AC-48, AC-49 |
| **US-11** | *As a* **compliance owner** *I want* every import, download, wrong try and confirm recorded *so that* I can rebuild it a year later | 3 | — | SEC-11, OPS-20 | AC-57, AC-58 |
| **US-12** | *As an* **operator** *I want* existing 095 loans unchanged by the migrate, and the release proved on a copy with a restore *so that* go-live is safe | 2 | — | OPS-3, OPS-12, OPS-22 to OPS-25 | AC-55, AC-60 to AC-66 |

Total 42 points. INVEST: each story can be built and shown alone in the order US-1, 2, 9, 3, 4, 5, 6, 7, 8, 10, 11, 12. US-4 is the largest risk (money, one transaction); it is a 5 because the lock, the rollback and the removal are one piece, and splitting it would leave a half-live path.

### YouTrack-ready table (not created; the user decides)

| Summary | Persona | Pts | Linked AC | Linked requirements |
|---|---|---|---|---|
| Check a filled file of old loans and advances; name every bad row | HR Manager | 5 | 1-15 | SEC-1, SEC-8, PRIV-1, OPS-13/14/18/19 |
| Save a clean file as an invisible draft; send or delete | HR Manager | 3 | 16-20 | SEC-3, OPS-2 |
| Confirm a batch by typing the total (second person) | Loan Approver | 3 | 21-27 | SEC-4, OPS-16/17 |
| Go live all-or-nothing; remove plain deductions | Loan Approver | 5 | 28-36 | SEC-5/6/7, OPS-10/15 |
| Old loan or advance on the employee card; one-loan rule sees it | Employee | 5 | 37-44 | PRIV-3/5, OPS-5 |
| Owed today list with names | HR Manager, Loan Approver | 3 | 45, 46, 50 | SEC-10, OPS-6 |
| CXO totals, small groups joined | CXO | 3 | 47 | PRIV-2 |
| Signed sheet Yes/No and optional scan | HR Manager | 3 | 51, 52 | SEC-9, PRIV-5 |
| Protect marker, drafts, live figures, payments (must-not) | Business | 5 | 18, 35, 53-56 | SEC-2/3/7/12 |
| Hide the list from managers, HR User, accounts, peers (must-not) | Line manager, HR User | 2 | 48, 49 | SEC-10 |
| Audit trail of import, download, wrong try, confirm | Compliance | 3 | 57, 58 | SEC-11, OPS-20 |
| Migrate leaves 095 rows alone; rehearsal, backup, monitoring | Operator | 2 | 55, 60-66 | OPS-3/12/22-25 |

---

## 10 · Acceptance criteria

Test home (planned, **none exists today**; the tests folder holds only `test_advance_*_095.py`, checked): `alvoraa_portal/alvoraa_portal/tests/test_advance_opening_174.py`, one test per AC named `test_ac_<n>_…`. Test site needs: companies A and B; an HR Manager of A only; a Loan Approver of A only and one of B only; a user with both HR Manager and Loan Approver; an HR User; a line manager (Employee + Leave Approver); a System Manager with no other role; an Accounts Manager; employees with a plain Loan EMI row in each state (draft, submitted not yet on a slip, already on a slip); one marked Left; one with a running 095 loan. (01c §8: on a one-company site most of these prove nothing.)

**US-1: Check**
- **AC-1** Given an HR Manager of A, when they download the template, then it has the 9 columns in the order of §6, contains no Employee ID or name from the site, and one log record exists for the download. *(PRIV-1, OPS-20)*
- **AC-2** Given HR User, Loan Approver, line manager, employee, Guest, or System Manager **without** HR Manager (D-B ⚠), when each calls template, check, send, delete-draft or refused-download directly, then each is refused, no row is written, and the refusal goes through `access.refuse`. *(SEC-1, OPS-18)*
- **AC-3** Given a file of 2.1 MB, or 1,001 data rows, or a `.xlsx` renamed from HTML, or 10 columns, or 8 columns, when checked, then the whole file is refused with one plain sentence and zero rows are read. *(OPS-13, SEC-8)*
- **AC-4** Given rows with `-500`, `500.5`, `=1+1`, Kind "Loon", months left 0, Started on tomorrow, Started on `03/04/2026`, Signed "Maybe", when checked, then each is refused with its own reason naming the column. *(SEC-8)*
- **AC-5** Given a row Monthly ₹2,000, Months left 2, Balance ₹24,000, then it is refused with exactly "File says ₹24,000, but ₹2,000 × 2 months left = ₹4,000. Fix the balance or the months." And a loan whose last EMI is smaller (balance ₹4,500 with 2,000 × 2) is refused the same way. *(D4)*
- **AC-6** Given an ID that is not in Alvora; an employee with status Left; one with no salary structure assignment; one of company B checked by an HR Manager of A; one who joined after the first month, when checked, then each is refused with its own reason, and the Left one with "Left on 30 Nov 2026. People who have left are not brought in. Remove the row." *(SEC-1, SEC-5)*
- **AC-7** Given the same employee on rows 7 and 24, then row 24 is refused with "This person is already in this file at row 24. One running loan each. Remove one of the two rows."
- **AC-8** Given an employee with a live 095 loan, or a draft, sent or live opening row, then the row is refused and the message names that record.
- **AC-9** Given the importer's own Employee ID in the file, then that row is refused with "Another HR Manager must bring in your own loan." *(SEC-1)*
- **AC-10** Given an employee with a live plain Loan EMI row AS-0403 (Jan to May 2027), when checked, then the row passes, the row shows "Also found: a plain Loan EMI deduction of ₹5,500 a month, Jan 2027 to May 2027 (AS-0403). Removed when the second person confirms…", the screen counts it under "plain deductions to remove", and **AS-0403 is unchanged** in the database. *(Q7, SEC-6)*
- **AC-11** Given a plain row already used by a submitted slip, then the row is refused with the D5 sentence of §6 rule 6 and the plain row is untouched. *(D5, SEC-6)*
- **AC-12** Given first month = last month, or a month an employee's submitted slip covers, then that row (or the page) is refused as in §6 rule 7. `[Recommendation, O-5]`
- **AC-13** Given a file with 4 refused rows and 408 good ones, when checked, then **zero** Employee Advance rows carry a batch id, the screen shows "4 rows are refused. The whole file goes in together, so fix these and upload it again.", lists rows 20 to a page, filters All / Refused / Plain deduction to remove, and Send gives "4 rows are refused. Fix the file and upload it again before you send it." and changes nothing. *(01b 8.2)*
- **AC-14** Given refused rows, when HR presses **Download the refused rows**, then the file comes back in the response (not saved), a cell starting `=HYPERLINK(` arrives as text, the response is `no-store`, the `File` count is unchanged, and one log record exists. Only an HR Manager of the company can call it. *(SEC-8, OPS-8, OPS-19; R-D2: may be dropped)*
- **AC-15** Given a company with no default Employee Advance account, then Check refuses the whole file naming the company, before any draft is saved. *(hrms `before_submit`, OPS-10)*

**US-2: Draft, send, delete**
- **AC-16** Given a clean file of 408 rows, when checked, then 408 Employee Advance rows exist with `alvoraa_opening = 1`, state Draft, docstatus 0, `alvoraa_open_first` = the picked month, owner = the importer; **zero** new Additional Salary, Payment Entry, Journal Entry or File rows. *(OPS-2, SEC-8)*
- **AC-17** Given a Draft batch holding employee E1, then E1's `page()` has no opening row, E1 can still ask for a loan, `open_loans(E1)` and `counted_advances` ignore it, and the owed list does not show it. *(SEC-3)*
- **AC-18** Given a Draft or Sent row, when a Loan Approver calls `doc.submit()` in Desk or REST, or any role edits `advance_amount`, EMI, months, or the marker, then each is refused and the refusal is logged. *(SEC-3, A-4)*
- **AC-19** Given a Draft batch, when its importer presses Send, then state is Sent on every row, `alvoraa_open_sent_on` is set, it appears in the Loan Approver's queue; when a **different** HR Manager presses Send or Delete, then refused. `[ASSUMPTION: send and delete are the importer's only; this settles the "two HR people open the same draft" case, which 01b did not draw]`
- **AC-20** Given a Draft or Sent batch of 412 rows, when the importer confirms "Delete the draft" on the sheet worded as in 01b 4.1, then all 412 rows are gone and the count of Additional Salary rows (including the plain ones) is the same as before; a Loan Approver's delete is refused; delete of a Live batch is refused. *(SEC-3, OPS-2)*

**US-3: Confirm gate**
- **AC-21** Given the importer opens Confirm and presses Confirm, then the reply is "You sent this batch, so you cannot confirm it. A second person must confirm." and nothing changes. *(SEC-4)*
- **AC-22** Given a Loan Approver of A only and a batch holding a B employee; an Accounts Manager; an HR Manager who is not a Loan Approver, when each confirms, then each is refused and nothing changes. *(SEC-4, D-C ⚠)*
- **AC-23** Given a Loan Approver whose own Employee row is in the batch, then confirm is refused. *(SEC-4)*
- **AC-24** Given a wrong typed total, then the reply is "Your total does not match the batch. Nothing was confirmed. Check the old books, or ask the HR Manager to check the file." with **no figure and no "more" or "less"**; zero rows go live, zero deductions are removed; one record of the attempt is stored (user, batch, time, no amounts). *(SEC-4, SEC-11, D-A ⚠: if the user keeps the prototype message, the reply carries the difference and AC-25 and the second clause here change)*
- **AC-25** Given a Sent batch, then the confirm screen's server payload contains the count, the monthly total and the first month, and **no key holding the batch total** (assert the keys); the sentence "Typing it yourself is the check…" is shown. *(SEC-4, D-A ⚠)*
- **AC-26** Given a user who has typed 3 wrong totals within one hour, then the 4th attempt is refused "Try again later." and the attempt is not compared. *(OPS-17; narrowed to wrong totals per R-D3)*
- **AC-27** Given no batch is Sent for the user's companies, then the page says "Nothing is waiting for you. When an HR Manager sends a batch of old loans and advances, it appears here."

**US-4: Go live**
- **AC-28** Given the right total typed by a valid second person, then every row is docstatus 1, state Live, with `confirmed_by`, `confirmed_on`, `alvoraa_deduction` set, and the screen says "Batch is live. 412 old loans and advances are now in Alvora." with the count of plain deductions removed. *(01b 4.1)*
- **AC-29** Given a Loan row (EMI ₹5,500, left 5) and an Advance row (₹2,000, left 3) with first month Jan 2027, then the Additional Salary rows are: Loan EMI, amount 5,500, recurring, from 1 Jan 2027, to 31 May 2027; Advance Recovery, amount 2,000, recurring, from 1 Jan 2027, to 31 Mar 2027, submitted, no `ref_docname`; and `loan_amount(employee, month)` equals the EMI once per month. *(SEC-6, ALV-644 not applied: the picked month is the first month for both kinds)*
- **AC-30** Given AS-0403 (submitted, not on a slip) and a draft plain row for another person, then after confirm AS-0403 is cancelled, the draft one is deleted, each row's `alvoraa_open_removed` holds the name, component, amount, from-to and "cancelled" or "deleted", and the overlap check of `additional_salary.py:105` did not fire (removal came first). *(Q7, SEC-6)*
- **AC-31** Given a company whose policy interest is 12%, then the stored `alvoraa_emi` after confirm equals the file's monthly amount, `alvoraa_decided_by` is empty, no Notification Log and no Email Queue row exists for any employee in the batch. *(Q3, PRIV-3, §5.4 `decide_advance`)*
- **AC-32** Given a batch where row 300 is made to fail on purpose (that employee marked Left after import), when confirmed, then zero rows are Live, zero Additional Salary rows were made, zero plain rows were removed, state is still Sent, the reply names that person and the reason, and after fixing (delete the draft, upload again) it can go through. The test is first shown to **fail** with the rollback broken. *(SEC-5, OPS-15)*
- **AC-33** Given two Loan Approvers confirming at once, or a double click, then exactly one succeeds, the other gets "already confirmed", and the number of Additional Salary rows equals the number of rows. *(SEC-5, OPS-16)*
- **AC-34** Given between Send and Confirm: a new plain deduction appears for a person in the batch and is not on the list; a listed plain row enters a submitted slip; the employee's company changes, then confirm is refused whole, naming the person. *(SEC-5, SEC-6)*
- **AC-35** Given a Live opening row, when HR Manager or System Manager makes a Payment Entry or a Journal Entry that references it, or presses the Payment button, then each is refused and logged; `paid_amount` stays 0. *(SEC-7)*
- **AC-36** Given 500 and 1,500 synthetic rows on the local bench, then Check and Confirm each finish in 30 s or less at 500 rows (and both numbers are written in the build report). If 500 rows take over 30 s, stop and bring it back to the user for a `long`-queue job with a failure callback, passing only the batch id. *(OPS-14, OPS-21)*

**US-5: Employee card**
- **AC-37** Given E1 with a Live opening loan (₹55,000 original, ₹5,500 a month, 5 paid before, 5 left, first month Jan 2027), when E1 calls `page()` on 1 Jan 2027, then the row has `opening` true, kind Loan, started `2026-08-01`, brought-in date, paid 5, owed 27,500, last month May 2027; and the row **has no** signed, scan, importer, confirmer, batch or removed key. *(PRIV-3, D2)*
- **AC-38** Given the same E1 on 1 Feb 2027, then paid is 6 and owed is 22,000 (a month counts when it is over, as `_loan_row` does today); on 1 Jun 2027 the loan is closed. And for an opening Advance (₹2,000, 1 paid, 3 left) the card says "1 of 4 paid" and shows owed 6,000. *(US-5; today's page shows owed for loans only)*
- **AC-39** Given E1's Live opening loan, when E1 sends a loan request, then it is refused starting "Not available: you already have an open loan." and ending "You still owe ₹27,500. The last EMI is in May 2027." The code's middle clause "The company allows 1 at a time." (`check_ask`, line 453) stays; the prototype's sentence leaves it out. **Needs the user's yes on that one clause, or the prototype text is used.**
- **AC-40** Given the company allows no advance while a loan is open (`alvoraa_adv_while_loan` off), then an advance request is refused with the owes sentence; given it is on, the advance is allowed. *(brief scenario 1)*
- **AC-41** Given E1 has a Live opening advance posted this month, then E1's own new advance request still passes the monthly count. *(`counted_advances` skips opening rows)*
- **AC-42** Given the card of an old loan, then it shows the chip "Started before Alvora", the start date line, "N of M paid", "Still to pay back", only the months left in the table with no status words except "Due this month" on the current month, the notes of 01b 4.3, and the bottom line exactly "Note: each month's EMI above is deducted from that month's salary." (advance: "Note: each month's amount above is deducted from that month's salary."). *(v2 change)*
- **AC-43** Given employee B, then B cannot read E1's row by `page()`, REST `/api/resource/Employee Advance`, the Desk list, the report, or the File list. *(PRIV, A-10)*
- **AC-44** Given a phone at 390 px, then the card shows without sideways scroll and tap targets are 44 px. **Manual check**, done on the local bench against prototype-v2, because the card is the 095 one. *(01b §6)*

**US-6 and US-7: Owed list**
- **AC-45** Given HR Manager of A, then the list shows only A's people with name, kind, monthly amount, "N of M paid", owed, last month, chip "Started before Alvora"; a Loan Approver of B sees only B's; **15 a page**; sorted by name, and a request to sort by amount is ignored or refused; Draft and Sent rows are absent; **an employee who has left but whose last month is not over is present**; a closed loan is absent. `[Gap in the prototype: it has no marker for a leaver. Recommendation: one grey chip "Left". Needs the user's yes, O-6]` *(SEC-10, OPS-6)*
- **AC-46** Given any role, then the report's export, print and Prepared Report calls are refused. `[UNVERIFIED — engineer to confirm how a Script Report's export is refused; if it cannot be, use a Desk page instead of a report]` *(SEC-10, A-13)*
- **AC-47** Given a System Manager with no HR Manager or Loan Approver, then the response holds totals per company and kind, each cell covering at least `min_group_size()` people, small cells joined with the next smallest and the banner text of 01b 4.4, no names, no per-person amount, no ordering by amount; company A with 30 loans and 2 advances does not show the 2 on their own, and no hidden figure equals the grand total minus the shown ones; when `min_group_size` is stored as 0 it behaves as 10. *(PRIV-2, D-B ⚠)*
- **AC-50** Given no loan or advance is running, then the list says "Nobody owes anything yet. This list shows every loan and advance that is still being paid back…" with the button **Bring in old loans and advances**.

**US-10: Must-not**
- **AC-48** Given a line manager, HR User, Accounts Manager, an employee or Guest, when they open the list's address or call its method, then they get "This page is not available to you." or a refusal; there is no menu entry; no names, counts or amounts are returned. *(SEC-10, A-12)*
- **AC-49** Given HR User's Salary Components and Workings output for a month, then it is identical before and after a confirm apart from the existing deduction lines (no new column or field). *(SEC-10, A-15, ALV-647 not widened)*

**US-8: Signed sheet**
- **AC-51** Given a row with Signed "No", then it passes Check and Confirm; the check screen shows "363 of 408 signed sheets held" and a grey chip "No signed sheet" on those rows; the Desk record shows "This is a record only. Nothing is blocked if the answer is No." *(Q5, PRIV-5)*
- **AC-52** Given an HR Manager attaches a scan: a request that sends `is_private = 0` is stored private; a `.pdf` that is really HTML is refused; 3 MB is refused with "Make the photo smaller or use a PDF"; the stored file name carries no person's name; employee B listing `File` for Employee Advance gets zero rows; Loan Approver and HR Manager of A can open it, of B cannot. *(SEC-9, OPS-7; R-D1: may be dropped)*

**US-9: Protection**
- **AC-53** Given an employee (portal send and REST insert), an HR Manager (stock Data Import and REST insert) setting `alvoraa_opening` or any new field, then each is refused. *(SEC-2, A-2)*
- **AC-54** Given a Live opening row, when an HR Manager or Loan Approver changes the monthly amount, months, kind or original amount in Desk or over REST, then it is refused; the fix is cancel then a one-row batch needing a second person. *(SEC-12)*
- **AC-55** Given the existing slice-095 tests (`test_advance_rules_095`, `test_advance_access_095`, `test_advance_hr_payroll_095`, `test_advance_na_095`, `test_advance_qa_095`), then they all pass unchanged, and `page()` and `open_loans()` for a non-opening row return exactly what they returned before. *(SEC-2 regression, OPS-3)*
- **AC-56** Given a Live opening row, when anyone deletes it, then it is refused. *(SEC-12; `refuse_delete`, line 583)*

**US-11: Audit**
- **AC-57** Given a confirmed batch, then for one employee a reader can see: importer (`owner`), imported on (`creation`), batch id, sent on, confirmer, confirmed on, first month, removed deduction text, and a Version row for the confirm. *(SEC-11)*
- **AC-58** Given a template download, a refused-rows download, an upload (user, size, row count, accepted, refused counts), a draft delete, a wrong-total attempt and a confirm (user, batch id, row count, **batch total as a sum**, outcome), then each leaves a database record (Access Log or Comment, the engineer names which in 06, **not** `security.log` alone: ALV-391), and no Error Log or application log line contains an Employee ID, a per-person amount or file contents. After the first test confirm the log row is read back and its existence stated. *(SEC-11, OPS-20)*

**US-12: Migration and release gates** (checked in the release, not by unit test)
- **AC-60** Given DTC's data copy, when migrate runs twice, then every existing Employee Advance has `alvoraa_opening` 0 and every stored value is unchanged (row counts before and after written), and the second run changes nothing. *(OPS-3, OPS-25)*
- **AC-61** Given a database backup taken with `bench --site <DTC site> backup --with-files` before the live confirm, then the file name and size are stated, it is restored on a throwaway site, and Employee Advance and batch row counts there are stated; the live confirm does not run before this. *(OPS-12, OPS-22)*
- **AC-62** Given a rehearsal on a copy: import the real file as a draft, compare the batch total with payroll's sheet to the rupee, confirm, then one payslip per case (loan, advance, removed plain deduction, refused plain deduction); rows before and after are written. *(OPS-3, OPS-23, OPS-4)*
- **AC-63** Given go-live is done, then within 24 hours: batch rows and total equal the confirmed numbers; the first payroll run shows no person with two Loan EMI or Advance Recovery lines; scheduler and workers are alive (`docker top` / `rq:workers`); Error Log has no new entry from this feature. *(OPS-24)*
- **AC-64** Given the release, then the three-way landing proof (pin file, container, file) passes, every app container reports one tag, and **no** nginx, Compose, image or workflow file changed; if one must, stop and bring it back. *(OPS-25, OPS-1)*
- **AC-65** Given the finished feature, then a search of the sites volume finds **0** `is_private = 0` File rows made by this feature. *(OPS-19)*
- **AC-66** Given the build report `06`, then it lists by function name every 095 rule the import skips (§5.4 is the starting list) and the test that proves an employee cannot reach the bypass (AC-53). *(SEC-2, brief §8)*
- **AC-67** Given a Live opening row for an employee who then leaves, then the F&F statement shows **no** receivable from that row (unchanged, `paid_amount` 0) and the owed list still shows the balance; the HR checklist item "check the owed list before every F&F" is in the go-live notes. Documents R-3; **no code**. *(G6 out)*
- **AC-68** Given any role calls the stock Employee Advance Summary report, then it is refused as 095 already does (no change). *(brief scenario: stock reports)*

(AC-59 is deliberately unused: it was a duplicate of AC-26 and was removed. **68 numbers, 67 ACs.**)

---

## 11 · Edge cases (those that happen; each has an AC)

| Case | What the spec does | AC |
|---|---|---|
| Uneven last EMI | Refused (D4). Add a "last amount" column only if payroll reports many | AC-5 |
| Deduction already in a past slip | Row refused; HR ends it by hand (D5) | AC-11 |
| Existing plain deductions for the same loan | Shown at check, removed at confirm, same transaction | AC-10, AC-30 |
| One open loan | One opening row per person, also against a live 095 loan and a draft | AC-8 |
| Person with an old loan **and** an old advance | Refused as the second row. **Open question O-2 (DTC payroll, Q6):** if many people have both, allow one row per kind (the technical overlap rule is per component, so it is safe) | AC-8 |
| Leaver before import | Refused with the date | AC-6 |
| Leaver between import and confirm | Whole confirm refused, names the person; HR deletes and re-uploads | AC-32, AC-34 |
| Leaver after go-live (F&F) | Not changed; owed list keeps the balance; HR types it | AC-45, AC-67 |
| Company transfer mid-way | Company re-read at confirm | AC-34 |
| Mid-month joiner / joined after first month | Refused with reason | AC-6 |
| Excel mangles IDs and dates | IDs trimmed; only real date cells or `yyyy-mm-dd`; else the row names the column | AC-4 |
| Months-paid typed as months-left | Caught by the balance rule | AC-5 |
| Re-upload of the same file | Rows for people already in a draft or live batch refused | AC-8 |
| Connection drops while sending | The screen keeps the batch id and says it may have gone through, "check the batch before sending again" (095 pattern); Send on a Sent batch is a no-op, not an error | AC-19 |
| Two HR people on one draft | Only the importer sends or deletes; the other is refused | AC-19 |
| Cancelled slip, amended deduction | Amend of a loan deduction is already refused (`refuse_amend_of_loan_deduction`, line 1192); unchanged | AC-55 |
| Time zone | All "today", "this month" use the site date (`nowdate`), as 095 does | AC-12, AC-38 |
| Negative balance, carry-forward, half days, holidays | Not applicable: no leave or attendance involved | — |

---

## 12 · Non-functional requirements (from `nfr-budget`, `07` §3)

| Item | Number | Source |
|---|---|---|
| Rows | About 495 at DTC; refuse above 1,000 | OPS-11, OPS-13 |
| File | ≤ 2 MB, `.xlsx` or `.csv` by content | OPS-13 |
| Check and Confirm | In the web request. 500 rows ≤ 30 s; also time 1,500 and write both | OPS-14 (timeout 120 s) |
| Confirm | One transaction, no commit inside, row lock | OPS-10, OPS-15, OPS-16 |
| Owed list | 15 a page, server paging, one group-by, **no cache** | OPS-6 |
| Employee card | No new call, only more fields in the existing `page()` | OPS-5 |
| Rate limits | 3 wrong totals an hour (and 10 checks an hour unless R-D3 is taken); no new nginx rule | OPS-17 |
| Scan | Private, PDF/JPG/PNG by content, ≤ 2 MB | OPS-7 |
| Background job | None (fallback only if AC-36 fails; then queue `long`, batch id only) | OPS-1, OPS-14, OPS-21 |
| Personal data | Debt balance = sensitive. Never in a log line, never cached, never in a notification | 01c §2 |

---

## 13 · Data migration and backfill

- **Existing tenants:** the 12 fields are added by `after_migrate` (`FIELDS` pattern) with defaults meaning "not opening". **Nothing is recomputed, nothing is created for existing rows.** AC-60 proves the existing 095 rows are unchanged.
- **DTC cut-over (data, not migration):** the file itself, rehearsed on a copy first (AC-61, AC-62). Cut-over rule per person: **one route only**. The plain deductions are removed by the confirm step; payroll must not also import the same loan as a new plain deduction after.
- **Rollback:** before confirm, delete the draft (nothing else changes). After confirm, a database backup with a proven restore (AC-61). Code rollback: redeploy the previous tag with migrations off; the extra fields stay unused and harmless (OPS-25).

## 14 · Notifications and messages

**No email, no bell notice, no message to any employee at go-live** (PRIV-3; 01b §10 "Not in this slice"). AC-31 asserts it. The only messages are on-screen, with the exact text of 01b §4.1-4.4 and §6 above. Nothing says the pay of a named person in a notice. Refusal texts name the row and the ID, never the pay of someone else.

## 15 · Localisation and accessibility

Every string above is wrapped in `_()` and added to `en.csv`. Rupees use `rupees()` in en-IN whole-rupee format (`advance_loans.py:256`); months use `_month_label`. Hindi: the portal is English-only today (all users `en`); not made worse, not designed here. Employee card is the 095 card: 16 px fields, 44 px tap targets, the progress bar has a text twin ("5 of 10 paid"), status is never colour alone, red only for refused rows and wrong total, never for debt. Desk screens hold at 390 px.

## 16 · Audit and traceability of data

Rebuildable a year later from: row fields (§5.2), the Version row, the audit records of AC-58, and the removed-deduction text. Retention: the opening rows and the new deduction rows follow the 095 request and payroll records (counsel 21 Nov: wage records at least 5 years; 095's own retention C-5 still open). Nothing is purged in this slice.

---

## 17 · Compliance-impact sub-analysis (built on `01c`; I am not a lawyer)

### 17.1 Data touched

| Field / object | Class | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Original amount, monthly amount, months paid/left, kind, started on, first month | sensitive (debt, pay deduction) | show the debt, drive the deduction and the one-loan rule | **not recorded**: employer's payroll duty; DPDP legitimate use is a counsel matter (C-1) | **Yes**: balances brought forward. Impossible without it: the deduction needs the figure |
| Batch id, state, confirmer, confirmed on, removed text | internal (audit) | prove who did what | same | Yes |
| Signed sheet held (Y/N), scan | sensitive; scan carries a signature | proof in a dispute | same; counsel Q5, C-2 open | Yes (scan optional, R-D1) |
| Uploaded file, refused download | sensitive | one check run | — | **Not kept** |
| New Additional Salary rows | pay | the slip line | payroll records | Yes (~412 rows) |
| Bank data, interest, history, reasons | — | — | — | **Not collected** |

### 17.2 Obligations engaged

| Obligation | Source | What this slice must do | Feature that does it |
|---|---|---|---|
| Accuracy of data used to decide a deduction | DPDP s.8(3) (01c §5, read 11 Dec 2026, a mirror not the gazette) | Two-person control, balance rule, employee can see and challenge | AC-5, AC-21 to AC-24, AC-37, AC-42 |
| Access control and access logs | DPDP s.8(5), Rule 6 (baseline) | Role-scoped reads, logged exports and confirms | AC-2, AC-45 to AC-49, AC-57, AC-58 |
| Log every export | Counsel 31 Oct 2026 (by analogy, **inference**) | Template and refused downloads logged | AC-1, AC-14, AC-58 |
| Deductions from wages | Code on Wages 2019 ss.18, 23, 24 (01c §5) | **Not decided here.** Open C-1, C-3 | Q5 record only (AC-51) |
| Wage records 5 years | Counsel 21 Nov 2026 | Nothing purged | §16 |
| Feature map: A1 sensitivity classes | `compliance-feature-map.md` | A1 not built; each class enforced by hand as in 095 | §8 matrix |

### 17.3 Visibility delta
**New:** HR Manager and Loan Approver (their companies) read every old loan and advance with names, in one list. The employee reads their own. The CXO reads totals. **Must NOT:** line manager, HR User, accounts roles, peers, a System Manager alone (names). **Residual, stated plainly:** stock Additional Salary already lets HR User and System Manager read the new Loan EMI rows per person (ALV-647, not widened in kind, about 412 more rows); "CXO sees totals only" is a default, not a barrier (a System Manager can grant themselves roles).

### 17.4 Decision automation
The system does **not** decide about a person. HR brings in the figure from the old books; a second named human confirms; the employee sees the figure and the source, and is told "tell an HR Manager. You cannot change them yourself." The accountable humans are the HR Manager (importer) and the Loan Approver (confirmer). The system's one automatic act is the monthly deduction line it then produces, which follows the confirmed row. Contest route: tell HR; HR cancels the row and a one-row batch needs a second person. No AI anywhere.

### 17.5 Retention and deletion
Rows and deduction rows: wage-record period, no purge here. The scan: **value not decided (C-2)**. Draft rows deleted by HR go to Deleted Document, readable by System Manager (01c Worry 3, inference). Nothing is erased on request in this slice.

### 17.6 ⚠ Open compliance questions

| Question | Who must decide | What it blocks |
|---|---|---|
| **C-1 / Q5** May a loan or advance given before Alvora be recovered monthly on the strength of the old books, or must each employee consent in writing? | Counsel, through the user | **Switch-on at DTC**, not the build. Until then Yes/No is recorded and nothing blocks (user, 11 Dec) |
| **C-2** How long may the scan be kept; must HR keep the paper? | Counsel | The retention value; and nothing if R-D1 is taken |
| **C-3** Must our system check the 50% cap of total deductions (Code on Wages s.18(3))? | Counsel | Whether a cap check becomes a requirement (none added) |
| **Q4** Is the old balance already in DTC's ledger, so a journal is needed? | DTC accountant | Whether the "no Payment Entry" rule is enough; kill criterion 3 in the brief |

### 17.7 AI features
None. No AI sets, drafts or reads anything in this slice. No prohibited capability is required.

---

## 18 · Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| **D-A** ⚠ awaiting the user's decision | Hide the batch total on the confirm screen and drop the difference from the wrong-total message? | User | AC-24 to AC-26, two lines of prototype-v2 |
| **D-B** ⚠ awaiting the user's decision | System Manager may import only with HR Manager too? | User | AC-2, AC-47 |
| **D-C** ⚠ awaiting the user's decision | Confirmer = Loan Approver of every company in the batch? (Side effect: a finance person given that role can also approve ordinary requests.) | User | AC-21 to AC-23 |
| O-1 | Take R-D1 (drop the scan), R-D2 (drop the refused download), R-D3 (drop the upload limit)? | User | AC-14, AC-26, AC-52 |
| O-2 | How many DTC people have an old loan **and** an old advance? (If many: one row per kind.) | DTC payroll (Q6) | AC-8 |
| O-3 | **Who may cancel a wrong Live opening row?** No role holds `cancel` on Employee Advance in `ROWS`, so today only Administrator or a System Manager data fix could. SEC-12 says "cancel it and its deduction" | User, security engineer | The correction path after go-live; not the first day of work |
| O-4 | Which audit record (Access Log or Comment), which rate-limit helper (`field_app_limits.py` not read), how Script Report export is refused | Engineer | AC-46, AC-58 (decided in 04) |
| O-5 | First-month rule: this month or later, refuse where a submitted slip covers it. Confirm? | User, payroll | AC-12 |
| O-6 | Add a grey "Left" chip to the owed list? | User | AC-45 |
| O-7 | Keep the code's "The company allows 1 at a time." clause in the refusal, or use the prototype's shorter sentence? | User | AC-39 |
| Q4, Q6, Q5 | As in the brief | DTC accountant, payroll, counsel | Do not block design or the first day of build |

None of these blocks the first day of work.

## 19 · Assumptions

- `[ASSUMPTION]` Only the importer sends or deletes a draft (AC-19).
- `[ASSUMPTION]` One opening row per person across kinds (brief decision) until O-2 answers.
- `[ASSUMPTION]` The Desk Script Report can be made non-exportable; if not, a Desk page replaces it.
- `[ASSUMPTION]` hrms `Additional Salary` with `is_recurring` accepts the Advance Recovery component the way it accepts Loan EMI (`overlap` check is per component, `additional_salary.py:105-127`); not run.
- `[ASSUMPTION]` No stock report treats an Unpaid opening Employee Advance as money to pay out.

---

## 20 · Subtract pass

Removed from my first plan: a batch DocType (§5.1); an `alvoraa_open_by` and `alvoraa_open_on` field (the row's `owner` and `creation` do it); a stored "balance now" field (derived, so it cannot disagree); a "last amount" column (D4); a status screen for batches (the confirm queue is one query); a notification at go-live; a permission level to hide the signed-sheet answer over REST (accepted, PRIV-3); a 50% cap check (C-3). **Recommended for the user to remove: R-D1, R-D2, R-D3.** Kept on purpose: the typed total with the hidden figure, the lock, the removal list, because each is one small piece that closes a money path.

---

## 21 · Traceability

`Test` = the planned test `test_ac_<n>` in `test_advance_opening_174.py`. **No test exists yet, so every row's status is "AC written, test planned", not "tested".** Items marked *release* are checked by a person on the copy or the server, not by a unit test.

### 21.1 Brief

| Source | Line | Story | AC | Status |
|---|---|---|---|---|
| Brief §1 | Payroll: running loans and advances inside with the right balance | US-1, 2, 4 | 5, 16, 28, 29 | covered |
| Brief §1 | Employee: see what I still owe on the same page, matches payslip | US-5 | 37, 38, 42 | covered |
| Brief §1 | Management: who owes what today | US-6, 7 | 45, 47 | covered |
| Brief §3 | Nobody asks for history; no interest; no per-employee form; no late fee | — | none (not built) | not adopted by design (brief) |
| Brief §3a | Better way: ordinary Employee Advance with marker, no new DocType | all | §5.1, AC-53 | covered |
| Brief §5 | Employee card "5 of 10 paid, still owe, last EMI, Started before Alvora" | US-5 | 37, 42 | covered |
| Brief §5 | Phone-only readable, whole rupees | US-5 | 44 | covered (manual) |
| Brief §5 | Line manager sees nothing | US-10 | 48 | covered |
| Brief §5 | HR import template, check, refused list with reason | US-1 | 1-15 | covered |
| Brief §5 | Batch total compared with old books | US-3 | 24, 25, 62 | covered |
| Brief §5 | Owed-today list; CXO totals no names | US-6, 7 | 45-47 | covered |
| Brief §5 | "Something looks wrong" button | — | none | **Later** (brief) |
| Brief §6 G1 | Old loan visible to page and rules | US-5 | 37, 39, 40 | covered |
| Brief §6 G3 | All-loans list | US-6 | 45, 46, 50 | covered (Q1 in) |
| Brief §6 G6 | Full and Final | — | 67 (documents the gap) | **Out** (user) |
| Brief §6 G7 | Skipped month | — | none | **Out** (user) |
| Brief §6 | Leaver before import refused with row number | US-1 | 6 | covered |
| Brief §7 | WOW: second loan refused with what is owed | US-5 | 39 | covered |
| Brief §8 | (a) one file, refused rows with reason | US-1 | 3-14 | covered |
| Brief §8 | (b) drafts with batch tag, deletable | US-2 | 16, 20 | covered |
| Brief §8 | (c) batch total check | US-3 | 24, 25, 62 | covered |
| Brief §8 | (d) employee card; (e) rules read opening rows | US-5 | 37-41 | covered |
| Brief §8 | No Payment Entry ever | US-4 | 35 | covered |
| Brief §8 | Bypass HR-only; engineer names the rules | US-9 | 53, 66 | covered |
| Brief §8 | One template for loans and advances | US-1 | 1, 4, 38 | covered |
| Brief §10 | Measures: batch total to the rupee; slip check; side sheets; tickets | — | 62 (rupee, slip); others measured after go-live by people | partly covered; the last two are post-go-live measures, no AC (not testable in code) |
| Brief §12 | Loss recovery and incentives stay plain Additional Salary | — | none | not in scope (brief) |
| Brief §14 | Existing 095 loans keep their meaning | US-12 | 55, 60 | covered |
| Brief §14 | Do not deduct twice | US-4 | 10, 29, 30, 34 | covered |
| Decision Q1 | G3 list in; names HR/Loan Approver/finance; totals CXO | US-6, 7 | 45, 47 | covered; "finance" replaced by Loan Approver under D-C ⚠ |
| Decision Q2 | HR Manager or System Manager only imports; second person confirms | US-1, 3 | 2, 21, 22 | covered; System Manager narrowed by D-B ⚠ |
| Decision Q3 | EMI as in old books | US-4 | 31 | covered |
| Decision Q5 | Record signed Y/N and scan; do not block | US-8 | 51, 52 | covered |
| Decision Q7 | Plain deductions removed in the same step | US-4 | 10, 30 | covered |
| Decisions Q4, Q6 | Still open | — | — | open (§17.6, O-2) |

### 21.2 Prototype-v2 screens

| Screen | Story | AC | Status |
|---|---|---|---|
| HR start (template, month picker, file chooser, "Choose a file first.") | US-1 | 1, 12 | covered |
| HR check, refused, filters, 20 a page, plain-deduction notice, footer card | US-1 | 10, 13, 14 | covered |
| HR check, clean | US-2 | 16, 51 | covered |
| Delete sheet | US-2 | 20 | covered |
| HR waiting ("Waiting for a second person") | US-2 | 19 | covered |
| HR live | US-4 | 28 | covered |
| Finance confirm (facts, "What happens", typed total) | US-3 | 25, 27 | covered; **the total above the box and the difference message are changed by D-A ⚠** |
| Finance wrong total | US-3 | 24 | covered, changed by D-A ⚠ |
| Finance same person | US-3 | 21 | covered |
| Finance empty | US-3 | 27 | covered |
| Employee card (loan), card (advance), "Not available" | US-5 | 37-42 | covered |
| Owed (names), empty | US-6 | 45, 50 | covered |
| Owed (CXO totals, small-group merge) | US-7 | 47 | covered |
| No access | US-10 | 48 | covered |
| Desk record (Signed sheet, scan) | US-8 | 51, 52 | covered |
| Not drawn: wrong-shape file; connection drops; two HR on one draft | US-1, 2 | 3, 19 (+ §11) | covered |

### 21.3 SEC, PRIV (from `01c`)

| ID | Story | AC | Status |
|---|---|---|---|
| SEC-1 | US-1 | 2, 6, 9, 14 | covered (D-B ⚠) |
| SEC-2 | US-9 | 18, 53, 55, 66 | covered |
| SEC-3 | US-2 | 16-18, 20 | covered |
| SEC-4 | US-3 | 21-26 | covered (D-A ⚠, D-C ⚠) |
| SEC-5 | US-4 | 32-34 | covered |
| SEC-6 | US-4 | 10, 11, 29, 30, 34 | covered |
| SEC-7 | US-4 | 35 | covered |
| SEC-8 | US-1 | 3, 4, 14, 16 | covered |
| SEC-9 | US-8 | 52 | covered (R-D1 may drop) |
| SEC-10 | US-6, 10 | 45, 46, 48, 49 | covered |
| SEC-11 | US-11 | 24, 57, 58 | covered |
| SEC-12 | US-9 | 54, 56 | covered |
| PRIV-1 | US-1 | 1, 16 | covered |
| PRIV-2 | US-7 | 47 | covered |
| PRIV-3 | US-5 | 31, 37 | covered |
| PRIV-4 | US-12 | none in code | **gap by design**: a switch-on checklist (privacy notice, counsel C-1 to C-3, scan retention), not code. Listed in §17.6; needs the user's confirmation that a checklist item is enough |
| PRIV-5 | US-5, 8 | 42, 51 | covered |
| 01c §9 Worry 2 (branch-scoped HR sees every store) | — | none | **not adopted, not decided**: checked-for-DTC is "not checked"; goes to the rehearsal count (AC-62). Needs the user's note |
| 01c §9 Worry 3 (Deleted Document) | — | none | accepted by 01c; user to accept R-risk |

### 21.4 OPS

| ID | Status | AC |
|---|---|---|
| OPS-1 (no job, queue, app) | recommended, awaiting the user | 64 |
| OPS-2 (drafts, batch tag) | recommended, awaiting | 16, 20 |
| OPS-3 (rehearsal; 095 stay "not opening") | recommended, awaiting | 55, 60, 62 |
| OPS-4 (batch total) | recommended, awaiting | 24, 62 |
| OPS-5 (no new call on card) | recommended, awaiting | 37 (single `page()` call; assert no new endpoint) |
| OPS-6 (page on server, no cache) | recommended, awaiting | 45 |
| OPS-7 (scan private, 2 MB) | recommended, awaiting | 52 |
| OPS-8 (nothing public) | recommended, awaiting | 14, 65 |
| OPS-9 (no job; limits) | recommended, awaiting | 3, 36 |
| OPS-10 (one transaction) | recommended, awaiting | 32 |
| OPS-11 (about 495, design for 1,000) | FYI | 3, 36 |
| OPS-12 (backup, proved restore) | recommended, awaiting | 61 |
| OPS-13 (file limits) | recommended, awaiting | 3 |
| OPS-14 (request, timing trigger) | recommended, awaiting | 36 |
| OPS-15 (one transaction, forced failure) | recommended, awaiting | 32 |
| OPS-16 (lock, no double confirm) | recommended, awaiting | 33 |
| OPS-17 (rate limits) | recommended, awaiting; narrowed by R-D3 | 26 |
| OPS-18 (server-side routes and roles) | recommended, awaiting; confirmer role = D-C ⚠ | 2, 21, 22, 48 |
| OPS-19 (downloads are responses) | recommended, awaiting | 14, 65 |
| OPS-20 (logging, no per-person data) | recommended, awaiting | 1, 58 |
| OPS-21 (no job arguments with data) | recommended, awaiting | 36 |
| OPS-22 (backup sequence) | recommended, awaiting | 61 |
| OPS-23 (rehearsal with forced failure) | recommended, awaiting | 32, 62 |
| OPS-24 (monitoring after) | recommended, awaiting | 63 |
| OPS-25 (release shape) | recommended, awaiting | 60, 64 |

### 21.5 Persona scenarios (brief §13)

| Heading | Scenario | Story | AC | Status |
|---|---|---|---|---|
| Cross-functional | Opening rows read by the one-loan rule | US-5 | 39, 40 | covered |
| Cross-functional | Existing reports now count opening rows | US-9 | 68 (Summary report closed), 49 | covered; engineer confirms no other stock report reads Unpaid rows (assumption §19) |
| Cross-functional | Ledger: no Payment Entry; is the old balance already in the books? | US-4 | 35; Q4 | covered for the code; Q4 open (accountant) |
| Cross-functional | Leaver after cut-over, F&F ignores the loan | — | 67 | **Out** (user, G6); HR checklist |
| Cross-functional | Company transfer mid-loan | US-4 | 6, 34 | covered |
| Cross-functional | Skipped month | — | none | **Out** (user, G7) |
| Cross-functional | Re-import of the same file | US-1 | 8 | covered |
| Cross-functional | Payroll Entry journal needs an account per component | — | none | **Out** (brief: already needed today) |
| Usage bias | Excel mangles IDs and dates | US-1 | 4, 6, 13 | covered |
| Usage bias | Month-count typed wrong | US-1 | 5 | covered |
| Usage bias | Employee opens only the payslip | — | none | **Accepted in the brief**, no AC |
| Usage bias | Manager with 40 reports asks "who has a loan?" | US-10 | 48 | covered |
| Usage bias | CXO looks once a month, needs one total | US-7 | 47 | covered |
| Usage bias | 3 wrong rows found after submit | US-2 | 17, 20, 54 | covered (drafts, delete before confirm; after confirm a one-row fix, O-3) |
| Psychology | New balance the employee never saw | US-5 | 37, 42 (source line); signed-sheet block is Q5 | covered for the wording; **hard block open (counsel)** |
| Psychology | Debt ranking if anyone could see it | US-6, 7 | 45, 47 | covered (name sort only, no red, no amount sort) |
| Psychology | Manager feels blind | — | 48 | **Accepted in the brief** (privacy wins) |
| Psychology | HR blamed for a wrong balance | US-2, 4 | 16, 20, 24, 62 | covered |
| Psychology | Leaving a loan off the file to avoid the rule | US-1 | 10 (footer count of plain deductions not in file) | covered by the footer; **who checks the file against the old books = the second person typing the total** (user, Q2) |
| Added by me | A leaver's balance missing from the owed list | US-6 | 45 | covered; chip O-6 |
| Added by me | A guess at the total by trial | US-3 | 24, 26 | covered (D-A) |
| Added by me | The finance person given Loan Approver can approve ordinary loans | US-3 | none | **gap: user's decision D-C**; consequence named in §0 |

### 21.6 Gaps listed (nothing untraced is hidden)

1. **PRIV-4** has no AC, by design (a switch-on checklist). Needs the user's confirmation.
2. **Brief §10** last two measures (side sheets, tickets) have no AC; measured by people after go-live.
3. **01c Worry 2** (branch-scoped HR role at DTC) has no AC; only the rehearsal prints the count. Needs the user's note.
4. **The finance-role side effect** under D-C has no AC; it is a decision.
5. Every row says "test planned": **no test file exists yet**.

---

## 22 · Ready check (`definition-of-ready-done.md`)

| Box | Result |
|---|---|
| Brief approved by the user | **Yes** ("build slice 174 with your recommendations", 11 Dec) |
| Prototype reviewed and agreed | **Yes** (prototype-v2). Two lines of it change if D-A is taken |
| User's feedback logged in `ux-learnings.md` | **Not checked** (the file shows modified in the shared checkout; I did not read it) |
| `01c` and `07` §1-3 written with SEC, PRIV, OPS | Yes |
| Gap analysis done against the code I read | Yes, with `[UNVERIFIED]` marks on 5 items for the engineer |
| Epic and stories, INVEST, sized, with "must not" stories | Yes (12 stories, 42 points, none above 5) |
| Every story has at least one Given/When/Then with an oracle | Yes (67 ACs) |
| Traceability complete | **Yes, with 5 gaps listed in §21.6**, each with an owner or a user decision |
| Permission matrix with negative cases | Yes |
| State diagram, every transition names actor and guard | Yes (batch and row) |
| Edge cases, NFR numbers, migration, compliance sub-analysis | Yes |
| Every ⚠ COMPLIANCE question has an owner and a blocked item | Yes (C-1, C-2, C-3, Q4) |
| Prohibited capability | None needed |
| Open questions have owners; none blocks day one | Yes |

**Result: READY, with three conditions.** (1) D-A, D-B and D-C are written in their recommended form and marked "awaiting the user's decision"; if the user flips any, the lines named in §0 change before the build touches them. (2) The user answers O-1 (drop R-D1/2/3 or keep them as agreed). (3) The five `[UNVERIFIED]` items (§5.4) are settled by the engineer in the impact analysis, and a failing result goes back to the user. Ticking every box does not approve anything; the user still decides.

## Decisions taken (11 Dec 2026, the user: "yes to all, go with your recommendations")
- **D-A yes:** the confirm screen hides the batch total until the typed figure matches; the wrong-total message gives no amount and no direction.
- **D-B yes:** a System Manager may import only if they also hold HR Manager. DTC's payroll people (Raj Kumar, Rama Pandey) hold HR Manager (her decision 7 Dec), so they import. The import does NOT also accept DTC's own "Payroll team" role.
- **D-C yes:** the second person is a Loan Approver of every company in the batch, never the importer. Side effect accepted: a Loan Approver can also approve ordinary advance and loan requests.
- **O-1 / R-D1, R-D2, R-D3 dropped:** no scan upload (the signed-sheet Yes/No stays), no refused-rows download (the on-screen list stays), no 10-uploads-an-hour limit (the wrong-total limit stays). ACs, SEC/PRIV/OPS lines tied only to these become "not adopted — user decision 11 Dec".
- **Engineer's defaults (O-2, O-3, O-5, O-6, O-7):** the recommended answers in §18 stand; the engineer confirms them in the impact analysis.
- **OPS-13..25:** adopted as recommended, minus OPS lines tied to the dropped scan, download and upload limit.
- Incentives and loss recovery stay out of this slice (plain Additional Salary via Data Import, as the playbook says).

## Added requirement (11 Dec 2026, the user)
"Give clear and informative message to the user so that they understand what is going on, in the error message as well as import logs."
- Every refused row names: row number, employee ID and name, the column, the actual values, what is wrong, and what to fix.
- Plain deductions to be removed are listed by person and amount on the preview and in the batch log.
- The batch log states in plain words who did each step and when, row counts (checked / accepted / refused), the confirm outcome (without revealing the total, D-A), rows live, deductions removed, first deduction month. A failed confirm says nothing went live, and why.
- No stack traces or internal field names. Security/audit log rows stay counts and totals only (OPS-20).
- (11 Dec 2026, the user: "keep the record number in the message") A row blocked by an open loan names that loan's record number in brackets, so payroll can open it — this replaces her earlier example wording.

## Review decisions (11 Dec 2026, the user: "yes to all, go with your recommendations")
1. **Leavers (review M1):** for an employee who has left, months count as paid only up to the relieving date. Example: ₹27,500 at ₹5,500/month, relieved 15 Feb → owed list and card show ₹16,500 in April, not ₹11,000.
2. **Hidden total (security SEC-4 partial):** the confirm screen's "See the rows" shows only Employee ID, name and kind (Loan/Advance) — no monthly amount, months or balance. Changes one line of prototype-v2; approved.
3. **Desk form wording (review m3):** "cancel this record" becomes "Ask the Alvora team to cancel this record."
4. **Two-company batch (review m2):** a Loan Approver who is not approver for every company in the batch sees "This batch has people from a company you are not a Loan Approver for." and no Confirm button; the dead guard is fixed, not kept.
Also, no decision needed: a failed confirm shows a plain sentence, never raw Frappe text (m4); the Administrator undo runbook cancels the opening advance in the same sitting as its deduction (m1).

## Re-review decisions (11 Dec 2026, the user: "yes to all, go with your recommendations")
- SEC-4 completed: a Loan Approver can no longer open or fetch Draft/Sent opening rows (Desk or REST). The confirm makes rows live with system rights (ignore_permissions on the submit) only after all its own checks pass (right person, every company covered, typed total matches). The confirm screen stays the only place a batch is seen (names, IDs, kind).
- 095 loans in the owed list also count months as paid only up to the relieving date (same rule as opening rows).
- A leaver who still owes stays on the owed list after the original end month.
- Trade-offs accepted: failed-confirm text kept in the Error Log (System Manager only); relieved on the 1st counts that month as paid (slip rule). 06-security-review.md §3 to be corrected on the Error Log.
- (11 Dec 2026, under the user's "go with your recommendations") Trade-off accepted: only the person who made a batch can read its Draft/Sent rows; a System Manager + HR Manager who did not make it cannot. If the maker leaves, the Administrator reads or deletes the draft. Owner: the user.

**Residual risks accepted (the user, 11 Dec 2026, in writing):**
- R-1: a System Manager (CXO) can read each person's monthly deduction and can give themselves roles. This was true before the slice.
- R-2: row errors that cancel each other out still pass the typed total. The per-row checks still run.
