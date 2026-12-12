# Slice 175 · PM final review (release 1)

Date 12 Dec 2026. Risk tier 1 (money). Author: PM agent. I recommend; you decide.

**Verdict: READY WITH NOTES for a push to dev. NOT ready to switch on for DTC.** Counsel Q1 still blocks DTC, and Q-6 is open. Nothing in the code stops a push to dev or main from reaching DTC, so the hold is yours to keep.

**Not met or not done (first):**
1. **Release 2 (accounts' draft payment) is not built.** This was decided. Accounts get nothing new.
2. **AC-51 is not built.** The HR Home "All clear" text is the shared one. I found no written yes from you. Your 12 Dec acceptance covers the prototype differences, not this.
3. **No real-browser pass of the fix-round changes.** Desk changes D-2, D-3, D-5 and D-7, the Home strip, the slip-warning dialog and the short months on the phone have only been seen by stubs and DOM tests. Reviewer m6 and the notes both say so. Whether our green "Paid on" pill survives a Frappe form reload is unchecked.
4. **The release-day counts (AC-59, AC-60, OPS-23) have not been run on DTC or Grace.** DTC had 0 Employee Advances on 11 Dec. Grace was not checked.
5. **Success measures 1 and 3** (payment and deduction done inside a working day; hand-made payments falling) have no instrument. The spec lists this gap.

Where I looked: worktree `175-loan-one-click-payout`, branch `slice/175-loan-one-click-payout`, HEAD `f731d7d34` as you gave it. **I had no shell, so I did not run `git rev-list`, any test or any bench.** Everything about "tests pass" is the tester's and reviewer's word. I read the briefs, spec, notes, test report, 05, 06, 07 §5, and the code at `advance_loans.py` (`hr_home_rows`) and the two JS files by search. I did not open the screenshots or prototype-v2 files.

## 1 · Persona needs

| Persona | Need promised | Status | Evidence |
|---|---|---|---|
| **HR Manager / payroll** | One tick starts the deduction, with a one-line preview | **Met** | AC-1 to AC-9 pass (test `test_advance_payout_175`, 48 OK per notes; Desk script 32 checks, re-run by reviewer). Preview and button seen in a browser before fix round 1 (`shots/desk-loan-before-tick.png`) |
| HR | Plain refusals, nothing half-made, double click safe | **Met** | AC-6, 7, 8 are break-tested. Reviewer traced the money path: no commit, a locking re-read, one deduction |
| HR | Record "Paid on / by" and change it later, with history | **Met** | AC-18 to AC-22, Version rows (`05` §6) |
| HR | Reminder to tick Documents returned; "accepted, no deduction" row | **Met in code, partly seen** | `hr_home_rows` (`advance_loans.py` L1510-1563), AC-49, 50, 52 in tests. Home strip never seen in a browser (`04` "not done") |
| HR | Desk screen agrees with itself | **Partly met** | Our pill says "Paid on {date}", but the stock "Paid Amount 0.00" and the list view still say Unpaid (D-5). Accepted as a stock limit, but the list words are not covered by your 12 Dec note |
| **Employee** | Card: Waiting, Waiting for payment, Paid on {date}, never "Repaying" early | **Met** | DOM 51 checks incl. AC-48; browser seen on the pre-fix build (`shots/phone-*`). Fix-round wording (short months, no month promise after a failed accept) tested by DOM only |
| Employee | Never sees the account, Payment Entry or another person's loan | **Met** | AC-48, AC-62; `_payout` sends three values only (`06` PRIV-1) |
| Employee | Their accept starts the deduction and never fails for payroll reasons | **Met** | AC-10, 11, 12, 17 and `test_ac12b` |
| **Loan Approver** | Can read the new fields, nothing else new | **Partly met, not checked** | The spec matrix says yes. Tests show the Approver is refused on the HR steps (AC-25). I found no test that the Approver can read Paid on / by. Low risk |
| **Line manager** | Nothing | **Met (by design)** | No code gives a manager a view. No new notice (AC-53) |
| **CXO** | Nothing; no aggregate | **Met (by design)** | The "loans paid" number was cut in the brief |
| **Accounts (release 2)** | Draft payment to check and submit | **Not met, by decision** | Not built. Setting `alvoraa_payout_mode` has one option, so it is real but changes nothing today. The Company help text "Choose one." reads oddly with one choice (`05` nit) |

## 2 · Spec and decisions followed

| Item | Built as decided? |
|---|---|
| A1 deduction does not wait for payment | **Yes.** Accept path takes an advance from this month (`05` §5). This is exactly what Q1 asks counsel about |
| A2 accept starts the deduction, kept if it fails | **Yes.** Savepoint, Comment, Error Log, HR Home row. Only `ValidationError` and `PermissionError` are caught |
| A3 test Full and Final | **Done** for the loan case (shows ₹0 against ₹26,500 owed). **The advance case was not tested.** The reviewer infers −₹10,000 from the code (`05` M2). Your 12 Dec acceptance names the −₹10,000, so you have accepted it. ALV-654 "must hold the advance case" is **not checked** |
| A4 same person may record | Yes. No refusal exists |
| Q-1 real component names | Yes. "Loan EMI" and "Advance Recovery" |
| Q-2 Home rows may name others; docstring edited | Yes (notes) |
| Q-3, Q-4, Q-5 | Yes. No "make another draft"; the positive "Will be taken from your salary" is gone |
| Q-7 setting built in R1, not hard-coded | Yes, but with one option only |
| No daily job, no bell | Yes (AC-53; diff has no job or notice) |
| Prototype differences accepted 12 Dec | Green label, "their card", "the documents back", bar/chip/header colours: accepted. **One difference is not in your list:** the Home row says "January 2027" for the slip, where AC-49 says "Jan 2027". The "fully repaid" row uses "Jan 2027", so the two rows disagree with each other (`hr_home_rows` L1543 and L1562, proven). Tiny |
| Reviewer and security findings | M1, F1 to F3, m1 to m4, m7 closed in fix round 2. n1 to n4 are P4 notes, open |
| Notes' own gap list | "Home rows need no feature gate" differs from AC-54's wording; the notes say why (feature is required). Fine |

## 3 · Scenarios nobody has covered

Labels: **proven** = I read it; **inferred**.

**Cross-functional impact**
| Scenario | Effect, size | Call |
|---|---|---|
| **Release day: old loans with a finished deduction and "Documents returned" unticked all become "fully repaid" rows on HR Home** on day one. The spec counts "Waiting for payment" and "accepted, no deduction", not this third group. **Proven** from the query (`repaid_loans`: any past loan with docs received, not returned). Size: unknown; Grace not checked. Home shows 5 of N | Add this count to the release-day counts. Tell HR. No code |
| Release day: every existing deducted loan says "Waiting for payment" on the employee's card, though paid years ago. HR can only fix them one at a time; no bulk record tool exists | Count first. If large, tell HR before main (07 §5 says the same) |
| A leaver with a loan or advance: Full and Final shows ₹0 (loan) or probably a negative figure (advance). Accepted by you; the pay of a leaver is wrong in HR's favour or against the person depending on kind | Accept, with the one-line release note. Make sure ALV-654 carries the advance case. Recheck at the next real leaver |
| Payroll already run for the month; salary component missing; Salary Structure missing for the borrower | Covered (AC-3, 5, 12). A borrower with no structure leaves the employee ID in the Error Log (P4) | Accept |
| Accounts or an auditor reads "Paid on" as a ledger fact. It is only HR's word; no money moves in Alvora | Release note says so. Dialog help already says "Alvora does not move money" | Accept |
| A Journal Entry paying an advance would show "paid" on Desk and "Waiting" on the card (n3) | Zero such rows today | Accept |
| Policy changed mid-loan (company starts naming documents after a loan began) | Fixed (m4) | Closed |

**Persona usage bias**
| Scenario | Effect | Call |
|---|---|---|
| HR works in bulk after release day, recording 20 past payments one by one | Slow and error-prone; wrong dates will show to employees | Wait and see after the counts; a bulk tool would be a new slice |
| HR forgets Record payment (D3, not built; only a weekly count, AC-60 by hand) | The deduction runs while the card says "HR has not recorded your payment". Nothing nudges HR | Accept for now. **Run AC-60 weekly from day one** or it does not exist |
| Phone-only employee reads English only | Hindi is not built (ALV-462) | Later, decided |
| HR person who never opens Home | The only reminder to return documents is a Home row. No bell, no email by decision | Accept. Watch success measure 2 |
| Manager with 40 reports | No manager view, so no load | None |
| Two HR users, one loan | Covered (AC-8) | Closed |
| HR who is also the borrower | Refused and logged | Closed |
| Desk list view still says "Unpaid" for recorded loans | HR scanning the list will think the tick failed | Log a ticket; part of ALV-654's neighbourhood |

**Persona psychology**
| Scenario | Effect | Call |
|---|---|---|
| **Advance taken from this month's pay while the card says "HR has not recorded your payment"** | The employee feels charged before paid, even if the cash was handed over. This is Q1 in human terms | Counsel Q1 before DTC. Keep the amber, calm wording |
| The employee's card now says "If you have already been paid, tell HR" | Invites the employee to challenge HR. Good for fairness, but HR may feel blamed on release day for old loans | Release-day note to HR: this is the system, not you |
| A wrong "Paid on" date looks authoritative, and only the employee can catch it | A quiet dispute later, over a date | Version rows give the trail. Accept |
| The same person records and "pays" (A4) | Weak check on money; the audit trail is the only control | Accepted by you |
| "Fully repaid. Give the documents back" appears for a person who has left | Excluded: only Active employees (proven `active` set) | Closed |
| An employee who accepted but sees no deduction (D1 refused) may think HR forgot | Card says "HR will set up the deduction" with no month (m2 fix) | Closed |

## 4 · Verdict

**Ready with notes.** Needs your yes before a push to dev: the list-view "Unpaid" word and the "January/Jan" difference, AC-51 left as is, and ALV-654 carrying the advance case. Needs doing before main: one browser pass on a stack serving this worktree's assets (the 21 Nov asset trap), the three release-day counts on DTC and Grace including "fully repaid, documents not returned", and counsel's Q1 and Q-6 answers before DTC sees any of it.

## Subtract pass
Removed my own plan to ask for a bulk "record payment" tool and a daily reminder job. Both are new work, and the data does not yet show the need. Nothing else.

## Open questions
| Question | Owner | Blocks |
|---|---|---|
| Q1: may an advance come off pay before the money is paid? | Surbhi with counsel | DTC |
| Q-6: does the 5-year retention answer cover payout records? | Surbhi with counsel | Nothing in the build |
| Accept AC-51 as is, and the "January 2027" Home wording? | Surbhi | Final go-ahead |
| Is the advance case added to ALV-654? | Surbhi | Release note |
| Counts on DTC and Grace, including the "fully repaid" group | Surbhi (read-only run) | Main |

## Assumptions
- `[ASSUMPTION]` All test counts quoted are the tester's and reviewer's; I ran nothing.
- `[ASSUMPTION]` The Loan Approver can read the new fields as the spec matrix says; not tested.
- `[ASSUMPTION]` The −₹10,000 Full and Final figure for advances is the reviewer's inference from hrms code, not a run.
