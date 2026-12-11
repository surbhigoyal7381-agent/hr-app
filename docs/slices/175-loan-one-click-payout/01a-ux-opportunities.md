# 175 Loan one-click payout: UX opportunities scan

Mode: opportunities scan. Tier 1 (money). Read: worktree 175-loan-one-click-payout at 9bca6f694. Not run on the live bench; no screenshots. Labels: proven = read in code this session; recall = from memory, verify; not checked.

## 1. Today (proven in code)
| Who | What they do now |
|---|---|
| HR (Desk, employee_advance_loans.js) | Open the request. Loan only: HR > Documents received (shown only when the request is accepted and not "not accepted"). Then Create > Payment (the stock button is removed until accepted; also removed for a loan until documents are received when the company names documents). Then HR > Create deduction: dialog "First salary month (YYYY-MM)", default next month for a loan, this month for an advance. After the last EMI: HR > Documents returned. |
| Accounts | Not a separate screen. The same HR user makes the Payment Entry; accounts has no "to check" list. Server refuses a payment before accept or before documents (advance_loans.py `_refuse_if_closed`, `refuse_payment_before_accept`). |
| Employee (ESS portal.js ~L15427) | Sees "HR will pay you X" and how it is taken back. Nothing says paid or on what date. Not checked: whether any later card state exists beyond that line. |

Four human steps, three screens, and order matters. Nothing reminds HR to tick Documents returned (not checked: no reminder code found in the greps I ran on advance_loans.py).

## 2. Competitors (all recall, verify; no trial accounts, no screenshots seen)
- Keka, greytHR, Darwinbox: loan set-up, EMI schedule and payroll recovery are inside payroll; disbursal is usually either through payroll or recorded outside. Document return as a tracked step: recall, not known for any.
- Zoho People/Payroll: loan approved, then "disbursed" status; EMI deducted by payroll. Recall.
- RazorpayX Payroll: can pay out through its own banking. Recall.
- Frappe HR Lending: Loan Disbursement is a separate document made from the loan; repayment schedule from the loan. Closest to our Payment Entry. Recall.
- Pattern to take: the status the employee sees ("approved, paid on date"). Pattern not to copy: paying through the payslip (not chosen).

## 3. Ideas by persona
| Persona | Idea | Job | Size |
|---|---|---|---|
| HR Manager | Ticking Documents received (or the employee's accept when no documents are named) creates the draft Payment Entry and the recurring deduction in one step. Before it runs, a one-line preview: "Pays 50,000 from <account>; first deduction Jan 2027, 10 months." Month stays editable as today. | One tick, not four steps | M |
| HR Manager | If the per-company paying account or mode is missing, say so in words at the tick and do nothing silent; link to the setting. If the draft fails, the tick still saves and says what to do. | No half-done state | S |
| HR Manager | After the last EMI slip, a reminder (Home "Needs you") "Loan of X is fully repaid; tick Documents returned." Names the person. | Documents are not forgotten | S |
| Accounts | Draft Payment Entry appears with a plain remark naming the request and employee; accounts checks and submits. A list of drafts waiting is the existing Payment Entry list, filtered. No new screen. | Check, not re-key | S |
| Employee (ESS) | Loan card states: "Waiting for HR" > "Money on its way" (draft exists) > "Paid on 14 Dec" (Payment Entry submitted). Plain, no account numbers. Same words in Hindi, machine draft for review. | Know where my money is | M |
| CXO | Nothing new needed. Possibly "loans paid this month" aggregate: not recommended in this slice. | n/a | none |

## 4. Open points for the PM
- DTC accounts in Alvora (Q4): if no, the "paid" status on the employee card must come from HR confirming, not the Payment Entry. Changes the card words.
- Opening-balance loans (slice 174) never get a Payment Entry; the tick and the card must not offer "money on its way" for them. Not checked: how 174 marks these rows.
- The one-way rule holds: this only helps HR and accounts, and adds a status for the employee.

## 5. Not copying
Paying via payslip; auto-submitting the payment; bank-pay integration (RazorpayX style): out of scope and removes accounts' check.

Subtract pass: removed a CXO dashboard idea and a Documents-returned auto-tick; kept nothing beyond the requested steps plus the employee status line.
