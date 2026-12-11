# 175 Loan one-click payout: UX design (lighter version)

Mode: design. Risk tier: **1 (it moves a deduction from pay)**. Date 11 Dec 2026. Branch `slice/175-loan-one-click-payout`, worktree 175, HEAD 7f38181d8.
Prototype: `docs/slices/175-loan-one-click-payout/prototype-v1/index.html` (self-contained, no network, all names and figures are Sample). Not published as an artifact: the session that ran me publishes it.
Read this session (proven): `01-product-brief.md` (incl. "Q4 result" and "Scope changed"), `01a`, `07` §1, `advance_loans.py` (`set_documents` L1061, `create_deduction` L1104, `page()` L924, `_loan_row` L374, `paid` flag L968), `employee_advance_loans.js` (whole), `ess/portal.js` L15363-15470, `ess/next-home.js` L1-60, slice 174's `01b` and prototype-v2 (tokens and card look).
**Not checked:** the running portal (no bench opened, no screenshots, no login). Everything below about "today" is read from code, not seen on screen. Where Home's "Needs you" gets its rows I read only the header of `next-home.js`; the row source (`home_api.get_home`, `home.needs`) was not opened.

**Worked example used everywhere:** Ravi, loan ₹30,000, EMI ₹5,300 x 6 months, Feb to Jul 2027. Asked 2 Jan, approved by Sakshi Verma 5 Jan, accepted 8 Jan, documents received 14 Jan, paid 15 Jan 2027.

## 1. Frame and persona check

HR Manager (Desk and ESS Home), on a laptop, month-end busy, wants to stop doing three steps in the right order. The employee (phone) wants to know where the money is.
- **HR Manager:** one tick starts the deduction; one small form writes down when and how they paid.
- **Employee:** the card says Waiting, then Paid on a date. No new action.
- **CXO:** no change. Not in scope: line manager, frontline Hindi (words are English, Hindi is later, ALV-462).
- **One-way rule:** HR's convenience does not make anything worse for the employee: the card never says "Repaying" before HR has written down that the money was paid (§4).

## 2. The three biggest decisions

1. **The tick starts the deduction. "Paid" is a separate fact HR writes down.** Nothing moves money in Alvora. Because the deduction starts before the money is recorded (user decision A1), the employee card says "Waiting for payment" until HR records "Paid on", even though the EMI months are already listed.
2. **One click, and nothing half-made.** The button names what it does ("Documents received, start deduction"). A bar above it shows the result in one line, so the click is safe without a pop-up. If anything stops it (a submitted salary slip for the first month, a missing salary component), **nothing is saved**, not even the Documents-received tick, and the words say how to fix it.
3. **The employee's Accept never fails because of the deduction.** For an advance, and for a loan when the company names no documents, Accept starts the deduction. If it cannot (a slip is already submitted), the Accept is kept and HR gets a row in Needs you (⚠ D1).

## 3. Evidence and benchmark

Competitors: **not re-benchmarked.** `01a` §2 and the brief §3 hold the competitor notes; all are `[recall - verify]`, none seen. Nothing from them changes this design. Not copying: paying through the payslip, bank pay, auto-submit (already refused in the brief).
Screenshots: none taken (see "Not checked").

## 4. What the person sees today and what changes (Fact: read in code)

| Surface | Today | Change |
|---|---|---|
| Desk form, HR menu (`employee_advance_loans.js`) | HR menu: Documents received, then Create deduction (dialog "First salary month"), then Documents returned. Stock Create > Payment | Primary button names the one next step. Preview bar above. No month field: the first month is the rule (loan next month, advance this month, ALV-644) |
| ESS loan card (`portal.js` ~L15424) | "HR will pay you X" until a deduction exists, then "Repaying" | New chips: Waiting, Waiting for payment, Paid on date. Repaying chip only after Paid on |
| ESS Home Needs you (`next-home.js`) | No loan row (not checked beyond the header) | Two kinds of row for HR (§6) |

## 5. Findings

| ID | Impact | Kind | Size | Sev. | Evidence |
|---|---|---|---|---|---|
| L1 | High | New | M | P2 | A card saying "Repaying" while HR has not recorded payment tells a person the money came. Needs "Waiting for payment" |
| L2 | High | Fix | S | P1 | An ALV-625 slip warning shown after something was saved would leave a half-made state; the check must come first |
| L3 | Medium | New | S | P2 | Nothing reminds HR about Documents returned (brief, proven by greps in `01a`) |
| L4 | Medium | Keep | | | The "slip already submitted" sentence (ALV-625), the two guards "already exists" (ALV-626) and `Create deduction` stay; the new tick reuses them |
| L5 | Medium | Keep | | | Card look from slice 174 (chip + "N of M paid" + month table) is reused |

