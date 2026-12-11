# 174 · Opening balance for old loans and advances — product brief

**Mode:** slice · **Date:** 11 Dec 2026 · **Risk tier: 1** (it is pay and money, and it writes records for about 495 people). **Status:** draft for the user to approve, change or drop.
**What I read:** worktree `174-loan-opening-balance` (branch from origin/dev b332a1858); the playbook `00-context-dtc-payroll-playbook.md`; `01a-ux-opportunities.md`; `07-devops-inputs.md` §1; DTC's loan policy (`095-employee-loans/00-client-policy-2026-12-07.md`); and `advance_loans.py` lines 340-530 (`_loan_row`, `open_loans`, `check_ask`, `validate_advance`, `_born_clean`). **Not checked:** I had no shell, so I could not run `git rev-list` to count how far this checkout is behind. The worktree was cut from origin/dev today, so I take it as current. **Not checked:** the Desk forms, DTC's live data, and how many slice-095 loans DTC already holds.

**Bad news first.** The playbook (gaps G1, G3, G6, G7) says an old half-repaid loan can only come in as a plain monthly deduction. The loan page, the one-loan rule and the advance-while-loan rule cannot see it. I confirmed in code why: `_loan_row` shows "still owed" only when a request is linked to a deduction, and `open_loans` reads only Employee Advance rows of kind Loan. So the fix is not new rules. It is to let an old loan exist as one of those rows.

## 1 · Job to be done
**Payroll person at DTC:** "When we go live on Alvora, I want every running loan and advance already inside it with the right balance, so the old books can be closed and nobody keeps a side sheet."
**Employee:** "I want to see what I still owe on the same page as everything else, and trust it matches my payslip."
**Management (Loan Approver, HR, finance):** "I want to see who owes what, today, without asking payroll for a sheet." That sentence is the user's own: "the amounts should be visible to the employees as the management."

Persona: **HR Manager / payroll** is the doer. **Employee** gains a view. **CXO / management** gains a total. Manager (line manager): nothing, on purpose.

## 2 · Current pain (a story, no statistics)
Ravi Kumar has taken 5 of 10 EMIs outside Alvora. Today payroll imports a Loan EMI deduction of 5,500 for 5 months. His payslip is right. His loan page is empty. Alvora would let him ask for a second loan. HR keeps a spreadsheet. When he leaves, the Full and Final form shows nothing owed. Evidence level: **seen** (the playbook, written for DTC payroll, lists this as gap G1). Size of the problem in rows: **unknown, measure first** (ask payroll for the count).

## 3 · Competitors (whole product)
Source for all rows: the UX scan's reading on 11 Dec 2026. I did not open these sites myself.
| Capability | Zoho Payroll | Keka | greytHR | Frappe HR / ERPNext Lending | Us today |
|---|---|---|---|---|---|
| Existing loan comes in with a balance | Yes: "Loan Opening Balance" plus remaining EMIs (read, Zoho help) | Bulk import of **new** loans only (read) | Record EMIs paid outside payroll (read); bulk opening not found | `[recall — verify]` Lending can take a past start date; heavy | No: plain deduction only |
| Employee sees balance | `[recall — verify]` | `[recall — verify]` | `[recall — verify]` | Not checked | Only for loans made in Alvora |
| All-loans list for HR | Not checked | Not checked | Per-employee page (read) | Not checked | None (G3) |

Pattern: the opening figure is **what is still owed, plus the EMI**. Nobody asks for the full history.
**What we will deliberately NOT do that they do:** no full repayment history, no interest recalculation, no per-employee add form, no late-fee engine. We take the balance and the EMI from the old books as given. That makes the import one file instead of 495 forms, and it cannot disagree with the old books.

## 3a · Three ways
- **Conventional:** a new "Opening Loan" DocType with its own page and rules. New rules to keep in step with the old ones. Rejected.
- **Better (proposed):** one import file creates an ordinary Employee Advance, marked "brought from earlier records", plus its deduction. Every existing rule already reads those rows. No new DocType.
- **Reimagined:** read the old books by AI and fill the file. Rejected: it is money, and the checking would cost more than typing 495 rows.
- **Not build at all?** Considered: keep the playbook and a spreadsheet. It fails the user's words (employee and management see it) and the one-loan rule stays blind. So build, but small.

