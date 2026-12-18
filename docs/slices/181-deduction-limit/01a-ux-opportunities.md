# 181 Deduction limit — UX opportunities scan (ALV-704)

**Mode:** opportunities scan, tier 1 (it touches pay). **Date:** 16 Dec 2026.
**What I read:** worktree `181-deduction-limit`, branch `slice/181-deduction-limit`, from `origin/dev` 9df083e16. **What I did not do:** I did not open the running portal, take screenshots or sign in as anyone. Every "today" statement below comes from code and is labelled that way.

Labels: **proven** = read in this worktree's code or on a vendor page today. **inferred** = my reasoning. **not checked** = I did not look.

## 1. The decision, in one line
Company setting (default 50%), measured on slip gross, counting Loan EMI + Advance Recovery + Loss Recovery only, **warns HR, never refuses**.

## 2. Where HR meets this today (all read from code, none from a live screen)

| Screen | What it does today | Label |
|---|---|---|
| Salary Slip (Desk form) | **No Alvoraa screen code on it.** `hooks.py` `doctype_js` has no "Salary Slip" entry. Alvoraa only runs server hooks on it: `validate` (payroll engine, held days) and `on_update` (`post_slip_notes`, which leaves a comment for HR). | proven |
| Payroll Entry (Desk form) | One Alvoraa script: a "Reprocess Attendance" button under Tools (`public/js/payroll_entry_reprocess.js`). Its first click only previews, and it leads with the money. | proven |
| Advance / loan, HR side | The Employee Advance form has HR steps (`employee_advance_loans.js`): intro banners, "Change monthly amount", slip print, "Create deduction". | proven |
| Advance / loan, the limit that exists | `alvoraa_adv_cap_pct`, label "Advance limit (% of monthly pay)", caps ONE advance (`advance_loans.py` lines 130, 274, 606). Nothing caps the total. | proven |
| Company policy fields | Loan and advance policy lives as Company fields (`advance_loans.py` ~line 120 onward). A new percentage sits naturally next to them. | proven |
| Employee's own view | My Finances in `portal.js` shows a request's monthly amount, months and last month (around lines 15544 and 15769). I found no total-deduction or limit figure. | proven (what I read); not checked (the live page) |
| Loss Recovery | Recurring Additional Salary (`advance_change.py`). Needs to be counted with the other two. | proven (named there); how it is counted is for the spec |

**The gap, in plain words (inferred):** HR sees each deduction on its own and nobody adds them up against pay. The first moment HR can learn it is when a slip is made, so the warning belongs there.

## 3. Competitors (searched 16 Dec 2026; vendor pages and search summaries only, no trial accounts)

| Product | Finding | Label |
|---|---|---|
| Keka | A loan policy can cap the loan **amount** at a % of annual salary or a fixed value, whichever is lower ([help.keka.com](https://help.keka.com/admin/managing-loan-categories-and-loan-policies)). That limits the loan size, like our `alvoraa_adv_cap_pct`. No monthly-EMI warning seen. | read, 16 Dec 2026 |
| Zoho Payroll | Loan pages cover recording, balance and perquisite. No percentage cap or warning seen ([zoho.com](https://www.zoho.com/in/payroll/help/employer/loans)). | read; absence not proven |
| greytHR | No loan-deduction documentation came up. | **not checked** |
| Darwinbox | Search returned only a UAE deduction blog. Nothing on caps. | **not checked** |
| SAP SuccessFactors | A knowledge-base lead exists (garnishment, disposable net) but I could not read it. | **not checked** |
| Other payroll products (Dayforce, Microsoft) | Their garnishment rules cap deductions on disposable pay, and Dayforce shows a warning when a limit blocks one ([docs.microsoft.com](https://docs.microsoft.com/dynamics365/fin-ops-core/fin-ops/hr/localizations/noam-usa-garnishment-tax-levy-administrative-fees), [help.dayforce.com](https://help.dayforce.com/r/documents/Payroll-Administrator-Guide/Garnishment-Order-Details-for-US-Employees)). These are US court orders, not employer loans. | read; not comparable |

**Honest summary:** for the five you named I found **no evidence of a total-deduction cap or warning**. That is "I did not find one", not "none has one". Counsel's 50% rule is our reason to build it, not a competitor.

## 4. Ideas by persona (the PM decides what goes in)

| Persona | Idea | Job it serves | Size |
|---|---|---|---|
| HR Manager | **Banner at the top of the Salary Slip**, only when over: "Recovery deductions are ₹X, 62% of gross ₹Y. Your limit is 50%." One line each for EMI, Advance Recovery, Loss Recovery. Slip still submits. Needs a small script on Salary Slip (none today). | Sees the problem where the slip is made. | S |
| HR Manager | **Same facts as a comment on the slip**, using the existing `post_slip_notes` route (it already leaves HR notes, inferred cheapest). Survives after the banner is gone. | A record that HR was told. | S |
| HR Manager | **Payroll Entry: one line listing people over**, names and the five numbers you listed, after slips are made. Do not build a new report. | Hundreds of slips: act on the exceptions, not every slip. | S–M |
| HR Manager | Company setting next to "Advance limit", with help text that names the difference: "This one caps the total each month. The other caps one advance." | Two limits will be confused (risk). | S |
| CXO | **Nothing new.** If anything, a count only ("3 of 40 slips over the limit"), never names. Do not add a dashboard. | One trusted number. | not in this slice |
| Employee | **No new screen and no warning.** The warning is an HR flag. Showing it could read as an accusation. My Finances already shows the monthly amount. | One-way rule: nothing HR gains may cost the employee. | none |
| Employee (optional) | When HR lowers a monthly amount, existing "Change monthly amount" already tells them. A sentence "so your pay stays within the company's limit" is wording only. | Understands why a number moved. | S, wording |
| Line manager | **Must not see the warning or the amounts.** Pay is HR-only. | Privacy. | rule |

## 5. Words (English first, draft; Hindi not drafted)
- Banner: "Loan and advance recovery is ₹{total}, which is {pct}% of gross pay ₹{gross}. The company limit is {limit}%. You can still submit this slip."
- Setting: "Recovery limit (% of gross pay)". Help: "Counts Loan EMI, Advance Recovery and Loss Recovery on a Salary Slip. HR is warned when the total goes over. The slip is not stopped."
- Avoid "blocked", "refused", "violation". It is a warning, so use amber with the word "Over limit", not red alone.

## 6. Risks and questions for the PM
- **Risk (proven):** `Salary Slip` has no screen script today, so the banner adds one file. Check the cheaper route first: the existing comment note alone.
- **Risk (inferred):** a slip is rebuilt on every save, so the warning must come from the figures on the slip, not from a stored flag, or it will go stale.
- **Question, one that changes the design:** is a draft slip in a Payroll Entry run enough, or must the warning also show **before** the run? Recommend: slip and run only, as decided.
- **Question:** does a warned slip need a recorded acknowledgement from HR? Recommend no, since the note already records it.
- **Gross base:** where a slip has pay held or part-period gross, the percentage looks higher. **Not checked**, spec must say which gross.

## 7. Do not copy / not in this slice
Refusing slips; auto-lowering the EMI; other components; net-pay base (all out of scope by your decision). Also not copying: a new dashboard, an employee-facing warning, per-person overrides, and a heavy sign-off flow.

## 8. Subtract pass
Removed: a Payroll Entry report page, a CXO tile, an employee banner, an acknowledgement step. Kept: setting, slip banner, slip note, run list.
