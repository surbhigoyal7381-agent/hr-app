# Slice 203 (ALV-770) - Impact analysis and strategy

Worktree `/Users/mac/hr-app/.claude/worktrees/alv-770-no-time-request`, branch `slice/alv-770-no-time-request`, built on origin/dev e6b5af8e. Tier 1 (pay). Nothing built. All paths below are under `alvoraa_portal/alvoraa_portal/`. Production data not read (no access): the two DTC days are from the owner's account.

## Owner's decision (22 Dec)
"Person should state their time, like the normal missed punch cases." No invented shift-time punches. Option A of the brief is out.

## 1. Which door made the no-time request (proven by reading code)
- The month page, day panel, "Something wrong? Tell HR" link (`public/js/ess/portal.js:6540`) opens `acForm`, a reason list plus a text box and NO time field. `acSubmit` (`portal.js:8176-8232`) calls `raise_correction` with reason, explanation, file only.
- `raise_correction` (`attendance_correction.py:1364-1432`) accepts any reason in the field's list (`reasons()`, `:528`) when no `missing_time` is sent. Nothing asks for a time. This is the door. HRMS's stock request then does `db_set status` only (`hrms/.../attendance_request.py:161-170`).
- Other doors that can file the same thing: `raise_for_report` (`:2958`, manager on behalf, bulk) and the Desk form. `punch_fix.send` (`punch_fix.py:791`) and `held_team.send_held` (`held_team.py:267`) already refuse with "Enter the time first", so they are not the door.
- Reasons (`attendance_correction.py:100-110`): need NO time (away from the punch clock all day): Work From Home, On Duty, Field Work, Training. Are missed-punch reasons that should carry times: Forgot to Punch In, Forgot to Punch Out, Missed Punch Both Ways, Marked Absent by Mistake, and "Other" when the person means a missed punch (as in the real case: Other / "Mispunch"). "Other" cannot be told from its reason alone. That is a design problem for any refusal rule.
- Slice 096 deliberately lets a manager send a no-time status fix for six reasons, two of them missed-punch ones (`held_day.py:52`, `punch_fix.py:700-703`, `attendance_correction.py:1946`). A "refuse at every door" rule reverses that decision. Owner question 2.

## 2. Two times today: this is the real gap (proven)
- `_keep_to_what_can_be_added` (`punch_fix.py:572-598`): one time on a day with 0 counted scans fails "That would leave a scan missing" (`:581`). Two times on 0 scans fail "Two times can be added only to a short day" because `short_day` needs 2 or more scans (`punch_fix.py:259-268`, `n < 2` returns False).
- The portal agrees: `acPfPaint` (`portal.js:7102`) offers "Add missing time" only when `odd || d.short_day`. A no-punch day has neither, so the panel says "Nothing to do on this day" (`:7202`). An Absent day with no scans has no way to enter in and out times. This is why the employee wrote "Mispunch" in the text box instead.
- Also: HR and managers cannot file two times (`punch_fix.py:547`, employee only), and one time on an empty day is an odd count, so it would be Held. So the only complete fix path is the employee's own two-time request.

## 3. What approval does today, and the wider bug
- No-time request: stock `on_submit` sets status and links the request (`hrms .../attendance_request.py:169-170`). Our `attendance_correction.on_submit` only sets review fields (`attendance_correction.py:276-285`). `punch_fix.apply` returns at once (`punch_fix.py:1658`, `is_punch_fix` false, `:224`). Nothing writes in/out, hours or the stored verdict. Proven by reading.
- Why the report says Held: `payroll_rules.evaluate_day` treats "no punches, not marked absent" as Held on purpose ("somebody marked this by hand", `payroll_rules.py:907-915`), and `judge` only passes `status == "Absent"` as `marked_absent` (`payroll_rules_apply.py:912`).
- WIDER BUG (inferred from code, not run): every approved full-day request with zero punches (On Duty, Work From Home, Field Work, Training, and a manager's bulk "Missed Punch Both Ways") becomes Present with no punches, and the same rule holds it in the report. Whether the stored verdict goes stale for them too: yes, same path (nothing re-judges). Size: NOT CHECKED, I cannot read production. One read-only count on DTC settles it: submitted Attendance Requests (no missing time) whose Attendance has no Employee Checkin that day, by reason. That count decides whether On Duty needs its own slice. I recommend NOT widening this slice (owner said only 2 days; the four away reasons are the owner's to rule on).

## 4. Options by the cost ladder
Rung already-there: nothing hides a no-time path. Rung configuration: no setting changes this. Rung customisation / small code:
| | What | Trade-off |
|---|---|---|
| 1 (recommended) | (a) Let a no-punch day take TWO times through the existing employee send: allow two times when the day has 0 counted scans (one condition in `_keep_to_what_can_be_added`, `punch_fix.py:586`). (b) Day panel: show "Add missing time" with the existing two pickers when the day has no scans (`portal.js:7102`, `pfxNeeds` `:6933`, new `no_punch` flag from `day_sheet` `punch_fix.py:884`). (c) Refuse a missed-punch request with no time on a no-punch day at ONE place: the request's `before_submit` (`punch_fix.py:1105`, runs on portal, Desk, REST, bulk approval) with one plain sentence; and refuse it at `raise_correction` for the person's own door. | About 3 small edits in 3 files, reuses the drawn two-time form. Does not touch pay maths. Leaves the four away reasons alone. |
| 2 | Same as 1, plus refuse the no-time request at every filing door | Reverses slice 096's manager status fix; needs owner's yes (Q2). |
| 3 | Remove the reason form on no-punch days entirely | Breaks On Duty / WFH on those days. Rejected. |
| 4 (rejected) | Create shift-time punches on approval | Owner said no. |

