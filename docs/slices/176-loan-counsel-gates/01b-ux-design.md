---
slice: 176-loan-counsel-gates
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-13
status: draft, for the user's reaction
inputs: [00-counsel-answers-2026-12-13.md, 01-product-brief.md (with the user's decision of 13 Dec), 01a-ux-opportunities.md, 07-devops-inputs.md, slice 175 01b + prototype-v2]
prototype: prototype-v1/index.html (see "Prototype")
---

# 176 Loan counsel gates: UX design v1

Risk tier 1 (pay). Persona served: **HR Manager** (the doer) and **Employee** (told plainly). **CXO:** no change. **Frontline employee:** needs no phone action at all; the printed slip carries the consent.

## 1. What I read, and what I did not

- **Proven (read this session):** the brief and the user's decision; counsel's answers; `01a`; DevOps §1; slice 175 `01b` and `prototype-v2`; in `portal.js` the strings "Waiting for payment" (L15331), "HR has not recorded your payment of {0} yet." (L15491, L15510), "Started before Alvora" (L15302, L15389), the bottom note (L15581-15593); in `employee_advance_loans.js` the old-loan intro (L15), `record_dialog` (L150-170) and `hr_steps` (L172-215); in `old_loans_and_advances.js` the column help "Signed sheet held" (L123).
- **Not checked:** the running portal (no bench opened, no login, no screenshots), the Home reminder source, any production data. Every "today" below is read from code. The prototype draws; the code will do what the spec says. Where they could differ I say "drawn".
- Logins: none used. Tenant: none. All people are made up (Meena Rao, Ravi Kumar, Harpal Singh). Everything is tagged Sample.

## 2. The three biggest decisions

1. **One proof, asked in the one dialog HR already uses.** Record payment gains: bank reference (UTR) for a bank payment; a "signed cash receipt held" tick plus its date for cash. The same dialog shows, before saving, the month the deduction will start, or says the month is closed and names the next one. No new screen, no "go on anyway".
2. **The old loan on hold is a state on the form HR already has,** with two buttons, **Print acknowledgment slip** and **Confirm signed slip**. Confirm refuses without a date, a how-signed choice, a witness name for a thumbprint, and an attached scan or photo. The employee's card says "On hold" and asks nothing of them.
3. **Every card says, in the first line, what is and is not being taken from pay.** "Nothing is taken from your salary until HR records that you were paid." After payment: "Paid on 14 Dec 2026. ₹10,000 will come off your January 2027 salary."

## 3. Rung on the ladder

New code on screens that exist, plus the fields in the brief (bank reference, cash receipt tick and date, signed date, how signed, witness, scan) and one Print Format. **No new page, tab, dashboard, setting or job.** Rejected cheaper rungs: configuration cannot ask for proof; an existing field has no place for a UTR or witness.

## 4. How the four rules were met (ux-learnings P9)

- **Space:** HR dialogs are one column, 3 to 5 fields. Home gets one row per kind, not per person.
- **Sleek:** the same card, bar and chip pieces as slice 175. No new component.
- **Saves time:** actions on the right, on one line. Record payment and Confirm signed slip are single dialogs. The Home row opens the thing to do.
- **Exact facts:** each dialog shows the month and the money. No more.

## 5. Screens and exact words (the prototype draws every one of these)

Dates read "14 Dec 2026". Money reads "₹10,000". Buttons are on the right.

### 5.1 Employee card and Accept sheet (prototype screen 1; phone)

| State | Chip | Body (exact) |
|---|---|---|
| Accept sheet, advance | Sheet title "Accept this advance?" | Amount ₹10,000, Interest None. Bar: "**Nothing is taken from your salary until HR records that you were paid.** HR will then tell you the salary month it comes off." Buttons: **Accept**, Not now. Note: "Accept does not start any deduction. It tells HR you want the money." |
| Advance, accepted, not paid | Waiting for payment | "You accepted on 10 Dec 2026. **Nothing is taken from your salary until HR records that you were paid.**" Amber bar: "HR has not recorded your payment of ₹10,000 yet. If you have already been paid, tell HR." (the existing bar, kept) |
| Advance, paid | Paid on 14 Dec 2026 | "**Paid on 14 Dec 2026. ₹10,000 will come off your January 2027 salary,** in one go. No interest." Note: "HR wrote down the date and way you were paid: cash. If this is wrong, tell HR before payroll." |
| Loan, accepted, not paid | Waiting for payment | "HR has your documents (14 Dec 2026). **Nothing is taken from your salary until HR records that you were paid.** Your plan: ₹5,300 a month for 6 months, starting the month after HR records your payment." Amber bar as above. **No month table** until a payment is recorded (the table today lists months; it would promise dates) |
| Loan, paid | Paid on 14 Dec 2026 · Repaying | "**₹30,000 was paid to you on 14 Dec 2026, by bank transfer.** ₹5,300 a month will come off your salary, Jan to Jun 2027." Month table (Coming up). Existing bottom note kept |
| Old loan, on hold | On hold · Started before Alvora | "Your balance is ₹18,000. ₹3,000 a month was planned. **Nothing is being deducted from your salary yet.**" Bar: "HR will give you a slip to check and sign first. Nothing is taken from your pay until you have checked and signed. You do not need to do anything on this phone." |
| Old loan, released | Repaying · Started before Alvora | "HR confirmed your signed slip on 14 Dec 2026. **₹3,000 a month will come off your salary, from January 2027,** for 6 months." |

Reason for the old-loan wording: the person is not accused of anything. It is a check of figures, and refusing costs them nothing (brief §11, psychology).

### 5.2 HR Desk, Employee Advance (prototype screen 2)

Title row `HR-ADV-00042 [Submitted]`, button on the right, bar under it.

| State | Bar (exact) | Button |
|---|---|---|
| Advance accepted, not paid | "**Meena accepted on 10 Dec 2026. Deduction not started.** It starts when you record the payment." | **Record payment** |
| Loan, documents not received | "**Ravi accepted on 10 Dec 2026.** Tick Documents received when you hold the 2 cancelled cheques. This does not start the deduction. **Deduction not started.** It starts when you record the payment." | **Documents received** (was "Documents received, start deduction") |
| Loan, documents received | "**Documents received on 14 Dec 2026. Deduction not started.** It starts when you record the payment." | **Record payment** |
| Recorded, cash | "**Paid on 14 Dec 2026, by Cash.** Signed cash receipt held, dated 14 Dec 2026. **Deduction made:** ₹10,000 in one go from Jan 2027 salary." | none drawn (see ⚠ DECISION D2) |
| Recorded, bank | "**Paid on 14 Dec 2026, by Bank transfer.** Bank reference ICIC0098761. **Deduction made:** ..." | none drawn |

Form fields added (read-only; written only by Record payment): **Bank reference (UTR)** or **Signed cash receipt** (held, dated), beside Paid on and Paid by.

**Record payment dialog.** Help: "Write down what you have already paid to Meena. Alvora does not move money. The deduction starts only after you save this."
Fields: **Paid on** (starts today). **Paid by** (Cash, Bank transfer; none chosen). Then:
- Bank transfer: **Bank reference (UTR)**, text, required. Hint: "The reference on your bank statement for this transfer."
- Cash: tick "**I hold the signed cash receipt from Meena**", and **Date on the receipt** (starts today). Both required.
A line above the buttons, always visible:
- Open month: "**The deduction will start with the Jan 2027 salary** (₹10,000 in one go)." Loan: "... (₹5,300 a month, Jan to Jun 2027)."
- Closed month (amber): "**The salary for Jan 2027 is already closed.** The deduction will start with the Feb 2027 salary instead. Meena will see that month on the card." No override, no "go on anyway".
Buttons right: Cancel, **Record payment**. Success toast: "Payment recorded: paid on 14 Dec 2026, by cash. Deduction starts with the Jan 2027 salary. Meena's card now says so."

**Refusals** (shown inside the dialog, the dialog stays open, the button works again; the server's words win; each ends "Nothing was saved."):

| When | Words |
|---|---|
| No date | "Choose the date you paid Meena." |
| Future date | "The date cannot be in the future. Today is 14 Dec 2026. Choose today or an earlier day." |
| Before accepting | "The date cannot be before 10 Dec 2026, when Meena accepted. Choose that day or a later day." (loan: "...14 Dec 2026, when the documents were received...") |
| No mode | "Choose Cash or Bank transfer." |
| Bank, no UTR | "Enter the bank reference (UTR) for this transfer. A bank payment cannot be recorded without it." |
| Cash, no tick | "Tick that you hold the signed cash receipt. A cash payment cannot be recorded without it." |
| Cash, no receipt date | "Enter the date on the signed cash receipt." |
| Second click, already recorded | The existing words; no second deduction |

### 5.3 HR Desk, old loan on hold (prototype screen 3)

Chips: On hold · Started before Alvora. Replaces today's line "This is a record only. Nothing is blocked if the answer is No." (`employee_advance_loans.js` L15).
Bar (amber): "**On hold. Nothing is deducted until a signed acknowledgment slip is confirmed.** Harpal keeps his full pay while the loan is on hold. Print the slip, take it to Harpal, then confirm it here."
Buttons right: **Print acknowledgment slip** (outline), **Confirm signed slip** (primary).
Fields shown: Balance left, Monthly amount, Signed sheet held (from the import), Signed on, How signed, Witness, Signed slip (file), Deduction ("Not started").

**Confirm signed slip dialog.** Help: "Confirm only when you hold the slip Harpal has signed. The deduction of ₹3,000 a month starts after you save this."
Fields: **Date signed**; **How Harpal signed** (Signature / Thumbprint, with a witness); **Witness name** (needed for a thumbprint, optional for a signature); **Scan or photo of the signed slip** (file, required). Buttons right: Cancel, **Confirm signed slip**.

| When | Words (each ends "Nothing was saved. The loan is still on hold.") |
|---|---|
| No date | "Enter the date Harpal signed the slip." |
| Future | "The date cannot be in the future. Today is 14 Dec 2026." |
| No choice | "Choose how Harpal signed: signature or thumbprint." |
| Thumbprint, no witness | "A thumbprint needs a witness. Enter the witness's name." |
| No file | "Attach a scan or photo of the signed slip." |

Success: "Signed slip confirmed. The hold is lifted: ₹3,000 a month starts with the Jan 2027 salary. Harpal's card now says so."

### 5.4 The printed slip (prototype screen 4)

One A4 page, English with Hindi beside it. Print Format on Employee Advance. Contents, in order: title "Legacy Loan Balance & Instalment Acknowledgment Slip" and its Hindi; company; employee name and ID (**nothing else about the person**: no Aadhaar, no bank, no phone); principal paid; balance still to pay; monthly deduction and months; interest ("No interest" or the rate); first deduction (**printed as "from the next salary month after HR confirms this slip"**, because the month is not known at print time); the consent sentence; four boxes (signature; thumbprint, valid only with a witness; witness name and signature; date); "Read out to the employee in ___ by ___" with its Hindi; footer with slip number (the request's own number, so the paper matches the record, no new field) and print date. Body text is 13 px on screen and **must be 12 pt or larger in print** `[ASSUMPTION: the engineer sets the print size; I did not measure a printout]`.

Consent sentence, English (**⚠ COMPLIANCE: wording for counsel to approve**): "I have read these figures. They are correct. I agree that the monthly amount will be taken from my salary until the balance is paid. If any figure is wrong, I will tell HR before I sign. I may check the figures before I sign."
Hindi is in the prototype. **⚠ COMPLIANCE: machine-drafted. It needs a native reader and counsel's approval before any real slip is printed.** The prototype shows a banner for this that is not on the printed page.

### 5.5 HR Home and import preview (prototype screen 5)

Home "Needs you", each row with the button on the right, shown to the company's HR Manager only:
- "**Meena Rao accepted an advance of ₹10,000 on 10 Dec 2026, but payment is not recorded.** Nothing is deducted until you record it." [Open request]. This is the existing "accepted, no deduction" row with its new meaning (the user's decision: reuse, no new job). It stays until a payment is recorded.
- "**12 old loans are on hold** until the signed slip is back. Nothing is being deducted from them." [Open list]. One row per batch, not per person. It goes at 0. Open list = the standard Desk list filtered to on hold.
No dismiss on either (work owed). The existing "fully repaid" row is unchanged.

Import preview, under the table: "**2 loans have no signed sheet. They will be on hold: shown, but nothing is deducted** until you confirm a signed acknowledgment slip for each. Those employees keep their full pay meanwhile." A new "After confirming" column shows **On hold** or **Deducted** per row. The typed-total confirm step is unchanged and not redrawn.

## 6. Flow, states and the unhappy paths

Happy path A: accept, nothing taken, HR pays outside Alvora, HR records with proof, card says the month. Path B: import, "No" rows on hold, HR prints, employee signs on paper, HR confirms with scan, hold lifts, card says the month.
- **Empty:** Home has no row when nothing is waiting. (Home's existing "All clear" text stands.)
- **Loading and slow network:** Record payment and Confirm signed slip disable the button after one click and show "Saving..."; on a failure the dialog stays open with the server's sentence and the button works again. A double click makes one deduction (server guard, brief §13).
- **Closed month:** moves to next month and says so; never blocks.
- **No permission:** only an HR Manager sees these buttons (no greyed buttons). The employee never sees HR text.
- **Forgot to record:** Home row stays. The employee keeps seeing "Waiting for payment" with "tell HR".
- **A team of 400 / 412 slips:** one slip per click only; batch printing is later (OPS-2). Home shows one batch row.
- **Hindi:** screens stay English (ALV-462: all users are `en`). Only the slip is Hindi.
- **A leaver (Q5):** not drawn. The engineer's impact analysis decides; no screen is invented here.
- **A disputed balance (Q6):** it stays on hold. There is no screen. The slip says "If any figure is wrong, I will tell HR before I sign".

## 7. Accessibility and privacy

- Labels on every field; errors in `role="alert"` and focus moves to the field at fault; status in `role="status"`; focus visible; Escape closes dialogs. Tap targets 44 px or more and field text 16 px in the prototype (I read the CSS; I did **not** measure a render). Colour is never the only signal: every chip and bar has words.
- Privacy: the slip holds the least data (name, ID, the loan figures). The UTR and the scan are HR-only and not shown on the employee card (the card shows date and mode only). The scan is a signed paper with a signature or thumbprint: a **file permission check** for who can open it is for the security engineer (`hrms-security-privacy-engineer`). Nothing here shows one employee's loan to another. No reason-for-absence or ranking anywhere.
- Refusals: nothing forbidden crept in. No AI. No manager-watching view.

## 8. Checks before hand-off

- **Heuristics:** status visible (chips and bars say what is true); plain words; errors name the missing item and say nothing was saved; no way to skip the gate, so no "go anyway".
- **Persona walkthrough, HR:** record a cash advance: open request, Record payment, 3 fields plus a tick, save = 4 steps, after pay. Old loan: Print, sign on paper, Confirm with a scan = 3 screens. Employee: reads one card, no action.
- **Frontline bar:** an employee does nothing on a phone. HR's two dialogs are under two minutes. `[not tested with people]`
- **Plain-language test:** read once; the consent sentence is counsel's.
- **Red-team:** HR ticks "receipt held" for money never paid: the gate relies on HR's word; the card tells the employee the date, mode and month so they can object (the brief accepts this). Network drops mid-save: dialog stays open, nothing half saved (one save on the server).
- **Usability test plan (High impact):** 5 HR people at DTC; tasks: record a bank advance, record a cash advance with payroll closed, print and confirm an old-loan slip with a thumbprint. Success: all done unaided; nobody says "go anyway" is missing; each says the next salary month correctly. Changes the design if two people cannot say why a Confirm was refused.

## 9. ⚠ DECISIONS

| ID | Decision | Recommendation | Owner |
|---|---|---|---|
| D1 | **Which month does the deduction start in?** I drew "the next salary month after the record" for an advance (paid 14 Dec, Jan 2027) because your example said January; the code today uses "this month" for an advance and "next month" for a loan | One rule for both: the first salary month that is not yet closed, counting from the month after the record. **If you want December when December is open, say so** | `hrms-business-analyst`, Surbhi |
| D2 | **Change payment record after the deduction exists** (today's button). Not drawn | Keep the button only until a salary slip has taken the deduction; changing mode or date asks for the proof again and moves the deduction with it; after a slip, no change | `hrms-business-analyst` |
| D3 | **Slip words and Hindi** (⚠ COMPLIANCE) | Counsel approves the English sentence; a native reader checks the Hindi before the first real print | Surbhi to counsel |
| D4 | Who may open the scan (file permission) | HR Manager of the company only | `hrms-security-privacy-engineer` |

## 10. For the business analyst: acceptance criteria to write

1. Accepting an advance or loan makes no deduction. Record payment makes it, in the same save as the payment, or neither.
2. Bank needs a UTR. Cash needs the tick and its date. Each missing item refuses with the words in 5.2.
3. A closed first month moves the start to the next open month; the dialog says which; there is no override.
4. A double click gives one deduction.
5. A "No" old loan is On hold, shown on the card, the list and Home, with no deduction. Confirm signed slip refuses without date, how signed, witness for a thumbprint, and a file (words in 5.3), and lifts the hold in one save.
6. Employee card, accept sheet, HR bar and Home words as in 5.1 to 5.5; no month promised before payment is recorded.
7. The slip prints on one A4 page with only the fields in 5.4.
8. Import preview shows the on-hold count and per-row outcome.

## 11. Not in this slice (for you to decide later)

Batch printing, a loans-on-hold dashboard or CXO count, an app "Confirm Balance" button, a dispute screen, Punjabi, a push message to the employee (reuse an existing one only if the engineer finds it), a "slip printed on" date.

## 12. Subtract pass

Removed from my own draft: a "Slip printed on" field and a "printed" state (the request's own number is the slip number); a month table on a card before payment; a mode or language switch in the prototype. Kept: nothing else.

## Prototype

`docs/slices/176-loan-counsel-gates/prototype-v1/index.html`, one file, light and dark, laptop and a 390 px phone, no network. Screen and scene lists at the top. Syntax checked, and I clicked the cash refusal, the success toast and the thumbprint refusal in headless Chrome once with no script errors. **Not published as a viewable page:** I have no publish tool in this run. It also holds only made-up people. Parity: any later change to what it draws needs Surbhi's yes.

## The user's decision, 13 Dec 2026
"Go with this design, go with your recommendations." Prototype v1 is agreed, and it is what we build.
- **D1:** one rule for advances and loans. The deduction starts in the first open salary month after HR records the payment.
- **D2:** "Change payment record" works only until a salary slip has taken the deduction, and it asks for the proof again.
- **D3:** before any real slip is printed, counsel approves the English consent sentence and a native reader checks the Hindi. The prototype's Hindi is machine-drafted.
- **D4:** only the HR Manager of that company can open the signed scan.
