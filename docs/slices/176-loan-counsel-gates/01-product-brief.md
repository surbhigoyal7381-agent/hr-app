---
slice: 176-loan-counsel-gates
artifact: 01-product-brief
author: hrms-product-manager
date: 2026-12-13
status: draft
inputs: [00-counsel-answers-2026-12-13.md, 01a-ux-opportunities.md, 07-devops-inputs.md, 175 brief + spec, 174 brief, alv-657 docs]
---

# 176 Loan counsel gates: product brief

Risk tier: **1** (it changes when pay is deducted). YouTrack ALV-664, Critical. For Surbhi to approve, change or drop.

**Bad news first.** Counsel says two behaviours that have been live since 12 Dec are unlawful. **I could not check the live data.** I had no shell and no production access, so I cannot say how many rows are affected today. Memory of 11 Dec says DTC and Grace had **no submitted salary slips** (inferred: nothing has been taken from pay yet, so the harm may still be only "scheduled"). That is why this should ship before the next payroll is submitted.

**What I read.** Worktree `176-loan-counsel-gates`. The checkout is not checked by command (`git rev-list` not run; no shell). I read: counsel's answers, `01a`, DevOps §1, slice 175's brief, and in `advance_loans.py` `accept_request`, `_deduct_at_accept`, `_start_deduction`, `record_payment`; in `advance_opening.py` the confirm step (lines 1255-1318). Not read: the running portal, the Home reminder source, production data.

## 0. Worked example

**Meena (DTC)** asks for an advance of Rs 10,000 on 10 Dec. It is approved. She accepts on her phone.
- Today (proven in code): the moment she accepts, a salary deduction of Rs 10,000 is made for this month. HR has not paid her yet. Her card says "Waiting for payment".
- After this slice: nothing is deducted on accept. HR pays her Rs 10,000 in cash on 14 Dec, and records it: date, "Cash", "signed receipt held". Only then does Alvora set up the deduction: Jan 2027 salary, or Feb 2027 if the January salary is already closed.

**Harpal (DTC)** has an old loan brought in from the books: Rs 18,000 left, Rs 3,000 a month, 6 months. The sheet says "Signed sheet held: No".
- Today (proven in code): the deduction is made when the batch is confirmed. Harpal never agreed to the figures in writing.
- After this slice: Harpal's loan shows as **On hold**. Nothing is deducted. HR prints a bilingual acknowledgment slip. Harpal reads it, signs (or presses his thumb with a witness), and HR scans it into the record. Only then does the Rs 3,000 a month start.

## 1. Flowchart (plain words)

