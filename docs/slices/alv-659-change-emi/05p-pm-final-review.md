# ALV-659 PM final review: HR changes the monthly amount (pieces A and B)

**Verdict: ready with listed gaps.** The money rules follow every decision you gave on 12 Dec and are well tested. **But the one screen HR will use, the Desk dialog, has never been opened in a browser. Nobody has walked it as an HR Manager.** Do that before dev. Details in section 4.

**What I read:** worktree `/Users/mac/hr-app/.claude/worktrees/alv-659`, branch `slice/alv-659-change-emi`, HEAD `2ac7af7b7` (from the session's git status). Files: 00, 03 (rounds 1 to 4), 04, 05, 06; `advance_change.py` in full, `change_monthly_amount.js` in full, the two button lines in `employee_advance_loans.js`, the card lines in `portal.js` (15300 to 15590), `hr_api.py` (both calls), the DTC playbook (`docs/slices/174-loan-opening-balance/00-context-dtc-payroll-playbook.md`).
**What I did not do:** I ran no test and no git command (I had no shell). Every test count below is copied from 03, 04 and 06. I did not check whether `origin/dev` has moved. Labels: **proven** = I read the line · **inferred** · **not checked**.
**Missing documents:** there is no 01 brief, no 01b design or prototype, no 01c and no 02 spec. The contract is `00-assessment.md` plus your dated decisions. So "prototype parity" cannot be checked, and nobody ever wrote the persona scenarios. Section 3 is the first time they are listed.

## 1. Persona needs

| Persona | Need | Status | Evidence |
|---|---|---|---|
| **HR Manager (makes the change)** | Press one button on a loan, an advance or a deduction row; see what is owed and the new schedule before saving; a plain refusal otherwise | **Partly met** | Server side met (proven): `_plan` is shared by preview and change, one transaction (`advance_change.py:299-304`), 37 + 25 + more tests, Ravi gives ₹2,588 and "2 of 10". **The dialog and its closing-row line have no browser or DOM test** (03 "Not checked"; 05 R3). The `start` value `"2026-12"` sent by "This month" is read by the server as a month (inferred fine, never run from the browser). |
| | Cannot change their own loan | Met | `_locked` `:76-78`; test B17 |
| **Employee who asked** | Sees the new amount, number of months and last month on the card; one bell with the amount | **Met for a loan or advance with a request** (card: 20 DOM checks, `portal.js:15547-15566`). **Not met for a loss recovery or plain deduction:** no bell, by design (test B23). That employee learns from the next payslip. |
| | Is told this was agreed, and that the total is unchanged | Partly met | The card says "HR changed your monthly amount on {date}" and still-to-pay. It does not say "no extra interest". Nothing records that the employee agreed. |
| **Other HR Managers** | Hear of the change, without the amount | **Met in the Desk bell** (proven, `advance_change.py:313-314`; tests passed per 06). **Not in the portal bell** (03 open point 2). Whether any DTC HR Manager reads only the portal bell: **not checked**. In a company with one HR Manager nobody is told (R-15, accepted). |
| **Loan Approver who approved the original** | Knows the approved loan was changed | **Not met, unless the approver is also an HR Manager.** At DTC that is Vaneet Garg, who is both, so she gets the HR bell (inferred: `hr_managers_for` finds HR Managers only). Elsewhere an approver who is not HR hears nothing. The request's own EMI and months are overwritten; "what the approver approved" now lives only in a Comment its author can edit. |
| **CXO** | Right owed-today totals; leaver balance | **Met for the owed list** (R2 fixed, `test_r2`). **Full and Final: not changed.** The playbook (G6, section 5.3) says the F&F statement takes "paid out minus returned" and HR types the balance by hand. So the new schedule does not reach F&F. Whether `return_amount` is read there: **not checked**. The CXO gets no sign that schedules were changed. Only the HR bell and Comments show it. Nobody asked for more, so I leave it. |

## 2. Spec and decisions followed

Every decision in your 12 Dec list is in the code. Proven unless marked.

| Decision | Built | Where |
|---|---|---|
| Pieces A and B; C not built | Yes | both doors; no portal "ask" button |
| Hide pending rows | Yes (a waiting ALV-657 row is a draft, and `_live_row` refuses drafts). Joint test with 657 ran: a confirmed loss recovery CAN be changed (proven-run in 03 round 4) | `:90-93` |
| Bell carries the amount | Yes, to the borrower only | `:306-308` |
| Draft slip blocks | Yes, this month or the start month. A draft for last month alone does not | `:195-199` |
| Last month's slip must be submitted, only for people who ever had one | Yes. **Built narrower than you said:** only when last month is inside the loan's run (`1 <= idx <= left`). The code review agreed; I found no record that you did. | `:203-208` |
| Months capped at company maximum, or months left if longer | Yes | `:185-187`, `:222-224` |
| New EMI not above the current EMI | Yes, wording matches ("current") | `:225-228` |
| Bell without amount to other HR Managers | Yes | `:313` |
| Over-long rows stay unchangeable downward (a) | Yes, as accepted | 03 round 3 |
| R-10, R-11, R-15 accepted | Recorded in 03 and 06. "Her own words" were not seen by the reviewers; they came through the coordinator | |

**Differences, built differently from the assessment, with no recorded approval from you:**
1. **A slip for the start month is a hard refusal.** The assessment (D4) said the ALV-625 "go on anyway" warning. The engineer chose refusal because going on collects the month twice. Reviewer agrees. **Needs your yes.**
2. **Two hidden fields, not one** (`alvoraa_final_emi`, `alvoraa_emi_changed_on`). The assessment said "one new hidden field". Explained in 00-impact-analysis; **your approval at that gate is not in the files.**
3. **D3 "the amount may go up"** is superseded by your F4 (marked in 00).
4. **D2 "no new interest"** was only a recommendation in the assessment. **Your 12 Dec list does not mention it,** yet it is built and the dialog says it. **Needs your confirmation.**
5. **Fold-in rule:** with "next month" and this month's slip not made, this month's EMI is spread into the new months (engineer's choice 2). Reviewer agreed. Not in your list.
6. **The closing one-time row is found by its place** (same person and component, month after the end). Now shown to HR in the dialog. Reviewer accepted.
7. **Docs lag code:** the N1 fix (`shown`, a second press on a changed schedule is refused, `advance_change.py:292-294`) is in the commits but not described in 03 or 04. 04 still describes code at `cdc26233a` (before rounds 2 to 4). Counts after round 2 come from 06: 54 passed. Round 3 and 4 counts come from 03 only.

## 3. Scenarios nothing covers

**Cross-functional impact**

| # | Scenario | Likely effect and size | Label | Recommend |
|---|---|---|---|---|
| X1 | **DTC takes deductions outside Alvora** (zero Salary Slips ever). Alvora's rows are a record, not the money. HR changes "from next month" on 20 Dec. Alvora counts December as not taken and folds it into the new months. DTC's own payroll may still take the old EMI at month end. | One EMI taken twice in the books, per change, and the Alvora balance and DTC's register disagree. DTC is the only live client. | inferred (how DTC deducts today: not checked) | **Fix now, cheap:** one line in the dialog and the success message: "Also change the deduction in your payroll or register." The playbook (5.3) already says "update the register". Ask Vaneet which month DTC's payroll uses. |
| X2 | Old row is disabled although it covers months already paid. A past month's slip is cancelled and rebuilt, or the pay report is run for an older month. | `loan_amounts` skips disabled rows, so that past month may lose its EMI. The "last month must be submitted" rule guards only last month. | inferred; the assessment's own note: "Disabled keeps an existing slip row, only a rebuilt slip loses the money" | Log a ticket; test with a rebuilt slip for two months back. |
| X3 | Full and Final for a leaver after a change | F&F is typed by hand (G6), so HR must read the owed list. A stretched loan makes a larger unpaid balance at exit. | proven (playbook), F&F code not read | Accept; mention in the playbook. |
| X4 | Grace: slips were frozen in draft since 18 Nov (memory). Anyone there who ever had a submitted slip and has no submitted slip for last month is **refused** the change. | HR sees "slip not submitted yet" and cannot help the employee until payroll catches up. Fails closed, no money lost. | inferred | Accept; tell Grace HR. |
| X5 | Cancelling the new row by hand | The request has no deduction, Create deduction refuses with "ask the Alvora team". A support ticket. | proven (03) | Log a ticket; accept for now. |
| X6 | The new rows carry no ALV-657 "what it is for" note | Loses the purpose on a changed loss recovery. | proven (05 P4) | Accept. |
| X7 | Stretching a 12% loan with no new interest (D2) may change the tax value of a concessional loan | A payroll or accountant question. I am not a tax adviser. | not checked | Ask your accountant, once. |
| X8 | Employee transferred to another company mid-loan | The change is refused ("belongs to another company"). | proven `:138` | Accept. |

**Persona usage bias**

| # | Scenario | Effect | Label | Recommend |
|---|---|---|---|---|
| U1 | The button exists only in Desk. An HR Manager who works only in the portal has no door. | Slice 095's Create deduction is also Desk-only, so DTC HR likely uses Desk for loans. | inferred | Accept. |
| U2 | HR types "ok" or "ok 12/12" as the note. Only length is checked. | The note is the control (D1, R-11). It can be empty of meaning. | proven (`_need_note`) | Accept; say so in the playbook. |
| U3 | HR in a hurry takes the by-hand route (tick Disabled, add a row). It sends no bell to colleagues and leaves the loan page wrong. | The controlled route is slower than the uncontrolled one. | proven (R-12 is open) | Log in the programme. |
| U4 | A Hindi-first employee reads an English bell with ₹ and "ending in Nov 2027". | Understood by numbers; low. All 585 users are on `en` today. | inferred | Accept. |
| U5 | A long loan can no longer be lowered by the button (accepted option a). HR meets "the most allowed here is 12". | A refusal HR cannot fix in the dialog. DTC loans run at most 12 months, so rare. | proven | Accept. |
| U6 | An employee who wants to pay **more** (to finish early) has no route; F4 refuses a rise. After a lowering HR cannot restore the old EMI either (the "current" EMI is the lowered one). | Honest, fails closed. | proven | Accept; playbook covers early payoff. |
| U7 | Two HR Managers press at once | Second is refused by the lock and `shown` check. | proven by reading; 06 and 05 N1 | Covered. |

**Persona psychology**

| # | Scenario | Effect | Label | Recommend |
|---|---|---|---|---|
| P1 | The HR bell names the borrower to every other HR Manager ("Kavita changed the monthly amount of Ramesh's loan."). At DTC that is four more people learning that Ramesh needed relief. | They can already read loans, so no new access. But it spreads one person's money trouble a little further. | proven text | Accept; consider "of a loan" with no name if a client objects. |
| P2 | The HR Manager who presses is named in everyone's bell. | Feels watched; that is the control you chose. Some HR may avoid the button (U3). | inferred | Accept. |
| P3 | The employee sees "HR changed your monthly amount". They asked, but nothing in the system says so. | Could read as imposed. | inferred | Reword to "Your monthly amount was changed on {date}" if you want. Tier 3. |
| P4 | Employees who do not know to ask get nothing (no portal route; D5). Frontline and phone-only staff are least likely to reach management. | Uneven treatment. | inferred | Accept now; this is why Piece C may come back. |
| P5 | The approver feels bypassed: an approved ₹5,176 over 6 months became ₹2,588 over 10 with a typed note. | Matters most where approver is not HR. | inferred | Ask: should the approver get the HR bell too? |
| P6 | The amount in the borrower's bell is on a phone lock screen. | Accepted as R-10. | proven | Accepted. |

## 4. Verdict: ready with listed gaps

**Why:** the money maths and every refusal are proven by tests that were broken on purpose, and every one of your decisions is in the code; the gaps are the unwalked Desk dialog, the DTC outside-payroll warning (X1), and four items that need your yes (differences 1, 2, 4, 5).

**Before you push to dev, I suggest:**
1. A person signs in as an HR Manager and walks the dialog on both doors, both choices ("Number of months", "Monthly amount"), both start months, and reads every message. Nobody has done this.
2. Decide differences 1, 2, 4 and 5 above.
3. Add the X1 line to the dialog (tier 3 wording), after asking Vaneet how DTC's payroll takes the EMI.

The slice has no prototype or brief. That is a process gap, not a code gap, and it means nobody checked the dialog against a drawing.

**Subtract pass:** I removed a worry about the 120-month fallback (the company maximum applies) and a point about the Loan Approver's own limit being re-run (a lower EMI does not raise exposure, only its length). I did not remove anything else.

## Open questions

| Question | Owner | Blocks |
|---|---|---|
| How does DTC's own payroll take the EMI, and in which month? | Vaneet / Surbhi | X1 wording; whether the fold-in rule is right for DTC |
| Confirm "no new interest" (D2)? | Surbhi | none; it is built |
| Confirm hard refusal for a slip in the start month? | Surbhi | none; it is built |
| Should a Loan Approver who is not an HR Manager get the bell? | Surbhi | P5 |
| Who walks the Desk dialog, and when? | Surbhi | push to dev |

## Assumptions
- `[ASSUMPTION]` DTC HR Managers read the Desk bell.
- `[ASSUMPTION]` The playbook's F&F gap G6 is still current (I did not read the F&F code).
- `[ASSUMPTION]` Your decisions as relayed by the coordinator are your words; reviewers did not see them either.
