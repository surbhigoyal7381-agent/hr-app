---
slice: alv-664-loans-counsel-fixes
artifact: 00-impact-analysis
author: hrms-fullstack-engineer
status: Analysis only. No code written. Waiting for the user.
risk tier: 1 (pay is deducted from wages)
---

# ALV-664: loans and advances, counsel's two fixes. Impact analysis and strategy

**What I read (proven, this session).** Worktree `/Users/mac/hr-app/.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`, HEAD `5f14a8d63`. That commit is **already inside `origin/dev`** (`git merge-base --is-ancestor HEAD origin/dev` says yes). `origin/dev` has since moved one commit (`bba61277f`, ALV-663, a test fix). `origin/main` is `c9c4c3c2d`. Code read: `advance_loans.py`, `advance_opening.py`, `hr_api.py`, `inbox_api.py`, `home_api.py`, `public/js/employee_advance_loans.js`, `public/js/ess/portal.js`, the old-loans page JS, `~/hrlocal-data/release-175/release_counts_175.py`, and the five test files named in the brief plus eight more.
**Not checked:** any live data on DTC or Grace (I have no access, and the "0 submitted advances on 13 Dec" figure is the ticket's, not mine). Production. Hindi PDF output. Whether a draft Salary Slip is taken by a deduction made later.

---

## 0. Read these first (three findings that change the plan)

**0.1 ALV-664 has already been analysed, approved and built. It is slice 176.** (proven)
There is a worktree `/Users/mac/hr-app/.claude/worktrees/176-loan-counsel-gates` on branch `slice/176-loan-counsel-gates`, HEAD `1513421ce`, dated 13 Dec 2026 18:05. Its notes are headed "Slice 176 (ALV-664): loan counsel gates". It has 25 commits ahead of `5f14a8d63`, a full set of slice documents (impact analysis, brief, UX design, spec, security requirements, implementation notes, test evidence, DevOps inputs), and the user's written approval of its strategy (its section 17: "yes, go with your recommendations"). It is **not in `origin/dev`** (`git merge-base --is-ancestor` says no) and, by its own notes, nothing was pushed.
So this document is not a fresh plan. It is an **independent cross-check** of that slice against the ticket's words and against the code I read. Building a second fix in parallel would clash with it in the same five files (see section 11, parallel-work check).

**0.2 The ticket's guess about the smallest fix is wrong.** (proven)
The ticket guesses "move the deduction". It is not a move. It is an inversion of the order (accept, deduction, payment becomes accept, payment, deduction), and it drags eight other things with it (section 1.1). Slice 176 saw the same thing.

**0.3 "The loans code here is identical to main's" is false.** (proven)
`git diff origin/main -- alvoraa_portal/alvoraa_portal/advance_loans.py` shows 59 lines added and 25 removed. The difference is ALV-659 (change the monthly amount), which is on `dev` and **not on `main`**. Production runs the `main` file (1763 lines). Dev is 1797 lines. Every line number below is given as **dev / main**. `advance_opening.py` is 1407 lines on both. `hr_api.py` wrapper lines are the same on both.

---

## 1. What is actually broken

### 1.1 Break 1: the deduction starts before the money is paid

**Where it happens (dev / main):**
- `accept_request` `advance_loans.py:903 / 881` saves the employee's accept, then calls `_deduct_at_accept(doc)` at `:913 / 891`.
- `_deduct_at_accept` `:917 / 895` calls `_start_deduction(doc, _first_month(doc), how="accept")` at `:928 / 906`.
- `_start_deduction` `:1377 / 1349` makes and submits the Additional Salary. It never looks at a payment.
- `_first_month` `:1290 / 1262`: an advance comes off **this** month's salary, a loan **next** month. Neither is tied to a payment.
- **Two more doors make the same early deduction** (the brief named only the first):
  - `set_documents` `:1307 / 1279`, the HR tick "Documents received", calls `_start_deduction(..., how="tick")` at `:1329 / 1301`. A loan in a company that names documents is deducted the moment HR ticks, before any payment.
  - `create_deduction` `:1486 / 1454`, HR's "Create deduction" button, calls `_start_deduction` at `:1499 / 1467`. It does not need a payment either.
- `record_payment` `:1505 / 1473` is the other half. It refuses until a deduction exists: "Make the deduction first..." at `:1523 / ~1491`. So today HR **cannot** record a payment before the deduction.

**Money example (one employee).** Ramesh accepts a Rs 5,000 advance on 3 December. The deduction is made at once for December salary. HR pays him on 20 December (or forgets until January). If December payroll closes on 15 December, Rs 5,000 is taken from his pay before he has received any advance. Counsel says that is unlawful under s.18.

**Scope word check.** The ticket says "advance". The code treats a Loan the same way (`kind in ("Advance", "Loan")` in `_start_deduction`). Counsel's rule is about any money "recovered" before it is "paid". I treat **both kinds** as in scope. (inferred from counsel's wording and the code; slice 176 does the same.)

