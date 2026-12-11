# 174 · PM final review: old loans and advances

**Mode:** final review (`/slice-build` 5c) · **Date:** 11 Dec 2026 · **Risk tier: 1** · **Author:** hrms-product-manager. I recommend; the user decides.
**What I read (proven):** worktree `.claude/worktrees/174-loan-opening-balance`, branch `slice/174-loan-opening-balance`, HEAD `bcea4ccc7` per the brief (I had no shell, so I did not run `git rev-list` or any test). Brief with Decisions, 01b, spec (§0, §8-10 and every decision section to the owner-only trade-off), 03 (rounds 1-3), 04, 05 (re-review round 3: SHIP), 06, screenshots 02, 08, 09, and the code lines I name. **Not read:** prototype-v2 file itself (I used 01b's words for it), 01c, 07 §1-5, the playbook, `portal.js`. **Not checked:** any test result (all are the engineer's, test engineer's and reviewer's), DTC data.

**Bad news first.** Nothing is "not met" on the happy path. Four things are **not yet true** and the user should see them before go-ahead: (1) **ALV-654 is unfixed, so a leaver's old loan is still under-settled at Full and Final** (the F&F reads `paid_amount`, which is 0 on these rows); (2) **the "check the owed list before every F&F" go-live note, which AC-67 asks for, is not written** (I searched `docs/slices/174-…` 03-07: no match); (3) **`06-security-review.md` still says SHIP WITH FIXES and F1 (P1) open in its header and §7 (R-5)**; round 3 fixed F1 (05 re-review) but only §3 of 06 was corrected; (4) the user's written acceptance of R-1 and R-2 (06 §7) is not in the spec's decision lists.

## 1 · Persona needs

| Persona | Need promised | State | Evidence |
|---|---|---|---|
| **HR Manager / payroll** | One file brings every old loan/advance in; every bad row named with row, ID, name, values, fix | **Met** | Spec §6, 03 "message rule", test `TestPlainMessages` (04); screenshot 02 |
| | Nothing is saved if one row is bad; draft first; delete before confirm; plain deductions listed then removed | **Met** | AC-13, 16, 20, 30 pass (04); screenshot 02 shows the draft, "Plain deductions with no row" footer, Delete and Send right-aligned |
| | Old loan blocks a second loan | **Met** | AC-39/40 (04); message kept the code's "The company allows N at a time" clause (`advance_loans.py:510`) |
| | Leaver's balance right at F&F | **Partly met (out by decision)** | G6 was cut on 11 Dec. Owed list keeps leavers (round 3, `advance_opening.py:814-815`); but F&F still reads 0 (AC-67 documents it, "no code"). ALV-654 open. **Go-live note not written** |
| | Fast enough for 495 rows | **Partly met** | Engineer's 500 rows: Confirm 19.1 s (03). 04 did **not** re-measure; 1,000-row case not run |
| **Second person (Loan Approver)** | Confirm by typing the total; cannot see or derive it | **Met** | Rows dialog: ID, name, kind only (screenshot 05, `test_ac_25`); round 3: cannot read Draft/Sent rows by Desk/REST (05 re-review, 12 users × 5 doors) |
| | Cannot confirm own batch / other company / own row | **Met** | AC-21 to 23, QA `test_sec4_*` pass (04); 05 re-ran both modules |
| | Usable on go-live night | **Partly met** | A fat-finger third wrong total locks the person out for an hour (AC-26); they can see no row amounts to find the slip |
| **Employee** | Old loan on the page they already use, with what is owed, matching the slip | **Met** | Screenshot 08: "Started before Alvora", "5 of 10 paid. Still to pay back: ₹27,500", months, slip name "Loan EMI", note word for word; DOM test, 34 checks |
| | Phone use | **Not checked** | AC-44 (390 px) is on the human checklist; 04 says not done |
| | Hindi | **Not met, not worse** | English-only today (brief §11) |
| | Challenge a wrong figure | **Partly met** | Text only: "tell an HR Manager". No button (later, by decision) |
| **CXO** | Totals per company, no names, small groups joined | **Met in test, not seen** | `test_ac_47` (04). **No screenshot of the CXO view exists.** Note: a CXO who also holds HR Manager sees names for every company (06 Worry 2) |
| **Line manager** | Sees nothing, on purpose | **Met** | Screenshot 10 "Not permitted"; QA `test_sec10_*` |

## 2 · Spec followed

Each user decision of 11 Dec is traced:

| Decision | Built | Evidence |
|---|---|---|
| Q1 owed list in; Q2 HR Manager (+System Manager only with HR) imports; Q3 EMI as given; Q7 plain deductions removed in the same step | Yes | AC-10, 29, 30, 45-47 pass |
| Q5 signed sheet Yes/No only, blocks nothing | Yes | `test_ac_51`; **⚠ COMPLIANCE still open for counsel** (R-4: blocks DTC switch-on) |
| D-A, D-B, D-C | Yes | `test_ac_24/25`, `test_ac_2`, `test_ac_22` |
| R-D1/2/3 dropped (scan, refused download, upload limit) | Yes, none built | 03; 04 "not adopted" |
| Clear messages; record number in brackets | Yes | 03 |
| Review decisions 1-4 (leaver months, rows dialog, Desk wording, two-company card) | Yes | 03 round 2 |
| Re-review decisions (SEC-4 owner-only, 095 leavers, leaver past end month; owner-only trade-off) | Yes | 03 round 3; 05 SHIP |
| D5-D7 from 04 | Yes | 03 round 1 (D7: HR step 2 now "first deduction month") |

