# Slice 203 (ALV-770) - Senior review

**Verdict: SHIP WITH FIXES.** The two-time path on a no-punch day works as decided, but the approval refusal has a wider gap than slice 096's own rule, and the new button appears on every no-punch day that already has an approved or waiting no-time request (Work From Home, On Duty, and the two DTC days), where pressing it is always refused with a wrong sentence. SHIP here means ready to show for her decision. It is not permission to push.

**What I ran and what I could not run.**
- Where I looked: worktree `/Users/mac/hr-app/.claude/worktrees/alv-770-no-time-request`, branch `slice/alv-770-no-time-request`, HEAD `9fff04c6`, base `e6b5af8e`.
- The local `origin/dev` ref is still `e6b5af8e`. I did not fetch.
- There are three commits in the range, all from the engineer's session. Nobody else's work came in.
- **I ran no Python test.** The brief kept me out of Docker. Every Python test count in `03-implementation-notes.md` is the engineer's figure, and I have not checked it.
- I ran the new JS test on the host with the shared `node_modules`: 4 passed, 0 failed. I then broke `pfxNeeds` in a copy under the scratchpad: 2 of 4 failed, which matches the engineer's claim. I also changed that copy's sheet to a Work From Home day to confirm F2 (output quoted under F2).
- There is no prototype for slice 203. The UI reuses the slice 087 two-time form, so prototype parity is judged against that pattern only.
- The tier is 1 (pay).

## Findings, worst first

### F1 - P2 Major - The approval exemption is wider than slice 096. HR can still make the same Held, 0-hour day
- **Where:** `punch_fix.py:1132-1134`. Compare `punch_fix.py:706-709`, slice 096's own rule (D-2).
- **What slice 096 allows:** a request with no Confirm. It must come through the portal door (`frappe.flags.alvoraa_portal_filing`), from a filer who is not HR, with one of the six reasons.
- **What the exemption allows:** any request where `doc.owner` is not the employee's login and the reason is one of the six. That includes HR or Administrator filing on the Desk, by REST or by Data Import, and a manager posting straight to the document.
- **Scenario:**
  1. HR user A opens the Desk and files an Attendance Request for an employee on one auto-Absent, no-punch day: reason "Missed Punch Both Ways" (or "Marked Absent by Mistake"), no time.
  2. The filing guard skips it. It runs only for the employee's own login (`punch_fix.py:514`).
  3. HR user B approves. `refuse_no_time_on_no_punch_day` returns early because of the exemption.
  4. Stock Frappe HR sets the day to Present with no times. The day ends Held with 0 hours, which is exactly the DTC fault.
- **Proven** by reading. The engineer's own test `test_a_request_somebody_else_filed_with_a_slice_096_reason_is_approved_as_before` files as **Administrator**, not through `raise_for_report`. So it pins the wide version, not slice 096's.
- **Smallest fix (one condition):** exempt only when `doc.get(ac.ACTING_BY)` is set. Slice 191 stamps that field only inside `raise_for_report` and clears it on every other door (`attendance_correction.py:1882-1888`). Every manager portal door goes through `raise_for_report`, including `held_team.send_held` and the slice 096 bulk send (`held_team.py:310, 507`). That matches slice 096 exactly.
- **The trade-off she must decide** (affects HR and no-login staff):
  - HR cannot file two times (`punch_fix.py:550`).
  - One time on an empty day is an odd count, so the day is Held.
  - So after the narrowing, HR has **no** route at all for a no-punch day of an employee with no login. Today the wide exemption is that route, and it ends Held.
- **Question:** "Should HR's own Desk request with Missed Punch Both Ways or Marked Absent by Mistake still be approvable with no time?"
  - Yes: this is a written acceptance of the residual.
  - No: make the one-line narrowing. For people with no login, a later slice lets HR file two times.
- **Ranking:** provisionally P2. If she reads her decision (c) as "every door except slice 096", it is P1.

