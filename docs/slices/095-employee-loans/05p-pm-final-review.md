# 095 Advances and loans: PM final review (step 5c, after the push to dev)

Author: product manager agent. I recommend; Surbhi decides. Risk tier 1 (pay, personal data, who sees what).
**What I read:** worktree `/Users/mac/hr-app/.claude/worktrees/095-loans`, branch `slice/095-loans`, commit `16acc7ed` (the commit you named). Documents: 00 policy, 01 brief, 02 spec (with her decisions), 03 notes (base and rounds 1 to 4), 04 test report, 05 review, 06 security review, 07 §5 and its updates, 00-STATUS, and the picture `screens/r3_e_loan_waiting.png`. I also read `advance_loans.py` at the lines named below. **Not read in full:** `01b`, `01c`, `06b`, `prototype-v8` (I took their content from the spec, which quotes them), and the other r3 pictures. **Not done:** I ran no test and opened no browser. I could not run git here, so `git rev-list dev...origin/dev` was not run and **this file is not committed**. The caller must commit it by path.

## Bad news first

1. **A request can never be declined, by anyone.** The Declined field is read-only (`advance_loans.py` line 122), and the decline step is in the unbuilt pieces 3 and 6 (03, "Not built"). **Proven by reading.** So a "no" has no place to go. A refused request stays "Waiting for approval" for ever, and it counts against the employee's one advance a month and one open loan (line 335 counts only requests that are not declined). The only way out I can see is for someone with delete rights to remove it. **Not checked.**
2. **Nobody is told.** No notice goes to the approver when a request arrives, and none goes to the employee when it is decided (piece 6). An emergency request at night waits until an approver happens to open the Desk list.
3. **Nobody has walked it in a real browser or on a real phone.** The hand cases H1 to H8 are still "Not run" (04, section 8). The 390 px picture is cut off, and the architect called the phone layout a P2 "not proven" (05, P2-1).
4. **Round 4 had no independent review.** The words "round 4" appear in neither `05-review.md` nor `06-security-review.md` (I searched both). Round 4 changed who can read a company's requests (m-2, m-4). Only the tester's re-check (04, last section) covers it.

## 1. Persona needs

| Persona | Need (source) | Verdict | Evidence |
|---|---|---|---|
| **Employee, store worker, phone** | Ask for an advance or loan, see the limit and the full cost before sending | **Met** (desktop-size screens) | 04 H1 to H4 written; DOM test 47 run, 0 failed; `r3_e_loan_waiting.png` shows cost line "₹5,300 a month for 6 months. You pay back ₹31,800 in all" |
| | Colleagues and line manager cannot see it | **Met** | 04 V1 to V3, over real sign-ins; request count hidden on the Employee form |
| | Read it on a phone (390 px) | **Not proven** | 04 V7; 05 P2-1; no real phone test |
| | Get an answer, and say "no, I do not accept" | **Not met** | Decline and "Not accepting this" are pieces 3 and 6. The page says only "You will see the answer on this page." |
| | Know what happens if I leave | **Not met** (by design) | The two sentences are held back until Surbhi and counsel C-4 agree (03, D5) |
| | Hindi | Not met, known | All users are English; ALV-462 |
| **Loan Approver / Management** | See the request, approve (edit amount or months) without seeing pay | **Partly met** | Desk only: the standard Submit; edits by write right. Approver sees no pay (04 V2). The main place, the portal Approvals page, is not built (pieces 3, 6) |
| | Decline with a note | **Not met** | Finding 1 above |
| | Cannot approve own request | **Met** | AC-50, AC-125; 04 H6 text. But see scenario X-1 |
| | Only own company's requests | **Met after round 4** | 04, re-check checks 1 and 2 (break-tested). Not independently reviewed (finding 4) |
| **HR Manager** | Tick documents, make the deduction, no approving | **Met** | `employee_advance_loans.js` lines 19, 21, 25 (three HR buttons); spec RULE-G, RULE-H; HR holds no submit right (03) |
| | Undo a wrong deduction | **Not met** | Only a System Manager can cancel an Additional Salary (04 V5). HR must raise a ticket |
| | Mark "not accepted" for the employee | **Not met** | Piece 3 |
| | Payment gate (no deduction before cheques) | **Partly met** | Documents gate built. Payment gate is not required while QS-5 is open (her decision 4 of 7 Dec) |
| **HR User** | Sees nothing, cannot act | **Met** | Spec 9.1; server actions refuse (QS-1). Residual: HR User can still type an Additional Salary by hand in Desk (spec R-4) |
| **Payroll (slip = report)** | The advance and EMI on the slip equal the report, to the paisa | **Met for DTC** | One shared function (`loan_amounts`); break-tests in 04 section 2; slip is refused at submit if they differ |
| | Report is quick at DTC size | **Partly met** | Loan part 0.01 s. The base report's own reads (ALV-615) are untouched: 2.0 s at 460 people with no attendance rows |
| | Grace | **Not met** | No report there until Grace has a rule set (Q-B). "Grace Advance Limit" Server Script is unread (T-1). Blocked |
| **CXO** | Nothing promised in this slice | **Met** | Sees no request (spec 9.1). A CXO in the "Management" profile becomes an approver |

