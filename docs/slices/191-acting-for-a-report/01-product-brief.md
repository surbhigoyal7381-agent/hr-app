# 191 Acting for a report: product brief

**Date:** 20 Dec 2026. **Mode:** slice. **Risk tier:** 1 (it writes who did what on a record that decides pay). **Status:** for the user's gate: build, change or drop.
**Where I looked:** worktree `.claude/worktrees/191-acting-for-a-report`, branch `slice/191-acting-for-a-report`, from origin/dev fec82d63 (as the caller told me; **I could not run git here, so I did not run the `dev...origin/dev` count**). Read: `01a`, `07` §1, slice 180 brief, `product-context.md`, `attendance_correction.py` (`raise_for_report`, `REASONS`), `grooming.py` and `grooming_mark.json` (the "told in person" tick). **No current priorities review exists** in `docs/product/priorities/` (the folder is empty in this worktree). Kano class below is a proxy, not carried from a review.

## Bad news first

1. **The page the idea asks for is probably not needed.** Most of it is already built. Today's "Whole team" day row already opens a form with a list of nine preset reasons (`REASONS`, attendance_correction.py:97) and "Send to HR". Only two things are really missing: the manager is stored as a sentence, not a field, and there is no "told in person" tick on attendance.
2. **"No typing needed" cannot be promised.** `raise_for_report` refuses any request with no written reason (lines 2986-2987). That rule is ALV-418, set after counsel on 21 Nov. A preset alone will not pass. Lifting it is a legal question, so I keep it.
3. **I do not know how many people this is for.** No count of DTC staff with no login and no phone exists in anything I read. The user's 12 Dec decision (phone app answers the missing morning scan) may have shrunk this group to a handful.
4. **DevOps wrote "reuse `access.employee_in_scope`".** The current code checks direct reports with `_reports_to(me_now.name, deep=False)` (line 2939), not that function. The engineer must read both and keep one check. I have not compared them.

## 1. Job to be done

*"As a branch head, when Ravi has no phone and scanned only once, I want to ask HR to count his day in two minutes and have my name and what I told him recorded, so he is paid right and HR can see I stood behind it."*
Persona: **Line manager** (acts). HR Manager: reads two new labelled facts instead of a sentence. Employee: unchanged, but the record now says who spoke for them. CXO: no change.

## 2. Current pain

Story, not statistic (no data): Meena runs a DTC counter. Ravi (housekeeping) has no login. Meena opens Whole team, finds 14 Dec, picks a reason, types a sentence, sends. HR opens the request and finds "Raised by Meena (E123), their reporting manager" buried in text. HR cannot filter all requests Meena raised, and cannot tell if Ravi was told. Numbers: **baseline unknown, measure first** (section 8).

## 3. Competitors (whole product)

| Capability | What they do | Label | Us |
|---|---|---|---|
| Fix attendance for someone | Keka: admin or manager regularises from the employee's profile, singly or in bulk. Zoho People/Payroll: admin or permitted user files leave and regularisation, still approved | **read** 20 Dec per `01a` (Keka help pages, Zoho help); I did not re-open them | Manager raises, HR decides, already live |
| Delegated action | Workday "on behalf of" and delegation | `[recall — verify]` | n/a |
| Frappe HR standard | HR or system user edits the Attendance Request directly; no manager-for-report path | **not checked** this run | We already add one |
| Darwinbox, CatalystOne | Not found, **not checked** | n/a | n/a |

All of them put the action on the **employee's profile**, not a special mode. **We will not copy:** bulk regularisation that skips approval, manager override of leave rules (money), and "act as" login impersonation (it erases who did it). That makes us better for Ravi: his record always shows a named human who spoke for him, never "Ravi did it".

## 3a. Three ways, and could we not build it?

| Way | What | Verdict |
|---|---|---|
| Conventional | New "Acting for Ravi" page with banner, presets, tick | Rebuilds the form that exists. Rejected for now |
| **Better (recommended)** | Two stored fields (manager, told in person) and a tick on the **existing** form; HR sees them as fields | Meets the outcome. **Customisation rung** |
| Reimagined | The system nudges the manager when a no-login report has a held day | A new reminder job; not asked for. Rejected |
| Build nothing | Keep the sentence | Fails: HR cannot filter, and nobody can show Ravi was told |

Cheaper rungs rejected: *already there* (sentence only, not filterable); *configuration* (no setting stores a field). A new page waits on the count (open question 1).

## 4. Kano and demand (proxy)