## 6. Screens and exact words

All HR text is for the HR Manager. Dates read "15 Jan 2027". Buttons are on the right, one line.

### 6.1 HR on Desk: the request form (prototype: "HR on Desk")

Title row: `HR-ADV-00042 [Submitted]`, primary button on the right. Bar under it. Then fields: Employee, Request, Approved, Employee accepted, Company asks for (loan only), Documents received, Documents returned, Deduction, **Paid on**, **Paid by** (the two new fields, read-only on the form; written only by Record payment).

| State | Bar (exact) | Primary button |
|---|---|---|
| Loan, accepted, documents named, not received | "Ticking Documents received also starts the deduction: **₹5,300 a month, Feb to Jul 2027 (6 months).**" | **Documents received, start deduction** |
| Loan, after the tick | "**Documents received on 14 Jan 2027. Deduction made:** ₹5,300 a month, Feb to Jul 2027. Payment not recorded yet. Ravi's card says Waiting until you record it." | **Record payment** |
| Advance, after Ravi accepted | "**Ravi accepted on 8 Jan 2027. Deduction made:** ₹10,000 in one go from Jan 2027 salary. Payment not recorded yet. Ravi's card says Waiting until you record it." | **Record payment** |
| Paid recorded | "**Paid on 15 Jan 2027, by Bank transfer.** Deduction made: ..." | Change payment record (outline) |
| Fully repaid | "**Fully repaid.** The last EMI was in Jul 2027. Give Ravi his documents back, then tick Documents returned." | **Documents returned** |
| Advance accepted, deduction not made | "**Ravi accepted on 8 Jan 2027, but the deduction was not made.** A salary slip for Jan 2027 is already submitted (SAL-SLP-0123), and only HR can decide what to do. Use Create deduction. Nothing is deducted until you do." | **Create deduction** (the existing button and its existing month dialog; unchanged) |

Toast after the tick: "Done. Documents received and deduction made: ₹5,300 a month, Feb to Jul 2027."
No button is drawn where the rule says no: an opening-balance row (slice 174, "Started before Alvora") has no Paid on, no Paid by and no button; a company that names no documents has no "Documents received" step; a request not yet accepted has none of these.

### 6.2 Record payment (dialog; Desk)

Title "Record payment" ("Change payment record" when one exists). Help: "Write down what you have already paid to Ravi. Alvora does not move money. Ravi will see this date on his card."
Fields: **Paid on** (date, starts at today), **Paid by** (two radios, none chosen: Cash, Bank transfer). Buttons right: Cancel, **Record payment**.
Toast: "Payment recorded: paid on 15 Jan 2027, by bank transfer. Ravi's card now says Paid on 15 Jan 2027."
Rules: date not in the future; not before the day the documents were received (loan with documents) or the day the employee accepted (advance, loan without documents). Saved through a document save, so a history row is kept (the existing `_write`).

### 6.3 Errors (each says what is wrong and how to fix it; focus moves to the first one)

| When | Words |
|---|---|
| Date missing | "Choose the date you paid Ravi." |
| Date in the future | "The date cannot be in the future. Today is 15 Jan 2027. Choose today or an earlier day." |
| Date too early | "The date cannot be before 14 Jan 2027, when the documents were received. Choose 14 Jan 2027 or a later day." (advance/no-documents: "...8 Jan 2027, when Ravi accepted...") |
| Paid by missing | "Choose Cash or Bank transfer." |
| Slip for the first month already submitted (HR ticks) | Dialog **"A salary slip for that month is already submitted"**: the ALV-625 sentence (kept word for word, with "tick Documents received" in place of "create the deduction"), then "**Nothing has been saved yet.** Documents received is not ticked." Buttons: **Go back** (main), Go on anyway. "Go on anyway" saves the tick and the deduction together |
| Salary component missing | Dialog **"Could not start the deduction"**: "The salary component Loan Recovery is missing, so no deduction can be made. Ask your system administrator to add it, then try again. **Nothing was saved.** Documents received is still not ticked, so you will not be left half done." Button OK |
| Second click, or another HR already ticked | The existing words: "The documents are already marked as received." Reload the form. No second deduction (ALV-626 guard) |

These are the server's words; the page shows them, it does not invent its own. Raw errors are never shown: anything else gives "Something went wrong. Nothing was saved. Reload the form and try again. If it happens again, tell your administrator." (not drawn; one sentence).