## 2. Spec and Surbhi's decisions: followed?

Followed (checked against 00-STATUS and 03): her five spec decisions of 7 Dec (one documents tick; chip on advances only; slip check counts only the two components; Create deduction before payment while QS-5 is open; re-check call dropped). Her 8 Dec decisions (D2 Desk accepted and carried as ALV-614; leaver block widened; the seven v8 fixes; D3 approver with no Employee record keeps company scope; 4 to 5 s wait accepted; main waits for slice 100; videos and this review after the push).

| Difference | Approved? |
|---|---|
| Pieces 3 and 6 not built (Approvals page, Decline, Not accepted, Desk buttons, notices) | **Yes**, held for slice 100. But the spec's "Approve and Decline in Desk" (5.3) is half built: Approve works as standard Submit, Decline does not exist |
| Two plain Desk inserts at once can save two (AC-140) | Yes (ALV-614). The test is `expectedFailure` on purpose |
| "Open loans at one time" field deleted, fixed at 1 in code | Yes, round 3 |
| D1 built as option E (per-approver User Permission rows). Approver sees own-company staff names in the employee search | Yes, 8 Dec |
| Prototype v8 parity | **Not closed.** Round 2 fixed seven. 04 V7 lists seven more differences in the r3 pictures (chip placement, headings, radio circles, Back button, indented steps). The waiting picture still shows a bordered Back button and flush numbers. Her rule: any difference needs her yes. I found no yes for these |
| Test report setup (04, section 8) still lists the "Open loans at one time" field | Stale document, not a code difference |
| Employee page says "HR then asks you for your security documents and pays you by bank transfer" | Policy words, but at DTC the transfer is made outside the system, and QS-5 is open. The line promises something we cannot check |

## 3. Scenarios nothing covers

Labels: **proven** = I read it in a document or in code; **inferred** = my reasoning.

### Cross-functional impact

| # | Scenario | Likely effect and size | Label | Recommend |
|---|---|---|---|---|
| X-1 | **Approver who is also the borrower, DTC.** Management has one enabled user (03, E8). If that person asks, the system refuses them, and nobody else can approve | A blocked request with no way out. Small in count, large in feeling: it is the owner | proven | Surbhi decides: give a second person Loan Approver, or accept that the owner does not borrow through the system. Do before switch-on |
| X-2 | **Employee leaves mid-loan.** Exit stays by hand: HR types Balance today into the final settlement, edits the auto-listed advance line, sets the deduction's To date, saves the slip again (spec 5.6). Nobody checks that these happen | Money left unrecovered or a deduction running after exit. Medium. Whether the Full and Final Statement lets HR edit a line is still a "to prove" from the brief (D0.7) | inferred | Fix before switch-on: one real run on dev with a made-up leaver |
| X-3 | **Held attendance days and pay.** The spec says nothing about a pay month where days are held (odd punches, memory "held is not a pay cut"). If a slip is late or held, does the EMI month move? An EMI is a fixed rupee amount, not scaled by payment days (AC-108) | A low-attendance month can leave little net pay after the EMI. No check that EMI plus other deductions stays under the wage limit (counsel C-1 says it is a legal question). Medium to large for a store worker | inferred | Ask counsel C-1 and DTC; log a ticket |
| X-4 | **Draft slip made before the deduction.** The check refuses submit and says "Save this slip again". A draft for last month does not block Create deduction (04 round 4) | HR sees a refusal in the middle of month-end payroll. Medium, and it was the plan | proven | Add the one HR line the tester asked for |
| X-5 | **System Manager only can cancel a wrong deduction** | HR waits for a ticket, in payroll week | proven | Decide: give HR cancel on Additional Salary, or accept |
| X-6 | **Grace** has a Server Script on Additional Salary that nobody has read | The deduction may be refused or changed at Grace | proven (unread) | Read before Grace; keep Grace out of scope |
| X-7 | Transfer to another company mid-loan | Old company's rules stay; deduction runs. The approver of the old company may lose sight of it | proven (spec 20.6, "Out") | Accept, ticket |
| X-8 | When an approver leaves: unlinking the login from the Employee leaves access | A leaver keeps reading requests | proven | Release note is written (00-STATUS). Make sure HR sees it |

### Persona usage bias

