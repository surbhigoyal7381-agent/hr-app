---
slice: 181-deduction-limit (ALV-704)
artifact: 05p-pm-final-review
author: hrms-product-manager
date: 2026-12-16
tier: 1 (pay)
verdict: ready with listed gaps (for dev). Not ready for main or for switch-on at Grace.
---
# 181 Deduction limit: PM final review

**Bad news first.**
- **One need is not met, by an approved decision:** the HR person who lowers an EMI gets no "within the limit now" confirmation. The banner just disappears (note dropped, C2).
- **The feature has never been seen on a real payroll-made slip.** Every slip in the tests was written straight to the tables (04 finding 6). AC-30 (edit a row and save) and AC-69 (Change monthly amount) were never run.
- **A green "0 of 40 slips are over the recovery limit" can read as "all clear" and "lawful".** It counts 3 of the 15 s.18(2) deduction heads on slip gross. Counsel has not answered. I am not a lawyer.
- **The warning is on the moment it deploys.** Empty means 50, so no switch-on step exists. The only off-switch is 0, per company.

**What I read.** Worktree `/Users/mac/hr-app/.claude/worktrees/181-deduction-limit`, branch `slice/181-deduction-limit`. Docs 01, 01b, 02, 00 (with the strategy gate), 03 to 07, the five final code files' behaviour through `recovery_limit.py` and the two JS files, and screenshots 6 (read) and the file list. **Not run by me:** any test, bench or browser. Test results below are the other agents' claims, labelled. Labels: proven (I read the line or screenshot), claimed (a report says so), inferred.

## 1. Persona needs
| Persona | Need promised | Status | Evidence |
|---|---|---|---|
| HR Manager | Told which slips are over, before submit | **Met** (data and screen) | `result()` and `slip_onload`, `recovery_limit.py` 41-89; screenshot 1 (claimed in 04 §7); Rule tests, claimed 77 OK (05 round 2: re-run by the reviewer, proven there) |
| HR Manager | One line on the Payroll Entry, count plus up to 10 names, "and N more" | **Met** | `payroll_entry_reprocess.js` 29-52; screenshot 6 shows 14 of 40, ten links, "and 4 more" (proven) |
| HR Manager | Setting beside Advance limit; empty 50, 0 off; bad values refused; changes on record | **Met** | Data field (gate 2, proven on bench); guard 152-174; AC-5 to 10 tests; Version row test |
| HR Manager | Slip never blocked, submit stays | **Met** | No validate hook (reviewer AST check, proven); nothing in the diff touches submit. **Not automated** (AC-27, 36) |
| HR Manager | After lowering an EMI, sees it is now within | **Not met, by decision C2** | No note exists. Banner goes on reload. Prototype's "within" note screen was not built |
| HR Manager | Banner follows a real edit-and-save | **Partly met** | `onload` re-runs after Save (Frappe `save.py` 46, proven by reviewer). AC-30 never run with a real row edit |
| HR User | Sees the slip banner; no limit change | **Met** | AC-37 and AC-5/6 tests (claimed, break shown). HR User cannot open a Payroll Entry (stock), so no entry line: as specced |
| CXO | Nothing new | **Met** | Brief decision. A System Manager with no HR role gets 403 on slips and sees nothing (04 finding 1). Whether Grace's CXO login holds HR Manager: **not checked** |
| Employee | Sees nothing | **Met for this slice's output** | `slip_onload` skips non-HR (line 79); getdoc test 200 with no key (claimed); print and PDF hold no words (03 fix round 1, claimed, not re-run by the reviewer) |
| Employee | (not this slice) Slip Comments readable | **Open, ALV-708** | Gate 1 proven: an Employee-only user reads slip Comments. Includes the existing held-day note |
| Line manager | Sees nothing about the team | **Met** | Same role test; AC-62 over HTTP (claimed) |

## 2. Spec followed
**Built as specced:** AC-1 to 22, 26 to 29, 32 to 38, 47 to 57, 60 to 67, 70 (per 04 and 05, claimed; the reviewer re-ran 4, then all 77 in round 2).
**Differences, all approved by the user on 16 Dec:**
| Difference | Approved? |
|---|---|
| C1 Data field, not Float | Yes (strategy gate) |
| C2 no note: AC-39 gate recorded; AC-40 to 44 not built; AC-45, 46 kept as tests | Yes |
| C3 onload, not validate: AC-23 to 25 now apply to the load | Yes |
| C4 our own Payroll Entry onload, no edit to `hrms/` | Yes |
| C5 names escaped (new AC) | Yes |
| Q9 to Q12 defaults (toast only when changed; cancelled slip no banner; "40" counts non-cancelled; names A to Z) | Yes ("go with recommendations") |
| Toast words changed after C3 | Yes, agreed 16 Dec. Now in code, 01b, spec AC-4, test report H3 |
| Frappe 16.35.0, not 16.33.1 | Fact, no decision needed |

**Built differently from prototype-v1 (03 lists 5; I confirm each):** no Activity note; "limit off" line is white, not grey; no Submit toast; toast only on change; "Over limit" is bold text, not a chip. The strategy gate covers the first. **The other four are in 03 but I find no recorded "yes" for them. They are small; she should say yes once.**
**Specced, not met in test:** AC-27, 36 (not automated), AC-30 (partial), AC-64, 66 (migrate on a real dev copy, not run), AC-69 (not tested).
**Built but not specced:** the Error Log row is written directly (security B1 fix). It holds the slip or entry name and nothing else. It no longer says why the check failed, so whoever reads it (OPS-31) sees only "failed".
**A behaviour change to know:** since C3 a changed limit shows on the next open, with no re-save. Spec AC-31 and 71 were written for the old design.