**Cost-ladder rung: customisation** (a few fields on Employee Advance, one import template, one small check). Configuration alone fails because the page and rules ignore a plain deduction. A new DocType is rejected because the rows already exist.

## 4 · Kano class and demand
- Opening balance for an existing loan: **Must-be (proxy).** Zoho ships it (read, 11 Dec 2026); a payroll cut-over cannot finish without it; the playbook documents the pain. Mark: `proxy`. No survey.
- Employee sees the old loan on the loan page: **Performance (proxy).** Buyers compare how complete "my account" is.
- Demand evidence: one named client (DTC) asked, in the user's words. One tenant. **Needs validation** that other tenants have running loans at go-live.
- Evidence that would change this: if DTC has fewer than about 20 running loans, a hand-made row per person is cheaper than the import (then slice only the page). Ask payroll for the count.

## 5 · Persona enhancements through the employee portal
| Persona | Enhancement | Job | In this slice? | Why |
|---|---|---|---|---|
| **Employee** | Old loan on the loan page: "5 of 10 paid. You still owe ₹27,500. Last EMI May 2027." with a small note "Started before Alvora". | See my whole account; trust the payslip. | **In** | The page already draws it. Costs almost nothing once the row exists. |
| **Employee** | "Something looks wrong" message to HR from that card | Challenge, not edit. | **Later** | Not needed to validate. Interim: the signed opening balance before first deduction (playbook 3.5). |
| **Employee (phone-only frontline)** | Same card, readable on a phone; ₹ in whole rupees | Same | **In** | It is the same page. |
| **Line manager** | Nothing. Must not see a report's loan balance. | Privacy | **No (by design)** | A manager's convenience must not cost an employee's privacy (product-context §6). |
| **HR / payroll** | One import template (loans and advances), a check before saving, and a list of refused rows with the reason | Bring 495 people in once | **In** | The core of the slice. |
| **HR / payroll** | A batch total printed after import: "412 rows, ₹X owed", compared to the old books | Catch a bad file | **In** | DevOps OPS-4; money record. |
| **CXO / management** | A read-only list "Loans and advances owed today": employee, kind, EMI, paid, owed, last month. HR, the Loan Approver and finance see names. The CXO sees totals per company, no names on the first screen. | The user's words: "visible to the management" | **In, recommended; ask** (see section 6) | Without it, management still asks payroll for a sheet. |
| **HR (leaver)** | Full and Final picks up the balance | No wrong settlement | **Out** (own slice) | See section 6. |

## 6 · Scope verdict: what each of the three gaps costs
| Gap | Cost | Verdict | What happens if we leave it out |
|---|---|---|---|
| **G1** old loan visible to page and rules | S-M | **In** | Nothing works. This is the slice. |
| **G3** all-loans balance list | S-M: one read-only report on the same rows; no new DocType, no job | **In, recommended. Ask the user.** It is the one place the user's word "management" becomes true. Cheapest cut: a filtered Desk list plus the batch total, and the report next. | Management still reads a sheet. The user's goal "managed from Alvora itself" is only half met. |
| **G6** Full and Final | M: touches a shared statement, money at exit | **Out.** Own slice. | **No worse than today**: the F&F ignores the loan now and will keep ignoring it. HR types the balance by hand (playbook 5.3). With G3 in, HR at least reads the right figure from one place. Risk stays: a leaver in the next 6 months could be under-settled. Mitigation: HR checklist item "check the owed list before every F&F". |
| **G7** skipped month | S-M | **Out.** | Balance on the page is a calendar estimate, not money taken. Opening rows show it as "as on <date>", as today's page does. Catch-up row stays manual. |

Leavers during the import (someone who left before cut-over): not imported. The import refuses an employee who is not Active, with the row number.

## 7 · The WOW
Ravi Kumar opens **Request Advance** in the portal on 1 January. Before he touches anything, his old loan sits at the top, in the same card as a new loan would:

> **Loan · started before Alvora**
> 5 of 10 paid · **You still owe ₹27,500** · Last EMI: May 2027
> *As on 1 Jan 2027. Matches the Loan EMI line on your payslip.*

