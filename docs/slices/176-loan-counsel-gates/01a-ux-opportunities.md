# 176 Loan counsel gates: UX opportunities scan

Mode: opportunities scan. Date 13 Dec 2026. Worktree `.claude/worktrees/176-loan-counsel-gates`, branch `slice/176-loan-counsel-gates`.
Legal driver: `00-counsel-answers-2026-12-13.md`. This is a compliance fix, not a new feature.

**What I checked.** Proven = I read it in code or docs this session. Inferred = my reading of it. Not checked = I did not look.
- Proven (read): `advance_loans.py` (`_payout` L1104, `record_payment` L1503), `public/js/employee_advance_loans.js`, `public/js/ess/portal.js` L15331-15595, `advance_opening.py` (column "Signed sheet held (Yes / No)" L63, L366-391), slice 175 `01b` and slice 175 `01a`.
- **Not checked: the running portal.** No bench opened, no login, no screenshots. Every "today" below is read from code, not seen on screen. Not opened: the HR Home reminder source (`next-home.js` / `home_api`), the slice 174 and ALV-657 design files, and the old-loan card text in `portal.js` for "contact HR" (my grep did not find it, so I cannot quote it).

## 1. What the person sees today, and what has to change

**Change 1: the deduction starts when HR records the payment, not at accept.**

| Surface | Today (proven, from code) | Change |
|---|---|---|
| Employee card, advance | Accept makes the deduction at once. Chip "Waiting for payment" and amber bar "HR has not recorded your payment of ₹X yet. If you have already been paid, tell HR." (`portal.js` L15488-15511). The month table already lists the deduction month | Say plainly that **no deduction starts until HR records your payment**. Remove the month and "deducted in one go" wording until a payment is recorded. After payment, show the month it will be taken |
| Employee card, loan | Same: "Your EMI is set up: ₹5,300 a month, Feb to Jul" while still "Waiting for payment" | EMI months shown as "planned, starts after HR records your payment". The slice 175 bottom note ("each month's EMI above is deducted from that month's salary") is true only after payment |
| Employee Accept sheet | Says the EMI starts with a named salary month (slice 175 §6.5) | Reword: the deduction starts only after you are paid. Drop the "starts with the Feb 2027 salary" promise |
| HR Desk bar and button (`employee_advance_loans.js` L182-211) | Tick: "Documents received, start deduction". Advance bar: "**Deduction made:** ₹10,000 in one go from Jan 2027 salary. Payment not recorded yet." Button "Record payment" | The tick **no longer starts the deduction**. Button "Documents received". The bar says "Deduction not started. It starts when you record the payment." **Record payment** becomes the step that starts it |
| Record payment dialog (L153-168) | Two fields: Paid on, Paid by (Cash / Bank transfer). Help: "Alvora does not move money" | Add one required field: **Bank reference (UTR)** for bank transfer, or **Signed cash receipt held** (a tick, with the date of the receipt) for cash. Success toast adds: "Deduction starts with the {month} salary" |
| If payroll closed first | Not handled today: a submitted slip for the first month gives the ALV-625 warning at the tick | At Record payment, if the first month's slip is already submitted, the deduction moves to next month. HR sees "Salary for Jan 2027 is already closed. The deduction will start with Feb 2027." No "Go on anyway" |
| HR Home "Needs you" | Slice 175 has two rows: fully repaid with documents, and accepted with no deduction. D3: no row for "payment not recorded" (agreed 11 Dec) | The second row's meaning flips: "accepted, deduction not made" is now normal. **Reopen D3**: add "Paid but not recorded" so a forgotten Record payment is not silent. Home source not checked |

**Change 2: old loans with "Signed sheet held = No" are on hold.**

| Surface | Today (proven) | Change |
|---|---|---|
| Import screen / workbook (`advance_opening.py`) | Column header "Signed sheet held (Yes / No)". Desk intro says: "Signed balance sheet held: No. This is a record only. Nothing is blocked if the answer is No." (`employee_advance_loans.js` L15) | Header unchanged. Add a line under the preview: "**N loans have no signed sheet. They will be on hold: shown, but nothing is deducted** until HR confirms a signed acknowledgment slip." The confirm step (typed total) is unchanged |
| Desk form, old loan | The words above | "**On hold. No deduction until a signed acknowledgment slip is confirmed.**" Buttons: **Print acknowledgment slip**, **Confirm signed slip** (date signed, "wet signature" or "witnessed thumbprint", name of the witness). Confirming flips Signed sheet to Yes and starts deductions |
| Employee card, old loan | Chip "Repaying · Started before Alvora" | Chip "**On hold**". Body: "Your balance is ₹X. Nothing is being deducted from your salary yet. HR will give you a slip to check and sign first." Shop-floor employee needs nothing on a phone |
| HR Home | Not checked | One row per batch, not per person: "12 old loans are on hold until the signed slip is back" with **Open list**. Remove when 0 |

Money fact: a loan on hold means the employee keeps full pay while it is held. That is the safe side for the employee. The cost falls on HR and the company (recovery waits). Say it plainly to HR.

## 2. How others do it (honest about depth)