**Differences:**
- **Built differently, not separately approved:** AC-39 said the clause "The company allows N at a time" needs the user's yes. The code keeps it; the prototype omitted it. Covered only by the blanket "go with your recommendations". Low size.
- **Built differently, approved:** HR intro paragraph still says "nothing is taken from salary when you upload" (D7 note, user's call open in 03: say if changed).
- **Specced, not delivered yet:** AC-61 to 65 and 67 (restore drill, rehearsal, 24-hour check, landing proof, `is_private` search, F&F note); AC-36 1,000-row timing; AC-44 phone. All are the human checklist or release, not code.
- **Built, not specced:** nothing found.

## 3 · Scenarios not covered

### Cross-functional impact
| Scenario | Effect · size | Label | Recommendation |
|---|---|---|---|
| Leaver with an old loan: F&F (ALV-654) shows nothing owed; HR must type it | Under-settlement of a few thousand rupees each · M | proven (AC-67, `full_and_final_statement.py` per spec) | **Fix before DTC leavers settle**: write the go-live note now; ALV-654 next slice |
| First month is before a slip exists: first EMI silently missed | Balance on card too low · S-M | inferred; spec §6 rule 7 refuses a month already on a slip, tested | Accept |
| Admin cancels only the deduction, not the advance | Card says "Repaying" with no deduction; blocks later loans · M | proven (03 runbook) | Accept; runbook line must be in the go-live note |
| Maker of a draft leaves: only Administrator can read or delete it | Stuck draft · S | proven (05) | Accepted by the user, 11 Dec (owner: user) |
| Loan Approver role gives a finance person power to approve ordinary advance requests | Side effect · M | proven (spec §0, decision D-C) | Accepted |
| Uneven last EMI, or a person with both a loan and an advance, refused | Rows payroll cannot enter · M, count **unknown** | spec D4, O-2 | **Ask DTC payroll for the count (Q6)** before rehearsal |
| Old-loan balance already in the ledger (Q4) | Double count · L | open | Accountant must answer before go-live |

### Persona usage bias
| Scenario | Effect · size | Label | Recommendation |
|---|---|---|---|
| Employee never opens the portal page and no notice is sent (PRIV-3) | First sight of a "new" balance is the slip · M | proven, by decision | **Log a ticket**: a one-line go-live message from HR, decided with counsel |
| Second person types the total they were handed by the importer, not the old books | The two-person check becomes a rubber stamp · M | inferred | Go-live checklist: the second person gets the total from payroll's old register, not from HR |
| 3 wrong totals lock out the only finance Loan Approver at night | Go-live delay · S | proven (AC-26) | Accept; rehearse it |
| Payroll works in Excel in bulk, fixes one refused row at a time | Many re-uploads · S | inferred | Accept; rows are named clearly |
| CXO who is also HR Manager sees names for every company | Privacy · M | proven (06 Worry 2) | Count these people at the rehearsal |
| xlsx with real rows after many blank lines is cut short (06 F3) | Batch short; the typed total catches it · S | inferred | Accept |

### Persona psychology
| Scenario | Effect · size | Label | Recommendation |
|---|---|---|---|
| Employee sees a balance they never agreed ("they say I owe more") | Distrust, disputes · L | inferred | Counsel's signed-sheet question (Q5) must be answered before switch-on |
| "Why can't I see a reason or a dispute button?" | Feels powerless · M | proven (no button) | Log "Something looks wrong" as next slice |
| Owed list read as a debt ranking | Shame · L | proven it is name-sorted, no amount sort, no red (screenshot 09 foot line) | Accept |
| HR blamed for a wrong balance | Fear of the import · M | proven: drafts, delete, hidden total | Accept |
| Line manager feels blind | Mild · S | by design | Accept |
| Importer cannot confirm; two honest HR people may feel distrusted | Mild · S | inferred | Accept |

## 4 · Verdict

**Ready with listed gaps.** The built screens and rules match the agreed design and every recorded decision; the gaps are release gates and two documents, not code. Before the go-ahead I recommend: (a) update `06` so it matches the round-3 fix and the user's written acceptance of R-1 and R-2; (b) write the go-live note (F&F check, runbook cancel line, who supplies the second person's total); (c) get a CXO-view screenshot. Before **DTC switch-on** (not the push to dev): counsel on the signed sheet (Q5), the accountant on Q4, the payroll count (Q6), backup with a proven restore, rehearsal, Worry 2 count, PRIV-4 checklist, ALV-647 cause. You decide.

**Subtract pass:** I removed nothing from the built slice. I did not add a persona need the brief did not name.

## Open questions
| Question | Owner | Blocks |
|---|---|---|
| Counsel: must the employee sign before deduction? (Q5, ⚠ COMPLIANCE) | User, counsel | DTC switch-on |
| Is the old balance already in DTC's ledger? (Q4) | DTC accountant | Go-live |
| How many people have a loan and an advance, or an uneven last EMI? (Q6) | DTC payroll | Whether rows are refused |
| Send employees a go-live message? | User | Employee trust |

## Assumptions
- `[ASSUMPTION]` The test and review results quoted are accurate; I ran none.
- `[ASSUMPTION]` DTC payroll's HR Managers do not also hold System Manager (06 Worry 2 says not checked).
