# 175 Loan one-click payout: product brief

Date 11 Dec 2026. Risk tier: **1 (it moves money)**. Author: PM agent. Status: for Surbhi to approve, change or drop.
Read: worktree `175-loan-one-click-payout`, HEAD 9bca6f694 (the same SHA the DevOps note gives for origin/dev). **I could not run `git rev-list` or fetch: I had no shell in this run.** So "this checkout is current" is *not checked by command*. Also read: `01a`, `07` §1, `advance_loans.py` (lines 1036-1190 and the constants), and slice 174's spec (not on dev).

## 0. Worked example (read this first)

Ravi at DTC borrows a loan of Rs 30,000. EMI is Rs 5,300 a month for 6 months, Feb to Jul 2027.

1. Ravi asks for the loan on his phone. The approver approves it. Ravi accepts it on his phone.
2. Ravi brings his documents. HR ticks **Documents received** (one click).
3. Alvora now does two things in the same click. It makes a **draft** payment of Rs 30,000 to Ravi. It also sets up the deduction of Rs 5,300 a month from his salary, Feb to Jul. (Loan: first month is next month. Advance: first month is this month.)
4. Before the click goes through, HR sees one line: "Pays Rs 30,000 from <account>. Deduction Rs 5,300 a month, Feb to Jul 2027, 6 months."
5. Accounts opens the draft payment, checks it and submits it. This stays a human step. Ravi's card changes from "Money on its way" to "Paid on 14 Dec".
6. Feb to Jul: each salary slip takes Rs 5,300. Nobody types anything.
7. After the July slip, Alvora puts one line on HR's Home: "Ravi's loan of Rs 30,000 is fully repaid. Tick Documents returned."
8. HR gives the papers back and ticks **Documents returned**. Done.

```mermaid
flowchart TD
  A["1. Ravi asks, approver approves, Ravi accepts"] --> B{"Does the company ask for documents?"}
  B -- Yes --> C["2. HR ticks Documents received"]
  B -- "No (and always for an advance)" --> D["Ravi's accept is the trigger"]
  C --> E["3. Alvora makes the draft payment and the monthly deduction together"]
  D --> E
  E --> F{"Paying account set and a salary slip not already made?"}
  F -- No --> G["HR is told in plain words what to fix. Nothing is made."]
  F -- Yes --> H["4. HR saw the one-line preview; draft payment exists"]
  H --> I["5. Accounts checks and submits. Ravi sees Paid on date"]
  I --> J["6. Salary slips take the EMI each month"]
  J --> K["7. After the last slip, HR gets a reminder"]
  K --> L["8. HR ticks Documents returned"]
```

## 1. Job to be done

Surbhi's words (11 Dec): *"I wish to understand how can we automate the payment entry in case it is deducted from the salary itself to avoid the following manual steps: Documents received, Create Payment, Create deduction, Documents returned."* Then: *"yes, start the one-click payment slice with draft payment."*

As the one HR person who also does the accounts, when an employee's loan is cleared to be paid, I want one tick to make the payment and the deduction together, so I do not run four steps over three screens in the right order.

