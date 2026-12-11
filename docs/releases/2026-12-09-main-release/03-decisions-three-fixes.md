# The three fixes — her decisions, 9 December 2026

Taken after she read both the engineer's impact analysis (`01`) and the DevOps view (`02`),
and after one finding changed the question.

## D1 — ALV-625: warn, and say what to do instead

**Her first answer was "let it through, but warn".** I re-asked it, because the analysis
found something she had not been told: **the warning cannot make the money come off.** The
payslip is already submitted. And for a **loan**, `_loan_row` counts an EMI paid once the
month is over, whether or not it was deducted — the code says so itself at
`advance_loans.py:340`, and line 347 is pure calendar arithmetic that never looks at a
slip. So the company silently loses one instalment and the borrower's page tells them they
have repaid it.

**She kept her choice, with the addition: the confirm box must name the way out** — cancel
and remake the slip, or choose next month. HR stays in control and is told the real
consequence.

The exact wording is still hers to approve before it ships.

## D2 — ALV-626: block the button AND refuse a second row

Beyond what she first asked for, and both reviewers recommended it. Blocking Frappe HR's
"Deduction from Salary" button alone leaves two holes: an advance that already carries a
stock-made row could still get a second one, and the Additional Salary form itself stays
open. So `create_deduction` also refuses when a live Additional Salary already points at
that advance.

**She was told the cost before choosing.** Blocking the stock button removes part-payment
of an advance (stock can take 700, then 300; ours takes the whole amount at once) and
removes the offset against an Expense Claim. Whether DTC pairs advances with expense claims
is **not checked**.

No back-fill patch for rows already made. Finding them is a separate, read-only step.

## D3 — ALV-626's refusal goes to the security log

The engineer wanted a plain `frappe.throw`, matching the loan refusal two lines away.
DevOps wanted it logged, because **none of this screen's refusals are recorded today**, so
nobody could tell afterwards whether anyone hit it. She chose the log: it tells us whether
HR really runs into this, and therefore whether losing part-payment matters in practice.

## Carried over, unchanged from this morning

- **ALV-627:** say it accurately, per field. One key, `also_on_positions`, added to the
  manager's scorecard payload — **field names only, at most three, never a value and nothing
  about a person**.
- One push to `main`, not three: every `main` deploy migrates every tenant and puts them all
  into maintenance mode, whether the change needs it or not.
- Not during payroll week.

## Still open, and hers

1. **The exact wording** of the ALV-625 confirm box and the ALV-627 sentences.
2. **The stop-gap message to HR**, which needs no deploy: on an advance, do not use
   "Deduction from Salary" — use "Create deduction" only.
3. The engineer could not prove "Only you and HR can see them" is true even when nothing
   overlaps with Positions, because who else can read an Employee row — HR User, System
   Manager, DTC's own custom rows — was **not checked**. A tighter sentence is proposed.