And when he tries to ask for a second loan, he gets the real answer: "Not available: you already have an open loan. You still owe ₹27,500. The last EMI is in May 2027." He did nothing to set this up. The old books followed him in.

## 8 · Thin slice
**Needed to validate now:** (a) one import file for old loans and advances; refused rows listed with a reason; (b) rows land as drafts with a batch tag, so a bad batch can be deleted before submit (OPS-2); (c) the batch total check; (d) the employee card; (e) the existing one-loan and advance-while-loan rules reading the rows. **Needed before it ships:** a rehearsal on a copy of DTC data (OPS-3); the bypass of the "ask" rules works for HR only, never for an employee (the engineer must name the rules bypassed, per DevOps); the opening rows never get a Payment Entry (no money moves; the old books already paid it out). **Later:** "something looks wrong" button; F&F link (G6). **Not doing:** history, interest split, per-employee form, a new DocType, a job, an app.
**How an old advance comes in (UX question 1):** the same template. Fields: kind (Loan or Advance), balance now, recovery per month. A loan also takes original amount, EMI, months paid, months left. An advance is "balance left, recovery per month", no EMI count. I recommend **yes, one template**.

## 9 · Run-side reality (DevOps §1)
No new app, worker, job, container or page. Fields on Employee Advance plus the existing Data Import. Run cost: **estimate**, near zero (about 495 rows, one import). The one real cost is the **rehearsal and a database backup with a proven restore** before the live import. Tier 1: strong engineer, independent reviewer, security check, because the import writes money records and the bypass must not be open to normal users.

## 10 · Success measures
| Measure | Baseline | Target | How |
|---|---|---|---|
| Running items inside Alvora after cut-over | 0 as loans (all plain deductions) | 100% of payroll's register rows; batch total equals old books to the rupee | Batch total check at import |
| Slip line equals "You still owe" movement for the first slip | unknown, measure first | 0 mismatches in the first month's 495 slips | Payroll's slip check, playbook section 8 |
| Side spreadsheets still in use by payroll after month 2 | 1 (the register) | 0 | Ask payroll |
| Support questions "why is my loan not on my page" | unknown, measure first | 0 after cut-over | Ticket count |

## 11 · Thriving-workplace lens
- **Engagement:** clarity. The employee sees the same figure as the payslip.
- **Collaboration:** HR and management read one list instead of passing sheets.
- **Inclusiveness:** phone-only frontline staff get the same card. Hindi: the page is English-only today (portal-hindi: all users are `en`); not made worse. Contract staff: only if they have a salary slip.
- **Transparency:** makes each person's debt visible to the employee. Names visible only to HR, Loan Approver and finance. Aggregate for the CXO. Never to line managers or peers.

## 12 · Regulatory read (not a lawyer)
1. **Regime:** DPDP (financial data of employees). Wage-deduction law for loss recovery and advances: **⚠ COMPLIANCE**, see Q5.
2. **Whose duty:** the employer's. This helps DTC keep one accurate record and show employees what is deducted.
3. **What is new:** a balance list readable by named roles; the opening balance is stored data about debt.
4. **Honest downside:** if the opening balance is wrong, the employee is deducted wrongly with the system's authority. On the front page, we would defend it only with a signed balance per employee (recommended, playbook 3.5) and the batch check.
Loss recovery and incentives (playbook cases C-E) **stay plain Additional Salary**. They are not loans. I propose nothing for them here.

## 13 · Persona scenarios
Mark: **in** = the slice handles it; **out** = not in this slice; **ask** = the user must decide.

### Cross-functional impact
| Scenario | Persona | Likely effect · size | Verdict |
|---|---|---|---|
| Opening rows read as ordinary loans by the one-loan rule, so a new loan for Ravi is refused until May | Employee, HR | Intended. If the balance is wrong, a real need is blocked · M | **In** |
| The Employee Advance stock summary report and any 095 report now count opening rows | HR | Totals mix new and old · M | **Ask** (engineer to confirm what existing reports read) |
| The ledger: an opening row must not post a payment. Does the old balance already sit in DTC's books? | Finance | Double count · L | **Ask** (accountant; Q4) |
| Employee leaves after cut-over; F&F ignores the loan | HR, employee | Under-settlement of a few thousand rupees per leaver · M | **Out** (G6); HR checklist. **Ask** if the user wants G6 next |
| Manager changes or transfer between companies mid-loan | HR | Balance follows the employee; deduction company must match · S | **In**: import refuses a company mismatch |
| Skipped month (no slip) | Payroll | Page shows too-low balance · S-M | **Out** (G7) |
| Re-import of the same file | Payroll | One-time rows would double (playbook section 9) · L | **In**: batch tag, and refuse a row for an employee who already has an opening row |
| Payroll Entry journal needs an account per component | Finance | Already needed today · S | Out (playbook 2) |

