---
slice: 208-leaver-empty-seat
ticket: ALV-793
artifact: 05p-pm-final-review
author: hrms-product-manager
date: 2026-12-25
read: this worktree, branch slice/alv-793-leaver-empty-seat, head 8a8c6000 (head and commit list taken from the session's git snapshot; I ran no git command, so whether origin/dev has moved is not checked)
tier: 1
---

# 208 - PM final review: a leaver's seat shows empty

## Verdict

**Ready with listed gaps for a push to `dev`. Not ready for DTC production.** The leaver part works in tests; the replacement part misses common cases, the nightly job is not built, and nobody has looked at the chart in a browser.

**Not met: Grace.** Nothing is built or run for Grace, and a joiner with no branch is never seated by this code.

There is no `01-product-brief.md` and no `02-functional-spec.md`. The slice started from your direct request, so I judge it against your own words. `01c` was written after the build.

## The example

1. Anil is Store Manager at Ambala. One place. No seats report to it.
2. Anil gives notice. HR adds Sunita, his replacement, a week before he goes.
3. Sunita is not seated, because the seat is still Anil's. Nothing tells HR.
4. Anil's last day passes and HR marks him Left. His seat now reads empty.
5. **Sunita is still not put in it.** The system only tries on the day her record is created. The chart shows "Vacant" while Sunita is already doing the job. HR must find her in "In no seat" and press Place.

If HR adds Sunita after step 4, she is seated by herself. That case works.

## 1. Persona needs

| Persona | Need | Result | Evidence |
|---|---|---|---|
| HR (saving the record) | Leaver's seat empties on save, with no right on positions | **Met** for a past last day; **not met** for today or later | `register.py:991-1078`; `test_leaver_seat_208`; no caller of `free_seats` besides the hook (05 review, R1) |
| HR Manager (DTC) | Seats for everyone, safely, with undo | **Partly** | Rehearsal with invented people: 108 seated, 43 left for HR (04). No real dry run |
| HR Manager (Grace) | The same for Grace | **Not met** | Waiting on managers; script and joiner rule need a branch (`alv793_seat_the_unseated.py:157`, `hiring.py:276`) |
| Manager looking at the chart | An empty seat where someone left | **Partly** | Tests read the figures. No browser check (03, 04) |
| Employee who left | Name and photo gone, history kept | **Met** for a past last day | Chart "as at" an earlier day still shows them (tests, 03) |
| Employee who joins | Lands in the right seat | **Partly** | Only one exact fit, on the day the record is made |
| Other employees | Nothing new exposed about them | **Met** (read, not clicked) | No new endpoint; no future date stored (06) |
| CXO | A true "Seats vacant" figure | **Partly** | True for past-day leavers; wrong for Inactive, future-day, and people waiting in the tray |

## 2. Your six statements

| # | Your words, short | Followed? | What differs | Did you approve the difference? |
|---|---|---|---|---|
| 1 | Empty seat until another person with the same designation | **Partly** | Also needs same branch and department; only new records; not manager seats; not two-fit cases; no retry | Branch, department, one-fit: yes (decisions 5, 6). No retry and no promotions: **never asked** |
| 2 | DTC keeps positions; same for Grace; ask each client later | **Partly** | DTC built, not run. Grace not started. "Ask each client" needs no switch | Waiting for Grace: yes (statement 4) |
| 3 | Create positions and hierarchy from designations, branches, reporting lines | **Partly** | Script does it for DTC, in rehearsal only. Department is also in the match | Department: yes |
| 4 | DTC first; with no branch, use designation and manager | **Partly** | DTC first: yes. No-branch rule: **not in the new code.** The older "propose positions" tool can work without a branch but also groups by department (`api.py:293-297`); not run | **No** |
| 5 | Future last day: store nothing, nightly check empties | **Partly** | "Store nothing": done. Nightly check: not built (ALV-791) | Yes, as release order |
| 6 | HR seats manager and dotted-line seats by hand | **Partly** | Joiners: done. Script can still fill a seat that becomes a manager's seat in the same run (security R2-1, left as is) | **No** |

Two smaller differences from the approved analysis: the sheets have no "Change this?" column (a separate skip file is used instead), and the one-page summary is a text file. I found no approval for either.

**State of proof.** `03` records a module-by-module run "on the final head", without writing the SHA. Both reviews read `0af936a0`; the script was changed after that (commits `8defb563`, `3a796c38`), and I found no independent re-check. CI has not run. I ran no tests.

## 3. Scenarios nothing covers

Sizes are my judgement. "Proven" means read in the code, not run.

### Cross-functional impact

Leave, attendance, payroll and appraisal code in `alvoraa_portal` does not read seats (searched; only a translation line). The effects stay in org structure.

| Scenario | Effect | Size | Label | Advice |
|---|---|---|---|---|
| S1. Replacement added before the leaver goes (example above) | Seat reads empty though the person exists | Large, likely common | Proven | Fix before DTC production: when a seat empties, tell HR who in the tray matches |
| S2. Promotion, transfer or designation change | Old seat stays filled by them; the new empty seat stays empty. The hook acts only on "Left"; seating only on a new record (`hooks.py:259-271`) | Large over a year | Proven | Log a ticket |
| S3. A manager or dotted-line seat empties | Stays empty until HR places somebody; nobody owes the dotted-line feedback meanwhile; no reminder | Medium | Inferred | Log a ticket |

### Persona usage bias

| Scenario | Effect | Size | Label | Advice |
|---|---|---|---|---|
| S4. HR marks leavers "Inactive", not "Left" | Seat never empties. 10 of the 26 non-active seat-holders in the 24 Dec extract were Inactive (00); whether they really left is not checked | Large at DTC | Code proven, habit inferred | Tell DTC HR in one line now; log a count of "Inactive but seated" |
| S5. HR types the wrong last day, then corrects it | A wrong past year **removes every seat link that began after it** (to Deleted Documents). Correcting the date does not bring links back or move an end date (`register.py:1068-1075`). No test | Rare, hard to notice | Proven | Fix before DTC production, or at least show the saver what was removed |
| S6. The joiner is not seated and the saver is not told | It is silent by design. At DTC an HR User has no right on positions, so someone else must Place | Medium | Silence proven; DTC rights from code comments | Fix now if cheap: one line, "Not seated. See In no seat." |

### Persona psychology

| Scenario | Effect | Size | Label | Advice |
|---|---|---|---|---|
| S7. After the script, a manager's seat reads "open" while its holders wait for HR | A person sees their own job marked "Vacant" and fears being replaced. In the rehearsal, 43 people waited on 3 seats (invented data) | Large on day one | Inferred | Settle question 1 before the run |
| S8. Seat counts raised to today's headcount now look like a plan | Every exit adds to "TO FILL", even with no plan to replace. CXO reads hiring demand; a key seat shows red; managers expect a hire | Medium | Inferred | Accept, and tell HR to lower the count when a role is not refilled |

## Open questions - my recommendation

Owner of each: Surbhi.

| # | Question | Recommendation | Why, in one line | Blocks |
|---|---|---|---|---|
| 1 | Should the one-time script seat existing people into manager seats (by hand stays for new joiners)? | **Yes**, shown row by row on the sheet for you to approve | These people already hold the job; otherwise HR raises one seat by 34 places by hand (rehearsal), and R2-1 goes away | DTC run |
| 2 | Who sees "Vacant"? | Keep today's rule | A manager covering a gap should see it, and no name is shown | Nothing |
| 3 | Joiner with a department, seat with none | Keep: they wait in the tray | A wrong seat is worse than one tap | Nothing |
| 4 | Ended dotted lines and Closed child positions keep a seat by hand | Change: ignore both, as a ticket | A seat with nobody under it today is not a manager's seat | Nothing |
| 5 | Old over-fill gap through job openings | Separate ticket | Older than this slice and touches every client | Nothing |
| 6 | Delete the sheets 30 days after the run? | **Yes** for sheets; keep `undo.json` longer (how long is for counsel; I am not a lawyer) | Sheets hold names; the undo file is the record of the change | DTC run |
| 7 | A last day of today also waits | Accept | It costs one day once the nightly job exists | Nothing |
| 8 | S1: when a seat empties and someone in the tray matches, what happens? | Show HR the name with one Place button; do not seat by itself | HR knows whether that person is the replacement | DTC production |

## Before the next step

1. Before `dev`: open the chart on the local bench, mark one made-up person Left, and look. Your request is about a screen nobody has seen.
2. Before `dev`: CI on this head, plus the `hrms` org tests, which CI does not run (07).
3. Before DTC production: the nightly job on the same build, an independent re-check of the script, a dry run you have read, and answers to 1, 6 and 8.
4. Note that a push to `dev` puts this slice in the path of the next release to `main` (07, OPS-1).

## Assumptions

- [ASSUMPTION] Replacements are often entered before the leaver's last day. No DTC data checked.
- [ASSUMPTION] Grace has few or no branches, from your "in case branch is not there". Grace data not opened.

**Kill criteria:** if the DTC dry run cannot seat most people without HR fixing seats by hand, stop and revisit the by-hand rule before applying.