**What the inversion drags with it (nine things):**
1. `record_payment` must stop requiring a deduction, and **start** the deduction itself.
2. `set_documents` (the tick) must stop deducting. It becomes a plain "documents received" write.
3. `create_deduction` must refuse unless a payment is on record. It becomes a repair door.
4. `_first_month` and the slip rule must pick the month from the payment, not from the accept.
5. The employee card state `_payout` `:1106 / 1082` returns "none" when there is no deduction. Under the new order an accepted, unpaid request is "waiting for payment" and has no deduction. `_status_word` (near `:1075`) says "Deducted" or "Repaying" when a deduction exists or `paid_amount` is set. Both must be read again.
6. `hr_home_rows` `:1559 / 1527` (section 1.3).
7. The words the employee reads: `public/js/ess/portal.js` lines about 15350 and 15503 say "It is taken from this month's salary". After the fix that promise is wrong. The chip logic at about 15421-15433 depends on `payout_state`.
8. The Desk form `public/js/employee_advance_loans.js:175-263` builds its whole HR bar on "no deduction means the deduction failed". That reading flips.
9. About 140 existing tests (section 9).

### 1.2 Break 2: an old loan is deducted with no fresh signed slip

**Where it happens:**
- The import is `advance_opening.py`. Entry points, all POST-only: `check_file` `:801`, `send_batch` `:1007`, `confirm_batch` `:1139`. The Desk page is `alvoraa_portal/page/old_loans_and_advances/old_loans_and_advances.js`.
- The **deduction is made by `_make_live` `advance_opening.py:1249`**, called by `confirm_batch`, in one transaction. It makes the recurring Additional Salary itself (`frappe.new_doc("Additional Salary")` at `:1295`, `row.submit()` at `:1303`) and links it to the request. **It does not use `_start_deduction`.** So the gate for break 1 and the gate for break 2 are two different places. (proven by grep: `_start_deduction(` has three call sites, all in `advance_loans.py`.)
- The file column "Signed sheet held (Yes / No)" is parsed at `:365-391`, stored by `_save_draft` at `:943` into `alvoraa_open_signed` (`O_SIGNED`, `advance_loans.py:95`). The field label at `:222 / 215` says it outright: "Signed balance sheet held (a record only, blocks nothing)". The Desk form says the same, `employee_advance_loans.js:15`. `_make_live` never reads it. The page only counts it (`old_loans_and_advances.js:171, 197`).
- The employee is told nothing at import (PRIV-3, `advance_opening.py` docstring). So no acknowledgment of any kind exists, written or on screen.

**Money example.** DTC imports a Rs 30,000 loan for Sunita, Rs 3,000 a month, 10 months left. The file says "Signed sheet held: No". The second person types the total. From the first deduction month Rs 3,000 a month comes off her pay, and nobody ever showed her the balance or asked her to agree.

### 1.3 `hr_home_rows` (the "Needs you" reminders)
`hr_home_rows` `:1559 / 1527` has two reminders. The first is "an accepted request with no deduction" (filter `DEDUCTION is not set`, `ACCEPTED 1`). Under the new order **every unpaid accepted request has no deduction**, so the reminder would fire for all of them, every day. It must become:

> **Paid, but no deduction was made.** Filter: payment on record (`alvoraa_paid_on` set, or `paid_amount > 0` from a Payment Entry) and `DEDUCTION is not set`.

That is the one real exception left (payment saved, deduction refused because a salary component is missing, or similar). The "slip already submitted for the month" sentence in the row (`why`) goes away, because the system now moves to the next open month by itself. I would **not** add a reminder for "accepted, not yet paid": that is HR's normal work queue. (inferred; slice 176 chose the same and also adds a "payment not recorded" row, which is its call.)

---

## 2. Every caller, grepped

All greps over the whole worktree, excluding `node_modules`, `docs/`, `tests/` (tests are in section 9).

