# ALV-657 PM final review: the old-balances workbook

Reviewer: product manager agent, 12 Dec 2026. Risk tier 1 (money, who may change what). I recommend; Surbhi decides.

**Verdict: ready with listed gaps.** The built screen does what was decided. But nobody has seen it in a browser, and two facts about DTC's real people could stop the first confirm. Both are read-only checks (G1, G2 below).

**What I read.** Worktree `/Users/mac/hr-app/.claude/worktrees/alv-657`, branch `slice/alv-657-old-balances-workbook`. I read docs 00, 03, 04, 05 (both rounds), 06 (both rounds), `advance_opening.py` (`check_file`, `confirm_view`, `confirm_batch`) and the whole page JS. I ran no tests and no browser, so every test count below is **not checked by me**. There is **no brief, no design, no spec and no 01c in this folder**, and no `docs/slices/174*` here. So "the spec" means doc 00, the acceptance points in 03, and the decisions you gave me. Slice 174's docs: not checked.

## 1. Persona needs

| Persona | Need | Status | Evidence |
|---|---|---|---|
| HR Manager (uploads) | Download a blank template from the screen | Met (proven by reading) | `template()` plus a "Download template" button, JS line 113 and 147 |
| HR Manager | Match people by device ID with the name checked; Employee ID only for people with no device ID (the 10 at DTC) | Met | `_pick_person`; 15 `TestWhoThePersonIs` tests (reported, not re-run by me) |
| HR Manager | One file, all or nothing, every refused row listed with sheet, row, name and fix | Met | `check_file` saves nothing if any row is refused (`:896-901`); notice-period and late-structure rows now get a plain sentence (review round 2) |
| HR Manager | Know what happens next | Partly met | Text is clear in code. **Never seen on a real screen.** After Send, HR cannot see the rows anywhere (hidden by decision), only counts and two totals |
| Loan Approver (confirms) | A second person who is not the importer and not in the batch types two totals | Met | `confirm_batch` `:1156-1175`; tests named in 04 |
| Loan Approver | System Manager refused | Met | `:1158`; test `test_a_loan_approver_who_is_also_a_system_manager_cannot_confirm` |
| Loan Approver | Something to check the totals against | Partly met | Totals come from the old books, which is right for loans and loss. **Incentives have no old book** (security worry 1), so that total is whatever HR says |
| Loan Approver | Find the wrong row when a total fails | **Not met** | The approver sees only ID, name and kind, no amounts (`:1124`). A wrong total gives "add up again". Three wrong totals lock them for an hour |
| Employee whose deduction appears | Loans: the existing loan card | Met (as in 174) | unchanged |
| Employee | Loss recovery: see where the deduction came from | **Not met, accepted by you** (decision c) | Only a slip line "Loss Recovery"; the "What for" note is on a row the employee cannot read |
| Employee | Not be told early | Met by design (PRIV-3) | No notification in the diff (inferred) |
| CXO | Owed totals not distorted | Met | Loss and incentive rows are not in the owed list |
| CXO | See loss recovery or incentives brought in | Not met, never asked for | Nothing shows CXO these two sheets. Fine for now; say so |

## 2. Spec and decisions followed

| Decision (yours) | Built? | Evidence |
|---|---|---|
| Device ID + name; Employee ID optional | Yes | as above |
| Template downloadable from the screen | Yes | JS `template()` |
| Pending rows hidden from everyone until confirmed | Yes, Administrator excepted | `pending_row_conditions` and `pending_row_has_permission`; 5 read doors tested |
| Accepted risks (a) (b) (c) (d) | Yes, no code, as decided | 03 "Fix round 1" item 4 |
| System Manager refused at Confirm | Yes | `:1158`, with a test |
| Two totals at confirm | Yes | `_totals`, `confirm_batch`; one wrong pair is one strike |

Differences, all from the 12 Dec round and approved by you: the old single "grand total" was replaced by two; the Access Log check row no longer holds the totals (`:903`), so a System Manager cannot copy them from there.

**Two things in doc 00 are now stale** and should be corrected so nobody quotes them: "sees counts per sheet, never amounts" is still true for the approver, but 00 says "Draft rows are visible to HR User, HR Manager" (now hidden), and "Access Log: counts only" (the confirm row holds both totals; fine, it is history). Open item from review round 2: P4 items m5 are left on purpose.

Not built, not asked: Hindi text (no Hindi rows exist for this page; inferred from 03).

## 3. Scenarios nothing covers