**Performance (O), proxy.** The record-of-who-acted is an expectation in an audit, not a delighter. Demand evidence: **one request from the user ("start it"), none from a customer, no ticket count.** Evidence that would change it: the count in open question 1 near zero means Indifferent.

## 5. Persona enhancements

| Persona | Idea | In this slice? | Why |
|---|---|---|---|
| Frontline employee (no login) | Manager asked to say "I told Ravi" | **Yes** (the tick) | Only way he is told |
| Same, Hindi-first | Hindi wording of the new line | Later | Needs a native reader; no machine Hindi (slice 180 rule) |
| Line manager (phone) | Tick and one line on the existing inline form; reason list as today | **Yes** | Smallest change |
| Manager | Page headed by the person, banner | Later | Only if the count justifies it |
| HR manager | "Raised by", "told in person" as fields; filter by manager | **Yes** | The real gap |
| CXO | Count of manager-raised fixes | **No** | No evidence anyone asked |
| Manager, 10 people at once | Bulk acting | **No** | Slices 086 and 096 cover held days |

## 6. The WOW

On the open day form, one new line above "Send to HR": **"You are asking HR to count Ravi's 14 Dec. HR decides. Your name, Meena Sharma, is on this."** Then an unticked box: **"I told Ravi in person."** Then HR's request list shows a column **"Raised by: Meena Sharma · Told: yes"**. Honest wording: a statement, never "consent" (OPS-3).

## 7. Thin slice

- **Needed to validate now:** stored manager field; "told in person" field and a required, never pre-ticked box on the form; shown on the request for HR.
- **Needed before ship:** server check of reach on every call (own direct reports only, never self); a test for each; rate limit as `field_checkin.py` does; the new field on the retention list; the wording decision (open question 3).
- **Later:** a page headed by the person; Hindi wording; HR filter report by manager.
- **Not doing:** new DocType, new page, new job, notice to a person without a login by email or SMS (muted, no mailbox), CXO count, bulk acting, leave or loans for others, any trust score for requests with the tick.
- **Rung:** customisation, two custom fields plus a small form change. No new app, no new DocType.

### Workflow in plain words

```mermaid
flowchart TD
  A[Manager opens Whole team and picks Ravi's day] --> B{Does Ravi report directly to this manager?}
  B -- No --> B1[Told: this is his own manager's to raise. Nothing is sent]
  B -- Yes --> C{Is this manager's organisation allowing managers to ask for others?}
  C -- No --> C1[Told: ask HR to correct this day. Nothing is sent]
  C -- Yes --> D[Manager picks a reason and writes a short sentence]
  D --> E{Is the sentence empty?}
  E -- Yes --> E1[Told: say why, so HR can decide. Nothing is sent]
  E -- No --> F{Does Ravi have no login?}
  F -- Yes --> G{Did the manager tick: I told Ravi in person?}
  G -- No --> G1[Told: tick it, or tell Ravi first. Nothing is sent]
  G -- Yes --> H[Request goes to HR with the manager's name and the tick]
  F -- No --> H2[Request goes to HR with the manager's name. Ravi sees it in his own list]
  H --> I{Has HR answered?}
  H2 --> I
  I -- Not yet --> I1[Stays waiting. The day stays held]
  I -- Rejected --> I2[Day stays as it was. Manager sees the answer]
  I -- Approved --> I3[Day is counted as worked]
  I1 --> J[HR can ask Ravi or the manager]
```

## 8. Run-side and success

DevOps §1: no new container, job, file store or DocType; cost near zero. P1 items carried into the thin slice above. **Not checked:** query count, real 3G time.

| Measure | Baseline | Target | How |
|---|---|---|---|
| Manager-raised requests with the manager as a stored field | 0% (sentence only) | 100% | Count on the request, after release |
| Of manager-raised requests for people with no login, share with the tick | not measurable today | 100% (tick is required) | Same count |
| Time for a manager to raise one fix | **unknown, measure first** | not set until measured | One timed walk-through on a phone |
| HR "what happened here?" questions on manager-raised fixes | **unknown, measure first** | down | HR tally for 30 days |

## 9. Thriving-workplace lens

Engagement: Ravi's day is spoken for by a named person. Collaboration: HR sees who vouched. Inclusiveness: serves staff with no phone; Hindi is deferred, said out loud. Transparency: it shows who acted, not any person's behaviour; no ranking of managers.

## 10. Regulatory read (I am not a lawyer)

