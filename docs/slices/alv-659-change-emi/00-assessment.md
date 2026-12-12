# ALV-659: change the monthly amount of a running loan, advance or loss recovery

**Asked by:** Surbhi, 12 Dec 2026. Management agreed that an employee may ask for a smaller monthly amount (EMI) on a loan, an advance or a loss recovery.
**Status:** assessment only. No code has been written. Surbhi decides the scope.
**Read on:** origin/dev at 29a808166 (12 Dec 2026). The code is not yet on main.

## The answer in one paragraph

HR can already lower an amount by hand: tick **Disabled** on the running Additional Salary, then make a new one for the smaller amount. The salary slip is then right. But the employee's loan page, the "one loan at a time" rule, the owed-today list and the leaver's balance keep using the **old** EMI and the **old** last month. The fix is one HR button that changes the schedule **on the request itself**, so every one of those reads the new numbers. Loss recovery has no request behind it, so a smaller button on the Additional Salary row covers it.

## A worked example

Ravi has a portal loan of ₹30,000 over 6 months at ₹5,176 a month, running February to July 2027. After the March slip he has paid 2 months. He asks for a smaller EMI, and management agrees to spread what is left over 8 months instead of 4.

| | Today's workaround | With the button |
|---|---|---|
| What comes off his April slip | ₹2,588 (correct) | ₹2,588 (correct) |
| His loan page says | "2 of 6 paid, EMI ₹5,176, still owed ₹20,704, last EMI July 2027" (wrong) | "2 of 10 paid, EMI ₹2,588, still owed ₹20,704, last EMI November 2027" |
| Can he ask for a new loan in August 2027? | **Yes**, the system thinks the loan ended in July (wrong) | No, the loan runs to November |
| Owed-today list and leaver balance | Old figures (wrong) | New figures |

(₹20,704 = 4 × ₹5,176. Over 8 months that is ₹2,588 a month. No new interest is added in this example; see decision D2.)

## How it works today (proven by reading the code)

```mermaid
flowchart LR
  R[Request<br/>Employee Advance<br/>months, EMI, link] --> D[Linked Additional Salary<br/>From .. To]
  D --> S[Salary slip]
  R --> P[Loan page<br/>N of M paid, still owed]
  D --> P
  R --> O[One-loan rule<br/>open until To date]
  D --> O
  R --> W[Owed-today list<br/>and leaver balance]
  D --> W
```

- `advance_loans._loan_row` works out "paid", "still owed" and "last EMI" from the request's own `alvoraa_months` and `alvoraa_emi`, and from the **linked** deduction's From and To dates. It does this even when that deduction is disabled.
- `advance_loans.open_loans` keeps a loan open until the linked deduction's To date.
- The owed-today list (`advance_opening.owed_today`) and old-loan rows (`_opening_row`) use the same function, so they show the same wrong numbers.
- The slip and the pay report skip disabled rows: `loan_amounts` filters on `disabled == 0`, and so does hrms' own slip query. The money is right; only the reads above are wrong.
- hrms allows the new recurring row while the old one is disabled: `validate_recurring_additional_salary_overlap` checks only rows with `disabled == 0`.
- An amended copy of a loan deduction is refused (`refuse_amend_of_loan_deduction`). So the button must make a **new** row, never amend the old one.

## Proposed approach: three pieces, smallest first

```mermaid
flowchart TD
  A[Employee asks HR<br/>for a smaller amount] --> B[Management agrees]
  B --> C{What is it?}
  C -->|Loan or advance<br/>from the portal or the old-loans import| E[HR: Change monthly amount<br/>on the request]
  C -->|Loss recovery<br/>or a plain old deduction| F[HR: Change monthly amount<br/>on the Additional Salary row]
  E --> G[Old row disabled, new row from next month,<br/>request now holds months paid + new schedule]
  F --> H[Old row disabled,<br/>new row from next month]
  G --> I[Employee gets a bell notice<br/>with the new amount and last month]
```

