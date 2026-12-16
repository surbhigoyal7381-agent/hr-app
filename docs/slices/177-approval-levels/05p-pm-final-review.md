---
slice: 177-approval-levels
artifact: 05p-pm-final-review
author: hrms-product-manager
date: 2026-12-15
status: final review, for the founder's go-ahead
---

# 177 Approval levels: PM final review

**Verdict: ready with listed gaps.** Ready for her go-ahead to push to **dev**. **Not** ready for main, and **not** ready for a DTC switch-on (reasons in section 4). I recommend; she decides.

**Bad news first (bold, as asked):**

1. **One need is NOT MET: measuring the held-pay delay.** She accepted slower month-end pay on held days "and measure it" (brief gate, answer 5). AC-91 asks for two documented counts (requests waiting past the wait, and HR decisions with no manager step). The test report marks it a gap, and I found no such query in `attendance_levels.py` (grep for `monitor`, `OPS-22`, `AC-91`: no hits). DevOps §5 offers hand counts instead. Without them she cannot tell, a week after switch-on, whether pay is being held longer.
2. **One need is only PARTLY met: the "Cleared by" line on the monthly notice (OQ-11).** It is built, but it cannot print today. The notice skips any request the employee raised themselves (`register_notice.py:248`, read). A manager can only clear a request the employee raised. So the two never meet. She was told this on 14 Dec (spec §0 item 5, OQ-11). I repeat it so nobody expects to see the line on a notice at DTC.
3. **Nothing was walked in a real browser.** The 360 px phone, the 44 px buttons, the Hindi wrap and the printed A4 were not looked at (test report H1 to H6 "Not run"). The manager on a store phone is the person this slice leans on most.

**What I read:** worktree `/Users/mac/hr-app/.claude/worktrees/177-approval-levels`, branch `slice/177-approval-levels`, HEAD `222a1260a` as named in the request (I had no shell, so I did not run `git`). I read the brief, spec (sections 0, 6, 9, 10, 19), implementation notes with both fix rounds, test report, architect review with the round 1 re-review, security review with its re-verification, and DevOps §5. I read code in `attendance_levels.py`, `register_notice.py` and `portal.js`. I ran no test. Test results below are the test engineer's and the reviewers', not mine.

## 1. Persona needs