```mermaid
flowchart TD
  subgraph ADV["Path A: Meena's advance of Rs 10,000"]
    A1["Meena asks. The approver decides"] --> A2{"Approved?"}
    A2 -- "No" --> A2N["Request closed. Nothing deducted, nothing paid"]
    A2 -- "Yes, a lower amount" --> A3
    A2 -- "Yes" --> A3["Meena is asked to accept"]
    A3 --> A4{"Meena answers in time?"}
    A4 -- "No answer, time runs out" --> A4N["Request closes as not accepted. Nothing paid, nothing deducted"]
    A4 -- "She says no" --> A4M["Closed. HR and management read her note. Nothing deducted"]
    A4 -- "She accepts" --> A5["Meena's card says: NOTHING is taken from your salary until HR records that you were paid"]
    A5 --> A6["HR pays Meena outside Alvora. MONEY MOVES HERE, by cash or bank"]
    A6 --> A7{"Did HR record the payment?"}
    A7 -- "No, HR forgets" --> A7N["Nothing is deducted. Home reminds HR: accepted, payment not recorded. Meena keeps waiting"]
    A7 -- "Yes" --> A8{"Paid by bank or cash?"}
    A8 -- "Bank" --> A9{"Bank reference given?"}
    A8 -- "Cash" --> A10{"HR ticks: signed cash receipt held?"}
    A9 -- "No" --> A9N["HR is stopped: the bank reference is needed. Nothing saved"]
    A10 -- "No" --> A10N["HR is stopped: a signed receipt is needed. Nothing saved"]
    A9 -- "Yes" --> A11
    A10 -- "Yes" --> A11{"Is this month's salary already closed?"}
    A11 -- "Yes" --> A12["Deduction starts next month. HR is told the month"]
    A11 -- "No" --> A13["Deduction starts this month"]
    A12 --> A14["Meena is told: paid on 14 Dec, Rs 10,000 comes off your Jan salary"]
    A13 --> A14
    A14 --> A15{"Did Meena really get the money?"}
    A15 -- "No, she tells HR" --> A15N["HR corrects the record and cancels the deduction before payroll. Off-screen step"]
    A15 -- "Yes" --> A16["Salary slip takes Rs 10,000. DEDUCTION HAPPENS HERE"]
    A6 --> L1{"Meena leaves the company before payment is recorded?"}
    L1 -- "Yes" --> L1Y["OPEN QUESTION Q5: how it is settled at final settlement"]
  end
  subgraph OLD["Path B: Harpal's old loan, Rs 18,000 left"]
    B1["HR brings in the old balances. A second person confirms the total from the books"] --> B2{"Sheet says: signed sheet held?"}
    B2 -- "Yes" --> B3["Deduction starts. Counsel to confirm this is enough: Q4"]
    B2 -- "No" --> B4["Loan is ON HOLD. Shown on Harpal's card and the list. Nothing deducted"]
    B4 --> B5["HR prints the bilingual slip and takes it to Harpal"]
    B5 --> B6{"Harpal reads it. Are the figures right?"}
    B6 -- "No, he says a figure is wrong" --> B6N["Stays on hold. HR checks the books with him. Alvora has no dispute screen: Q6"]
    B6 -- "No answer, he cannot be found or will not meet HR" --> B6A["Stays on hold. Nothing deducted. Home still shows it. Company waits"]
    B6 -- "Yes" --> B7{"Will he sign?"}
    B7 -- "He refuses" --> B7N["Stays on hold. Nothing deducted"]
    B7 -- "Signs, or thumbprint with a witness" --> B8{"HR scans the signed slip into the record?"}
    B8 -- "No, not yet" --> B8N["Stays on hold. Home still shows it"]
    B8 -- "Yes, with date, signature or thumbprint, witness name" --> B9["Hold is lifted. Deduction starts next month. Harpal's card says so"]
    B9 --> B10["Salary slip takes Rs 3,000 a month. DEDUCTION HAPPENS HERE"]
    B4 --> B11{"Harpal leaves before signing?"}
    B11 -- "Yes" --> B11Y["OPEN QUESTION Q5: nothing is taken at final settlement without his signature"]
  end
```

**Who may act, who must wait.** Path A: the employee accepts, then waits. Only HR (Manager) records the payment, and the deduction can start only from that record. The server refuses a deduction with no payment record, whatever a screen shows. Path B: HR prepares and prints; the employee signs on paper; only HR (Manager) confirms the signature. The person who brought the balances in is not the person who confirmed the total (slice 174 rule, unchanged). Every "no" and "no answer" branch above ends with **nothing deducted**. That is the whole point.

## 2. Job to be done

*"As an HR person at DTC, I want a deduction to start only when the money has been paid, and, for an old loan, only when the employee has signed, so that I never take pay the law says I may not take."* Persona: **HR Manager**. Employee: sees plain words, "nothing is taken yet", and for an old loan nothing is asked of them on the phone. CXO: no change.

**Pain (story).** On 12 Dec the product started taking pay on accept, before any money was paid. Counsel called that unlawful (Code on Wages 2019, s.18; I am not a lawyer).

## 3. The thin slice

**In (needed before it can ship):**
1. **Advance and loan: no deduction until payment is recorded.** Move the deduction from accept (and, for a loan, from the Documents received tick) to Record payment. One request, one save: the payment record and the deduction are made together or not at all.
2. **Record payment asks for proof.** Bank: a bank reference (UTR), required. Cash: a "signed receipt held" tick plus the date, required. Counsel's words: "signed cash-receipt timestamp".
3. **If that month's salary is already closed, the deduction moves to the next month.** No "Go on anyway".
4. **Old loan with "No": On hold.** Shown, not deducted. Released only when HR confirms the signed slip: date signed, signature or thumbprint, witness name (needed for a thumbprint), and a **scan or photo attached**. The server refuses a release with any of these missing.
5. **One printed slip** (a Print Format): English + Hindi, one A4 page, per employee. Contents are in `01a` §4. The legal sentence is counsel's to approve.
6. **The words** on the employee card, the Accept sheet and the HR bar (table in `01a` §1). Plain: "Nothing is taken from your salary until HR records that you were paid."
7. **Home reminders** (computed on load, no job): "Accepted, payment not recorded" (the existing row, new meaning) and one line per batch, "N old loans on hold".
8. **Release-day count** (read-only, run by you): advances and loans with a deduction and no payment record; old loans with "No" and a live deduction; per company.