### Persona usage bias
| Scenario | Persona | Likely effect · size | Verdict |
|---|---|---|---|
| Payroll will edit the file in Excel and mangle Employee IDs or dates | HR | Many refused rows · M | **In**: show the refused list with reasons |
| Payroll will tick the month-count wrong (counts months paid in the file, not left) | HR | Wrong balance · L | **In**: balance check (EMI times months left) refuses the row |
| Employee opens only the payslip, never the page | Employee | Card unseen; no harm · S | Accept |
| Manager with 40 reports asks "who has a loan?" | Manager | Answer is no, on purpose · S | **Out** by design |
| CXO looks once a month | CXO | Needs one total, not 495 names · S | **In** (with the list) |
| HR runs 495 rows in bulk, then finds 3 wrong after submit | HR | Cancel only, no delete · M | **In**: drafts first, submit after the total check |

### Persona psychology
| Scenario | Persona | Likely effect · size | Verdict |
|---|---|---|---|
| A new balance appearing the employee never saw: "they say I owe more" | Employee | Distrust, disputes · L | **Ask**: signed balance before first deduction (recommendation, not a legal rule). Wording "As on <date>. Matches your payslip." helps |
| Employee reads the list as a "debt ranking" if anyone could see it | Employee | Shame · L | **In**: names only for named roles; no ranking, no sort by amount on the CXO view; no colours like red for debt |
| Manager feels blind to a risk (a report with a big loan) | Manager | Mild · S | Accept; privacy wins |
| HR blamed for a wrong opening balance | HR | Fear of the import · M | **In**: batch total, drafts, delete-before-submit |
| Someone games the one-loan rule by leaving a loan off the file | Employee, payroll | Second loan allowed · M | **Ask**: who checks the file against old books (Q2) |

## 14 · Risks (red team)
- **A wrong opening balance blocks a loan or short-changes an F&F.** Cheapest check before building: the engineer lists which rules the import bypasses, and a rehearsal on a copy.
- **A bypass flag open to normal users** would let an employee create a "paid" loan. Must be HR-only. Security review decides.
- **Existing 095 loans must not change meaning** (default "not opening").
- **Rule drift:** the playbook says imported plain deductions already running; if payroll imports them as plain deductions **and** as opening loans, the employee pays twice. Cut-over rule: use one route per person. **Ask** payroll to delete the plain rows when the opening rows go in.
- 10x data: 4,950 rows is still a one-off file. AI: none.

## 15 · Flowchart (plain words, functional scenarios only)
Saved in this file. Every "no" and "no answer" branch is labelled.

```mermaid
flowchart TD
    A[Payroll lists every running loan and advance from the old books] --> B[Payroll fills the file: who, what kind, what is left, monthly amount]
    B --> C{Is the person an active employee with salary on file?}
    C -- No: row refused with the reason --> B
    C -- Yes --> D{Does the balance equal the monthly amount times the months left?}
    D -- No: row refused with the sum shown --> B
    D -- Yes --> E{Does this person already have an old loan entered?}
    E -- Yes: row refused, nothing doubled --> B
    E -- No --> F[Rows are saved as drafts, nothing is paid or deducted yet]
    F --> G[Payroll sees the batch total and compares it with the old books]
    G --> H{Does the total match the old books?}
    H -- No: payroll deletes the whole draft batch and fixes the file --> B
    H -- Yes --> I[Payroll confirms the batch]
    I --> J{Did the employee sign the balance?}
    J -- No answer or not signed: management decides if deduction may start --> K[Batch held, nobody is deducted]
    J -- Yes --> L[Old loan or advance becomes live]
    L --> M[Employee sees how much is left, how many are paid and the last month]
    L --> N[Salary slip shows the monthly deduction]
    L --> O[Management and HR see who owes what today]
    L --> P{Does the employee ask for a new loan?}
    P -- No --> Q[Nothing changes]
    P -- Yes, old loan still running --> R[Refused, with how much is still owed and the last month]
    P -- Yes, old loan is finished --> S[New request goes the normal way]
    N --> T{Does the employee leave before the last month?}
    T -- No --> U[Last deduction taken, the loan closes by itself]
    T -- Yes --> V[HR checks the owed list and types the balance in the final settlement by hand: not changed in this slice]
    N --> W{Was a month missed with no salary slip?}
    W -- No --> U
    W -- Yes --> X[Balance shown may be too low: payroll adds a catch-up deduction by hand: not changed in this slice]
```