**Piece A: loss recovery and plain deductions.** A Desk button on a running, submitted, recurring Additional Salary whose component is a deduction and which no request owns: Loss Recovery, and plain Loan EMI / Advance Recovery rows made by hand.
- HR types the new number of months, or the new amount. Alvora shows the balance and the new amount, then disables the old row and makes the new one from next month, in one step.
- An uneven split gets a one-time row for the remainder in the last month.
- No new field and no new DocType.

**Piece B: loans and advances that have a request.** These come from the portal (slice 095) or the old-loans import (slice 174). A Desk button on the request, "Change monthly amount", for an HR Manager.
- Allowed only on an accepted request whose deduction is live and not yet finished.
- In one step it records the months already paid, disables the old row, makes a new recurring row from next month (with a one-time remainder row if needed), and points the request at the new row.
- The request keeps "months paid before the change", so the page counts paid months across both rows. The old-loans import already stores "months paid before Alvora" in the same way (`alvoraa_open_paid`). Piece B reuses that idea, not a new structure.
- The employee gets a bell notice: "Your monthly amount is now ₹X, ending in <month>."
- One new hidden field, or reuse of the old-loan field (decided in the build).

**Piece C, later and only if asked: the employee asks in the portal.** A "Ask for a smaller amount" button on the loan card, approved by the Loan Approver, then accepted by the employee, the same flow as a new request. This is the biggest piece and not needed while DTC asks management in person.

## Decisions for Surbhi

| # | Decision | Recommendation |
|---|---|---|
| D1 | Who may press the button | **HR Manager**, with a required note: who in management agreed, and the date. Lowering a deduction moves money in the employee's favour, so the note and the history row are the control. A second-person confirm (as in the old-loans import) is possible but heavier. |
| D2 | Interest when a reducing-balance loan is spread over more months | **No new interest.** Split what is still owed as it is. Recomputing interest changes the total the employee agreed to and needs management's rule. |
| D3 | Can the amount go **up** (pay off faster)? | Yes, same button, any number of months from 1 up. Early full payoff is already handled in the playbook. **Superseded on 12 Dec 2026 by F4:** the new amount may not be above the agreed EMI (a rise is refused). Stretching or lowering stays allowed. |
| D4 | From which month | Always **next** month. If this month's slip is not yet made, HR can still choose this month. The same slip warning as Create deduction applies (ALV-625). |
| D5 | Piece C (employee asks in the portal) | **Not now.** Build A and B, then see how often DTC uses it. |

## Cross-module and persona impact

- **Payroll:** only Additional Salary rows change, through hrms' own documents. The slip and the pay report already agree (`loan_amounts`).
- **Leavers and Full and Final:** the leaver balance reads the request, so piece B corrects it.
- **Slice 174 old loans and ALV-657 (loss recovery and incentives import):** after Confirm, those become ordinary submitted rows. Piece A covers loss recovery; piece B covers old loans.
- **Employee (ESS):** sees the new amount, months and last month on the loan card, and gets one bell notice. Nothing else changes.
- **HR Manager (Desk):** one button and one dialog.
- **Loan Approver:** no change.
- **CXO:** owed-today totals become right.

## Non-functional view

| Dimension | Effect |
|---|---|
| Performance | Neutral. One action writes 2-3 rows; no new query on any page. |
| Security | Improves on the workaround. A role check and a required note, instead of anyone with Additional Salary rights editing rows by hand. |
| Reliability | Improves. One transaction: the old row is disabled and the new one made together, or neither. |
| Scalability | Neutral. |
| Maintainability | Small. Reuses Create deduction's checks and the old-loan "months paid before" idea. |
| Data integrity | Improves. The page, the one-loan rule, the owed-today list and the leaver balance read one schedule. |
| Compliance and privacy | Neutral to better. The history row records who changed what and why. The notice goes only to the employee. |

## Rough size (an estimate, not checked against a plan)

- Piece A: about 1 working day with tests.
- Piece B: about 2 to 3 working days with tests.
- Then the usual reviews, the security review, the product manager's check and the two videos.
- Piece C would be about as big as A and B together.

## Not checked

- How often DTC will ask for this.
- Whether a Disabled row stays disabled through every hrms path (memory: "Disabled keeps an existing slip row", only a rebuilt slip loses it). The build must test it.
