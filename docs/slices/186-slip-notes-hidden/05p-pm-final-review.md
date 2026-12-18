---
slice: 186-slip-notes-hidden (ALV-708)
artifact: 05p-pm-final-review
author: hrms-product-manager
date: 2026-12-18
tier: 1
verdict: READY WITH CONDITIONS
---

# Slice 186: PM final review (HR notes on a Salary Slip stay HR-only)

**Verdict first: ready with conditions.** No note reaches the employee by any door the tests or reviewers found. Three things stand between this and a safe push to main: five risks nobody has accepted in writing (R1-R5), one decision about the Deleted Document copy, and the dev read-back as a real employee. You recommend nothing here; **Surbhi decides.**

**What I read:** brief (with her §12 and brief-gate answers), 01b, 01c via 06, spec 02, impact analysis (strategy gate), 03, 04 (round 2 PASS), 05 (round 2 SHIP), 06 (round 2 ready), 07 §5 via the others, 08. I grepped the built code for the hint and the "ⓘ" mark: `slip_notes.py:277` sends the hint only to HR; `salary_slip_recovery.js:26` draws "ⓘ" plus the server's words. **I did not run a browser or a test.** Labels: **proven** = I saw it in code or in a test report; **inferred**; **not checked**.

## 1. Persona needs

| Persona | Need promised | Status | Evidence |
|---|---|---|---|
| **Employee** | Never receives HR's notes, change history, e-mails, live push, `_comments`, digest | **Met** | 04 R2: browser gate 12 of 12 loads, 0 footer frames; `TestDoors`, `TestLiveRoom`, `TestFollow`, `TestCommentsCopy`; 06 B-1 closed, proven over HTTP |
| Employee | Own figures, ESS Pay, PDF unchanged | **Partly met** | AC-45 (figures) proven. **PDF and ESS Pay screen not run** (04 §4, 06 PRIV-2) |
| Employee | No empty Activity box telling them notes exist (UX decision D-B, "absent") | **Met** | Frame-by-frame capture after fix round 1; break-tested with old JS (04 R2.2) |
| Frontline, phone-only | Nothing new; API route closed too | **Met for the API**, phone-width Desk **not checked** | Server-side guard; 04 "not checked in browser: phone-width" |
| **Line manager** | Gains and loses nothing | **Met** | AC-48 proven (stock Frappe refuses; a pin on stock, not a guard of ours, 04 §3) |
| **HR Manager / HR User in scope** | Reads and writes notes as before | **Met** | AC-42, 44, 15; held-day note still posts for a machine account (AC-43) |
| HR | One hint line under the comment box (her D2 "yes") | **Mostly met** | Server flag proven on draft, submitted, cancelled; one element per frame in capture. **Grey and 12 px never checked by eye** (04 R2.2) |
| HR | Notes survive Cancel | **Met** | 05 m-2 fixed and break-tested |
| HR | Comment count badge in the slip list | **Not met, by her choice** | Q-1 "yes": D-6(a) stops keeping `_comments` |
| **Tenant payroll role** (not HR) | No notes | **Met** (by design, D-10) | DTC "Payroll team" 2 users, both also HR (08), so 0 lose sight |
| **CXO / System Manager** | Sees notes only with an HR role | **Met** (D-3) | `TestLists`; 08: 1 System Manager with no HR role (alvoraa.co), 9 Website Managers across 7 sites lose list sight; none could see a note today |

## 2. Spec and recorded decisions followed

**Followed, traced:** D1 Version history hidden (yes); D2 hint in the existing JS file, no new file (yes); brief-gate default "Activity absent" (yes); Q-1 `_comments` not kept (yes); Q-2 the four extra doors, 10 wrapped methods (yes); Q-3 System Manager with HR role gets every company (yes); D-8 production checks (done, 08: 0 notes, 0 follows, 0 print formats, on 7 of 7 sites); no migrate, no patch, no new DocType or field (yes).

