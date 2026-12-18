---
slice: 178-kra-anchored-scoring
ticket: ALV-669
artifact: 05p-pm-final-review
author: hrms-product-manager
date: 2026-12-17
status: for Surbhi's go-ahead. I recommend; she decides.
---

# 178 KRA-anchored scoring: PM final review

**Verdict: READY FOR DEV WITH THE SWITCH OFF. NOT READY TO SWITCH ON ANYWHERE.** Reason: with `kra_scoring_new_cycles` not "1", no By KRA cycle can exist, so the new scoring is dormant. What reaches every tenant is a set of fixes and one wording change (section 3, first table). Switch-on needs ALV-719 closed first (section 4).

**Not met (persona needs): none that blocks dev.** Two things are only partly met, and both are switch-on issues:
- Employee: "I can trust my score" is not yet safe. She can still cancel a low objective that has no approved reading, and it leaves her score (R5-2). Open in ALV-719.
- HR Manager: "one list at generation, fixed in place" works, but its time at 363 people was never measured.

**What I read:** brief, notes 03 (all fix rounds), test report 04, review 05 (Re-review 5), security review 06 (Re-review 5), the memory file. I read the prototype differences only as the engineer lists them, not the prototype page. **I had no shell, so I did not run `git` and did not confirm the worktree is current with `origin/dev`.** I did not run any test. Where I say "proven" I mean the reviewers' own runs, which I read. A few points I checked in code myself (marked "I read").

## 1. Persona needs

| Persona | Need promised | Status | Evidence |
|---|---|---|---|
| Employee | KRA guide and quiet line; no weight box | **Met** (switch on) | 04 AC-34 to 50: DOM tests; Create New Goal in an old cycle is today's form (AC-51 tests) |
| Employee | "Waiting for Rohit", never 0% | **Met** | Tree rows and Goals page say it (03 part 3); DOM test |
| Employee | Written sum in the review: "Sales 88.75% x 40% = 35.5 ... 77.5%" | **Met** | `explain` built on the server; review tests `ac76_to_ac79` |
| Employee | A score that only approved readings move | **Partly met** | Readings, definitions, dates, target, type, un-cancel are locked after an approval. **Gap: an objective with no approved reading can still be cancelled or retyped by her (R5-2, P1 for switch-on).** Her rule of 17 Dec is met on the review-item screens but broken through the live record |
| Employee | Another cycle's objective cannot slip into her By KRA review | **Partly met** | R5-1 (P2): the "held by another open review" rule can pull one in. Open |
| Manager | Approval card shows "0% to 40%" and "Why?" | **Met** | `inbox_api` card rows; DOM tests; break-tests in 03 |
| Manager | No typed KPI rating in By KRA; judgement sits in approval and feedback | **Met** | Refusal break-tested (03 part 2); N6 manager review keys (round 3) |
| Manager | Goal for a report shows that report's areas | **Met** | `get_kra_guide` access matrix (`_access` tests); manager hint names the person |
| HR Manager | Ready list: fix first / your decision / generate anyway, scoped to company | **Met** | `_review` TestReadyList, TestGenerate, TestRoleChange; scope break-tests |
| HR Manager | Generation of 363 people inside the request limit | **Not checked** | 04 AC-97: not run. Kill criterion in my brief |
| HR Manager | Desk fields say the old rule only applies to old cycles (AC-90) | **Met in code** | Descriptions are in `individual_goal.json` and `kpi.json` (I read). 04 listed it as a gap earlier; it is now built. **They show on every tenant, switch on or off** (section 3) |
| CXO | No one person's overall score on any leader page | **Met** | `get_goal_score` is the only door, subject after release or the manager line; test `score_is_in_no_other_answer`. CXO sees nothing new. Whether a CXO with an HR role reads more through the Desk change is the access-loss count in ALV-719 |

## 2. Spec and decisions followed