**Needed to validate now:** items 1, 4 and 8. **Later:** batch printing of many slips (DevOps: do not make one 412-page request; HR prints in batches), an app "Confirm Balance" button, a dispute screen, a CXO count. **Not doing:** see §5.

**Out of scope (your earlier agreement):** the 50% cap (counsel 3) and retention (counsel 4).

**Rung on the ladder:** new code plus a few Custom Fields (bank reference, cash receipt tick, signed date, how signed, witness) on Employee Advance, and one Print Format. Rejected: a new DocType (a few fields on the request do it), a setting (see §5), a job (the Home rows are worked out on load).

## 4. Competitors, Kano, demand

**Headline (inferred, not proven).** From the UX scan: two web searches on 13 Dec, summaries only, no product opened, no trial. Keka (read, help.keka.com): HR chooses a disbursal mode and the EMI start month. Zoho Payroll (read, zoho.com help): HR types a repayment start date; old loans go in as an opening balance. I found no payment-recorded gate and no acknowledgment slip in either. greytHR and Darwinbox: **not checked**. So this is a legal need first, not a catch-up. `[ASSUMPTION]` they would build it if their counsel asked.

**What we will not copy:** a start month that HR types by hand, and an "ongoing loan" that is deducted on HR's word alone. Those are exactly what counsel just called unlawful for us.

**Kano: Must-be (proxy).** It is a legal floor, not a delighter; doing it earns no praise, missing it is a legal exposure and, in a security review, a lost deal. **Demand evidence:** seen: counsel's written answer of 13 Dec. No survey, no customer request. Evidence that would change the class: none; this is not a preference.

## 5. The two overrides: confirmed, not built

I **confirm** the recommendation not to build (a) "Allow advance deduction before payment is recorded" and (b) "HR override: deduct without a signature".
- Counsel's own answer 1 says deduction before payment is unlawful. Answer 2 says a fresh acknowledgment is needed before the first deduction. A setting that switches either off ships the unlawful act with a warning label, and puts the company's name on it. The audit log would be a record of knowingly doing it.
- A cheaper lawful route already exists for the real need: HR can record the payment late (it moves to the next month), and can get the signature (the hold lifts).
- **What would change my mind:** counsel, in writing, naming a lawful case the gate blocks (not "convenience"). Then we build only that case.
- Also not built: a new tab, dashboard, settings page, or an app-side "Confirm Balance & EMI" button (shop-floor staff may lack logins, and a phone tap is weaker consent than a signature).

## 6. Do loans follow the same rule as advances? Recommendation: yes

Today a loan's deduction starts at **Documents received**, before payment (proven: `record_payment` refuses unless the deduction already exists, line 1520). Counsel's answer 1 reads as any recovery needing the money paid first. A loan is money advanced; the reasoning is the same. Splitting advance from loan would also double the rules and the tests. **Recommendation:** one rule for both: the deduction starts when HR records the payment. For a loan the order becomes Documents received, then Record payment (deduction starts next month after the record, or later if that salary is closed). This delays the first EMI by at most the time HR takes to record. **⚠ COMPLIANCE:** ask counsel for one line confirming loans are covered. Build the gate for both meanwhile: the safe side costs a delay, never an unlawful deduction. Count of live loans affected: **not checked** (DevOps: unlikely, since a loan starts at the tick).

## 7. Answers to the four UX questions

| # | Question | Recommendation | Why |
|---|---|---|---|
| 1 | Punjabi as well as Hindi on the slip? | **Hindi + English only.** Add Punjabi later, only if HR says a Punjab branch cannot read Hindi. | Each language needs a native reader and counsel's sign-off on the legal sentence; I do not know the branches' reading skills. **You tell me** whether any branch needs Punjabi. Add one printed line for every slip: "Read out to the employee in ___ by ___", for signers who cannot read |
| 2 | Cash: a tick or a scan? | **Advance cash receipt: a tick plus date, no scan.** **Old-loan slip: a scan or photo, required.** | Counsel says "signed cash-receipt timestamp" for cash, but "uploads a scan of the signed slip" for the old loan. For old loans no other proof exists, so the scan is the proof. This differs from `01a`, which proposed a tick for both |
| 3 | Release-day read-only count? | **Yes, mandatory, before the release.** | If rows above 0: no automatic fix in a migration (DevOps OPS-4). HR decides each row. A live deduction on a "No" loan must be cancelled by hand before the next payroll, and the new release step then remakes it. Needs your word per row |
| 4 | Reopen 175 D3 (a reminder)? | **Yes, but not a new row.** Reuse the existing "accepted, no deduction" row with new meaning: "Accepted, payment not recorded". | A forgotten Record payment now means the company never recovers the money and the employee sees "waiting" for ever. No job: worked out on load |

