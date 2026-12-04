# 095 Employee loans - product brief

Author: product manager agent, 4 Dec 2026. **Risk tier 1** (pay and money, personal pay data).
Status: for Surbhi to approve, change or drop. I recommend; she decides.
Labels: **proven** = read this session · **inferred** = my reasoning · **not checked**.
Read: `/Users/mac/hr-app` (checkout as given, SHA `a33888b9` per the UX scan). **Not checked:** how far this checkout is behind `origin/dev` (I had no git access in this run), and no tenant or screen was opened.

## Bad news first

1. **The loan idea was never in the priority review.** `docs/priorities/2026-09-18-priority-order.md` has no match for "loan". It only touches the idea in the earlier ESS audit (`docs/slices/009-ess-portal-redesign/appendix-c-time-pay.md`, row P-10 "Salary advance... limit, repay 1 to 3 months" and open question H-5). That row said instalments "need Loan (lending app, not installed) or HR Additional Salary". So this is an old, unanswered question, not a new one. (proven)
2. **A tenant that pays outside Frappe gets a record, not an automatic deduction.** DTC pays from Excel workings (memory note; not re-checked). The Salary Components and Workings report is built from salary slips (proven: `report/salary_components_and_workings/salary_components_and_workings.py` reads slip fields and has an "Other deductions" column). So an EMI shows there only if it is on the slip (inferred). **Tell Surbhi before go-live: DTC may need the EMI added by hand.**
3. **A percentage limit gives nothing to staff with no salary on file.** 25 DTC staff (memory note; not re-checked). A fixed limit works for them.

## 1. Job to be done

*"When I am short before a big expense, I want to ask my company for a loan and see how much I can get and what I pay each month, so I do not borrow from a moneylender."*

- **Employee** (main user): asks, sees the limit and the monthly cost, sees the answer.
- **HR Manager**: sets the policy once, approves, and has one list of open loans.
- **CXO**: no change in this slice.
- Harm check: the approver must not see more pay data than needed (section 8).

## 2. What exists today (proven)

- Portal "Request Advance": purpose + amount, no limit, no repayment (`alvoraa_portal/templates/includes/ess/parts/requests.html` 92-122; `hr_api.py` `submit_advance_request` writes an Employee Advance with `ignore_permissions=True`, no limit, no policy).
- Frappe HR Employee Advance: one lump sum, no EMI table.
- Frappe Lending (the real loan app): **not in the image** (`deploy/Dockerfile`). hrms salary-slip loan steps do nothing without it.
- No loan screen in `alvoraa_portal` or `alvoraa_goals` (UX scan searched; 7 files mention the word, none is a loan screen).
- The Salary Slip already takes a deduction from an **Additional Salary** record (stable hrms doctype; DevOps names it; I did not re-read it).

## 3. Competitors (from 01a, all "read" on 4 Dec 2026, none "seen")

| Capability | Keka | greytHR | Razorpay X | Zoho Payroll | Us (proposed) |
|---|---|---|---|---|---|
| Employee requests | Yes, can withdraw | Yes | No, employer creates | Not confirmed | Yes |
| Approver changes amount | Yes, plus interest and EMI start | Not checked | n/a | Not confirmed | Yes, down only, with a note |
| EMI count | Admin max per category | Employee picks tenure | Employer sets | Not confirmed | One organisation number |
| Limit | % of annual salary or fixed, whichever is lower | Shown on form, rule not found | None stated | Not found | Fixed **or** %; one mode |
| Interest | Yes | Yes | Yes | Not confirmed | **No (pending Q2)** |

Darwinbox: not checked. Frappe HR standard: advance only, no EMI.
**What we deliberately do not copy:** interest methods, loan categories, guarantors, credit scoring, silent approver edits, HR-only creation. These serve lenders. Our people want a small staff advance, repaid in a few months, with no surprises. That is also why we are cheaper to run.

## 4. Three ways to solve it

- **Conventional:** install Frappe Lending. Rejected (section 6).
- **Better:** one small loan record on our own app, EMI taken through Additional Salary. **Proposed.**
- **Reimagined:** no new record at all, approve in the existing Employee Advance and let HR key the EMIs. Cheaper, but there is no limit check, no schedule the employee can read, and HR re-keys every month. It fails the requirement (limit, approved-amount rule, EMI count). Rejected.
- **Could we not build it?** No. The limit and the cap on the approved amount have to be enforced on the server; a default or a sort order cannot do that.

## 5. Kano class and demand

