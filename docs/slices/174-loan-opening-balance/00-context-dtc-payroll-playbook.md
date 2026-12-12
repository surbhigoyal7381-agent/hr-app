# DTC Payroll Playbook: loans, advances, loss recovery and incentives in Alvora

> **Who this is for:** DTC's payroll team (people who run salary slips, not developers).
> **What you need before you start:**
> - You can open Alvora's back office (the "Desk") and create Salary Component, Additional Salary and Data Import records. If a menu is missing, ask your system administrator. *(Not checked: which DTC roles hold these rights.)*
> - Every employee in the file already has a submitted Salary Structure Assignment and is Active. Alvora refuses a deduction without one.
> - Your old books: for every running item, the employee, the monthly amount, how many months are left, and the balance.
> - A fixed **cut-over month**: the first month whose salary slips Alvora will make. This playbook uses **January 2027** as the example. Use your real month.
> - All names in the examples (Ravi Kumar, DTC-0001 and the rest) are made up. Use the Employee ID exactly as Alvora shows it. *(Real IDs at DTC look like HR-EMP-00412.)*

**Read this first, in bold: Alvora cannot yet take in a loan that is already half repaid as a "loan".** It can only take it in as a plain monthly salary deduction. The deduction reaches the slip and the employee sees it on the payslip. But the loan screen, "You still owe", and the "one loan at a time" rule do not know about it. Section 7 lists every gap and the workaround. Nothing in this playbook promises more than the product does.

---

## 1. One-page summary

| # | Case | How you enter it | Component | Import file | What the next payroll does |
|---|---|---|---|---|---|
| A | **Old loan, EMIs left** (Ravi: 5 of 10 EMIs paid, 5 left) | One recurring Additional Salary, first Alvora month to last EMI month | Loan EMI | Template 1 | Slip shows Loan EMI 5,500 each month, then stops by itself |
| B | **Old advance, part recovered** (Sunita: 7,000 left) | One-time Additional Salary in the cut-over month (or recurring, if spread) | Advance Recovery | Template 1 | Slip shows Advance Recovery 7,000 once |
| C | **Loss recovery, spread over months** (Mohan: 6,000 left) | One recurring Additional Salary | Loss Recovery | Template 1 | Slip shows Loss Recovery 1,500 for 4 months |
| D | **Recurring incentive** (Anita: 2,000 a month to June) | One recurring Additional Salary | Incentive | Template 1 | Slip shows Incentive 2,000 each month to June |
| E | **One-time incentive** (Dinesh: 7,500) | One non-recurring Additional Salary | Incentive | Template 1 | Slip shows Incentive 7,500 in that month only |
| F | **New advance from now on** (Meera) | Employee asks in the portal; Management approves; HR creates deduction | Advance Recovery | none (entered in Alvora) | Deduction in the month HR chose |
| G | **New loan from now on** (Vikas) | Same flow, plus documents | Loan EMI | none | EMI each month for the approved months |
| H | **Skipped month, early payoff, EMI change, leaver** | Section 5 | Loan EMI | one-off rows | See section 5 |

---

## 2. One-time setup: the salary components

A **Salary Component** is a named line on a salary slip. Alvora makes two for you. You make two more by hand.

| Component | Type | Depends on Payment Days | Statistical Component | Do Not Include in Total | Who makes it |
|---|---|---|---|---|---|
| **Advance Recovery** (abbr ADVREC) | Deduction | **Off** | Off | Off | Alvora, automatically on update |
| **Loan EMI** (abbr LNEMI) | Deduction | **Off** | Off | Off | Alvora, automatically on update |
| **Loss Recovery** | Deduction | **Off** | Off | Off | You (recommended name) |
| **Incentive** | Earning | **Off** | Off | Off | You (recommended name) |