1. DPDP (India): a new stored fact about who acted on an employee's pay record. 2. The duty is the **employer's**; this helps the customer prove who acted. 3. New: one stored field about an employee's record, one claim ("told in person"). No new automation, no AI. 4. Defensible on the front page, if the tick is never called consent. **⚠ COMPLIANCE:** the user (named owner, interim) decides the tick wording and whether counsel sees it; it blocks the form text. Retention of the new fields: confirm with counsel.

## 11. Persona scenarios

| # | Scenario | Persona | Effect, size | Call |
|---|---|---|---|---|
| **Cross-functional** | | | | |
| C1 | Ravi transfers branch or his manager changes after the request | Manager, HR | The stored manager stays as who raised it; correct. Small | In |
| C2 | Manager leaves; Ravi's report line changes before HR decides | HR | HR decides a request from someone who has gone. Small | In (stored name keeps it readable) |
| C3 | Approved fix feeds attendance, held days, payroll | HR, payroll | Unchanged path; the fields add no pay logic. Medium | In |
| C4 | Manager raises for a report who has since been given a login | Employee | He sees the request in his own list; the tick may be wrong | **Ask the user** |
| C5 | Per-organisation switch off (`manager_on_behalf_on`) | HR | Page and fields hidden; no change | In |
| **Usage bias** | | | | |
| U1 | Manager ticks the box on every request to get past it | Manager | The tick becomes noise. Medium | In: never pre-ticked, HR may ask; **ask** whether tick is required only when the report has no login |
| U2 | Phone-only manager, slow typist, 50-100 reports | Manager | Typed reason still required (ALV-418) | **Ask**: lift needs counsel |
| U3 | HR works in bulk, reads a list | HR | Needs the two fields as columns | In |
| U4 | Hindi-first manager, English-only wording | Manager | Understands the tick poorly. Medium | Later (reader needed) |
| **Psychology** | | | | |
| P1 | Ravi feels spoken about behind his back | Employee | Fear. Medium | In: tick says he was told; HR can ask him |
| P2 | Kind manager files for everyone; harsh manager for no one | HR, employee | Evening-only scans lose meaning, or pay held in silence. Medium | Out (a check on managers is a ranking risk); **ask** the user |
| P3 | HR trusts the tick as proof | HR | False comfort in a dispute. Medium | In: wording says "claim"; no weighting |
| P4 | Words describe Ravi by what he cannot do ("illiterate") | Employee | Dignity. Medium | In: the form says "has no login", never a trait |

## 12. Kill criteria

Stop if: the count (open question 1) is under about 10 people at DTC and Grace together, since a stored field plus a tick is then the whole job and the "page" is dead; or counsel says a "told in person" tick on a pay record cannot be offered; or a manager can reach a report who is not their own in any test.

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| 1 | How many DTC and Grace staff have no login and no phone? **Ask: may I run a read-only count on production?** (the engineer names the fields after reading Employee; I have not.) | The user (yes/no) | Whether any page is worth it |
| 2 | Keep ALV-418's written reason on every request, so presets alone do not suffice? My recommendation: keep | User, counsel | The "no typing" promise |
| 3 | Wording of the tick. Proposal: "I told Ravi in person." Never "consent" | User (**⚠ COMPLIANCE**) | Form text |
| 4 | Tick required for everyone, or only for a report with no login? Recommend: only no-login | User | Form logic |
| 5 | Which scope check stays: `_reports_to(deep=False)` or `access.employee_in_scope`? | Engineer | The reach test |

## Assumptions

- `[ASSUMPTION]` Fieldnames and the retention list entry are proposals, not read.
- `[ASSUMPTION]` Direct reports only stays as set on 17 Oct 2026 (code comment).
- `[ASSUMPTION]` The phone app is out for DTC people who have a phone, so this serves the rest.
- `[ASSUMPTION]` Competitor rows rely on `01a`'s web read, not re-verified.

## Subtract pass

Removed: the "Acting for Ravi" page, preset reasons as a new list (the nine exist), a new notification to a no-login person, a manager-ranking report, and any HR trust weighting. Added back nothing.

## Surbhi's decisions, 20 Dec 2026 ("yes to all recommendations")
- Build the small version: the existing Whole team form, plus a stored acting-manager field, a never-pre-ticked "told in person" tick, and the "HR decides. Your name is on this." line. No new page.
- Open question 1: yes to the read-only production count of DTC and Grace staff with no login / no phone.
- Open question 2: keep ALV-418's required written reason.
- Open question 3: the tick reads "I told <first name> in person." It is never called consent. Counsel review was not requested; it stays a COMPLIANCE note for the spec.
- Open question 4: the tick is required only for a report with no login.