| Function | Callers (count) | Where |
|---|---|---|
| `_start_deduction` | **3** | `advance_loans.py:928` (via `_deduct_at_accept`), `:1329` (`set_documents`), `:1499` (`create_deduction`) |
| `_deduct_at_accept` | **1** | `advance_loans.py:913` (inside `accept_request`). Tests patch it: `tests/test_advance_rules_095.py:65-75` helper `accept()`, `test_advance_payout_175_qa.py` (AC-59), `docs/slices/alv-659-change-emi/video/setup659.py:64` |
| `accept_request` | **1** | `hr_api.py:3109` (`accept_my_advance`, POST, rate limited 60 per hour) |
| `set_documents` | **1** | `hr_api.py:3125` (`set_advance_documents`) |
| `create_deduction` | **1** | `hr_api.py:3142` (`create_advance_deduction`) |
| `record_payment` | **1** | `hr_api.py:3133` (`record_advance_payment`); JS `employee_advance_loans.js:151-168` |
| `hr_home_rows` | **2** | `inbox_api.py:1142`, `home_api.py:658` |
| opening import deduction | **1 place** | `advance_opening._make_live` `:1295-1303`, called only from `confirm_batch` `:1139` |

`hr_api.py` does not call `_start_deduction`. It holds five thin POST wrappers (accept, set documents, record payment, create deduction) that pass straight to `advance_loans`. Their **signatures** change if a payment-reference field is added to `record_payment` and if `create_deduction` loses its month argument.

**Other doors that make a loan or advance deduction (checked, not in the list above):**
- ALV-659 `advance_change.py:342-359` makes new Additional Salary rows when HR changes a monthly amount (dev only). It needs an existing deduction, so under the new order it can only follow a payment. Not a break, but it must be re-tested.
- The stock hrms button "Deduction from Salary" is already refused for any request that has a Kind (`advance_loans.py:1774-1797`, hooked at `hooks.py:1158`). Kind-less Desk advances in a company with no policy keep the stock behaviour. They are not Alvora loans.
- A plain "Loan EMI" Additional Salary typed by hand is possible. The import removes those at Check (`_plain_deductions`). Out of scope.

---

## 3. Cross-module reach

| Module | Reads or writes these fields? | Evidence |
|---|---|---|
| `alvoraa_portal` | Yes: the whole feature, plus `portal.js`, `next-home.js`-type home code, inbox and home APIs | grep |
| `hrms` (the in-repo app) | **No.** `grep` for `alvoraa_deduction`, `alvoraa_paid_on`, `alvoraa_open_signed`, `alvoraa_open_state`, `alvoraa_opening`, `alvoraa_accepted` over `*.py *.js *.json *.html` in `hrms/` finds nothing | proven. Note slice 176 does add one clause to `hrms/hrms/alvoraa_employee_documents/employee_documents.py` (a File-permission rule), which is the first hrms touch. |
| `erpnext` | Standard `Employee Advance`, `Additional Salary`, `Payment Entry`. `Payment Entry.reference_no` is mandatory when a bank account is involved (read in container `alv659-bench`, `payment_entry.json` lines 417-433; version not read) | proven |
| `alvoraa_goals` | **No** (not in the grep hits) | proven for the six names above |
| `grace_compensation` | Not in this repo. Memory says the app was dropped. | not checked further |
| **Payroll (Salary Slip, Additional Salary)** | Payroll **reads the Additional Salary row** this code creates, and that is all. No payroll code reads the Employee Advance fields above. | proven for fields; payroll's pick-up of Additional Salary is standard hrms behaviour (inferred) |
| **Slice 104 (held days)** | **Does not touch any of this.** `git diff origin/dev...HEAD` is empty (slice 104 is already in dev). The held-day work is attendance and held-pay, not Additional Salary. | proven (names of files in slice 104 contain no `advance`, `loan`, `opening`, `salary`) |

Full and Final Statement reads the Employee Advance's unclaimed amount (hrms). Slice 176 checked `full_and_final_statement.py` for leavers; I did not. (not checked)

---

## 4. Persona impact

