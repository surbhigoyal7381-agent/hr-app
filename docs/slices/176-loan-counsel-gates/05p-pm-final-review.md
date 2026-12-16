---
slice: 176-loan-counsel-gates
artifact: 05p-pm-final-review
author: hrms-product-manager
date: 2026-12-13
status: for the user's go-ahead decision (I recommend, you decide)
---

# 176 Loan counsel gates: PM final review

Risk tier 1 (pay). Read: branch `slice/176-loan-counsel-gates`, HEAD `c4ddc0994`, worktree `176-loan-counsel-gates`. I read the brief, spec headings, impact analysis (§0, §17), implementation notes (§4, §9-§12), test report, architect and security reviews (with their re-reviews), DevOps §5, the card block in `portal.js` (L15280, 15345, 15390, 15533-15590), `check_borrower_active` in `advance_loans.py`, the Print Format JSON and `browser/03`. I ran no test and no server. Labels: **proven** (I read it) / **inferred** / **not checked**.

**Verdict first: READY WITH CONDITIONS.** The code does what counsel asked. The conditions are human steps, not code (section 4). **No real slip may be printed for signature until counsel approves the words.**

## 1. Persona needs

| Persona | Need promised | Result | Evidence |
|---|---|---|---|
| CXO | Nothing changes; a "loans on hold" count was set aside as later | **Met** (nothing promised) | Brief §8. No CXO screen touched. |
| HR Manager | No deduction until payment is recorded, with proof (UTR, or cash tick + date) | **Met** | `_start_deduction` is the only door; review 05 §5b; B1 break test; UTR never in a list or log (QA tests). |
| HR Manager | Old "No" loans held; release only with slip date, how signed, witness for a thumbprint, and a scan | **Met** | Review 05 US-5, US-6, US-7; `browser/06`, `07`. |
| HR Manager | One printable bilingual slip; Home rows; clear refusals | **Partly met** | Slip: one A4 page, real PDF, Hindi renders (test report). **Not print-ready:** counsel has not approved the words and no native Hindi reader has seen it (AC-114). Batch printing is later work. Home rows are checked by DOM and unit tests only, not in a browser (test report, Task 5). |
| Loan Approver | Approval text no longer promises a salary month; cannot read the signed scan | **Met** | Notes §9; SEC-6 tests refuse the Approver and the borrower. Approvers can still see the UTR and witness name on Desk and REST. The security engineer accepted this; **you have not**. |
| Employee (phone) | Plain words: "Nothing is taken until HR records that you were paid"; old loan: "Nothing is deducted yet" | **Met** | `portal.js` L15576, L15536-15537; screenshot `browser/03`. |
| Frontline, low literacy, may have no login | Paper slip in Hindi + English, a thumbprint with a witness, a "Read out to the employee in ___ by ___" line | **Partly met** | Print Format has the witness line and the read-out line in both languages (proven, JSON). **Screens are English only**: `hi.csv` has no row for any of these sentences (notes §9, ALV-462). The card correctly says "You do not need to do anything on this phone". The card was not seen on a real phone (test report defect 3; later screenshots are a desktop browser). |

## 2. Spec and your decisions, followed or not

| Decision | Built? | Evidence |
|---|---|---|
| Q-G: refuse a release if a by-hand Loan EMI overlaps | **Yes, narrowed correctly** | `_manual_overlap` counts only rows Alvora does not own (review re-check Q2, M1 fixed). One-off row test added (notes §12, B15). Soft spot: HR could set `ref_doctype` by hand and slip past it (security re-check, accepted as path 1). |
| Hold old Advance rows too | **Yes by code reading; no Advance-specific test checked by me** | `_make_live` treats both kinds the same (impact §0.9; review US-5). **Not checked:** a test that names Kind Advance. |
| Screens never promise a salary month | **Yes** | My grep of `portal.js` finds no "this month's salary" or "next month's salary" left on a request screen. Month appears only after payment is recorded (L15586). The server still sends `this_month` (kept for a test; P4). |
| ESS wording "We pay you the advance. It is then taken back in one go from your next salary. No interest." | **Verbatim for the advance** | `portal.js` L15280-15281, L15345; DOM tests 095. The loan line differs on purpose (L15350). |
| Months left on old-loan screens | **Yes** | `portal.js` L15390 (`months - paid_before`); "for 1 month" fixed (notes §12); Desk bar. Recorded in impact §17 item 7. |
| Until 176 is live, DTC and Grace take no new advances or loans and import no "No" rows | **Not built and not written down.** | It is a human instruction. My grep of the whole slice folder finds it nowhere (only the rollback note OPS-23 says "tell HR to stop accepting"). Production runs the unlawful code today (impact §0.1). **Put it in the release note and tell DTC and Grace HR in writing.** |

Built but not specced: the Desk chip and bar wording change (m2), which the architect asked for; it matches the approved prototype except "Jan to Jun", which became "for N months" (notes §11). Specced but not built, by design: retention, the 50% cap, batch print, a dispute screen.

## 3. Scenarios not covered

**Cross-functional impact**

