---
slice: 177-approval-levels
artifact: 01-product-brief
author: hrms-product-manager
date: 2026-12-14
status: draft
inputs: [00-assessment.md, 01a-ux-opportunities.md, 07-devops-inputs.md]
---

# 177 - Approval levels for attendance regularization

**Risk tier: 1.** It decides who may change attendance, and attendance drives pay.
**What I read:** worktree `177-approval-levels`, branch at `bcc069d56` (said to be origin/dev). **I had no git command in this run, so I did not confirm how far the checkout is from `origin/dev`. Not checked.** I read `attendance_correction.py` in the worktree. Line numbers below are from that file.

## 1. Job to be done

In the founder's words: a tenant should be able to choose how an attendance request is approved. The choices are "unchanged" (today), "HR only", "manager then HR", and "manager only". DTC will get "manager then HR".

As the person who owns attendance for a branch, **when an employee asks to correct a day, I want the employee's own manager to vouch for it first and HR to make the final call, so that HR sees fewer, better requests and a manager's word counts.** Persona: **HR Manager** (and the **line manager**, who gets a real job). The **Employee** gets a clearer status. The **CXO** gets an audit answer ("who cleared it, who decided"). Nobody is made worse off in the default mode, because the default changes nothing.

## 2. Current pain (code, proven)

- One level only. A manager's approval submits the request and writes the attendance row. HR is never asked afterwards.
- Most managers hold only the Employee role and cannot submit. For them HR is the only decider. HR waits two working days only when the manager *can* submit (`not_yours_yet`, line 2003).
- No setting exists. Nobody can switch between behaviours, and no mode makes HR come *after* the manager.
- The employee sees one fixed sentence, "Waiting for HR" (`SAY["waiting"]`, mirrored in `portal.js`). It never says who or since when.
- Frappe's own Workflow could model two levels, but our portal refuses any tenant Workflow on Attendance Request (`_refuse_if_workflow_governs`, line 2174; it broke Grace for five weeks, ALV-434). So Workflow is not the route.

## 3. Cost ladder

Already there: no. Configuration (Frappe Workflow): rejected, the portal blocks it. **Rung: customisation.** One tenant setting, a few fields on Attendance Request, one new endpoint. No new DocType, no new app, no new page. `[inferred]` from reading the module.

## 4. Competition (all `[recall - verify]`; no trial accounts, nothing seen live)

| Product | Whole-area view (recall) |
|---|---|
| Frappe HR standard | Attendance Request has no approver and no levels. A Workflow is the only way. |
| Zoho People | Multi-level chain per form; status names the pending approver. |
| Keka | Manager and HR chains set per policy; request shows approver and a small step list. |
| Darwinbox | Approver timeline with a status per step. |
| greytHR | "Pending" with the approver named; chain set by admin. |
| CatalystOne | Not known to me. Not checked. |

**What we will not copy:** a drawn stepper or timeline on every request (two steps do not need it, and it costs space on a 360 px phone); escalation to the manager's manager; auto-approve after N days (it turns a missing manager into a silent approval of pay); a greyed-out Approve button for HR (we hide it and show words instead). Our edge: the employee sees the step in plain words, and the manager's button says what it really does.

## 5. Three ways, and the smaller move

- **Conventional:** a Frappe Workflow with two states. Rejected, portal refuses it.
- **Better:** a tenant setting plus a "manager cleared" mark. HR's existing Approve does the final submit. **This is what I propose.**
- **Reimagined:** auto-clear by the manager's past behaviour or AI. Refused. No AI is proposed, and no rule that infers anything about a person.
- **Could we not build it?** A manager notification alone, with HR still sole decider, does not give the manager's word any weight. DTC asked for levels. A notice-only version is the cheaper fallback if DTC accepts it (see kill criteria).

## 6. Decided by the founder (14 Dec 2026). Not re-opened here.

1. The setting applies **only when the employee raises the request.** If a manager raises it for the employee (including bulk and held-day sends, slices 086/096), HR approves, as today.
2. **Punch fixes and HR-raised fixes stay HR only in every mode.**
3. **Manager means `reports_to`.**
4. **No manager recorded: straight to HR, and the screen says so.**
5. **A manager's decline is final.** The employee sees the reason. HR sees it read-only.
6. **Held days are not exempt** from level 1.
7. **The same person cannot do both levels.**
8. **The mode is stored on each request when it is raised.** Requests already waiting keep today's rule.

