---
slice: 096-manager-bulk-attendance-fixes
artifact: 01-product-brief
author: hrms-product-manager
date: 2026-12-04
status: draft
inputs: [01a-ux-opportunities.md, 07-devops-inputs.md §1, 086 brief, 060 brief, product-context.md, no-over-engineering.md, founder request 4 Dec 2026]
---

# 096 A manager fixes more than held days in one go

**Risk tier: 1** (it files requests that can move pay, and it touches who may act). **Rung: customisation first (a "to" date on forms that exist). New code only if evidence says so.** Recommendation only. Surbhi decides.

## Bottom line

1. **Build the small half now: a "to" date on the two forms that already exist.** One person, a run of wrong days, one request, one HR decision.
2. **Do not build the "tick many people" screen yet.** **Bad news, in bold: I have no number that says managers need it.** The two big DTC cases (held days, the Pitampura reader outage) are either done (086) or HR's job. Count first (section 9, decision 1).
3. **Do not copy Keka.** HR decides each request. This was settled in 086 §3a and I keep it.

## What I checked, and what I could not

- **Not checked (honest limit):** this session has **no shell**. I could not run `git fetch` or `git rev-list --left-right --count dev...origin/dev`, and I could not read code at `origin/dev` 4fa61064. **Every code claim below is the UX designer's or DevOps engineer's, read by them at 4fa61064 on 4 Dec. I did not re-read it.** I label such claims "theirs".
- **Read (proven, by me):** `01a-ux-opportunities.md`, `07-devops-inputs.md` §1, the 086 brief (whole, with its 21 Nov update and Surbhi's gate), the 060 brief, `product-context.md` §6-7, and the headings of `no-over-engineering.md`. I also counted that the slice folders mention ALV-418 and ALV-419 (24 files); I did not read them.
- **Already built, switched off, or standard?** Theirs: `raise_for_report` already takes `to_date`; the portal forms send one day. Frappe HR standard has "Attendance Request" (one person, date range) and "Employee Attendance Tool" (many people, one date, HR Manager only), read from search summaries on 4 Dec by UX. I did not open Frappe HR's source. So **most of M1 is configuration of a form, not a feature.**

## 1. Job to be done

**Persona: Line manager** (a DTC branch head).

> "As a branch head, when Ravi was marked Absent all of last week by mistake, I want to ask HR to fix the whole week in one go, so I do not type the same sentence five times."

- **HR Manager:** gets one request for the run, with the manager's name on it, and decides once. (Theirs: HR decides each request today.)
- **Employee:** nothing new on screen. A fix filed in their name still needs to be visible to them (UX E1, "later" below).
- **CXO:** nothing.

## 2. Current pain (labelled)

| Case | Today | Label |
|---|---|---|
| One person wrong-Absent for 5 days | About 5 taps and 1 typed sentence per day: **25 taps, 5 sentences**, though the server would take one request for the range | UX estimate from code, not timed |
| 15 people, same reader outage, one day | About 60 taps and 15 sentences | UX estimate, not timed |
| How often each case happens at DTC | **No count exists** for On Duty, wrong Absent, wrong status or late filed by managers | not checked |
| Held days | 355 in 1-16 Nov at DTC; already handled by 086 | Surbhi's count, quoted in 086 |
| Reader outage | Pitampura, about 480 false absences, Nov. It is a store event; HR repairs it | memory note, quoted by UX; not re-measured |

## 3. Competitors, whole products

Source: UX designer's web searches, **4 Dec 2026**, search summaries and help titles only. Nothing seen running. I did not re-check.

| Capability | Keka | greytHR | Zoho People | Frappe HR standard | Us today |
|---|---|---|---|---|---|
| Employee raises own fix | Yes | not read | Yes (regularisation, On Duty) | Yes (Attendance Request) | Yes |
| Manager bulk, many people | **Yes, "Bulk Regularisation": date range, tick people. Skips normal approval** (read 4 Dec) | **Yes, "Bulk Override", if admin turns it on. No review step described** (read 4 Dec) | No manager bulk raise found | No manager bulk found | Held days only (086) |
| One person, many days | Date range | "Employee wise" range | Per request | Yes, Attendance Request takes a range | Server yes, screen no |
| HR reviews each | Bypassed in bulk | Not described | Yes | Yes | **Yes** |
| Mobile for the manager | not checked | not checked | not checked | not checked | Portal (PWA) |
| Analytics for HR on how often managers override | not checked | not checked | not checked | not checked | no |

Darwinbox: search found nothing. **Not found does not mean they lack it.** CatalystOne: not searched.

**What we deliberately will NOT do that Keka and greytHR do:**
- Let a manager's bulk action write the result straight in. Pay can move. A wrong tick would set 15 people Present and go to pay. HR deciding each request is our control.
- Stamp one status or one time on many people.

This makes us better for the person at the bottom: a worker's pay is never changed by one tick that nobody else looked at.

## 3a. Three ways, and could we not build it?

| Way | What | Verdict |
|---|---|---|
| Conventional | Keka-style: tick people, apply a status, skip HR | **Rejected.** Pay risk; refused in 086 |
| **Better, recommended** | **M1**: a "to" date on both forms. Later, only if evidence: **M2** tick rows, one reason, one request per person-day, HR still decides each | M1 now; M2 held back |
| Reimagined | The system spots an outage from the punches and offers a fix for everyone affected | Rejected. A guess about pay. Also not asked for. (Not AI-proposed ratings, but the same family: a machine suggests a pay change.) |
| **Build nothing / route to HR?** | For a store-wide outage, say "more than a few people? Tell HR". HR already repairs these and has the Frappe Employee Attendance Tool | **Partly yes.** I take this for the outage case (UX H3). It costs one line of text, or nothing |

**Cost ladder.**
1. Already there: server range; HR's tools. Covers HR's side, not the manager's.
2. Configuration: none changes a form.
3. **Customisation: M1.** Recommended. Theirs: UI only, if the range passes the existing server checks. **Engineer to confirm the filing-window check looks at the whole range, not just the first day** (UX flagged: "window check uses `from_date` only").
4. New code, small: M2 (a wrapper beside `send_held`). **Held back.**
5. New DocType or app: rejected.

## 4. Kano class and demand

- **Performance, `proxy`.** Keka and greytHR both ship manager bulk, so buyers can compare. Not Must-be: no one loses a deal over it, since the one-by-one path exists. Not Attractive: competitors have it. It becomes a delighter only because HR still decides.
- **Demand evidence (seen):** **one source: the founder's request of 4 Dec**, which followed our own finding that only held days have a bulk path. **No manager, HR user or prospect has asked for it by name. No survey.** I will not call this "high demand".
- **Evidence that would change the class:** a DTC count (below) showing the same manager filing the same reason for three or more people on one date; or HR saying they want the batch.
- **Evidence required:** a read-only count at DTC of manager-filed Attendance Requests since go-live, by reason, and how many people-days share one manager, one date, one reason. **This reads production data, so I have not asked anyone to run it. Surbhi must say yes.** It is the 060 trigger ("if the data ever shows one manager filing the same date for three or more people").

## 5. Persona enhancements through the employee portal

| Persona | Idea | Job | In this slice? | Why |
|---|---|---|---|---|
| Line manager | **M1** "to" date on month page and Whole team forms | Fix a run of wrong days at once | **Yes** | The cheapest rung, uses what the server has |
| Line manager | Show the oldest day allowed, hide a "to" beyond the limit | No button that fails on click | **Yes** | A refusal after tapping is worse than none |
| Line manager | **M2** tick rows, one reason, one bar, per-row result | Many people, same reason | **Later, only on evidence** | No count of need; adds HR queue load |
| Line manager | **M3** "Select everyone Absent on 12 Nov" | Outage starts from a date | **No** (part of M2) | Outage is HR's job |
| Line manager | Mixed held and other rows in one send | One pass for a mixed day | **No** | Held times keep their own bar |
| HR Manager | Request line reads "Filed by Sakshi Verma for 12-16 Nov" | Context to decide | **Yes** | One line of text on the existing note (inferred, [ASSUMPTION]) |
| HR Manager | Decide many together (H2) | HR queue load | **No** | Refused in 085 for held days; revisit only if M2 is built and the queue hurts |
| HR Manager | Count of waiting manager requests at payroll (OPS-3) | Pay risk | **No new screen.** Report Builder on existing fields | Not a gate unless Surbhi decides |
| Employee | Day sheet says "Sakshi asked HR to fix 12-16 Nov. HR will decide" (E1) | Know a fix was sent in my name | **Check, then yes** | 086 asked the same check on wording; do not build twice |
| Frontline employee, phone | Nothing | Out of scope | **No** | The manager's phone is the screen |
| CXO | Nothing, no per-manager count | Avoid a watch view | **No** | product-context §6 |

## 6. The WOW

On the month page, Ravi's 12, 13, 14, 15 and 16 Nov are all red Absent. The manager taps 12 Nov and sees a second date box, "To". She picks 16 Nov, picks "Marked Absent by Mistake", types one sentence, and the button reads:

> **"Ask HR to fix 5 days for Ravi. HR will decide once. Your name goes on it. [ Send ]"**

After sending: **"Sent to HR. 5 days, one request."**

Before, it was 25 taps and 5 sentences. [Wording is a proposal; the UX designer finalises.]

## 7. Thin slice

**Needed to validate now (one outcome: one request for one person's run of days):**
- A "To" date on the month-page form and the Whole-team form. Default blank = same day as today (no change for anyone who ignores it).
- A cap on the span of the range (OPS-1). Recommendation: **7 calendar days** [ASSUMPTION, Surbhi's number to set].
- The filing-window rule applied to the whole range, not only the first day. **Engineer to confirm; if it is first-day only, fix it in this slice** (Tier 1: it decides who may file for which day).
- Each day in the range must still be one the manager may file for (direct report, not already paid, inside window).

**Needed before it ships:**
- One sentence of reason, required (ALV-418; one person, one sentence is fine).
- A test that a range cannot reach past the window or into a paid month.
- Reasons offered for a range: only those that move a day **up** (proposal, section 8, Q3).
- Hindi wording for "To" and the confirm line.

**Worth doing later:** M2, per-row result messages, E1 wording if the check fails, "tell HR" line for outages.

**Not doing:** bulk approval, skip-HR, one status for many people, reason suggestions from data, a Desk bulk screen, a per-manager count, reminders, new setting, new DocType.

**Out of scope:** many people at once; held-day fixes (086); a store-wide outage; any change to the monthly limit or the filing window.

**Subtract pass.** Removed from UX's list: M2, M3, M4 (all wait for evidence), H2 (bulk decide), mixed held-and-other sends. Removed from my own first draft: a new "range" report for HR. Kept: M1, the cap, the HR line.

## 8. Decisions and questions for Surbhi

**⚠ DECISION 1: may we run a read-only count at DTC (section 4)?** Recommendation: **yes, before any M2 work.** Cost: one query on production data by someone with access; no change. If you say no, M2 stays unbuilt.

**⚠ DECISION 2: how long may a range be?** Recommendation: 7 calendar days. Why it matters: one wide request, once approved, writes many Attendance rows, and cancelling it undoes all of them (DevOps OPS-2, inferred from stock behaviour, not read). A wide range is harder to undo.

**⚠ DECISION 3 (M2 only): a shared sentence?** In 086 you chose one reason on every row, never shared (ALV-418). For M2 a shared reason ("reader down") is true for everyone. **⚠ COMPLIANCE:** does one shared sentence meet ALV-418? Owner: Surbhi with counsel. Blocks M2, not M1. I am not a lawyer.

**Q3 (should know): which reasons may go in a range?** Recommendation: only those that move a day up (Missed Punch Both Ways, Marked Absent by Mistake, On Duty, Field Work, Training, Work From Home). **Not "Other"**, which needs its own words. Something that lowers a day stays one at a time, so a worker is never made worse off by a bulk path.

**Q4 (engineer): does a 5-day request count once or five times against the monthly limit?** **Not checked.** If five, M1 can use up an employee's allowance in one tap. Blocks release of M1.

**Q5 (should know): the filing window at DTC.** Code says blank = no limit (your note, 18 Oct). **What DTC has set: not checked.** If blank, M1 lets a manager range back across a paid month (the paid-period guard from 060 should stop it; engineer to confirm it covers the range).

**Q6 (should know): is the HR review screen a bulk approve?** **Not checked** (DevOps). Default: assume no.

## 9. Success measures

| Measure | Baseline | Target | Instrument |
|---|---|---|---|
| Share of multi-day manager fixes sent as one range request (adoption) | baseline unknown, measure first | Most, by the second month | Requests with from < to, by filer role |
| Typed sentences per fixed run (efficiency) | 1 per day today (UX estimate) | 1 per run | Request count per manager-person-run |
| Requests HR declines (quality) | Unknown, measure first | Not higher than for single-day manager requests | Decline count, range vs single |
| Range requests refused for window or paid month (safety) | Not applicable, new | Zero accepted outside window | Test, plus count of refusals by reason |

No logins or page views. No AI in this slice, so no acceptance rate.

## 10. Thriving-workplace lens

- **Engagement:** a manager's time handed back; no more retyping.
- **Collaboration:** HR sees one request with the evidence, not five.
- **Inclusiveness:** the managers who fix days for people with no login are the main users; a second date box must be 44 px tall and 16 px text on a phone. Hindi needed.
- **Transparency:** no new visibility. Hard limit kept: no per-manager "who files most" count.

## 11. Regulatory read

1. **Regime:** employment and wage law (it can move pay); DPDP: no new data kind.
2. **Whose obligation:** the employer's. We help them show who vouched for a run of days.
3. **New:** a manager can file for several days in one request. Not an automated decision. HR still decides.
4. **Honest downside:** a wide range is a bigger thing to approve by habit and a bigger thing to undo. Mitigated by the cap, one reason, the manager's name on it, and HR deciding. If shown on a front page I would defend it. I am not a lawyer.

## 12. Risks (red-team)

- **HR queue load, and HR stops reading.** 40 requests for one outage, no bulk decide (not checked). **M1 does not create this; M2 does.** This is the main reason M2 waits.
- **Span with no cap (OPS-1, P2).** Fixed by decision 2.
- **One wide request is hard to undo (OPS-2, P2).** Fixed by the cap; for "wrong status" ranges, one request per day stays a fallback.
- **Waiting requests at payroll (OPS-3, P2).** Manager requests with HR undecided at payroll day mean slips go out with those days unpaid, then arrears. Watch the count; no gate unless Surbhi decides.
- **Notifications per insert (OPS-4, P3): not checked.** M1 makes one request, so little risk. M2 would make one per person.
- **Rate limit counts sends, not rows (OPS-5, P3).** Not hit by M1.
- **Manager leaves or changes mid-flow:** the request keeps the name stamped at filing (086 note). Approval-time behaviour not checked.
- **Employee leaves mid-range:** engine refuses for inactive employee (060 brief, Confirmed there for Frappe). Not re-checked for ranges.
- **Support tickets:** "why can I not pick a longer range?", "my 5 days are still waiting."
- **Cheapest way to find out first:** the DTC count (decision 1), and a unit test of the window over a range.

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| D1 | May we run the read-only DTC count? | Surbhi | Whether M2 is ever worth building |
| D2 | Max span of a range (suggest 7 days)? | Surbhi | The cap in M1 |
| D3 | Does one shared sentence meet ALV-418? | Surbhi with counsel | M2 only |
| Q3 | Reasons allowed in a range (only up-moves)? | Surbhi | M1 reason list |
| Q4 | Does a range count once or per day against the monthly limit? | Engineer | Release of M1 |
| Q5 | DTC's filing window; does the window and the paid-period guard cover the whole range? | Engineer, Surbhi | Release of M1 |
| Q6 | Does HR have a bulk approve? | Engineer | Any M2 decision |

## Assumptions

- [ASSUMPTION] Code claims are as UX and DevOps read them at origin/dev 4fa61064 on 4 Dec; I did not re-read them and could not run git.
- [ASSUMPTION] M1 needs no server change except possibly a window check over the whole range.
- [ASSUMPTION] A 7-day cap is a sensible start; the real number is Surbhi's.
- [ASSUMPTION] The HR note line "Filed by X for 12-16 Nov" fits the existing note with no new field.
- [ASSUMPTION] Kano class is a `proxy`; demand is one source (the founder).

## Kill criteria

Stop and rethink if:
1. The engineer finds the server range does **not** check every day against window, direct-report and paid-period rules. Then M1 is not "UI only"; it needs a real fix before any screen.
2. A 5-day request counts against the employee's monthly limit once per day without anyone choosing that. Then the range hurts the employee.
3. The DTC count shows fewer than 3 same-date, same-reason filings per month. **Then M1 is the whole slice; M2 is dropped, not delayed.**
4. HR at DTC says they cannot decide manager requests within the pay period already. Then adding volume (M2) is the wrong move.
5. Managers in the first month do not use the "To" date (adoption near zero). Then remove it and say so.

---

## Surbhi's decision on this brief (4 Dec 2026)

> "build it, include many people at once, cap 7 days"

- **Build.** In scope: M1 (a "To" date, one person, several days) **and** M2 (many people at once). This replaces the recommendation to hold M2 back.
- **Range cap: 7 days** per request.
- **Not decided yet:**
  - D1: the read-only DTC count. Not asked for, so it is not run.
  - D3: whether one shared sentence meets ALV-418. ⚠ COMPLIANCE. It is still open and now sits inside the slice.
  - Q3: only reasons that move a day up.
  - Q4 to Q6: engineer questions.
- **Found while checking (4 Dec, origin/dev 4fa61064), inferred:** no paid-month guard found in `attendance_correction.py` or `overrides/attendance_request.py`. Other modules were not searched.