Two web searches on 13 Dec 2026. I read search summaries only. I did not open the full pages or see any product screen. No trial account.
- **Keka (read, help.keka.com, via search summary):** a "Disbursal Mode" per loan category: paid with payroll, or paid outside payroll with a separate bank statement. EMI start month is chosen by HR when adding a loan. Ongoing loans (disbursed before Keka) are loaded and recovered through payroll. I found **no** gate that blocks deduction until disbursal is recorded, and **no** signed-acknowledgment step. Inferred: neither exists. Not proven.
- **Zoho Payroll (read, zoho.com help, via search summary):** HR enters a "Repayment Start Date" by hand; loans from a prior payroll go in as a "Loan Opening Balance". Same finding: no payment-recorded gate and no acknowledgment slip that I could find.
- **greytHR, Darwinbox:** **not checked** this session. Slice 175 `01a` has a line on them, marked recall.
- **Reading:** the market treats the start month as a date HR types. A gate tied to a payment record, and a printed acknowledgment for imported loans, is something I did not find in either. So this is a legal need first, not a competitive gap. `[ASSUMPTION]` they would build it if their counsel asked.

## 3. Ideas by persona

| Persona | Idea | Job it serves | In this slice? |
|---|---|---|---|
| Employee, phone | Card says in words what is and is not happening: "Not deducted yet" / "On hold" | Understand every number that touches pay | **In** |
| Shop-floor employee, no phone or login | Everything is on the **printed slip** plus a word from HR. No app action needed. Do not require "Confirm Balance & EMI" on the app (counsel's alternative) | Be able to consent without a login | **In** (slip). App confirm button: **later** |
| HR Manager | One printable slip per employee, and a **batch print** for a whole import ("print 12 slips") | HR collects signatures at the shop-floor in one visit | **In**: per employee. Batch print is the same page repeated; only if cheap. Else later |
| HR Manager | A list of on-hold loans, with "slip printed on" and "signed on" | Chase what is missing | **Later**: reuse Home row and the standard Desk list filter first |
| HR Manager | Record payment asks for UTR or cash receipt in the same dialog | One step, one proof | **In** |
| Loan approver (line manager or HR approver) | No change. Approval no longer implies deduction. Approval text should not promise a month | Approve with the right expectation | **In** (words only) |
| CXO | No change. A "loans on hold" count is possible but adds nothing the counsel asked for | | **Later**, not asked |

## 4. The printed slip: what it must hold

Counsel's wording: "Legacy Loan Balance & Instalment Acknowledgment Slip", bilingual, wet signature or witnessed thumbprint, before the first deduction. Contents (proposal):
1. Company name, employee name and employee ID. Nothing else about the person. No Aadhaar, no bank details (privacy rule: least data).
2. **Principal paid to you**, **balance still to pay**, **monthly deduction**, number of months left, first deduction month. Interest shown as "No interest" or the rate, as the loan has.
3. A plain sentence in both languages: "I have read these figures. They are correct. I agree that the monthly amount will be taken from my salary until the balance is paid." And: "If any figure is wrong, I will tell HR before signing."
4. Signature box, **thumbprint box**, **witness name and signature**, date. Thumbprint is valid only with a witness: the form says so.
5. A small slip number and the print date, so the signed paper can be matched to the record.
6. Font large enough to read (12 pt minimum); one A4 page.

**Language.** English plus **Hindi** is the realistic pair for DTC (Punjab, Haryana, Delhi). Hindi text on the slip must be reviewed by a native reader, and the legal sentence by counsel, because the sentence is the consent. Hindi on screens does nothing today (ALV-462, all users are `en`), so only the slip needs it.
⚠ **Question for the user:** add **Punjabi** (Gurmukhi) as an option for Punjab branches? Recommendation: Hindi only in this slice; Punjabi as a later per-company choice if Punjab shop-floor staff cannot read Hindi. Counsel said "local language", which could mean either.

## 5. What not to copy or build

- **Counsel's "allow deduction before payment is recorded" setting and HR override without signature.** They contradict counsel's own legal answer. Not built.
- **A new tab, dashboard or settings screen.** Both changes fit the existing Desk bar, the Record payment dialog, one Home row and one print format.
- **Employee-side "Confirm Balance & EMI" button.** It needs a login that shop-floor staff may lack, and it makes the consent a tap on a phone. Later, if at all.
- **Out of scope per brief:** 50% cap, retention.

## 6. Questions for the user (smallest first)

1. Punjabi on the slip as well as Hindi? (§4)
2. Cash: is a tick "signed receipt held" enough, or must HR attach a scan of the receipt? Counsel says "signed cash-receipt timestamp". My default: a tick plus date, no upload (smaller; DTC already has document upload for other things).
3. What should happen to **advances and loans already deducted in Dec 2026** (deduction made, no payment recorded)? Slice 175 D4 says DTC production had 0 Employee Advances on 11 Dec, so likely none: **not re-checked**. The engineer should count before release.
4. Reopen slice 175 D3 (a "paid but not recorded" reminder)? I recommend yes, because the deduction now depends on it.

## 7. Subtract pass

Removed from my own list: a loans-on-hold dashboard, a CXO count, an app confirm button, a new settings page, per-employee language choice, a scan upload for the cash receipt. Kept: the words, one new field, one print format, one Home row.