| # | Scenario | Effect | Label | Recommend |
|---|---|---|---|---|
| U-1 | **Store with no HR.** The store worker has only the portal. HR steps are Desk only. The store manager cannot see or help (by design) | The worker asks and cannot tell who to chase. Medium | inferred | Accept for dev; the "who to ask" line is Surbhi's call |
| U-2 | **Emergency at night.** Nothing wakes the approver (finding 2) | A medical emergency waits until morning, or longer. Large for the stated purpose of the policy | proven | Fix before switch-on. Pieces 3 and 6 are exactly this |
| U-3 | **Approver uses a phone only.** Approve is a Desk form | A Management user may never open Desk; the owner at DTC is 1 person | inferred | Same as U-2 |
| U-4 | **A refused request is stuck** (finding 1). The employee tries again and is told "one a month, one open loan" | The worker is blocked by a request nobody can end | proven | Fix before any real use; small build (decline) |
| U-5 | HR in a hurry disables a deduction instead of ending it; or amends it | Draft slip keeps it; the amend is refused with a plain sentence (round 4) | proven | Covered |
| U-6 | Many employees ask in the first week | Per-request approver edits on Desk, one at a time. Rate limit 5 an hour on send | inferred | Accept |
| U-7 | Hindi-first worker | Reason list, cost line, errors in English | proven | Known gap, ALV-462 |

### Persona psychology

| # | Scenario | Effect | Label | Recommend |
|---|---|---|---|---|
| P-1 | **Silence.** The page shows "Waiting" with no date for an answer and no notice. A worker in need reads silence as "no" | Distrust, or borrows from a moneylender, which is what the feature is meant to prevent | inferred | Fix with U-2 |
| P-2 | **Reason list.** Employee picks Medical, Accident or Death; HR Manager and Management read it. The screen says who reads it (AC-25) | Some will not ask, or will choose the least revealing reason | proven (design) | Counsel C-5 still open |
| P-3 | **Interest at 12% in an emergency**, plus cheques and a bond | Feels like the firm profits from distress. The "pay back ₹31,800 in all" line is honest. The cheque and bond words are policy, not ours | proven | Surbhi and DTC, with counsel C-4 |
| P-4 | **"HR then pays you by bank transfer"** on the waiting screen while DTC may pay outside the system | An employee holds a promise the system cannot keep | inferred | Soften the line, or settle QS-5 |
| P-5 | **Approver who is the owner** sees staff requests with reason and amount | Employees fear the boss reads their emergencies. Only Management can; the screen says so | proven | Accept; keep the message |
| P-6 | **Approver edits months downward** (a 6-month loan becomes 4) and the EMI rises | Worker feels judged or squeezed. The page names the change (AC-37). A blunt note is a risk | proven | Accept; watch first real cases |
| P-7 | **Gaming:** an HR Manager can back-date a request to dodge the monthly limit (spec E-4); HR User can hand-type a deduction | Small. Version rows show who | proven | Accept |

## 4. Verdict

**Dev: ready with conditions.** Use it on dev with made-up people only. It is safe: the read lock, scope and slip = report are tested and break-tested, and the loan policy is blank by default so nothing switches on. Conditions: (a) one real-browser and real-phone walk of H1 to H8 at 390 px; (b) Surbhi's yes or fix for the v8 differences listed above; (c) say plainly in the dev notes that a request cannot yet be declined.

**Main: not ready.** The reasons are in her own decision (wait for slice 100) plus these:
1. Decline, notices and the Approvals page (finding 1 and 2).
2. One independent read of the round 4 diff (finding 4).
3. DTC's four values, QS-5, counsel C-1 to C-8 and the missing clause 3. Counsel blocks switch-on, not release.
4. The migrate removes one DTC permission row for good (Expense Approver). The five rows must be in the release note first (07 §5).
5. Dry run on a copy of real data: not done (07 §5, bad news 1).

**Surbhi must decide:**
- Does a small "Decline" (the field plus one button) go into slice 100 first, or ahead of it? Without it, a refusal blocks the worker.
- Who is the second Loan Approver at DTC (X-1)?
- Does HR get cancel rights on Additional Salary (X-5)?
- Do the v8 differences stand, or get fixed (parity rule)?
- Is the "pays you by bank transfer" line kept (P-4)?

## Open questions (owner, and what it blocks)

| Question | Owner | Blocks |
|---|---|---|
| Interest method, advance while a loan is open, loan maximum months, HR may mark not accepted | DTC, via Surbhi | Switch-on at DTC |
| QS-5: does DTC post payments in the system? | DTC, via Surbhi | Payment gate; the payment line on screen |
| Missing clause 3 of the policy | DTC, via Surbhi | Nothing in code; full policy |
| Counsel C-1 to C-8 (wage limit, interest from wages, tax, cheques, written approval, exit recovery) | Counsel | Switch-on |
| What "Grace Advance Limit" says | Whoever has Grace site access | Grace only |

## Assumptions

- `[ASSUMPTION]` Nobody can delete a stuck request without a delete right. I did not check who holds delete on Employee Advance after the migrate.
- `[ASSUMPTION]` DTC's one-user Management profile is still true (03, E8, 7 Dec).
- `[ASSUMPTION]` The test counts in 04 are as the tester ran them. I did not re-run them.

## Subtract pass

I removed from this review: every finding the technical reviewers already made (cache clear order, sync cost, Comment hooks, the Redis queue note). I added nothing that needs new code except the decline step, which is already specified in the spec.