- **User decisions followed (checked against 03):** build it (14 Dec); D1 no overall score on Goals; D2 labels; D4 "counts for N%" only in the review; D5 guide with security look; role-change and waiting-readings lists; off-role goals counted nowhere and listed; cycle mark defaults to old; hourly job skips measured objectives; all 16 Dec "yes to all" prototype decisions; 16-17 Dec build decisions (lock by-KRA only, Administrator exempt, "This cycle started before KRA scoring" only where switch is "1", link text, brief flash accepted, target_value and goal_type locked, n-5 accepted, round 3 approved, her 17 Dec employee rule). M-4 is split to ALV-713. **No decision I could find was dropped.**
- **Built but not specced:** the lock on `period_start/end` and `is_future_plan` (found by sweep, round 4); the period lock in By KRA review items (she said "target"; reviewer accepted, one line for her to note); HR scope on `update_goal_status` (ALV-717), live behaviour change.
- **Specced, not fully proven:** AC-14 (before/after snapshot of every old cycle, appraisal, copy, KPI) is **not automated and not run** (04). This is the proof that "old cycles look and behave exactly as today", so it is the one I most want run on a copy of real data before dev. AC-74 (ready list loading and failure), AC-75 (50-row cap), AC-44 and AC-96 partly: no test. AC-97 to 100 (363-person time, 3G, headers, rollback timing): not run.
- **Differences from the prototype:** none known after part 3 (03), except: lock icon not drawn; "Open their goals" opens the existing tree filtered to the person (accepted by her). **Real browser, phone, 200% zoom and screen reader: never done.** Only DOM tests and a stubbed-server headless run. At 360 px the Goals, guide, measure and HR screens scroll sideways 17 to 19 px from the existing tab strip (not 178's cards).
- **Open code findings:** N10 (P3): a manager's retarget is lost after the employee renames; the reviewer's fix is to delete a guard. N9 (P4) backlog. M-3 commit-before-refusal (minor).

## 3. Scenarios nothing covered

### What changes for every tenant on deploy, switch off

| # | Change | Who feels it | Size | Label | Call |
|---|---|---|---|---|---|
| D-1 | **ALV-717:** HR can change a goal's status only for people in their own companies (was: any HR user, any company, skip the direct-report rule). | HR in a multi-company tenant, CXO-style HR | Medium. A cross-company HR user's button now refuses. Single-company tenants: none | proven in tests; who is affected on real tenants **not checked** | Tell DTC, aahr and Grace HR in one line before release. Count is in ALV-719 |
| D-2 | **Desk read scoping** (`permissions.py`): HR sees Individual Goal, KPI and related rows by Company, not all. | HR with a Company set; System Manager with no HR role and Administrator unchanged | Medium to large for a multi-company HR user: lists shrink without a message. Count of affected logins on DTC, aahr, Grace is **not done** | proven in code; count not checked | **Block on ALV-719 count, her yes per site, as she decided.** It is not tied to the switch, so dev-with-switch-off still carries it. Say so out loud when pushing |
| D-3 | **ALV-718:** a cancelled goal that reaches 100% stays Cancelled (it used to turn Completed). Live. | Employee, manager; reports that count Completed | Small. Anyone who cancelled then logged a full reading saw "Completed" before | proven (row 15 test) | Accept. Mention in release note |
| D-4 | **ALV-716:** the owner cannot change `upload_date` on an approved evidence row. This code is slice 179's, live on main. | Employee who re-dates a proof after approval | Small. Honest fixes ("I picked the wrong date") now go through the manager | proven | Accept; give the manager a way (he is allowed) |
| D-5 | **Wording on every tenant:** Desk fields `weightage` and manager rating now say "Used only by cycles scored by item weights. Cycles scored by KRA ignore this." (AC-90). With the switch off, nobody has a By KRA cycle, so HR will wonder what a KRA cycle is. | HR on Desk | Small, confusing. Breaks "looks exactly as today" | I read the JSON | Her call: ship (it is a static label) or gate. I recommend ship and mention it in the release note |
| D-6 | **HR ready list in an old cycle** says "This cycle keeps the rules it started with (scored by item weights). Generating works as it did before." (`portal.js` 26545, I read). It shows with the switch off, so it is new text for every HR user at generation. Not gated on `kra_on`. | HR | Small, but it names a model they do not have | I read; the spec-AC for this line not checked | **Fix now or ask her.** Same rule she gave for the review label: show only where the switch is "1". Also check the other old-cycle lines the same way: AC-65 second empty-state line, "Your own estimate" check-in label (**not checked** whether gated) |
| D-7 | **Two new Custom Fields and one `kra` field on review copies**, added at migrate with default "Item weights". Migrate time on a copy not timed. | All | Small | engineer proved the default re-reads after a dropped column | Time migrate on a copy (OPS-9) |
| D-8 | **The hourly job** skips objectives that have measures. Test `hourly_job_still_works_in_an_old_cycle` says old cycles still recalculate. I did not read whether the skip is gated on the cycle. | All | Small | reviewer-reported; gating not read by me | Accept |

### Cross-functional impact

| # | Scenario | Effect | Label | Call |
|---|---|---|---|---|
| X-1 | Payroll, increment, calibration read the goal score downstream (my brief X-6, question 9). Nobody answered. With the switch off, nothing changes. At switch-on, a score built differently feeds them. | Large at switch-on | not checked | Answer before switch-on. Add to ALV-719 |
| X-2 | `⚠ COMPLIANCE`: is the score tied to pay or promotion at any tenant? "Unapproved reading counts 0" needs counsel if yes. I am not a lawyer. Owner: Surbhi. | Blocks main-with-switch-on, not dev | open since brief | open |
| X-3 | Leaver or manager change mid-cycle: measures stop updating; new manager approves. Tested in access tests; a manager left with 40 waiting readings is not tested. | Medium | inferred | log a ticket |
| X-4 | Reports and exports that print the old item rows for a By KRA cycle (X-8 in brief). Not listed by the BA. | Medium at switch-on | not checked | add to ALV-719 |
| X-5 | Role change where only `Employee.designation` is hand-edited: no history row, no "Generate with the new role" button. | Medium, per person | stated limit; DTC and Grace not checked | accept, plain "Generate anyway" exists |
| X-6 | Test pollution: alvoraa_goals tests leave goals on a shared site, so the 178 ready-list tests fail if run after. CI order matters. | CI noise | proven in 03 | log a ticket |

### Persona usage bias

| # | Scenario | Effect | Label | Call |
|---|---|---|---|---|
| U-1 | Phone-only frontline user. Never opened on a real phone. 17 to 19 px sideways scroll at 360 px. | Medium | not checked on a phone | one human phone pass before switch-on |
| U-2 | Manager with 40 reports who leaves readings pending for weeks: the list shows them to HR, but nothing nudges him. Maths unchanged. | Large at switch-on | inferred | covered by the ready list; watch the "waiting 2 weeks before close" measure |
| U-3 | HR works in bulk: 363-person generate untimed. | Medium | not checked | time on a copy |
| U-4 | Employee cleans up her own goals during goal setting and now hits a refusal once an approved reading exists. | Small | proven (lock) | the refusal text names who to ask: good |
| U-5 | HR in a multi-company tenant opens Desk goals and sees fewer rows (D-2). | Medium | inferred | see D-2 |
| U-6 | Hindi-first user: all 585 users are `en`; nothing in this slice. | Small today | known | out |

### Persona psychology

| # | Scenario | Effect | Label | Call |
|---|---|---|---|---|
| P-1 | Asha cancels a low objective and her score jumps (R5-2). A fair-minded manager sees a gamed score; Asha sees an unfair rule if refused later. | Large at switch-on | proven by reviewer | fix before switch-on (her rule) |
| P-2 | A manager sees the lock refuse the employee but the manager may still cancel with no reason asked on goals: he can nudge a score. | Medium | inferred; the history line exists | accept as in my brief P-7 |
| P-3 | "Sales (40%)" reads as a quota. Wording says "counts for" and "a guide, not a target". Not tested with five people. | Medium | not checked | five-person read at switch-on |
| P-4 | An HR user finds fewer goals on Desk after release with no message and feels blamed or locked out (D-2). | Medium | inferred | one line in the release note |
| P-5 | The manager who loses his typed KPI rating may feel undermined. One line explains. | Small | built | accept |
| P-6 | A cancelled goal at 100% staying Cancelled (D-3) may look like a bug to the person who finished it. | Small | inferred | release note |

## 4. What must be true before switch-on (all in ALV-719; no By KRA switch-on before it closes)

1. **R5-2** fixed with her rule (once her By KRA review exists, she cannot cancel, restore, delete, retype or move her own objectives or measures; manager and HR can), with a test watched failing.
2. **R5-1** fixed or accepted in writing.
3. **Access-loss count** of HR and System Manager logins that lose Desk goal reads, on DTC, aahr and Grace, with her yes per site.
4. **Tenant reads** (enabled Server Scripts on the goal and appraisal doctypes; custom permission rows on Individual Goal and KPI), per tenant.
5. **One fresh independent security review.**
6. My additions: AC-14 snapshot and the 363-person time on a copy; a real phone pass; the answer to "where does the goal score go after the review" (X-1) and the pay-link counsel question (X-2).

## 5. Before pushing to dev (switch off)

- Run AC-14 (old cycles unchanged, snapshot before and after migrate) on a copy, or accept that only unit tests prove "exactly as today".
- Decide D-5 and D-6: gate the two bits of new wording on the switch, or accept and put them in the release note. I recommend gating D-6 (HR ready-list line) and shipping D-5.
- Release note names D-1 (HR status scope), D-2 (Desk reads), D-3, D-4.
- Confirm the checkout is current (`git rev-list --left-right --count dev...origin/dev`); I could not.

## Thriving-workplace lens

Engagement: a person can see how a score was made. Collaboration: the manager sees what his approval changes. Inclusiveness: no weight box, phone-first, but never checked on a phone and no Hindi. Transparency: the sum is visible only to the person and the line; no leader page shows it.

## Subtract pass

Removed: a persona row for dotted-line feedback (F2 is pre-existing, not 178's); a list of every prototype difference already closed in 03. Nothing else.

## Open questions

| Question | Owner | Blocks |
|---|---|---|
| Gate D-5 and D-6 wording on the switch? | Surbhi | Dev push (small) |
| Run AC-14 on a copy first? | Surbhi | Dev push (my recommendation: yes) |
| Pay or promotion link; where the goal score travels | Surbhi, counsel, BA | Switch-on |
| Per-site yes for the access-loss count | Surbhi | Switch-on |

## Assumptions

- `[ASSUMPTION]` The reviewers' reported runs are true; I re-ran nothing.
- `[ASSUMPTION]` The "Your own estimate" label and AC-65 second line are gated by cycle type; I did not check.
- `[ASSUMPTION]` Single-company tenants are unaffected by D-1 and D-2.

## Kill criteria

Stop and rethink if: AC-14 shows any old cycle, appraisal or copy changed; the access-loss count shows a CXO or HR lead losing reads they need; no tenant will run a By KRA cycle within two quarters (the demand evidence is still only her own question).