| Difference | Type | Approved? |
|---|---|---|
| "ⓘ" mark before the hint | Built to match the agreed prototype (prototype parity) | Yes, by the prototype she agreed |
| 11 extra override keys (3 crm/india_compliance, 8 Frappe test modules) | Built, not specced; came from security blocker B-1; approach unchanged | **Not recorded.** The 8 test-module keys are the engineer's "decision for Surbhi" (03 §13) and are unanswered |
| Hide implemented by wrapping Frappe's footer class in the JS file | Different mechanism from the strategy text (corrected in fix round 1) | Same promise to the user, so no new decision; upgrade risk noted |
| AC-50 log line instead of an Error Log row | Built differently | Yes, proposed in the strategy she approved |
| AC-16 uses an Employee record, not a Leave Application | Built differently, labelled | Not stated; low stakes |
| AC-46 PDF, AC-53 to AC-55, AC-57 | Specced, **not done**. AC-53 to 57 are release steps | Waiting for her word to deploy |
| AC-56 timing test deleted, number kept | Specced, now a recorded figure only (in-process, not HTTP) | Reviewer's recommendation; accept |
| AC-37 "grey, 12 px" by eye | Specced, **not done** | Needs the human check (H2) |
| Brief §11 "support tickets" measure; brief Q6 (`hr_api.py` comment says Employee cannot read slips; production says they can) | Gaps named in the spec, no owner yet | Open |

## 3. Scenarios not covered

**Cross-functional impact**

| Scenario | Likely effect and size | Label | Recommendation |
|---|---|---|---|
| A real payroll run on a worker (Payroll Entry over 30 employees) creates slips under the new class override | A fault would stop a whole run. A main-thread run of 3 slips passed; the queued path was not run. **Size: high if wrong** | proven for 3 slips; queued path **not checked** | Fix now: run one queued Payroll Entry on dev before main |
| Payslip PDF, ESS Pay screen, `hr_api.get_payslip` | Employee loses nothing, per code; never rendered | inferred | Check on dev as an employee |
| Old `_comments` or Deleted Document copies on dev and demo sites | Notes could still be there; 0 on production | **not checked** (06 W3) | Count on dev before the read-back |
| Frappe upgrade, or a new app, adds a timeline door | Door stays open until someone tests it. Pin test misses 4 import shapes and never scans india_compliance (06 m-6, 05 R2-1) | proven | Log a ticket now; fix before the next app is installed |
| crm is on aahr and tft only; india_compliance on none (your 18 Dec check) | DTC and Grace have neither, so the crm/IC keys protect nothing there today. **What protects them is the 8 Frappe test-module keys**, which exist on every bench. Only 1 of the 8 was proven by running it; the hooks comment overclaims (05 R2-2) | proven (1 of 8) | Correct the comment; keep the keys |
| Another team's `hooks.py` edit lands between now and the push | Hot file; rebased once | inferred | Rebase and re-run the pin test before dev |
| Document Follow digest at send time (05 m-4) | An HR person who later loses the role keeps getting e-mails. Today 0 follow rows, e-mail muted | proven gap, 0 exposure | Log a ticket; owner and date needed |
| Employee Advance: Loan Approver comments stay visible to the employee (D-7) | Asymmetry: HR notes on a slip hidden, approver notes on an advance shown | proven, accepted | Accept (already D-7) |
| Org change: employee leaves, manager changes, HR person leaves | Rule follows "own slip" and "HR scope", not manager (AC-5, 7); a Left HR person still reads slip figures (01c W1) | proven for notes | Accept; W1 is a wider ticket |

**Persona usage bias**

| Scenario | Likely effect and size | Label | Recommendation |
|---|---|---|---|
| HR in bulk, 2,000 slips: no comment badge, so no way to see which slips carry a note | HR opens slips one by one. DTC's held-day months make this real. **Size: medium** | proven (Q-1 trade) | Accept; if HR complains, a "has note" filter is a separate slice |
| A new payroll hire on DTC holds only "Payroll team" | Their Activity area is silently empty. They file "notes are missing" | inferred | Add one line to the release note; the fix is a role, not code |
| HR head who is also the employee (small tenant) | Sees no notes on their own slip, with no reason shown | proven (D-5) | Accept; tell support |
| CXO once a month | Sees nothing unless the login holds an HR role | proven | Accept |
| Employee opens Desk on a phone | Not tested at phone width | not checked | Check on dev |
| Real fault in the rule (`access` change) | Every HR user sees an empty timeline and nobody is told. Whether the log line is written on production is not checked (06 W4, 05 m-5) | inferred | Check once on dev; name who reads the log |