- **Persona: HR Manager** (single company, economic buyer's proxy).
- **Employee:** gets a status line, "Money on its way" then "Paid on date". Nothing else changes for them.
- **CXO:** no change.

## 2. Current pain (story, no statistic)

Proven in code: four human steps today. HR ticks Documents received. HR makes the payment from Create > Payment. HR clicks Create deduction and picks a month. After the last EMI, HR ticks Documents returned. The server refuses a payment before accept or before documents, so a wrong order costs a retry. Nothing reminds HR about Documents returned (the DevOps note and `01a` found no reminder code; I did not run a wider search). Baseline unknown: no count of how often payment or deduction is forgotten or made in the wrong order. **Measure first.**

## 3. Competitors (all `[recall - verify]`; no trial accounts, nothing seen)

| Capability | What others do | Label | What we do |
|---|---|---|---|
| Loan, EMI, recovery in payroll | Keka, greytHR, Darwinbox, Zoho keep the EMI in payroll | recall | Same, already built (095) |
| Paying out | Mostly through payroll or recorded outside. RazorpayX Payroll can pay from its own banking | recall | A **draft** Payment Entry that accounts submit |
| Loan Disbursement | Frappe HR Lending has a Loan Disbursement made from the loan. Not installed here | recall | Not used. Employee Advance is our base |
| Documents returned tracked | Not known for any | recall | A reminder after the last EMI |

**What we will NOT do that others do:** pay through the payslip (offered, not chosen), auto-submit the payment, or connect to a bank. Why that is better for the user: accounts still checks every rupee that leaves, and a small MSME with one HR-and-accounts person keeps a clear hand on money.

## 3a. Three ways, and could we skip it

| | Idea | Verdict |
|---|---|---|
| Conventional | Pay via payslip with the EMI | Not chosen by Surbhi |
| Better | **One tick makes a draft payment and the deduction together** | **Proposed** |
| Reimagined | Bank-pay from Alvora | Refused: removes accounts' check, needs a bank link |
| Build nothing | Keep four steps, add a checklist | Rejected: the pain is the order and the forgetting, a checklist does not fix it |

**Rung on the ladder: new code (rung 4)**, inside the existing `set_documents` call (OPS-1), plus **one Custom Field pair on Company** (paying account, mode of payment) = customisation (rung 3). Rejected below it: configuration alone cannot make a document, and standard Frappe has no "make the Payment Entry when a custom check is ticked". No new DocType, hook, queue or app.

## 4. Kano class (proxy) and demand

- **Attractive** for the single HR-and-accounts person; for a company with a payroll clerk it is **Performance**. Label: **proxy**. Not surveyed.
- **Demand evidence: seen, one source.** Surbhi's own words of 11 Dec, from running DTC's loans. No ticket count, no second customer. **Needs validation:** ask HR at DTC how many loans per month and how often a step is missed. Evidence that would change the class: if DTC pays loans in cash outside Alvora (Q4), this is Indifferent for them.

## 5. Persona enhancements through the portal

| Persona | Idea | In? | Why |
|---|---|---|---|
| HR Manager | One tick makes the draft payment and the deduction; one-line preview first; month stays editable | **In** | It is the slice |
| HR Manager | Plain message if account or mode is missing or in another company; nothing half-made | **In** | Safety, not a feature |
| HR Manager | Reminder after the last EMI slip to tick Documents returned | **In** | The user asked for it |
| Accounts | Draft with a plain remark naming the request and employee; the existing Payment Entry list is the queue | **In** (no new screen) | It is free |
| Employee | Card words: "Waiting for HR", "Money on its way", "Paid on 14 Dec" | **In** | One line, the only thing the employee sees. Needs Q4 |
| Employee (Hindi, frontline) | Same words in Hindi | **Later** | Hindi does nothing today (all users are en, ALV-462) |
| Line manager | Nothing | No | No manager job here |
| CXO | "Loans paid this month" aggregate | **No** | No one asked |
| HR | Daily list of drafts older than N days | **Later** | Wait to see if drafts rot |

## 6. The WOW

HR ticks Documents received. A bar under the button reads: **"Pays Rs 30,000 from DTC Bank. Deduction Rs 5,300 a month, Feb to Jul 2027 (6 months)."** One click, and the toast says "Draft payment made for accounts. Deduction set up." Ravi's card turns to "Money on its way".

## 7. Thin slice

- **Needed to validate now:** the tick makes the draft and the deduction in one go for one company; the preview line; refusals in words; one company setting.
- **Needed before it can ship:** one request, one transaction (if the draft fails the deduction does not stay); one live payment per request (a double click cannot make two); the company check on the account; **slice 174 rows (`alvoraa_opening`) never get a payment or "money on its way"**; refusals written to the security log; the reminder after the last slip.
- **Worth doing later:** old-draft list, Hindi, a "paid" word from HR where no accounts are kept.
- **Not doing:** payslip payout, auto-submit, bank pay, a CXO number, auto-ticking Documents returned.
- **Out of scope:** changing approve, accept or Documents received (they stay human); moving the first-month rule (ALV-644 stands).

## 8. Run-side reality (DevOps §1, read)

Negligible: 3 to 5 extra writes per tick; one daily query for the reminder in the existing daily job list; no new container, queue or app. Needs one setting. It does not change the size or the order.

## 9. Success measures

| Measure | Baseline | Target | How |
|---|---|---|---|
| Loans where payment and deduction are both made within 1 working day of Documents received | unknown, measure first | at least 9 in 10 | Dates on the request vs the Payment Entry and deduction |
| Loans fully repaid with Documents returned still unticked 14 days after the last slip | unknown, measure first | none | The reminder's own list |
| Payments or deductions made by hand after the slice (the old route) | unknown | falls to near zero | Count Payment Entries on Employee Advance not made by the tick |
| Wrong or duplicate payments | none known | 0 | Security log and Payment Entry review |

No AI in this slice. No logins or page views.

## 10. Risks (red-team)

- **Deduction starts before the money lands.** If accounts are slow, a salary slip can take the EMI before the payment is submitted. This already happens today; the tick makes it faster. Recommend: the card says "Money on its way" until submitted. Consider holding the deduction until the draft is submitted: **ask the user (A1)**.
- **A slip already exists for the month.** `create_deduction` asks HR to confirm. In one click this must show **before** anything is made, or the draft would exist without the deduction. Needs one rule: confirm first, then both.
- **Employee's accept as the trigger (no-documents companies, and every advance).** The employee's own action would make a Payment Entry. It must be done by the server for that one document only, never with the employee's rights, and logged. **Ask the user (A2).**
- **Empty or wrong-company account:** refuse in words, no fallback account.
- **Accounts delete the draft:** HR can tick again? Define it on purpose. Recommend: HR sees "draft was deleted" and a button to make another, never silently.
- **Borrower leaves mid-flow** (left company, new manager): `check_borrower_active` already refuses; no draft for a leaver.
- **Compliance:** touches pay and money; no new personal data. Employment-law and tax view on a deduction before the money is paid is **not mine to rule on: ⚠ COMPLIANCE, owner Surbhi with counsel**, only if A1 is "keep as today". Honest downside on the front page: "HR clicked once and a company paid money out." Defended by: it is only a draft, and a human submits.

## 11. Persona scenarios

**Cross-functional impact**
| Persona | Scenario | Effect, size | Call |
|---|---|---|---|
| HR | Slice 174 opening-balance rows | Must never get a payment or "money on its way". Marker is `alvoraa_opening` (read in 174's spec, not on dev). Money wrong if missed, **high** | **In** (test on both) |
| HR | Payroll month already run | A slip exists, so the first month is refused or needs confirm; medium | In |
| Accounts | Company keeps no accounts (Q4 not checked) | The button must be absent, not an error; high | In |
| HR | Payment Entry made from the Payment Entry list by hand | Existing refusal still applies; low | In |
| Employee | Manager changes or the employee leaves before payment | No draft for a leaver; low | In |
| HR | Full and Final | Reads `paid_amount`; a paid Payment Entry now fills it for tick-made loans; medium | **Ask user (A3)** whether to check on a test loan |

**Persona usage bias**
| Persona | Scenario | Effect | Call |
|---|---|---|---|
| HR | Works in bulk, ticks 10 loans in a row | Ten drafts for accounts; the list must show which is whose | In (plain remark) |
| HR | Double click or phone-only | One live draft only | In |
| Employee (phone, Hindi-first) | Reads the card in English | Words must be few and plain; Hindi later | Later |
| Accounts = the same HR person | Submits their own draft | Check-and-submit by the same person is weaker, but today's state | Accept, **ask (A4)** if a second submitter is needed |

**Persona psychology**
| Persona | Scenario | Effect | Call |
|---|---|---|---|
| Employee | "Money on its way" with no date | Anxiety; makes them chase HR | In (add the date once paid) |
| Employee | Deduction visible but payment not yet paid | Feels cheated | Covered by A1 |
| HR | Blamed for a wrong draft | Preview line and a plain refusal protect them | In |
| Accounts | Fear of auto-paid money | Draft only, never auto-submit; say so in the button text | In |

## 12. Thriving-workplace lens

Engagement: the employee knows where their money is. Collaboration: HR and accounts hand over through one plain draft. Inclusiveness: Hindi not yet (later); phone card kept short. Transparency: only the employee's own loan status is shown; no manager sees another person's loan.

## 13. Subtract pass

Removed from my first draft: a CXO "loans paid" number, an old-draft list (moved to later), an auto-tick of Documents returned, a Salary Slip hook, a retry queue, and Hindi words. Kept: the tick, the preview, the setting, the refusals, the reminder, the employee line.

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| **Q4** | **Does DTC keep accounts (chart of accounts) in Alvora? I did not check.** A read-only look at DTC and Grace on dev is needed (OPS-3). If no, the tick makes only the deduction, and "paid" comes from HR | Surbhi | Design, card words, whether this slice helps DTC at all |
| A1 | Should the deduction wait until accounts submit the payment? My lean: keep as today, show the status; say if you want the wait | Surbhi | The size of the slice |
| A2 | OK for the employee's accept to trigger the draft in no-documents companies and for every advance? | Surbhi | Trigger and permission design |
| A3 | Check Full and Final with a tick-made loan before release? | Surbhi | Test plan |
| A4 | Is the same person making and submitting the payment acceptable (it is today)? | Surbhi | Whether to refuse "submit own draft" |

## Assumptions

- `[ASSUMPTION]` One paying account and one mode of payment per company is enough (said by the user).
- `[ASSUMPTION]` Slice 174's marker `alvoraa_opening` will be the field the guard reads; not on dev yet, so the guard cannot be tested until it lands.
- `[ASSUMPTION]` HR Manager can be given just enough Accounts right for this one document, as DevOps asked; security agent to decide.
- `[ASSUMPTION]` Advances have no documents step, so the trigger for an advance is always the employee's accept (from `set_documents`, line 1067: Loan only).

## Kill criteria

Stop if: Q4 is "no accounts" for every current tenant (nothing to automate); or the draft cannot be made in the same transaction as the deduction without a half-made state; or a tick-made payment is ever found for an opening-balance row; or accounts at DTC say they will re-key the payment anyway.

## Decisions (11 Dec 2026, the user: "build slice 175, yes to the check, go with your recommendations")
- Brief approved: build.
- A1: the deduction does NOT wait for accounts to submit the payment (as today).
- A2: yes — the employee's accept triggers the draft for every advance and in companies that name no documents.
- A3: yes — test Full and Final on a tick-made loan before release.
- A4: the same person may make and submit the payment (as today).
- Q4: the user allowed a read-only check of DTC's production accounts (result below).

## Q4 result (11 Dec 2026, read-only, run by the user on production, script scratchpad/q4/accounts_check.py)
- dtc.alvoraa.co: 96 Accounts (the standard chart), **0 GL Entries ever**, 0 Payment Entries, 0 Journal Entries, 0 Bank Accounts, 1 Payroll Entry (not submitted), 0 submitted Salary Slips, 0 Employee Advances. Default cash account "Cash - DTC", no default bank account.
- grace.alvoraa.co: 4 companies, 384 Accounts, **0 GL Entries ever**, 0 Payment/Journal Entries, 0 Bank Accounts, 175 Salary Slips (none submitted), 11 Additional Salary.
- Meaning (proven by the counts): neither client keeps its books in Alvora today. A Payment Entry would be the first accounting entry on either site. This meets the brief's first kill criterion for the draft-payment design.

## Scope changed (11 Dec 2026, the user: "yes, go with the lighter version")
NO Payment Entry and no accounting entry of any kind. The one click (Documents received for a loan when the company names documents; otherwise the employee's accept) creates the recurring deduction (loan from next month, advance from this month). HR records "Paid on <date>, by Cash / Bank transfer" on the request (two fields, no ledger). The employee's card shows Waiting → Paid on <date>. After the last EMI slip, HR gets a reminder to tick Documents returned. The two Company settings for paying account / mode of payment are dropped. A1–A4 stand where they still apply (A4 no longer applies). Draft Payment Entry is "later", only if a tenant moves its books into Alvora.

## Payout recording is a per-company setting (11 Dec 2026, the user)
The user: "Make payslips and bank file, however this shouldn't be hard coded, may be future clients need other options." DTC and Grace will make payslips and the bank file in Alvora, not keep books there. So the way a loan payout is recorded is a per-company setting in the loan policy settings, "How a loan payout is recorded":
- "HR records the paid date" (default; DTC, Grace): two fields, Paid on + Cash / Bank transfer, no ledger entry.
- "Make a draft payment for accounts": the one click also makes a DRAFT Payment Entry (accounts check and submit) from the company's paying account + mode of payment, which this option requires. "Paid on" then comes from the submitted Payment Entry.
New options can be added later. Loan payouts in the salary bank file are out of scope.
