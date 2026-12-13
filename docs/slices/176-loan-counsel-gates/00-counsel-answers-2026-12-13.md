# Counsel's answers on loans and advances — 13 Dec 2026

The user pasted these answers in chat on 13 Dec 2026. Counsel first answered our four questions. The user then told counsel how Alvora works today (see "How it works today"). Counsel replied with the product changes summarised under "Counsel's follow-up". The answers are in our own words; the quotes are counsel's.

## How it works today (what the user told counsel)
1. **Advances.** When an employee accepts an advance, the salary deduction is set up at once, from this month's salary. HR pays outside Alvora and records the date and the mode (cash or bank) separately. Until then, the employee's card says the payment has not been recorded. Loans start next month, once HR ticks Documents received.
2. **Old loans (slice 174, now the ALV-657 workbook).** HR uploads the balances. A second person confirms by typing the total from the books. Each row says "Signed sheet held: Yes / No". A "No" row is still deducted, with no fresh consent. The employee sees the loan on their card and is told to contact HR.
3. **No 50% check.**
4. **Nothing deletes old loan records.**

## Counsel's answers
1. **Deducting an advance before it is paid: unlawful** (Code on Wages 2019, s.18). No "recovery of advance" can exist until an advance has been paid. The trigger must be **actual payment confirmation**: a bank UTR / disbursal entry, or a signed cash-receipt timestamp recorded by HR. Never approval or acceptance alone. If payroll closes before the payment is recorded, the deduction moves to the next wage cycle.
2. **Old loans need a fresh written acknowledgment before the first deduction**, above all where no signed original exists (ss.18(2)(f), 21: proof of disbursal and agreed repayment terms). Counsel recommends a simple bilingual (English + local language) **"Legacy Loan Balance & Instalment Acknowledgment Slip"**: principal paid, balance left, monthly deduction. Collect a wet signature or a witnessed thumbprint before the first deduction is activated, mirroring the offline register sign-off. Counsel says DTC shop-floor staff "largely lack logins/email". *(Our note, 9 Dec, says all 495 can upload documents. Not re-checked.)*
3. **The 50% cap (s.18(3)) is the employer's duty in law.** Counsel advises Alvora to enforce it anyway: cap total deductions at 50% of Code-defined wages and carry the excess loan/advance instalment forward. **Out of scope for slice 176.**
4. **Retention: 5 years after the loan or advance is fully settled** (from the end of the final wage month), then archive or purge unless a dispute or audit hold applies. **Out of scope for slice 176.**

## Counsel's follow-up (product shape they suggested)
- **Advances.** Gate the deduction on the payment record (payment date + mode). If payroll runs first, hold the deduction and roll it to the next cycle. Counsel also suggested an employer setting "Allow advance deduction before payment is recorded", default OFF, with a warning and an audit log. *(Given answer 1, which says this is unlawful, Claude recommends not building that setting.)*
- **Old loans.** A "No" row comes in as "Pending Acknowledgment": shown in the ledger, no deduction. It is released when HR uploads a scan of the signed slip (which flips the row to Yes), or when an employee with app access taps "Confirm Balance & EMI". Counsel also suggested an HR override to deduct without a signature, logged. *(Claude recommends not building it: it contradicts answer 2.)*