## 3. Scenarios not covered
**Cross-functional impact**
| Scenario | Effect, size | Label | Recommendation |
|---|---|---|---|
| Grace's slips hold none of the three components, or a tenant renamed one | Silence forever, and a green "0 of N" on the entry. Medium | inferred (EC-11; Grace not checked) | Before switch-on: read Grace's real component names |
| HR lowers the monthly amount (slice 174 to 176) on a draft slip | The slip's own rows stay old until the slip is rebuilt, so the banner may stay. Medium | inferred; AC-69 untested | Run once on dev (H1 plus a change) |
| Payroll Entry makes slips in the background, HR already has the entry open | The line may show the old count until a reload (Frappe reuses an open form for up to 2 minutes) | inferred | Log a ticket; say "reload" in the Grace walk-through |
| Submitted slip after the limit is lowered later | The banner shows today's limit, not the limit at submit; an old record starts to look "over" | proven by design (AC-31, 33) | Accept; say so to HR |
| Bank entry, Salary Register and exports | No warning there. "Make Bank Entry" is on the same screen | inferred | Accept; warn-only is her decision |
| Held days or part-month slips | Gross is lower, percentage looks high. The banner names the gross | proven (AC-22) | Accept |
| Migrate on real data | First run on real tenants is dev, then main | OPS-40 | Rehearse on a real copy before main |

**Persona usage bias**
| Scenario | Effect, size | Label | Recommendation |
|---|---|---|---|
| HR User does the slips, HR Manager owns the entry | The User sees slip banners only; the count line is the Manager's | proven (stock roles) | Accept; tell Grace who sees what |
| HR works in bulk and exports, never opens a slip | Sees nothing unless they open the entry | inferred | Accept |
| Switching the limit off or to 100 to quiet noise | Only a Version row, and a white one-line "limit is off" that does not stand out (reviewer, shot 7) | proven | Accept; ask Grace in the first month (kill criterion d) |
| Hindi-first HR, phone-only | English, Desk, laptop only | by decision | Accept, later |
| Two "Saved" toasts on a Company save | Small confusion | proven (reviewer R6) | Log P4 |

**Persona psychology**
| Scenario | Effect, size | Label | Recommendation |
|---|---|---|---|
| **Green "0 of 40 ... over the limit"** | "No warning" read as "lawful". Medium, and it is the front-page risk | proven (`payroll_entry_reprocess.js` 38-42) | **Fix now, one line**: make it neutral (white or no colour), or add "Checks 3 deduction types on gross pay" |
| Warning that never blocks | HR may learn to ignore it; the employer is still over the cap and the product told them | inferred | Accept; counsel Q1 decides |
| The list of names "over the limit" | HR could chase or judge people; Loss Recovery hints at a loss | inferred | Accept: HR-only, scoped to the reader's rows |
| Employee on ALV-708 | An employee can read slip Comments, including the held-day note. Not from this slice | proven (gate 1) | Ticket exists (ALV-708); not blocking |

## 4. Open before switch-on at Grace
| Item | Owner | Blocks |
|---|---|---|
| Counsel: is warn-only acceptable; does "wages" mean slip gross; must the screen say it leaves out tax and other s.18(2) heads | Surbhi to counsel | Any customer claim, sales and security-questionnaire wording. Not the build |
| Residual risk accepted in writing (01c section 11: warn-only, 3 of 15 heads): **not yet accepted** | Surbhi | Switch-on at Grace |
| Grace's first run: which slips, who reviews the count, and a baseline of today's hand-check time | Surbhi, Grace payroll | Success measures; kill criterion (a) |
| OPS-31: who reads the Error Log after that run, and when. Default: the shipping engineer | Surbhi | Release plan |
| ALV-708: employee-readable slip Comments | Security engineer, Surbhi | The held-day note; any future slip note |
| Migrate rehearsal on a real copy (OPS-40) | DevOps, Surbhi | **Main**, not dev (dev is the first real-data run and is undone by setting 0) |
| Architect P3 left open: `fixtures_095.login` rollback can undo a test's earlier setup (test code only). Plus 3 neighbour-test errors that look like leftover site data (inferred) | Test engineer | Nothing in the product |

## 5. Thriving-workplace lens
Engagement: no effect. Collaboration: no effect. Inclusiveness: English and laptop only; no employee affected. Transparency: pay-protection shown to HR only; the employee is told nothing, so the benefit does not reach them in this slice.

## 6. Verdict
**Ready with listed gaps, for her decision to push to dev.** The code is small, can never stop a slip, shows nothing to employees or managers, and the two security findings were fixed and seen to fail first. Before she tests on dev: run H1 to H3 plus one edit-and-save on a real slip, and decide the green line. **Not ready for main or for switch-on at Grace** until counsel answers, the residual risk is accepted in writing, and Grace's components and first reviewer are known. I recommend; she decides.

**Subtract pass.** Removed from this review: a re-listing of the security and architect findings, the full AC list, and a CXO-tile suggestion. Nothing else.

**Assumptions.** [ASSUMPTION] Grace uses the three components by these names. [ASSUMPTION] The four prototype differences beyond C2 need one yes from her. [ASSUMPTION] Test results are as the other reports state, except where marked re-run by the reviewer.

**Kill criteria (unchanged from the brief).** Grace does not run payroll here or lacks these components; counsel refuses warn-only; a slip fails to save because of the check; HR sets the limit off in month one.
