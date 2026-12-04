# 095 Employee loans — UX opportunities scan

Mode: opportunities scan (no design, no prototype). Author: `hrms-ux-designer`, 4 Dec 2026.
Read: checkout `/Users/mac/hr-app`, branch `dev`, SHA `a33888b9`. **Not looked at:** the running portal. I read code only, so every "today" claim below is **code, not a screen**. No login, no tenant was opened.
Labels: **proven** = read in a file this session · **inferred** = my reasoning · **not checked**.

## 1. The idea (Surbhi, 4 Dec 2026, plus the limit rule added the same day)

- An employee applies for a loan if the company has a loan policy.
- They enter a requested amount and an explanation.
- The approver may approve a different amount, lower than or equal to the request.
- The number of EMIs (monthly instalments) comes from the organisation policy, set as an organisation setting.
- **New:** a maximum loan limit, either a fixed amount or a percentage of annual salary.

## 2. What exists today

| Surface | What it is | Label | File |
|---|---|---|---|
| Portal panel "Request Advance" | Purpose box + amount box + Submit. A yellow note says approval takes 3 to 5 working days. No limit shown. No EMIs. "Previous Advances" list below. | proven (template) | `alvoraa_portal/alvoraa_portal/templates/includes/ess/parts/requests.html` lines 92-122 |
| Menu entry | Shown only if the person may create an Employee Advance (`features.advance_request`) | proven | `hr_api.py` lines 1726-1730; `public/js/ess/next-frame.js:116`; `public/js/ess/portal.js:13714` |
| Save call | `submit_advance_request(purpose, amount)` makes an Employee Advance with `ignore_permissions=True`. It checks no limit and no policy. | proven | `hr_api.py` lines 2940-2955 |
| History list | `advances` with name, date, purpose, amount, status | proven | `hr_api.py` 3066-3081; `portal.js` 13965 |
| Frappe HR doctype Employee Advance | One amount, a purpose, a status, and a "repay unclaimed amount from salary" tick. **No EMIs, no schedule.** Submittable. | proven | `hrms/hrms/hr/doctype/employee_advance/employee_advance.json` |
| Frappe Lending (real loans, EMIs, salary deduction) | **Not in the image.** Frappe HR itself says loans moved to a separate app. | proven | `deploy/Dockerfile` app list (header lines 3-5); `hrms/hrms/patches/v15_0/notify_about_loan_app_separation.py` |
| Branch scope list includes Employee Advance | Advance is already scoped by branch and department | proven | `alvoraa_portal/branch_scope.py:28` |

Surfaces searched for "loan" in our own code (`alvoraa_portal`, `alvoraa_goals`): 7 files hit. None holds a loan screen. The hits are the advance panel, branch scope, field rights, expense accounts, a test and a scale fixture. **No loan screen exists in our code.** Frappe HR hrms has Loan only in migration patches and the final-settlement helper (`full_and_final_statement_loan_utils.py`), which needs the missing Lending app (inferred).

