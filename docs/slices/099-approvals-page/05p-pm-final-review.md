---
slice: 099-approvals-page
artifact: 05p-pm-final-review
author: hrms-product-manager (final-review mode)
date: 2026-12-07
read_from: worktree .claude/worktrees/099-approvals-page, branch slice/099-approvals-page, HEAD c62cdc5c (as given in the task; I had no shell, so I did not run git or re-count commits behind dev)
status: for Surbhi. I recommend; she decides.
---

# 099 · Approvals page: PM final review

**Verdict first: READY WITH CONDITIONS.** The page does what Surbhi asked and the permission model holds. Five things need her word before main (section 4). One small thing, F-1, I would fix now (section 5).

**Labels.** Proven = I read the doc or code line that says it. Inferred = reasoned from reading. Not checked = I did not look. I ran no tests. Every test result below is from the test report (`04`) or the engineer's notes (`03`), so it is a reported result, not mine. I read the documents in full and did not re-read `portal.js` or `hr_api.py` line by line; the architect and security reviewers did (`05`, `06`, round 2).

## 1 · Persona needs

| Persona | Need promised | Mark | Evidence |
|---|---|---|---|
| **CXO** | Home keeps one count per kind; sees the page only with work waiting; a number never appears without a row | **Met** (one inferred change) | AC-104, AC-105 covered by DOM and Python tests (`04`, traceability). **Inferred, not in the brief:** Home and the bell now also count shift requests (AC-89, `HM_KIND`). The brief said "no change" for the CXO. Small and approved by Surbhi's Q1, but nobody told the CXO persona. |
| **HR Manager, several companies** | One page: fixes first, then leave, expense, goals, shifts, policies; only their companies | **Met** | Persona tests: HR of one company sees own, not the other; CXO sees both (`04`, X tests, break-checked). Spec 23.2 balance on leave rows met. |
| **HR, single-HR client (DTC)** | Clear everything waiting in one visit; the number on the menu equals what they can press | **Partly met** | Page and badge met (AC-1, AC-4, D4 fix: badge stays exact over 100). **Partly because:** (a) F-1: the employee's own reason is missing on a punch-fix row, and punch fixes are DTC's main load; (b) "See all" about 740 ms against a 500 ms budget (`07` Round 2); (c) D10: an HR login with no Company permission now sees an empty queue (`04` D10) and nobody has run the check on the 7 tenants. Memory note says DTC uses narrow User Permissions on purpose, so (c) is a real risk there, not a theory. Inferred. |
| **Manager with direct reports** | Sees leave, goals, expense they approve; attendance only with the submit right; never an empty attendance group; raiser cannot approve | **Met** | AC-16 (no `to_review` call without the right), AC-12 raiser refused, X "manager without the right" tests. AC-2 only partly covered: the badge sum for a manager with no review right is not asserted (`04`). |
| **Employee** | Must not see the item, the badge or the data; typed address drops to Home | **Met** | AC-5, AC-6, AC-55 covered; X test: Employee gets nothing and `to_review` refuses; break-checked by making `_may_review` always true (`04`). Real-HTTP checks: no state change on GET. Security round 2: SEC-1, SEC-2, SEC-9 Met. |
| **Store manager, 360 px phone** | One column; Approve and Decline on their own line, 44 px, right-aligned; no sideways scroll; reason box 16 px; bottom-bar item | **Partly met** | Measured in headless Chrome: buttons 96 x 44, 8 px apart, no scroll; "See their month" fixed to 44 px (D3) (`04` re-test). **Not met or not checked:** real phone (H4) not run; breakpoint is 420 px, not "below 420" (D8, P4); AC-44 (skeleton in 300 ms) has no test; Hindi not wired (ALV-462), so the Hindi-first store manager gets English only; the new punch-fix row was not seen in a real browser (`05` R2-7). |

## 2 · Spec followed

**Surbhi's recorded decisions, each traced.**

| Decision | Followed? | Evidence |
|---|---|---|
| Brief gate 1-4: Approvals item, cards moved, all kinds below, "not yours yet" quiet and uncounted, employees refused by the server | Yes | AC-1 to AC-17 covered |
| Pointer line on Attendance (D1), Approvals third (D2), Policies kept last (D3) | Yes | AC-47, AC-48, AC-7 covered |
| Design v3, v3.2 (phone buttons on own line) | Yes, with listed differences | `04` lists 9 differences from the prototype (colours, long day text, shift row). All are cosmetic or follow a later decision of hers |
| Q1 shift Approve/Decline built | Yes | `decide_shift_request`, 22 tests, real-HTTP checks. **Note:** this is new server code; the brief said "no new endpoint". She approved it at the spec gate, so it is a recorded change, not a drift |
| Q2 balance fails soft; Q4 cap of 5; Q6 and Q10 "Already approved by name", name only to the entitled | Yes | AC-22, AC-18 (test added in fix round 1), AC-108 to AC-115; leave B2 byte-for-byte test |
| Q9 past-start shift rows listed, not counted; Q14 her wording | Yes | AC-86, AC-106, AC-107 |
| Strategy gate: no production dump; "20+" cap only if measurements force it | Yes | AC-116 not built; seeded data only |