### 6.4 HR on Home: Needs you (prototype: "HR on Home")

One strip, two kinds of row, each with **Open request** on the right:
- "**Ravi Kumar's loan of ₹30,000 is fully repaid** (last EMI Jul 2027). Give back the documents, then tick Documents returned." Shown only for a loan with documents, received, not returned, last EMI month over (the server's own "closed" test in `_loan_row`). It goes when Documents returned is ticked. No dismiss (ux-learnings, 083: work owed has no dismiss).
- "**Meena Rao accepted an advance of ₹10,000, but no deduction was made.** A salary slip for Jan 2027 is already submitted. Open the request to decide." Goes when a deduction exists, or the request is closed.
Empty: "All clear. Loans fully repaid with documents still to give back, and accepted advances with no deduction, show here."
Shown to an HR Manager of the company only, never to the borrower; names appear because HR already sees them on the Desk form. No new number or badge (Home's rule D-1). More than 5 rows: the existing Home footer "Showing 5 of N".

### 6.5 Employee card, ESS portal "Request Advance" (prototype: "Employee")

Phone first. Same card as slice 174: title, chips on the right, one short body.

| State | Chips | Body (exact) |
|---|---|---|
| Loan, accepted, waiting for documents | Waiting | "Approved by Sakshi Verma on 5 Jan 2027. You accepted on 8 Jan 2027." "**Next:** give HR your 2 cancelled cheques. HR pays you after that." "Your EMI is ₹5,300 a month for 6 months, from Feb 2027 to Jul 2027. It is set up when HR has your documents." |
| Loan, documents received, payment not recorded | Waiting for payment | "HR has your documents (14 Jan 2027). Your EMI is set up: **₹5,300 a month, Feb to Jul 2027.**" Amber bar: "HR has not recorded your payment of ₹30,000 yet. If you have already been paid, tell HR." Month table (Feb to Jul, all "Coming up"). Bottom note |
| Loan, paid, repaying | Paid on 15 Jan 2027 · Repaying | "₹30,000 was paid to you on 15 Jan 2027, by bank transfer." "₹5,300 a month", progress bar, "**1 of 6 paid.** Still to pay back: ₹26,500. As on 18 Mar 2027." Month table (Done / Due this month / Coming up). "The date and way of payment are written down by HR. If they are wrong, tell HR." Bottom note |
| Advance, waiting | Waiting for payment | "You accepted on 8 Jan 2027. The deduction is set up for Jan 2027, in one go. No interest." Amber bar as above. Note: "Note: the advance above is deducted in one go from that month's salary." |
| Advance, paid | Paid on 9 Jan 2027 · Deducted | "₹10,000 was paid to you on 9 Jan 2027, by cash." Then the existing "Advance Recovery" sentence. Same note |
| Old loan (slice 174) | Repaying · Started before Alvora | No payment line, no "Waiting". "Started 1 Aug 2026. No payment line: this loan was paid before Alvora." plus the 174 card |

Bottom note, word for word: **"Note: each month's EMI above is deducted from that month's salary."** The phrase "will be taken from your salary" is not on any employee screen; the month table's status words are Done, Due this month, Coming up (today's table says "Will be taken from your salary": that wording changes in this slice, a small edit to `portal.js`).
"Why ₹5,300?", the accept and decline sheets and the fully-repaid state are unchanged and not redrawn. One edit to the **Accept** sheet: it gains the first month in its existing sentence ("Your EMI starts with the Feb 2027 salary"), and that sentence is where the employee learns that accepting starts the deduction.

## 7. Flow

```mermaid
flowchart TD
  A["Ravi accepts (8 Jan)"] --> B{"Loan and the company names documents?"}
  B -- No, or an advance --> C["Accept starts the deduction"]
  B -- Yes --> D["Card: Waiting. HR collects documents"]
  D --> E["HR ticks Documents received, start deduction (14 Jan)"]
  E --> F{"Slip for the first month already submitted?"}
  F -- Yes --> G["HR sees the warning. Go back: nothing saved. Go on anyway: both saved"]
  F -- No --> H["Tick and deduction saved together"]
  G --> H
  C --> I{"Deduction possible?"}
  I -- No --> J["Accept kept. HR gets a Needs you row"]
  I -- Yes --> K["Card: Waiting for payment"]
  H --> K
  K --> L["HR pays outside Alvora, then Record payment (15 Jan)"]
  L --> M["Card: Paid on 15 Jan 2027, Repaying"]
  M --> N["Feb to Jul: each slip takes ₹5,300"]
  N --> O["Aug: Needs you row. HR gives documents back, ticks Documents returned"]
```

## 8. States, honest and not drawn in full

- **Loading / network lost on a tick or Record payment:** the buttons stay as they are and show the server's words; a timeout says "It may have gone through. Reload the form to check before you try again" (ux-learnings: a timeout does not mean nothing was sent). The second-click guard is the server's (ALV-626 and "already received").
- **Empty Needs you:** drawn. **Long names:** wrap (`overflow-wrap:anywhere`). **A team of 400:** Needs you shows 5 and "Showing 5 of N".
- **Employee with no payment record on an old request:** see ⚠ D4.

## 9. Accessibility and privacy

- WCAG 2.2 AA, measured/designed in the prototype: every input has a visible label; the radios are a `fieldset` with a legend; dialogs have `role="dialog"`, `aria-modal`, Escape closes; errors have `role="alert"`; chips carry words as well as colour; buttons 44 px high, date field 48 px, field text 16 px. Measured: no sideways scroll at 390 px in all 13 scenes. **Not measured:** tap targets and text sizes by script, 200% zoom, the keyboard order on the real Desk form.
- **Privacy:** Paid on and Paid by are money facts about one person: visible to that employee and to the HR Manager of their company, as the request already is. No manager or CXO sees them. The Needs you rows name people, so they go only to HR Managers of that company. No new personal data is collected. The security agent should confirm the new fields are covered by the existing field rights (`employee_field_rights` was not read).

## 10. What the analyst must turn into acceptance criteria

1. Tick (loan, documents named) saves Documents received **and** the deduction in one transaction; if either fails, neither is saved. Same for the employee's accept (advance; loan with no documents named), except that a failed deduction does not undo the Accept (D1).
2. First month: loan next month, advance this month (ALV-644); no month field on the new button. `Create deduction` stays for the fallback.
3. A submitted slip for the first month: HR tick shows the warning before anything is saved; Go back saves nothing. A slip for an earlier month is refused as today.
4. Record payment: two fields (date, Cash / Bank transfer), both required, date rules in §6.3, history row kept, only an HR Manager of the company who is not the borrower. Never offered on an opening-balance row.
5. Card states in §6.5, including "never Repaying before Paid on" and the bottom note word for word.
6. Reminder row: loan with documents, received, not returned, last EMI month over; and advance/loan accepted with no deduction. Neither is dismissible; both go on the work being done.
7. Every refusal in §6.3 uses the stated words and is written to the security log where it is a permission or integrity refusal.
8. The `paid` flag read from `paid_amount` (L968) must also be true when Paid on is set (Full and Final, decision A3).

## 11. Heuristics, frontline bar, red-team (one line each)

- Visibility of status: bar, chips and "Waiting for payment". Error prevention: check before save, no half-made state. Recognition: button names its result. Consistency: ALV-625 words and the 174 card reused.
- **Frontline bar:** the employee does nothing new. HR: tick, then (later) one small form. Under two minutes.
- Red-team: brand-new HR (button names the result); a double click (server guard); the slip run ahead of the month (warning, or Needs you row for an accept); a borrower who left (existing refusal); a wrong Paid on date (Change payment record, history kept).
- **Usability test (five HR people, High impact):** task 1 "start the deduction for Ravi", task 2 "write down that you paid him in cash on 15 Jan", task 3 "Ravi says he has not been paid; what do you check?". Success: all three without help. A test that shows people expect the preview to be a confirm button would change §6.1.

## 12. Not in this slice (for you to decide)

Hindi words; a "payment not recorded" reminder (see D3); a month field on the tick; a list of unrecorded payments; a CXO number; paying through the slip.

## 13. Decisions

| ID | Decision (my recommendation first) | Owner |
|---|---|---|
| ⚠ D1 | The employee's Accept is kept even if the deduction cannot be made; HR gets a Needs you row and uses the existing Create deduction. Alternative: refuse the Accept and tell the employee to ask HR. I recommend keeping it: an employee cannot fix a payroll problem, and a refused Accept can lapse the loan at the deadline. | Surbhi |
| ⚠ D2 | The tick has **no month field**; the first month follows the rule. A person who needs a different month uses Create deduction (kept for that). Alternative: show the month in the bar and let HR edit it. | Surbhi |
| ⚠ D3 | **No reminder for "payment not recorded"**, because the brief asked only for Documents returned. Risk: HR forgets Record payment and the employee's card stays on Waiting for payment, the same forgetting this slice sets out to remove. I recommend adding it as a third Needs you row if, after a month, any card stays Waiting for 3 or more days. It uses the same strip. | Surbhi, PM |
| ⚠ D4 | **Requests that already have a deduction but no payment record** would show Waiting for payment to the employee. Q4 shows DTC production has 0 Employee Advances (proven). **Grace's count of such requests: not checked.** Before release, count them on both tenants; if any exist, HR records payment for each, or the card shows "Paid" with no date. | Engineer, then Surbhi |

Small calls I made myself (reversible, reuse an existing pattern): the slip warning on the tick reuses ALV-625's words; Record payment can be changed afterwards, with history kept; the button text names its result; the table statuses are Done, Due this month, Coming up.

## 14. Subtract pass

Removed: a month field on the tick, an "undo the tick", a Payment dialog on the employee side, a list or filter of unrecorded payments, a "Paid" chip for opening-balance rows, a new Home card (one more row kind in the existing strip), Hindi. Kept: preview bar, one primary button, one two-field dialog, two row kinds, two new chips.

## Design agreed (11 Dec 2026, the user: "go with this design with your recommendations")
Prototype-v1 agreed, with D1 keep the accept when the deduction fails, D2 no month field on the tick, D3 no "payment not recorded" reminder for now (add if cards stay Waiting 3+ days), D4 accepted. Plus the per-company setting "How a loan payout is recorded" (see brief) — drawn in prototype-v2.

## 15. v2: how a loan payout is recorded is a company setting (11 Dec 2026)

Prototype: `docs/slices/175-loan-one-click-payout/prototype-v2/index.html`. v1 is unchanged inside it; v2 adds the "HR on Company settings" view and a "Company option" switch in the review bar (the switch is scaffolding, not product).
Where it lives (Fact, read in `advance_loans.py` L176-195): loan policy is a set of Custom Fields in the **"Advances and loans" section of the Company form** (Desk). The new setting is one more group in that section, not a new screen. Seen by an HR Manager or System Manager of that company.

**Setting (exact words).** Heading "How a loan payout is recorded". Help "Choose one. It applies to every loan and advance of this company."
- **HR records the paid date** (default): "You pay outside Alvora. Then you write down the date and Cash or Bank transfer on the request. Nothing is added to your accounts."
- **Make a draft payment for accounts**: "Ticking Documents received also makes a draft payment for your accounts team to check and submit. The paid date then comes from the submitted payment."
When the second is chosen, a warning bar "Choose this only if your accounts are kept in Alvora. If they are kept elsewhere, accounts will have nothing to check." and two required fields, **Paying account** and **Mode of payment**.
Errors: "Choose the paying account. A draft payment cannot be made without one." / "Choose the mode of payment. A draft payment cannot be made without one." / "The account Cash - Other Company belongs to another company. Choose an account of Sample Retail Ltd."
Saved: "Saved. From now on, ticking Documents received also makes a draft payment from Cash - Sample (Cash) for accounts." (or "Saved. From now on, HR writes down the paid date and how it was paid.")
Foot: "A change applies to loans and advances started from now on. Ones already paid, or already waiting, keep the way they were made." `[ASSUMPTION]` for the analyst to confirm.

**HR Desk, company on "draft payment":**
- Preview bar: v1 sentence + "It also makes a draft payment of **₹30,000 from Cash - Sample** for accounts."
- After the tick: "...Deduction made: ₹5,300 a month, Feb to Jul 2027. Draft payment PE-00017 waiting for accounts. Ravi's card says Waiting until accounts submit it." Form shows **Payment: Draft PE-00017, waiting for accounts**. **No Record payment, no Change payment record.** One outline button, **Open draft payment**.
- Submitted: "**Paid on 15 Jan 2027, by Cash.** Payment PE-00017 submitted by accounts. Deduction made: ..." Paid on and Paid by come from the payment and are not editable.
- Advance: same, with PE-00018.
**Employee card:** chip "Waiting for payment" with "Your payment of ₹30,000 is waiting for accounts to submit it. If you have already been paid, tell HR." Then "Paid on 15 Jan 2027" and "The date and way of payment come from the payment that accounts submitted. If they are wrong, tell HR." Everything else as in §6.5.

**Not drawn here (for the analyst and the security agent):** the draft is made in the same transaction as the deduction (a failed draft saves nothing); the refusal when a company has no accounts in Alvora; an accounts user deleting the draft (HR sees "The draft payment was deleted" and a button to make another; proposal, not agreed). Paying through the payslip or the bank file stays out of this slice.