| Scenario | Effect, size | Label | Call |
|---|---|---|---|
| Full and Final for a leaver. The refusal says "Any amount still owed goes in their Full and Final settlement" (`advance_loans.py` L780). Alvora writes no `paid_amount`, and stock F&F reads `paid_amount` for Employee Advance. | HR may be told to recover an amount F&F will not show; or, for a held loan, told to recover what counsel says must not be taken without a signature. Money, medium-high. | **inferred** (AC-101 only tests the refusal text) | **Fix now**: engineer shows one real F&F build; reword the line for a held loan. |
| ALV-659 changed loan, or a released loan whose deduction HR cancels | No way back (review m4): employee silently stops repaying. | proven (review) | **Log a ticket**; BA owns the rule. |
| Payroll closes after payment is recorded | Handled by `first_open_month`; the employee card says "next salary". An employee paid on 2 Dec reads that as December. Later, so lawful. | proven | Accept. |
| Attendance-held days (slice 104) and a small salary month | Nothing stops a loan EMI taking most of a low month. The 50% cap is outside this slice. DTC runs no payroll yet (memory 11 Dec), so no one is hit today. | inferred | **Log a ticket** before DTC's first payroll. |
| Multi-company | Scan reader and duplicate UTR are company-scoped, tested both ways. | proven | Met. |
| Manager or company changes mid-flow | Rules follow the request's company. | inferred | Accept. |
| Rollback after rows exist | Old code deducts at accept again. | proven (DevOps §6) | Release note; fix forward. |

**Persona usage bias**

| Scenario | Effect | Label | Call |
|---|---|---|---|
| HR forgets to record the payment | Employee waits, company never recovers. Home row asks HR. Row text is not tested in a browser. | inferred | Accept; check on dev (P10). |
| HR prints no slips for the old loans | Loans stay on hold for ever. Kill criterion in the brief. | proven (design) | Ask DTC HR before main. |
| Hindi-first employee reads the card | Sees English. Only the slip is Hindi. | proven | Accept; ALV-462. |
| Shop-floor employee has no login and cannot check the figure | Only the paper slip and HR's word. | inferred | Accept (by design). |
| HR works in bulk (412 old loans) | One slip at a time. | proven | Later (batch print). |
| Double click or two HR users on Record payment | Safe by code; the lock test proves the outcome but does not pin `_fresh` (B10). | proven | Accept. |

**Persona psychology**

| Scenario | Effect | Label | Call |
|---|---|---|---|
| The on-hold card tells the employee only to wait for a slip. It does not say "if the balance looks wrong, tell HR". The advance card does say "If you have already been paid, tell HR". | An employee with a wrong balance has no stated way to say so. Fairness, medium. | proven (L15537) | **Fix now, one sentence, after counsel sees it.** |
| "Nothing is taken until you have checked and signed" | Can read as "I can refuse and the debt goes away." | inferred | Counsel decides the words. |
| HR types a UTR or ticks a cash receipt for money never paid | The gate is HR's word. The employee sees date, way and month and can object. Open in spec §18. | proven | **You must say yes in writing** (section 4). |
| Pressure to sign or thumbprint on the spot | The slip says you may check first; the read-out line helps. Words not counsel-approved. | proven | Counsel. |
| "On hold · Started before Alvora" | Could read as distrust. The card says it is a check of figures. | inferred | Accept. |

## 4. Open items that need a human

1. **Counsel approves the English and Hindi slip wording** (D3, AC-114). Blocks any real print. Not a code change.
2. **A native Hindi reader** checks the printed slip and any Hindi row added later. Blocks real printing.
3. **ALV-671, Error Log (security M1):** on a server error, Frappe writes the UTR and witness name into the Error Log, readable by any System Manager. It is a product-wide behaviour, not new. **No written acceptance exists** (security re-check). You accept it or fix it first.
4. **M2:** the Access Log row for a scan open is written later by the scheduler. Check the scheduler is on for DTC and Grace (not checked by me).
5. **Written yes, still missing:** the HR-tick gate (spec §18); HR plus System Manager seeing every company's scan; Approvers seeing the UTR; the M4 `add_attachments` hole is fixed (notes §12), so it is closed.
6. **Release-day counts** (a)-(d), run by you. **(d) above 0 stops the release.** Not run on any real site.
7. **Counsel Q4** (is a "Yes" row enough?) and **Q3** (loans follow the advance rule) stay open and do not block the build. Q5 (leavers) needs the F&F check in section 3.
8. **Never run together:** the image build with the font, `bench migrate` on a non-developer site (rehearsed on a176 only), and a real phone. Dev is the first honest test.

## Verdict: READY WITH CONDITIONS

Recommend you allow a push to dev once the release note carries the DTC and Grace "no new advances, loans or 'No' rows" instruction. Recommend main only after items 1, 2, 3, 6 and the F&F check are done. You decide.

**Subtract pass:** I removed nothing from the build. I dropped a worry about the stock "Deduction from Salary" button (the code refuses it) and a duplicate of the m4 dead end.

## Assumptions
- `[ASSUMPTION]` DTC and Grace still have no submitted salary slips on these rows (memory, 11 Dec; not re-checked).
- `[ASSUMPTION]` The advance and loan wording you gave is for the employee screens only; the HR dialogs name the month after saving.

## Kill criteria
Stop if count (d) is above 0; if counsel says "Yes" rows also need a slip; or if DTC HR will not collect slips for held loans.
