---
slice: 095-employee-loans
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-07
status: draft
inputs: [01-product-brief.md (Revisions 4, 3, 2, 1), 00-client-policy-2026-12-07.md, 00-STATUS.md]
---

# 095 Advances and loans - UX design v8 (v7 plus the security review: decline-only when the limit has dropped; HR Manager only)

**Risk tier 1** (pay and money). Mode: design. Approved scope: Revision 4 over 3, 2 and 1 of the brief (Surbhi, 7 Dec 2026).
**Prototype v5 (current)** is `docs/slices/095-employee-loans/prototype-v5/` (copy in `/Users/mac/hrlocal-data/prototypes/095-employee-loans/prototype-v5/`; not published, no Artifact tool). v4 and v3 are kept untouched. **Prototype v4** was `docs/slices/095-employee-loans/prototype-v4/` (index.html + app.js; copy in `/Users/mac/hrlocal-data/prototypes/095-employee-loans/prototype-v4/`). Not published (no Artifact tool). **Prototype v3** (kept untouched, two files): `docs/slices/095-employee-loans/prototype-v3/index.html` + `app.js`. A copy is in `/Users/mac/hrlocal-data/prototypes/095-employee-loans/prototype-v3/`. **Not published: I have no Artifact tool in this run. The session that ran me must publish it and give Surbhi the link.** Every name and figure in it is made up and tagged Sample.
The 4 Dec design (custom Employee Loan record, owner as approver, interest-free) is superseded. Its full text is kept in `01b-ux-design-4dec-superseded.md`. What I reused from it is in section 9.

## 0. Bad news first, and what I read

1. **The drawn screens are not seen on a running portal.** I read code only: `templates/includes/ess/parts/requests.html` lines 92-122 (the Request Advance panel today), `public/js/ess/portal.js` lines 14110-14123 (its history list), `hr_api.py` lines 2967-2982 (`submit_advance_request`: takes only purpose and amount, no checks), `payroll_slip.py` lines 387-440 (`check_grooming_before_submit`, the model for the slip refusal), `design_system.html` tokens. For the Desk form I read a copy of hrms `employee_advance.js` in the worktree `.claude/worktrees/088-notice-scope` (not the shared checkout, which has no hrms): it has **Create > Payment** and **Create > Deduction from Salary** buttons. No login, no tenant, no screenshot. All of this is **proven from code**, none of it from a screen.
2. **Today the employee's request has no reason list, no limit, no status page.** The panel has a free-text Purpose and an Amount, and a "Previous Advances" list (proven, files above). The portal's history row shows a badge and a purpose only. A loan needs a detail page for a row. That detail page is new.
3. **A recurring deduction has one amount.** So the "last EMI takes the difference" rule of the 4 Dec design cannot work: one recurring Additional Salary row cannot pay ₹5,176 five times and ₹5,177 once (brief Revision 1 row 5). I drew a fixed EMI, rounded to whole rupees, and the total as EMI x months (ruling in D6 below).
4. **Desk screens are drawn in portal colours.** Frappe's own form frame will look different. What is drawn and must be built as drawn: the fields, the words, their order and the buttons. I have said this in the banner on every Desk screen.

## 1. Frame

**Who, when, where.** Ramesh Kumar (Sample), a shop-floor employee on a phone, short of money after an emergency, wants to know how much he can ask for and what it costs each month, and to see the answer without calling HR. Then management decides in the back office, HR collects documents and pays, and payroll deducts. The slip and the report agree.
**Personas served:** Employee (phone first), Loan Approver (Desk), HR Manager (Desk). **Left out on purpose:** line manager (sees nothing: the one-way rule and privacy), CXO (no tile in this slice).
**What changes for the three:** *Employee* gains a limit, a cost, a status and a balance, and loses the free-text reason. *HR Manager* gets one ordered checklist per advance or loan instead of remembering the steps, and one company section for the policy numbers. *CXO* sees nothing new. If the CXO is a Management user they become an approver.
**One-way rule check:** nothing hides a number from the employee to help management. The approver sees "within / over the limit" and never pay; the employee sees their own limit and every figure that touches their pay, with a "How is it worked out?" one tap away.

## 2. Reuse (cost ladder, no new component)