**Risk I record on decision 3 (proven + not checked):** `attendance_correction.py` has **zero** mentions of `leave_approver` (grep, this worktree). The field is read in 22 other portal files, mostly tests and the leave and inbox code (`leave_rules.py`, `inbox_api.py`, `hr_api.py`, `own_record_permission.py`, `employee_field_rights.py`). So the founder's phrase "leave approver" and this module's "manager" are different fields. **How many DTC employees have the two different: not checked, production not reachable.** Memory of 13 Dec says both were changed together for six people. If they differ for many, the person who clears a request may not be the person DTC means. Cheap check before switch-on: one count of `reports_to != leave_approver` on a DTC copy.

## 7. Thin slice

**Needed to validate now / needed to ship:**
1. One tenant setting with four values, default **"unchanged"**, same pattern as `alvoraa_manager_on_behalf_enabled` (line 1611). No new settings page.
2. Mode "manager then HR" end to end for the employee-raised request: a "manager cleared" mark (who, when, mode), one manager endpoint that checks the server-side scope, the HR queue showing only cleared requests plus manager-raised ones, one plain status line for the employee.
3. "HR only" and "manager only" as two more values of the same rules (small, same function).
4. Manager decline with a required reason; the employee sees it with a "Raise again" button.
5. The audit record: who cleared, who decided, when, and the mode in force.

**Worth doing later:** per-company setting (held-day switch is per company, so ask), reminder to a slow manager, "needs you" count.
**Not doing:** more than two levels, escalation, auto-approve, Frappe Workflow, new dashboard, stepper graphic, leave and expense approvals (attendance only), any AI.
**Subtract pass:** I removed the stepper, the HR bulk-clear screen, escalation and an SLA reminder. I kept the "unchanged" default; without it release silently changes DTC's live behaviour.

## 8. Kano and demand

- **Performance (O), proxy.** Two-step approval is common in HR tools `[recall - verify]`. No survey.
- **Demand evidence:** one tenant (DTC), by the founder's request, 14 Dec 2026. No lost-deal note, no second customer. **Evidence required:** whether this is a condition of the deal, and whether any other tenant wants it.
- Would change to Indifferent if DTC's managers never open the portal.

## 9. Persona enhancements through the portal

| Persona | Enhancement | In this slice? | Why |
|---|---|---|---|
| Employee | Status names the step ("With your manager, then HR", "With HR, your manager cleared it") | In | The whole employee benefit |
| Employee | Decline reason plus "Raise again" | In | Decision 5 needs it |
| Employee | "No manager set, goes straight to HR" | In | Decision 4 |
| Frontline (360 px) | One line of words, no stepper, 12 px or more | In | Space and time |
| Line manager | Approve-like button on the row with day, times, reason | In | The level-1 job |
| Line manager | "Needs you" count | Later | Nagging risk, not needed to validate |
| HR Manager | Queue shows cleared plus manager-raised only | In | The point of the slice |
| HR Manager | Read-only strip "Declined by manager: 3" with reasons | In | Decision 5 |
| HR Manager | One line of trail on each row | In | Defensible decision |
| CXO | No new screen; the record carries the trail | In (data only) | Audit |

## 10. The WOW

The employee opens a held day they raised. The pill says: **"With your manager, then HR."** The moment the manager clears it, the same pill reads **"With HR. Your manager cleared it on 9 Dec."** No call to HR to ask where it is. The manager's button reads **"Clear for HR"**, not "Approve", because it does not correct attendance yet (see open question 3).

## 11. Success measures

| Measure | Baseline | Target | How measured |
|---|---|---|---|
| Share of employee-raised requests cleared by the manager within 2 working days (DTC) | baseline unknown, measure first | set after two weeks live `[ASSUMPTION: about 80%]` | cleared-on date minus raised date, from the new fields |
| HR queue size per week vs before switch-on | baseline unknown, measure first | fewer HR decisions on requests no manager saw | count of HR decisions with no clear mark |
| Requests stuck over 5 working days with nobody able to act | unknown | zero | list from the new fields; fallback path counted |
| "Where is my request?" calls to HR | unknown | down | ask HR for a two-week count, before and after |

## 12. Thriving-workplace lens

- **Engagement:** the manager's word finally counts; the employee knows where the request is.
- **Collaboration:** manager and HR each do one visible step.
- **Inclusiveness:** a shift worker with no laptop and a manager with only the phone must both manage on 360 px. Hindi text is longer; short words needed. Not checked in a screen.
- **Transparency:** the decline reason is visible to the employee and HR only, never colleagues. Safe: it concerns the employee's own day.

## 13. Regulatory read (not a lawyer)