Not checked: whether any manager-side screen approves an advance (searched `inbox_api.py` for "Employee Advance": no hit; Desk approval only is my inference); the DTC payslip/Excel path (the coordinator's note says DTC pays from the Salary Components and Workings report); the Desk Employee Advance form; any HR setting for loans.

**What this means for the design (inferred):**
- An advance is one lump sum. A loan needs a schedule. There is no EMI field, no limit and no policy object today.
- The old advance panel is a good starting shape (two boxes, one button), but it hides the limit and the repayment, which are the two things the employee needs to know.
- DTC deducts in Excel, not salary slips (coordinator's note, not re-checked by me). So a schedule that only lives in a salary slip would be invisible to DTC. The EMI list must be readable by HR and the employee without payroll. Flag for the PM and analyst.

## 3. How competitors do it

Evidence is from help pages read via search on 4 Dec 2026. No competitor trial account. No product screenshots were viewed, so these are **read**, not **seen**.

| Product | Request | Approval and changed amount | EMIs | Limit | Sources |
|---|---|---|---|---|---|
| **Keka** (read) | Employee applies on the portal; can edit or withdraw while pending; sees Pending / Approved / Declined | Approver clicks Approve and a window lets them change amount, interest rate, interest method and EMI start; can add a note | Admin sets a maximum number of EMIs per loan category | Limit set as a **percentage of annual salary or a fixed value, whichever is lower** | [loan categories and policies](https://help.keka.com/admin/managing-loan-categories-and-loan-policies), [requests and EMIs](https://help.keka.com/admin/managing-loan-requests-repayment-and-emis) |
| **greytHR** (read) | Salary > Loan and Advances > Apply Loan. Pick loan type, amount, tenure, EMI start month, remarks, attachment | Loan workflow with approvers. Whether the approver can change the amount: **not checked** | Employee picks tenure. A "Calculations" card shows monthly EMI, interest, total payable | After you pick a loan type, **Loan Limit, Max tenure and Interest rate fill in on the form**. How the limit is calculated: not found | [apply loan](https://www.greythr.com/help-ess-web/salary-activities/apply-loan-greythr-ess), [loan workflow](https://www.greythr.com/help-admin/workflows/setup-loan-workflow-policy/) |
| **Zoho Payroll / People** (read, thin) | Not confirmed for People | Not confirmed | EMI becomes a monthly deduction on the payslip, outside PF/ESI/TDS | Not found | [Zoho loans](https://zoho.com/in/payroll/help/employer/loans) |
| **RazorpayX Payroll** (read) | **Employer creates the loan.** No employee request described | None; employer disburses with an OTP | Employer sets interest, months and EMI start; a preview shows new EMI when tenure changes; skipped EMI can be spread | No maximum stated | [Razorpay loans](https://razorpay.com/docs/payroll/loans) |
| **Darwinbox** | **Not checked** | | | | |

Plain take (inferred from the above): Keka matches the founder's idea closest, including the "% of annual salary or fixed amount" limit and the approver changing the amount. greytHR is the best example of **showing the limit and the EMI before applying**. Razorpay is HR-side only.

## 4. The maximum-limit rule: how it could look

**Fact from competitors:** Keka lets the admin choose fixed or percentage, "whichever is lower" (read). greytHR shows "Loan Limit" on the employee's form (read).

Questions that change the design, with my temporary assumptions (all `[ASSUMPTION]`):

1. Is the limit fixed *or* percentage (one chosen), or both with the lower winning as Keka does? Assume: HR picks one mode; the other box is not shown.
2. Percentage of **annual** salary: which salary — gross, CTC, basic? Employees will ask. Assume: the setting names it in words on screen ("12% of your yearly gross pay"). Needs the analyst.
3. Does the limit shrink by what the person already owes? Assume: yes, the screen shows "Limit ₹X · already owed ₹Y · you can ask for up to ₹Z". Without this a second loan breaks the rule.
4. Can the limit differ by grade or branch? Not asked. Do not build it. Leave for the PM.
5. DTC staff on daily-rate or no salary on file: the percentage has no base. They must see an honest sentence, not ₹0 (matches the "Needs review" principle in `ux-learnings.md`).

How the employee sees the limit before applying (idea, not a design):

- On the first line of the form, before any box: "You can ask for up to ₹X." with a one-tap "How is this worked out?" in plain words (rule, salary used, amount already owed). This follows P10 (say the rule, never a figure payroll may not reproduce) and the "explain every number" rule.
- The amount box refuses numbers above the limit with the number in the message, and the button is never greyed with no reason.
- If no policy exists, no menu entry (hide what cannot be used), per "Hide what a person cannot use" and the existing `features.advance_request` pattern.

## 5. Persona ideas

Size: S = text/label, M = a new screen section, L = a new flow.

| Persona | Idea | Job it serves | Evidence | Size |
|---|---|---|---|---|
| **Employee on a phone (DTC, low literacy)** | One screen: limit line, amount, reason, then a live "You will pay ₹A a month for N months" line before Send. Words beside every number. Hindi later (not wired today: 585 users all `en`, per memory note) | Know what it costs me before I ask | greytHR Calculations card, Keka status; code: today's advance form shows neither (`requests.html:92-122`) | M |
| Employee | After approval, a plain list of EMIs with dates and the balance left, readable without payslip | Understand each deduction | Razorpay payslip breakdown (read); DTC has no slips (coordinator's note) | M |
| Employee | When the approver gives less than asked: show "You asked ₹X, approved ₹Y" with the approver's note, and the new EMI. No accept button needed unless the PM wants one | Not be surprised by pay | Keka approver note (read) | S |
| Employee | Withdraw while pending | Change my mind without HR | Keka (read) | S |
| **Line manager** | Approver card: amount asked, reason, limit, what the person already owes, tenure; one amount box prefilled with the request that cannot go above it; a note box. Approve / Decline | Decide in one action with the context | Keka Approve window (read); one-way rule: show repayment burden to the approver, never other pay details | M |
| Manager | Do not show the employee's whole salary on this card, only the limit and owed amount | Privacy | inferred, DPDP minimum-data rule | S |
| **HR Manager** | One loan-policy setting: on/off, limit mode (fixed or %), the base salary, number of EMIs. Preview line "A person on ₹X pay could ask up to ₹Y over N EMIs" | Configure once, no surprises | Keka policy page (read); our "preview from the engine's own function" checklist item | M |
| HR | A list of open loans with balance and next EMI, exportable for the Excel payroll DTC uses | Deduct correctly with no payroll slip | coordinator's DTC note; not checked in the report itself | M |
| HR | Warning when a month's total EMI + other deductions would take pay below a floor | Stop an unpayable month | inferred; legal limits on deductions **not checked**, ask counsel | M |
| **CXO / owner** | One number: money lent out, and EMIs due this month. Counted, no names. Small groups suppressed | Cash exposure | inferred; follows slice 012 small-group rule | S |

## 6. What not to copy

- **A "loan officer" workflow with credit scoring or guarantors.** Large lenders have it; our people want a salary advance repaid in a few months. Over-build (no-over-engineering rule).
- **Interest rate fields and interest methods** (Keka, greytHR, Razorpay) unless the founder says interest is charged. She did not mention it. Ask. Interest on a staff loan is also a tax matter (perquisite, Razorpay mentions it): **not checked**.
- **Silent approver edits.** Keka lets the approver change the terms; the employee must see the change and the note, not find it in a deduction.
- **Anything that ranks or shows who borrowed to colleagues or to their manager beyond the approval.** A loan is sensitive money data. Refusal in `product-context` §6 (view that lets a manager infer sensitive things about one person).
- **Razorpay's HR-only creation** as a replacement for employee requests. The founder asked for employee-first.

## 7. Questions for the PM and the founder

1. Is interest charged? (changes fields, tax, and the EMI maths)
2. Salary base for the percentage: gross, basic or CTC? (⚠ DECISION — owner: founder / `hrms-business-analyst`)
3. Who approves: line manager, HR, or both? Is there a second approver above a size?
4. May a person hold two loans? Does the limit shrink by what is owed?
5. What happens on exit? Frappe HR's final settlement reads loans, but needs the missing Lending app (inferred). Legal rule on recovering the balance from final pay: **not checked**; ⚠ COMPLIANCE, owner counsel.
6. Frappe-first rung (for the PM, not mine): the Lending app is absent, so a real loan with a schedule would be new code or a new app. Employee Advance can be reused only if an EMI table is added. Say which rung and why cheaper rungs fail in the brief.

## 8. Subtract pass

Removed from this scan: a Darwinbox row (not checked, so left as "not checked" rather than guessed), any idea about a loan calculator page, a CXO dashboard tile beyond one number, and a Hindi copy deck. Nothing removed from the evidence tables.