- **Class: Performance (O), proxy.** Why: Keka and greytHR both ship loan requests (read, 4 Dec 2026); a buyer compares vendors on how well it works. Zoho is unconfirmed, so I do not say "all three". Not Must-be on the evidence I have.
- **Demand: one founder request (seen, 4 Dec 2026). No customer count.** [ASSUMPTION] DTC-type staff want it; **needs validation:** ask each tenant's HR one question, "how many staff asked for money in advance in the last 6 months?"
- Would change if: a lost-deal note names loans (then Must-be), or no tenant asks (then Indifferent).

## 6. Route and cost-ladder rung

**I agree with DevOps: route (b). Rung 5, a new DocType in `alvoraa_portal`. Not the Lending app.**

Why each cheaper rung fails:
- *Already there / configuration:* Frappe HR has no loan without Lending. Employee Advance has no EMI, limit or schedule.
- *Customisation* (Custom Fields on Employee Advance): the approved amount, an EMI schedule and a limit check do not fit one amount field, and the existing advance panel writes with `ignore_permissions`. Tracking balances in custom fields on an advance would be a hidden second system. I cannot name a clean version, so I take rung 5.
- Why not rung 6 (Lending): needs a new image, daily interest jobs, ledger setup, a commit pin on a branch with no releases (DevOps, proven), and **does nothing for tenants paying outside Frappe**. It also brings interest and penalties nobody asked for.

Smallest shape (recommendation): one `Employee Loan` DocType (employee, requested amount, reason, approved amount, approver, note, status, EMI count copied from the setting at approval, first deduction month). EMI schedule is derived, not a child table, unless the engineer shows a reason. Policy settings: 4 fields (on/off, limit mode, limit value, EMI count) on an existing settings record, **not a new settings page**. Two registrations a new DocType needs: en.csv brand row and `subscription.py` class (memory). Reuse **Additional Salary** for the slip deduction.
Run cost: near zero, no job, no queue (DevOps).

## 7. Thin slice

**Needed to validate now:** policy switch; request (amount + reason, limit shown); approve a lower-or-equal amount with a note; employee sees the answer and the EMI; HR list of open loans with balance; EMI reaches the slip.

**Needed before it can ship:** server-side limit check at apply AND approve; approved <= requested enforced on the server; refuse (never default) when salary is missing; cancel/close rebuilds the slip (Additional Salary trap, OPS-7); tests that can fail.

**Worth doing later (not in this slice):** withdraw while pending, early part-payment, skip an EMI, CXO "money lent" number, Hindi copy.
**Not doing:** interest, penalties, guarantors, loan categories, limits by grade or branch, second approver, Lending app, accept/decline by employee on a lower amount.

## 8. Persona enhancements (portal)

| Persona | What helps | In this slice? | Why |
|---|---|---|---|
| Employee | "You can ask for up to Rs X" line, then "You will pay Rs A a month for N months" before Send | **Yes** | The two things they need to decide |
| Frontline on a phone | Same screen, big text, 2 boxes, one button | **Yes** | Frontline wins the trade-off |
| Employee | "You asked X, approved Y" + note + new EMI | **Yes** | No surprise in pay |
| Employee | Withdraw while pending | Later | Not required |
| Line manager | Approver card | **Only if Q1 says manager** | Depends on who approves |
| HR Manager | Open-loans list with balance, next EMI | **Yes** | DTC has no other place to see it |
| HR Manager | Warning when EMI + other deductions drop pay too low | Later; counsel first | Legal limit unknown |
| CXO | Money lent, counted | Later | Not the job here |

## 9. The WOW

On the request screen, before any box: **"You can ask for up to Rs 20,000. Pay back over 6 months."** As the employee types 15,000 the line under the box turns to **"Rs 2,500 a month, from January. Nothing else is charged."** One tap on "How is this worked out?" opens one plain sentence (rule + amount already owed, never the salary). The result later reads: **"You asked Rs 15,000. HR approved Rs 10,000: Rs 1,667 a month for 6 months. Note: 'Balance from next quarter.'"**

## 10. Success measures (baselines unknown, measure first)

| Measure | Baseline | Target | How |
|---|---|---|---|
| Requests that need HR to re-key or correct an amount | unknown (advances: 0 on ppj, proven in P-10) | 0 wrong deductions in first 3 months | Compare each EMI on the slip to the loan record |
| Time from request to answer | unknown, advance panel says "3 to 5 working days" | agree after first month (measure first) | request/decision timestamps |
| Requests refused by the limit rule with a clear message vs support tickets about limits | unknown | tickets about "why this limit" near 0 | ticket count |
| Loans open longer than the EMI count | n/a | 0 | HR list check |