**Persona psychology**

| Scenario | Likely effect and size | Label | Recommendation |
|---|---|---|---|
| **Employee's pay is held and the only explanation is now hidden.** The ESS Pay screen says nothing about held days | Trust: "why is my pay short?" goes to the supervisor, who cannot answer. The slice removes HR's raw words but does not replace them. **Size: high** at DTC and Grace | inferred | Log the plain-words held-day message as the next slice. It is the real fix for the fear |
| HR reads "The employee cannot see them" but the note can still reach someone (@mention e-mails a non-HR user, R2; Administrator; System Manager with HR role) | A sentence on screen that is slightly stronger than the truth. HR writes candidly and is wrong once | proven | Fix now, one line: soften to "Notes here are for HR. Others cannot read them from the slip." or accept R2 by name |
| Employee can still comment on their own slip by API (R3), and HR sees it | Rare; low | proven | Accept |
| A deleted note is kept in Deleted Document, readable by any System Manager (06 m-2/R5) | An HR person deletes a note to be safe; IT can still read it. **Size: medium** for trust | proven in code, not run | Her decision (see §4) |
| Employee suspects HR hides something once they hear notes exist | Real, the price of privacy | inferred | Accept; answered by the plain-words message above |
| HR blamed if a note leaks | Tests that fail on a leak now protect them | proven | Covered |

## 4. Open items that need her decision (plain list)

1. **R1 to R5 need her name and a date, or a fix** (06 §5). In words: (R1) a future door from an upgrade or a new app; (R2) an @mention e-mails a non-HR person the note; (R3) the employee can comment on their own slip by API; (R4) any note written before this ships is readable, so ship before DTC's first payroll and Grace's held days; (R5) the Deleted Document copy.
2. **Deleted Document copy (m-2):** fix with a small hook, or accept in writing. One System Manager without HR exists on alvoraa.co; none on the other six sites.
3. **Digest re-check at send (m-4, 05):** fix, or accept with 0 follows and e-mail muted today.
4. **m-6 (pin test misses 4 shapes and india_compliance) and m-7 (test leaves draft slips):** fix on this branch, or log. Neither is a security hole today.
5. **The 8 test-module keys beyond the brief:** a recorded yes (engineer's open question).
6. **Her call on the hint wording** (see the psychology row above): keep, or soften.
7. **Before main:** dev read-back as a real employee (AC-53, H1 to H5), including one queued Payroll Entry, the PDF/ESS Pay screen, the hint's look, and a check that the security log line is written on that stack.
8. **Not decided by anyone yet:** the plain-words held-day message (next slice); the support-ticket measure; brief Q6.

## 5. Thriving-workplace lens

Engagement: no effect. Collaboration: HR's record stays useful to HR. Inclusiveness: protects the phone-only and low-literacy worker from HR language; Hindi hint not in this slice. **Transparency: reduces visibility on purpose; fair only if a plain-words explanation follows.**

## 6. Verdict

**Ready with conditions.** The protection works and was shown to fail without the fix. Do not push to main until items 1, 2, 5 and 7 are decided or done. Items 3, 4, 6 and 8 can follow as tickets. I am not a lawyer; nothing here is a legal ruling.

## Open questions
Each of §4, owner Surbhi. Blocks main: items 1, 2, 5, 7.

## Assumptions
- [ASSUMPTION] The test reports are accurate; I did not rerun anything.
- [ASSUMPTION] Production runs the same app set as the a176 bench.

## Subtract pass
Removed: a finding on test-fixture shape (04 §3 covers it), a repeat of every reviewer finding. Nothing else could go.
