---
slice: 175-loan-one-click-payout
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-11
status: draft
inputs: [01-product-brief.md, 01a-ux-opportunities.md, 01b-ux-design.md, prototype-v2/index.html, 01c-security-privacy-requirements.md, 07-devops-inputs.md]
---

# 175 · Loan one-click payout: functional spec

Risk tier **1** (it moves a salary deduction and records money). Read: worktree `175-loan-one-click-payout`, HEAD `e477e38c7`. Slice 174 read in `/Users/mac/hr-app/.claude/worktrees/174-loan-opening-balance` at `6a87c65c2` (**not on dev; 174 lands first, 175 is rebased onto it**). Nothing was run: no bench, no site, no test. Every line number below was read this session; "UNVERIFIED" marks what I could not read (ERPNext source is not in this checkout).

## 0 · Bad news and decisions first

1. **The prototype and 01b name the wrong salary component.** The "component missing" dialog says "Loan Recovery". The code says the loan component is **"Loan EMI"** and the advance component is **"Advance Recovery"** (`advance_loans.py` L46-47). The spec uses the real name. Needs your yes because it changes a drawn word (Q-1).
2. **Home "Needs you" is documented as "the caller's own facts only"** (`home_api.py` `_needs` docstring, L590-596). The two HR rows name other people. The design you agreed has them. I specify them as agreed, behind the HR Manager check, and the engineer must edit that docstring. Q-2.
3. **Full and Final can be wrong in both options, and nothing in this slice fixes it.** `get_receivable_component` reads stock `paid_amount − claimed − returned` (`full_and_final_statement.py` L352-356). "HR records the paid date" never sets `paid_amount`, so an unpaid loan balance is not recovered in Full and Final (this is today's behaviour: DTC has 0 Payment Entries). A submitted draft sets `paid_amount` to the full advance, and EMIs taken through Additional Salary do not reduce it, so Full and Final could ask for the whole ₹30,000 back after 6 EMIs. Your decision A3 was to test this before release. AC-58 does that; it records the result, it does not change Full and Final.
4. **Q1 (counsel, may an advance come off pay before the money is paid) is still open and blocks release to DTC**, not the build (01c decisions).
5. **Option 2 ("Make a draft payment for accounts") has no customer today.** DTC and Grace have 0 GL Entries (brief, Q4). I recommend building it as a second release (§3, "Recommended drops"). The spec is complete for both so you can cut cleanly.

## 1 · Cross-module reach

| Area | Touched? | How |
|---|---|---|
| `alvoraa_portal` | **Yes, all of it** | `advance_loans.py`, `hr_api.py`, `home_api.py`, `employee_advance_loans.js`, `ess/portal.js` loan card, `tests/` |
| `hrms` | Read, one stock call | `employee_payment_entry.get_payment_entry_for_employee` (option 2 only); stock Employee Advance fields; Full and Final reads `paid_amount` |
| `erpnext` | Payment Entry (option 2 only), Account, Mode of Payment | Not readable here, see W-4 |
| `frappe` | Company form, Custom Field, Version rows, Error Log, savepoint | no change |
| `alvoraa_goals`, `alvox_compensation` | No | none |

HRMS domains: **payroll** (Additional Salary, salary slips, Full and Final), **expenses/advances** (Employee Advance, Payment Entry), **org structure** (company scope of HR Manager). Not leaves, attendance, appraisals, goals, learning.
Personas: **HR Manager** (does everything new), **Employee** (accepts; reads one card), **Loan Approver** (reads the new fields, nothing else new), **CXO** (nothing changes; sees none of this), **Accounts user** (option 2 only; stock rights, no change). Line manager: nothing.

## 2 · Question the ask

The stated pain is four steps in the right order (brief §2). The user's real cause: HR is also the accounts person and forgets or misorders steps. Scope was cut twice by you: no ledger entry by default, and payout recording a per-company setting. The spec solves that. One thing the brief names but nothing fixes: **an HR person who forgets "Record payment" leaves the employee's card on "Waiting for payment"** (D3, not built; measured instead, AC-60).

## 3 · Gap analysis

| Requirement | What is there today (read) | Verdict | Cost |
|---|---|---|---|
| Tick makes the deduction too | `set_documents` (L1061) writes the tick only; `create_deduction` (L1104) is a separate whitelisted call, no commit inside (read L1104-1190); `_hr_checked` takes the row lock (L1039) | **Extend**: move the body of `create_deduction` into one helper used by both; call it from `set_documents` | M |
| Employee's accept makes the deduction | `accept_request` (L750) writes the accept and notifies HR; `create_deduction` needs `_hr_checked` and HR's own rights | **Extend**: same helper, run by code for this one request, accept kept if it fails (D1) | M |
| Paid on, Paid by | Employee Advance has stock `paid_amount` (read-only, set by Payment Entry and Full and Final) and `mode_of_payment` (Link, feeds the stock Payment button). No date. | **Configure**: 2 Custom Fields in the existing `FIELDS` dict, server-owned. Stock `mode_of_payment` rejected: a Link to a per-tenant master, and filling it changes what the stock Payment button builds. Stock `paid_amount` rejected: setting it triggers `set_status` and changes Full and Final | S |
| Record payment (dialog + server call) | Nothing | **Build new** (one function + one wrapper + one dialog). No cheaper rung: nothing in stock writes a date by hand | S |
| Company setting "How a loan payout is recorded" | Loan policy = Custom Fields in the "Advances and loans" section of Company (`FIELDS["Company"]`, L176-195), guarded by `guard_company_settings` (L1017) | **Configure + Extend**: 3 more Custom Fields, guard extended. **Not** added to `POLICY_FIELDS` (SEC-9) | S |
| Draft Payment Entry (option 2) | stock builder exists; `refuse_payment_before_accept` already checks drafts on validate (L1316) | **Extend**: call the stock builder, then set account/mode, insert as draft. No hook | M (release 2) |
| Reminder after last EMI | No code (brief, 01a). `lapse_unanswered` is the only daily job on this module (hooks L803) | **Extend**: a Home "Needs you" row computed when Home loads. **Drop** the daily job and any bell/email: the row is the reminder; nothing is stored, so nothing can go stale | S |
| "Accepted, no deduction" row for HR | None | **Extend**, same function as above | S |
| Employee card states | `page()` (L924) and `portal.js` ~L15363-15474 | **Extend**: 3 new keys per history item; card text edits | M |
| Full and Final | stock, see §0.3 | **Drop** any code change; **test only** (A3) | S |
| Month field on the tick (D2), "payment not recorded" reminder (D3), drafts older than N days, Hindi, CXO number, payslip/bank-file payout, auto-submit, auto-tick Documents returned | n/a | **Drop / later** (your decisions) | n/a |

**Rung:** configuration + code inside existing calls. No new DocType, hook, job, queue, app. Single source of truth for "paid": the submitted Payment Entry if one exists, else Paid on on the request.

### Recommended drops (you decide; the spec keeps everything agreed until you say)
- **R2 = option 2** (US-4, US-5): about 8 points, the only part that writes an accounting entry, adds W-1, W-4, Q2, §0.3 second half and the Company fields. DTC and Grace stay on option 1. Build when a tenant keeps books in Alvora.
- If US-4/US-5 are dropped, the "one live Payment Entry" check in AC-19 and the "submitted Payment Entry wins" rule in AC-27 **stay** (hand-made Payment Entries by accounts users still exist): they are cheap.

## 4 · Process flow (worked example first)

Ravi Kumar (EMP-0007), loan ₹30,000, EMI ₹5,300 × 6, company asks for "2 cancelled cheques". Asked 2 Jan, approved by Sakshi Verma 5 Jan, accepted 8 Jan, today 14 Jan 2027.

| # | Who | What | Result |
|---|---|---|---|
| 1 | Ravi | Accepts on his phone (8 Jan) | Card: **Waiting** |
| 2 | HR (Meena) | Opens HR-ADV-00042, clicks **Documents received, start deduction** (14 Jan) | One save: tick, Received on 14 Jan, deduction ₹5,300 × Feb to Jul. Card: **Waiting for payment** |
| 3 | HR | Pays Ravi outside Alvora, clicks **Record payment**: Paid on 15 Jan, Cash | Card: **Paid on 15 Jan 2027 · Repaying** |
| 4 | Payroll | Feb to Jul slips take ₹5,300 | Card counts "1 of 6 paid" etc. |
| 5 | System | After Jul ends | Home "Needs you" row for HR: fully repaid |
| 6 | HR | Gives papers back, clicks **Documents returned** | Done; row goes |

```mermaid
flowchart TD
  A["Ravi accepts (8 Jan)"] --> B{"Loan and company names documents?"}
  B -- "No, or an advance" --> C["Accept saved, then deduction tried (loan Feb, advance this month)"]
  B -- Yes --> D["HR collects papers, ticks Documents received, start deduction (14 Jan)"]
  C --> E{"Deduction possible? (component, no live deduction, first-month slip not submitted)"}
  E -- No --> F["Accept kept. HR Home row: accepted, no deduction. HR uses Create deduction"]
  E -- Yes --> K
  D --> G{"Slip for first month submitted?"}
  G -- Yes --> H["Warning. Go back = nothing saved. Go on anyway = both saved"]
  G -- No --> I{"Anything else refuses? (component, deduction exists, leaver, live payment, option 2 setting wrong)"}
  H --> I
  I -- Yes --> J["Plain words. Nothing saved. Tick stays unticked"]
  I -- No --> K["Deduction made (+ draft payment in option 2). Card: Waiting for payment"]
  F --> K
  K --> L{"Company option?"}
  L -- "HR records" --> M["HR clicks Record payment: date + Cash or Bank transfer"]
  L -- "Draft payment" --> N["Accounts submit the draft; date and mode come from it"]
  M --> O["Card: Paid on date · Repaying"]
  N --> O
  O --> P["Slips take EMI each month"]
  P --> Q["Last EMI month over: HR Home row"]
  Q --> R["HR ticks Documents returned"]
```

Unhappy paths are the state diagram (§5) and edge cases (§11): not accepted/declined/lapsed (no step is possible), leaver, setting changed, draft deleted or cancelled, double click.

## 5 · State diagram (one request, Ravi's loan; the advance and no-documents loan skip "DocsReceived")

```mermaid
stateDiagram-v2
  [*] --> Waiting_for_approval: Ravi asks (2 Jan)
  Waiting_for_approval --> Declined: Sakshi declines (end)
  Waiting_for_approval --> Needs_Ravi_answer: approved 5 Jan
  Needs_Ravi_answer --> Not_accepted: Ravi says no, or 7 days pass (end)
  Needs_Ravi_answer --> Accepted_waiting: Ravi accepts 8 Jan, chip Waiting
  Accepted_waiting --> Deduction_set_waiting_payment: LOAN WITH DOCUMENTS: HR ticks Documents received 14 Jan (tick + deduction in one save)
  Accepted_waiting --> Deduction_set_waiting_payment: ADVANCE or LOAN WITHOUT DOCUMENTS: Ravi's accept makes the deduction
  Accepted_waiting --> Accepted_no_deduction: accept path: deduction refused, accept kept, HR Home row
  Accepted_no_deduction --> Deduction_set_waiting_payment: HR uses Create deduction (existing button)
  Deduction_set_waiting_payment --> Draft_payment_waiting: OPTION 2 only: draft made in the same save
  Draft_payment_waiting --> Paid_repaying: accounts submit, Paid on = payment date
  Draft_payment_waiting --> Deduction_set_waiting_payment: draft deleted or cancelled (HR may Record payment by hand)
  Deduction_set_waiting_payment --> Paid_repaying: OPTION 1: HR clicks Record payment 15 Jan
  Paid_repaying --> Paid_repaying: HR changes the record (option 1 only), Version row kept; each slip takes the EMI
  Paid_repaying --> Fully_repaid: Jul 2027 over
  Deduction_set_waiting_payment --> Fully_repaid: Jul over, payment never recorded (card shows no payment line)
  Fully_repaid --> Documents_returned: HR ticks Documents returned (loan with documents; end)
  Fully_repaid --> [*]: advance, or no documents (end)
```
Terminal: Declined, Not accepted, Documents returned / fully repaid. Reversible: Record payment can be changed in option 1; a cancelled or deleted draft returns the request to "Deduction set, waiting for payment". Nothing else reverses; the tick is **not** undone by this slice.

States an opening-balance row (slice 174, `alvoraa_opening`) can be in: none of the above after "Accepted". It never enters Deduction set, Draft payment or Paid on (AC-33).

## 6 · Data model

All new fields are Custom Fields added in the existing `FIELDS` dict in `advance_loans.py` (L141-200), created by `after_migrate` through `create_custom_fields` (L243-247). Field names are my proposals (new, not read anywhere).

### 6.1 Employee Advance (existing doctype, submittable; `employee_advance.json`)
| Fieldname | Label | Type | Mandatory | Notes | Why not an existing field |
|---|---|---|---|---|---|
| `alvoraa_paid_on` | Paid on | Date | no | `read_only=1`, `allow_on_submit=1`, no list view, no standard filter. Added to `SERVER_FIELDS` (L78-81). `insert_after` the last of the 095 fields (`alvoraa_deduction`) | no date field exists |
| `alvoraa_paid_by` | Paid by | Select `\nCash\nBank transfer` | no | same flags | stock `mode_of_payment` is a Link to a per-tenant master (§3) |

Not stored: the Payment Entry link (found by its reference row when needed, under the row lock), the route taken, who recorded (Version row has it).

### 6.2 Company (existing; the "Advances and loans" section, after `alvoraa_accept_days`)
| Fieldname | Label | Type | Notes |
|---|---|---|---|
| `alvoraa_payout_mode` | How a loan payout is recorded | Select: `HR records the paid date` / `Make a draft payment for accounts`, default the first | Empty (existing companies) **means** the first option. Not in `POLICY_FIELDS`; held in new tuple `PAYOUT_FIELDS` |
| `alvoraa_payout_account` | Paying account | Link Account | `depends_on` mode = draft; checked in code (Data Import skips the form) |
| `alvoraa_payout_mop` | Mode of payment | Link Mode of Payment | same |
(Release 2 only. In release 1 none of the three exist.)

### 6.3 Changes to existing functions (the engineer confirms each by grep of callers)
| Function | Change |
|---|---|
| `set_documents` | `received=1` also makes the deduction (helper `_start_deduction`), checks first, one `_write`. New arg `confirmed=0`. Wrapper `set_advance_documents` (hr_api L3119-3123) gains `confirmed` |
| `create_deduction` | Body moves to `_start_deduction(doc, by_accept)`; the public call keeps its signature, messages and the month dialog |
| `accept_request` | After the accept is saved, tries the deduction inside one savepoint |
| `page()` / `_loan_row` | History item gains `payout_state` (`none`/`waiting_payment`/`paid`), `paid_on`, `paid_by`. `status` words are **not** changed (their readers, `portal.js` L15128, L15283, L15305, stay valid). `paid` becomes true also when `payout_state = paid` |
| `guard_company_settings` | Also guards `PAYOUT_FIELDS` (System Manager only, SEC-8) and validates the account and mode (release 2) |
| `SERVER_FIELDS` | `+ alvoraa_paid_on, alvoraa_paid_by` |
| `home_api._needs` | Appends the rows of `advance_loans.hr_home_rows(user)`; docstring edited (Q-2) |
| New | `record_payment(name, paid_on, paid_by)`, `_start_deduction`, `payout_problem(company)` (release 2), `hr_home_rows(user)`, wrapper `record_advance_payment` in `hr_api.py` |

Reads from slice 174 (after rebase): `OPENING`, `is_opening(row)`, and `_hr_checked` already refuses an opening row (174 L1153-1155); `_refuse_if_closed` refuses money against one (174 L1398-1402).

## 7 · Rules and the exact words (all in `_()`; refusals about permission or integrity go through `access.refuse`, plain validation through `frappe.throw`)

**First month (no month field, D2):** loan = first day of next month; advance = first day of this month (site date, ALV-644). A new joiner starts on the joining day (existing L1166-1167).

**R-1 Tick (loan, company names documents), in this order, nothing written until step 6:**
1. `_hr_checked`; existing refusals of `set_documents` (company names no documents, not approved, not accepted, not accepted-in-time, leaver, already received).
2. Deduction not already there (`DEDUCTION` empty; no live Additional Salary pointing at the request, ALV-626).
3. Salary component exists and is the right kind (`component_problem`).
4. No non-cancelled Payment Entry refers to the request.
5. Slip for the first month already submitted and `confirmed=0`: return `{"needs_confirm":1,"slip","message"}`, **write nothing**.
6. Option 2 only: `payout_problem(company)` empty.
7. Write: Documents received + Received on, Additional Salary (insert + submit), `DEDUCTION`, one `_write`; option 2: draft Payment Entry. **No `frappe.db.commit()`, no `try/except` that swallows** (OPS-7). Any error rolls the whole request back.

**R-2 Accept** (advance, or loan where the company names no documents): the accept is saved and the notice sent exactly as today; then `frappe.db.savepoint(...)`; `_start_deduction(by_accept=True)` (steps 2-4, 6, 7; the amount, months, component, month, party and account come only from the stored request and Company, **no argument from the caller**); on any failure: roll back to the savepoint, `frappe.log_error` (title "Advance deduction not made at accept", request name and reason, no amount or person), a Comment on the request with the reason, accept stays. A submitted first-month slip is a failure here (the employee cannot answer a warning). On success: Comment "Deduction made when {employee name} accepted." The nested insert uses `ignore_permissions` for these two documents only (one entry in the slice's `ignore_permissions` register). `[ASSUMPTION]` the savepoint API is `frappe.db.savepoint` / `rollback(save_point=)`; a precedent is in `attendance_proof.py` L16, L257.

**R-3 Record payment / Change payment record** (`record_payment`): `_hr_checked` (so HR of the company, not the borrower, not an opening row, row lock); in scope with a Kind; approved, accepted, not declined, not not-accepted; loan with documents named has them received; **a deduction exists**; no non-cancelled Payment Entry refers to the request; date given, not in the future (site date), not before Received on (loan with documents) or the accept date (otherwise); Paid by is Cash or Bank transfer. Saves through `_write` (Version row). The same call changes an existing record.

**R-4 Which payment wins (read when the card or the form is built):** a submitted Payment Entry referencing the request (latest `posting_date`; `mode_of_payment` as the "by" text) beats the request's own Paid on / Paid by. A cancelled or deleted one is ignored.

**R-5 Setting (release 2):** read at the moment of the tick or accept. A request that already has a deduction never gets a draft later. Changing the setting touches no existing request.

**Messages** (dates `15 Jan 2027`, money `₹5,300`; `{first}` = `_first_name`):
| Where | Words |
|---|---|
| Date missing | "Choose the date you paid {first}." |
| Date future | "The date cannot be in the future. Today is {today}. Choose today or an earlier day." |
| Date too early | "The date cannot be before {d}, when the documents were received. Choose {d} or a later day." (accept version: "..., when {first} accepted...") |
| Paid by missing | "Choose Cash or Bank transfer." |
| No deduction yet | "Make the deduction first. Use Create deduction, then record the payment. Nothing was saved." *(my words; Q-3)* |
| Live payment exists | "A payment already exists for this request: {PE}. Nothing was changed. Open it, or delete it if it is wrong, then try again." *(my words; Q-3)* |
| Slip, tick | Dialog title "A salary slip for that month is already submitted". Body: ALV-625 loan sentence with "then create the deduction" → "then tick Documents received" and "Or go back and choose next month." → "Or go back." (as drawn in prototype-v2). Then "**Nothing has been saved yet.** Documents received is not ticked." Buttons: **Go back** (main), **Go on anyway** |
| Component missing | Dialog "Could not start the deduction": "The salary component {Loan EMI or Advance Recovery} is missing, so no deduction can be made. Ask your system administrator to add it, then try again. **Nothing was saved.** Documents received is still not ticked, so you will not be left half done." (prototype says "Loan Recovery": Q-1) |
| Second click | existing "The documents are already marked as received." |
| Unknown error | "Something went wrong. Nothing was saved. Reload the form and try again. If it happens again, tell your administrator." |
| Timeout (page JS) | "It may have gone through. Reload the form to check before you try again." |
| Setting errors (release 2) | "Choose the paying account. A draft payment cannot be made without one." / "Choose the mode of payment. A draft payment cannot be made without one." / "The account {a} belongs to another company. Choose an account of {company}." / *(mine)* "The account {a} cannot be used. Choose an account that is not a group, not switched off, and of type Cash or Bank." / *(mine)* "The mode of payment {m} is switched off. Choose another, or switch it on." |
| Non-System-Manager changes the setting | "Only a System Manager can change how a loan payout is recorded." (rule SEC-11, same pattern as L1017-1036) |

**Screen words (from 01b §6, §15; kept):** bars, buttons, toasts, chips and card text are exactly those of 01b §6.1, §6.2, §6.4, §6.5, §15. Bottom note on the card: **"Note: each month's EMI above is deducted from that month's salary."** Table status words: Done, Due this month, Coming up. The positive promise "Will be taken from your salary" (`portal.js` L15465) is replaced; the negative lines "Nothing will be paid or taken from your salary" (L15371, L15384, notices N_NA_SELF, N_LAPSED_SELF) are not a promise of deduction and stay (Q-4).

## 8 · Permission and visibility matrix

Doc-level rights are unchanged (`advance_has_permission`, hooks L786; list filter `advance_query_conditions`). New actions:

| Action | HR Manager of the company (not borrower) | HR Manager of another company | Borrower (also HR) | Borrower | Loan Approver (no HR) | System Manager (no HR Manager) | Accounts User | CXO / line manager / colleague |
|---|---|---|---|---|---|---|---|---|
| Tick Documents received + deduction | **Yes** | No | No ("You cannot do this on your own request. Another HR Manager has to do it.") | No | No | No | No | No |
| Create deduction (existing) | Yes | No | No | No | No | No | No | No |
| Record / Change payment | **Yes** | No | No | No | No | No | No | No |
| Accept (starts deduction) | n/a | n/a | own request only | **own request only** | n/a | n/a | n/a | No |
| Change the payout setting | No (reads) | No | No | No | No | **Yes**, and Administrator | No | No |
| Submit the draft payment (R2) | No | No | No | No | No | No | **Yes (stock Accounts User / Manager rights)** | No |
| Read Paid on / Paid by | Yes | No | own record | own record | **Yes, company's requests** (decided 11 Dec) | via the doc rule | via Payment Entry only | **No** |
| See the two Home rows | Yes, own companies only, never own request | other company's rows: No | No row for own request | No | No | No | No | No |
| Write Paid on/by by REST, `set_value`, Data Import, new insert | **No, on every door** (`SERVER_FIELDS`) | No | No | No | No | **No** | No | No |
| Payment Entry rights | no change: HR Manager and Employee get none (SEC-5) | | | | | | | |

**Negative cases, stated plainly:** the employee page and the card never carry the Payment Entry name, the paying account or the mode-of-payment account (PRIV-1); the loan purpose is on no Payment Entry, Additional Salary, Comment, Home payload or notice (PRIV-2); no bell or email carries a name, amount or reason (PRIV-3); Paid on / Paid by are in no list column, report, export or filter (PRIV-4); an opening-balance row has none of the new fields, no button, no row.

## 9 · Epic and stories

**Epic: HR ticks once, the deduction starts, the payout is recorded, and HR is reminded to return documents.**
Points: Fibonacci. R1 = release 1, R2 = release 2 (option 2).

| ID | Story | Pts | Rel | Prototype (v2) | Carries |
|---|---|---|---|---|---|
| US-1 | As **Meena (HR Manager)** I want one tick on Documents received to also start Ravi's deduction, after a one-line preview, so that I do not run two steps in the right order | 5 | R1 | HR on Desk | SEC-1, 7; OPS-1, 7, 8 |
| US-2 | As **Ravi (employee)** I want my accept to start the deduction for an advance (or a loan with no documents) and never fail because of payroll, so that nobody has to chase HR | 5 | R1 | HR on Desk (advance), Employee | SEC-4; D1; A2 |
| US-3 | As **Meena** I want to write down when and how I paid Ravi, and correct it, so that his card says Paid on a date | 3 | R1 | Record payment dialog | SEC-3, 10, 11, 12 |
| US-4 | As a **System Manager** I want to choose per company how a loan payout is recorded, so that a company with books in Alvora can use a draft payment | 3 | R2 | HR on Company settings | SEC-6, 8, 9; OPS-10, 13 |
| US-5 | As **Meena** I want the tick to also make a draft payment for accounts when my company chose that, so that accounts only check and submit | 5 | R2 | HR on Desk (draft) | SEC-5, 6, 7; OPS-7, 8, 9, 16 |
| US-6 | As **Ravi** I want my card to say Waiting, Waiting for payment, then Paid on a date, and never "Repaying" before then, so that I know where my money is | 3 | R1 | Employee | PRIV-1; OPS-5, 6 |
| US-7 | As **Meena** I want Home to tell me when a loan is fully repaid (give the papers back) and when an accept left no deduction, so that I do not forget | 3 | R1 | HR on Home | PRIV-3 |
| US-8 | As **the company** I must not let anyone but HR of the company change the payout facts, or do anything on an opening-balance row | 2 | R1 | none | SEC-1, 2, 3, 8; OPS-16 |
| US-9 | As **Ravi** I must not see the payment account, the Payment Entry or anyone else's loan, and a colleague must not see Ravi's rows | 2 | R1 | Employee | PRIV-1..4 |
| US-10 | As **HR** I want Full and Final checked on a loan made this way before release, so that a leaver is not charged wrongly | 1 | R1 | none | A3 |
| | **Total** | **32** (R1 = 24, R2 = 8) | | | |

INVEST: all independent enough to build in order US-3 → 1 → 2 → 6 → 7; none above 5. US-8, US-9 are "must not" stories.

### YouTrack-ready table (not created; your call)
| Summary | Persona | Pts | ACs | Requirements |
|---|---|---|---|---|
| One tick starts the loan deduction | HR Manager | 5 | AC-1 to AC-9 | SEC-1, 7, OPS-1, 7, 8 |
| Accept starts the deduction, kept if it fails | Employee | 5 | AC-10 to AC-17 | SEC-4, D1 |
| Record payment (paid on, how) | HR Manager | 3 | AC-18 to AC-27 | SEC-3, 10, 11, 12 |
| Setting: how a loan payout is recorded | System Manager | 3 | AC-28 to AC-33 | SEC-6, 8, 9, OPS-10, 13 |
| Draft payment for accounts | HR Manager | 5 | AC-34 to AC-41 | SEC-5, 6, 7, OPS-9, 16 |
| Employee card states | Employee | 3 | AC-42 to AC-48 | PRIV-1, OPS-5, 6 |
| HR Home rows | HR Manager | 3 | AC-49 to AC-54 | PRIV-3 |
| Must-nots on opening rows and doors | Security | 2 | AC-55 to AC-57 | SEC-1, 2, 3 |
| Employee privacy | Employee | 2 | AC-62, AC-63 | PRIV-1 to 4 |
| Full and Final check | HR | 1 | AC-58 | A3 |

## 10 · Acceptance criteria

**Navigation keys** (every AC says which one it starts from):
- **N-HR**: sign in as Meena Rao (HR Manager, Sample Retail Ltd, not Ravi). Desk → search "Employee Advance" → list → open **HR-ADV-00042** (Ravi Kumar, Loan, ₹30,000, 6 months, EMI ₹5,300, accepted 8 Jan 2027). Buttons are top right. Today = 14 Jan 2027.
- **N-CO**: sign in as a System Manager. Desk → search "Company" → **Sample Retail Ltd** → scroll to the section **Advances and loans** → group **How a loan payout is recorded**.
- **N-EMP**: sign in as Ravi on his phone. ESS portal → **Request Advance** → his loan card.
- **N-HOME**: sign in as Meena. ESS portal → **Home** → the **Needs you** strip.
- **N-ACC**: sign in as Ravi → ESS → Request Advance → the approved advance card → **Accept** (button on the sheet).
- Tests: DB-level checks use Frappe test users; any "Version row" check passes `ignore_version=False`. A test that cannot fail does not count: each SEC AC below was written to fail first with the guard removed.

### US-1 Tick
- **AC-1** Given company names "2 cancelled cheques", Ravi accepted, no slip for Feb. When Meena, from N-HR, clicks **Documents received, start deduction**. Then the toast reads "Done. Documents received and deduction made: ₹5,300 a month, Feb to Jul 2027."; the form shows Documents received ticked, Received on 14 Jan 2027, Deduction filled; exactly one Additional Salary exists for the request with component **Loan EMI**, amount 5,300, recurring, from 1 Feb 2027, to 31 Jul 2027, submitted.
- **AC-2** Given the same state, before the click. Then the bar reads "Ticking Documents received also starts the deduction: **₹5,300 a month, Feb to Jul 2027 (6 months).**", the primary button reads exactly "Documents received, start deduction", and no month field exists. Oracle: screen text.
- **AC-3** Given a submitted salary slip covers Feb 2027. When Meena clicks the button. Then the dialog "A salary slip for that month is already submitted" shows the sentence in §7 and "**Nothing has been saved yet.** Documents received is not ticked."; **Go back** leaves Documents received unticked and zero Additional Salary rows.
- **AC-4** Same state; Meena clicks **Go on anyway**. Then tick and deduction are both saved, and a Comment on the request reads "Deduction made for February 2027 after HR confirmed that salary slip SAL-SLP-xxxx was already submitted."
- **AC-5** Given Salary Component "Loan EMI" does not exist. When Meena clicks. Then the dialog "Could not start the deduction" with the words in §7 (naming **Loan EMI**) appears, and after reload Documents received is still unticked and no Additional Salary exists.
- **AC-6** (one transaction, SEC-7a, OPS-7) Given the Additional Salary insert is forced to fail after the tick is set in memory. Then no row has `alvoraa_docs_received = 1` and no Additional Salary exists. The test fails first if the code commits or catches.
- **AC-7** (double click, OPS-8) When the tick is called twice in a row. Then the second returns "The documents are already marked as received." and the count of Additional Salary rows stays 1.
- **AC-8** (two connections, W-3) Two real DB connections tick the same loan at once. Then exactly one Additional Salary exists.
- **AC-9** Given Ravi has left the company (status not Active). When Meena clicks. Then the refusal is the existing "Documents cannot be marked as received because the employee is no longer active. Nothing was changed. Any amount still owed goes in their Full and Final settlement." and nothing is saved.

### US-2 Accept
- **AC-10** Given Ravi's advance of ₹10,000 approved, no slip for Jan 2027, today 8 Jan 2027. When Ravi from N-ACC taps Accept. Then the request is accepted, one Additional Salary exists (component **Advance Recovery**, amount 10,000, payroll date 1 Jan 2027, referring to the request), a Comment reads "Deduction made when Ravi Kumar accepted.", and HR still gets the existing notice N_ACCEPTED.
- **AC-11** Given a loan in a company that names no documents, accepted 8 Jan. Then the deduction is ₹5,300 from 1 Feb to 31 Jul 2027.
- **AC-12** (D1) Given a submitted slip covers Jan 2027 and Ravi accepts an advance. Then Accept succeeds, **no** Additional Salary exists, a Comment holds the reason, and an Error Log entry titled "Advance deduction not made at accept" exists with no amount or person in it.
- **AC-13** (D1) Same state; from N-HOME Meena sees the row of AC-49 and from N-HR the bar "**Ravi accepted on 8 Jan 2027, but the deduction was not made.** A salary slip for Jan 2027 is already submitted (SAL-SLP-0123), and only HR can decide what to do. Use Create deduction. Nothing is deducted until you do." with button **Create deduction**.
- **AC-14** (SEC-4) Ravi calls `accept_my_advance` with extra arguments `amount`, `salary_month`, `paid_from`. Then they are ignored; the Additional Salary matches the stored request.
- **AC-15** (SEC-4) Ravi, as the borrower, calls the Additional Salary and Payment Entry create endpoints directly. Then both are refused. The test first shows his user has no create right on either.
- **AC-16** Given Ravi accepts twice, or accepts after the time ran out. Then the existing refusals ("You have already accepted this. Nothing was changed.") hold and no second deduction exists.
- **AC-17** Ravi's own accept never fails with an error for a payroll reason: the response is `{"name", "status": "Accepted"}` in AC-10 and AC-12.

### US-3 Record payment
- **AC-18** Given AC-1 done. When Meena clicks **Record payment**, chooses Paid on 15 Jan 2027 and Cash, and clicks **Record payment** in the dialog. Then the toast reads "Payment recorded: paid on 15 Jan 2027, by cash. Ravi's card now says Paid on 15 Jan 2027." and the bar reads "**Paid on 15 Jan 2027, by Cash.** …". The dialog help reads "Write down what you have already paid to Ravi. Alvora does not move money. Ravi will see this date on his card."
- **AC-19** Date empty → "Choose the date you paid Ravi."; 20 Jan 2027 (future) → "The date cannot be in the future. Today is 14 Jan 2027. Choose today or an earlier day."; 10 Jan 2027 → "The date cannot be before 14 Jan 2027, when the documents were received. Choose 14 Jan 2027 or a later day."; Paid by empty → "Choose Cash or Bank transfer." Nothing saved in each case.
- **AC-20** Given a non-cancelled Payment Entry refers to the request. Then Record payment is refused with the "A payment already exists…" words and the fields stay empty.
- **AC-21** Given no deduction exists. Then the call is refused with "Make the deduction first. …".
- **AC-22** (SEC-10) Meena records, then changes to Bank transfer. Then two Version rows exist with her user and the old and new values (`ignore_version=False`).
- **AC-23** (SEC-3) As HR Manager and as System Manager, `frappe.client.set_value`, REST PUT, Data Import "update" and a REST insert carrying Paid on or Paid by are each refused and the stored value is unchanged. The test fails first with the fields removed from `SERVER_FIELDS`.
- **AC-24** (SEC-12) A GET on the endpoint is refused; a refusal line really reaches the `security` logger (not a patched `log_refusal`).
- **AC-25** (SEC-1) Called by an HR Manager of another company, by the borrower who is also HR Manager, by a Loan Approver without HR, and by a System Manager without HR Manager: each is refused and the request is unchanged.
- **AC-26** Given the request has Paid on recorded and a submitted Payment Entry is later made by accounts. Then the card shows the Payment Entry's date and mode (R-4) and Record payment is refused.
- **AC-27** Given the draft was deleted, or its Payment Entry was cancelled. Then the card is back to "Waiting for payment" and Record payment works.

### US-4 Setting (R2)
- **AC-28** From N-CO the group shows the heading "How a loan payout is recorded", help "Choose one. It applies to every loan and advance of this company.", the two options with the descriptions in 01b §15, default **HR records the paid date**; an existing company with the field empty behaves as that option.
- **AC-29** Choosing the second option shows the warning "Choose this only if your accounts are kept in Alvora. If they are kept elsewhere, accounts will have nothing to check." and the two required fields; saving with them empty gives the two "Choose the paying account…" / "Choose the mode of payment…" messages.
- **AC-30** (SEC-6) Saving with an account of another company gives "The account Cash - Other Company belongs to another company. Choose an account of Sample Retail Ltd."; a group, switched-off, or non-Cash/Bank account is refused with the §7 words. Data Import and REST are refused the same way.
- **AC-31** Saved toast: "Saved. From now on, ticking Documents received also makes a draft payment from Cash - Sample (Cash) for accounts." (or "Saved. From now on, HR writes down the paid date and how it was paid.").
- **AC-32** (SEC-8) An HR Manager changing any of the three fields by Desk, REST or Data Import is refused and logged with rule SEC-11; a System Manager is accepted. A new Company created with defaults by a non-System-Manager is not refused.
- **AC-33** (SEC-9) A company with no loan policy and the setting at its default: a plain Employee Advance with no Kind is still out of scope (`in_scope` False, `validate_advance` returns early, a stock Payment Entry against it is not refused).
- **AC-33a** (OPS-10) After migrate, DTC's and Grace's stored value is empty or the first option and no Payment Entry exists for any of their requests.

### US-5 Draft payment (R2)
- **AC-34** Given company on option 2 with account "Cash - Sample", mode "Cash". The bar before the tick adds "It also makes a draft payment of **₹30,000 from Cash - Sample** for accounts." After the click exactly one Payment Entry exists: docstatus 0, Pay, party Ravi, `paid_from` Cash - Sample, one reference to HR-ADV-00042 for 30,000, remark naming the request, name and amount. The form shows "Payment: Draft PE-00017, waiting for accounts", one outline button **Open draft payment**, and **no** Record payment.
- **AC-35** (SEC-7a) Force the Payment Entry insert to throw. Then no Additional Salary, `alvoraa_docs_received = 0`, no Payment Entry.
- **AC-36** (SEC-5) After migrate an HR Manager without Accounts roles and an Employee have no create right on Payment Entry; the draft exists only because of the one elevated insert (the test fails without it).
- **AC-37** (SEC-6) Account changed after saving (switched off or moved to another company by `db_set`): the tick is refused, Documents received unticked, no Additional Salary or Payment Entry.
- **AC-38** Accounts submit the draft on 15 Jan 2027 by Cash. Then the bar reads "**Paid on 15 Jan 2027, by Cash.** Payment PE-00017 submitted by accounts. …" and the card reads Paid on 15 Jan 2027. Cancelling it puts the card back to Waiting for payment (SEC-10).
- **AC-39** (OPS-8) A second tick or accept never makes a second live Payment Entry.
- **AC-40** (PRIV-2) With purpose "SAMPLE-PURPOSE-XYZ" the string appears on no Payment Entry, Additional Salary, Comment, Home payload or notification.
- **AC-41** (OPS-16, SEC-2) No draft is made for an opening row (see AC-55).

### US-6 Card
- **AC-42** From N-EMP, loan accepted, no deduction (documents not received): chip **Waiting**; text "Approved by Sakshi Verma on 5 Jan 2027. You accepted on 8 Jan 2027."; "**Next:** give HR your 2 cancelled cheques. HR pays you after that."; "Your EMI is ₹5,300 a month for 6 months, from Feb 2027 to Jul 2027. It is set up when HR has your documents."
- **AC-43** After AC-1, payment not recorded: chip **Waiting for payment**, line "HR has your documents (14 Jan 2027). Your EMI is set up: **₹5,300 a month, Feb to Jul 2027.**", amber bar "HR has not recorded your payment of ₹30,000 yet. If you have already been paid, tell HR.", month table all "Coming up".
- **AC-44** After AC-18: chip "Paid on 15 Jan 2027 · Repaying", "₹30,000 was paid to you on 15 Jan 2027, by cash." (or "by bank transfer."), "**1 of 6 paid.** Still to pay back: ₹26,500. As on 18 Mar 2027." (when 1 EMI month is over), note "The date and way of payment are written down by HR. If they are wrong, tell HR."
- **AC-45** Advance: "Waiting for payment" with "You accepted on 8 Jan 2027. The deduction is set up for Jan 2027, in one go. No interest."; paid: "Paid on 9 Jan 2027 · Deducted", "₹10,000 was paid to you on 9 Jan 2027, by cash."
- **AC-46** The bottom note is exactly "Note: each month's EMI above is deducted from that month's salary." and the phrase "Will be taken from your salary" appears nowhere on the card (grep of `portal.js` loan card region). Table words: Done, Due this month, Coming up.
- **AC-47** The Accept sheet's existing sentence names the first month: "Your EMI starts with the Feb 2027 salary." `[UNVERIFIED: engineer finds the sheet; the card sentence at L15425 is a different place]`.
- **AC-48** (never Repaying early) For any request whose `payout_state` is `waiting_payment`, no chip, line or sentence on the card contains "Repaying" as a chip. A closed (fully paid) loan with no payment record shows no "Waiting for payment" and no payment line. The card read sends `Cache-Control: no-store` (OPS-5) and the JSON holds `payout_state`, `paid_on`, `paid_by` and none of the Payment Entry name, account or mode account (OPS-6, PRIV-1).

### US-7 Home rows
- **AC-49** (accept left no deduction) N-HOME shows "**Ravi Kumar accepted an advance of ₹10,000, but no deduction was made.** A salary slip for Jan 2027 is already submitted. Open the request to decide." with **Open request**; it goes once a deduction exists. Shown only for: Advance, or Loan where the company names no documents or the documents are received; accepted; not declined or not accepted; no deduction; borrower Active; not an opening row.
- **AC-50** (fully repaid) Loan with documents, received, not returned, last EMI month over: "**Ravi Kumar's loan of ₹30,000 is fully repaid** (last EMI Jul 2027). Give back the documents, then tick Documents returned." It goes when Documents returned is ticked. It does not show while the last EMI month is not over (Jul 2027 not over on 15 Jul 2027; shown on 1 Aug 2027).
- **AC-51** Neither row has a dismiss. Empty strip text: "All clear. Loans fully repaid with documents still to give back, and accepted advances with no deduction, show here."
- **AC-52** (PRIV-3) HR of company A and HR of company B each see only their company's row; the borrower who is HR does not see their own row; a Loan Approver and the employee get none; an HR Manager of two companies sees both.
- **AC-53** No Notification Log subject, email or bell carries a rupee figure or a name; no new bell or email exists for these rows.
- **AC-54** More than 5 rows: Home's existing footer "Showing 5 of N" with N the true count (no cap in the query). The rows are built only when the tenant has the feature that gates the Request Advance tab `[UNVERIFIED: likely "expenses", subscription.py L90]`, and one row's failure does not break Home (`_card` already isolates it, home_api L95-107).

### US-8 Must nots
- **AC-55** (SEC-2, after 174 lands) For an opening-balance row, the tick, Record payment, accept and a hand-made Payment Entry referencing it are each refused (rule SEC-7 or SEC-4 in the log), and no Additional Salary or Payment Entry references it, and it has no Paid on/Paid by, no button, no Home row, no "Waiting". **Blocked, not passed, until 174 is merged into this branch.**
- **AC-56** (SEC-1) For each endpoint here, HR of another company, the borrower-HR, a Loan Approver and a System Manager without HR Manager are refused and counts of Additional Salary and Payment Entry are unchanged.
- **AC-57** After migrate the Custom Fields exist: `alvoraa_paid_on`, `alvoraa_paid_by` (Employee Advance), and R2's three on Company; both new Employee Advance fields have `in_list_view = 0`, `in_standard_filter = 0`, `read_only = 1`, `allow_on_submit = 1`.

### US-10 and measures
- **AC-58** (A3) On a test loan made by the tick, with one paid EMI month, create a Full and Final Statement for Ravi (Desk → Full and Final Statement → New → Ravi) in option 1 and, if R2 is built, in option 2. The test report records the receivable shown. Pass = the figure is recorded and Surbhi sees it; if it overstates or omits, that is a finding for her, not a code change here.
- **AC-59** (D4) Before release, on DTC and Grace, count Employee Advances with a deduction and no Paid on and no Payment Entry. The count is in the release note and HR records each one.
- **AC-60** (Q1, D3) A read-only count, run weekly by hand from day one: requests with a deduction, no payment, and the deduction's first month more than 3 days old.

### Persona scenarios and remaining
- **AC-61** (payroll already run) Advance accepted after the Jan slip is submitted: AC-12/13. Loan ticked with a Feb slip submitted: AC-3/4.
- **AC-62** (employee privacy) AC-48 plus: Ravi calling `get_advance_page` sees only his own requests; a colleague opening `/app/employee-advance/HR-ADV-00042` or calling REST is refused.
- **AC-63** (PRIV-4) A grep of the diff finds Paid on/by in no report, list column, export or notification.
- **AC-64** (hand-made Payment Entry before accept/docs) The existing `refuse_payment_before_accept` still refuses a Payment Entry before accept or before documents (existing test stays green).
- **AC-65** (bulk, 10 ticks) Ten loans ticked in a row give ten separate deductions; in R2, ten drafts each with its own remark naming request and employee (the Payment Entry list is accounts' queue).

## 11 · Edge cases (each has an AC above)

| Case | Rule | AC |
|---|---|---|
| Slip for the first month already made | warn before saving; Go back saves nothing | 3, 4 |
| Advance accepted after payroll ran | accept kept, Home row, Create deduction | 12, 13, 49 |
| Salary component missing | refuse; nothing saved | 5 |
| Setting changed mid-loan | read at the trigger; a request with a deduction never changes | 20, 27, 33a, R-5 |
| Accounts delete the draft | HR may Record payment by hand; "make another draft" **not built** (Q-5) | 27 |
| Draft cancelled after submit | card back to Waiting for payment | 38 |
| Borrower leaves before payment | existing refusal on the tick; accept needs an Active employee; Home row excludes leavers | 9, 49 |
| Opening-balance rows | nothing | 55 |
| Joiner mid-month | deduction starts on joining day (existing L1166-67) | covered by existing test |
| No documents named, loan | accept is the trigger | 11 |
| Closed loan never recorded as paid | no "Waiting" shown | 48 |
| Two HR users, two clicks | row lock + timestamp check; one deduction | 7, 8 |
| Re-hired employee, cancelled/amended request | cancelled (docstatus 2) is not a trigger; amend of a loan deduction is refused (L1192) | existing |
| Same person records and submits | allowed (A4) | n/a |
| Leaver with unpaid balance in Full and Final | §0.3 | 58 |

## 12 · Non-functional (from `nfr-budget`, 07 §3)

- Volume: a few loans a month per company. Tick = 3-5 extra writes (R2: +1 insert).
- Employee card: one extra read by primary key on Payment Entry references for the page's ≤25 requests, one query not per row; payload +tens of bytes; budget 2.5 s unchanged. Index on `reference_name` `[UNVERIFIED]`; Payment Entry rows are 0 today.
- Home rows: two queries per Home load, **only** for an HR Manager; rows ≤ tens. Not cached; `no-store`.
- Background jobs: **none new** (OPS-11 is met by not adding one; Q-2 note). No new queue.
- No `commit` in the chain (OPS-7). Logs hold counts only: no names, amounts, accounts (OPS-12).
- Rate limit on the new endpoint = `set_advance_documents` (`hr_api` L3119-3123).
- Retention: Paid on/by live as long as the request. No purge job exists for Employee Advance that I found (not searched wider). Not asked of counsel (Q-6).

## 13 · Migration and backfill

- `bench migrate` adds the Custom Fields (OPS-13). **No patch, nothing backfilled.** Existing requests keep empty Paid on/by.
- **Effect on release day (D4):** every loan with a deduction and no payment record shows "Waiting for payment" to its employee. Count them first on DTC (0 Employee Advances on 11 Dec, proven) and Grace (**not checked**). HR records each.
- **Effect on release day (new rows):** every accepted advance with no deduction already in the system shows on HR Home. Count first (AC-59 query, second form).
- Rollback: redeploy the previous tag, migrations off (OPS-14). Fields stay, harmless. Drafts already made stay and are deleted by hand. Time to roll back is measured, not quoted.

## 14 · Notifications and messages

No new bell, email or SMS. N_ACCEPTED ("An approved advance or loan was accepted. Please collect the documents and pay it.") is **unchanged** (the portal bell matches the exact words). Toasts, dialogs, bars and Home rows: §7 and 01b. Nothing carries a purpose, note, name or amount outside the screens listed.

## 15 · Localisation and accessibility

Every string in `_()` on the server and `__()` / `drT()` in JS. Dates "15 Jan 2027", money with ₹ and Indian grouping (existing `rupees`). English only today (Hindi later, ALV-462). Accessibility as designed and measured in prototype-v2 (01b §9): labelled inputs, radios in a fieldset with a legend, dialogs `role="dialog"` with Escape, errors `role="alert"`, chips carry words, 44 px buttons, no sideways scroll at 390 px. **Not measured:** tap targets by script, 200% zoom, keyboard order on the real Desk form. The employee does nothing new on the phone.

## 16 · Audit and traceability of data

- Who ticked, who recorded, old and new Paid on/by: Version rows through `_write` (L1053-1058).
- Accept-triggered deduction: Comment "Deduction made when {name} accepted." (the row's owner would look like the employee).
- Refusals: `access.refuse` to the security log (written lines: ALV-391, test AC-24).
- A wrong Paid on is only found if the employee says so (accepted residual risk, 01c §9).

## 17 · Compliance-impact sub-analysis (built on `01c`; I am not a lawyer)

**1 · Data touched**
| Item | Class | Purpose | Basis | New collection? |
|---|---|---|---|---|
| Paid on, Paid by | sensitive (pay) | tell employee and HR when the money went out | as the loan request (recorded in 095) | **new facts on an existing record**, no new person data |
| Payout setting, account, mode (R2) | internal | choose how payout is recorded | company config | company data, not personal |
| Draft Payment Entry (R2) | sensitive (pay) | accounts check | stock accounting | amount + employee, no purpose |
| Home rows | sensitive (pay) | prompt HR | computed, not stored | no |

**2 · Obligations:** DPDP s.8(5) safeguards and Rule 6 access control/logs: met by SEC-1, 3, 12, AC-25, 24. Wage deduction before payment: **not mine to rule** (Q1). Retention: Q-6.
**3 · Visibility delta:** Loan Approvers of the company can read Paid on/by (they already read the request; decided 11 Dec). HR Home now names other people's loans (HR already reads them on Desk). **Must not:** line managers, CXO without HR Manager, colleagues, the borrower seeing the account or Payment Entry, accounts users reading the loan purpose (Q2 from 01c: owner engineer).
**4 · Decision automation:** the system starts a deduction on the employee's accept for an approved request. It decides no amount, month, or eligibility: those were approved by a Loan Approver and are stored. The accountable human is the Loan Approver (approval) and HR (Create deduction when the system cannot). The employee is told the EMI months on the Accept sheet and card; they contest by telling HR (the card says so). Not a decision about the person.
**5 · Retention:** nothing changes; same life as the request; erasure not changed.
**6 · ⚠ Open compliance questions:** Q1 (deduction before payment), Q-6 (does counsel's 5-year answer cover payout records). Owner Surbhi with counsel.
**7 · AI:** none. **Prohibitions:** none triggered.

## 18 · Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| **Q1** | May an advance come off this month's salary before the money is paid (counsel) | Surbhi + counsel | Release to DTC |
| Q-1 | Show the real component name ("Loan EMI" / "Advance Recovery") in the dialog, not "Loan Recovery" as drawn? I recommend yes | Surbhi | AC-5 words |
| Q-2 | OK to put rows about other people in Home "Needs you" (its docstring says own facts only)? Recommend yes, HR Manager only. Alternative: a list on Desk | Surbhi | US-7 |
| Q-3 | OK with my words for "No deduction yet" and "A payment already exists" (not drawn)? | Surbhi | AC-19, 20, 21 |
| Q-4 | Reword only the positive "Will be taken from your salary"; leave "Nothing will be paid or taken from your salary"? | Surbhi | AC-46 |
| Q-5 | "Make another draft" after accounts delete one: not agreed; spec says HR records by hand | Surbhi | AC-27 |
| Q-6 | Does counsel's retention answer cover loan payout records? | Surbhi + counsel | none (spec and build) |
| Q-7 | **Release 2 now or later?** (§3) | Surbhi | US-4, US-5 |
| W-1 | Does stock validation cap a Payment Entry reference at the advance's outstanding amount? | Engineer | AC-34 |
| W-3 | Does `_hr_checked`'s read-then-lock still stop a second write? (AC-8 settles it) | Engineer | AC-8 |
| W-4 | Does ERPNext Payment Entry `validate` demand a reference number/date for a Bank-type paying account (would stop the draft)? Not readable here | Engineer | AC-34 |

## 19 · Assumptions

- `[ASSUMPTION]` Setting is read at the trigger (tick or accept), so a loan accepted before the setting changed but ticked after follows the new setting. 01b §15 calls "applies from now on" an assumption; this is the fail-closed reading that matches 01c SEC-11.
- `[ASSUMPTION]` Record payment requires a deduction (matches the drawn button).
- `[ASSUMPTION]` Slice 174's `is_opening` and `OPENING` names are what the rebased code has (read at `6a87c65c2`).
- `[ASSUMPTION]` Rows on Home use the same feature gate as the Request Advance tab.
- `[ASSUMPTION]` Savepoint API as in R-2.

## 20 · Subtract pass

Removed from my own draft: a stored Payment Entry link, a stored "route" field, a daily reminder job and bell (the Home row is the reminder), a JS account filter on the Company form, a preview endpoint (the bar is built on the form from stored fields and Company), an extra "paid" status word, a changed `_status_word`, a dismiss, a count cap. Kept everything the user agreed. Removed from the brief: OPS-11's "drafts older than N days" list (later) and the daily job (a Home row does it).

## 21 · Traceability

### Brief
| Line | Story | AC | Status |
|---|---|---|---|
| One tick makes deduction (loan, docs) | US-1 | 1, 2 | covered |
| Employee's accept is the trigger (A2) | US-2 | 10, 11 | covered |
| Preview line (WOW) | US-1 | 2 | covered |
| Refuse in words, nothing half made | US-1 | 3, 5, 6 | covered |
| One live payment per request | US-1, 5 | 7, 20, 39 | covered |
| Opening rows never paid (174) | US-8 | 55 | **blocked until 174 lands** |
| Slip already made (ALV-625) | US-1 | 3, 4 | covered |
| Refusals to the security log | US-3 | 24, 25 | covered |
| Reminder after last EMI | US-7 | 50 | covered |
| A1 deduction does not wait | US-1 | 1 | covered |
| A3 Full and Final | US-10 | 58 | covered (test only) |
| A4 same person | n/a | n/a | decided, no AC |
| Setting per company, both options | US-4, 5 | 28 to 41 | covered (R2) |
| Employee words Waiting, Paid on | US-6 | 42 to 48 | covered |
| Never "will be taken from your salary" | US-6 | 46 | covered |
| Measure first (success measures) | US-10 | 59, 60 | partly: measures 1, 3 have no AC (they need data over time) **listed gap** |

### Prototype-v2 screens
| Screen | AC |
|---|---|
| HR on Desk (all states) | 1, 2, 3, 5, 13, 18, 34, 38 |
| Record payment dialog | 18, 19 |
| Slip dialog, component dialog | 3, 4, 5 |
| HR on Home | 49 to 54 |
| HR on Company settings | 28 to 32 |
| Employee card | 42 to 48 |

### SEC, PRIV (01c)
| ID | AC |
|---|---|
| SEC-1 | 25, 56 |
| SEC-2 | 55 (blocked) |
| SEC-3 | 23, 57 |
| SEC-4 | 14, 15 |
| SEC-5 | 36 |
| SEC-6 | 30, 37 |
| SEC-7 | 6, 7, 8, 12, 35 |
| SEC-8 | 32 |
| SEC-9 | 33 |
| SEC-10 | 22, 10, 38 |
| SEC-11 | 20, 27, R-5 (test in AC-33a and 27) |
| SEC-12 | 24 |
| PRIV-1 | 48, 62 |
| PRIV-2 | 40 |
| PRIV-3 | 52, 53 |
| PRIV-4 | 57, 63 |

### OPS (07 §2-3)
| ID | AC |
|---|---|
| OPS-1 | 1 (inside `set_documents`; code review) |
| OPS-5, 6 | 48 |
| OPS-7 | 6, 35 |
| OPS-8 | 7, 39 |
| OPS-9 | 37 |
| OPS-10 | 33a |
| OPS-11 | **not adopted as written**: Home row replaces the daily job (Q-2 note, decision needed) |
| OPS-12 | 12, 24 |
| OPS-13 | 57 |
| OPS-14 | §13, no AC (a release step) |
| OPS-15 | no AC: release check, **listed gap** |
| OPS-16 | 41, 55 |

### Persona scenarios (brief §11)
| Scenario | AC |
|---|---|
| 174 rows never paid | 55 |
| Payroll month already run | 3, 12, 61 |
| Company keeps no accounts: button absent, not an error | 28, 33a (option 1 has no account step; option 2 refused with words in 29) |
| Hand-made Payment Entry | 64 |
| Manager changes / leaver | 9, 49 |
| Full and Final | 58 |
| Bulk, 10 in a row | 65 |
| Double click | 7, 8 |
| Phone reader, plain words | 42 to 46; Hindi later (user's decision in brief) |
| Accounts = same person | decided (A4) |
| Money on its way with no date | 43, 44 |
| Deduction before payment feels unfair | 43 (amber bar), Q1 open |
| HR blamed for wrong draft | 2, 3 |
| Accounts fear of auto-paid | 34 (draft only, never submitted by our code) |

### Gaps listed
Success measures 1 and 3 (need data over time); OPS-14 and OPS-15 (release steps, no AC); OPS-11 as written (Home row instead of a job); AC-55 and AC-47 are blocked/unverified until 174 lands and the Accept sheet is found.

## 22 · Ready check (`definition-of-ready-done.md`)

| Box | Result |
|---|---|
| Brief: one user, one outcome, job in her words, flowchart, out of scope, approved | **Ticked** (decisions block in the brief) |
| Competitor claims labelled | Ticked (all `[recall - verify]`) |
| Prototype reviewed, feedback logged | Ticked (v2 agreed, "go with this design"); ux-learnings entry **not checked by me** |
| Every state designed | Ticked, except "not drawn" in 01b §15 (draft deleted, no-accounts refusal) which §7 and AC-27 now cover |
| 01c written | Ticked |
| 07 §1-3 written, OPS adopted | Ticked |
| Gap analysis from source | Ticked |
| Epic, stories, sized, must-nots | Ticked |
| ACs Given/When/Then, oracles | Ticked (65) |
| Traceability, no hidden gap | Ticked, gaps listed in §21 |
| Compliance sub-analysis | Ticked |
| Open compliance questions have owners | Ticked (Q1 blocks release to DTC, not the build) |
| Nothing untestable | **Not ticked**: AC-55 blocked until 174 lands; AC-47 needs the Accept sheet found |
| User's decisions on Q-1 to Q-7 | **Not ticked** (small calls; I proceed on my stated recommendations) |

**Result: ready to build release 1 once 174 is merged under it; Q1 stops the release to DTC; Q-7 decides if release 2 is built now.**

## Handoff note

To the engineer: put the deduction in a helper shared by `set_documents`, `create_deduction` and `accept_request`; keep it free of commits and swallowing `try/except`, except the one savepoint on the accept path. Do not change `_status_word` or the N_ACCEPTED words. Do not add the new Company fields to `POLICY_FIELDS`. Rebase onto 174 before testing AC-55. To the test engineer: write each SEC test to fail first with the guard removed; give every case its navigation key. To the reviewer: check §0.3, the savepoint, and that no new bell, job or Payment Entry right exists.

## Decisions taken (11 Dec 2026, the user: "yes to all, go with your recommendations")
- Q-7: the company setting "How a loan payout is recorded" is built in RELEASE 1 (not hard-coded, the user's rule); the option "Make a draft payment for accounts" (US-5) is release 2.
- Reminder: no daily job and no bell; the HR Home "Needs you" row is the reminder (replaces OPS-11's job).
- Q-1: show the real component names "Loan EMI" and "Advance Recovery" (prototype's "Loan Recovery" is corrected).
- Q-2: HR Home rows may name other employees (HR's scope); update the `_needs` doc note.
- Q-3: the analyst's wording for the two new messages is accepted.
- Q-4: reword only the positive "Will be taken from your salary".
- Q-5: no "make another draft" after accounts delete one; HR uses the existing payment step.
- Q-6 and Q1 stay with counsel; they block release to DTC, not the build.
- Full and Final gap logged as ALV-654 (affects 095, 174, 175); AC-58 records the result only.
- Build order: slice 174 lands first; 175 is rebased onto it before build.

**Accepted by the user, 12 Dec 2026, in writing:**
- Full and Final stays wrong for these loans and advances until ALV-654 is fixed (a loan with no Payment Entry shows ₹0; an advance would show −₹10,000, inferred from code). HR checks "Loans and advances owed today" before every Full and Final and types the balance by hand. ALV-654 is its own piece of work.
- The differences from prototype-v2 are kept: the green "Paid on <date>" label, "their card" instead of "his card", "the documents back", and the small colour changes to the bar, a chip and a table header.