## 8. Persona enhancements

| Persona | Idea | In slice? | Why |
|---|---|---|---|
| Employee, phone | Card says in words: "Not deducted yet" / "On hold" | **In** | Understand every number that touches pay |
| Shop-floor employee, no login | Everything on the printed slip plus a word from HR | **In** | No app action needed |
| Line manager / approver | Approval text no longer promises a deduction month | **In** (words) | Right expectation |
| HR Manager | One printable slip per employee; Record payment asks for proof in one dialog; Home rows | **In** | One step, one proof |
| HR Manager | Batch print; on-hold list with dates | Later | Standard list filter first |
| CXO | A "loans on hold" count | Later | Not asked by counsel |

## 9. WOW

On accept, Meena's phone says: **"Accepted. Nothing will be taken from your salary until HR records that you were paid."** Then, after payment: **"Paid on 14 Dec. Rs 10,000 will come off your January salary."** The first honest, plain statement about pay she has seen from a payroll tool. For Harpal's slip: his balance, his monthly amount, and a sentence in Hindi he can read.

## 10. Success measures

| Measure | Baseline | Target | How |
|---|---|---|---|
| Deductions with no payment record (advances and loans) | DTC and Grace: 0 submitted advances on 13 Dec (your brief, not re-checked); loans not checked | **0, always** (a server rule, so also a read-only count each release) | Release-day count, then monthly |
| Old loans with "No" and a live deduction | Not checked | **0** | Same count |
| Days from accept to "payment recorded" | Unknown, measure first | Set after one month of data | Dates are on the record |
| Old loans on hold more than 30 days | Not applicable yet | A falling number | Home row count |

## 11. Persona scenarios

**Cross-functional impact**

| Scenario | Persona | Effect, size | Call |
|---|---|---|---|
| Payroll closes before payment recorded | HR | Month moves to next; employee keeps full pay this month. Medium | **In** |
| Employee leaves with a payment unrecorded or an old loan on hold (Q5) | HR, leaver | Final settlement must not take money the gate refuses. If the final settlement reads the request rather than the deduction, it could still count the loan. Not checked. High if wrong | **Ask**: engineer to check the final settlement path in the spec |
| Manager or company changes mid-flow | HR | Rules follow the request's company; unchanged | In |
| Reports: loans on hold vanish from the "owed" list (it joins on the deduction, line 1328) | HR, CXO | Under-counts what employees owe | **In**: engineer to show on-hold rows in the owed list |
| Rollback after rows exist | DevOps | Old code ignores the new fields and would deduct. Needs a hand check | In (release note) |

**Persona usage bias**

| Scenario | Persona | Effect, size | Call |
|---|---|---|---|
| HR pays first, records days later | HR | Payment date in the past; month rule still based on today. Common | In |
| HR is one person, also the accountant, with 40 slips to chase | HR | Batch print is slow; reminders must be one line per batch | Batch print **later**; reminder per batch **in** |
| Shop-floor worker with no login | Employee | Cannot "confirm" in the app; paper only | In (by design) |
| Hindi-first reader | Employee | Slip in Hindi; screens stay English (ALV-462) | In for slip; **ask** on Punjabi (Q1) |
| Rows for people whose first slip is already submitted | HR | Handled by the next-month rule | In |

**Persona psychology**

| Scenario | Persona | Effect, size | Call |
|---|---|---|---|
| HR ticks "receipt held" or types a bank reference for money never paid | HR, employee | The tick is HR's own word; this is the very harm the gate exists to stop. Mitigation: the employee is told the date, the mode and the month on their card and can tell HR. A proper dispute button is later | **In** (words). **Ask** whether to also send a push notice (a new message) |
| Pressure to sign on the spot | Employee | A signature obtained under pressure is weak consent. The slip says: you may check the figures first | In (slip words, counsel to approve) |
| "If I do not sign, will my loan vanish?" or "will the company stop my pay?" | Employee | Fear or temptation to refuse. Card words: "Nothing is taken from your pay until you have checked and signed" | In. **⚠ COMPLIANCE** counsel approves the words |
| An employee who disputes the balance | Employee, HR | Stays on hold; the company cannot recover; no screen for it | **Ask** (Q6) |
| Held loan feels like "HR has not trusted me" | Employee | Frame as a check of figures, not of the person | In |

## 12. Thriving-workplace lens, regulatory read