Design step: reuse the slice 087 two-time pattern (pickers "When did you come back / leave", `portal.js:7134-7137`). Only the two questions change to "When did you start? / When did you leave?" No new prototype needed; I would show the owner one screenshot of the wording before push. The wording is hers to agree.

Refusal sentence (draft): "This day has no punches, so the request needs the times. Ask the employee to open the day, press Add missing time and enter when they came in and left. HR cannot approve it without them."

## 5. Stored days and the 2 existing days
- Cannot simply raise a second request: `validate_request_overlap` (`overrides/attendance_request.py:80-92`) refuses a punch fix while an approved NON-punch-fix request covers the day (message wrongly says "that HR has not decided"). So the two approved days are blocked until that request is cancelled.
- Cancelling the old request cancels the Attendance it linked (stock `on_cancel`, `hrms .../attendance_request.py:145-152`), which would make the day "unmarked" (`punch_fix.py:310`) and refuse the fix. Not run. Repair route is therefore a small reviewed one-off by hand, tried first on a copy. NOT CHECKED. Not new product code. Owner question 3.
- Old no-time requests still waiting are refused at approval by (c) with the sentence above. Nothing is rewritten in bulk.

## 6. Four functional dimensions and NFRs
- Cross-module: `alvoraa_goals`, `alvox_compensation`: none. hrms/erpnext: no source touched (override class and our hooks only). Edits: `punch_fix.py`, `portal.js`, `attendance_correction.py` (one check). Overlap with ALV-768 (`payroll_rules.py`, rule set JSON): none; its worktree holds only untracked docs (proven, git status).
- Callers: `_keep_to_what_can_be_added` is called once (`punch_fix.py:556`); `short_day` callers: attendance_correction.py:1054, punch_fix.py:586 and :885, tests (callers not re-counted by number: grep before build). `before_submit` hook list at `hooks.py:~330`.
- Personas: Employee gains the time form on a no-punch day; HR sees the times on the review card and can no longer approve a no-time day; Manager unchanged except Q2; CXO none.
- HRMS domain: attendance and payroll only. Pay: more days pay as Present with real hours; typed punches earn no green and no overtime (existing ALV-492 rule). Weekend doubling (ALV-752): a typed two-time day on a special day would double; existing behaviour for typed times, flag to owner.
- NFR verdicts: Performance neutral (a count of scans already read); Security neutral to improves (server refusal at one hook; no new endpoint; employee-only rule for two times stays); Reliability improves (no approved-Held days); Scalability neutral; Maintainability neutral (reuses the one `short_day` family; adds one flag); Data integrity improves (no stale verdict from this path); Compliance/privacy neutral (a time the person typed, no new personal data).
- Cross-tenant (inferred, not run): rules are not company-switched. Grace and PPJ demo get the form change. A company without a pay rule set loses nothing but also never showed Held there; the refusal still applies, which is correct as 0-hour Present is still wrong.

## Tests (each to be break-tested)
Existing pins: `tests/test_punch_fix_simplify.py:78` (two times refused on a full day) stays valid because that day has scans; `test_punch_fix_087.py:326` area uses Absent days with punches. New: (1) employee sends two times on a 0-scan Absent day, approval gives Present, hours and in/out set, verdict re-judged; (2) one time on a 0-scan day still refused; (3) approval of a no-time "Other"/"Missed Punch Both Ways" request on a no-scan day is refused with the sentence; (4) On Duty with no time still approves; (5) two times on a day with 3 scans still refused; (6) JS: panel offers the form on a 0-scan day and sends two times.

## 7. Owner questions (yes/no)
1. Allow HR to approve On Duty / Work From Home / Field Work / Training with no time, as today? Recommend yes (they are away, no punch exists). The report will still show them Held until a separate slice, if the count says it matters.
2. Keep slice 096's manager bulk status fix for Missed Punch Both Ways and Marked Absent by Mistake without times? Recommend no for ONE day (needs times); yes only if she wants it kept for range requests.
3. Is a hand repair of the 2 existing days, tried on a copy first, acceptable? Recommend yes.

## 8. Before and after, in plain words
Before. Ravi has no scan on 11 Dec; the day shows Absent. He opens the day and finds "Nothing to do". He picks "Tell HR", reason Other, writes "Mispunch". HR approves. The day says Present, 0 hours, and the pay report holds it.
After. Ravi opens the day and presses "Add missing time". He picks "When did you start?" 9:30 and "When did you leave?" 18:30, adds a reason and sends. HR sees both times on the card and approves. The day becomes Present with 9 hours worked, judged like any day, marked as typed by HR, no green or overtime. If an old no-time request is still waiting, HR cannot approve it: the screen says to ask Ravi to add his times.