1. **Regime:** employment records and data protection (DPDP). Counsel (21 and 27 Nov): a second approver "is not required, but helps where a change triggers overtime"; an HR-changed time goes on the notice.
2. **Whose duty:** the employer's. This helps them show who vouched for a day.
3. **New:** a stored manager mark and decline reason on a record. No new personal data about a new subject. No automated decision.
4. **Downside:** a manager's decline can cost an employee pay on a held day. We would defend it only with the "Raise again" path and the HR read-only view. `⚠ COMPLIANCE`: whether the manager's clear mark must appear on the monthly notice. Owner: founder with counsel. Blocks: notice wording only.

## 14. Persona scenarios

### Cross-functional impact
| Persona | Scenario | Effect, size | Call |
|---|---|---|---|
| HR / Payroll | Held day waits on a manager at month end, pay held longer | Medium; DTC Dec held days growing fast (memory, 12 Dec) | **Ask** (see Q4) |
| HR ops | Manager transfers or leaves while level 1 is open | Request sticks; medium | In: read `reports_to` live; no live manager goes to HR |
| HR ops | `reports_to` and `leave_approver` differ | Wrong person clears; unknown size | In as recorded risk; count before switch-on |
| HR ops | 149 November requests filed centrally, all waiting for HR | Must not be shown as "manager cleared" | In: they keep today's rule (empty mode); provenance text stays. Count today: not checked |
| HR ops | Cross-branch manager cannot act (scope) | Request nobody can clear; medium | In: fall to HR when manager cannot act; wording to design |
| Payroll | Level 1 never changes attendance, only HR's decision does | None on pay until HR decides | In |
| Monthly notice / Forms C/D | Manager's clear mark vs HR-changed time | Wording only | **Ask** counsel |
| Reports and bell | New state must still count as "waiting for HR" in `to_review` and the approvals page | Wrong counts; medium | In (07 red flag; counts code not read) |
| Desk | HR or Shift Supervisor submits from Desk and skips level 1 | Level 1 can be bypassed; medium | **Ask** (Q1) |
| Tenant with own Workflow | Stays excluded as today | None | In |

### Persona usage bias
| Persona | Scenario | Effect, size | Call |
|---|---|---|---|
| Manager | Never opens the portal; whole team stalls | High | In: HR fallback after two working days, and **a bell notice** (existing); no SLA |
| Manager | Hundreds of near-identical held days (DTC housekeeping and security, one scan) | Click fatigue, rubber-stamping; medium | Out: no bulk-clear in this slice; watch the numbers |
| Employee | Phone only, 360 px | Words must fit | In |
| Employee | Hindi-first; no Hindi set today (all users `en`, memory) | Low now | Out |
| HR | Works in bulk | Must only see cleared ones, no way to bulk-skip level 1 | In |
| Employee | Raises as the manager's own report but the manager raises "for" them later | Duplicate request | Ask in design; not decided |

### Persona psychology
| Persona | Scenario | Effect, size | Call |
|---|---|---|---|
| Employee | Feels doubted by two checks, or sees "Declined by manager" as blame | Medium | In: neutral words, reason shown, "Raise again" |
| Manager | Feels judged on delay | Low | In: no names or counts of slow managers shown to HR |
| Manager | Clears everything to be liked | Low; HR still reads each | Accept |
| Employee | Fears the manager will decline to punish | Medium | In: HR sees every decline with its reason, read-only. HR cannot reverse it; employee re-raises |
| Employee with no manager | Feels bypassed or singled out | Low | In: "No manager is set for you, so this goes straight to HR." |
| HR | Feels the manager's decline overrides them | Low | In: decision 5 is deliberate; say it in the HR strip |

## 15. Workflow flowchart (plain-words scenarios)

```mermaid
flowchart TD
  A[Employee raises a request for a day] --> M{What does the company setting say?}
  M -->|Unchanged| U[Works exactly as today]
  M -->|HR only| H[Goes straight to HR]
  M -->|Manager then HR| B{Who raised it?}
  M -->|Manager only| B
  B -->|Manager raised it for the employee| H
  B -->|HR raised it, or it is a punch fix| H
  B -->|Employee raised it| C{Does the employee have a manager recorded?}
  C -->|No| N[Screen says: no manager is set, goes straight to HR] --> H
  C -->|Yes| D{Is that manager the only possible clearer? Is the manager also the HR person?}
  D -->|Same person would do both levels| E[Open: manager clears, a different HR person decides. If none exists, see Q5]
  D -->|Different people| F[With the manager]
  F -->|Manager clears it| G{Setting is Manager then HR or Manager only?}
  G -->|Manager then HR| H
  G -->|Manager only| I[Manager's clearing is the end. Attendance is corrected]
  F -->|Manager declines with a reason| X[Final. Employee sees the reason and can raise again. HR sees it read-only]
  F -->|Manager does nothing| W{Open: what happens?}
  W -->|Manager then HR| W1[Today's two working day rule: HR may then decide, recorded as HR. Recommended]
  W -->|Manager only| W2[HR may decide after the two working days, recorded as HR. Recommended, needs her yes]
  H -->|HR approves| Z[Attendance corrected]
  H -->|HR declines| Y[Final. Employee sees the reason]
  H -->|HR does nothing| V[Waits. Same as today, no new rule]
```