## 11. Thriving-workplace lens

- Engagement: gives agency and clarity at a stressful moment. Collaboration: no effect. 
- Inclusiveness: fixed limit protects staff with no salary on file; phone-first; Hindi not wired today (585 users on `en`, memory) so low-literacy staff are not fully served yet.
- Transparency: limit and monthly cost visible to the employee. **Loan data is sensitive; no manager or colleague sees who borrowed beyond the approver and HR.** Counts only, if ever, small groups suppressed.

## 12. Regulatory read (I am not a lawyer)

1. **Regime:** DPDP (personal pay data), employment and wage law (deductions, recovery at exit). Not AI. Interest, if ever, has a tax angle (not checked).
2. **Whose duty:** the employer's. We help by showing limit, EMI and deductions clearly and keeping an approval record.
3. **New:** reads annual salary on the server; stores a debt against a named person; creates a pay deduction. ⚠ COMPLIANCE
4. **Honest downside:** a wrong deduction or a recovery at exit that is not allowed would be a front-page story. Counsel questions below.

## 13. Questions for Surbhi (short, answerable)

Must know (block the spec):
1. **Who approves?** HR only (DTC has one HR), the line manager, or both?
2. **Interest-free?** My plan assumes yes. (Interest changes fields, tax and maths.)
3. **Does the EMI come off the Frappe slip, show in the Salary Components and Workings report, or both?** Recommend both: slip via Additional Salary, shown in "Other deductions" (inferred; to be confirmed by the engineer). For DTC, is it enough that HR sees the EMI on the report?
4. **What is "annual salary"?** Recommend base x 12 from the latest Salary Structure Assignment, whichever pay (gross/basic) your structures hold. Is that right?
5. **One open loan at a time?** Recommend yes, so the limit never has to shrink by "amount owed" (UX asked about this).

Should know:
6. When someone leaves, what happens to the balance: show it on the exit sheet only, or recover from final pay? (hrms final settlement reads loans only through Lending, so nothing happens by itself, inferred.)
7. DTC's 25 with no salary: refuse a percentage loan, or let HR use a fixed limit for them? Recommend: refuse with a clear message; fixed mode works.
8. Can the employee see the limit when it is a % (it reveals salary)? Recommend show "up to Rs X", never the salary.

For counsel (⚠ COMPLIANCE, owner: counsel):
- Deduction limits under the Payment of Wages Act and state rules: is there a cap on total deductions from a month's wage, and does a loan EMI count?
- Recovery of a balance from final settlement at exit.
- DPDP: retention of loan records, consent notice for storing pay-linked debt.

## 14. Kill criteria

Stop and drop or rethink if: counsel says deductions from wages for loans need a signed agreement per employee that we cannot capture; or no tenant HR reports staff asking for advances; or DTC will keep using Excel for the EMI so the only gain is an approval record (then use the existing advance form with a limit check instead); or Additional Salary cannot be made to rebuild cleanly on cancel.

## Subtract pass

Removed: a CXO number, withdraw, a settings page, a child table for the schedule (derive it), any "accept lower amount" step, a competitor Darwinbox row. Nothing else removed.

## Assumptions

- `[ASSUMPTION]` Interest-free, one open loan, HR-only approver at DTC.
- `[ASSUMPTION]` Kano class Performance on competitor evidence alone.
- `[ASSUMPTION]` DTC will not run slips; EMI visibility via the report is enough.
- `[ASSUMPTION]` Annual salary = Salary Structure Assignment `base` x 12; DevOps flags base may be monthly or yearly (not checked).

---

## Founder decisions — 4 Dec 2026 (Surbhi, in chat)

Brief approved to go to design (her five answers taken as "build it").

1. **Approver: the owner** of the company — not HR, not the reports-to manager.
2. **Interest-free.**
3. **EMI both comes off the salary slip and shows on the Salary Components and Workings report.**
4. **"Annual salary" = monthly base × 12.**
5. **One open loan at a time.**

Still open (should-know): balance at exit; the rule for staff with no salary on file under a percentage limit; whether showing a percentage limit reveals pay. Counsel questions stand (⚠ COMPLIANCE).

**Change, 4 Dec 2026 (Surbhi):** "also make it a setting to choose who can approve the loan request." Decision 1 is now an organisation setting, not fixed to the owner. The owner stays the default choice.

**Design, 4 Dec 2026 (Surbhi):** "design is ok, just ensure that notifications are also added."

**First EMI, 4 Dec 2026 (Surbhi):** "first EMI from the month after approval." Settled — the salary of the month after the approval date.
