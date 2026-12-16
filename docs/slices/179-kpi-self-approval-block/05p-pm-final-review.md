# 179 KPI self-approval block (ALV-692): PM final review (step 5c)

Written 15 Dec 2026 by the product manager agent. Risk tier 1. I recommend; Surbhi decides. Nothing pushed or deployed.

**What I read:** `00-STATUS.md`, `00-impact-analysis.md`, `07-devops-inputs.md` §5 (from the main checkout); `03-implementation-notes.md` (rounds 1 and 2), `04-test-report.md`, the top sections of `05-review.md` (SHIP) and `06-security-review.md` (ship-with-fixes, round 2 fixed N1, N2, P4-a), and `goals_api.py` lines for the "awaiting manager approval" message and `get_pending_approvals`. **I did not re-run any test and did not open a live screen.** Test counts below are the engineers' and reviewers' own. The code reviewer said it could not confirm its own run because another session shared the stack.

## Verdict: READY WITH CONDITIONS

The self-approval hole is closed on REST, Desk, Data Import and the portal, and two reviewers proved it by running probes. The conditions are all about people, not code: tell tenant HR first, give HR a way to correct a wrong approved reading, and open tickets for ALV-695 and ALV-696.

## 1. Persona needs

| Persona | Need | Status | Evidence |
|---|---|---|---|
| Employee | Cannot approve own reading or set own score | **Met** | Security probes P1-P15, all 403 (`06`); tests R1-R3 |
| Employee | Logs a reading and sees it is waiting | **Met** | Message "Progress logged / Progress update submitted — awaiting manager approval" (`performance_api.py:535`, `goals_api.py:1204`) |
| Employee | Own goal number still makes sense while waiting (Q1) | **Partly met** | The number now stays put until approval (Q1, proven). The waiting message shows only at the moment of submit. I did not find a "your 60% is waiting" line on the goal itself. See S-U1 |
| Employee | No dead button on own goal | **Met** | `can_set_progress` hides "Save progress" for the person's own goal (`goals_api.py:890`) |
| Manager | Approves reports' readings; sees who can act | **Met** | R5, `the_screen_flag_matches_the_server_rule`; N1 fixed in round 2 (manager can set progress on a goal the employee created, owner refused with words) |
| Manager | A suspended manager or a former manager cannot approve | **Met** | R7, proven by break test (6 of 16 and 4 of 26 fail with the old rule) |
| Manager | Pending list matches what they can act on | **Not met** | D1: the list can show items the approve call then refuses. Known, left alone by agreement, **no ticket opened yet** (ALV-695 is the id you gave me; I did not read it) |
| HR Manager | Approves for own company and branch | **Met** | R7: in-scope HR approves, other-company HR refused, branch-limited HR respected |
| HR Manager | Corrects a wrong approved reading | **Not met** | Approved rows are frozen with no exemption, and there is no Reject on an approved row. The refusal text says "tell HR so they can have it corrected", but **nothing HR can do in a screen corrects it**. See S-H1 |
| HR Manager | Told before the behaviour changes | **Not met (process, not code)** | Test report H1 says "tell HR first". No message is drafted |
| CXO / System Manager | No approval by role alone; held to Company permission | **Met, by design** | Impact analysis §6.2; R7 System Manager alone refused, with HR role and no Company permission refused |
| CXO / System Manager | Can still do their job | **Partly met** | A System Manager with HR role but **no Company permission** can no longer approve anywhere (rule copied from 176). Matches the decision; I flag it as a surprise, see S-C1 |

## 2. Spec and decisions followed