**Why each setting:**
- **Depends on Payment Days = Off.** When it is on, Frappe cuts the amount by the days the person was absent. An EMI of 5,500 would become 4,400 for someone absent six days, and the loan would never close on time. Alvora refuses to make a deduction if its two components have this on. *(Read: `component_problem` in `advance_loans.py`.)*
- **Statistical = Off, Do Not Include in Total = Off.** Both would show the line but leave it out of the total, so the money would not come off pay. *(Meaning of the two fields read from the Salary Component definition; the effect on totals is standard Frappe behaviour, not tested here.)*
- **Do not put these components in any Salary Structure.** They arrive only through Additional Salary rows. Alvora's own design says the same for the two it makes.
- **Check the two Alvora components once.** Open Loan EMI and Advance Recovery. If someone at DTC made a component with the same name earlier, Alvora leaves it alone and HR's "Create deduction" will refuse until Depends on Payment Days is Off.
- **Incentive, tax:** a new Earning component starts with "Is Tax Applicable" ticked. Ask your accountant whether DTC's incentives are taxable and set it once. *(Not checked: DTC's tax treatment.)*
- **Accounts:** if DTC makes the payroll journal entry from Payroll Entry, each component needs an Account row for the company, or Payroll Entry stops with "Please set account in Salary Component". *(Read in `payroll_entry.py`. Not checked: whether DTC makes the journal this way, or what accounts it uses. Ask your accountant.)*

Make Loss Recovery and Incentive: type "Salary Component" in the search bar, choose New, fill the table above, Save.

---

## 3. Importing what is already running (the cut-over)

### 3.1 The rule for every case
For each running item, work out two numbers **from your old books, as at the end of the month before the cut-over**:
1. **The monthly amount** (EMI, recovery, incentive).
2. **How many months are left** (so you know the last month).

Alvora does not recalculate old loans. It deducts exactly the monthly amount you give it, for the months you give it. Old interest stays as your books have it.

**Balance check you do on paper:** balance = monthly amount × months left. If that does not equal your old books, fix the file, not Alvora.