| Piece | Rung | What I reused |
|---|---|---|
| Employee request | 3, extend the existing panel | The Request Advance panel (`panel-adv-req`): card, form fields, `form-err`, `send-fail`, "Previous Advances" list. New: two choice cards, a reason pick-list, a months box, a live cost line, a detail page per request. |
| Approver | 3 | The standard Employee Advance form and list in Desk. New: a "Checks" card, an editable Months, **Approve** and **Decline** buttons (a small form script; Frappe's own button says "Submit"). |
| HR | 3 | The same form. New: a five-step checklist card, two ticks, one **Create deduction** button with a preview. |
| Settings | 3 | One section on the Company form. Nine fields, one example line. |
| Slip refusal | 4 | The same pattern as `check_grooming_before_submit`: a message from `frappe.throw` with an action. |

**Entry point, no new menu line:** the Pay menu item stays where "Request Advance" is. **Its label is "Advance or loan" at a company that offers loans (maximum months of 2 or more), and "Request Advance" where it does not.** No greyed item. Where loans are not offered the page shows the advance form straight away, with no choice cards.

## 3. Findings (page by page)

| ID | Impact | Kind | Size | Sev. | Finding (evidence: code, not a screen) |
|---|---|---|---|---|---|
| EA1 | High | Fix | M | P2 | The form sends any amount with a free-text reason. No limit, no cost, no policy shown (`hr_api.py` 2967). |
| EA2 | High | New | S | P2 | The employee must see the limit **before** typing, and the refusal must give the same number. One server function for both (checklist: hint and refusal must agree). |
| EA3 | High | New | M | P1 if missed | A loan page must show the monthly cost and total repayable before Send. Interest at 12% charged in an emergency needs the plain total (brief, psychology table). |
| EA4 | High | New | S | P2 | "2 of 6 paid" and "Balance today" must say how they are counted (D3). |
| EA5 | Medium | Keep | S | - | The panel's `send-fail` pattern and the "Previous Advances" list stay. |
| AP1 | High | New | S | P2 | The approver must never see pay. "Within / over the company limit" is a word, not a number (SEC-5 worry in 01c). |
| AP2 | High | New | S | P2 | A Decline needs a note, or the employee gets silence. Note is required and the employee reads it. |
| HR1 | High | New | M | P1 if missed | Order of work (documents, pay, deduction) is the policy. A checklist that shows only the step that can be done now stops a wrong order without a refusal. |
| HR2 | High | New | S | P2 | Stopping a loan early or at exit has a known trap: "Disabled" does not clear a saved slip (brief Revision 2 Q2, item 5). The words are on the form, one tap away. |
| PY1 | High | New | S | P1 if missed | A slip that disagrees with the report is refused at submit. The message must say what differs and the one fix. |
| ST1 | High | New | M | P2 | Nine policy numbers change what people are paid. The form must show what they mean in rupees (checklist, slice 091). One example line. |

## 4. The employee (portal, phone first). Prototype: Who = Employee

### 4.1 Flow

Open "Advance or loan" > choose **Advance** or **Loan** > reason > amount > (loan: months) > read the live line > **Send to Management** > the request appears under "Your requests" > tap it to follow it: waiting, declined (with note), approved, repaying.

**One page, no wizard.** The choice cards and the form share one phone page. Two minutes on a phone: 3 fields for an advance, 4 for a loan.

### 4.2 Screens and exact words

All buttons are right-aligned, one line, 44 px high (Surbhi's rule: compact right-aligned actions). Field text 16 px. Words sit with every chip (colour is never the only signal).

| Screen (prototype name) | Words |
|---|---|
| **Start** (Advance or loan: start) | Title "Advance or loan". Line "Ask the company for money in an emergency. Management decides." Card "What do you need?" Choice 1 **Advance**: "Up to ₹6,000 this month. Taken in one go from this month's salary. No interest." Choice 2 **Loan**: "Pay it back over 2 to 12 months. 12% a year interest. You give security documents first." The ₹6,000, the 12, the 12% and "No interest" come from the company's settings. |
| **Advance form** | "Reason" (list) with the line "Management and HR can read this. Your manager cannot." "Amount (₹)". Under it, before typing: "Your limit this month: ₹6,000 (30% of your monthly pay). Type an amount." After a valid amount: "**You ask for ₹5,000.** It is taken from your December 2026 salary, in one go. No interest. On your salary slip it shows as "Advance Recovery"." Buttons: **Cancel**, **Send to Management**. |
| **Loan form** | Same, plus "Months to pay back (2 to 12)". Live line: "**If approved as asked: ₹5,300 a month for 6 months.** The first one comes off your January 2027 salary. You pay back ₹31,800 in all: ₹30,000 plus ₹1,800 interest (12% a year)." Under it, "How is ₹5,300 worked out?" opens the working (4.4). Then a box: "**Before the money is paid**, you give HR: security cheques and signed bond. They are returned when the loan is fully paid." and a closed line "What happens if I leave the company?" (⚠ D5). |
| **Over the limit** (refusal on send, and live as you type) | "₹8,000 is over your limit of ₹6,000. Ask for ₹6,000 or less." The live line and the server refusal use one function, so the numbers cannot differ. Focus moves to the amount. |
| **Months out of range** | "Loans run for 2 to 12 months. Choose a number from 2 to 12." |
| **Reason missing** | "Choose a reason from the list." (If the company leaves the list blank, the box is free text and the words are "Say in a few words why you need it.") |
| **Already asked this month** | The Advance choice is **not a button**. It is a dashed card with the chip "Not available" and: "**Not available this month.** You asked for an advance on 3 Dec 2026. The company allows 1 a month. You can ask again from 1 Jan 2027." |
| **Advance while a loan is open (if the company says no)** | "**Not available while you have an open loan.** You still owe ₹21,200. The last EMI is in Jun 2027." |
| **Open loan** | The Loan choice is a dashed card: "**Not available: you already have an open loan.** The company allows 1 at a time. You still owe ₹21,200. The last EMI is in Jun 2027." Button **See your loan**. A request still waiting counts as the open loan. |
| **No salary on file** | The Advance choice: "**We cannot work out your limit yet.** Your salary details are not on file. Nothing is wrong with your account. HR needs to add them first." Button **Copy a message for HR**, then "Copied. Send it to HR: "My advance limit cannot be worked out. Please add my salary details."" The loan stays open to them (a loan has no pay limit). |
| **No approver named** | The whole panel: "**You cannot send a request right now.** The company has not named anyone to approve advances and loans, so a request would wait with nobody to decide it. This is not about you. Please ask HR." Button **Copy a message for HR**. (⚠ D8.) |
| **Connection dropped** | Red strip at the top, with the form still filled: "**Not sent.** Your connection dropped. What you typed is still on this screen. It may have gone through, so check "Your requests" before you send again." Buttons **Check your requests**, **Try again**. Nothing is saved on the phone (shared handsets). |
| **Request: waiting** | "Loan ₹30,000 [Waiting for approval]". "You asked on 8 Dec 2026. If approved as asked: ₹5,300 a month for 6 months. You pay back ₹31,800 in all." Three steps: Sent, Management decides ("For a loan they may change the number of months, and the page will say so."), HR asks for documents and pays. "You will see the answer on this page. You will get a notice when it arrives." |
| **Request: declined** | "Loan ₹30,000 [Declined]". "You asked for ₹30,000 on 8 Dec 2026. Anil Mehta declined it on 9 Dec 2026." Box "**Note from Anil Mehta:** ..." "Nothing will be taken from your salary. You can ask again whenever you want." Button **Ask again**. |
| **Loan: approved with a lower amount (v4)** | "Loan ₹25,000 [Approved]". "**You asked for ₹30,000. Anil Mehta approved ₹25,000.** That makes your EMI **₹4,417 a month** for 6 months. You pay back ₹26,502 in all. If you do not want it on these terms, tell HR before the money is paid." Months-changed twin (kept from v3): "**You asked for 6 months. Anil Mehta approved 8 months.** ... EMI ₹4,050 ..." (the prototype has both screens). If both change, the box names both in one sentence each.
| **Loan: approved, then** |  Then four lines: Approved, **Next: give HR your security cheques and signed bond**, HR pays by bank transfer, your EMI starts with your January 2027 salary. |
| **Loan: approved and repaying** | "[Repaying]". Big: "**₹5,300 a month**". Bar plus words "**2 of 6 paid.** Still to pay back: **₹21,200**. As on 10 Mar 2027." Table, every row with its own verb: "Jan 2027 · ₹5,300 · Taken from your salary" / "Mar 2027 · ₹5,300 · Due this month" / "Apr 2027 · ₹5,300 · Will be taken from your salary". Open working "Why ₹5,300?". Line: "A month counts as paid when it is over. If your salary slip shows something different, tell HR." Box: "**Your security cheques and signed bond:** held by HR since 10 Dec 2026. They are returned when the loan is fully paid." |
| **Loan: fully paid** | "[Fully paid] **6 of 6 paid.** You paid back ₹31,800 in all. Nothing more is taken from your salary." "**Your security cheques and signed bond have been returned** on 2 Jul 2027." "If they have not reached you, tell HR." |
| **Advance: approved with a lower amount (v4)** | "Advance ₹4,000 [Approved]". "**You asked for ₹5,000. Anil Mehta approved ₹4,000.** If you do not want it on these terms, tell HR before the money is paid." "HR pays you ₹4,000 by bank transfer. **₹4,000 is then taken in one go from your December 2026 salary.** No interest. On your salary slip it shows as \"Advance Recovery\"." |
| **Advance: approved and deducted** | "Advance ₹5,000 [Deducted]". "Anil Mehta approved it on 8 Dec 2026. HR paid you on 9 Dec 2026 by bank transfer." "**₹5,000 is taken in one go from your December 2026 salary.** No interest. On your salary slip it shows as "Advance Recovery"." |

### 4.3 States I did not draw but the build must have

| State | Words / rule |
|---|---|
| Loading | The existing skeleton and `failBox` with **Try again** (checklist: every loading state has an end). |
| Loans not offered | No choice cards, no "Loan" word anywhere; page title "Request Advance". |
| Server refusal the form could not predict (a race: someone else's request raised the count) | The server's own sentence is shown under the amount, in the same words as 4.2. Never a raw error. |
| A long reason list, Hindi | Hindi is not wired today (585 users on `en`, memory `portal-hindi-nobody-set`, not re-checked). Not in this slice. The layout is one column and wraps; **not tested with Hindi**. |
| 200% text | Not measured in this prototype. **Risk:** the repaying table has three columns at 390 px. The BA should make "measure at 200%" an acceptance check. |

### 4.4 The working, in plain words (the explain-every-number rule)

- **Flat:** "12% a year on ₹30,000 for 6 months is ₹1,800. (₹30,000 + ₹1,800) ÷ 6 = ₹5,300 a month."
- **Reducing balance:** "Interest is charged each month on what you still owe, at 12% a year. That gives ₹5,176 a month, rounded to whole rupees. In all you pay back ₹31,056, which is ₹30,000 plus ₹1,056 interest."
- The prototype computes both. Change the method in **Company settings** and reopen the loan screen to see each.
- **Check of my arithmetic:** flat 30,000 x 12% x 6/12 = 1,800, so 31,800 / 6 = 5,300. Reducing: monthly rate 1%, 300 / (1 - 1.01^-6) = 5,176.2, so 5,176 x 6 = 31,056. The brief says "about ₹5,176" and total "about ₹31,059"; mine is ₹31,056 because the EMI is rounded first. **The engineer's function and this line must agree to the rupee; the BA should fix the rounding in an acceptance criterion.**

## 5. The approver in Desk (BACKUP surface from v7; the main one is section 9d). Prototype: Who = Approver: Desk form

**Who:** anyone with the role Loan Approver. At DTC that is the "Management" Role Profile only (Revision 4, D6). They work in the Desk back office. **They see the reason and the amount. They never see pay. The employee's line manager sees nothing.**

| Screen | What is on it, in order |
|---|---|
| **List** "Requests waiting for your decision" | The standard Employee Advance list with a saved filter: waiting for a decision, not declined. Columns: Employee, Type, Reason, Amount, Months, Asked, Status chip "Waiting for your decision", button **Open**. Line: "You see the reason and the amount. You never see anyone's pay. Their line manager does not see these requests." |
| **Request (loan)** | Employee name; Type; Reason; **Amount (you may change this)**; **Months (you may change this)**. Under the amount: "Asked: ₹30,000. You can approve this or less, never more." Once changed: "**Ramesh asked for ₹30,000.**" Live line, on every keystroke: "**EMI ₹4,417 a month for 6 months.** Total to pay back ₹26,502 (₹1,502 interest, 12% a year, flat). **Ramesh asked for ₹30,000.** He will be told you approved less." If Months differs: "**Ramesh asked for 6 months.** He will be told you changed it." The Approve button carries the figure: **Approve ₹25,000**. Card "Checks": chip "Within the company limit", "No other open loan", and "Pay is never shown here. The limit is worked out on the server from it." Buttons right: **Decline**, **Approve**. |
| **Request (advance)** | Same without Months; the line "Taken from: December 2026 salary, in one go"; live line "**₹4,000 is taken in one go** from the December 2026 salary. No interest. **Meena asked for ₹4,500.** He will be told you approved less." |
| **Over the company limit (v8: decline only; replaces v4 "lower it to approve")** | Strip: "**The company limit has changed since this was asked.** You can only decline it." The amount is shown as "Amount (as asked)" and is **locked**. Chip "Over the company limit" (for the amount as asked). Checks card: "**You can only decline this request.** The company limit has changed since it was asked, so it cannot be approved here. The limit itself is not shown." and a closed line "**Why can I not lower the amount?** A smaller figure that fits would tell you the limit, and the limit is worked out from pay. Approvers never see pay." **Only Decline is shown; there is no Approve.** |
| **Amount above what was asked (new, v4)** | Red line under the fields, no Approve button: "**You cannot approve more than was asked. Meena asked for ₹4,500. Enter ₹4,500 or less.**" Empty or zero: "Enter an amount above ₹0, in whole rupees." Same function on the server (the 4 Dec rule: approved is never more than asked). |
| **Decline** (pop-up) | "Decline this request. The employee will read your note. Say what they can do next." Box "Note for the employee" (required). Error "Write a note. The employee will read it." Buttons **Cancel**, **Decline request** (red, with words). |
| **After Approve** | Strip "**Approved ₹25,000 (asked ₹30,000)** by Anil Mehta on 8 Dec 2026, 4:12 pm. The employee can see it now. HR will collect the documents and pay it." Buttons gone. |
| **Own request** | "**You cannot approve your own request.** This request is yours. Another person with the Loan Approver role has to decide it." No Approve button. (⚠ D9.) |

**v4 (still true when the limit has NOT dropped):** the approver may change **Amount (lower only) and Months** (Surbhi, 7 Dec 2026; D2 is closed). **v8 (security review QS-2, Surbhi took the default):** my v4 design let an over-limit approver lower the amount until the chip turned green. That is a search for the limit, and so for the pay, in about 15 tries. **Now: if the amount as asked is over the limit, the approver can only decline.** If the amount as asked is within the limit, any lower amount is also within it, so the chip never needs to move when they type. It is computed once, for the amount as asked.
Approve = the standard Submit. The Version row ("who approved") is the record (brief D2). Decline = tick Declined and write the Decision note, saved by the Decline button.

## 6. HR (Desk). Prototype: Who = HR

One form, left card the facts, right card an **ordered checklist**. Each step shows only what can be done now. A step that cannot be done yet shows a sentence, not a greyed button.

**Loan:**

| Step | Words |
|---|---|
| 1 Approved | "By Anil Mehta on 9 Dec 2026. Reason: Medical. Amount: ₹25,000 (asked ₹30,000). Months: 6 (as asked)." |
| 2 Documents received | Two ticks: "Security cheques received", "Signed bond received". Under them: "Security cheques and signed bond. No cheque numbers are kept here." (the company's own words) After both: "Both received on 10 Dec 2026. The employee can see this." |
| 3 Pay by bank transfer | Before the ticks: "Tick the cheques and the signed bond first." After: button **Make payment** (the standard Create > Payment). Done: "Paid ₹25,000 on 10 Dec 2026 by bank transfer." |
| 4 Take the EMI from salary | Before payment: "Available after the payment." After: button **Create deduction**. Done: "Deduction created: "Loan EMI" ₹5,300 a month, Jan 2027 to Jun 2027. Open the deduction". |
| 5 Return the cheques | Before the last EMI: "Appears when the last EMI is paid (Jun 2027)." After: tick "Security cheques returned" and "The last EMI is paid. The employee sees "returned" once you tick this." |

**Create deduction (pop-up, loan):** "Create the deduction". Rows: Employee; Salary component **Loan EMI**; Amount "₹4,417 every month" (the approved amount, worked out by the same function); First salary month (list, default Jan 2027, the month after approval); Last salary month "Jun 2027 (6 months)". Note: "The salary slip and the Salary Components and Workings report will both show ₹5,300 under advances and loans for these months. It is not reduced for absence days." Buttons **Cancel**, **Create deduction**. **For an advance** the same pop-up says component **Advance Recovery**, "₹4,000 once" (approved; asked ₹5,000), salary month "December 2026". The first salary month is editable because the cut-off day is not decided (brief Q-11).

**Left card facts (v4: the approved amount, never the asked one):** "Approved amount ₹25,000 (asked ₹30,000)", EMI x months, Total to pay back, **Balance today (as on date)**. Closed line "If this person is leaving": "1. Type the balance, **₹21,200**, into the Full and Final Statement as a deduction. 2. Stop the monthly deduction: set its **To** date to the last salary month, then save that month's salary slip again. **Do not tick "Disabled"**: a slip already saved keeps the deduction."

**Advance:** three steps only (Approved, Pay, Take it from salary). No documents, no return.

**Server refusals HR can meet (exact words, for the BA):** "Tick the security cheques and the signed bond first." (a loan cannot get its deduction before) · "A deduction already exists for this request." (no second one) · "This request is declined." (no deduction on a declined request).

## 7. Company settings (Desk). Prototype: Who = Company settings

One section "Advances and loans" on the Company form, nine fields. The prototype screen is interactive: change a number and the example line moves; change **Interest method** and the employee loan screen changes.

| Field | Label (exact) | Help (exact) | DTC |
|---|---|---|---|
| Allowed reasons | Allowed reasons (one on each line) | Leave blank to let employees write their own words. | Medical; Accident; Death in family |
| Documents | Documents needed before a loan is paid | Blank means none. HR ticks "received" and "returned" on the loan. | Security cheques and signed bond |
| Cap | Advance limit (% of monthly pay) | The base pay on the latest salary structure. 0 means no limit. | 30 |
| Per month | Advances allowed in one month | 0 means no limit. | 1 |
| While loan open | Allow an advance while a loan is open | (tick) | **not given** |
| Interest | Loan interest (% a year) | 0 is allowed. | 12 |
| Method | Interest method | Flat: interest on the whole amount for the whole time. Reducing balance: interest on what is still owed. | **not given** |
| Max months | Loan maximum months | 0 or 1 means loans are not offered. | **not given** |
| Open loans | Open loans at one time | 0 means no limit. | 1 |

**Above the fields**, one line: "**Who approves:** everyone with the role **Loan Approver**. Add the role to a Role Profile, not to one user, or the next save of that user removes it. Here: the "Management" profile." If nobody holds the role: a red strip, "**Nobody is a Loan Approver yet.** Employees cannot send a request until someone is. Add the role **Loan Approver** to the Role Profile of the people who approve." (this is what stops a request waiting for nobody; ⚠ D8).
**Below the fields:** an example line from the same function the employee screens use: "With these numbers: a ₹30,000 loan over 6 months costs **₹5,300 a month** (₹31,800 in all). A person with ₹20,000 monthly pay can ask for an advance of up to **₹6,000**." Then: "A change applies to new requests. A loan already approved keeps its EMI. A request still waiting is checked against these numbers when it is approved. Payment by cash is switched off in Mode of Payment, not here." Button **Save**, right.
`[ASSUMPTION]` the last paragraph is true: EMI is stored on the record and a waiting request is rechecked at approval (v1 finding L2). The engineer must confirm it or the sentence changes.
**The example line is the first thing to cut** if size matters (section 11). I kept it because the Flat versus Reducing choice gives ₹5,300 or ₹5,176 and HR cannot see the difference from the word alone.
**Who may write Company is not checked** (ERPNext is not in this checkout); that is for the engineer.

## 8. Payroll: the slip and the report. Prototype: Who = Payroll

Two cards side by side: the salary slip's deductions, and the Salary Components and Workings report row, "Other deductions" (the brief's R-SYNC). Both read the advance or EMI through the same hrms function. The checks run only for a company with a payroll rule set (DTC). At Grace the report is not there yet, so nothing changes on screen.

**The refusal (pop-up on Submit), exact words:**

> **This slip does not match the report**
> Ramesh Kumar, December 2026.
> Advances and loans on this slip: **₹0**
> In the Salary Components and Workings report: **₹5,000** (Advance Recovery)
> Difference: **₹5,000**
> The slip was probably saved before the deduction was created. Save this slip again, then submit it.
> If the two still differ after you save it again, do not submit. Tell your system administrator. Code for HR: SLIP-REPORT-MISMATCH.
> Buttons: **Close**, **Save this slip again**

- The button re-saves the slip, so a second Submit passes. In the prototype, press it and then Submit.
- The message names no employee data beyond what the person already has open. It shows to payroll and HR only.
- The same wording serves the other direction (slip higher than the report); the two figures swap. The cause line then reads "The deduction was changed or stopped after this slip was saved."
- Payroll Entry submits slips one at a time and carries on past a refused one (`payroll_slip.py` comment, read), so a refused slip must be easy to find: **the BA should ask whether Payroll Entry shows the refusal text per slip. I did not check.**

## 9. What I reused from the 4 Dec design

Kept: the limit shown **before** typing, "How is this worked out?", the live line, "Not available" in words instead of a greyed button, "may have gone through" on a dropped send, "a month counts as taken" honesty, each table row with its own verb (P11), "Copy a message for HR", the fixed no-amount notices. **Dropped:** the owner picker, the owner-or-HR fallback for own requests, the accept-or-reject of a smaller amount, the approver setting and its screens, the custom Employee Loan list, the owner's Inbox card. The "last EMI takes the difference" rule is dropped (section 0 item 3).

## 9b. "Not accepted" (v5, Surbhi 7 Dec 2026, answering D10)

Her words: an employee may not want the approved amount; it should be an option for him **and** HR, to mark it not accepting with a note; once marked, inform the approver, HR and the employee. The default does not change: **there is no accept step. A payment can go ahead unless the request is marked Not accepted.**

**Who and when.** The employee, on their own request page; or HR, on the employee's behalf. Only **until HR makes the payment**. After that the action is gone and the screen says why. A second tap or a stale page gets the server's sentence: "This was paid on 10 Dec 2026, so it can no longer be marked not accepted. Tell HR." (not drawn; the engineer builds it).

**⚠ DECISION D11 - always, or only when something changed?** I drew it on **every approved request before payment**, advance or loan, changed or not. Reason: a person can change their mind about an amount they asked for (a cousin sent money) and calling HR is the cost of hiding the button; the button costs nothing. Alternative: only when the amount or months changed. Owner: Surbhi.

**Employee (portal).** On an approved, unpaid request: a right-aligned outline button **Not accepting this**, with the line "You can do this until HR pays you. After that it cannot be changed. You do not have to do anything to accept: if you say nothing, HR goes ahead." (the last sentence is the default said out loud; it also tells him that silence is consent, which is the point.)
- **Confirm sheet** "Not accepting this loan?" (or "advance"): "You are saying you do not want this loan on these terms. **Nothing will be paid or taken from your salary.** Management and HR will get a notice, and so will you. You can ask again." Box "Your note (Management and HR will read it)", help "Say why, in a few words. For example: the amount is lower than I need." Empty: "Write a note. Management and HR will read it." Buttons **Go back**, **Mark as not accepted**.
- **After:** title "Loan ₹25,000 [Not accepted]". "You marked this as not accepted on 9 Dec 2026, 6:05 pm." Box "**Your note:** ...". "**Nothing will be paid or taken from your salary.** You can ask again." "This does not count as an advance this month or as an open loan." Button **Ask again**.
- **When HR marked it for him:** "**Kavita Joshi** in HR marked this as not accepted for you on 9 Dec 2026, 6:05 pm." Box "**Note:** ..." plus "If this is wrong, tell HR." (a safeguard: he can see that someone spoke for him.) "You" is used only when he did it himself.
- **After payment** (advance deducted, loan repaying): "\"Not accepting this\" is closed: the money was paid on 10 Dec 2026. If something is wrong, tell HR."

**HR (Desk).** In the checklist, step 3, before payment: a right-aligned outline button **Mark as not accepted** with "Possible until you pay. Use it when the employee tells you they do not want it." Sheet "Mark as not accepted, for the employee": "Use this when Ramesh Kumar tells you he does not want it. **No payment or deduction can be made after this.** The approvers, HR and the employee get a notice." Box "Note (required)", help "Say how you were told. For example: Ramesh phoned on 9 Dec." Empty: "Write a note. Say how you were told." A grey box: "Recorded as: marked by Kavita Joshi (HR), for Ramesh Kumar, 9 Dec 2026, 6:05 pm." Buttons **Go back**, **Mark as not accepted**.
- **After:** the checklist is replaced by: "**Not accepted** by Kavita Joshi (HR), for Ramesh Kumar, 9 Dec 2026, 6:05 pm. Note: ... This request is closed, like a declined one. Nothing is paid or taken from salary. It does not count as an advance this month or as an open loan." and "**No payment can be made** on a request that is not accepted, and no deduction can be created." **There is no Make payment button.** If the documents were already ticked as received, a box: "**You hold security documents for this request.** Return them to the employee." with a tick "Security documents returned".
- **Who marked it, and when:** the person (the employee, or HR with their name), the date and time, and the note, are recorded and shown on every screen of the record.

**Approver (Desk).** On the record, above the fields: "**Not accepted** by Ramesh Kumar, 9 Dec 2026, 6:05 pm. Note: "..."" (or "by Kavita Joshi (HR), for Ramesh Kumar"), the line "This request is closed, like a declined one...", and no buttons; the fields are locked.

**Status.** Closed like Declined. **It counts toward neither "one advance a month" nor "one open loan", and the screens say so** (each of the three views above). **⚠ DECISION D12:** should it still count toward the monthly advance? I recommend **no**: he got no money, and "You can ask again" would be false if the count still blocked him until next month. The abuse case (ask, accept, say not accepting, ask again) costs a note and an approver's time and leaves a record; HR can see it in the list. If Surbhi wants it counted, the screens must say "You can ask again from 1 Jan 2027".

**Notices** (section 10, rows 5 to 8): the approvers and HR hear when either person marks it; the employee hears too, which is how a wrongly marked request is caught.

## 9d. v7: the portal Approvals page is the MAIN place to decide (Surbhi, 7 Dec 2026)

Her words: "I hope this also will be added to the Approval page itself", then "keep Desk approval as backup too". **Main surface: the portal Approvals page. Backup: the Desk Employee Advance form (section 5).** Both call the same server rules: approved amount not more than asked, the within-limit check, no self-approval, no decision once the request is Declined or Not accepted, months from 2 to the maximum. A person who decides in one place and then in the other gets "already decided". Not a decision to raise.
Prototype: `prototype-v7/`, Who = "Approver: Approvals page (portal, MAIN)". The Desk screens carry the banner "BACKUP surface".

**What I read (a worktree, not origin/dev; my shared checkout has no Approvals page):** `.claude/worktrees/099-approvals-page`, commit `0d420080`: `templates/includes/ess/parts/approvals.html`; `public/js/ess/portal.js` lines 7927-8340 (`AP_GROUPS`, `apRowHtml`, `apGroupHtml`, `apReasonBox`, `AP_DECIDE`, `AP_HOME_KEY`, `apToast`, `apGone`, `apDecide`, the click handler); `HM_KIND` near line 8460. The coordinator read origin/dev and found the same names. **Not checked:** that the worktree matches origin/dev line for line.

**What I reuse unchanged:** the group (`h2` + count pill + list), the row (`ap-it`: name and facts on the left, buttons on the right, on a phone the buttons take their own line, 44 px), the **decline box** with its label "Why are you declining? {first name} will read this.", 140 characters, "Cancel" and "Send decline", and its empty error "Write a short reason first."; the toast "Declined. {0} will see your reason."; the page header "{n} waiting for you."; the "somebody got there first" handling (`apGone`: a server sentence containing "already been decided" shows once and the row drops).
**What is new:** a group **"Advances and loans"** after "Expenses"; two inputs on the row; a limit chip; the Approve button carrying the amount.

**The group.** Shown only to a holder of Loan Approver. Row, in order: **"Ramesh Kumar · Loan · Medical"** / "Asked ₹30,000 over 6 months · [Within the company limit]" / inputs **Amount (₹)** and **Months** (loan only), prefilled with what was asked / the live line "**EMI ₹4,417 a month for 6 months.** Total ₹26,502. Ramesh asked for ₹30,000." / buttons right: **Decline**, **Approve ₹25,000**. **Never pay, never the salary base.** An advance row has no Months and says "**₹4,500 is taken in one go** from the December 2026 salary."
- **Always-visible inputs, not a second tap:** the existing rows decide in one tap, so a decision with a figure to check must show the figure. Costs a taller row (about 4 lines). Rejected: a modal (a second layer on a phone) and an "Edit" button (a hidden step).
- **Errors, same words as Desk:** "You cannot approve more than was asked. Ramesh asked for ₹30,000. Enter ₹30,000 or less." / "Enter an amount above ₹0, in whole rupees." / "Loans run for 2 to 12 months. Choose a number from 2 to 12." No Approve button while any of these shows.
- **Over the limit:** chip "Over the company limit" and "Lower the amount until this says "Within the company limit", or decline." No Approve button until it is within. The figure is never shown.
- **Decline:** the existing reason box opens in the row and hides the buttons. Success: "Declined. Ramesh will see your reason." The reason is the Decision note; 140 characters is the page's own limit, so the Desk note is held to the same.
- **Approve toast (apToast style):** "Approved. Ramesh's loan of ₹25,000 goes to HR." / "Approved. Meena's advance of ₹4,000 goes to HR." The amount in a toast is for the person who just typed it.
- **Show more:** like the other groups, the first 5 rows, then "See all N".

**Somebody got there first.** Not accepted only follows an approval, so **a Not-accepted request cannot be in a waiting list the approver is looking at**, but an open row can be stale: a second approver approved it, then the employee marked it not accepted. Pressing Approve returns "**This has already been decided: Anil Mehta approved it and Ramesh then marked it not accepted. Nothing was changed.**" The row drops (`apGone` matches "already been decided"). The other cases use the existing words: "Already approved" / "Already declined".

**Count, Home, menu.** New group key `adv` with a Home key **`advance_loan_approvals`** (HM_KIND label "Advances and loans"). The Approvals menu badge counts the group together with the others (the same `apTotal`). **The server's nav-count answer must include the new part, or the badge undercounts.** Home "Needs you" row: "Ramesh Kumar / Loan request · ₹30,000 · 6 months", button **Review**; never the reason. A CXO who holds Loan Approver sees one line "Advances and loans: 2".
**Empty state:** "Attendance fixes, leave, expenses, **advances and loans**, goal updates and policies that need you will appear here. The number on the Approvals menu item goes away when this page is clear."
**Self-approval:** a Loan Approver's own request never appears in their list; the server also refuses it. A person with their own open request sees one quiet line at the foot of the group: "Your own request is not here. Another Loan Approver decides it."
**Phone first:** inputs are 16 px, buttons 44 px, the page is one column. An approver deciding from a phone is the main case. **Not measured at 200% text.**

**Desk, backup.** Unchanged from section 5, with the banner. Why both are cheap: the Desk form exists anyway for HR (payment, deduction), and the one server function does the checks. A Loan Approver no longer *needs* Desk to decide, only HR does. Whether the "Management" profile can then drop Desk access is **not checked**; keep it as brief D6 says.

**For the BA:** AC for the new group; the three error sentences in both surfaces from one function; "already decided" for a stale row; nav and Home counts; the empty-state sentence; a Loan Approver's own row never listed; 200% text and a 390 px measure.

## 9e. v8: two changes from the security review (7 Dec 2026)

**QS-2, decline-only when the limit has dropped.** Drawn on both surfaces: Approvals page row (`m_over`) and Desk form (`a_over`). Words are in section 5 (Desk) and below (portal): "**You can only decline this request.** The company limit has changed since it was asked, so it cannot be approved here." plus the closed "Why can I not lower the amount?". The amount is not an input in that row; **Decline** is the only button (the existing "blocked" pattern, an outline Decline alone). The Within/Over chip is for the amount as asked, so it never changes on typing.
- **OPS-37, the list returns the chip for the amount as asked; an edit triggers one server check after a short pause, at most 120 an hour.** **I drew no "Checking..." state, and I think none is needed:** a lowered amount can never turn a within-limit request over, so the chip cannot change on an edit, and nothing on the screen waits for the server while typing. If the engineer keeps the check on edit, its only visible result would be an error, and a rate-limit refusal needs its own sentence: "Too many checks just now. Wait a minute and try again." (**not drawn**; for the BA to decide).
- **The one server check that matters is at Approve.** If the limit fell after the page loaded, Approve is refused with: "**This can no longer be approved. The company limit changed after you opened this page. You can still decline it.**" The row then becomes decline-only (prototype `m_race`). Desk uses the same sentence. It reveals nothing about the limit.
- Limit not dropped: editing the amount down and the months works as in v7.

**QS-1, only HR Manager sees these requests, never HR User (store HR).** I searched every screen string in the prototype for "HR". Changes: the employee's help line is now "**Only Management and HR Managers can read this. Your manager and the store HR cannot.**"; "Management and HR will read it" is now "Management and HR Managers will read it"; "tell HR" is now "tell an HR Manager" (the person told must be able to see the request); the approver's confirmation says "An HR Manager will collect the documents and pay it"; the notices already say "HR Managers". HR screens already say "HR Manager". **Still says plain "HR":** "Copy a message for HR" and "Send it to HR" about missing salary details or no approver (those are not these requests), and the settings screen's role text. **The BA should confirm those two cases with Surbhi: HR User may be the right person to add salary details.** The server must also refuse HR User on the form, the list, the report row and the Approvals page group; a hidden screen is not the gate.

## 9d. 9 Dec 2026, Surbhi: every approval needs the employee's answer (replaces 9b's "silence is consent" and 9c)

- **After EVERY approval** (whether or not the approver changed the amount or months) the employee **accepts** or chooses **Not accepting this**. Until they accept, HR can do **nothing** on the request: no documents, no payment (the stock Payment button is hidden and the server refuses), no Create deduction, no stock "Deduction from Salary". Both on the screen and on the server.
- **Only the employee answers.** HR cannot accept or decline for them. The company tick "HR may mark a request as not accepted" (9c) is gone; migrate removes the field.
- **No answer lapses.** After N days the request closes as Not accepted by itself, recorded as the system's doing (no person, no note). N is a company setting, "Days the employee has to accept an approved request". **N = 7 is the engineer's default (the coordinator's choice), not a figure Surbhi gave.** The last day is the approval date plus N, and both answers still work on that day.
- **Screens.** Employee, approved and unanswered: chip "Needs your answer", **Not accepting this** (outline) and **Accept** (primary), right-aligned, and "Answer by 16 Dec 2026". Accept asks one confirm: "Accept this loan? HR will then collect your documents and pay you." (advance: "HR will then pay you."). HR and the approver on Desk see "Waiting for the employee to accept (by ...)" and no HR buttons.
- **Counting.** A request waiting for the employee counts as open (one open loan, advances this month). A lapsed or not accepted one does not.
- **Notices (bell only).** Approved: the employee ("... accept it or choose Not accepting this within 7 days."). Accepted: the HR Managers of the company (replaces the old "a loan was approved" notice, and now covers advances too). Not accepted by the employee: approvers and HR Managers, and the employee. Lapsed: the employee, and the approvers and HR Managers of the company. HR-marked notices are gone.
- **Open:** once the employee has accepted, the answer is final in this build (Not accepting this is only possible while unanswered). If Surbhi wants "not accepting" to stay open until HR pays, say so.
- **Requests approved before this release** carry on as before: a one-time patch marks them accepted.

## 10. Notices (prototype: Who = Notifications)

Eight fixed notices, **no amount, no reason, no name, and never the note** (the note is read on the record) (they show on lock screens; ux-learnings 4 Dec):

| When | Who | Words |
|---|---|---|
| A request is sent | Everyone with Loan Approver | "A request for an advance or a loan is waiting for your decision." |
| Approved | The employee | "Your advance or loan request was approved. Open it to see what happens next." |
| Declined | The employee | "Your advance or loan request was declined. Open it to read the note." |
| A loan is approved | HR Managers | "A loan was approved. Please collect the documents and pay it." |
| Marked not accepted by the employee | Everyone with Loan Approver, and HR Managers | "An approved advance or loan was marked not accepted. Nothing will be paid. Open it to read the note." |
| Marked not accepted by the employee | The employee | "Your advance or loan request was marked not accepted. Nothing will be paid or taken from your salary." |
| Marked not accepted by HR for the employee | Everyone with Loan Approver, and HR Managers (not the person who marked it) | "An approved advance or loan was marked not accepted by HR. Nothing will be paid. Open it to read the note." |
| Marked not accepted by HR for the employee | The employee | "HR marked your advance or loan request as not accepted. Nothing will be paid or taken from your salary. If this is wrong, tell HR." |

Row 4 is mine. It is the smallest way to stop an approved loan sitting unpaid. **Cut it if Surbhi prefers.** Where the notice shows is ⚠ D4.

## 11. Subtract pass: what I removed, and what could still go

Removed from my own first draft: a "Closed loans" HR list, a bulk "create deductions" button, a notice for "cheques returned", a Hindi variant, a second employee screen for a part-paid loan, a CXO tile. **Cut first if size matters:** the example line in settings (section 7), the fourth notice (HR), the "Not available this month" card for an advance (the server refusal would still say the same thing, one step later).
**Not in this slice (for Surbhi to decide, not built):** early part-payment, a reducing "re-schedule", a statement PDF for the employee, Hindi, WhatsApp, a loan tile for the CXO, the read-only "no salary on file" HR list (the count she approved to run later), and a per-person limit override.

## 12. Privacy and access (each screen)

| Screen | Who sees it | Least data? |
|---|---|---|
| Employee panel and detail | The employee only | Their own limit, which they already know. No pay, no formula input. |
| Approver list and form | Loan Approver only | Reason, amount, months. **No pay, no salary base, no manager.** "Within / over the limit" is a word. |
| HR form and checklist | HR Manager, and Loan Approver for read | Reason as a category (brief row 11). No cheque numbers, no bank details. |
| Company settings | Whoever may write Company | Policy numbers only. |
| Slip refusal | Payroll and HR | One person's three figures. No reason. |
Colleagues and line managers see nothing, anywhere. Notices carry no data. **Counsel items C-1 to C-8 are open and block switching loans on, not the build.**

## 13. Accessibility (WCAG 2.2 AA; checked in the prototype by reading, not by an audit tool)

Every input has a label. Field text is 16 px. Buttons and rows are 44 px tall at phone width (the checkbox rows are 44 px; the checkbox itself is 22 px inside a 44 px row). Chips carry words. The choice cards are a radio group with a `role` and `aria-checked`. Errors use `role="alert"`; the live cost line uses `aria-live="polite"`. Pop-ups have `role="dialog"`, a label and Escape. Focus moves to the first field with an error. **Not measured:** 200% text, screen-reader run, contrast of the amber "Sample" tag in dark mode. The BA should list those as checks.

## 14. Heuristics, walkthrough, red-team (short)

- **Visibility of status:** a status chip and a plain sentence on every request; the checklist shows done and next. **Error prevention:** over-limit and months are checked as you type; Approve is absent when it would fail. **Recognition:** the limit sits above the box. **Help to recover:** "Save this slip again", "Ask again", "Copy a message for HR".
- **Employee top task (ask for an advance):** before, a Purpose and an Amount with no limit; after, reason, amount, one line, one button. **Two minutes on a phone: yes, 3 fields.**
- **Approver top task:** open the list, open the row, press Approve: 3 taps.
- **HR top task:** 4 clicks for a loan (two ticks, Make payment, Create deduction), 2 for an advance.
- **Red-team:** *brand-new employee* (no history): nothing breaks. *No salary:* advance refused honestly. *Network drops:* the form keeps what is typed and warns "may have gone through". *Two approvers press Approve together:* the second sees the standard "already submitted" message; **not drawn, the engineer decides the words**. *Dataset 100x:* the approver list is the standard paged list. *The approver is the borrower:* refused (D9). *HR sets the wrong first month:* editable in the pop-up, and the slip refusal catches a mismatch.

## 15. Usability test plan (High impact: the employee request and the approver decision)

Five DTC staff on their own phones (not store managers), two approvers. Tasks: (1) ask for an advance of ₹5,000; (2) ask for a loan of ₹30,000 over 6 months and say what you will pay each month and in all; (3) after a decline, say what to do next; (4) approver: approve a loan and change it to 8 months. **Success:** 4 of 5 name the monthly cost and the total correctly; 5 of 5 find the decline note; the approver finishes in under a minute without asking where pay is. **Change the design if** two people read "Taken from your salary" as money already taken, or any approver asks to see pay.

## 16. What the business analyst must turn into acceptance criteria

1. Every sentence in sections 4.2, 5, 6, 8 and 10 is the exact text; variables come from settings. 1a. Not accepted: only until payment; needs a note; records who, when and the note; no Make payment and no deduction afterwards; closed, not counted toward one advance a month or one open loan (D12); notices as section 10. 1c. Decline-only when the as-asked amount is over the limit (both surfaces); Approve refused with the words in 9e if the limit fell after load; HR User never sees or gets these requests. 1b. Approver: approved amount is above 0 and not above the asked amount, refused in the words of section 5; the chip is for the amount as asked (v8: it does not re-check on edit), and the figure is never in the payload; HR, the deduction and the employee read the **approved** amount. 2. The limit hint and the refusal for an advance come from **one** server function. 3. EMI and total are computed by **one** function used by the portal, the approver form, the settings example and the deduction; flat gives ₹5,300 and reducing ₹5,176 (total ₹31,056) for ₹30,000 over 6 at 12%, to the rupee. 4. The approver form and list never carry pay or the salary base, in the payload as well as the page. 5. Approve is absent for the borrower and for an over-limit request. 6. Decline needs a note; the employee sees it. 7. "Create deduction" is absent until documents are ticked (loan) and creates one row only; the pop-up amount equals the EMI. 8. The slip refusal, in both directions, with the words in section 8, only for a company with a rule set. 9. A loan not offered shows no "Loan" word anywhere. 10. Months above the maximum or below 2 are refused with the words in 4.2. 11. The settings example line equals what an employee would see. 12. **Measure** at 390 px and at 200% text: no sideways scroll, targets 44 px.

## Open questions (owner, and the decision each blocks)

⚠ **DECISION D1 - Documents before payout.** Policy: documents "before the loan is given". Option (a): the form shows **Make payment** only after both ticks (drawn). A Payment Entry made from elsewhere would still go through. Option (b): the server also refuses a Payment Entry for an unready loan (new code on a shared doctype). **I drew (a) and recommend it.** Owner: Surbhi; `hrms-fullstack-engineer` for cost. Blocks: step 3 of the HR checklist.
**D2 - closed 7 Dec 2026 by Surbhi:** "amount can also be editable." The approver may change the amount (lower only) and the months, for advances and loans. Drawn in section 5. Rule kept from the 4 Dec brief: approved is never more than asked.
**D10 - closed 7 Dec 2026 by Surbhi: an optional "Not accepting" for the employee and HR, with a note (section 9b); counsel C-7 still to answer.** Earlier text: Consent when less is approved. Drawn: the employee is told on their request page, with the new EMI and "If you do not want it on these terms, tell HR before the money is paid." No accept step (the 4 Dec founder rule). **I think the employee should accept first for a loan** (a debt on their pay at a different EMI than they saw); for an advance the harm is small. Option (a) as drawn; (b) a button "Accept" / "I do not want this" before HR may pay. (b) adds a state, a screen and a block on **Make payment**. Recommend (a) for advances and counsel's view (C-7) before choosing for loans. Owner: Surbhi, counsel C-7. Blocks: the lower-amount screens only.
⚠ **DECISION D3 - How "2 of 6 paid" and "Balance today" are counted.** Brief: by months that have passed. Drawn: by months, with "A month counts as paid when it is over. If your salary slip shows something different, tell HR." Alternative: count submitted slips that carry the EMI (true to what was taken, but a query). Owner: Surbhi, `hrms-fullstack-engineer`. Blocks: the repaying screen's note.
⚠ **DECISION D4 - Where the four notices show** (the bell only, or also email), and whether the HR notice (row 4) stays. Email is muted on production (memory; not re-checked). I did not check whether a Frappe Notification reaches the **employee portal's** bell. Owner: Surbhi (brief Q-4). Blocks: section 10.
⚠ **DECISION D5 - Showing the policy's "if you leave" sentences to the employee** ("the balance is deducted from your final settlement ... the security cheques will be used"). I drew them closed under a line, in the policy's own words, because hiding a debt rule from the person it binds fails the one-way rule. Wording is hers; counsel C-4. Blocks: the Loan form's last line.
⚠ **DECISION D6 - Fixed EMI.** Because one recurring row has one amount, the EMI is rounded to whole rupees, every month is the same, and the total is EMI x months (₹31,056 for reducing, not ₹31,059). I decided this and it is easy to reverse. (v4: with a lower amount the EMI is worked out on the approved amount.) Owner: Surbhi to accept. Blocks: AC for the money.
⚠ **DECISION D7 - DTC's three missing values** (advance while a loan is open, interest method, loan maximum months). The prototype shows **sample** values (ticked, Flat, 12) marked in the screens. Owner: Surbhi / DTC. Blocks: switching loans on, not the build.
⚠ **DECISION D8 - A request with nobody to approve it.** I drew two things: an employee message and a red strip in settings. This needs a server check "does anyone hold Loan Approver?". Recommend yes (small). Owner: Surbhi. Blocks: employee "no approver" screen.
⚠ **DECISION D9 - The only approver asks for a loan.** Drawn: refused, "ask HR to give the role to a second person". Not settled: who decides then. Recommendation: HR gives the role to a second person. Owner: Surbhi. Blocks: nothing in the build.
**Questions for others:** who may write Company on DTC and Grace (engineer, not checked); whether Payroll Entry shows the slip refusal text per slip (engineer); whether a draft loan in the portal list shows on the employee's phone offline (not designed; no offline mode).

## Assumptions

- `[ASSUMPTION]` Hindi is out of this slice (not wired today). - `[ASSUMPTION]` The Desk form can show the Approve, Decline and Create deduction buttons by a small form script (rung 3). **If the engineer cannot, the fallback is the standard Submit button and a ticked Declined box plus a Decision note.** - `[ASSUMPTION]` A saved request's EMI is stored; settings changes do not touch it. - `[ASSUMPTION]` DTC staff use Android phones at about 360-390 px. - `[ASSUMPTION]` The "Management" profile users are System Users with Desk access (brief D6, unchecked).
Nothing here was checked on a running portal or a tenant.

## Handoff note

For the BA: the prototype is the parity reference; Surbhi's rule is that we build exactly what is drawn, so any difference needs her yes. Section 16 is the list to turn into criteria. Watch the money rules in section 4.4 (one function, to the rupee), the approver never seeing pay, and the slip refusal wording. For security: the approver's payload must not carry the salary base; reasons are visible to Management and HR only. For the engineer: the three buttons in section 5 and 6 are a small form script, and the settings example line must call the server function, not a copy of the formula. I do not disagree with the brief. D2 was closed by Surbhi in v4.

## 9c. v6 change, 7 Dec 2026: HR marking "Not accepted" is a company setting

Surbhi: "make it a setting whther to allow HR to mark not accepted or not".

- **New per-company setting (Company › Advances and loans):** "HR may mark a request as not accepted for the employee". Tick box, ticked in the prototype as a sample. DTC's value has not been given.
- **When ticked:** as in v5. HR sees "Mark as not accepted" until payment.
- **When unticked:** HR's checklist shows, in place of the button, "Only the employee can mark this as not accepted. (Company setting: HR may not mark it for them.)" The employee's own "Not accepting this" is unchanged.
- **The server must refuse it too.** A hidden button is not the gate: HR's "not accepted" request is refused on the server when the setting is off.
- Prototype: `prototype-v6/`. v5 is untouched.

**7 Dec 2026, Surbhi:** the two remaining "HR" wordings (salary details missing; nobody holds Loan Approver) say **HR Manager**. Changed in prototype-v8 in place.
