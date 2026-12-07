# 095 Employee loans — SPEC APPROVED 7 Dec 2026; /slice-build started (impact analysis)

**8 Dec 2026, fix round 2 (the last automated round), built on slice/095-loans (rebased on origin/dev 389457d9). Surbhi's decisions of 8 Dec 2026:** D2 Desk (two plain inserts at once save two) is accepted and carried as a ticket, the red test stays red on purpose. D3's wider leaver block (HR's "Documents received" and "Create deduction" are refused for a leaver) is accepted. The seven prototype-v8 differences are all fixed (start screen cards only, Cancel then Send to Management, form in its own card, "Your request" title bar, short month names, "In all you pay back", list rows as v8). N1 (Employee form Connections count) and N2 (leaver wording per step) are fixed. The base pay report's per-person reads are a separate ticket, not in this slice. Details: 03-implementation-notes.md, "Fix round 2". Next: re-test, then Surbhi decides on dev.

**8 Dec 2026, fix round 1 (of at most 2):** D1 to D6 and the "Try again later" wording are built on slice/095-loans (rebased on origin/dev 1ac56954). The four red tests are green; break-tests of D1 to D4 each failed for the right reason. D5: employee screens as drawn in prototype v8, minus the parts of pieces 3 and 6 and three lines that need Surbhi or counsel (list in 03-implementation-notes.md, "Fix round 1"). D6: the loan read is one query (0.6 s to 0.01 s at 460 people); the base report's own cost (about 3 queries a person, 1,390 in all) is NOT fixed and needs Surbhi's decision. **Open for Surbhi:** (1) fix the base report's per-person reads (touches payroll_slip.py)? (2) D2 on the Desk door is narrowed, not closed. (3) Not walked in a real browser. Next: independent review of this fix round, then her decision to push to dev.
**7 Dec 2026, build:** Surbhi approved the impact analysis and DevOps view ("approved, go with all recommendations"). Pieces 0, 1, 2, 4, 5 built locally on slice/095-loans (see 03-implementation-notes.md). Pieces 3 and 6 wait for slice 100.

**7 Dec 2026, Surbhi:** "approved, go ahead with the design and prototype." The approved scope is Revision 4 on top of Revisions 3, 2 and 1. Next: 01b redesign + prototype-v3, DevOps §2, then her design check.

**Design feedback 7 Dec 2026:** approver may edit amount (v4); employee or HR may mark an approved request "Not accepted" with a note, all three told (v5); HR marking it is a per-company setting (v6). Prototype: https://claude.ai/artifact/T96xcx9EXm4tBcF1NJaVRn (v6). Open: D1, D3-D9, D11, D12, and DTC values for advance-while-loan, interest method, max months, HR-may-mark.

**7 Dec 2026, later:** design approved through prototype v7 ("rest go with the design"; Approvals page is the main place, Desk is the backup). DevOps OPS-30 to OPS-50 adopted as recommended ("go with the DevOps recommendations"). Next: security and privacy requirements (01c), then the functional spec (02).

**7 Dec 2026, security:** 01c rewritten (12 SEC, 6 PRIV). Surbhi took the defaults for QS-1 to QS-4. QS-5 (DTC records payments in the system?) is open. ALV-600 tenant check: 0 advances on all 10 sites, so nothing is exposed; the fix is the first build task of 095. QS-2 means a small prototype redraw (decline only when the limit has dropped). Next: functional spec (02).

**7 Dec 2026, spec:** 02-functional-spec.md written: 23 stories, 82 points, 144 ACs. Ready passes with conditions. Piece 0 = ALV-600 fix. Waiting on Surbhi for: one documents tick, the limit chip on advances only, slip/report counting only Advance Recovery and Loan EMI, Create deduction before payment while QS-5 is open, dropping the approver re-check call (OQ-S8). Grace blocked until "Grace Advance Limit" Server Script is read. Next: /slice-build 095-employee-loans.

**7 Dec 2026:** DTC's real policy arrived (`00-client-policy-2026-12-07.md`; Surbhi confirmed it is DTC's). Surbhi chose "option 2": Request Advance (Employee Advance) plus an HR-set recurring Additional Salary, extended to the policy, with every number a per-company setting. The product manager wrote **Revision 1 at the top of `01-product-brief.md`**. The 4 Dec text is kept below it. **Next step: Surbhi approves, changes or drops Revision 1. Nothing else starts until then.**

**Revision 4, 7 Dec 2026:** approver = the Loan Approver role added to the tenant's Role Profile (DTC: "Management" only; Desk access on); no new setting. Declined tick + Decision note approved. Q-F approved (monthly base from the Salary Structure Assignment); DTC no-salary count to run later by someone else. Q-A yes, Q-B yes. DTC values still not given: advance-while-loan-open, interest method, maximum months. Still pending: her approval of the revised brief, counsel list C-1 to C-8, three read-only Desk checks at DTC.

**Revision 3, 7 Dec 2026 (her decisions):** interest method is a setting (Flat / Reducing); "advance while a loan is open" is a yes/no setting; approver is a dedicated role **Loan Approver** (holds read, write, submit on Employee Advance; "approved" = submitted, with a Version row; counsel question C-8: is electronic approval "written"?); the employee enters months, the approver may edit, the maximum is a per-company setting; cheques are ticks only; exit recovery is manual. **All settings now live per company on the Company record** (HR Settings withdrawn). The 9-field settings table is in the brief (D3). DTC values not given: interest method, advances while a loan is open, maximum months. **Still open:** Q-F (which salary the 30% uses, plus the 25-versus-89 data count), Q-A, Q-B, her approval of the revised brief, and the counsel list. Top of the brief is Revision 3, then 2, then 1.

**Revision 2, 7 Dec 2026 (later):** Surbhi: DTC and Grace will run payroll fully in the system, so the report and the slip components must stay in sync. Added at the top of the brief (Q0 to Q9). New hard requirement R-SYNC: the advance and EMI amount on the slip and in the Workings report come from one source (hrms `get_additional_salaries`), with a test that can fail. Settings move from the Rule Set to HR Settings (the Rule Set does not exist for Grace, inferred). Approver by Submit right, not a Workflow. Grace needs a read-only check first: its rule set list, its "Grace Advance Limit" Server Script, its frozen draft-slip job. Still pending her approval of Revisions 1 and 2. New decisions Q-A to Q-F are in the brief.

**What changed (Revision 1):** the custom `Employee Loan` DocType route is replaced. No new DocType found necessary. Interest-free is replaced by 12% on loans. The custom approver setting becomes a Frappe Workflow role. Open: R5 questions and counsel flags R7.

## History
**Paused 4 Dec 2026.** Surbhi: "since the feature of requesting advance is already there let's wait for this feature of loan based on the actual policy of DTC."

## Done (4 Dec; now partly superseded, see R9 in the brief)
- 01a UX opportunities scan · 07 DevOps §1-3 (OPS-1..29; OPS-25 to 29 fall away)
- 01 brief (4 Dec decisions kept for the record; Revision 1 wins where they differ)
- 01b design + prototype: **partly superseded**, UX designer to redraw
- 01c security & privacy requirements: **partly superseded**, security engineer to re-issue

## Before the spec (step 8 of /slice-start)
1. Surbhi decides Revision 1 (R3 conflicts, R5 questions Q-1, Q-2, Q-3, Q-7, Q-10).
2. UX redraw of the request screen. Security re-issue of 01c.
3. Counsel (blocks switch-on, not the build): R7 C-1 to C-7.