### 3.2 Template 1: Additional Salary (used for cases A to E)
Use Frappe's standard Data Import (search "Data Import", Import Type "Insert New Records", **tick "Submit After Import"**). Download Frappe's own template from that screen and keep its column names. The columns below are the ones this playbook uses; names read from the Additional Salary definition. *(Data Import's options read from a Frappe copy on this Mac, not DTC's. Check the same two choices on DTC's screen.)*

| Column | Example (case A) | Notes |
|---|---|---|
| Employee | DTC-0001 | Employee ID exactly as in Alvora. Employee must be Active. |
| Salary Component | Loan EMI | Spelled exactly as the component. |
| Amount | 5500 | The **monthly** amount for a recurring row; the whole amount for a one-time row. |
| Is Recurring | 1 | 1 = same amount every month between From and To. 0 = once. |
| From Date | 2027-01-01 | Recurring only. First day of the first Alvora month. Not before the joining date. |
| To Date | 2027-05-31 | Recurring only. **Last day of the last month.** Not after the relieving date. A slip counts the row only if To Date is on or after the slip's end date. |
| Payroll Date | *(empty)* | One-time only: any date inside the salary month, e.g. 2027-01-31. Leave empty on recurring rows. |
| Company | *(DTC's company name as in Alvora)* | Required. |
| Currency | INR | Required. |
| Overwrite Salary Structure Amount | 0 | **Type 0 on every row.** The standard default is 1. |

Date format: use the format Frappe's template shows. *(Not checked: DTC's date format.)*

### 3.3 Worked examples

**A. Old loan with EMIs left.** Ravi Kumar, DTC-0001. Loan ₹50,000, 12% a year flat, 10 months, EMI ₹5,500 (flat: (50,000 + 5,000 interest) ÷ 10; your old books give the EMI, do not recalculate). He started in August 2026. August to December (5 EMIs) were taken outside Alvora. 5 are left. Balance = 5 × 5,500 = **₹27,500**.

| Employee | Salary Component | Amount | Is Recurring | From Date | To Date | Payroll Date | Overwrite… |
|---|---|---|---|---|---|---|---|
| DTC-0001 | Loan EMI | 5500 | 1 | 2027-01-01 | 2027-05-31 | | 0 |

Next payroll: January slip shows **Loan EMI 5,500**. The same amount shows in the "Other deductions" column of the Salary Components and Workings report. The last deduction is May 2027; June has none.

**B. Old advance, part recovered.** Sunita Devi, DTC-0002. Advance ₹12,000 on 20 Nov 2026. ₹5,000 was taken in December. **₹7,000** left.

| Employee | Salary Component | Amount | Is Recurring | From Date | To Date | Payroll Date | Overwrite… |
|---|---|---|---|---|---|---|---|
| DTC-0002 | Advance Recovery | 7000 | 0 | | | 2027-01-31 | 0 |

If management agrees to spread it: Amount 3500, Is Recurring 1, From 2027-01-01, To 2027-02-28.

**C. Loss recovery spread over months.** Mohan Lal, DTC-0003. Stock shortage ₹9,000. ₹1,500 recovered in each of November and December. **₹6,000** left, ₹1,500 a month for 4 months.

| Employee | Salary Component | Amount | Is Recurring | From Date | To Date | Payroll Date | Overwrite… |
|---|---|---|---|---|---|---|---|
| DTC-0003 | Loss Recovery | 1500 | 1 | 2027-01-01 | 2027-04-30 | | 0 |

If the balance does not divide evenly (₹7,000 over 3 months): recurring row 2,333 for Jan to Mar, plus a one-time row of ₹1 dated 2027-03-31. Two rows for one person and month are allowed; the slip adds them.

**D. Recurring incentive.** Anita Rao, DTC-0004. Fixed ₹2,000 a month by contract, January to June 2027.

| Employee | Salary Component | Amount | Is Recurring | From Date | To Date | Payroll Date | Overwrite… |
|---|---|---|---|---|---|---|---|
| DTC-0004 | Incentive | 2000 | 1 | 2027-01-01 | 2027-06-30 | | 0 |

**E. One-time incentive this month.** Dinesh Singh, DTC-0005. Festival incentive ₹7,500 in January.

| Employee | Salary Component | Amount | Is Recurring | From Date | To Date | Payroll Date | Overwrite… |
|---|---|---|---|---|---|---|---|
| DTC-0005 | Incentive | 7500 | 0 | | | 2027-01-31 | 0 |

Use Additional Salary for incentives, not the separate "Employee Incentive" form. That form only makes one Additional Salary behind the scenes, has no recurring option, and is not set to allow Data Import in the standard definition.

### 3.4 Rules that stop an import
- **Two recurring rows of the same component for one person cannot overlap in dates.** Alvora/Frappe refuses the second. So one person can have only one running Loan EMI, and two overlapping loss recoveries need two different components or back-to-back dates.
- From Date before joining date, To Date after relieving date, a missing Salary Structure Assignment, an Inactive employee, or a negative amount: the row is refused.
- A row left as **Draft** does nothing. Only Submitted rows reach a slip.

### 3.5 Keep a register outside Alvora (see gap G1)
Until the product holds opening balances, keep this sheet. It is the only place that shows "balance today" for imported items.

| Column | Example |
|---|---|
| Employee ID / name | DTC-0001 / Ravi Kumar |
| Item | Loan |
| Original amount, date given | 50,000, 01 Aug 2026 |
| Monthly amount | 5,500 |
| Paid before Alvora | 5 |
| Left at cut-over | 5 |
| Balance at cut-over | 27,500 |
| First / last Alvora month | Jan 2027 / May 2027 |
| Additional Salary ID (after import) | HR-ADS-27-01-00001 *(made-up)* |
| Employee signed the balance? | Yes, 28 Dec 2026 |

Get the employee's signature on the opening balance before the first deduction. *(Recommendation, not a verified legal requirement. Whether deductions need written consent is a question for counsel.)*

### 3.6 Opening balance in the accounts
The import above moves **salary deductions**, not the old ledger balance. If the loan or advance sits in an employee receivable account in the books, your accountant decides whether it is brought in by an opening journal entry. *(Not checked; accountant's call.)*

---

## 4. New items from now on (entered in Alvora itself)

### 4.1 New advance (policy: up to 30% of the month's salary, no interest, one a month)
Meera Joshi, DTC-0006. Salary base ₹20,000, so her limit is ₹6,000.

1. **Employee:** in the portal, menu **Request Advance** (the page title becomes "Request an advance or a loan" when the company offers loans). Choose **Advance**, pick a reason, enter 5000, **Send to Management**. Over the limit is refused on screen with the room left.
2. **Loan Approver** (at DTC, per the status file: Vaneet Garg, CFO; role given by Surbhi, not checked by me): opens the request in the Desk and **Submits** it. They may lower the amount, never raise it. They cannot approve their own.
3. **Employee:** opens the request in the portal and presses **Accept** (or "Not accepting this"). **Until she accepts, HR can do nothing, and Alvora refuses any Payment Entry.** An unanswered request closes as "Not accepted" after 7 days (the company's number; empty means 7).
4. **HR:** records the bank transfer as a Payment Entry (button **Create > Payment**). *(DTC's stated way, 9 Dec.)*
5. **HR:** on the request, menu **HR > Create deduction**. Type the first salary month as YYYY-MM (it opens on next month, e.g. 2027-02). This makes one Additional Salary: component **Advance Recovery**, amount ₹5,000, linked to the request.

**Heads-up:** DTC's policy says the advance is deducted from the **same** month. Alvora opens on **next** month. HR may type this month, but if that month's slip is already submitted, Alvora warns that nothing will come off. *(Open decision with Surbhi.)*

### 4.2 New loan (policy: 12% a year, EMIs, documents first, one loan at a time)
Vikas Patel, DTC-0007. Loan ₹30,000, 6 months, 12% **flat** (the method is a company setting, still to be confirmed by DTC; "Reducing balance" would give a different EMI).
EMI = (30,000 + 30,000 × 12% × 6/12) ÷ 6 = **₹5,300**. Total ₹31,800 (interest ₹1,800).

Steps 1 to 3 as above (the employee picks **Loan** and months, 2 to the company maximum). Then:
4. **HR:** menu **HR > Documents received** (cheques and bond), if the company named documents. Without it, Alvora refuses payment and the deduction.
5. **HR:** Payment Entry (**Create > Payment**).
6. **HR:** **HR > Create deduction**, first month e.g. 2027-02. This makes **one recurring Additional Salary**, Loan EMI ₹5,300, from 1 Feb 2027 to 31 Jul 2027.
7. When the last EMI month is over, HR presses **HR > Documents returned**.

The EMI, rate and method are fixed at approval. A later change in company settings or in the salary does not move an approved loan.

---

## 5. The monthly cycle

### 5.1 Before you make the slips
- Every new Additional Salary for the month is **Submitted** (not Draft).
- New advances: the HR "Create deduction" step is done for everyone who has accepted.
- **Make the deductions before the slips.** If a slip was drafted before the deduction, Alvora blocks its submit with "This slip does not match the report... Save this slip again". Save the slip again, then submit. *(Code: SLIP-REPORT-MISMATCH.)* This check covers **only** Loan EMI and Advance Recovery.

### 5.2 After you make the slips
For each person with an item, open the slip and check the line and the amount against your register. Then open the **Salary Components and Workings** report for the month: its **Other deductions** column must equal the Loan EMI + Advance Recovery lines on the slips. Net in the report takes them off.

**Warning (gap G4):** that report does **not** count Incentive or Loss Recovery. Its Incentive column is always 0, and its Net ignores both. The slip is right; the report is not. Until that is fixed, pay from the slip, not from the report, for anyone with an incentive or a loss recovery.

### 5.3 Special months

| Situation | What to do | Example |
|---|---|---|
| **Skipped month** (no slip, or salary zero, EMI not taken) | The loan screen still counts the month as paid (it counts a month as paid when the month is over, not when a slip is submitted). Add a **one-time Loan EMI row** dated in the month after the last EMI to recover the missed EMI. Record it in the register. | Vikas's March EMI 5,300 was missed. Add Additional Salary: Loan EMI, 5300, not recurring, Payroll Date 2027-08-31. |
| **Early full repayment** | 1) Record the money received as a Payment Entry against the advance (type Receive; Alvora allows this). 2) Stop the deduction: open the Additional Salary and tick **Disabled**, **before** next month's slips are made. 3) If a draft slip for that month already exists, delete it and make it again. Saving the draft again does **not** remove the line. | Ravi pays ₹22,000 after the January slip (4 EMIs left). Disable his row in January, before February slips. |
| **EMI change** | The amount cannot be edited after Submit. Disable the old row (same rule as above), make a **new recurring row** from the next month for the new amount and the months left. Update the register. | Ravi owes 22,000 after January. He asks for 8 months: 22,000 ÷ 8 = 2,750. New row: Loan EMI, 2750, Is Recurring, 2027-02-01 to 2027-09-30. |
| **Leaver** | See below. | Sunil Verma, DTC-0008, last day 31 Mar 2027. |

**Leaver, full and final.** Sunil took a loan of ₹30,000 for 6 months, EMI ₹5,300, and has had 3 EMIs. He leaves on 31 Mar 2027 and the 3rd EMI is on his March slip.
1. After his last slip, balance = 3 × 5,300 = **₹15,900**. Whether the future interest in those EMIs is still charged is a management call. *(Policy says "the balance is deducted"; not stated.)*
2. In the **Full and Final Statement**, Alvora lists the loan on its own at ₹30,000 (it takes the amount paid out minus what was "returned", and a loan deduction is never marked as returned). **Change that line's amount to 15,900.** The receivables lines can be edited by hand.
3. Tick **Disabled** on his Loan EMI row, before any further slip is made.
4. If the balance is more than his final settlement, the policy says the security cheques are used. That is outside Alvora.
5. After he is marked Left, Alvora refuses "Documents received" and "Create deduction" for him.

Do **not** try to change the To Date of a submitted row. The standard form does not allow it; only **Disabled** can change.

---

## 6. What people see

**Employee, in the portal:**
- **Payslip:** one line per non-zero component, by its name: Loan EMI, Advance Recovery, Loss Recovery, Incentive. This works for imported items too.
- **Request Advance page, only for items made through Alvora's request flow** (section 4): the request's status; for a loan, "N of M paid", "Still to pay back ₹X. As on <date>", the month of the last EMI, and the table of months; whether the documents are held or returned. They also see their own advance limit.
- **Imported items do not appear on that page** (gap G1).

**Management and HR:**
- **Loan Approver:** the requests of their company, in the Desk, with Submit. *(The Approvals page and the approver's bell are not built yet; "pieces 3 and 6 wait for slice 100" in the slice notes.)*
- **HR Manager:** each request and its HR menu; each Additional Salary (stock list); the slips.
- **Report:** Salary Components and Workings, Other deductions column (loans and advances only).
- The stock "Employee Advance Summary" report is closed to everyone except the Administrator, on purpose. *(From the build notes.)*
- **There is no screen for "all loans and balances today"** (gap G3). Use your register.

---

## 7. Gaps: what Alvora does not do yet, and the workaround

| # | The product cannot... | Evidence | Manual workaround |
|---|---|---|---|
| **G1** | Take an old, half-repaid loan as a loan with an opening balance. | The spec says "nothing to backfill". The loan page, the "one open loan" rule and the "advance while a loan is open" rule read only requests made through the flow. | Import as an Additional Salary (section 3). Keep the register. HR must not approve a new loan for someone whose old loan is still running; Frappe also refuses a second overlapping Loan EMI row. |
| **G2** | Import old advances or loans as Employee Advance records. | `_born_clean`: a new request needs a Type, the decision fields must be empty, and the limit and open-loan rules run. | Do not import them as Employee Advance. |
| **G3** | Show HR or management a list of all loans with balance today. "Balance today" and the exit steps are marked not built. | `04-test-report.md` line 214 | The register sheet. |
| **G4** | Count Incentive and Loss Recovery in the Salary Components and Workings report. | The report feeds only the two loan components; the monthly summary is never given an incentive. The slip carries both. | Pay from the slip. List Additional Salary rows for those components each month and compare by hand. |
| **G5** | Change the amount or dates of a submitted deduction, or end it early. | Only the Disabled field may change after submit. A System Manager can cancel, but a cancelled loan deduction cannot be amended. | Disable (before slips are drafted) and make a new row. The slice spec's wording "set the To date" does not work in the standard form. |
| **G6** | Show the right balance in the Full and Final Statement. | The statement uses amount paid minus returned, and a loan deduction is not linked as returned. | Type the balance by hand (section 5.3). |
| **G7** | Know a month was skipped, or that a row was disabled. | The loan page counts months by calendar and does not read Disabled. | Catch-up row; register. |
| **G8** | Approve or limit loss recoveries and incentives. No approval step, no show-cause, no check that total deductions stay under a legal cap. | Additional Salary has no such step; HR Manager and HR User can create and submit it. | A signed note per employee kept with the register. Ask counsel about loss recovery and any deduction cap. *(Not a legal opinion.)* |
| **G9** | Follow the policy's "same month" advance recovery by default. | Create deduction opens on next month. | HR types this month in "Create deduction". |
| **G10** | Cancel a deduction without a System Manager. | HR Manager has no Cancel right on Additional Salary in the standard definition. *(Not checked: DTC's own rights.)* | Ask the system administrator. |
| **G11** | Hold DTC's loan policy numbers until someone enters them. | Interest method, max months, advances a month and "advance while loan open" are Company settings only a System Manager changes; Surbhi's 11 Dec note says they are still open. | Do not start new loans until they are set. |

---

## 8. Reconciliation checklist

**Before import**
- [ ] Register filled for every running item; balance = monthly amount × months left; ties to old books.
- [ ] Every employee Active, with a Salary Structure Assignment dated on or before the first deduction.
- [ ] Components set as in section 2. Loan EMI and Advance Recovery checked once.
- [ ] Imported on a small test file of 3 rows first.

**After import, before slips**
- [ ] Count of Submitted Additional Salary rows for the four components = rows in the register.
- [ ] Sum of Amount by component = register total for the first month.
- [ ] Nothing left as Draft.

**After the first slips**
- [ ] Each employee's slip line equals the register.
- [ ] Report Other deductions = Loan EMI + Advance Recovery on the slips. Incentive and Loss Recovery checked by hand.
- [ ] Register updated: "left" down by one.

**Each month**
- [ ] New requests all have Create deduction done.
- [ ] Rows ending this month: last EMI taken, documents returned (loans), register closed.

---

## 9. Common mistakes

| Mistake | What happens | Fix |
|---|---|---|
| Re-importing the same file | Recurring rows: second one refused (overlap). **One-time rows are added again; the slip sums them and nobody is warned.** | Check the list before importing; never re-run a file that partly worked. |
| Leaving Overwrite Salary Structure Amount empty | The default is 1. | Type 0. |
| Draft rows | Do nothing at payroll. | Tick Submit After Import. |
| Depends on Payment Days left on | The EMI shrinks with absence. | Section 2. |
| Deduction made after the slip was drafted | Slip submit is blocked (loan components) or the line is missing (others). | Save the slip again. |
| Tick Disabled after a draft slip exists | The line stays on that draft; saving again does not remove it. | Delete the draft slip and make it again. |
| To Date before the slip end | The row is not counted for that month. | To Date = last day of the last month. |
| Second Loan EMI row overlapping the first | Refused. | Disable the old one first. |
| Using the report to pay when an incentive or loss recovery exists | Net is wrong. | Pay from the slip (G4). |

---

## 10. FAQ

**Can an employee see a loan I imported?** Only as a line on the payslip. Not on the loan page (G1).

**Does the EMI change if his salary changes?** No. An approved loan keeps its EMI.

**Does an absence reduce the EMI?** Not if Depends on Payment Days is Off.

**Can I enter a deduction for someone who has left?** Alvora refuses a To Date or Payroll Date after the relieving date, and refuses an employee whose status is Inactive. *(Not checked: whether a status of Left is refused by the standard check; it tests for Inactive only.)*

**Can I fix a wrong amount?** Not by editing. Disable the row (before slips) or ask a System Manager to cancel it, then make a new one.

**Who approves a loan?** The Loan Approver, not HR. HR cannot approve and cannot act until the employee accepts.

**What if the employee says "not accepting this"?** Nothing is paid or deducted. The request closes.

**Is the loss-recovery deduction lawful for DTC?** I cannot say. Ask counsel.

---

*Read from the code on origin/dev, commit b332a1858 (11 Dec 2026), in a read-only copy. The slice notes (`03-implementation-notes.md`, `04-test-report.md`) were read from that same copy; the shared checkout does not hold them. Not checked on DTC's live site: component settings, Custom permissions, the Company policy values, and whether Vaneet Garg holds the Loan Approver role.*
