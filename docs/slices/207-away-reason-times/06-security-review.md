# Slice 207 (ALV-789): security and privacy review

24 Dec 2026. Risk tier 1 (it decides who can put hours on a person's day).

## Verdict: SHIP WITH FIXES

**No blocker found.** Nobody can approve their own timed request, a manager cannot file times for somebody else's team, and the client cannot fake the manager's mark (read in code; the tester's tests agree).

**Two things to settle before this goes to `dev`:** F1 (the proof rule a company switched on can stop applying) and F2 (your "reason on every timed request" is kept only by the portal's own form, not by the Desk or a direct call).

### The gap in one example (made-up people)

Meera's company has "Require Proof On Attendance Fix Requests" on, and "Require Proof On Held-Day Fixes" off. She visited a client on Thursday and did not scan.

| Step | Before this change | After this change |
|---|---|---|
| 1. She picks On Duty for Thursday | The form asks for a photo or PDF | The form asks for two times |
| 2. She presses Send with no file | Refused: "Your company needs proof for this fix" | **Sent, with no proof** |
| 3. HR approves | Present, 0 hours | Present, with the hours she typed |

So the request that now carries hours asks for less proof than the old one did. That is F1.

## What was checked, and how

- Worktree `.claude/worktrees/alv-789-away-reason-times`, HEAD `ba4c8f16`. Compared with `origin/dev` `f8ad2925` after a fetch; the merge base is `e272696d`.
- This is a code reading. **No bench, site or container was used, so no server refusal below was run by me.**
- One thing I ran: the tester's DOM file `portal_away_times_789_qa_test.js` on the host. 38 passed. In a scratch copy with the two name-escaping calls removed, 3 checks failed. No product file was changed.
- Labels: **proven** = I read the line that does it, or ran it. **inferred** = follows from code I read. **not checked** = I did not look.

**This slice has no `01c-security-privacy-requirements.md`.** The step that is never skipped was skipped. The requirements below were written by me at review, from the change itself. I am therefore both the writer and the checker of this list; the reviewer should challenge the list, not only the marks.

## Threat model

1. **Who, and the cheapest way?** An employee who did not work types a full day and hopes HR approves. Next: a manager who does it for a friend on the team.
2. **Blast radius of one mistake?** One person, one day per request. I found no path across companies.
3. **What is newly possible?** A manager can put hours, not only a status, on a direct report's no-scan day. Four away reasons can now carry hours.
4. **How would we find out?** HR's card marks the times as typed. After approval, the punches carry a link to the request, and the request keeps a before and after copy.

## Data inventory

No new field. The slice uses `alvoraa_missing_time`, `alvoraa_missing_time_2`, `reason` and `explanation` on Attendance Request, and writes Employee Checkin and Attendance rows.

| Data | Sensitivity | Purpose | Who may see it | Who must not |
|---|---|---|---|---|
| Typed in and out times | Personal (movements), affects pay | Correct the day | The person, their manager, HR in scope | Colleagues, another company's HR |
| Explanation | Personal, may hold private detail | Let HR decide | Same | Same; never in a log |

Retention: same as every Attendance Request today. Whether a clean-up rule exists for them: **not checked**.

## Requirements that should have applied

| Id | What must be true | Mark | Evidence |
|---|---|---|---|
| SEC-1 | Nobody approves their own timed request, on any door | **Met** (read) | `refuse_own_submit` on `before_submit` (`hooks.py:333`); `decide_gates` calls `refuse_own_decision`. Tester's Q08 is a control, not a break-proven test |
| SEC-2 | Whoever raised it does not approve it | **Partial** | `refuse_raiser_submit` (`hooks.py:334`) and `not_yours_yet`; Q07, break B16b. But it looks only at the owner: see F4. `Administrator` is exempt by design |
| SEC-3 | A manager files times only for a direct report, and cannot fake the mark that allows it | **Met** (read) | `attendance_correction.py:3062`; `stamp_acting_fields` clears the mark on every other door; `punch_fix.py:536` refuses the rest. Q26, Q27, break B7 |
| SEC-4 | Times stay inside the shift's window, on one day, not in the future, in order; every door | **Partial** | Employee and manager: `punch_fix.py:619-657`. HR is not held to the no-future check at filing. The window is checked again at approval for everybody (`punch_fix.py:1871`). Range refused at `validate`. Edits: F3 |
| SEC-5 | A locked day (final slip, approved leave, hand-marked, person left) takes no times | **Met** (read) | `day_state` is asked at filing and again at approval (`punch_fix.py:1265`). "Final" means a submitted Salary Slip in Alvora: see R2 |
| SEC-6 | Only HR in scope approves hours, from the card, on exactly what was shown | **Met** (read) | `punch_fix.before_submit` (`:1251-1267`), the `seen` check in `decide`, `refuse_outside_company` |
| SEC-7 | A typed time earns no overtime and no green | **Met** (read) | `payroll_rules.py:836`, `:1084`, `:1107`; the marker is read at `payroll_rules_apply.py:760`. **No test in this slice covers it for the four reasons** |
| SEC-8 | A company's proof rule is not weakened | **Not met** | F1 |
| SEC-9 | Every timed request carries a written reason (owner, 24 Dec) | **Partial** | F2 |
| SEC-10 | No name or typed text reaches the page as markup | **Met** (run) | Below, "Injection" |
| SEC-11 | No new `ignore_permissions`, no new guest or GET door | **Met** (read) | None in the product diff. Both changed endpoints stay `methods=["POST"]` and gain one argument |
| PRIV-1 | The person is told when somebody else puts hours on their day | **Partial** | F5 |
| PRIV-2 | No name, time or reason text in a log | **Met** (read), untested | The slice adds no log call. The approval line carries record ids, the approver's login and the outcome (`punch_fix.py:1906`) |
| PRIV-3 | A year later, the record shows who asked, who approved and what changed | **Met** (read) | Owner, manager stamp, reviewer and time, before and after copy, link on each punch, `track_changes` = 1. Small flaw: F6 |

## Findings

### F1. Major, P1: a company's proof rule can stop applying
`attendance_correction.py:1410`, `attendance_proof.py` (`_needs_proof`), `portal.js:8334`.
**Who and how:** an employee at a company with the ordinary proof switch on and the held-day switch off files On Duty with two times and no file. It is accepted.
**Why:** once a request carries times, only the held-day switch is read. The page's own check is also skipped when the boxes show. **Proven** by reading, and by the tester's Q34, which asserts exactly this ("the other switch alone does not stop a timed away request").
**It was not put to the owner.** The impact analysis mentions it inside a test list, and the notes (D5) describe only the opposite case, where proof is newly asked for.
**Limits:** both switches default to on, and then proof is still asked. Which tenants have this mix: **not checked**.
**Fix:** for the four away reasons with times, ask for proof when **either** switch is on, in `_needs_proof`, in `raise_correction` and in the page check. Change Q34 to expect it. Or the owner accepts the change in writing.

### F2. Major, P2: "a reason on every timed request" holds only on the portal's form
`attendance_correction.py:1393` (own) and the matching check in `raise_for_report`. `punch_fix.validate` has no such check, and `explanation` is not mandatory on the DocType.
**Who and how:** an employee posts an Attendance Request straight to the REST API with On Duty, two times and an empty explanation. It is saved. HR on the Desk can do the same. An employee can also file with a reason and then empty it: `_refuse_a_changed_time` compares the explanation only when somebody else edits (`punch_fix.py:683-707`).
**Inferred:** read, not run. The tester's Q32 covers only the portal call.
**Fix:** one check in `punch_fix.validate` for a draft with times and an empty explanation, on new and edited drafts.

### F3. Minor, P2: an edit can walk round two of the new rules
`punch_fix.py:524-528`. The "times are a must" and "a half day cannot have times" checks run only on a **new** request.
**Who and how:** an employee files On Duty with two times, then edits the draft through the API and clears both. The edit is allowed on purpose for older reasons (`punch_fix.py:700-707`). At approval the four away reasons are let through with no times (`:1196`), so the day becomes Present with 0 hours. The same person can tick `half_day` after filing.
**Limits:** HR still decides and sees no times. The day ends as it did before this slice. **Inferred.**
**Fix:** also run both checks when an edit removes the times or sets the half day. Do not run them on every edit, or requests that were already waiting get stuck.

### F4. Minor, P2: one HR person can write a manager-filed request's times and approve them
`punch_fix.py:670-680` and `:683-692`; `attendance_doors.refuse_raiser_submit`.
**Who and how:** Arjun files 09:40 to 18:15 for Meera. Priya in HR changes it to 08:00 to 20:00 on the Desk, then approves it. The owner is still Arjun, so "the raiser cannot approve" does not fire. A request the **employee** sent is locked against this; one a manager sent is not.
**Not new:** HR's right to edit such a request is an owner decision of 23 Nov. This slice makes it matter more, because these requests now carry hours. The edit is kept in the change history. **Inferred.**
**Fix or accept:** apply the same lock to manager-filed times, so HR declines instead of editing; or the owner accepts it.

### F5. Minor, P2: the person is not told that their manager typed hours for them
`attendance_correction.py:3159`: the notice is sent only for held-day requests. `punch_fix.py:1445`: the "your manager sent this" card leaves out any request with times. `punch_fix.py:745`: a manager's added time needs no confirmation.
**Who and how:** Arjun files times for Meera's no-scan day and HR approves. Meera sees it, with "Not right", when she opens that day. I found nothing sent to her at filing. A manager's On Duty request with **no** times does get the card.
**Limits:** where daily held-day reminders are on, `_repair_told` (`held_reminders.py:238`) would create the notice at its next run. **Inferred.**
**Fix:** call the existing `tell_employee` for these requests too.

### F6. Minor, P4: the approval log line can name the wrong status
`punch_fix.py:1906-1908` logs `actual["status"]`. For a Work From Home request the day is stored as "Work From Home" but the line says "Present". The request's own before and after copy is right. **Fix:** log `status`.

## The questions you asked, answered

**The endpoints touched.** Two: `raise_correction` and `raise_for_report`. Every rule they rely on also sits on the document, except the written reason (F2).

| A direct call or Desk tries | Result |
|---|---|
| Another employee, by an employee or a manager | Refused, `punch_fix.py:536-541` |
| Another company's employee, by HR | Refused by `scope_has_permission` (tester's Q09; passes, but not break-proven) |
| Outside the punch window | Refused at filing for employee and manager; for HR, at approval |
| A future day | Refused in both endpoints. A future hour today is refused for employee and manager; for HR at filing it is not |
| Final slip, leave, hand-marked day | Refused at filing and at approval |
| A forged manager mark | Cleared before the checks run |

**Injection.** The round-1 defect is fixed. The two places that write the red line (`acAtRender`, `acAtPick`) now escape it, and the green line escapes each piece. I listed every `innerHTML` line the diff adds to `portal.js`: four, all escaped or fixed text. The refusal box and the toast use `textContent`. No raw SQL is added.

**The test patch.** Test-only, **proven** three ways: `predated()` and its copies are defined only under `alvoraa_portal/tests/`; no product Python file imports that folder; none of the changed test files declares a web-callable method. The product has no flag, setting or argument that switches the filing rule off. The test files do ship inside the app package, but a plain helper there cannot be called from the web.

**Pay without proof.** What stops abuse: HR approval by a second person, the shift window, one timed request per day, no overtime or green from typed times, the monthly limit where a company sets one, and proof where F1 does not bite. What remains is R1.

## Residual risk (needs the owner's name and a date)

| Id | Risk | Accepted by |
|---|---|---|
| R1 | An approved timed request can pay a full normal day on the person's word. HR's judgement is the control | Open |
| R2 | "Already paid" is known only from a submitted Salary Slip in Alvora. Our notes say DTC runs no payroll from Alvora, so a paid DTC month is not locked. The employee filing window defaults to no limit | Open |
| R3 | F4, if it is not fixed | Open |
| R4 | The security log rotates at about 2 MB, so old lines are lost. The request itself is the lasting record | Open |

**Question for counsel** (I am not a lawyer): is a time the employee typed, with HR's approval, enough as a working-time record for a day away from the office? It blocks nothing technical.

## Worries (not findings)

- `"{0} left before coming in"` (`punch_fix.py:611`) puts a first name into a server message without escaping. The portal shows it as text. How the Desk draws it, and whether Frappe cleans the name on save: not checked.
- A timed request on a day off is accepted and gives real hours (tester's Q20). What that is worth in pay: not checked.

## Not checked, and what would settle it

- **Live, on a bench:** F1 to F5 as real calls; a future hour filed by HR; a typed late leaving time under each of the four reasons, showing no overtime; one real line in `security.log` after an approval.
- The value of the two proof switches and the filing window on each tenant (needs a read-only look).
- Q08 and Q09 pass, but no break test could make them fail.
- A real phone.

One release note, not security: `git merge-tree` shows a conflict with `origin/dev` in `scripts/run_dom_tests.js`. Both sides added a test; keep both and fix the expected count.

## Subtract pass

Removed from my draft: a new audit table, a special log line for each filing, and a separate permission for typed times. The request, its history and HR's approval already cover them.