**Differences and gaps.**

| Item | Kind | Approved by Surbhi? |
|---|---|---|
| D7: person first on the row replaces ALV-509 "day first" | Built differently | **No, still waiting** (`03` s.10, `04` D7) |
| F-1: own reason missing on punch-fix row | Specced (AC-9) but not built; prototype also omits it | **No** |
| F-4: old card's "Shift 09:00 to 18:00" and "never deleted" line dropped | Built differently | Within the prototype she agreed, but she was not told |
| "Say no" became "Decline" | Built differently | Prototype's word |
| "See all" about 740 ms, 329 statements | Over budget (`nfr-budget.md` 500 ms) | **No, her written OK is required** (OPS-39) |
| AC-32, AC-35, AC-44 | No test | No. AC-18 and AC-39 were closed in round 1; AC-93 now passes |
| AC-67, AC-68 (DTC-sized timing) | Not run | Release step, not hers yet |
| `test_attendance_correction` | Never seen to finish this round | Inferred low risk (`05` R2-4); CI must run it |
| Unexplained one-off error in `test_leave_063_rules` | Not explained | Treat as open until CI is green |

## 3 · Scenarios not covered

### Cross-functional impact
| Scenario | Likely effect and size | Label | Recommendation |
|---|---|---|---|
| **A leaver who is an HR login keeps the Company User Permission** (R6) | Keeps seeing every fix and the helpful HR sentences for that company. Moderate: personal data, small number of people | Proven by code reading (security R6) | Fix before main: offboarding step or a daily check. Surbhi's call |
| **Manager changes or transfers while a fix waits** | Row follows the server's scope and "becomes yours" date. Low | Inferred; server decides, no test of a mid-flow transfer | Accept; add to the dev human checklist |
| **Payroll cut-off**: HR clears fixes on Approvals while "Before payroll" stays on Attendance | Two places for one month-end job. Low-moderate: HR may clear one and forget the other | Inferred | Accept; watch for the "where is the payroll card?" ticket. Do not move it now |
| **Held days still not on the page** (brief: later) | HR clears held days on Attendance but sees "Nothing is waiting for you." on Approvals. This can read as "all done" before payroll. Moderate | Inferred | Log a ticket; consider one line in the empty state |
| **Shift approval creates a Shift Assignment from today** | Changes attendance for days not yet marked; marked days are left alone | Proven (AC-82 test, synthetic data) | Accept; human check H8 on dev |
| **Notifications "Open" and Home rows now point to `#approvals`** | Bookmarks and old training notes saying "Attendance, Waiting for you" are stale | Proven (AC-49) | Accept; one line in release notes |
| **Security log may not receive refusals on production** (ALV-391) | The refusal trace the spec promises may not exist in prod | Proven for the known bug; not checked on dev | Log a ticket (already open as R3) |

### Persona usage bias
| Scenario | Likely effect and size | Label | Recommendation |
|---|---|---|---|
| **Single HR at DTC with 100+ fixes at month end** | Header says "101 waiting" (a floor) while the badge says 131; "See all" costs about 740 ms. Moderate, rare | Proven (D4, DevOps) | Accept with her written OK; page by 10 if a real login is over 500 ms |
| **Manager taps Approve in a hurry, twice, on a poor phone network** | Lock on leave, expense, shift; row says "may have gone through". Low | Proven for leave and shift; AC-35 (expense double tap) untested | Log a ticket |
| **HR who never opens the Attendance page** | Pointer line is the only hint of where the cards went; they will not need it. Low | Inferred | Accept |
| **Shift supervisor with the submit right and no HR role** | No scope check beyond Frappe's own; can tell a real request name from a made-up one (m1-r, P4) | Proven by code reading | Accept in writing (R8) |
| **Manager with 40 reports** | 5 rows per group, then "See all". Fine for leave; for "not yours yet" capped at 100 in memory | Proven | Accept |
| **CXO who looks once a month** | Sees Approvals only if work is waiting; may be surprised by a new shift row | Inferred | Accept |
| **Hindi-first store manager** | English-only page for a Hindi-first user; ALV-462 open | Proven | Log a ticket; not this slice |