### F2 - P2 Major - "Add missing time" shows on every no-punch day that already has a no-time request, and is always refused there
- **Where:** `punch_fix.py:894`, `no_punch = can_be_short(row) and not counting`. It does not look at the status or `attendance_request`.
- **Why the panel thinks nothing is waiting:** `d.request` is filled only for punch fixes (`punch_fix.py:904`). So for a no-time request, `waiting` is false and `canAdd` is true (`portal.js:7103`).
- **Why the send fails:** `overrides/attendance_request.py:89-94` refuses a punch fix while an approved no-time request covers the day. It says "You already have a request for this day that HR has not decided. Withdraw it or wait for HR.", which is wrong: HR has decided.
- **Scenario:** an employee opens a day approved as Work From Home or On Duty (or one with a slice 096 status fix, or one of the two DTC days).
  - The panel drops the "Work From Home" or "Present" status line (`portal.js:7135`).
  - It says "There are no scans on this day... Did you work? Add when you came in and when you left." and offers the button.
  - Sending is refused with the wrong sentence.
- **Proven:** I read the code, and ran the new JS test in a scratch copy with the sheet changed to `status: "Work From Home"`. It drew: `There are no scans on this day. Your shift is 09:00 to 18:00.Did you work? Add when you came in and when you left.Add missing time`.
- **Inferred:** the server sends `no_punch: true` for such a row when the row keeps its shift, which it does when a request updates an auto-Absent row.
- **Effect:** every tenant, every approved WFH or On Duty day. The product looks broken on first use.
- **Smallest fix:** `out["no_punch"] = bool(can_be_short(row) and not counting and row.status == "Absent" and not row.attendance_request)`. That matches the approved scope ("no-punch Absent day") and leaves slice 096's days alone. Add one JS or server test for a Work From Home day.

### F3 - P3 - A hand-marked Absent day: the refusal gives an instruction the person cannot follow
- **Scenario:** HR marked the day Absent by hand.
  1. `day_state` returns "hand", so the panel is locked and has no "Add missing time" (`punch_fix.py:342-344`, `portal.js:7104-7106`).
  2. The "Something wrong? Tell HR" form is still offered (`portal.js:6539-6541`).
  3. "Marked Absent by Mistake" with no time is refused (`punch_fix.py:1121-1126` ignores the lock) with "...Open the day, press Add missing time...". That button is not there.
- The only way past is a false reason (On Duty), or HR filing it, which falls under F1.
- **Proven** by reading. How many hand-marked Absent days exist: not checked.
- **Fix:** skip the filing refusal when `day_state(...) == "hand"`, or give that case its own sentence. This needs her call.

### F4 - P3 - The two times must sit inside the shift itself, not the shift's punch window
- **Where:** `punch_fix.py:596-600` uses `shift_window` = shift start to shift end (`:277-282`), not the 4-hour before and after window (ALV-337).
- **Scenario:** a person came in at 08:50 for a 09:00 shift.
  - They are refused: "08:50 is outside the shift, which runs 09:00 to 18:00. Enter a time inside the shift. For a time outside it, ask HR."
  - HR cannot file two times. So the honest time cannot be recorded, and the person is pushed to type 09:00.
- This is right for a short day (the times were inside the shift). It is new friction for a whole day, against her "state their time".
- **Proven** by reading. Not run.
- **Question:** "On a no-punch day, should the two times be allowed inside the 4-hour punch window?"

### F5 - P3 - The new path does not work for night shifts
- **Where:** on an empty day `_in_order` and `derive_many` call `held_day.extra_when(..., first_time=None)`, which never moves a time past midnight (`held_day.py:469-471`).
- **Scenario:** a 22:00-06:00 shift, with the times 22:00 and 06:00.
  - They are sorted as 06:00 IN, then 22:00 OUT, both on the same day.
  - 06:00 is before the window start, so it is refused: "06:00 is outside the shift, which runs 22:00 to 06:00".
- That reads as nonsense. There is still no route for a night-shift no-punch day (see ALV-679).
- **Proven** by reading. Not run.
- **Fix:** later, with ALV-679. Write it on the ticket now.

### F6 - P3 - The employee's REST door is still open for a range or an unmarked day
- **Range:** `raise_correction` accepts `to_date` from the employee and has no range rule for them (`attendance_correction.py:1384-1432`). The guard skips any request where from and to differ (`punch_fix.py:1123`).
  - Scenario: the employee calls REST with two auto-Absent, no-punch days and "Forgot to Punch In", no time. It is filed. HR approves. That gives two Present, 0-hour, Held days.