- Engagement: no effect. Collaboration: no effect. **Inclusiveness:** the Hindi slip, paper first, no login needed. Staff who cannot read need a witness who reads aloud. **Transparency:** the employee sees plainly when pay will be touched and why. Safe: it shows their own figures only.
- **Regulatory read.** (1) Employment law: Code on Wages 2019, s.18 and s.21 (counsel, 13 Dec; not a lawyer's ruling from me). (2) The obligation is the **employer's**; this feature helps them discharge it. (3) New: a gate on a pay decision, a new proof (UTR, receipt tick, signed scan), a printed slip with name and balance. No new automation. (4) Honest downside: the gate relies on HR's tick; it stops the system acting alone, not a dishonest person. I would defend it on the front page.

## 13. Risks and kill criteria

**Risks.** (1) Rows already deducting on production: count before release (P1). (2) A save that makes a payment record without its deduction, or the reverse: one save, or neither (P1). (3) Double click on Record payment makes two deductions: needs its own "already exists" check (P1). (4) A "Yes" row is a self-declared tick; counsel's follow-up gates only "No" rows (Q4). (5) Slip wording is the consent, and I am not a lawyer.

**Kill criteria.** Stop if: the release-day count finds a submitted salary slip that already took a deduction (this becomes a repay-the-employee matter, a different slice and a counsel call); or counsel says in writing that the old "Yes" rows also need a fresh slip (the slice grows, so re-brief); or HR at DTC says they will not print and collect slips for the old loans (then holding them has no way out and we reconsider with counsel).

**Subtract pass.** Removed: the two overrides, a loans-on-hold dashboard, a CXO count, a batch-print server job, a dispute screen, an app "Confirm" button, a Punjabi slip, a cash-receipt scan. Kept: the gate, one proof field, one scan, one slip, two Home rows.

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| Q1 | Does any DTC branch need Punjabi on the slip? | Surbhi | Slip language (default Hindi + English) |
| Q2 | Confirm: scan required for the old-loan slip, tick only for advance cash receipts | Surbhi | The release screen |
| Q3 | Counsel: do loans follow the advance rule? Does the slip wording work for a thumbprint signer? | Surbhi to counsel | Final words; not the build of the gate |
| Q4 | Counsel: is a "Yes, signed sheet held" row enough without a fresh slip? | Surbhi to counsel | Whether Yes rows stay as they are |
| Q5 | A leaver with an unrecorded payment or a loan on hold: what is taken at final settlement? | Surbhi, counsel | Spec of the leaver path |
| Q6 | A disputed old balance: stays on hold, how is it fixed? | Surbhi | Whether a later slice is needed |
| Q7 | Run the release-day count (OPS-3) and decide per row | Surbhi | Release |

## Assumptions

- `[ASSUMPTION]` No salary slip has taken a deduction on these rows yet (from the 11 Dec counts; not re-checked on 13 Dec).
- `[ASSUMPTION]` Only the "HR records the paid date" payout mode exists (checked: `PAYOUT_MODE` has one option, `advance_loans.py` line 264).
- `[ASSUMPTION]` HR Managers can attach a file to Employee Advance. Not checked.
- `[ASSUMPTION]` Counsel's "local language" means Hindi for DTC.

## Publishing the flowchart

I **could not publish** the flowchart as a viewable page: the page-publishing tool was not available in this run. The Mermaid block above shows in GitHub and VS Code.

## The user's decision, 13 Dec 2026
"Build this, go with your recommendations." So:
- **Approved:** the thin slice in §3, loans included (§6). The two overrides are not built (§5).
- **Slip languages:** English and Hindi only, plus a line "Read out to the employee in ___ by ___". Punjabi only if HR later says a branch needs it.
- **Proof of payment:** a tick plus the date for a cash receipt; a bank reference for a bank payment. The old-loan slip needs an attached scan or photo.
- **Release-day count:** mandatory and read-only; the user runs it. HR decides each row. No automatic fix in the migration.
- **Home reminder:** reuse the existing row with new words. No new job.
- **Push notice to the employee when HR records a payment:** reuse the portal's existing notice for Employee Advance if one already fires on this change. If none does, the card's words carry it, and a new message is later work. The engineer checks which is true in the impact analysis.
- **Leavers (Q5):** the engineer checks the final settlement path in the impact analysis. The rule: final settlement takes nothing that the gate would refuse.
- **For counsel, sent by the user:** Q3 (do loans follow the advance rule? We build "yes" now, since it is the safer side) and Q4 (is an old "Yes" row enough without a fresh slip?). Neither blocks the build.
- **Disputed balance (Q6):** it stays on hold, and HR settles it off-screen. A screen for it is later work.