### Persona psychology
| Scenario | Likely effect and size | Label | Recommendation |
|---|---|---|---|
| **Employee who filed a punch fix sees the answer "Declined", with no sign HR read their reason** | If F-1 stays, HR never sees the employee's words, so a decline can feel unfair. Moderate for DTC, where counsel treats these as the employee's own evidence (27 Nov) | Proven (`05` F-1) | **Fix now** (section 5) |
| **"Already approved by Priya"** | Manager learns a colleague decided; a stranger learns nothing. Designed on purpose | Proven (AC-108, AC-110) | Accept |
| **Manager sees "typed by the employee, not scanned" when a manager typed it** (F-2) | Contradiction on the same row; HR may doubt the screen. Low | Proven (`05`) | Fix in the same edit as F-1 (one word) |
| **"Not yours yet" group** | A manager sees colleagues' requests they cannot touch. Quiet, uncounted, dated. Could read as "you are being watched" or "HR does not trust me". Low | Inferred | Accept; watch for questions |
| **A red or high badge on the Approvals item** | Creates pressure for a manager with 40 reports; no ranking of people, only a count of work. Low | Inferred | Accept |
| **Gaming** | A person decides everything fast to clear the badge. The decline reason is mandatory (1-140), approvals take one tap. Low-moderate | Inferred | Accept; success measure 2 (decided within 2 working days, quality) will show it |
| **Raiser cannot approve own request** | HR who raised a fix sees it quiet with "Not to decide: you raised it". Fair, and says why | Proven (AC-12) | Accept |

## 4 · Verdict: READY WITH CONDITIONS

**Reason: the feature works and is safe for each persona I checked, but five decisions are Surbhi's and the page has never been seen on DTC-shaped data.**

Conditions, none of which needs code except the first:
1. **F-1** fix (section 5) and, with it, F-2.
2. **"See all" about 740 ms:** her written OK (OPS-39), after the engineer re-times it three times on the same seed. Trigger to page it: over 500 ms for one real HR login.
3. **D7:** her yes that "person first" replaces ALV-509 "day first".
4. **Before main:** D10 query (an empty result is the pass), OPS-44 (previous production tag exists), R6 (offboarding must remove Company permissions), and CI green on `test_attendance_correction` and `test_leave_063_rules`.
5. **On dev:** run the human checklist H1 to H4 and H8 from `04` (leave, See all, HR with no company, a real 360 px phone, shift with punches). Nobody has seen the page on a real server with seeded data.

Accept and ticket: AC-32, AC-35, AC-44 (no tests); D8, D9 (P4); m1-r, F-3, F-4; held days on the page; Hindi.

## 5 · F-1: fix now or ticket?

**Fix it now.** Reasons:
- It is a **regression**: the old card showed the employee's own reason; the new row hides it. HR loses a fact they have today (proven, `05` F-1).
- AC-9 names it. The prototype omission is a prototype gap, not a decision (inferred: Surbhi was shown no discussion of it).
- Cost is one line plus one DOM check (`05`), no server change, no new data. Cheaper than a ticket, a deploy and a second review round.
- It matters most at DTC, where punch fixes are the main load and the employee's note is the only evidence HR has for an unfiled request.
- Bundle F-2 ("typed by the employee" when a manager typed it): same function, one word.

**Catch:** Surbhi's rule is that a change to an agreed prototype needs her yes. This one restores a removed fact and adds no new screen element, but I recommend asking her in one line: "Add the employee's own note to the punch-fix row?" If she says no, accept the gap in writing and log it.

## Subtract pass
I deleted from my draft a persona table for each of the nine design differences and a re-listing of the security items (the reviewers hold them). I added nothing as a new requirement; the only new asks are decisions that already sit with Surbhi.

## Open questions
| # | Question | Owner | Blocks |
|---|---|---|---|
| 1 | Add the employee's note to the punch-fix row (F-1, with F-2)? | Surbhi | The fix |
| 2 | Accept "See all" at about 740 ms (OPS-39)? | Surbhi | Dev push (recommended after re-timing) |
| 3 | D7: person first replaces day first? | Surbhi | Closing the ALV-509 check |
| 4 | D10, OPS-44, R6: who runs them and when? | Surbhi, with devops | Main |
| 5 | Should the empty state say held days are not here? | Surbhi | A future ticket |

## Assumptions
- `[ASSUMPTION]` The test figures in `04` and `03` are accurate; I did not re-run any.
- `[ASSUMPTION]` DTC is the tenant with the heaviest punch-fix load (from memory notes, not re-checked in code).
- `[ASSUMPTION]` Real tenants hold Company permissions for HR logins; this is exactly what D10 will confirm.