## 16 · Kill criteria
Stop if: (1) DTC has fewer than about 20 running loans and advances (hand entry is cheaper); (2) the engineer cannot make the existing rules read opening rows without a bypass reachable by employees; (3) the accountant says the old balances must also enter the ledger and that needs a journal this slice cannot make; (4) the rehearsal shows a 095 loan changing meaning; (5) counsel says wage deductions cannot start without a written step we cannot add.

## 17 · Subtract pass
Removed: a "Something looks wrong" button (later), the F&F link (own slice), history and interest fields, a status screen for the batch (the Desk list does it), AI file filling. Kept the batch total because it is the one cheap guard on money.

## Decisions (11 Dec 2026, the user: "build slice 174 with your recommendations")
| # | Decision |
|---|---|
| Q1 | **In.** G3 owed-today list is in this slice: read-only; names for HR Manager / Loan Approver / finance, totals only for CXO. |
| Q2 | **HR Manager or System Manager only** may run the import; a second person (finance) confirms the batch total before it is posted. |
| Q3 | **EMI taken exactly as in the old books.** No interest sums, no recalculation. |
| Q5 | **Counsel decides** whether the employee must sign. Until then the import records "signed sheet held: yes/no" and a scan, and does not block. ⚠ COMPLIANCE stays open for counsel. |
| Q7 | **Delete** the plain deductions already imported for the same loan, so nobody is deducted twice. The import must show them and remove them in the same step. |
| Q4, Q6 | Still open — for DTC's accountant and payroll. They do not block design. |

## Open questions
| # | Question | Owner | Blocks |
|---|---|---|---|
| Q1 | Do you want G3 (the owed list for management) **in** this slice? My answer: yes, one read-only list, names for HR/Loan Approver/finance, totals for CXO. | User | Scope |
| Q2 | Who may run the import and who checks the file against the old books? My answer: HR Manager or System Manager only; a second person (finance) signs the batch total. DTC's own roles not checked. | User, DTC payroll | Access rules |
| Q3 | Take the EMI as given, no interest split? My answer: yes. | User | Fields |
| Q4 | Does the old loan balance already sit in DTC's ledger, and is an opening journal needed? | DTC accountant | Whether Payment Entry stays untouched |
| Q5 | ⚠ COMPLIANCE: must the employee sign the opening balance before deduction, and may old loss recovery/advances be deducted with no written consent? I am not a lawyer. | Counsel via the user | Whether the "signed?" step is a hard block or a note |
| Q6 | How many running loans and advances does DTC have, and how many people have more than one? Two rows at once break the one-loan rule. | DTC payroll | Whether the slice is worth it; template shape |
| Q7 | Should the plain deductions already imported by payroll be deleted when the opening rows go in? | DTC payroll | Double deduction |

## Assumptions
- `[ASSUMPTION]` DTC has no more than one running loan per person (Frappe refuses two overlapping Loan EMI rows; the playbook says so).
- `[ASSUMPTION]` Kano classes are proxy, from competitor help pages and the playbook, not a survey.
- `[ASSUMPTION]` Employee Advance's validate rules can be passed by an HR-only import path; the engineer must confirm (DevOps flagged this as unchecked).
- `[ASSUMPTION]` Opening rows need no Payment Entry because the money left the company before Alvora.
- `[ASSUMPTION]` The three UX-scan answers above (one template for both; HR/System Manager; EMI as given).