**Branches still open:** manager does nothing (recommended fallback needs her yes); manager is also HR (Q5); Desk submit skipping level 1 (Q1); "manager only" for HR (Q2). **Branches decided:** manager declines, no manager, manager raised it, punch fix, HR-raised fix.

## 16. Run-side (DevOps §1)

Nothing blocks. Low run cost, no worker, queue or job. **Red flags:**
- The server must check scope for level 1 itself (`_refuse_outside_scope`, line 375), with no broad `ignore_permissions`.
- New fields: **no default, no backfill**, same as `alvoraa_decided_as`. Empty mode means "today's rule". This keeps in-flight rows safe.
- Bulk and held-day sends must write "HR only" on the request explicitly.
- Store who cleared, not just the fact. A manager can change later.
- The approvals page counts (`inbox_api.py`, `to_review`) must treat "manager cleared" as waiting for HR. **Not read.**
- Rollout: release with "unchanged"; fresh-site check; DTC copy rehearsal; dev, then main; switch DTC only later, on her word.

## 17. Risks (red-team)

- Manager never acts, so held pay lasts longer. The two-working-day fallback limits this.
- Wrong `reports_to` means a request nobody can clear. DTC had 16 wrong on 13 Dec (memory, not re-checked). Falls to HR.
- Level 1 bypassed from Desk (Q1).
- Support tickets expected: "my manager is on leave", "the button says Clear for HR, did it get fixed?". Wording must answer both.
- Cheapest check before build: count `reports_to` vs `leave_approver` differences and how many DTC managers have ever opened the portal, on a DTC copy.

## Open questions for her

1. **Desk submit (must know, blocks the build).** May HR or a Shift Supervisor submit from Desk and skip level 1? **Recommendation: allowed for HR, recorded as "HR, level 1 skipped"; refused for others.** Why: HR must be able to fix a real mistake. Skipping must leave a trace.
2. **"Manager only" for HR (must know).** **Recommendation: HR keeps the decision after the existing two working days, recorded as HR; before that, HR cannot decide.** Pure "never" strands a request when a manager leaves.
3. **Button words (should know).** **Recommendation: "Clear for HR"** in the two-level mode, because it does not yet correct attendance. In "manager only" mode, where it does, the button reads "Approve". Also the status: "With your manager, then HR".
4. **Month-end (should know).** Held days now wait for two people. Recommendation: accept, and measure.
5. **Manager is also the only HR person (should know).** Decision 7 says no one does both levels. **Recommendation: the request waits for a second HR person; if the tenant has none, HR may decide and the record says so.**
6. **Counsel (nice to know).** Does the manager's clear mark appear on the monthly notice?

## Assumptions

- `[ASSUMPTION]` The worktree matches `origin/dev` for these files (not confirmed; no git command in this run).
- `[ASSUMPTION]` Per-tenant, not per-company, is enough.
- `[ASSUMPTION]` Email stays muted on production, so level 1 uses the bell only.
- `[ASSUMPTION]` Two working days is the right fallback length.

## Kill criteria

Stop if DTC accepts today's behaviour plus a manager notification only; if most DTC managers have never opened the portal (level 1 would stall them); or if the `reports_to` vs `leave_approver` count shows many differences and she wants `leave_approver` (that is a larger slice).

## Handoff note

Designer: level 1 must not promise attendance is fixed. Keep the wording and the status in one place for server and `portal.js`. Engineer: no default and no backfill on the new fields; the endpoint checks scope itself; `decided_as` today makes the manager win over HR, check it with decision 7.

## Brief gate — founder decision, 14 Dec 2026

**Build it.** All six open questions answered "go with the recommendations":

1. Desk submit: HR may approve from Desk and skip level 1; the record says "manager step skipped". Nobody else may.
2. Manager does nothing: after the existing two working days HR may decide, recorded as HR.
3. "Manager only": HR may still decide after two working days, recorded as HR.
4. Manager is also the HR person: they clear as manager and a different HR person approves; if the company has no other HR person, HR decides and the record says so.
5. Held pay waits longer at month end: accepted; measure it.
6. Counsel question on the monthly notice: put to counsel; it changes wording only.

**Kill criterion 1 cleared (founder, 14 Dec 2026):** "build this, DTC doesn't settle with your advice" — DTC will not accept a manager notification instead of a real manager step. The two-level mode is wanted as specified.