### Cross-functional impact
1. **Vaneet is the only Loan Approver and is also an HR Manager.** If he uploads, he cannot confirm, and nobody else can. If another HR Manager uploads, Vaneet is the single confirmer. If he is ever "in the batch" (he has a loan row), he is refused too. Size: can block go-live. Proven by reading `confirm_batch`. Recommendation: **fix now (a decision, not code)**: name a second Loan Approver, or say Vaneet never uploads.
2. **Does Vaneet hold System Manager?** Not checked. If yes, he is refused at Confirm and nothing can ever go live. Recommendation: one read-only role query on DTC before the date.
3. **Salary components.** `Loss Recovery` (Deduction) and `Incentive` (Earning, "Depends on Payment Days" off) are not created by the app. DTC's existing `Incentive` component, if it is already used in salary structures, would change its pay-day behaviour when switched. Not checked at DTC. Recommendation: check before the first upload; decide create-on-migrate or not.
4. **Migrate first.** Five new fields reach a site only through `bench migrate`. Before then a loss or incentive file is refused in plain words (proven, `:818`). Size: small, fail closed.
5. **Org change mid-flow.** A person leaves, goes on notice, or a salary slip is made for the first month between Send and Confirm. The re-check at Confirm refuses the whole batch; HR deletes and re-uploads (design, doc 00). With 496 staff, one leaver in a large batch means a full redo. Recommendation: accept, tell HR in the go-live note.
6. **Payroll.** Incentives are paid by the next slip from the first month. A wrong first-month pick cannot be undone by one person. Recommendation: accept; the month is shown on the confirm card.
7. **Stock form still pays an incentive with one person** (accepted a). Nobody should tell DTC "incentives need two people". Wording point for sales and training.

### Persona usage bias
1. **The confirmer cannot see which row is wrong.** A typo in one of 400 rows means three wrong totals, then an hour's lock on the only approver, while HR cannot see the rows either. Likely to happen in the first week. Recommendation: **log a ticket**, not a fix now; the smallest help is that HR can see per-sheet totals in the batch history.
2. **The 10 people with no device ID** type an Employee ID; a mistyped ID is refused with a sentence (met). A Hindi-first HR user gets English text only.
3. **HR works in bulk, in Excel.** Pasted device IDs with a letter or leading zero fail the whole-number check (03 note 4). DTC IDs are inferred to have no leading zeros (memory), not checked in the real sheet. Recommendation: run DTC's real file through Check before the day.
4. **Phone-only or CXO.** The page is Desk, so neither will use it. Fine: both are out of scope.
5. **HR will read the "Confirmed" card once and close it.** "You cannot delete the batch after this" is true; a mistake is then fixed row by row on its own page. Not tested with a person.

### Persona psychology
1. **A loss recovery appears on the slip with no notice and no card** (accepted c). The employee sees a deduction for a shortage they may never have been told about. This is the one most likely to cause anger and a dispute. **Counsel's answer is still open and blocks DTC using that sheet.** Recommendation: do not upload the Loss recovery sheet until counsel answers and the tenant notice names it.
2. **The importer knows both totals; the confirmer is told to type them.** Anyone can simply read the totals out. "Typing it yourself is the check" only works if the confirmer adds up the old books alone. With incentives there is no old book. Recommendation: say so on the screen or in the go-live note; accept.
3. **Offsetting.** Decision (d) covers only moving an amount between a loan and a loss recovery. **The same trick works inside the incentives total (give A Rs 10,000 more, B Rs 10,000 less) and between two loans.** Not named in any accepted risk. Size: the company is not out of pocket; one person is paid wrongly. Recommendation: **write it down as accepted risk (e)**, or ask for per-person amounts to the confirmer.
4. **Vaneet holds all the keys** (HR User, HR Manager, Loan Approver). The system forces two people, which is fair, but it also makes him the visible gate; if the totals do not match, he is the one blamed. Recommendation: accept; tell him the lock rule in advance.
5. **"Hidden from everyone" can feel like a trap to HR.** HR User sees nothing in Additional Salary until it is live. Mention it in the go-live note.

## 4. Thriving-workplace lens (one line each)

- Engagement: no effect, this is a migration. Collaboration: two people must agree, which is real. Inclusiveness: Hindi-first and phone users are excluded (accepted). Transparency: the employee is told nothing about a wage deduction, which is the weak point; limited by law until counsel answers.

## 5. Before go-ahead and before DTC use

| # | Item | Blocks |
|---|---|---|
| G1 | Does Vaneet hold System Manager? Who else can confirm? | First confirm at DTC |
| G2 | Counsel on recovering old losses from wages | DTC use of Loss recovery sheet only |
| G3 | DTC salary components `Loss Recovery` and `Incentive`: do they exist, and are they set right? | First upload with those sheets |
| G4 | Browser walk-through of the page (Desk), and the template in Excel | Go-live confidence, not the merge |
| G5 | Record accepted risk (e): offsetting inside incentives or between loans | Written decision only |
| G6 | `bench migrate` on dev and production | Loss and incentive files |

## Open questions
- Who is the second Loan Approver, or does Vaneet never upload? Owner: Surbhi. Blocks: DTC go-live.
- Does DTC already use an `Incentive` component with payment days on? Owner: Surbhi (read-only check). Blocks: the Incentive sheet.
- Counsel's answer on loss recovery. Owner: Surbhi / counsel. Blocks: Loss recovery sheet.

## Assumptions
- [ASSUMPTION] DTC device IDs are plain whole numbers.
- [ASSUMPTION] Doc 00 plus 03 plus your decisions are the spec, since no brief or spec file exists.
- [ASSUMPTION] Test counts in 03 and 04 are true; I did not re-run them.

## Subtract pass
Removed from my draft: a finding on the 2 MB size limit and on timing for 1,000 rows (both already listed as not checked in 03). Nothing else.