| Decision | Followed? | Evidence |
|---|---|---|
| 14 Dec: hook guard plus server flag, no permlevel | **Yes** | `approval_lock.py`, `hooks.py`; no JSON or patch in either diff (`07` §5) |
| Q1 goal number moves only on approval | **Yes** | `q1_a_pending_goal_update_does_not_move_the_goal_and_approval_does` |
| Q2 subject refused on `set_goal_progress` | **Yes** | `q2_...`; round 1 F3 widened it to the full approver rule |
| Q3 copy the 176 approver rule | **Yes** | Copy in `approval_lock.py`; temporary debt noted |
| Q4 Goal Evidence fields included | **Yes** | R3, evidence tests |
| Q5 both KPI number and reading value frozen | **Yes** | R2, R4. Round 1 went **further**: a Pending reading's value and date are frozen too (F2). That reverses the plan's "Pending can still be edited". Reviewers asked for it; **Surbhi has not said yes to this one in the files I read** |
| Q6 item 0.4 not in this slice | **Yes** | Not touched. Still open: HR of one company can read other companies' goals in Desk |
| Q7 forged-rows check on aahr, teemac, tft, demo | **Not done** | Orchestrator's task, not run (`03`, `06` OPS-5). F4: a forged row naming the manager cannot be told apart anyway |
| 15 Dec 1: main keeps the check-in change | **Yes** | `fa2c6f759`, `fa6139a65`; break test shows main would refuse every check-in without it. Release A step (take dev's `goals_api.py`, delete the main-only test) is in `07` OPS-13 |
| 15 Dec 2: DPA line 658 unchanged until 178's target lock is live | **Yes** | Not edited. Narrower sentence recorded as an option |
| 15 Dec 3: relabel "% Complete" on main only | **Yes** | Now "My estimate, % done (optional, does not change the goal)", error text matches; test break-tested. Dev has no such input (176 replaced it) |

Built but not specced: the row hooks (round 1 F1), the Pending-value freeze, and `can_set_progress` on the goal screen. All came from review findings and use the approved mechanism. **One thing you may not have noticed:** the `goals_api.py` `ignore_permissions` ceiling was raised 11 to 12 (dev) and 13 to 14 (main) on purpose; its own comment says "never raised".

## 3. Scenarios nothing covers

Labels: **proven** = I saw it in code or a report; **inferred** = reasoned.

### Cross-functional impact

| # | Scenario | Effect and size | Label | Recommend |
|---|---|---|---|---|
| S-X1 | **ALV-695:** pending list shows items the approve call refuses (System Manager without HR role, suspended manager) | A manager clicks, gets a refusal. Small, annoying, repeated. Also the count badge is wrong | proven (`04` D1) | Log ticket, fix next slice |
| S-X2 | **ALV-696:** goal detail panel raises AttributeError (`extracted_amount`) for any goal with an evidence row | The goal screen breaks for exactly the people who use evidence. Older than 179, but 179 sends people to look at goals more | proven (`03` round 1 and 2) | Log ticket; fix before the dev checks if the testers use evidence goals |
| S-X3 | Org change mid-flow: manager changes or leaves while a reading waits | The new manager can approve; the old one cannot (tested). If the manager role is empty, the reading waits for HR. HR has no way to reassign | proven for the rules, inferred for the wait | Accept; HR can approve |
| S-X4 | Appraisals: old-model scores read the goal number. With Q1 the number lags until approval | Review scores can be lower than before for a team whose manager is slow. No code risk, but a visible shift at cycle time | inferred | Tell HR; ask managers to clear the list before a cycle closes |
| S-X5 | Data Import of scored KPIs is now refused | HR cannot bulk-load KPIs with an actual value (security P14 proves it refuses). A tenant onboarding with history is blocked | proven | Log ticket; say so in the HR note |
| S-X6 | Release A: main-only test and `goals_api.py` conflict | If someone forgets to delete `test_self_approval_block_179_main.py`, Release A CI fails | proven (`07` OPS-13) | Put in the Release A plan; already there |
| S-X7 | 178 must keep the flag and row hooks when it rebases | If 178 adds a new writer without the flag, approvals or recalculation get refused loudly | proven (OPS-7) | Add to 178's brief |

### Persona usage bias

| # | Scenario | Effect | Label | Recommend |
|---|---|---|---|---|
| S-U1 | **Q1: the employee's goal number lags until approval** | Employee logs 60%, sees 0% on the goal, and thinks the save failed. Manager with 40 reports approves once a week, so the lag is days. Likely to cause "my progress did not save" tickets | inferred (message shows only at submit) | **Fix before dev checks if cheap:** show "60% waiting for your manager" next to the old number. Otherwise log a ticket and tell HR |
| S-U2 | Phone-only frontline employee never opens the goal after submit | Never sees the waiting state; may log again, adding duplicate Pending readings | inferred | Accept; manager can reject duplicates |
| S-U3 | Manager with 40 reports sees the pending list (with S-X1 noise) | May stop clearing it; the lag in S-U1 grows | inferred | Fix ALV-695 soon |
| S-U4 | HR person works in bulk from Desk | Cannot edit `actual_value` or `progress_pct` any more; used to be a quick typo fix | proven (impact §11.3) | Needs S-H1 |
| S-U5 | Hindi-first user | Refusal and waiting messages are English. 179 added `_()` to new text only; nobody has set Hindi on any user anyway (memory ALV-462) | proven | Accept |

### Persona psychology

| # | Scenario | Effect | Label | Recommend |
|---|---|---|---|---|
| S-H1 | **A wrong approved reading has no correction screen** | The refusal tells the employee "tell HR", but HR cannot fix it in Desk or the portal either (no exemption, no Reject on an approved row). Only a developer script with the flag, or deleting the whole KPI (which also deletes the other approved readings). HR feels blamed, the employee feels stuck with a wrong number that may feed a review | proven (`approval_lock.py` rules; security N-notes; impact §3) | **Condition:** before main, either name who does the repair and how (a runbook), or open a ticket for a small "HR reopens an approved reading" action. Not both silently left |
| S-P1 | Tone of the refusal: "nobody can approve or score their own" | An employee who only mistyped may read this as an accusation. The words are long and mention approving and scoring | proven (text in test report H4) | Accept; consider a softer first line |
| S-P2 | Employees may feel the new waiting state is distrust ("my number is not believed until my boss signs") | Real, since before 179 the number moved at once | inferred | The HR note should say why: so a score is never self-set |
| S-P3 | A manager who dislikes the person can hold approval | Lag becomes a power. Was always true for KPIs; now true for goals too | inferred | Accept; HR visibility of old waiting items would help (later) |
| S-C1 | **System Manager and HR users with no Company permission lose approval** | A CXO or an IT admin who used to approve everything finds the Approve button gone, and may blame the release | proven by design (R7) | **Condition:** list such users per tenant before main (a read-only query), and tell them |
| S-T1 | **Tenant HR is not told before main** | The goal number lags, the % Complete label changes on check-in, Import is refused. DTC and Grace have 0 KPIs and 0 goals (read 14 Dec), so the surprise is small there; **aahr, teemac and tft were not checked** | proven for the change, not checked for tenants | **Condition:** send a short note to tenant HR before main. The change is visible |

## 4. Feature videos

**My recommendation: no video for this slice. Your rule says every feature delivery needs both, so this is your call.** Reasons: nothing new to click. One label changes (main only), one button is hidden, and the rest is refusals nobody should try on purpose. A video would show an employee failing to approve themselves, which teaches nothing. The one thing worth showing is the waiting state (S-U1). That is better done as a 3-line note to HR, or folded into the next goals video. If you want one: a 60-second pair (Hinglish and English) on "log a goal update, see it waiting, manager approves", employee and manager in one video.

## 5. Conditions before main (all mine; you decide)

1. **Tell tenant HR first** (S-T1, S-X4, S-X5): the goal number moves on approval, the check-in label changes, Import of scored KPIs is refused.
2. **Say who repairs a wrong approved reading, and how** (S-H1), or open the small action ticket.
3. **List users with System Manager and no HR role or Company permission** per tenant (S-C1), then tell them.
4. **Open tickets for ALV-695 and ALV-696.** Both are real; neither is 179's fault.
5. **Decide on the Pending-value freeze** (F2) in writing. It is a reversal of the plan.
6. **Process items already in `07`:** CI by hand green on the exact hotfix SHA; dev checks H1-H5 first; night window; previous prod tag confirmed; and a clean run of the 179 files on a stack nobody else is using, because the code reviewer could not confirm its own.

## Subtract pass

I deleted: a persona table row for Hindi-first beyond one line; a video plan beyond one sentence; any restating of the technical findings. I removed no condition: each maps to a real person who would otherwise be surprised.

## Open questions

- **Surbhi:** keep the F2 Pending-value freeze? Blocks: closing the decision record.
- **Surbhi:** who repairs a wrong approved reading, and does a small HR action get built? Blocks: condition 2.
- **Surbhi:** videos, yes or no? Blocks: step 5b.
- **Evidence required:** tenant counts of KPIs and goals on aahr, teemac, tft, and of System Manager users with no HR role.

## Assumptions

- [ASSUMPTION] The employee goal screen has no "waiting" line on the number itself. I read only the submit message, not the screen.
- [ASSUMPTION] ALV-695 is the pending-list ticket and ALV-696 the goal panel crash, as you wrote them. I did not read either ticket.
- [ASSUMPTION] Test counts in `03` and `04` are accurate; I did not re-run.