| Persona | Need promised | Status | Evidence |
|---|---|---|---|
| **Employee** | The pill names the step: "With your manager, then HR", then "With HR" with the manager's date | **Met** (DOM and Python tests; not seen in a browser) | spec 6.5; V Words, D pill; AC-22 static check; test report H1 not run |
| Employee | Decline shows the reason and a **Raise again** button | **Met** for ordinary requests. **Partly** for a typed-time punch fix, where the old "Add missing time" button stands in | AC-26, `test_ac75_*`; implementation notes known gaps |
| Employee | No manager set: "goes straight to HR", said on the form and the pill | **Met** | AC-24, 25, 54; T and V |
| Employee | Reason is private: colleagues and other managers cannot read it | **Met** | F3 fix, `test_f3_*`; security re-verification PRIV-2 "Met". REST read of the verifier field is the older R3 (listed, not resolved) |
| **Manager** (Employee role, `reports_to`) | **Clear for HR** with day, ask, reason and proof on the row; Decline with a required reason | **Met** | AC-30 to 43; D manager rows; H x7 over real HTTP |
| Manager | Sees what is asked, and can vouch | **Partly met.** No "Now: punches" on the row (prototype difference, awaiting her). On a held day the manager does not see the one scan that exists | implementation notes known gaps |
| Manager | **Store manager on a 360 px phone**: words fit, buttons easy, proof opened on the phone | **Partly met.** Words and layout follow the design in DOM tests. Not seen on a phone. With proof the manager does three taps per row (View, Mark verified, Clear) | AC-28, AC-87 "not measured"; H6 "Not run" |
| Manager | Empty page says why it is empty (AC-32) | **Met now.** The test report called it NOT MET; both sentences are now in `portal.js:8592-8593` and in `hi.csv`, with DOM checks at `portal_levels_177_test.js:256,261` (read) | grep today |
| Manager | Not judged on delay: no per-manager counts or lists | **Met** | AC-81 (V HR groups keys are `count` and `rows` only) |
| **HR Manager** | Queue shows only cleared, manager-raised, no-manager and past-wait rows; badge equals list | **Met** | AC-46, V HR queue; cost flat at 5 and 60 people |
| HR Manager | One trail line per row; read-only "Declined by manager" for 14 days; "With managers" collapsed | **Met** | AC-47 to 49; D read-only group |
| HR Manager | Checks proof too (the manager's check does not stand in) | **Met** for the portal and Desk. **Partly** for bulk `approve_verified` (no test) | AC-62, 63 |
| **HR in a one-HR tenant such as DTC** | A person who is both manager and the only HR can clear, and then decide, with the record saying so | **Partly met.** The code is there (`attendance_levels.py:651`, the amber line; `:613`, the record sentence). The test report says the "no other HR person" and "other company" exceptions are **not tested** (AC-61 partial). This is the DTC case | test report, AC-61 and SEC-6 |
| HR Manager | Cannot be bypassed by Desk or a Shift Supervisor; Desk submit by HR is recorded "Skipped" | **Met** | B-1 fix, `test_b1_*`; AC-56, 58, 59 (REST `frappe.client.submit` and Data Import not run) |
| HR Manager | Sets the rule and the wait on one card | **Met** for a company-wide HR Manager. A store's HR Manager as the caller is not tested | AC-4, SEC-10 partial; D settings card |
| **CXO** | Audit answer: "who cleared it, who decided, under what rule", on the record | **Met** (data only, as the brief agreed). Built from stored fields, so a later `reports_to` change does not rewrite history | AC-66 to 69, V Record x5 |
| CXO | Sees the manager's clear on the monthly notice | **Partly met.** See bad news item 2 | `register_notice.py:248` |
| All | Measure held-pay delay and queue effect | **Not met** | bad news item 1 |

## 2. Spec and decisions followed

**Her recorded decisions, checked one by one**

| Decision | Followed? | Evidence |
|---|---|---|
| One setting, four values, default unchanged | **Yes** | AC-1, 2; Version row per change |
| Manager is `reports_to`; `leave_approver` never read | **Yes** | grep of `attendance_levels.py` for `leave_approver`: 0 hits (mine); `test_ac89_ac92`, break-tested |
| No manager: straight to HR | **Yes** | AC-54, `live_manager` also treats a Left or login-less manager as none |
| Manager decline final; employee reads reason; HR read-only | **Yes, after a fix.** The architect found HR could overrule it from Desk (B-1). `before_submit` now refuses it on every door | `test_b1_*`; re-review "no new blocker" |
| Manager-raised and HR-raised skip the manager; one person cannot do both; rule stamped at raise; both check proof | **Yes** | AC-14, 17, 61; Q Doors; break test "stamp ignores who raised it". Both-check-proof partly (bulk) |
| Wait 1-10, default 2, capped by window; window below wait refused; window 0 refused in a manager mode | **Yes** | `check_settings` (`:458-483`, read); AC-5 to 8 covered |
| OQ-1: employee punch fixes go to the manager first; Manager only follows Manager then HR for them | **Yes** | AC-15, 100, 101; Q `test_ac100` |
| OQ-2: raise again after manager decline or withdrawal; HR decline still blocks | **Yes** | AC-75; two break tests |
| OQ-11: notice "Cleared by" line | **Built, cannot print** | see bad news item 2 |
| Manager only built, held off | **Built. Held off by decision, not by code.** The fourth radio is visible to any HR Manager who opens the card. Nothing stops a tenant choosing it | AC-9, D radio order |

**Differences between spec and build**

| Difference | Approved? |
|---|---|
| Six prototype differences (no "Now: punches"; settings hint; Manager only record words; "Withdraw" vs "Take it back"; "Add missing time" vs "Raise again"; neutral pronoun) | **Awaiting her** (neutral pronoun was approved in the spec as OQ-3; the others are open) |
| AC-47 line "Punch fix. No manager step." was **not built**. A punch fix HR raised now shows no trail line (`trail` returns nothing for an "HR only" row that the manager did not raise, `attendance_levels.py:640-644`). The implementation notes say the old line is false after OQ-1 | **Not recorded as approved.** Small; HR loses one sentence of explanation |
| A withdrawn draft no longer blocks a new request for the day on **every** tenant, even with the rule off (Q-H) | Known in the spec and DevOps. Not recorded as her yes. Low size |
| AC-91, AC-45, AC-77 have no test; AC-28, 84, 87 were not run | Listed in the test report; not approved |
| The HR-User refusal leaves no security-log line (R1); employees can read the proof-verifier field by REST (R3) | Listed by you as not to be resolved |

## 3. Scenarios no test, spec line or review covers

Labels: **proven** = I read it in code or a test report. **inferred** = follows from what I read; not run.

### Cross-functional impact

| # | Scenario | Likely effect and size | Label | Recommend |
|---|---|---|---|---|
| C1 | **Held days and pay.** DTC held days were 272 days for 154 people in December (memory, 12 Dec; not re-checked). Each now waits for a manager, then up to 2 working days, then HR | Pay is held longer. She accepted it. Medium. No count to watch it (bad news item 1) | proven (AC-91 gap) | **Fix now:** write the two counts as documented queries |
| C2 | **Declined held day, nobody tells the employee.** No bell and no email on a decline (OQ-7, decided). Email is muted on DTC logins | A person who never opens the app learns of a decline at month end, with the day unpaid | inferred | Log a ticket. Her decision stands; revisit if the first fortnight shows it |
| C3 | **Slice 176 check-ins.** Both slices edit `portal.js`, `inbox_api.py` and the bell. The bell and page budgets have **no spare** (62, 62, 27; `get_nav_counts` 24 of 25: re-review, printed under the reviewer) | A new bell part in 176 breaks 099's budget tests, or squeezes the page | proven (budgets); inferred (176 unpushed work not read) | Do not push 176 and 177 in the same hour (DevOps C3). Rebase and re-run 099 after the second lands |
| C4 | **Rollback with stamped drafts.** Old code does not know the stamp. HR could approve a draft still with the manager | Only if the rule was switched on first. Zero at release | inferred (DevOps §5) | Accept. Follow OPS-35 |
| C5 | **`reports_to` against `leave_approver` at DTC.** Not counted | A wrong or empty `reports_to` sends requests to HR at once, or to the wrong clearer | not checked | Count on a DTC copy before switch-on (OPS-38) |
| C6 | **Org change mid-flow.** Manager moves, leaves, or the employee changes manager | Handled live: the new manager clears, the old is refused, no manager goes to HR | proven (AC-34, H tests) | Accept |
| C7 | **Leave, payroll slip, appraisals** | Level 1 never writes attendance, so no change until HR approves | proven (AC-33) | Accept |
| C8 | **Notice and Forms C/D.** An employee-raised change cleared by a manager and approved by HR is not on the notice | Counsel's 27 Nov line, which she kept. Whether that is lawful for pay changes the manager only vouched for is hers and counsel's | proven (`:248`) | ⚠ COMPLIANCE: founder with counsel. I am not a lawyer. Blocks nothing in this push |

### Persona usage bias

| # | Scenario | Likely effect and size | Label | Recommend |
|---|---|---|---|---|
| U1 | **Store manager with 40 near-identical held days** (DTC housekeeping and security, one evening scan). Per row: tap View, Mark verified, Clear | Click fatigue, rubber-stamping, or a manager who gives up. High at DTC. The brief left bulk clear out on purpose | inferred | Accept for dev. Watch the clear rate in week one. Bulk clear is the likely next ask |
| U2 | **Manager never opens the portal** | HR steps in after 2 working days. Safe. Pay still waits 2 working days | proven (AC-54) | Accept |
| U3 | **A manager cannot see the day's punches** (no "Now: punches") | On a held day the manager vouches without seeing the single scan | proven (notes) | Her call (already open). I lean to showing it if it costs no extra read per row |
| U4 | **HR in bulk re-opens every proof the manager already opened** (HR check is separate, OQ-3) | Extra work for HR; bulk path untested | proven (AC-63 partial) | Add the bulk test before main |
| U5 | **Single-HR tenant, HR person raises their own request** | If their manager is empty, HR decides at once, but one cannot decide one's own request. It may stick | inferred | Ask a test on a one-HR fixture before DTC switch-on |
| U6 | **Employee raises again and again after declines** | Declines do not count against the monthly limit (AC-77, no test). A loop wastes the manager's time | inferred | Log a ticket if seen |
| U7 | **Hindi-first user** | Strings are machine-drafted; nobody has Hindi set today | proven (74 rows) | Native reader before a Hindi release, as she decided |
| U8 | **Employee who is both a manager and HR** sees two "Attendance fixes" headings | Confusing, small | proven (notes) | Accept |

### Persona psychology

| # | Scenario | Likely effect and size | Label | Recommend |
|---|---|---|---|---|
| P1 | **"Final" is not quite final.** After a manager decline the employee can raise again, but the same manager decides again. HR cannot overrule. The one way round is for HR to raise the request itself, which skips the manager. Neither the HR strip nor the employee screen says so | An employee who fears a retaliatory decline has no visible way out. A sceptical HR person may not know they can | inferred (HR-raised skip proven; that HR may raise after a manager decline not run) | Decide: one sentence on the HR strip, or leave it quiet on purpose. Her call |
| P2 | **Employee feels doubted by two checks** | Words are neutral and name the step. Reason is shown | proven (spec 6.5) | Accept; hear it in dev |
| P3 | **"Cleared for HR" read as "done"** | Employee asks HR why the day is still held. The button and pill say HR decides next | proven | Watch "where is my request" calls (brief measure) |
| P4 | **Manager clears everything to be liked; two people clear each other's** | Level 1 becomes a rubber stamp. HR still reads each | inferred | Accept |
| P5 | **HR feels overruled by a manager's decline** | Said openly in the strip note | proven (AC-49 text) | Accept |
| P6 | **Manager feels watched on delay** | No counts per manager, no ranking; the amber line is per request | proven (AC-81) | Accept |

## 4. Verdict and recommendation

**Ready with listed gaps.** The build matches her decisions. The one blocker the architect found (HR overruling a decline from Desk) is fixed. Security finds no blocker (SEC 12 met, 1 partial; PRIV 5 met, 1 partial).

**My recommendation, in order:**

1. **Push to dev on her word.** Do not push 176 in the same hour. Re-fetch first.
2. **Before she tests on dev:** have the engineer write the two AC-91 queries (an hour of work, no new code path), and one test for the one-HR tenant (AC-61 exceptions). Both are cheap and sit squarely on the DTC case.
3. **On dev, she or a named person walks H1 to H6 on a 360 px phone.** This is the only way to learn whether the manager's page works for a store manager.
4. **Before main:** the DTC-copy rehearsal (AC-84), the 3G timing (AC-87), the bulk proof test (AC-63), and her answers on the six open prototype items.
5. **Before the DTC switch-on:** the `reports_to` count, a native Hindi read, and a quiet day (not payroll week). Choose Manager then HR with the wait at 2. Not Manager only.
6. **Tickets, not blocks:** R1 (security-log line for a refused HR User), R3 (REST read of the verifier field), the 176 bell budget, the decline-with-no-notification question (C2), bulk clear (U1).

**Subtract pass:** I cut a list of every AC test status (the test report has it) and a repeat of the reviewers' findings. I removed no finding of my own.

## Open questions

| Question | Owner | Blocks |
|---|---|---|
| Write the AC-91 counts now, or accept hand counts? | Founder | Her "measure it" promise |
| Say on the HR strip that HR may raise the day itself after a decline (P1)? | Founder | Wording only |
| Show "Now: punches" on the manager row? (open item 1) | Founder | Quality of the manager's vouch at DTC |
| Does counsel accept that a manager-cleared change is not on the notice (C8)? | Founder with counsel | The DTC switch-on, not dev |
| The five other open prototype items | Founder | Main |

## Assumptions

- `[ASSUMPTION]` HEAD is `222a1260a` and the docs I read match it (I could not run `git`).
- `[ASSUMPTION]` The test engineer's and reviewers' run results are accurate; I ran no test.
- `[ASSUMPTION]` DTC has few HR people, as the request says; I did not read DTC's data.
- `[ASSUMPTION]` HR may raise a request for an employee after a manager decline (P1). Not run.

## Kill criteria (carried from the brief)

Stop the switch-on if, in the first fortnight, a large share of DTC managers never clear in time, or held days wait longer with no sign of fewer HR requests. Do not wait for a survey: the two counts in C1 are the signal.