| Persona | What changes |
|---|---|
| **CXO** | Sees no new screen. Gains one fact: nothing is taken from anyone's pay before a payment is on record. Old loans imported with no signed slip show as on hold in the owed list (in slice 176). |
| **HR Manager** | **Gains a step and loses one.** For an advance today: employee accepts, deduction already exists, HR records the payment later. After: employee accepts, HR pays outside Alvora, HR records the payment (date, how, and a reference) and the same save starts the deduction. The separate "Create deduction" step disappears from the normal path. For an old loan: HR must print the slip, get a wet signature or witnessed thumbprint, and record it before that loan can be deducted. For a batch of 495 this is real paper work and a real delay. |
| **Employee** | After accept the card says "Waiting for payment" and **nothing is taken**. After HR records the payment the card shows the deduction. An old loan imported with no signed slip sits on hold and asks nothing of the employee (counsel's "tap Confirm" alternative needs app access most shop-floor staff lack). The sentences that promise "this month's salary" (`portal.js` about 15350, 15503) are wrong until reworded. |

---

## 5. HRMS domain impact

| Domain | Impact |
|---|---|
| **Payroll** | The Additional Salary now appears **later** (after payment). A deduction made after a month's slip is submitted starts in the next open month. **Draft slips:** the existing slip test counts only submitted slips (`docstatus 1`). A draft slip made before the deduction does not contain it, and submitting the draft does not add it. (inferred, not run; same gap exists today.) |
| **Attendance** | None. |
| **Leaves** | None. |
| **Appraisals** | None. |
| **Org structure** | HR scope per company is reused (`_hr_checked`, `aa._hr_companies`). No change. |
| **Final settlement** | A leaver must not get a payment recorded or a slip confirmed, or the settlement would carry a deduction the gate refuses. Slice 176 adds that rule (`check_borrower_active`). (read in its notes, not re-run) |

---

## 6. The seven non-functional dimensions

| Dimension | Verdict | Reason |
|---|---|---|
| **Performance** | **Neutral** | The deduction moves from one request to another. `hr_home_rows` loses its slip window query if the month rule moves into one helper. `page()` gains a few small keys. No new loop over employees. Not measured. |
| **Security** | **Improves** | One gate where deductions are made. Server side, not a hidden button. A deduction needs a payment on record. The accept insert with `ignore_permissions` goes (the employee no longer creates an Additional Salary). One new write surface (payment reference), POST only and role checked. A residual remains: the gate trusts what HR types (a UTR or a ticked receipt). |
| **Reliability** | **Improves, one thing to watch** | Today an accept can silently leave "accepted, no deduction" and rely on a reminder. After, a failed deduction after a saved payment is the only such case and is one reminder. Watch: the payment save and the deduction are two steps. The existing savepoint pattern (`_deduct_at_accept` `:917-940`) keeps the payment saved if the deduction is refused. Keep it. |
| **Scalability** | **Neutral** | Import confirm already runs in one transaction for up to 1,000 rows. A slip check per row is one extra read. |
| **Maintainability** | **Improves if** the deduction stays in **one** place. `_start_deduction` (3 callers) plus `_make_live` (1 place) is already two. The fix must not add a third. `_first_month` is also duplicated by name in `advance_opening.py` (a different function that parses HR's month). Do not touch that one. |
| **Data integrity** | **Improves** | The order is: payment saved, then deduction, same lock (`_hr_checked`, `_fresh`). A second click finds the first click's deduction (`_fresh` re-reads `DEDUCTION` under the row lock). `_fresh` must also re-read any new payment field. Recording a payment twice must not make a second deduction: only call it when `DEDUCTION` is empty. |
| **Compliance / privacy** | **Improves** | Break 1: no recovery before payment (s.18). Break 2: no deduction on an old loan without a fresh written acknowledgment (ss.18(2)(f), 21). **Nothing degrades legally.** One privacy cost: a UTR and a signed slip (and, in slice 176, a scan with a thumbprint) are new personal records. They need a need-to-know read path and must not appear in the employee payload, lists or logs. |

---

## 7. Architecture: advance lifecycle, before and after

Guards are marked **G**. All server side.

```mermaid
flowchart TD
  subgraph BEFORE["BEFORE (live on main, unlawful)"]
    A1[Employee accepts<br/>accept_request] --> A2["_deduct_at_accept<br/>(G: needs_acceptance, slip check)"]
    A2 --> A3["_start_deduction -> Additional Salary<br/>MONEY CAN COME OFF PAY"]
    A3 --> A4["HR: record_payment<br/>(G: refuses if no deduction yet)"]
    T1[HR ticks Documents received] --> A3
    C1[HR: Create deduction] --> A3
    I1[Import: confirm_batch -> _make_live] --> I2["Additional Salary made for every row<br/>(no read of Signed sheet held)"]
  end
  subgraph AFTER["AFTER (recommended)"]
    B1[Employee accepts<br/>accept_request saves accept only] --> B2[Card: Waiting for payment]
    B3[HR ticks Documents received<br/>saves tick only] --> B2
    B2 --> B4["HR: record_payment<br/>G1 HR of company, G2 accepted, G3 documents in, G4 payment proof (UTR or signed receipt), G5 leaver check"]
    B4 --> B5["_start_deduction<br/>G6 payment on record, G7 first OPEN month<br/>(a submitted slip moves it to next month)"]
    B5 --> B6[Additional Salary]
    B7[Create deduction<br/>repair only, G6 same gate] --> B5
    J1[Import: confirm_batch -> _make_live] --> J2{"Signed slip on record<br/>G8 server side"}
    J2 -- yes --> B6
    J2 -- no --> J3[Row live but ON HOLD<br/>no deduction]
    J4[HR records signed slip<br/>date, how, witness] --> J2
  end
```

---

## 8. Recommended approach, trade-off, alternatives, subtract pass

### 8.1 Rung of the ladder
- **Rung 1 (already there):** Frappe has no hook that gates an Additional Salary on a payment. Standard Payment Entry already carries a bank reference (`reference_no`), but this company's flow is "HR records the paid date" (`record_payment`, `PAYOUT_MODE` has one option). Rejected: cannot hold the cash case or the no-Payment-Entry case.
- **Rung 2 (configuration):** a **Print Format** for the slip. Frappe already ships the idea (hrms `hr/print_format/job_offer`, `payroll/print_format/salary_slip_standard`), and this app has no Employee Advance print format yet (`grep` found none in `alvoraa_portal`). Write English and Hindi as literal text in one Jinja template. **Answer to "does the slip need new code": no.** It is a Print Format file in the app, plus the right to print. The Hindi font is the real risk: I did not find one in `deploy/Dockerfile` (grep for font/noto/wkhtml returned nothing), so Hindi letters may print as boxes. (not checked by a render; slice 176 reports it rendered one and added `fonts-lohit-deva`)
- **Rung 3 (customisation):** Custom Fields for the proof (a reference, a slip date). Needed. Server-owned, in `SERVER_FIELDS`, so no door can write them.
- **Rung 4 (new code):** reorder inside the existing functions. No new DocType, no new app, no job, no setting.

### 8.2 The change, in the smallest order
1. `accept_request`: delete the `_deduct_at_accept` call and the function. Accept saves the accept only.
2. `set_documents` (tick): write `DOCS`, `DOCS_ON` with `_write`. No `_start_deduction`.
3. `record_payment`: drop the "Make the deduction first" refusal. After `_write(doc)` saves the payment, call `_start_deduction` inside a savepoint, only when `DEDUCTION` is empty, using the existing log-and-comment-on-refusal pattern.
4. `_start_deduction`: first refusal after the kind check is "no payment on record". Month = first salary month after today that no submitted slip covers. Delete the `how` parameter's special cases, `confirmed` and `needs_confirm`.
5. `create_deduction`: same gate, no month box. It serves only "HR cancelled a wrong deduction".
6. `hr_home_rows`: first reminder becomes "paid, no deduction".
7. Card and Desk words (`_payout`, `_status_word`, `portal.js`, `employee_advance_loans.js`).
8. Break 2: `_make_live` reads the slip fact per row. Row with no signed slip goes live **on hold** (no Additional Salary). One HR action records the slip and starts the deduction through the same gate.
9. A Print Format for the slip, and the right to print for HR Manager.

### 8.3 The payment-reference question (decision 1)
Counsel's words: "a bank UTR / disbursal entry, or a signed cash-receipt timestamp recorded by HR". The words name **evidence**, not just a date. Today `record_payment` stores `PAID_ON` and `PAID_BY` only. A date HR types is not a UTR. **Recommendation: in.** One required field for a bank payment (the UTR) and, for cash, a ticked "I hold the signed receipt" plus the date on it. Without it the gate checks nothing HR could not type in two seconds. If she judges counsel meant "recorded by HR" only, the field is the thing to cut. Slice 176 builds it (bank reference 6 to 30 letters and digits, plus a receipt tick and date).
A scan of the signed cash receipt needs **no new field**: the standard attachment on the form already exists (rung 1).

### 8.4 Main trade-off
The fix makes HR do **more paper and one more thing at a time**: every advance needs a payment record before money can be recovered, and every old loan without a signed slip is paid back by nobody until HR collects a signature. That is exactly what counsel asked for. It also means the **first deduction month can slip by a month** whenever HR is slow, and employee-visible promises ("this month's salary") must be reworded.

### 8.5 Alternatives I rejected
| Alternative | Why rejected |
|---|---|
| **A. Keep the deduction at accept but mark it "not payable" until payment, then enable it** (a flag on the Additional Salary, Frappe has `disabled`). | The row exists, so ALV-626's stock-row guard, home reminder, page figures and the ALV-659 change all see a deduction that is not real. It also leaves the s.18 recovery record created before payment. Two states to keep in step for no gain. |
| **B. Refuse the whole import batch at Confirm if any loan has no signed slip.** | Simple, and it is the form I first thought of. But the second person types one total for the whole batch, so one missing signature blocks 494 other people, and the first-deduction-month check (`_make_live`, "the first deduction month has passed") can expire while HR collects paper. "On hold per row" is kinder and keeps the batch atomic. |
| **C. Wait for a Payment Entry (standard ERPNext) as the only payment proof.** | Does not cover cash or HR's own bank step. The company's flow is "HR records". A submitted Payment Entry should still count as proof (the card already honours it: `_payout`). |
| **D. A company setting "Allow deduction before payment is recorded".** (Counsel suggested it.) | Counsel's answer 1 calls it unlawful. A switch that allows the unlawful act is the banned "feature flag". Not built. |
| **E. An HR override to deduct an old loan with no signature.** (Counsel suggested it.) | Contradicts counsel's answer 2. Not built. |

### 8.6 Subtract pass (what I removed, and what I would still question)
Removed from my own design: a stored "on hold" field (compute it), a second deduction function for old loans (branch once inside `_start_deduction`), a new setting, a job, a reminder for "unpaid", a cash-receipt file field.
**What I would still question in slice 176 as built:** eight new server fields, a private File scan with its own reader and Access Log row, one clause in an hrms file, one Dockerfile package, and fifteen stories. Counsel's words ask for a signed slip "recorded", not a scan. The user approved that shape on 13 Dec (its section 17, choices 1-6), so I do not change it, but it is the largest part of the diff and the part most likely to need a second look.

---

## 9. Tests that must change

I listed every test method in 15 test files that calls the functions above (a script over the AST, then read the key ones). About **140 tests** touch the deduction path. They fall into three kinds.

**(A) Assert the old unlawful behaviour. Changing them is correct.**
`tests/test_advance_payout_175.py`:
- `TestTick`: ac1, ac3, ac4, ac5, ac6, ac7, ac8 (the tick starts the deduction; the slip warning and "go on anyway"; a second tick; the second connection). The tick no longer deducts. ac5 (missing component) and ac6, ac8 (one transaction, no second deduction) move to **record payment**.
- `TestAccept`: ac10, ac11, ac12, ac12b, ac16 (accept starts the deduction; error-log entry when a slip blocks it). `_deduct_at_accept` is gone.
- `TestRecordPayment`: **ac21 "no deduction, no payment"** asserts the exact refusal the ticket reverses.
- `TestCard`: ac43/44 (card goes none, waiting, paid, repaying: ordering tied to the deduction), ac45.
- `TestHome`: ac49, ac49b (row names the slip), ac49c, the leaver and home-list tests (the reminder's meaning changes).
- `TestFixRound2`: m1, m4 (the policy-mid-loan payment case), f2.
`tests/test_advance_payout_175_qa.py`: ac59 (the release count names "waiting for payment" cards, defined as "deduction made, no payment"), ac60, ac65 (ten ticks, ten deductions), ac58 (full and final shows the receivable "after one paid month").
`tests/test_alv625_626_deduction.py`: the whole `TestAlv625TheWarning` class (needs_confirm and "go on anyway" are deleted).
`tests/test_loan_reminders_inbox_175.py`: the "no deduction" row tests.

**(B) Assert something separate; a careless fix would break them. Only their setup needs to change.**
- `tests/test_advance_rules_095.py:65-75`, helper `accept(name, deduct=False)`: it patches `_deduct_at_accept`, which will not exist. Patching a missing name fails every test that uses it (the helper is the shared accept step for the 095 and 175 test classes; I did not count its callers). 176's notes record that an edit here once cut 44 tests by mistake; check the diff stat.
- `tests/test_advance_hr_payroll_095.py` `TestCreateDeduction` (about 10 tests: month rules, joiner start day, amend refusal, two advances one month, re-make after cancel, stock-row guard): they prove Create deduction mechanics. They must first put a payment on record. That is a fixture change, not an assertion change.
- `tests/test_advance_na_095.py`: not-accepted and wait-for-the-employee rules, notices. Separate. The ones that call `create_deduction` or `set_documents` need the payment set-up.
- `tests/test_advance_change_659.py` (5) and the 659 modules: ALV-659 needs an existing deduction; its fixtures reach one through `create_deduction`.
- `tests/test_advance_opening_174.py:247, 658` and `test_advance_opening_174_qa.py:303`: **`ac_51 "a row with no signed sheet passes check and confirm and is counted"` asserts the unlawful Break 2 behaviour** (it must now say "passes, goes live on hold"). The other two assert parsing and card counts, which stay.
- `tests/test_advance_qa_095.py`, `test_portal_security_010.py`: history and limits. Separate.

**(C) Must not break.** `test_old_balances_657*`, the confirm-batch role tests (`test_advance_opening_174_qa.py:128, 335`), and the post-only checks.

For scale: slice 176 changed 19 test files (1,380 lines added, 705 removed) and added three new modules.
Note (known, not mine): `test_advance_opening_174_qa.test_ac_29_49_...` dies with `DuplicateEntryError: ('Holiday List', 'T174 no holidays')` on a second run in one database. Slice 176 also reports Fiscal Year overlap failures in three tests on its site (inferred the same on dev, not run there).

---

## 10. The "payroll closed first" case (counsel names it)

**Rule.** The deduction starts in the first salary month that no submitted Salary Slip covers. If the month the payment is recorded in is already closed, it starts next month. If next month is also slipped (rare), the month after, and so on.
**Where it sits.** One helper that replaces `_first_month` (`advance_loans.py:1290 / 1262`), called only from `_start_deduction`. The slip test already exists inside `_start_deduction` (`frappe.db.exists("Salary Slip", {employee, docstatus: 1, start_date <= month end, end_date >= month})`, about `:1415`); the helper reuses it. `hr_home_rows` stops computing months itself.
**Which month is the anchor.** Today's site date (`nowdate()`), never `paid_on` and never the browser's date. HR may record a payment a few days late. A month cannot be opened again once its slip is submitted, so "today" is the only safe anchor. Slice 176 goes one step further: it counts from the month **after** today for both kinds. That changes ALV-644 (11 Dec: an advance comes off this month). It is the user's decision (D1 in 176), so it is settled, but note the effect: an advance is never recovered in the month it is paid.
**Edge: draft slips.** Payroll usually creates drafts first and submits later. A deduction made between those two moments is not in the draft. Today's check ignores drafts. (inferred; not run.) Needs her decision (12.6).
**Edge: a corrected payment record.** HR may fix the date or mode after the deduction exists. The deduction month must not move. Slice 176 allows the fix only until a submitted slip has taken the deduction.

---

## 11. Parallel-work check and what exists to reuse

**Parallel work (proven).** Slice 176 (`slice/176-loan-counsel-gates`, worktree `/Users/mac/hr-app/.claude/worktrees/176-loan-counsel-gates`, 25 commits) changes the same files I would: `advance_loans.py`, `advance_opening.py`, `advance_access.py`, `hr_api.py`, `inbox_api.py`, `portal.js`, `next-home.js`, `employee_advance_loans.js`, the old-loans page JS, the hrms `employee_documents.py`, `deploy/Dockerfile`, and 19 test files. Plan: **sequence, not split.** Do not start a second build. Rebase 176 on `origin/dev` (one new commit, ALV-663, a test-only fix) and read its diff. The work board `.claude/work-in-progress.md` is not present in this worktree (checked), so I could not read it.

**Reuse (functions I read):**
- `_hr_checked` (`:1264`), `_fresh` (re-read under row lock), `_write` (`:1282`, narrow write with Version row), `_needs_acceptance`, `check_borrower_active` (`:745`), `component_problem`, `_payments_of` (`:1359`, one query) and `_payout` (a submitted Payment Entry already beats HR's date).
- `_start_deduction` itself: stock-row guard (ALV-626), joining-date rule, component check. Keep all.
- Savepoint-and-log pattern in `_deduct_at_accept` (`:917-940`): move to the payment step.
- Import: `_make_live`, `_save_draft`, `delete_draft`, the audit helper `_audit`, `send_batch`.
- Print: Frappe Print Format shipped as a module file (precedent `hrms/hrms/hr/print_format/job_offer`); `frappe.get_print` is already used in `hr_api.py:2290-2295` for salary slips.
- Payment proof: standard Payment Entry (`reference_no`, mandatory with a bank), already honoured by `_payout`.

---

## 12. Decisions for the user (numbered, with my recommendation)

Several are **already decided in slice 176**. I mark them. The ones marked **OPEN** are the ones this cross-check adds or leaves open.

1. **Payment reference: in or out?** Recommend **in** (UTR for bank, ticked signed receipt plus its date for cash). Decided in 176.
2. **An advance already accepted-and-deducted before the fix lands.** Ticket says there are 0 on both tenants on 13 Dec (not checked by me). Recommend: **hold the hold.** Nobody accepts until the fix is live. If one appears first: do **not** cancel its Additional Salary yet. First read whether any submitted slip has taken it (the `Salary Detail.additional_salary` link, as 176 does with `_slip_took`). If none took it, cancel the row and let HR record the payment so the gate remakes it. If a slip took it, the employee was recovered before payment: that is a hand decision with counsel, not a script. 176 plans the same counts (its section 12).
3. **Ship break 1 and break 2 together or apart?** Recommend: **one branch, two commits.** Break 1 has no content dependency. Break 2 needs counsel to approve the Hindi wording on the slip (176 notes AC-114: the Hindi words are an engineer's draft). If counsel lags, push break 1 first, and keep the import on hold. Each tenant's hold is lifted by the half it needs.
4. **OPEN: Does a "Yes" row skip the fresh slip?** The ticket's Break 2 says an old loan is deducted "without a fresh signed acknowledgment". Slice 176 holds only rows where the file said "No" (decision (c): "accepted until counsel Q4"; Q4 is "is an old Yes row enough?"). That leaves most of a 495-row DTC import (any row typed "Yes") still deducted with no fresh slip. Counsel's first answer says old loans need a fresh acknowledgment before the first deduction, "above all" where no original exists. **Recommend: ask counsel Q4 before DTC imports anything**, and until then treat Break 2 as only partly closed.
5. **OPEN: Is the draft-slip case in or out of "payroll closed"?** Recommend **in** (count a draft slip as closed for the month), since the deduction would silently miss a draft. (inferred; one query change.) Not decided anywhere I read.
6. **OPEN: Which second language?** Counsel says "English + local language". 176 chose Hindi. Recommend Hindi now; Punjabi only if a branch asks. Counsel must still approve the consent sentence.
7. **Month rule: next month always (176 D1) or this month if open (counsel's literal text)?** Already decided by the user in 176. Flagging only that it reverses ALV-644 for advances.
8. **OPEN: wording that still promises a month.** `portal.js` about 15350 and 15503 ("taken from this month's salary") are on the request form and the pre-approval screens, which 176 leaves alone (its deviation 4, "temporary debt"). Recommend fixing them in the same release, not later.
9. **Hindi PDF.** Needs a real render on the production image before DTC prints slips. 176 added a font package to `deploy/Dockerfile`, which `parallel-work.md` treats as outside a feature slice and needs her yes.

---

## 13. Migration and existing data

- **Schema:** new fields are Custom Fields (a migrate). No data patch is needed if both tenants have 0 submitted advances. (ticket's number, not checked)
- **Release-day count.** `~/hrlocal-data/release-175/release_counts_175.py` **exists** (3,450 bytes, dated 12 Dec 18:07). It is read-only and runs per site (`dtc.alvoraa.co`, `grace.alvoraa.co`). It prints, per company: A) deduction made, no Paid on and no submitted Payment Entry, B) accepted with no deduction, C) fully repaid loans with documents not returned. **It is not enough for this ticket:**
  - it filters `alvoraa_opening = 0`, so it ignores every old loan and cannot see Break 2;
  - it counts only requests that already have a deduction or are accepted, not the plain total of submitted requests;
  - A is the count that matters for Break 1 (a deduction exists and nothing is paid): above 0 on a tenant means someone may already be over-recovered.
- **Before the release, on each of DTC and Grace (read-only; I have run none):** (1) A above, per company; (2) count of `Employee Advance` with `docstatus = 1` (should be 0); (3) count with `alvoraa_opening = 1` and `alvoraa_open_state = 'Live'` (an imported old loan that went live); (4) for any row found, whether a submitted Salary Slip contains its Additional Salary. Counts 2 and 3 are new one-line reads, not an existing script. Slice 176's section 12 writes them out. **After the release:** repeat 1 to 3, and confirm that the number of "accepted, deduction made, no payment" is 0 and stays 0.
- **Rollback.** If the old code returned after rows exist, it would deduct at accept again. Stop HR accepting first and list every held and unpaid row. (176 section 13.)
- **Both tenants are on hold.** The hold is operational (nothing in code stops a click today). I found no switch in the code that blocks accepting. The fix is the only lock.

---

## 14. Final check against the hard rules

- Every identifier above was read in a file this session (field names `O_SIGNED`, `PAID_ON`, `PAID_BY`, `DEDUCTION`, `PAYOUT_MODE`, `HR_RECORDS`, `DOCS`, `DOCS_ON`, `ACCEPTED`, `ACCEPTED_ON`, `P_DOCS`, `OPENING`, `O_REMOVED`, functions in section 2).
- **No code, no test change, no commit, no push, no bench command.** The only file written is this one.
- Not checked: live data, the draft-slip behaviour, a Hindi render, `full_and_final_statement.py`, `grace_compensation`, the work board.
