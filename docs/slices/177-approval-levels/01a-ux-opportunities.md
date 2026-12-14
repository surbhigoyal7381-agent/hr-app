# 177 - UX opportunities scan: approval levels for attendance regularization

Date: 14 Dec 2026. Mode: opportunities scan. Read: worktree `177-approval-levels` at origin/dev bcc069d56 (code only).
**Not checked:** the running portal (no screenshots taken), the approvals page template, notification emails, any competitor product live. No logins used.
Learnings read first: P1 plain English, P9 four tests (space, sleek, time, only the facts needed), "words beside the colour", "no button where no action works".

## 1. Today (code, proven)
- **The employee's status is one fixed sentence.** `SAY["waiting"] = "Waiting for HR"` (`attendance_correction.py` ~1176). The month table repeats it (`acSay`, `acOwnStatus` in `portal.js` ~6276, ~6298). Nothing says *who* or *since when*.
- **A decline reads "Not approved".** No reason line was found in `SAY`. Not checked whether the reason shows elsewhere.
- **Manager and HR both see the same waiting list** (`review_queue_filters`, ~1430). `not_yours_yet` (~2003) only makes HR wait two working days when a manager *can* submit, shown as `not_yet`. It is a quiet delay, not a level.
- **Bell and queue count come from one filter** (inferred, from the assessment). Emails: no send call found in this module (grep `sendmail`, zero hits). Not checked in the notification code elsewhere.
- Surfaces looked at: `attendance_correction.py`, `public/js/ess/portal.js` (grep for waiting texts). Not opened: slice 099 templates.

## 2. Competitors (all recall, verify; no trial accounts, no screenshots seen)
| Product | What they show `[recall - verify]` |
|---|---|
| Keka | Request shows "Pending", with an approver name and a small step list; manager and HR chains are set per policy. |
| Darwinbox | Workflow levels shown as a timeline of approvers with status per step. |
| greytHR | Status "Pending" or "Approved", approver named; level chain in admin. |
| Zoho People | Approval status plus the pending approver's name; multi-level chain per form. |
| BambooHR | One approver per request type; simple status, no regularization chain. |
| Frappe HR | Attendance Request has no levels; a Workflow state (Draft, Pending, Approved) is the only way. Our own portal refuses a Workflow (assessment, `_refuse_if_workflow_governs`). |

## 3. Ideas by persona
| Persona | Idea | Job it serves | Size |
|---|---|---|---|
| Employee | The status names the step: "With your manager, then HR" becomes "With HR (your manager cleared it)". Same words in the month table, the request list and the day panel. | Knows where it is, without calling HR | S |
| Employee | A manager decline shows the reason in plain words, with one button "Raise again". | Can fix and retry, no HR call | S |
| Employee | When there is no manager recorded, say so: "No manager is set for you, so this goes straight to HR." | Honest state; decided already | S |
| Employee (frontline, 360 px) | One line on the pill, step in words, no stepper graphic. | Two-minute task; text >= 12 px | S |
| Line manager (360 px) | Level 1 is Approve / Decline on the row, with the day, the times and the reason. A "needs you" count, names only for the waiting ones. | Exceptions before lists | M |
| Line manager | Decline asks for one line of reason (needed, because the employee sees it). | Employee is never left guessing | S |
| HR Manager (single HR) | Queue shows only manager-cleared requests, plus manager-raised ones. A small read-only strip "Declined by manager: 3" with the reason. | Fewer, better requests; sees nothing hidden | M |
| HR Manager | On each row, one line of trail: "Cleared by (manager) 9 Dec, 14:10". | Defensible decision without opening the record | S |
| HR Manager | Setting sits where tenant switches sit today (assessment: the on-behalf switch pattern), with the sentence "Applies to new requests only." | Says clearly a change affects everyone | S |
| CXO | No new screen. The record carries who cleared, who decided, when, and the mode. | Audit answer on request | S (data only) |

## 4. Do not copy
- A drawn stepper or timeline on every request: costs space on a phone, and there are only two steps (P9 space).
- Reminder or "escalate to manager's manager" loops: nagging, and already out of scope.
- A greyed Approve button for HR while the manager has not cleared. Hide it; show the waiting words (principle 7).
- Showing the manager's decline reason to colleagues. Only the employee and HR see it.
- Colour alone for "waiting for manager" versus "waiting for HR".

## 5. What matters most for the design
1. **Status wording per step is the whole employee benefit.** The "Waiting for HR" sentence is hard-coded in two places (server `SAY` and `acSay` / `acOwnStatus` in `portal.js`). Both must change together, and the old default mode must keep today's words. Hindi text runs longer; short words needed.
2. **The held day.** Held days are not exempt, so a held day now waits for two people. The employee screen must say who it is with, so it does not look lost. The design needs a plain "what happens next" line.
3. **Manager decline is final and shown.** The decline reason must reach the employee and HR read-only. A manager with no submit rights gets a different Approve than HR (assessment section 6), so the button must say "Clear for HR" or similar, not "Approve", or it will promise attendance is corrected when it is not. This is a words decision for the design run.

Not in this slice (for the user to decide): per-company setting, reminders, more than two levels.
Subtract pass: removed a proposed stepper graphic and an HR bulk-clear screen; kept nothing else added.