- **Unmarked day:** with no Attendance row, `_no_time_on_no_punch_day` returns False (`:1126`). Stock Frappe HR then creates Present with no times.
- The portal UI never sends either.
- **Inferred** from the code. Not run.
- The approved scope says "one day / Absent", so this sits at the edge of scope. Log it as a backlog item.

### F7 - P3 - Test quality
- `test_attendance_correction.py:686` `test_forgetting_to_punch_in_goes_through` now sends "On Duty".
  - Its name and docstring ("the exact case this slice exists for") now describe something it no longer tests.
  - Reason-list drift is still covered by the reasons tests at `:115-143`, so nothing is lost. But the test misleads.
  - Fix: rename it, or keep "Forgot to Punch In" on a day that has punches.
- The other three changed tests (`:731`, `:757`, `:773`) and `test_bulk_fix_096.py:647` test things that do not depend on the reason. They still test what they were written for.
- `test_no_time_request_alv770.py` `..._slice_096_reason_is_approved_as_before`:
  - It files as Administrator, so it pins F1's wide exemption, not slice 096.
  - It checks only `docstatus == 1`, not what the day became.
  - It should file through `ac.raise_for_report` as a manager.
- `test_two_times_on_a_no_punch_day...`: `alvoraa_special_day_doubled == 0` cannot fail, because the rule set has no special-day list (`:59-72`). The engineer said so about greens. Doubling is the same. The typed-ends assertion `(True, True)` is the real proof.
- `test_a_half_day_request_is_not_refused` calls the helper only, not a door. It is a control, and it is thin.
- `test_the_raiser_still_cannot_approve...` is a smoke test only, as the engineer said. The guard itself is unchanged and covered in `test_punch_fix_087.py` (WhoMayDecide). **Acceptable simplification.**

### F8 - P4 (nits)
- The "has not happened yet" sentence (`punch_fix.py:603`) says "came back or left". On a no-punch day that should be "came in or left".
- The "Tell HR" form on a no-punch Absent day still lists five reasons that are always refused there: Forgot to Punch In, Forgot to Punch Out, Missed Punch Both Ways, Marked Absent by Mistake and Other. The refusal comes only after sending. That is in scope as decided, but it is friction.
- The commit message for `9b6f8e4b` says "a no-time missed-punch request is refused". That is not true at every door (F1). The notes do disclose the exemption.

## The doors (question 1)

| Door | No-time missed punch, one no-punch Absent day: created? | Approved? | Evidence |
|---|---|---|---|
| Portal "Tell HR" (`raise_correction`), employee | Refused | n/a | `punch_fix.py:514-515`; test `..._refused_at_the_employees_own_door...` |
| Employee REST `frappe.client.insert` / Desk | Refused (same validate hook) | n/a | `:514` (inferred: same hook, not run) |
| Employee REST with a range, or an unmarked day | Created | Approved -> Held | F6 (inferred) |
| `punch_fix.send` | Cannot be sent with no time ("Enter the time first") | n/a | `punch_fix.py:796-797` |
| `held_team.send_held` (slice 086) | Always carries a time | n/a | `held_team.py:310` |
| Manager on behalf, slice 191 / slice 096 bulk (`raise_for_report`) | Created | Approved for the six reasons (decided). Refused for "Other" and "Forgot to ..." | `:1132`; slice 096's decision kept |
| HR / Administrator: Desk, REST, Data Import | Created | **Approved** for "Missed Punch Both Ways" and "Marked Absent by Mistake" -> Held 0 h. Refused for other reasons | F1 |
| On Duty / WFH / Field Work / Training | Created | Approved (unchanged) | `AWAY_REASONS` `:1116`; test `..._work_away...` |

## AC verification

