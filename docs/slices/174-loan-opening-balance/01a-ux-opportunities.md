# 174 — Loan and advance opening balance: UX opportunities scan

**Mode:** opportunities scan · **Date:** 11 Dec 2026 · **Read from:** worktree `174-loan-opening-balance` (at origin/dev). Not run in a browser: this scan read code and the playbook only.
**Labels:** proven = read in this worktree or a cited page · inferred = my reasoning · not checked = said plainly.
No ux-learnings entry contradicts this task. P9 (space, sleek, time, exact facts) and P7 apply.

## 1. How it works today
| Surface | What it does with an old loan | Label |
|---|---|---|
| Portal Request Advance page (`page()` in `advance_loans.py`) | Lists only Employee Advance rows made through the flow. "N of M paid" and "You still owe" come from `_loan_row()`, which needs a linked deduction. An imported plain Additional Salary is not a row, so it never appears. | proven (code) |
| One-loan rule (`open_loans`, `OPEN_LOANS_AT_ONCE = 1`) and advance-while-loan-open | Read only Employee Advance rows of kind Loan. Imported loans are invisible to both. | proven (code) |
| Employee Advance Desk form | Custom fields exist for amount, months, EMI, rate, decision, deduction link. No field for "paid before Alvora". | proven (code) |
| Payroll import today | Plain Additional Salary, component Loan EMI, via Data Import (playbook 3.2). Payslip shows the line; nothing else knows. | proven (playbook) |
| Full and Final, balance list | Playbook says the statement uses paid minus returned and there is no all-loans list (G3, G6). | proven (playbook text); the statement code not re-read |
| Months paid | Counted by calendar from the deduction's From Date, so a skipped month is not seen (G7). | proven (code) |

## 2. Competitors (whole product). Not signed in to any of them.
| Product | Opening balance for an existing loan | Label |
|---|---|---|
| Zoho Payroll | Has a "prior payroll loan" path: enter Loan Opening Balance (what is still owed); remaining EMIs then run as deductions; past repayments can be logged by hand and deleted until that month's payroll is run. | read, 11 Dec 2026, [Zoho help](https://www.zoho.com/in/payroll/kb/loans/prior-payroll-loan.html) |
| Keka | Bulk import of **new** loans from an Excel template per pay group. Opening balance or EMIs paid not mentioned in what I read. | read, 11 Dec 2026, [Keka help](https://help.keka.com/admin/managing-loan-requests-repayment-and-emis) |
| greytHR | Payroll Inputs > Loan has a per-employee page and a way to record EMIs paid outside payroll. Bulk opening balance not found. | read, 11 Dec 2026, [greytHR help](https://greythr.freshdesk.com/support/solutions/articles/1060000050433-how-can-the-admin-manage-a-loan-when-an-employee-pays-emi-using-cash-cheque-or-a-bank-transfer-) |
| Darwinbox, ERPNext Lending / Loan Repayment | Not checked. [recall — verify] ERPNext Lending can take a loan with a past start date and repayment entries, which is heavier than we need. | not checked |

Pattern across the ones I could read: **the opening figure is "what is still owed", plus the EMI.** Nobody I read asks for the full history.

## 3. Ideas by persona (subtract pass applied: only what the goal needs)
| Persona | Idea | Job | Size |
|---|---|---|---|
| **Payroll / HR** | One bulk template, one row per loan or advance: employee, kind, original amount, EMI, months paid, balance. Balance check on import: balance must equal EMI × months left (flat loans), else the row is refused with the row number and the sum. | Bring DTC's ~495 people in once, correctly. | M |
| **Payroll / HR** | Import creates an Employee Advance (submitted, marked "Brought from earlier records") plus its deduction, so every existing rule reads it with no new rule. [inferred: needs the engineer to confirm `_loan_row` can take a stored paid count.] | Reuse, not a new DocType. | M |
| **Payroll / HR** | Preview before saving: "412 rows ready, 3 refused", with a downloadable list of the refused rows and the reason. | Fix a file once, not row by row. | S |
| **Employee** | Old loan shows on the same loan page as a new one: "5 of 10 paid, you still owe ₹27,500, last EMI May 2027", plus a one-line note "Started before Alvora". | See the full account from day one and trust the payslip line. | S (the page already draws it) |
| **Employee** | If the figure looks wrong, a "Something is wrong" action that sends a note to HR; the employee cannot edit it. | Challenge, not edit. | S [inferred: check if the page has a query action] |
| **Manager** | Nothing new. A manager must not see a team member's loan balance. | Privacy; one-way rule. | none |
| **CXO / Management** | One total "loans outstanding" on the finance view, aggregated, with no names on the first screen. Names only for HR and Finance. | One trusted number at cut-over. | S–M, needs PM to say if in scope |
| **HR (exit)** | Full and Final shows the balance and offers it as a deduction, instead of typing it by hand (G6). | No wrong settlement. | M, probably a separate slice |

## 4. Not to copy / not in this slice
- Do not make a per-employee "add loan" form for 495 people. Bulk only.
- Do not ask for the old loan's full month-by-month history, or recalculate interest. Take the balance and EMI from the old books.
- Not in this slice, for the user to decide: an all-loans balance list for HR (G3), the Full and Final link (G6), the skipped-month catch-up (G7), a new rule for advance recovery balances.

## 5. Questions for the PM
1. **Advances too?** The goal says loan and advance. An advance has no EMI count. Does an old advance come in as "balance left, recovery per month"? (Recommend yes, one template for both.)
2. **Who may import?** HR Manager or System Manager only. Not checked: DTC's own roles.
3. **Interest.** Take the EMI as given and show no interest split? (Recommend yes; matches playbook 3.1.)