| Approved scope item | Result | Evidence |
|---|---|---|
| (a) A no-punch day takes two times through the existing punch-fix path | **Met** for day shifts. Partial for night shifts (F5) and for times outside the shift (F4) | `punch_fix.py:584-592`; test 1 (engineer's run, not re-run). Two ADDED punches, Present, in/out set, verdict rewritten |
| (a) One time is refused with a sentence | Met | `:585-586`; test |
| (b) The day panel shows the two-time form on a no-punch day | Met. **Over-reaches** onto days with a no-time request (F2) | `portal.js:6934, 7103, 7152-7154, 7178`; JS 4/4 re-run by me |
| (c) Refused at the employee's own door | Met for one day. Open by REST for a range or an unmarked day (F6) | `:514`, `:1121-1126` |
| (c) Refused at approval | **Partial** (F1) | `:1132-1134`, `:1149` |
| Out of scope stays unchanged: the four away reasons, slice 096 bulk, no setting, flag or DocType, wider Held fault | Met. Slice 096 kept, but the exemption is wider than slice 096 (F1) | diff |
| In before out; both inside the shift; future refused | Met (`_in_order` `:557-569`, `:596-603`) | read |
| Repeat-scan window between the two times | Met (`:770-772`) | read |
| Approved leave day / unmarked / hand / slip | Refused by `day_state` before the time rules (`:528-531`) | read |
| Day with only set-aside punches | Counts as empty, so two times are allowed | inferred from `counted` and `day_sheet` `:886-894` |
| The person who raised it cannot approve | Unchanged hook (`hooks.py:332-334`) | read; the test is a smoke test only |
| Proof on this path | The same proof rule as any punch fix: `proof_needed(company, True)` at `punch_fix.py:809` | read |
| A reason on every request | Kept (`:799-800`) | read |
| Typed punch earns no green (ALV-492) | Both ends typed | test 1 `(True, True)` |
| Weekend doubling (ALV-752) | **Not checked.** The test's assertion cannot fail (F7) | - |

## NFR, seven dimensions (impact analysis's claim, then what I found)

| Dimension | Claim | Found |
|---|---|---|
| Performance | neutral | Neutral. Filing adds one `get_value`, only on a new request. Approval adds `day_row` + `counted`, only for a whole-day no-time request. `day_sheet` adds no query. Proven by reading |
| Security | neutral to better | Neutral. No new endpoint, no `ignore_permissions`. The filer is identified from the session. The exemption is keyed on `owner`, which is weaker than the server-stamped `ACTING_BY` (F1) |
| Reliability | improves | Improves for the employee's own door. **Degraded on screen** by F2 (a button that always fails, the status line hidden) |
| Scalability | neutral | Neutral |
| Maintainability | neutral | Neutral. Reuses `can_be_short` and `counted`; one constant |
| Data integrity | improves | Improves on the employee path. Residual Held 0-hour days through F1 and F6 |
| Compliance / privacy | neutral | Neutral. The person types the time, and the record shows it was added by request. Refusals name nobody |

**Cross-tenant (inferred, not run):** no company switch.
- Grace and PPJ get the form and the refusal.
- At a company with no pay rule set, a no-time "Marked Absent by Mistake" used to give a plain Present day. Those employees must now type times. This is a behaviour change she accepted when she said "all tenants".

## Compliance

There is no `01c` or `02` for slice 203, so this axis is **unreviewable** against a spec. On what exists:
- Times typed by the person keep the existing "added by request" mark.
- No new personal data is added.
- No new log or notification is added.

## What to delete

Nothing. The diff is on the cheapest rung: one condition, one flag, one guard with two sentences, and the reused form. I found no setting, flag, DocType or abstraction.

## What was done well

- One refusal, at `before_submit`, which every approval door passes through.
- The filing refusal is tied to the session's own login, not to a client value.
- The JS test checks the payload that is sent, and fails when the change is broken (I checked: 2 of 4 failed).
- The limits are written down honestly in the notes: the smoke raiser test, the exemption, the overlap sentence.

## Confidence

- **Proven:** F1, F2, F3, F4, F5 and the doors table, by reading the files named above. F2 is also confirmed by a jsdom run. The JS figure 4/4 was re-run by me.
- **Inferred:** F6; the row keeping its shift under F2; the cross-tenant notes.
- **Not checked:**
  - Every Python test count. To check them I would need a bench of my own with an empty `test_site`.
  - Weekend doubling on a typed two-time day.
  - Production counts of hand-marked Absent days and of approved no-time days.
  - A browser or phone run.

**Subtract pass:** I removed a nit about the JS same-time sentence and a note on the monthly limit (same as a short day). Nothing else.
